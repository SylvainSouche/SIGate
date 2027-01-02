"""
Tests for sigate.gateways.wmts_export - the GeoTIFF-materializing clip
path for WMTS sources, ported from a standalone script. GDAL >= 3.11
(gdal raster clip) isn't available in this environment (same real
limitation already noted for download.mosaic's gdalbuildvrt/gdaladdo),
so every subprocess call is exercised via an injected fake `run` rather
than a real binary - these tests confirm the exact commands/XML
manipulation this module performs, not GDAL's own behavior.
"""

import json
import subprocess
import pytest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

from sigate.gateways import wmts_export


def test_wmts_source_string_without_style():
    s = wmts_export.wmts_source_string("https://data.geopf.fr/wmts", "SOME_LAYER", "PM")
    assert s == (
        "WMTS:https://data.geopf.fr/wmts?SERVICE=WMTS&VERSION=1.0.0&"
        "REQUEST=GetCapabilities,layer=SOME_LAYER,tilematrixset=PM"
    )


def test_wmts_source_string_with_style():
    s = wmts_export.wmts_source_string(
        "https://data.geopf.fr/wmts", "SOME_LAYER", "PM", style="normal"
    )
    assert s.endswith(",style=normal")


def test_wmts_source_string_uses_ampersand_when_caps_url_already_has_query():
    s = wmts_export.wmts_source_string("https://x/wmts?foo=bar", "L", "PM")
    assert "?foo=bar&SERVICE=WMTS" in s


def test_wmts_def_cache_filename_is_stable_and_lowercase():
    name = wmts_export.wmts_def_cache_filename(
        "GEOGRAPHICALGRIDSYSTEMS.MAPS.SCAN25TOUR.L93", "LAMB93_2.5m_3_16"
    )
    assert name == name.lower()
    assert name.startswith("wmts_def_")
    assert name.endswith(".xml")


def test_wmts_def_cache_filename_distinguishes_different_layers():
    a = wmts_export.wmts_def_cache_filename("LAYER_A", "PM")
    b = wmts_export.wmts_def_cache_filename("LAYER_B", "PM")
    assert a != b


def test_wmts_def_cache_filename_distinguishes_style():
    a = wmts_export.wmts_def_cache_filename("LAYER", "PM", style="normal")
    b = wmts_export.wmts_def_cache_filename("LAYER", "PM", style=None)
    assert a != b


def test_estimate_export_size_computes_correct_pixel_dimensions():
    """Matches the manual worked example: a 10km x 20km area at 0.2m
    resolution is 50,000 x 100,000 pixels."""
    estimate = wmts_export.estimate_export_size(
        bbox=(0.0, 0.0, 10_000.0, 20_000.0), resolution=0.2, band_count=3
    )
    assert estimate.width_px == 50_000
    assert estimate.height_px == 100_000
    assert estimate.raw_bytes == 50_000 * 100_000 * 3


def test_estimate_export_size_defaults_to_three_bands():
    estimate = wmts_export.estimate_export_size(
        bbox=(0.0, 0.0, 100.0, 100.0), resolution=1.0
    )
    assert estimate.raw_bytes == 100 * 100 * 3


def test_estimate_export_size_handles_bbox_given_in_either_corner_order():
    """bbox is (xmin, ymin, xmax, ymax), but callers work from real-world
    rectangles where min/max ordering per axis can't always be assumed -
    must not produce a negative or wrong pixel count either way."""
    forward = wmts_export.estimate_export_size(
        bbox=(0.0, 0.0, 100.0, 200.0), resolution=1.0
    )
    reversed_axes = wmts_export.estimate_export_size(
        bbox=(100.0, 200.0, 0.0, 0.0), resolution=1.0
    )
    assert forward.width_px == reversed_axes.width_px == 100
    assert forward.height_px == reversed_axes.height_px == 200


def test_wmts_source_string_with_tilematrix():
    s = wmts_export.wmts_source_string(
        "https://data.geopf.fr/wmts", "SOME_LAYER", "PM", tilematrix="18"
    )
    assert s.endswith(",tilematrix=18")


def test_wmts_source_string_omits_tilematrix_when_not_given():
    s = wmts_export.wmts_source_string("https://data.geopf.fr/wmts", "L", "PM")
    assert "tilematrix=" not in s


def test_wmts_def_cache_filename_distinguishes_tilematrix():
    coarse = wmts_export.wmts_def_cache_filename("LAYER", "PM", tilematrix="10")
    fine = wmts_export.wmts_def_cache_filename("LAYER", "PM", tilematrix="18")
    no_choice = wmts_export.wmts_def_cache_filename("LAYER", "PM")
    assert len({coarse, fine, no_choice}) == 3


def test_ensure_wmts_def_passes_tilematrix_through_to_the_source_string(tmp_path):
    calls = []

    def fake_run(cmd, check=True, capture_output=True, **kwargs):
        calls.append(cmd)
        _fake_gdal_translate_wmts_def(cmd)

    def_path = str(tmp_path / "wmts_def_test.xml")
    wmts_export.ensure_wmts_def(
        def_path,
        "https://x/wmts",
        gdal_config=[],
        max_connections=2,
        layer="L",
        tilematrixset="PM",
        tilematrix="18",
        run=fake_run,
    )
    assert "tilematrix=18" in calls[0][1]  # the built WMTS: connection string


def test_build_gdal_http_headers_config():
    assert wmts_export.build_gdal_http_headers_config("apikey", "secret") == [
        "--config",
        "GDAL_HTTP_HEADERS",
        "apikey: secret",
    ]


def _fake_gdal_translate_wmts_def(cmd, check=True, capture_output=True, **kwargs):
    """Stands in for a real `gdal_translate ... -of WMTS` call - writes a
    minimal, valid WMTS XML definition to the output path, the way the
    real GDAL tool would."""
    out_path = cmd[-3]  # [..., source_string, out_path, "-of", "WMTS"]
    root = ET.Element("GDAL_WMTS")
    ET.ElementTree(root).write(out_path)


def test_ensure_wmts_def_generates_once_and_sets_max_connections(tmp_path):
    calls = []

    def fake_run(cmd, check=True, capture_output=True, **kwargs):
        calls.append(cmd)
        _fake_gdal_translate_wmts_def(cmd)

    def_path = str(tmp_path / "wmts_def_test.xml")
    result = wmts_export.ensure_wmts_def(
        def_path,
        "https://x/wmts",
        gdal_config=[],
        max_connections=4,
        layer="L",
        tilematrixset="PM",
        run=fake_run,
    )

    assert result == def_path
    assert len(calls) == 1
    assert calls[0][0] == "gdal_translate"

    tree = ET.parse(def_path)
    assert tree.getroot().find("MaxConnections").text == "4"


def test_ensure_wmts_def_reuses_existing_file_without_regenerating(tmp_path):
    def_path = tmp_path / "wmts_def_test.xml"
    root = ET.Element("GDAL_WMTS")
    ET.SubElement(root, "MaxConnections").text = "2"
    ET.ElementTree(root).write(def_path)

    def run_should_not_be_called(cmd, check=True, capture_output=True):
        raise AssertionError("must not regenerate an already-existing definition")

    result = wmts_export.ensure_wmts_def(
        str(def_path),
        "https://x/wmts",
        gdal_config=[],
        max_connections=2,  # same as what's already there
        layer="L",
        tilematrixset="PM",
        run=run_should_not_be_called,
    )
    assert result == str(def_path)


def test_ensure_wmts_def_updates_max_connections_on_an_existing_file(tmp_path):
    """The cache file itself isn't regenerated, but its MaxConnections
    value must still track what's actually being asked for now, not
    stay frozen at whatever it was the first time."""
    def_path = tmp_path / "wmts_def_test.xml"
    root = ET.Element("GDAL_WMTS")
    ET.SubElement(root, "MaxConnections").text = "2"
    ET.ElementTree(root).write(def_path)

    def run_should_not_be_called(cmd, check=True, capture_output=True):
        raise AssertionError("must not regenerate an already-existing definition")

    wmts_export.ensure_wmts_def(
        str(def_path),
        "https://x/wmts",
        gdal_config=[],
        max_connections=8,  # different from what's already there
        layer="L",
        tilematrixset="PM",
        run=run_should_not_be_called,
    )

    tree = ET.parse(def_path)
    assert tree.getroot().find("MaxConnections").text == "8"


def test_ensure_wmts_def_logs_the_command_when_generating(tmp_path):
    def_path = str(tmp_path / "wmts_def_test.xml")
    logged = []

    wmts_export.ensure_wmts_def(
        def_path,
        "https://x/wmts",
        gdal_config=[],
        max_connections=2,
        layer="L",
        tilematrixset="PM",
        run=_fake_gdal_translate_wmts_def,
        log=logged.append,
    )
    assert len(logged) == 1
    assert logged[0].startswith("+ gdal_translate ")


def test_gdal_command_error_includes_real_stderr_not_the_generic_message():
    """Regression test for the actual reported failure ("Could not
    export the clipped area: Command '[...]' returned non-zero exit
    status 1.") - the real GDAL error text was always captured
    (capture_output=True) but never surfaced anywhere up the call
    chain. _run must now raise something whose message actually
    contains it."""
    import subprocess

    def failing_run(cmd, check=True, capture_output=True, **kwargs):
        raise subprocess.CalledProcessError(
            returncode=1,
            cmd=cmd,
            output=b"",
            stderr=b"ERROR 1: WMTS driver: no such TileMatrixSet 'PM'\n",
        )

    try:
        wmts_export._run(
            ["gdal", "raster", "clip", "in.xml", "out.tif"], run=failing_run
        )
        assert False, "expected GdalCommandError"
    except wmts_export.GdalCommandError as e:
        assert "no such TileMatrixSet" in str(e)
        assert "no such TileMatrixSet" in e.stderr


def test_gdal_command_error_falls_back_to_stdout_when_stderr_is_empty():
    """Some CLI tools write diagnostics to stdout instead of stderr -
    the real error text must still surface either way."""
    import subprocess

    def failing_run(cmd, check=True, capture_output=True, **kwargs):
        raise subprocess.CalledProcessError(
            returncode=1, cmd=cmd, output=b"diagnostic on stdout instead", stderr=b""
        )

    try:
        wmts_export._run(["gdal_translate"], run=failing_run)
        assert False, "expected GdalCommandError"
    except wmts_export.GdalCommandError as e:
        assert "diagnostic on stdout instead" in str(e)


# ------------------------------------------------- the tiled export


class FakeGdal:
    """Stands in for the GDAL tools: answers gdalinfo and gdaltransform, and
    writes the files gdal_translate and gdalbuildvrt would."""

    def __init__(
        self,
        width=10000,
        height=9000,
        bands=4,
        epsg="25833",
        fail_on_tile=None,
        scale=(1, 1),
    ):
        self.width, self.height, self.bands, self.epsg = width, height, bands, epsg
        self.fail_on_tile, self.scale = fail_on_tile, scale
        self.commands, self.tiles_written = [], 0
        self.warped = None  # (width, height) of the reprojected grid, once asked

    def __call__(self, cmd, **kwargs):
        self.commands.append(cmd)
        assert kwargs.get("timeout"), "every GDAL command has a timeout"
        tool = cmd[0]
        if tool == "gdalinfo":
            wkt = (
                'PROJCRS["x",BASEGEOGCRS["y",ID["EPSG",4258]],ID["EPSG",%s]]'
                % self.epsg
            )
            info = {
                "size": list(self.warped or (self.width, self.height)),
                "geoTransform": [1000.0, 10.0, 0.0, 100000.0, 0.0, -10.0],
                "bands": [{}] * self.bands,
                "coordinateSystem": {"wkt": wkt},
            }
            return SimpleNamespace(stdout=json.dumps(info).encode())
        if tool == "gdaltransform":
            # "reprojection": a scale per axis and a shift, undone on the way
            # back (an identity scale is shifted both ways)
            sx, sy = self.scale
            back = cmd[-1] == f"EPSG:{self.epsg}" and self.scale != (1, 1)

            def move(x, y):
                if back:
                    return (x - 1000) / sx, (y - 1000) / sy
                return x * sx + 1000, y * sy + 1000

            moved = [
                "%r %r 0" % move(float(x), float(y))
                for x, y in (
                    line.split()
                    for line in kwargs["input"].decode().split("\n")
                    if line
                )
            ]
            return SimpleNamespace(stdout=("\n".join(moved) + "\n").encode())
        if tool == "gdalwarp":
            te, tr = cmd.index("-te"), cmd.index("-tr")
            xmin, ymin, xmax, ymax = (float(v) for v in cmd[te + 1 : te + 5])
            self.warped = (
                round((xmax - xmin) / float(cmd[tr + 1])),
                round((ymax - ymin) / float(cmd[tr + 2])),
            )
            Path(cmd[-1]).write_bytes(b"warped")
        if tool == "gdal_translate":
            self.tiles_written += 1
            if self.tiles_written == self.fail_on_tile:
                raise subprocess.CalledProcessError(1, cmd, b"", b"server said no")
            Path(cmd[-1]).write_bytes(b"tile %d" % self.tiles_written)
        if tool == "gdalbuildvrt":
            vrt = Path(cmd[-1])
            listing = Path(cmd[cmd.index("-input_file_list") + 1]).read_text().split()
            vrt.write_text(
                "<VRTDataset>"
                + "".join(
                    '<SourceFilename relativeToVRT="1">%s</SourceFilename>'
                    % Path(t).relative_to(vrt.parent).as_posix()
                    for t in listing
                )
                + "</VRTDataset>"
            )
        if tool == "gdaladdo":
            vrt = next(c for c in cmd if c.endswith(".vrt"))
            Path(vrt + ".ovr").write_bytes(b"ovr")
        return SimpleNamespace(stdout=b"")

    def ran(self, tool):
        return [c for c in self.commands if c[0] == tool]


def export(tmp_path, gdal, bbox=(1000, 10000, 101000, 100000), **kwargs):
    return wmts_export.export_wmts_tiles(
        "source.xml", bbox, str(tmp_path / "area.vrt"), run=gdal, **kwargs
    )


def test_the_export_is_tiles_with_a_vrt_and_pyramids_over_them(tmp_path):
    gdal = FakeGdal()  # 10000 x 9000 pixels of 10 units from (1000, 100000)
    seen = []
    result = export(
        tmp_path, gdal, progress=lambda done, total: seen.append((done, total))
    )
    names = sorted(p.name for p in (tmp_path / "area_tiles").iterdir())
    assert names == [f"area_r{r:03d}_c{c:03d}.tif" for r in range(3) for c in range(3)]
    assert (result.width, result.height) == (10000, 9000) and len(
        result.tile_paths
    ) == 9
    assert (tmp_path / "area.vrt").is_file() and (tmp_path / "area.vrt.ovr").is_file()
    assert seen[0] == (1, 9) and seen[-1] == (9, 9)
    assert not [
        p for p in tmp_path.iterdir() if p.name.startswith(".")
    ]  # no work folder left
    windows = [
        c[c.index("-srcwin") + 1 : c.index("-srcwin") + 5]
        for c in gdal.ran("gdal_translate")
    ]
    assert windows[0] == ["0", "0", "4096", "4096"]
    assert windows[-1] == [
        "8192",
        "8192",
        "1808",
        "808",
    ]  # the last one is what remains


def test_rgba_tiles_are_jpeg_with_alpha_as_a_mask(tmp_path):
    gdal = FakeGdal(width=100, height=100)
    export(tmp_path, gdal)
    command = gdal.ran("gdal_translate")[0]
    assert (
        "-mask" in command
        and "COMPRESS=JPEG" in command
        and "GDAL_TIFF_INTERNAL_MASK" in command
    )
    assert not gdal.ran("gdaladdo")  # too small to need pyramids
    assert not gdal.ran("gdaltransform")  # no other CRS given


def test_a_single_band_source_is_written_losslessly(tmp_path):
    gdal = FakeGdal(width=100, height=100, bands=1)
    export(tmp_path, gdal)
    command = gdal.ran("gdal_translate")[0]
    assert (
        "COMPRESS=DEFLATE" in command
        and "COMPRESS=JPEG" not in command
        and "-mask" not in command
    )


def test_a_bbox_in_another_crs_is_reprojected_first(tmp_path):
    gdal = FakeGdal()
    result = export(tmp_path, gdal, bbox=(0, 9000, 1000, 10000), bbox_crs="EPSG:4326")
    assert gdal.ran("gdaltransform")[0][1:] == [
        "-s_srs",
        "EPSG:4326",
        "-t_srs",
        "EPSG:25833",
    ]
    assert (result.width, result.height) == (100, 100)
    same = FakeGdal()
    export(tmp_path, same, bbox=(1000, 10000, 2000, 11000), bbox_crs="epsg:25833")
    assert not same.ran("gdaltransform")


def test_the_window_is_whole_pixels_cut_to_the_source():
    grid = wmts_export.SourceGrid(100, 100, 0.0, 1000.0, 10.0, -10.0, 4, "EPSG:1")
    assert wmts_export.pixel_window(grid, (15, 905, 25, 985)) == (1, 1, 2, 9)
    assert wmts_export.pixel_window(grid, (-500, -500, 5000, 5000)) == (0, 0, 100, 100)
    with pytest.raises(wmts_export.ExportAreaError):
        wmts_export.pixel_window(grid, (2000, 2000, 3000, 3000))


def test_a_failed_tile_keeps_the_earlier_export(tmp_path):
    export(tmp_path, FakeGdal(width=5000, height=100))
    before = {p.name: p.read_bytes() for p in (tmp_path / "area_tiles").iterdir()}
    vrt = (tmp_path / "area.vrt").read_text()
    with pytest.raises(wmts_export.GdalCommandError, match="server said no"):
        export(tmp_path, FakeGdal(width=5000, height=100, fail_on_tile=2))
    assert {
        p.name: p.read_bytes() for p in (tmp_path / "area_tiles").iterdir()
    } == before
    assert (tmp_path / "area.vrt").read_text() == vrt
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".")]


def test_cancelling_keeps_nothing_new(tmp_path):
    asked = []
    with pytest.raises(wmts_export.ExportCancelled):
        export(
            tmp_path,
            FakeGdal(),
            should_continue=lambda: asked.append(1) or len(asked) <= 2,
        )
    assert list(tmp_path.iterdir()) == []


def test_a_smaller_export_of_the_same_name_removes_only_its_own_old_tiles(tmp_path):
    export(tmp_path, FakeGdal(width=9000, height=100))
    (tmp_path / "area_tiles" / "mine.tif").write_bytes(b"the user's own file")
    export(tmp_path, FakeGdal(width=100, height=100))
    assert sorted(p.name for p in (tmp_path / "area_tiles").iterdir()) == [
        "area_r000_c000.tif",
        "mine.tif",
    ]


# ------------------------------------------------- another output CRS


def test_another_crs_is_warped_once_and_then_tiled(tmp_path):
    gdal = FakeGdal(scale=(0.001, 0.0002))  # x and y stretch differently
    # the box in the output CRS, as the tab gives it: 500 by 400 source pixels
    result = export(
        tmp_path,
        gdal,
        bbox=(1001.0, 1010.0, 1006.0, 1010.8),
        bbox_crs="EPSG:4326",
        dst_crs="EPSG:4326",
    )
    warp = gdal.ran("gdalwarp")
    assert len(warp) == 1
    command = warp[0]
    assert command[command.index("-t_srs") + 1] == "EPSG:4326"
    te = command.index("-te")
    assert command[te + 1 : te + 5] == ["1001.0", "1010.0", "1006.0", "1010.8"]
    # one source pixel of 10 units, stretched by each axis's own factor
    tr = command.index("-tr")
    assert (float(command[tr + 1]), float(command[tr + 2])) == pytest.approx(
        (0.01, 0.002)
    )
    assert "-dstalpha" not in command  # the source already has alpha
    # tiles are cut from the reprojected grid, not from the source
    assert (result.width, result.height) == (500, 400)
    assert gdal.ran("gdal_translate")[0][-2].endswith("reprojected.vrt")


def test_the_sources_own_crs_needs_no_warp(tmp_path):
    gdal = FakeGdal(width=100, height=100)
    export(tmp_path, gdal, dst_crs="epsg:25833")
    assert not gdal.ran("gdalwarp")


def test_rgb_without_alpha_gets_one_when_reprojected(tmp_path):
    gdal = FakeGdal(bands=3)
    export(tmp_path, gdal, bbox=(1000, 10000, 2000, 11000), dst_crs="EPSG:3413")
    assert "-dstalpha" in gdal.ran("gdalwarp")[0]


def test_a_crs_that_stretches_the_area_without_bound_is_refused(tmp_path):
    class Stretching(FakeGdal):
        def __call__(self, cmd, **kwargs):
            answer = super().__call__(cmd, **kwargs)
            if cmd[0] == "gdaltransform" and len(kwargs["input"].split(b"\n")) > 10:
                # the box explodes while one pixel at the centre stays small
                return SimpleNamespace(stdout=b"0 0 0\n1e12 1e12 0\n" * 22)
            return answer

    with pytest.raises(wmts_export.ExportAreaError, match="distorts"):
        export(tmp_path, Stretching(), dst_crs="EPSG:3413")
    assert list(tmp_path.iterdir()) == []


def test_a_point_with_no_position_in_the_crs_is_refused():
    def run(cmd, **kwargs):
        return SimpleNamespace(stdout=b"transformation failed.\n" * 44)

    with pytest.raises(wmts_export.ExportAreaError, match="cannot be expressed"):
        wmts_export.transform_bbox((0, 0, 1, 1), "EPSG:4326", "EPSG:32601", run=run)
