"""Tests for WCS (gateways.wcs and the API on top of it): no Qt, no QGIS, no network."""

import json
from pathlib import Path

import pytest

from sigate.api import (
    CoverageTooLarge,
    InvalidRequest,
    ProtocolNotSupported,
    ServiceError,
    SigateApi,
)
from sigate.api.__main__ import main as cli_main
from sigate.api import uris
from sigate.gateways import wcs
from sigate.sources.store import GatewayConfig, SourceConfig

BASE = "https://wcs.test/geoserver/ows"
NAME = "ws:density"

CAPABILITIES = b"""<?xml version="1.0" encoding="UTF-8"?>
<wcs:WCS_Capabilities version="1.0.0" xmlns:wcs="http://www.opengis.net/wcs"
 xmlns:gml="http://www.opengis.net/gml" xmlns:xlink="http://www.w3.org/1999/xlink">
<wcs:ContentMetadata>
<wcs:CoverageOfferingBrief>
 <wcs:description>Generated from GeoTIFF</wcs:description>
 <wcs:name>ws:density</wcs:name><wcs:label>Air density</wcs:label>
 <wcs:lonLatEnvelope srsName="urn:ogc:def:crs:OGC:1.3:CRS84">
  <gml:pos>-35.5 59.25</gml:pos><gml:pos>-0.5 70.0</gml:pos></wcs:lonLatEnvelope>
 <wcs:keywords><wcs:keyword>wind</wcs:keyword><wcs:keyword>WCS</wcs:keyword></wcs:keywords>
</wcs:CoverageOfferingBrief>
<wcs:CoverageOfferingBrief>
 <wcs:name>ws:cover</wcs:name><wcs:label>Land cover</wcs:label>
</wcs:CoverageOfferingBrief>
</wcs:ContentMetadata></wcs:WCS_Capabilities>"""

# A 1000 x 800 pixel coverage of 100 m pixels: x 0..100000, y 0..80000.
DESCRIPTION = b"""<?xml version="1.0" encoding="UTF-8"?>
<wcs:CoverageDescription xmlns:wcs="http://www.opengis.net/wcs" xmlns:gml="http://www.opengis.net/gml"
 version="1.0.0"><wcs:CoverageOffering>
 <wcs:description>Generated from GeoTIFF</wcs:description>
 <wcs:name>ws:density</wcs:name><wcs:label>Air density, 50 m</wcs:label>
 <wcs:lonLatEnvelope srsName="urn:ogc:def:crs:OGC:1.3:CRS84">
  <gml:pos>-35.5 59.25</gml:pos><gml:pos>-0.5 70.0</gml:pos></wcs:lonLatEnvelope>
 <wcs:domainSet><wcs:spatialDomain>
  <gml:Envelope srsName="EPSG:3057"><gml:pos>0 0</gml:pos><gml:pos>100000 80000</gml:pos></gml:Envelope>
  <gml:RectifiedGrid dimension="2" srsName="EPSG:3057"><gml:limits><gml:GridEnvelope>
   <gml:low>0 0</gml:low><gml:high>999 799</gml:high></gml:GridEnvelope></gml:limits>
   <gml:axisName>X</gml:axisName><gml:axisName>Y</gml:axisName>
   <gml:origin><gml:pos>50 79950</gml:pos></gml:origin>
   <gml:offsetVector>100.0 0.0</gml:offsetVector><gml:offsetVector>0.0 -100.0</gml:offsetVector>
  </gml:RectifiedGrid></wcs:spatialDomain></wcs:domainSet>
 <wcs:rangeSet><wcs:RangeSet><wcs:name>density</wcs:name><wcs:axisDescription><wcs:AxisDescription>
  <wcs:name>Band</wcs:name><wcs:values><wcs:singleValue>1</wcs:singleValue></wcs:values>
 </wcs:AxisDescription></wcs:axisDescription></wcs:RangeSet></wcs:rangeSet>
 <wcs:supportedCRSs><wcs:requestResponseCRSs>EPSG:3057</wcs:requestResponseCRSs></wcs:supportedCRSs>
 <wcs:supportedFormats nativeFormat="GeoTIFF"><wcs:formats>GIF</wcs:formats>
  <wcs:formats>GeoTIFF</wcs:formats><wcs:formats>PNG</wcs:formats></wcs:supportedFormats>
 <wcs:supportedInterpolations default="nearest neighbor">
  <wcs:interpolationMethod>nearest neighbor</wcs:interpolationMethod>
  <wcs:interpolationMethod>bilinear</wcs:interpolationMethod></wcs:supportedInterpolations>
</wcs:CoverageOffering></wcs:CoverageDescription>"""

EXCEPTION = b"""<ServiceExceptionReport version="1.2.0" xmlns="http://www.opengis.net/ogc">
<ServiceException code="InvalidParameterValue">Could not find coverage ws:nope</ServiceException>
</ServiceExceptionReport>"""

RASTER = b"II*\x00" + b"\x01" * 200  # starts like a TIFF; the content does not matter


class Server:
    """A WCS that records the requests it receives."""

    def __init__(self, coverage_reply=RASTER):
        self.urls = []
        self.coverage_reply = coverage_reply

    def __call__(self, url):
        self.urls.append(url)
        low = url.lower()
        if "request=getcapabilities" in low:
            return CAPABILITIES
        if "request=describecoverage" in low:
            return EXCEPTION if "nope" in low else DESCRIPTION
        if "request=getcoverage" in low:
            return self.coverage_reply
        raise AssertionError(f"unexpected request {url}")


def make_session(server=None):
    server = server or Server()
    api = SigateApi(fetch=server)
    api.registry.save_source(
        SourceConfig(
            key="demo_is",
            display_name="Demo (Iceland)",
            country="Iceland",
            gateways=[GatewayConfig("wcs", BASE)],
        )
    )
    return api.connect("demo_is:wcs:0"), server


# ------------------------------------------------------------------ gateway


def test_capabilities_list_the_coverages():
    found = wcs.wcs_get_capabilities(BASE, fetch=Server())
    assert [c.name for c in found] == ["ws:density", "ws:cover"]
    first = found[0]
    assert first.title == "Air density"
    assert first.bbox_wgs84 == (-35.5, 59.25, -0.5, 70.0)
    assert first.keywords == ("wind", "WCS")
    assert found[1].bbox_wgs84 is None and found[1].title == "Land cover"


def test_the_description_gives_grid_resolution_crs_and_formats():
    d = wcs.wcs_describe_coverage(BASE, NAME, fetch=Server())
    assert d.native_crs == "EPSG:3057" and d.crs == ("EPSG:3057",)
    assert d.bbox == (0, 0, 100000, 80000)
    assert (d.width, d.height) == (1000, 800)
    assert d.resolution == (100.0, 100.0)
    assert d.bands == ("1",)
    assert d.formats == ("GIF", "GeoTIFF", "PNG") and d.native_format == "GeoTIFF"
    assert "bilinear" in d.interpolations


def test_a_service_exception_is_raised_not_parsed_as_an_empty_answer():
    with pytest.raises(wcs.WcsServerException, match="Could not find coverage"):
        wcs.wcs_describe_coverage(BASE, "ws:nope", fetch=Server())
    with pytest.raises(wcs.WcsServerException):
        wcs.wcs_get_coverage("https://x.test/?", fetch=lambda u: EXCEPTION)


def test_the_getcoverage_url_and_its_checks():
    url = wcs.wcs_build_getcoverage_url(
        BASE + "?map=x", NAME, "EPSG:3057", (1, 2, 3, 4), 10, 20, "GeoTIFF"
    )
    assert "map=x" in url and "REQUEST=GetCoverage" in url and "VERSION=1.0.0" in url
    assert "COVERAGE=ws%3Adensity" in url and "WIDTH=10" in url and "HEIGHT=20" in url
    assert "BBOX=1.0%2C2.0%2C3.0%2C4.0" in url
    for bad in (
        dict(crs="", bbox=(1, 2, 3, 4), width=1, height=1),
        dict(crs="EPSG:1", bbox=(3, 2, 1, 4), width=1, height=1),
        dict(crs="EPSG:1", bbox=(1, 2, 3, 4), width=0, height=1),
    ):
        with pytest.raises(wcs.WcsRequestError):
            wcs.wcs_build_getcoverage_url(BASE, NAME, fmt="GeoTIFF", **bad)


def test_format_choice_and_file_extension():
    assert wcs.choose_format(["GIF", "GeoTIFF", "PNG"]) == "GeoTIFF"
    assert wcs.choose_format(["PNG", "image/tiff"]) == "image/tiff"
    assert wcs.choose_format(["PNG", "GIF"]) == "PNG"
    assert wcs.choose_format(["GIF", "GeoTIFF"], "geotiff") == "GeoTIFF"
    with pytest.raises(wcs.WcsRequestError):
        wcs.choose_format(["GIF"], "netcdf")
    with pytest.raises(wcs.WcsRequestError):
        wcs.choose_format([])
    assert [wcs.file_extension(f) for f in ("GeoTIFF", "image/png", "JPEG", "x")] == [
        "tif",
        "png",
        "jpg",
        "bin",
    ]


# ---------------------------------------------------------------------- API


def test_a_wcs_connection_lists_coverages_in_the_common_shape():
    session, _ = make_session()
    layers = session.layers()
    assert [layer.name for layer in layers] == ["ws:density", "ws:cover"]
    assert layers[0].protocol == "wcs" and layers[0].kind == "coverage"
    assert layers[0].extra["bbox_wgs84"] == "-35.5,59.25,-0.5,70.0"
    assert session.find("density")[0].name == NAME
    assert session.info().protocol == "wcs" and session.info().layer_count == 2


def test_describe_coverage_is_read_once():
    session, server = make_session()
    d = session.describe_coverage(NAME)
    assert d.native_crs == "EPSG:3057" and d.resolution == (100.0, 100.0)
    assert session.describe_coverage(NAME) is d
    assert sum("describecoverage" in u.lower() for u in server.urls) == 1
    assert d.to_dict()["formats"] == ("GIF", "GeoTIFF", "PNG")
    json.dumps(d.to_dict())


def test_describe_coverage_refuses_a_layer_that_is_not_a_coverage():
    api = SigateApi(fetch=lambda u: b"")
    session = api.connect("kartverket_no:wmts_wms:0")
    with pytest.raises((ProtocolNotSupported, ServiceError, KeyError)):
        session.describe_coverage("anything")


def test_download_writes_the_cut_it_describes(tmp_path):
    session, server = make_session()
    out = tmp_path / "sub" / "density.tif"
    r = session.download_coverage(
        NAME, out, bbox=(10000, 20000, 30000, 40000), resolution=500
    )
    assert out.read_bytes() == RASTER and not list(out.parent.glob("*.part"))
    assert (r.width, r.height) == (40, 40) and r.crs == "EPSG:3057"
    assert r.bbox == (10000.0, 20000.0, 30000.0, 40000.0) and r.format == "GeoTIFF"
    assert r.size_bytes == len(RASTER) and r.path == str(out)
    request = server.urls[-1]
    assert request == r.url and "WIDTH=40" in request and "FORMAT=GeoTIFF" in request


def test_the_native_pixel_size_is_the_default_and_the_bbox_is_clipped(tmp_path):
    session, _ = make_session()
    r = session.download_coverage(
        NAME, tmp_path / "a.tif", bbox=(-5000, -5000, 20000, 10000)
    )
    assert r.bbox == (0.0, 0.0, 20000.0, 10000.0)
    assert (r.width, r.height) == (200, 100)


def test_the_whole_coverage_by_size(tmp_path):
    session, _ = make_session()
    r = session.download_coverage(NAME, tmp_path / "w.tif", size=(50, 40))
    assert r.bbox == (0.0, 0.0, 100000.0, 80000.0) and (r.width, r.height) == (50, 40)


def test_coverage_cut_previews_the_download_without_downloading():
    session, server = make_session()
    cut = session.coverage_cut(NAME, bbox=(-5000, -5000, 20000, 10000), resolution=250)
    assert cut.crs == "EPSG:3057" and cut.format == "GeoTIFF"
    assert cut.bbox == (0.0, 0.0, 20000.0, 10000.0)
    assert (cut.width, cut.height, cut.pixels) == (80, 40, 3200)
    assert cut.to_dict()["width"] == 80
    assert not any("getcoverage" in u.lower() for u in server.urls)
    with pytest.raises(CoverageTooLarge):
        session.coverage_cut(NAME, max_pixels=10)
    assert session.coverage_cut(NAME, max_pixels=None).pixels == 800_000


def test_too_many_pixels_is_refused_before_any_request(tmp_path):
    session, server = make_session()
    with pytest.raises(CoverageTooLarge, match="max_pixels"):
        session.download_coverage(NAME, tmp_path / "big.tif", max_pixels=1000)
    assert not any("getcoverage" in u.lower() for u in server.urls)
    assert not (tmp_path / "big.tif").exists()
    # the limit can be raised on purpose
    r = session.download_coverage(NAME, tmp_path / "big.tif", max_pixels=800_000)
    assert (r.width, r.height) == (1000, 800)


@pytest.mark.parametrize(
    "arguments, message",
    [
        (dict(crs="EPSG:4326", bbox=(0, 0, 1, 1), resolution=1), "does not offer"),
        (dict(bbox=(200000, 0, 300000, 10), resolution=100), "outside the coverage"),
        (dict(bbox=(5, 5, 1, 1)), "min < max"),
        (dict(resolution=-1), "positive"),
        (dict(size=(0, 5)), "positive"),
        (dict(format="netcdf"), "does not offer the format"),
    ],
)
def test_impossible_requests_are_refused_clearly(tmp_path, arguments, message):
    session, server = make_session()
    with pytest.raises(InvalidRequest, match=message):
        session.download_coverage(NAME, tmp_path / "x.tif", **arguments)
    assert not any("getcoverage" in u.lower() for u in server.urls)


def test_a_service_exception_leaves_no_file(tmp_path):
    session, _ = make_session(Server(coverage_reply=EXCEPTION))
    with pytest.raises(ServiceError, match="Could not find coverage"):
        session.download_coverage(NAME, tmp_path / "x.tif", size=(10, 10))
    assert list(tmp_path.iterdir()) == []


def test_layer_source_gives_the_qgis_wcs_string():
    session, _ = make_session()
    source = session.layer_source(session.layer(NAME))
    assert source.provider == "wcs" and source.kind == "raster"
    assert source.uri == f" dpiMode='7' identifier='{NAME}' url='{BASE}'"
    assert source.name == "Air density"
    assert uris.wcs_uri(BASE, NAME) == source.uri
    with pytest.raises(ValueError):
        uris.wcs_uri("", NAME)


def test_the_seeded_iceland_source_has_a_wcs_connection():
    ids = [c.id for c in SigateApi().connections(protocol="wcs")]
    assert "lmi_is:wcs:0" in ids


# ---------------------------------------------------------------------- CLI


def test_the_command_line_describes_and_downloads(tmp_path, capsys, monkeypatch):
    server = Server()
    monkeypatch.setattr(
        "sigate.api.__main__.SigateApi", lambda *a, **k: _api_with(server)
    )
    assert cli_main(["coverage", "demo_is:wcs:0", NAME]) == 0
    assert json.loads(capsys.readouterr().out)["native_crs"] == "EPSG:3057"
    target = tmp_path / "c.tif"
    code = cli_main(
        [
            "download-coverage",
            "demo_is:wcs:0",
            NAME,
            str(target),
            "--bbox",
            "0",
            "0",
            "10000",
            "10000",
            "--resolution",
            "1000",
        ]
    )
    assert code == 0 and target.read_bytes() == RASTER
    assert json.loads(capsys.readouterr().out)["width"] == 10
    code = cli_main(
        ["download-coverage", "demo_is:wcs:0", NAME, str(tmp_path / "d.tif")]
    )
    assert code == 0  # 1000 x 800 = 800,000 pixels is within the default limit
    code = cli_main(
        [
            "download-coverage",
            "demo_is:wcs:0",
            NAME,
            str(tmp_path / "e.tif"),
            "--max-pixels",
            "10",
        ]
    )
    assert code == 1 and "max_pixels" in capsys.readouterr().err


def _api_with(server):
    api = SigateApi(fetch=server)
    api.registry.save_source(
        SourceConfig(
            key="demo_is",
            display_name="Demo (Iceland)",
            country="Iceland",
            gateways=[GatewayConfig("wcs", BASE)],
        )
    )
    return api


def test_the_wcs_modules_do_not_import_qt():
    import ast

    root = Path(__file__).resolve().parents[1]
    for path in (root / "gateways" / "wcs.py", root / "api" / "coverage.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            assert not [
                n for n in names if n.split(".")[0] in ("qgis", "PyQt5", "PyQt6")
            ]


def test_human_size():
    from sigate.controllers import human_size

    assert human_size(200) == "800 B"
    assert human_size(40_000) == "160.0 kB"
    assert human_size(25_000_000) == "100.0 MB"
    assert human_size(300_000_000) == "1.2 GB"
