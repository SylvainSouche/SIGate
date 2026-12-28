"""Tests for sigate.api - the headless SIGate API (no Qt, no QGIS, no network)."""

import ast
import json
from pathlib import Path

import pytest

from sigate.api import (
    ConnectionNotFound,
    ProtocolNotSupported,
    ReadOnlyConnection,
    ServiceError,
    SigateApi,
)
from sigate.api.__main__ import main as cli_main
from sigate.sources.store import GatewayConfig, SourceConfig

WMS = b"""<WMS_Capabilities version="1.3.0" xmlns="http://www.opengis.net/wms">
<Service><Name>WMS</Name><Title>Demo</Title></Service>
<Capability><Request><GetMap><Format>image/png</Format></GetMap></Request>
<Layer><Title>Root</Title><CRS>EPSG:2056</CRS><CRS>EPSG:4326</CRS>
<Layer queryable="1"><Name>slope</Name><Title>Slope</Title><Style><Name>deg</Name></Style></Layer>
<Layer><Name>aspect</Name><Title>Aspect</Title></Layer>
</Layer></Capability></WMS_Capabilities>"""

WFS = b"""<wfs:WFS_Capabilities version="2.0.0" xmlns:wfs="http://www.opengis.net/wfs/2.0"
 xmlns:ows="http://www.opengis.net/ows/1.1"><wfs:FeatureTypeList>
<wfs:FeatureType><wfs:Name>ns:roads</wfs:Name><wfs:Title>Roads</wfs:Title>
<wfs:DefaultCRS>urn:ogc:def:crs:EPSG::2154</wfs:DefaultCRS></wfs:FeatureType>
</wfs:FeatureTypeList></wfs:WFS_Capabilities>"""

ARCGIS = json.dumps(
    {
        "layers": [
            {"id": 0, "name": "AVALANCHE", "parentLayerId": -1, "subLayerIds": [1]},
            {"id": 1, "name": "Documented", "parentLayerId": 0, "subLayerIds": None},
        ],
        "capabilities": "Map,Query",
        "maxRecordCount": 2000,
        "spatialReference": {"wkid": 2154},
    }
).encode()

SEED = [
    SourceConfig(
        key="demo_fr",
        display_name="Demo Agency (France)",
        country="France",
        organisation="Demo Agency",
        gateways=[
            GatewayConfig(
                "wmts_wms", "https://demo.test/wms", extra={"service": "wms"}
            ),
            GatewayConfig("wfs", "https://demo.test/wfs"),
            GatewayConfig(
                "arcgis_rest", "https://demo.test/arcgis/rest/services/x/MapServer"
            ),
            GatewayConfig("stac", "https://demo.test/stac"),
        ],
    ),
    SourceConfig(
        key="demo_ch",
        display_name="Kanton Demo (Switzerland)",
        country="Switzerland",
        gateways=[GatewayConfig("wmts_wms", "https://kanton.test/wms")],
    ),
]


WFS_HITS = b"""<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0"
 numberMatched="3" numberReturned="0"/>"""
WFS_CSV = b"FID,cleabs,name,url_mnt\nf1,A1,One,https://x.test/a.laz\nf2,A2,Two,\n"
ARCGIS_LAYER = json.dumps(
    {
        "id": 1,
        "name": "Documented",
        "geometryType": "esriGeometryPolygon",
        "fields": [
            {"name": "OBJECTID", "type": "esriFieldTypeOID"},
            {"name": "NAME", "type": "esriFieldTypeString"},
        ],
        "objectIdField": "OBJECTID",
    }
).encode()
ARCGIS_ROWS = json.dumps(
    {
        "features": [
            {"attributes": {"OBJECTID": 1, "NAME": "Couloir A"}},
            {"attributes": {"OBJECTID": 2, "NAME": "Couloir B"}},
        ],
        "exceededTransferLimit": False,
    }
).encode()


def fake_fetch(url):
    low = url.lower()
    if "arcgis" in low and "/query" in low:
        return ARCGIS_ROWS
    if "arcgis" in low and "/1?" in low:
        return ARCGIS_LAYER
    if "getfeature" in low and "hits" in low:
        return WFS_HITS
    if "getfeature" in low:
        return WFS_CSV
    if "arcgis" in url:
        return ARCGIS
    if "wfs" in url:
        return WFS
    if "wms" in url:
        return WMS
    raise OSError("unreachable")


@pytest.fixture
def api():
    return SigateApi(seed_sources=SEED, fetch=fake_fetch)


def test_browse_countries_organisations_and_connections(api):
    assert api.countries() == ["France", "Switzerland"]
    assert api.organisations("France") == ["Demo Agency"]
    ids = [c.id for c in api.connections(country="France")]
    assert ids == [
        "demo_fr:wmts_wms:0",
        "demo_fr:wfs:0",
        "demo_fr:arcgis_rest:0",
        "demo_fr:stac:0",
    ]
    assert [c.id for c in api.connections(protocol="wfs")] == ["demo_fr:wfs:0"]
    assert [c.id for c in api.connections(text="KANTON")] == ["demo_ch:wmts_wms:0"]
    assert all(c.builtin for c in api.connections())


def test_the_real_seed_loads_without_a_fetch_or_a_data_dir():
    real = SigateApi()
    assert "France" in real.countries()
    assert real.connections(protocol="wfs", country="France")


def test_an_unknown_connection_raises(api):
    with pytest.raises(ConnectionNotFound):
        api.connection("nope:wfs:0")


def test_user_connections_can_be_added_and_removed_but_builtin_ones_cannot(
    api, tmp_path
):
    with pytest.raises(ReadOnlyConnection):
        api.remove_connection("demo_fr:wfs:0")
    persisted = SigateApi(tmp_path, seed_sources=SEED, fetch=fake_fetch)
    added = persisted.add_connection(
        display_name="My WFS",
        country="France",
        protocol="wfs",
        base_url="https://my.test/wfs",
    )
    assert not added.builtin and added.id == "user-my-wfs:wfs:0"
    # a second API object on the same folder sees it: it was saved
    again = SigateApi(tmp_path, seed_sources=SEED, fetch=fake_fetch)
    assert again.connection(added.id).base_url == "https://my.test/wfs"
    again.remove_connection(added.id)
    assert not SigateApi(tmp_path, seed_sources=SEED).connections(builtin=False)


def test_wms_layers_come_in_the_common_shape(api):
    session = api.connect("demo_fr:wmts_wms:0")
    layers = session.layers()
    assert [layer.name for layer in layers] == ["slope", "aspect"]
    slope = session.layer("slope")
    assert slope.protocol == "wms" and slope.kind == "image"
    assert slope.crs == ("EPSG:2056", "EPSG:4326") and slope.styles == ("deg",)
    assert session.info().protocol == "wms" and session.info().layer_count == 2
    assert [layer.name for layer in session.find("ASPECT")] == ["aspect"]


def test_wms_data_source_string_for_qgis(api):
    session = api.connect("demo_fr:wmts_wms:0")
    uri = session.data_source_uri(session.layer("slope"))
    assert "layers=slope" in uri and "https://demo.test/wms" in uri


def test_wfs_and_arcgis_layers(api):
    wfs = api.connect("demo_fr:wfs:0").layers()
    assert (
        wfs[0].name == "ns:roads"
        and wfs[0].default_crs == "EPSG:2154"
        and wfs[0].queryable
    )
    arcgis = api.connect("demo_fr:arcgis_rest:0").layers()
    assert [(a.name, a.title, a.path) for a in arcgis] == [
        ("1", "Documented", "AVALANCHE")
    ]
    assert arcgis[0].default_crs == "EPSG:2154"


def test_unsupported_protocols_and_unreachable_services_raise_api_errors(api):
    with pytest.raises(ProtocolNotSupported):
        api.connect("demo_fr:stac:0").layers()
    dead = SigateApi(
        seed_sources=SEED, fetch=lambda url: (_ for _ in ()).throw(OSError("down"))
    )
    with pytest.raises(ServiceError):
        dead.connect("demo_fr:wfs:0").layers()


def test_layers_are_fetched_once_until_refreshed():
    calls = []

    def counting(url):
        calls.append(url)
        return fake_fetch(url)

    session = SigateApi(seed_sources=SEED, fetch=counting).connect("demo_fr:wfs:0")
    session.layers()
    session.layers()
    assert len(calls) == 1
    session.layers(refresh=True)
    assert len(calls) == 2


def test_fetch_factory_receives_the_gateway():
    seen = []

    def factory(gateway):
        seen.append(gateway.base_url)
        return fake_fetch

    SigateApi(seed_sources=SEED, fetch_factory=factory).connect(
        "demo_fr:wfs:0"
    ).layers()
    assert seen == ["https://demo.test/wfs"]


def test_command_line_prints_json(capsys):
    assert cli_main(["countries"]) == 0
    assert "France" in json.loads(capsys.readouterr().out)
    assert cli_main(["layers", "no:such:0"]) == 1


def test_the_api_and_controllers_import_neither_qgis_nor_qt():
    banned = ("qgis", "PyQt5", "PyQt6", "PySide")
    root = Path(__file__).resolve().parents[1]
    paths = list(root.joinpath("api").glob("*.py")) + list(
        root.joinpath("controllers").glob("*.py")
    )
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not [n for n in names if n.split(".")[0] in banned], (
                path.name,
                names,
            )


def test_wfs_feature_pages_count_and_download_links(api):
    session = api.connect("demo_fr:wfs:0")
    page = session.features("ns:roads", page_size=2)
    assert page.fieldnames == ("FID", "cleabs", "name", "url_mnt")
    assert [r["cleabs"] for r in page.rows] == ["A1", "A2"]
    assert page.has_more  # a full page: there may be more
    assert session.feature_count("ns:roads") == 3
    assert session.feature_count("ns:roads", filter="name = 'One'") is None
    items = session.download_items(page.rows, "Demo Agency (France)", "roads")
    assert [i.url for i in items] == ["https://x.test/a.laz"]


def test_arcgis_feature_pages(api):
    session = api.connect("demo_fr:arcgis_rest:0")
    page = session.features("1")
    assert [r["NAME"] for r in page.rows] == ["Couloir A", "Couloir B"]
    assert not page.has_more and page.format == "json"
    names, rows = session.all_features("1")
    assert len(rows) == 2 and "NAME" in names


def test_features_of_an_unsupported_protocol_raise(api):
    from sigate.api import ProtocolNotSupported

    session = api.connect("demo_fr:wmts_wms:0")
    with pytest.raises((ProtocolNotSupported, KeyError)):
        session.features("slope")


def test_whole_sources_can_be_saved_and_removed_through_the_registry(tmp_path):
    from sigate.api.connections import ConnectionRegistry

    registry = ConnectionRegistry(tmp_path, SEED)
    assert not registry.is_user_source("demo_fr")
    mine = SourceConfig(
        key="mine",
        display_name="Mine",
        country="France",
        gateways=[GatewayConfig("wfs", "https://m.test/wfs")],
    )
    registry.save_source(mine)
    assert registry.is_user_source("mine")
    assert "mine" in [s.key for s in registry.sources()]
    # a user source with a built-in's key replaces it
    registry.save_source(SourceConfig("demo_fr", "Mine too", "France", gateways=[]))
    assert [s.display_name for s in registry.sources() if s.key == "demo_fr"] == [
        "Mine too"
    ]
    registry.remove_source("demo_fr")
    registry.remove_source("mine")
    assert [s.key for s in registry.sources()] == ["demo_fr", "demo_ch"]
    registry.remove_source("demo_ch")  # a built-in one is not touched
    assert "demo_ch" in [s.key for s in registry.sources()]


def test_the_api_reference_is_current():
    """sigate/api/reference.md is generated from the docstrings; after changing
    a public signature or docstring run `make api-docs`."""
    from sigate.api import _reference

    assert _reference.main(["--check"]) == 0


def test_every_public_name_of_the_three_packages_is_documented():
    import ast

    root = Path(__file__).resolve().parents[1]
    missing = []
    for pkg in ("api", "controllers", "qgis_adapter"):
        for path in sorted(root.joinpath(pkg).glob("*.py")):
            if path.name.startswith("_") and path.name != "__init__.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf8"))
            if not ast.get_docstring(tree):
                missing.append(f"{pkg}/{path.name} (module)")
            for node in ast.walk(tree):
                if (
                    isinstance(node, (ast.FunctionDef, ast.ClassDef))
                    and not node.name.startswith("_")
                    and not ast.get_docstring(node)
                ):
                    missing.append(f"{pkg}/{path.name}:{node.lineno} {node.name}")
    assert not missing, "undocumented public names: " + ", ".join(missing)


def test_the_command_line_help_lists_every_command(capsys):
    with pytest.raises(SystemExit) as stop:
        cli_main(["--help"])
    assert stop.value.code == 0
    text = capsys.readouterr().out
    for command in (
        "countries",
        "organisations",
        "connections",
        "layers",
        "uri",
        "features",
        "export",
        "coverage",
        "download-coverage",
        "browse",
        "reference",
    ):
        assert command in text
    assert "examples:" in text


def test_the_reference_command_prints_the_reference(capsys):
    assert cli_main(["reference"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# SIGate API reference") and "class `SigateApi" in out


def test_the_guide_only_names_calls_that_exist():
    """docs/api.md shows code; every `variable.name` it uses for the API objects
    must exist on the class that variable holds, so the guide cannot drift."""
    import dataclasses
    import re

    from sigate.api import (
        AuthConfig,
        Connection,
        CoverageCut,
        CoverageDetail,
        CoverageResult,
        ExportResult,
        FeaturePage,
        FileEntry,
        LayerDetail,
        LayerSource,
        Listing,
        PrefetchJob,
        Session,
    )
    from sigate.controllers import AddRequest, BulkBrowser, FeatureBrowser

    holders = {
        "session": [Session],
        "api": [SigateApi],
        "browser": [FeatureBrowser, BulkBrowser],
        "job": [PrefetchJob],
        "listing": [Listing],
        "entry": [FileEntry],
        "page": [FeaturePage],
        "result": [ExportResult],
        "raster": [CoverageResult],
        "cut": [CoverageCut],
        "coverage": [CoverageDetail],
        "request": [AddRequest],
        "detail": [LayerDetail],
        "source": [LayerSource],
        "c": [Connection],
        "links": [list],
        "layer": [object],
    }
    guide = Path(__file__).resolve().parents[1].joinpath("docs", "api.md").read_text()
    code = "\n".join(re.findall(r"```python\n(.*?)```", guide, re.S))
    problems = []
    for variable, name in re.findall(r"\b([a-z_]+)\.([A-Za-z_]+)", code):
        classes = holders.get(variable)
        if not classes or classes in ([list], [object]):
            continue
        ok = False
        for cls in classes:
            fields = (
                {f.name for f in dataclasses.fields(cls)}
                if dataclasses.is_dataclass(cls)
                else set()
            )
            module_source = Path(
                __import__(cls.__module__, fromlist=["x"]).__file__
            ).read_text()
            if hasattr(cls, name) or name in fields or f"self.{name}" in module_source:
                ok = True
        if not ok:
            problems.append(f"{variable}.{name}")
    assert not problems, "the guide names things that do not exist: " + ", ".join(
        problems
    )
    assert AuthConfig  # exported for add_connection


def test_a_source_can_name_the_projection_of_its_wms_layers(tmp_path):
    """Polar data cannot be shown in Web Mercator, which would be picked by itself."""
    api = SigateApi(fetch=fake_fetch)
    for key, crs in (("plain", None), ("named", "EPSG:4326"), ("absent", "EPSG:3575")):
        extra = {"service": "wms"}
        if crs:
            extra["crs"] = crs
        api.registry.save_source(
            SourceConfig(
                key=key,
                display_name=key,
                country="Norway",
                gateways=[
                    GatewayConfig("wmts_wms", "https://demo.test/wms", extra=extra)
                ],
            )
        )
    chosen = {}
    for key in ("plain", "named", "absent"):
        session = api.connect(f"{key}:wmts_wms:0")
        chosen[key] = session.raster_target(session.layer("slope"))[1]
    assert chosen["named"] == "EPSG:4326"
    # a projection the layer does not offer changes nothing
    assert chosen["absent"] == chosen["plain"] != "EPSG:3575"
