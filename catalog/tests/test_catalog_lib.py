"""Tests for catalog/catalog_lib.py and the sibling patterns - pure Python.

Run: python3 -m pytest catalog/tests -q
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import build_catalog  # noqa: E402
import catalog_lib as lib  # noqa: E402

WMS = b"""<WMS_Capabilities version="1.3.0" xmlns="http://www.opengis.net/wms">
<Service><Name>WMS</Name><Title>Demo WMS</Title><Abstract>About it</Abstract>
<KeywordList><Keyword>slope</Keyword><Keyword>relief</Keyword></KeywordList>
<ContactInformation><ContactPersonPrimary><ContactOrganization>Agency</ContactOrganization></ContactPersonPrimary>
<ContactElectronicMailAddress>a@b.test</ContactElectronicMailAddress></ContactInformation>
<Fees>none</Fees><AccessConstraints>CC BY 4.0</AccessConstraints></Service>
<Capability><Layer><Title>Root</Title><CRS>EPSG:2056</CRS><CRS>EPSG:4326</CRS>
<EX_GeographicBoundingBox><westBoundLongitude>5</westBoundLongitude><eastBoundLongitude>10</eastBoundLongitude>
<southBoundLatitude>45</southBoundLatitude><northBoundLatitude>48</northBoundLatitude></EX_GeographicBoundingBox>
<Layer queryable="1"><Name>a</Name><Title>A</Title><CRS>EPSG:3857</CRS><Style><Name>s</Name></Style></Layer>
<Layer><Title>Group</Title><Layer><Name>b</Name><Title>B</Title></Layer></Layer>
</Layer></Capability></WMS_Capabilities>"""

WMTS_NO_PROVIDER = b"""<Capabilities xmlns="http://www.opengis.net/wmts/1.0" xmlns:ows="http://www.opengis.net/ows/1.1" version="1.0.0">
<Contents><Layer><ows:Title>T</ows:Title><ows:Identifier>lay</ows:Identifier>
<Style><ows:Identifier>default</ows:Identifier></Style>
<TileMatrixSetLink><TileMatrixSet>EPSG:3857</TileMatrixSet></TileMatrixSetLink></Layer></Contents></Capabilities>"""


def test_parse_wms_reads_service_metadata_and_inherits_crs_and_bbox():
    meta, layers = lib.parse_wms(ET.fromstring(WMS))
    assert meta["title"] == "Demo WMS"
    assert meta["keywords"] == "slope; relief"
    assert meta["fees"] == "none" and meta["access_constraints"] == "CC BY 4.0"
    assert meta["provider_name"] == "Agency" and meta["contact_email"] == "a@b.test"
    by_name = {l["name"]: l for l in layers}
    assert set(by_name) == {"a", "b"}
    assert by_name["a"]["crs"] == "EPSG:2056,EPSG:4326,EPSG:3857"
    assert by_name["b"]["crs"] == "EPSG:2056,EPSG:4326"
    assert by_name["a"]["bbox"] == "5,45,10,48" == by_name["b"]["bbox"]
    assert by_name["a"]["queryable"] == 1 and by_name["a"]["styles"] == 1
    assert by_name["b"]["path"] == "Root / Group"  # full group path, root included


def test_parse_wmts_without_a_service_provider_block_does_not_crash():
    """Slovakia's, ČÚZK's and PDOK's WMTS have no ServiceProvider element; the
    contact reader once failed on that and the services looked broken."""
    meta, layers = lib.parse_wmts(ET.fromstring(WMTS_NO_PROVIDER))
    assert meta["provider_name"] == ""
    assert [l["name"] for l in layers] == ["lay"]
    assert layers[0]["crs"] == "EPSG:3857" and layers[0]["styles"] == 1


def test_parse_arcgis_builds_group_paths_and_flags_groups():
    data = {
        "currentVersion": 11.5,
        "layers": [
            {"id": 0, "name": "Group", "parentLayerId": -1, "subLayerIds": [1]},
            {"id": 1, "name": "Leaf", "parentLayerId": 0, "subLayerIds": None},
        ],
        "supportedExtensions": "WMSServer, WFSServer",
    }
    meta, layers = lib.parse_arcgis(data)
    leaf = next(l for l in layers if l["name"] == "1")
    assert leaf["path"] == "Group" and leaf["queryable"] == 1
    assert next(l for l in layers if l["name"] == "0")["queryable"] == 0
    assert meta["supported_extensions"] == "WMSServer, WFSServer"


def test_detect_ogc_tells_services_and_errors_apart():
    assert lib.detect_ogc(ET.fromstring(WMS)) == "WMS"
    assert lib.detect_ogc(ET.fromstring(WMTS_NO_PROVIDER)) == "WMTS"
    assert lib.detect_ogc(ET.fromstring(b"<ServiceExceptionReport/>")) == "ERROR"


def test_capabilities_url_leaves_static_files_alone_and_adds_service_parameters():
    assert lib.capabilities_url(
        "https://x.test/a/WMTSCapabilities.xml", "WMTS"
    ).endswith(".xml")
    u = lib.capabilities_url("https://x.test/ows?MAP=/a.map", "WFS")
    assert "MAP=" in u and "SERVICE=WFS" in u and "REQUEST=GetCapabilities" in u


def protocols(cands):
    return sorted({p for p, _ in cands})


def test_geoserver_workspace_url_suggests_the_global_endpoint_and_other_protocols():
    cands = build_catalog.sibling_candidates("https://x.test/geoserver/ws/wms", "WMS")
    urls = {u for _, u in cands}
    assert "https://x.test/geoserver/ws/ows" in urls
    assert "https://x.test/geoserver/ows" in urls  # whole-server endpoint
    assert "https://x.test/geoserver/ws/gwc/service/wmts" in urls
    assert ("WMS", "https://x.test/geoserver/ws/wms") not in cands  # not itself


def test_arcgis_map_server_url_suggests_wms_wfs_wmts_and_rest():
    cands = build_catalog.sibling_candidates(
        "https://x.test/arcgis/services/Folder/Svc/MapServer/WMSServer", "WMS"
    )
    assert protocols(cands) == ["ARCGIS_REST", "WFS", "WMTS"] or protocols(cands) == [
        "ARCGIS_REST",
        "WFS",
        "WMS",
        "WMTS",
    ]
    assert (
        "WFS",
        "https://x.test/arcgis/services/Folder/Svc/MapServer/WFSServer",
    ) in cands
    assert (
        "ARCGIS_REST",
        "https://x.test/arcgis/rest/services/Folder/Svc/MapServer",
    ) in cands
    assert (
        "WMTS",
        "https://x.test/arcgis/rest/services/Folder/Svc/MapServer/WMTS/1.0.0/WMTSCapabilities.xml",
    ) in cands


def test_qgis_server_project_url_suggests_the_other_ogc_services():
    cands = build_catalog.sibling_candidates("https://x.test/ows/public/proj", "WMS")
    assert protocols(cands) == ["WFS", "WMTS"]


def test_static_capabilities_files_have_no_pattern_siblings():
    assert build_catalog.sibling_candidates("https://x.test/wmts_a.xml", "WMTS") == []


def test_arcgis_directory_root_is_found_for_rest_and_service_urls():
    f = build_catalog.arcgis_directory_root
    assert (
        f("https://h.test/arcgis/rest/services/A/B/MapServer")
        == "https://h.test/arcgis/rest/services"
    )
    assert (
        f("https://h.test/server/services/A/MapServer/WMSServer")
        == "https://h.test/server/rest/services"
    )
    assert f("https://h.test/geoserver/ows") is None


WMS_RICH = b"""<WMS_Capabilities version="1.3.0" xmlns="http://www.opengis.net/wms" xmlns:xlink="http://www.w3.org/1999/xlink">
<Service><Name>WMS</Name><Title>Rich</Title></Service>
<Capability><Layer><Title>Root</Title>
<Attribution><Title>Agency (c) 2026</Title></Attribution>
<MaxScaleDenominator>50000</MaxScaleDenominator>
<Layer><Name>slope</Name><Title>Slope</Title><MinScaleDenominator>1000</MinScaleDenominator>
<Dimension name="time" units="ISO8601">2020,2024</Dimension>
<Style><Name>deg</Name><Title>Degrees</Title><LegendURL><OnlineResource xlink:href="http://x.test/legend.png"/></LegendURL></Style>
</Layer></Layer></Capability></WMS_Capabilities>"""


def test_parse_wms_collects_inherited_scale_hints_attribution_styles_and_dimensions():
    _, layers = lib.parse_wms(ET.fromstring(WMS_RICH))
    props = layers[0]["props"]
    assert props["min_scale"] == "1000" and props["max_scale"] == "50000"
    assert props["attribution"] == "Agency (c) 2026"
    assert props["dimensions"] == ["time:2020,2024"]
    assert props["styles"] == [("deg", "Degrees")]
    assert props["legend_url"] == "http://x.test/legend.png"


def test_parse_wmts_collects_tile_matrix_sets_and_styles():
    _, layers = lib.parse_wmts(ET.fromstring(WMTS_NO_PROVIDER))
    assert layers[0]["props"]["tile_matrix_sets"] == ["EPSG:3857"]
    assert layers[0]["props"]["styles"] == [("default", "")]
