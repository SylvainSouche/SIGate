"""
api.coverage - WCS coverages: describing one and downloading a piece of it as
a raster file (GeoTIFF by default). For a script or tool that wants the pixel
values (elevation, wind, land cover), not a layer drawn in QGIS.

A coverage can be huge (a whole country at metre resolution), so a download is
always a cut: an area (`bbox`) at a pixel size (`resolution` or `size`), and it
refuses, before asking the service, anything above `max_pixels`.

# @impl 0f87-6af0-cebb-e0c5
"""

import math
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple, Union

from ..gateways import wcs
from ..sources.store import GatewayConfig
from .errors import CoverageTooLarge, InvalidRequest, ServiceError, SigateError
from .models import Connection, CoverageDetail

# About 100 MB for a 32-bit raster: enough for a regional extract, small
# enough that a mistake does not fill a disk or time out.
DEFAULT_MAX_PIXELS = 25_000_000


@dataclass(frozen=True)
class CoverageResult:
    """What download_coverage wrote: the file, and the exact cut that was asked for."""

    path: str
    format: str  # the format name the service was asked for, e.g. "GeoTIFF"
    crs: str  # the CRS `bbox` is expressed in
    bbox: Tuple[
        float, float, float, float
    ]  # min x, min y, max x, max y actually requested
    width: int  # pixels asked for
    height: int
    size_bytes: int  # size of the file written
    url: str  # the GetCoverage request that was sent

    def to_dict(self):
        """A JSON-ready dict."""
        return asdict(self)


@dataclass(frozen=True)
class CoverageCut:
    """The exact request a download would make: the CRS and area (clipped to the coverage when it is in the native CRS), the pixel size and the format, and the number of pixels."""

    crs: str
    bbox: Tuple[float, float, float, float]  # min x, min y, max x, max y, in crs
    width: int
    height: int
    format: str

    @property
    def pixels(self) -> int:
        """width x height."""
        return self.width * self.height

    def to_dict(self):
        """A JSON-ready dict."""
        return asdict(self)


def _wrap(connection: Connection, error: Exception) -> SigateError:
    if isinstance(error, SigateError):
        return error
    return ServiceError(f"{connection.base_url}: {error}")


def describe_coverage(
    connection: Connection,
    gateway: GatewayConfig,
    name: str,
    fetch: Optional[Callable],
) -> CoverageDetail:
    """Reads the coverage's description from the service (one request) and returns a CoverageDetail. Raises ServiceError."""
    try:
        d = wcs.wcs_describe_coverage(gateway.base_url, name, fetch=fetch)
    except Exception as e:
        raise _wrap(connection, e) from e
    return CoverageDetail(
        name=d.name,
        title=d.title,
        description=d.description,
        native_crs=d.native_crs,
        crs=d.crs,
        bbox=d.bbox,
        width=d.width,
        height=d.height,
        resolution=d.resolution,
        bands=d.bands,
        formats=d.formats,
        native_format=d.native_format,
        bbox_wgs84=d.bbox_wgs84,
    )


def _intersect(a, b):
    box = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    return box if box[0] < box[2] and box[1] < box[3] else None


def _pixel_size(bbox, detail, crs, resolution, size) -> Tuple[int, int]:
    if size is not None:
        width, height = int(size[0]), int(size[1])
        if width <= 0 or height <= 0:
            raise InvalidRequest(
                "size must be two positive pixel counts (width, height)"
            )
        return width, height
    if resolution is not None:
        if isinstance(resolution, (int, float)):
            rx = ry = float(resolution)
        else:
            rx, ry = float(resolution[0]), float(resolution[1])
        if rx <= 0 or ry <= 0:
            raise InvalidRequest("resolution must be positive (CRS units per pixel)")
    elif detail.resolution and crs == detail.native_crs:
        rx, ry = detail.resolution
    else:
        raise InvalidRequest(
            "give `resolution` (CRS units per pixel) or `size` (width, height in pixels): "
            "the coverage's own pixel size is only known in its native CRS"
        )
    return (
        max(1, math.ceil((bbox[2] - bbox[0]) / rx - 1e-9)),
        max(1, math.ceil((bbox[3] - bbox[1]) / ry - 1e-9)),
    )


def plan_cut(
    detail: CoverageDetail,
    bbox: Optional[Sequence[float]] = None,
    crs: Optional[str] = None,
    resolution=None,
    size: Optional[Sequence[int]] = None,
    fmt: Optional[str] = None,
    max_pixels: Optional[int] = DEFAULT_MAX_PIXELS,
) -> CoverageCut:
    """Works out, without any request, the cut a download would make, and checks it (CRS offered, bbox inside the coverage, size, format, max_pixels; `max_pixels=None` skips the size limit). Raises InvalidRequest or CoverageTooLarge."""
    crs = crs or detail.native_crs or (detail.crs[0] if detail.crs else "")
    if not crs:
        raise InvalidRequest("the service does not say which CRS to use: pass `crs`")
    if detail.crs and crs not in detail.crs:
        raise InvalidRequest(
            f"the coverage does not offer {crs}; it offers: {', '.join(detail.crs)}"
        )
    if bbox is None:
        if crs != detail.native_crs or detail.bbox is None:
            raise InvalidRequest(
                "pass `bbox` (min x, min y, max x, max y, in `crs`): the whole coverage "
                "is only known in its native CRS"
            )
        box = tuple(detail.bbox)
    else:
        if len(bbox) != 4 or not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
            raise InvalidRequest(
                "bbox must be (min x, min y, max x, max y) with min < max"
            )
        box = tuple(float(v) for v in bbox)
        if crs == detail.native_crs and detail.bbox is not None:
            clipped = _intersect(box, detail.bbox)
            if clipped is None:
                raise InvalidRequest(
                    f"bbox {box} is outside the coverage, which spans {tuple(detail.bbox)} in {crs}"
                )
            box = clipped
    width, height = _pixel_size(box, detail, crs, resolution, size)
    if max_pixels is not None and width * height > max_pixels:
        raise CoverageTooLarge(
            f"{width} x {height} = {width * height:,} pixels is more than max_pixels "
            f"({max_pixels:,}): ask for a smaller bbox or a coarser resolution"
        )
    try:
        chosen = wcs.choose_format(detail.formats, fmt)
    except wcs.WcsRequestError as e:
        raise InvalidRequest(str(e)) from e
    return CoverageCut(crs, box, width, height, chosen)


def download_coverage(
    connection: Connection,
    gateway: GatewayConfig,
    detail: CoverageDetail,
    fetch: Optional[Callable],
    dest: Union[str, Path],
    bbox: Optional[Sequence[float]] = None,
    crs: Optional[str] = None,
    resolution=None,
    size: Optional[Sequence[int]] = None,
    fmt: Optional[str] = None,
    max_pixels: int = DEFAULT_MAX_PIXELS,
) -> CoverageResult:
    """Cuts the coverage to `bbox` at the requested pixel size and writes the reply to `dest`.

    See Session.download_coverage for the meaning of each argument. The checks (see plan_cut) all run before any request is sent; the file is written only after a complete reply, so a failure leaves nothing behind."""
    cut = plan_cut(detail, bbox, crs, resolution, size, fmt, max_pixels)
    crs, box, width, height, chosen = (
        cut.crs,
        cut.bbox,
        cut.width,
        cut.height,
        cut.format,
    )
    url = wcs.wcs_build_getcoverage_url(
        gateway.base_url, detail.name, crs, box, width, height, chosen
    )
    try:
        raw = wcs.wcs_get_coverage(url, fetch=fetch)
    except Exception as e:
        raise _wrap(connection, e) from e
    if not raw:
        raise ServiceError(f"{connection.base_url}: the service sent an empty raster")
    path = Path(dest)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(raw)
    os.replace(partial, path)
    return CoverageResult(
        path=str(path),
        format=chosen,
        crs=crs,
        bbox=box,
        width=width,
        height=height,
        size_bytes=len(raw),
        url=url,
    )
