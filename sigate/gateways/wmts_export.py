"""
gateways.wmts_export - materializes the area shown on the map from a WMTS
source as a set of GeoTIFF tiles with a virtual raster (VRT) over them, via
GDAL's own command-line tools - a genuinely different capability from the
WM(T)S tab's normal "Add to map" handoff, which only ever builds a
connection string for QGIS's own live, on-demand-rendering provider.

What an export leaves on disk, for an output called area.vrt:

    area.vrt            the mosaic: open this one
    area.vrt.ovr        its pyramids (overviews)
    area_tiles/         area_r000_c000.tif, area_r000_c001.tif, ...

Each tile is an exact window of one pixel grid - the source's own (nothing is
resampled) or, when another output CRS is asked for, a reprojected grid
described by gdalwarp as a virtual raster - at most DEFAULT_TILE_PIXELS on a side, JPEG-compressed, with the
source's transparency kept as an internal mask. Tiles are written to a
temporary folder and moved into place only when all of them succeeded, so a
failed or cancelled export leaves an earlier one of the same name intact.

Shells out to GDAL's CLI tools (gdalinfo, gdaltransform, gdal_translate,
gdalbuildvrt, gdaladdo, and gdalwarp for another output CRS) rather than the same logic through QGIS's bundled
GDAL Python bindings (osgeo.gdal): the tools' own flags and connection
strings already cover everything needed, and they are what this module's
tests stand in for.

A failed command raises GdalCommandError carrying GDAL's own stderr (falling
back to stdout): a bare CalledProcessError only says "returned non-zero exit
status 1", which was once all a real reported failure showed.
"""

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

DEFAULT_JPEG_CREATION_OPTIONS = [
    "COMPRESS=JPEG",
    "JPEG_QUALITY=80",
    "PHOTOMETRIC=YCBCR",
    "TILED=YES",
]

# The longest side of one exported tile, in pixels.
DEFAULT_TILE_PIXELS = 4096
# A reprojected export may not hold more than this many times the pixels of the
# same area in the source (a CRS far from its domain stretches without bound).
MAX_STRETCH = 25
# A single GDAL command (one tile, one VRT, one pyramid build) may not run
# longer than this many seconds.
GDAL_TIMEOUT = 1800


class GdalCommandError(RuntimeError):
    """Raised when a GDAL CLI subprocess exits non-zero - includes the
    real, decoded stderr (falling back to stdout, since some CLI tools
    write diagnostics there instead) directly in the message, rather
    than the generic "Command '[...]' returned non-zero exit status 1."
    a bare str(subprocess.CalledProcessError) produces. That generic
    text is exactly what a real reported failure showed all the way up
    through the UI - the actual GDAL error was captured
    (capture_output=True was already being passed) but never read."""

    def __init__(self, cmd: List[str], returncode: int, stdout: bytes, stderr: bytes):
        self.cmd = cmd
        self.returncode = returncode
        self.stdout = stdout.decode("utf-8", errors="replace") if stdout else ""
        self.stderr = stderr.decode("utf-8", errors="replace") if stderr else ""
        detail = self.stderr.strip() or self.stdout.strip() or "(no output captured)"
        super().__init__(f"{' '.join(cmd)!r} exited with code {returncode}: {detail}")


class ExportCancelled(RuntimeError):
    """The caller asked the export to stop; nothing of it was kept."""


class ExportAreaError(ValueError):
    """The area asked for lies outside what the source covers."""


def wmts_source_string(
    caps_url: str,
    layer: str,
    tilematrixset: str,
    style: Optional[str] = None,
    tilematrix: Optional[str] = None,
) -> str:
    """Builds a GDAL WMTS: connection string - GDAL's own syntax, not
    QGIS's provider connection string (build_qgis_wms_uri,
    gateways.wmts_wms) - this module talks to GDAL's CLI tools directly,
    not through QGIS's own provider.

    tilematrix, when given, names a specific TileMatrix level's own
    Identifier (gateways.wmts_wms.WmtsTileMatrixLevel.identifier) to
    constrain the dataset to - confirmed, directly against GDAL's own
    WMTS driver documentation, to be a real, supported connection-string
    parameter (",tilematrix=tm_id", mutually exclusive with GDAL's own
    separate ",zoom_level=" index parameter, not used here since a real
    TileMatrix Identifier is unambiguous in a way a 0-based index into
    GDAL's own internal ordering is not). Without it, GDAL's WMTS driver
    defaults to the single finest (highest-resolution) level - requested
    directly, so a user can instead pick a coarser level and genuinely
    fetch less data, not just estimate a smaller size against the same
    finest-resolution fetch."""
    sep = "&" if "?" in caps_url else "?"
    s = (
        f"WMTS:{caps_url}{sep}SERVICE=WMTS&VERSION=1.0.0&REQUEST=GetCapabilities"
        f",layer={layer},tilematrixset={tilematrixset}"
    )
    if style:
        s += f",style={style}"
    if tilematrix:
        s += f",tilematrix={tilematrix}"
    return s


def wmts_def_cache_filename(
    layer: str,
    tilematrixset: str,
    style: Optional[str] = None,
    tilematrix: Optional[str] = None,
) -> str:
    """A cache filename derived from layer+tilematrixset+style+tilematrix,
    so switching layers - or switching between zoom levels of the same
    layer - without also remembering to pick a different cache file
    can't silently reuse a stale definition built for something else."""
    cache_key = "_".join(filter(None, [layer, tilematrixset, style, tilematrix]))
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", cache_key).strip("_").lower()
    return f"wmts_def_{cleaned}.xml"


@dataclass(frozen=True)
class ExportSizeEstimate:
    width_px: int
    height_px: int
    raw_bytes: int


def estimate_export_size(
    bbox: Tuple[float, float, float, float],
    resolution: float,
    band_count: int = 3,
) -> ExportSizeEstimate:
    """A deliberately conservative, uncompressed-equivalent size estimate
    for clipping bbox at the given resolution (map units per pixel,
    matching gateways.wmts_wms.WmtsTileMatrixSetInfo.finest_resolution's
    convention), used to warn before a genuinely huge area is clipped
    without warning.

    This is NOT a prediction of the final compressed file size - that
    depends on image content (how compressible the actual pixels turn
    out to be) in ways that cannot be known before the clip actually
    runs, and this module's default output is JPEG-compressed in any
    case (see DEFAULT_JPEG_CREATION_OPTIONS), not the raw size computed
    here. What raw_bytes gives instead is a real, deterministic figure -
    known entirely from the area and resolution, before any GDAL command
    runs - useful specifically for warning about a genuinely huge
    request early, and a reasonable proxy for how long the clip itself
    will take and how much scratch disk space the (always uncompressed)
    intermediate step needs, even though it overstates the final
    compressed output."""
    xmin, ymin, xmax, ymax = bbox
    width_px = int(abs(xmax - xmin) / resolution)
    height_px = int(abs(ymax - ymin) / resolution)
    return ExportSizeEstimate(
        width_px=width_px,
        height_px=height_px,
        raw_bytes=width_px * height_px * band_count,
    )


def build_gdal_http_headers_config(header_name: str, header_value: str) -> List[str]:
    """The --config GDAL_HTTP_HEADERS flag pair for an apikey-gated
    source - GDAL's own mechanism for a custom HTTP header, separate
    from QGIS's authcfg system (ui.authcfg), since this module talks to
    GDAL's CLI tools directly rather than through QGIS's own provider -
    the same reasoning already applied to this tab's capabilities-
    listing fetch (ui.wmts_wms_widget's own use of
    gateways.atom.fetch_with_header)."""
    return ["--config", "GDAL_HTTP_HEADERS", f"{header_name}: {header_value}"]


def _run(
    cmd: List[str],
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
    stdin: Optional[str] = None,
) -> str:
    """Runs one GDAL command and returns what it printed. Raises
    GdalCommandError with GDAL's own message when it fails."""
    if log is not None:
        log("+ " + " ".join(cmd))
    run = run or subprocess.run
    extra = {} if stdin is None else {"input": stdin.encode("utf-8")}
    try:
        done = run(cmd, check=True, capture_output=True, timeout=GDAL_TIMEOUT, **extra)
    except subprocess.CalledProcessError as e:
        raise GdalCommandError(cmd, e.returncode, e.stdout, e.stderr) from e
    except subprocess.TimeoutExpired as e:
        raise GdalCommandError(
            cmd, -1, b"", f"no answer within {GDAL_TIMEOUT} s".encode()
        ) from e
    out = getattr(done, "stdout", b"") or b""
    return out.decode("utf-8", errors="replace") if isinstance(out, bytes) else out


def ensure_wmts_def(
    def_path: str,
    caps_url: str,
    gdal_config: List[str],
    max_connections: int,
    layer: str,
    tilematrixset: str,
    style: Optional[str] = None,
    tilematrix: Optional[str] = None,
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
) -> str:
    """Generates (once, cached at def_path) the local WMTS XML service
    definition GDAL itself uses to know layer/tilematrixset/style, and
    ensures it has a <MaxConnections> element set to max_connections -
    a real, documented GDAL XML element enabling parallel tile fetches,
    confirmed only reachable via this XML definition, not the plain
    "WMTS:..." connection-string shorthand. Confirmed real speedup
    (12 minutes -> 30 seconds for one area, against the real IGN server)
    - but pushing this too high, especially combined with fetching
    several areas in parallel, has also been confirmed to trigger
    temporary IP-level throttling; keep it modest.

    tilematrix, when given, constrains the generated definition to one
    specific zoom level (see wmts_source_string's own docstring) - the
    caller (def_path, via wmts_def_cache_filename) is responsible for
    keying the cache file to it too, so different zoom-level choices for
    the same layer don't collide.

    A cache file that already exists is reused as-is rather than
    regenerated (no fresh `gdal_translate` call), but its
    <MaxConnections> value is still updated in place if it differs from
    what's being asked for now."""
    if not os.path.exists(def_path):
        os.makedirs(os.path.dirname(def_path) or ".", exist_ok=True)
        _run(
            [
                "gdal_translate",
                *gdal_config,
                wmts_source_string(
                    caps_url, layer, tilematrixset, style, tilematrix=tilematrix
                ),
                def_path,
                "-of",
                "WMTS",
            ],
            run=run,
            log=log,
        )

    tree = ET.parse(def_path)
    root = tree.getroot()
    el = root.find("MaxConnections")
    if el is None:
        el = ET.SubElement(root, "MaxConnections")
    if el.text != str(max_connections):
        el.text = str(max_connections)
        tree.write(def_path)
    return def_path


@dataclass(frozen=True)
class SourceGrid:
    """The pixel grid of a raster source as gdalinfo reports it."""

    width: int
    height: int
    origin_x: float
    origin_y: float
    pixel_width: float  # CRS units per pixel, positive
    pixel_height: float  # negative for a north-up raster
    bands: int
    crs: str  # "EPSG:25833", or "" when the source names no authority code
    wkt: str = ""  # the CRS in full, for GDAL when there is no code


def read_source_grid(
    source: str,
    gdal_config: Optional[List[str]] = None,
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
) -> SourceGrid:
    """Asks gdalinfo for the size, position, bands and CRS of `source`."""
    info = json.loads(
        _run(["gdalinfo", "-json", *(gdal_config or []), source], run=run, log=log)
    )
    transform = info["geoTransform"]
    wkt = (info.get("coordinateSystem") or {}).get("wkt", "")
    # the CRS's own identifier is the last one in the WKT
    codes = re.findall(r'ID\["([A-Za-z]+)",\s*"?(\w+)"?\]\]\s*$', wkt)
    return SourceGrid(
        width=int(info["size"][0]),
        height=int(info["size"][1]),
        origin_x=transform[0],
        origin_y=transform[3],
        pixel_width=transform[1],
        pixel_height=transform[5],
        bands=len(info["bands"]),
        crs=":".join(codes[-1]) if codes else "",
        wkt=wkt,
    )


def transform_bbox(
    bbox: Tuple[float, float, float, float],
    from_crs: str,
    to_crs: str,
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
) -> Tuple[float, float, float, float]:
    """The box that contains `bbox` once reprojected, following its edges and
    not only its corners. Coordinates are x then y on both sides."""
    xmin, ymin, xmax, ymax = bbox
    steps = [i / 10 for i in range(11)]
    points = []
    for t in steps:
        x, y = xmin + (xmax - xmin) * t, ymin + (ymax - ymin) * t
        points += [(x, ymin), (x, ymax), (xmin, y), (xmax, y)]
    moved = _transform_points(points, from_crs, to_crs, run=run, log=log)
    xs, ys = [p[0] for p in moved], [p[1] for p in moved]
    return (min(xs), min(ys), max(xs), max(ys))


def _transform_points(
    points: List[Tuple[float, float]],
    from_crs: str,
    to_crs: str,
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
) -> List[Tuple[float, float]]:
    """gdaltransform on a list of (x, y); ExportAreaError when a point has no
    position in the other CRS."""
    out = _run(
        ["gdaltransform", "-s_srs", from_crs, "-t_srs", to_crs],
        run=run,
        log=log,
        stdin="".join(f"{x} {y}\n" for x, y in points),
    )
    moved = []
    for line in out.split("\n"):
        parts = line.split()
        if not parts:
            continue
        try:
            point = (float(parts[0]), float(parts[1]))
        except (ValueError, IndexError):
            point = (math.inf, math.inf)
        moved.append(point)
    if len(moved) != len(points) or not all(
        math.isfinite(v) for point in moved for v in point
    ):
        raise ExportAreaError(
            f"The area cannot be expressed in the CRS {to_crs[:60]}: choose another one."
        )
    return moved


def pixel_size_in(
    grid: SourceGrid,
    window: Tuple[int, int, int, int],
    dst_crs: str,
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
) -> Tuple[float, float]:
    """The output pixel size (x, y), in dst_crs units, that keeps the source's
    detail at the middle of `window`: how far one source pixel reaches along
    each axis of the output. The two differ where the output CRS stretches one
    axis (degrees near a pole), and are equal under a plain rotation."""
    left, top, width, height = window
    x = grid.origin_x + (left + width / 2) * grid.pixel_width
    y = grid.origin_y + (top + height / 2) * grid.pixel_height
    centre, east, south = _transform_points(
        [(x, y), (x + grid.pixel_width, y), (x, y + grid.pixel_height)],
        grid.crs or grid.wkt,
        dst_crs,
        run=run,
        log=log,
    )
    return (
        math.hypot(east[0] - centre[0], south[0] - centre[0]),
        math.hypot(east[1] - centre[1], south[1] - centre[1]),
    )


def pixel_window(
    grid: SourceGrid, bbox: Tuple[float, float, float, float]
) -> Tuple[int, int, int, int]:
    """(x offset, y offset, width, height) of the whole source pixels that
    cover `bbox` (in the source's CRS), cut to the source. Raises
    ExportAreaError when they do not meet."""
    xmin, ymin, xmax, ymax = bbox
    height_of_a_pixel = abs(grid.pixel_height)
    left = math.floor((xmin - grid.origin_x) / grid.pixel_width + 1e-6)
    right = math.ceil((xmax - grid.origin_x) / grid.pixel_width - 1e-6)
    top = math.floor((grid.origin_y - ymax) / height_of_a_pixel + 1e-6)
    bottom = math.ceil((grid.origin_y - ymin) / height_of_a_pixel - 1e-6)
    left, top = max(left, 0), max(top, 0)
    right, bottom = min(right, grid.width), min(bottom, grid.height)
    if right <= left or bottom <= top:
        raise ExportAreaError(
            "The current map view does not overlap the area this layer covers."
        )
    return left, top, right - left, bottom - top


def tile_windows(
    window: Tuple[int, int, int, int], tile_pixels: int = DEFAULT_TILE_PIXELS
) -> List[Tuple[int, int, int, int, int, int]]:
    """Cuts a pixel window into tiles of at most tile_pixels on a side, row by
    row: (row, column, x offset, y offset, width, height)."""
    left, top, width, height = window
    out = []
    for row, y in enumerate(range(0, height, tile_pixels)):
        for column, x in enumerate(range(0, width, tile_pixels)):
            out.append(
                (
                    row,
                    column,
                    left + x,
                    top + y,
                    min(tile_pixels, width - x),
                    min(tile_pixels, height - y),
                )
            )
    return out


def overview_levels(width: int, height: int) -> List[str]:
    """2, 4, 8... until the smallest pyramid level is about 256 pixels."""
    levels, factor = [], 2
    while max(width, height) / factor > 256:
        levels.append(str(factor))
        factor *= 2
    return levels


@dataclass(frozen=True)
class TileExport:
    """What export_wmts_tiles wrote."""

    vrt_path: str
    tile_paths: Tuple[str, ...]
    width: int  # pixels of the whole mosaic
    height: int


def tiles_folder(vrt_path: str) -> Path:
    """Where the tiles of `vrt_path` go: area.vrt -> area_tiles/."""
    vrt = Path(vrt_path)
    return vrt.with_name(f"{vrt.stem}_tiles")


def _vrt_sources(vrt: Path) -> List[Path]:
    """The files an existing VRT is made of; [] if it cannot be read."""
    try:
        root = ET.parse(vrt).getroot()
    except (OSError, ET.ParseError):
        return []
    found = []
    for element in root.iter("SourceFilename"):
        if element.text and element.text.strip():
            path = Path(element.text.strip())
            if element.get("relativeToVRT") == "1":
                path = vrt.parent / path
            found.append(path)
    return found


def export_wmts_tiles(
    source: str,
    bbox: Tuple[float, float, float, float],
    vrt_path: str,
    bbox_crs: Optional[str] = None,
    tile_pixels: int = DEFAULT_TILE_PIXELS,
    creation_options: Optional[List[str]] = None,
    gdal_config: Optional[List[str]] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    should_continue: Optional[Callable[[], bool]] = None,
    run: Optional[Callable] = None,
    log: Optional[Callable[[str], None]] = None,
    dst_crs: Optional[str] = None,
) -> TileExport:
    """Writes the part of `source` (a WMTS definition from ensure_wmts_def, or
    any raster GDAL can open) inside `bbox` as GeoTIFF tiles, with `vrt_path`
    as the mosaic over them and its pyramids beside it.

    bbox is (xmin, ymin, xmax, ymax) in bbox_crs (the source's own CRS when
    not given). Without dst_crs (or when it is the source's own) the pixels
    are the source's: the box is widened to whole pixels and cut to what the
    source covers (ExportAreaError if they do not meet).

    With another dst_crs (an authority code such as "EPSG:3413", or a WKT
    string) the tiles and the mosaic are in that CRS: the box expressed in it
    is covered, the pixels are sized on each axis to keep the source's detail at
    the middle of the area (see pixel_size_in), and resampled bilinearly; what the source does not
    cover is transparent. ExportAreaError when the area has no position in that
    CRS or it distorts the area beyond reason.

    RGB(A) sources are JPEG-compressed with alpha as an internal mask;
    other band layouts are written losslessly.

    progress(done, total) is called after each tile. should_continue() is
    asked before each tile; returning False raises ExportCancelled and keeps
    nothing. A command already running is not interrupted."""
    config = gdal_config or []
    grid = read_source_grid(source, config, run=run, log=log)
    source_crs = grid.crs or grid.wkt
    reproject = bool(dst_crs) and dst_crs.upper() != grid.crs.upper()
    in_source = bbox
    if bbox_crs and grid.crs and bbox_crs.upper() != grid.crs.upper():
        in_source = transform_bbox(bbox, bbox_crs, source_crs, run=run, log=log)
    window = pixel_window(grid, in_source)

    warp = None
    if reproject:
        if bbox_crs and bbox_crs.upper() == dst_crs.upper():
            target = bbox
        else:
            target = transform_bbox(
                bbox, bbox_crs or source_crs, dst_crs, run=run, log=log
            )
        size = pixel_size_in(grid, window, dst_crs, run=run, log=log)
        if min(size) <= 0 or (target[2] - target[0]) / size[0] * (
            target[3] - target[1]
        ) / size[1] > MAX_STRETCH * max(window[2] * window[3], 1):
            raise ExportAreaError(
                "This CRS distorts the area too much to export: choose one meant "
                "for the place shown."
            )
        warp = (target, size)

    if creation_options is None:
        creation_options = (
            DEFAULT_JPEG_CREATION_OPTIONS
            if grid.bands in (3, 4)
            else ["COMPRESS=DEFLATE", "TILED=YES"]
        )
    jpeg = any(o.strip().upper() == "COMPRESS=JPEG" for o in creation_options)
    options = [part for o in creation_options for part in ("-co", o)]

    vrt = Path(vrt_path).absolute()
    folder = tiles_folder(str(vrt))
    vrt.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f".{vrt.stem}_", dir=str(vrt.parent)))
    try:
        if warp is not None:
            target, size = warp
            warped = str(work / "reprojected.vrt")
            _run(
                [
                    "gdalwarp",
                    *config,
                    "-of",
                    "VRT",
                    "-t_srs",
                    dst_crs,
                    "-te",
                    *[repr(float(v)) for v in target],
                    "-tr",
                    repr(size[0]),
                    repr(size[1]),
                    "-r",
                    "bilinear",
                    # RGB without alpha would get black where there is no data
                    *(["-dstalpha"] if grid.bands == 3 else []),
                    source,
                    warped,
                ],
                run=run,
                log=log,
            )
            source = warped
            grid = read_source_grid(source, config, run=run, log=log)
            window = (0, 0, grid.width, grid.height)
        windows = tile_windows(window, tile_pixels)
        bands = (
            ["-b", "1", "-b", "2", "-b", "3", "-mask", "4"] if grid.bands == 4 else []
        )
        names = []
        for done, (row, column, x, y, width, height) in enumerate(windows):
            if should_continue is not None and not should_continue():
                raise ExportCancelled("the export was cancelled")
            name = f"{vrt.stem}_r{row:03d}_c{column:03d}.tif"
            _run(
                [
                    "gdal_translate",
                    *config,
                    "-of",
                    "GTiff",
                    "-srcwin",
                    str(x),
                    str(y),
                    str(width),
                    str(height),
                    *bands,
                    "--config",
                    "GDAL_TIFF_INTERNAL_MASK",
                    "YES",
                    *options,
                    source,
                    str(work / name),
                ],
                run=run,
                log=log,
            )
            names.append(name)
            if progress is not None:
                progress(done + 1, len(windows))

        # Every tile is there: only now touch what an earlier export left.
        previous = _vrt_sources(vrt)
        folder.mkdir(exist_ok=True)
        tiles = []
        for name in names:
            os.replace(work / name, folder / name)
            tiles.append(folder / name)
        for old in previous:
            # tiles of the export being replaced that the new one does not use
            if old.parent == folder and old not in tiles and old.is_file():
                old.unlink()
        for stale in (Path(f"{vrt}.ovr"), Path(f"{vrt}.ovr.msk")):
            if stale.is_file():
                stale.unlink()

        listing = work / "tiles.txt"
        listing.write_text("".join(f"{t}\n" for t in tiles), encoding="utf-8")
        _run(
            ["gdalbuildvrt", "-overwrite", "-input_file_list", str(listing), str(vrt)],
            run=run,
            log=log,
        )
        width = sum(w[4] for w in windows if w[0] == 0)
        height = sum(w[5] for w in windows if w[1] == 0)
        levels = overview_levels(width, height)
        if levels:
            compression = (
                [
                    "COMPRESS_OVERVIEW",
                    "JPEG",
                    "--config",
                    "PHOTOMETRIC_OVERVIEW",
                    "YCBCR",
                ]
                if jpeg
                else ["COMPRESS_OVERVIEW", "DEFLATE"]
            )
            _run(
                [
                    "gdaladdo",
                    "-ro",
                    "-r",
                    "average",
                    "--config",
                    *compression,
                    "--config",
                    "GDAL_TIFF_INTERNAL_MASK",
                    "YES",
                    str(vrt),
                    *levels,
                ],
                run=run,
                log=log,
            )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return TileExport(str(vrt), tuple(str(t) for t in tiles), width, height)
