"""Tests for sigate.controllers and the API pieces they stand on (layer
sources, connection strings, filter tokens): no Qt, no QGIS, no network."""

import json

import pytest

from sigate.api import ProtocolNotSupported, ServiceError, SigateApi
from sigate.api import filters, uris
from sigate.controllers import FeatureBrowser
from sigate.tests.test_api import SEED, fake_fetch

WFS_CAPS = b"""<wfs:WFS_Capabilities version="2.0.0" xmlns:wfs="http://www.opengis.net/wfs/2.0"
 xmlns:ows="http://www.opengis.net/ows/1.1"><wfs:FeatureTypeList>
<wfs:FeatureType><wfs:Name>ns:roads</wfs:Name><wfs:Title>Roads</wfs:Title>
<wfs:DefaultCRS>urn:ogc:def:crs:EPSG::4326</wfs:DefaultCRS></wfs:FeatureType>
<wfs:FeatureType><wfs:Name>ns:rivers</wfs:Name><wfs:Title>Rivers</wfs:Title>
<wfs:DefaultCRS>urn:ogc:def:crs:EPSG::2154</wfs:DefaultCRS></wfs:FeatureType>
</wfs:FeatureTypeList></wfs:WFS_Capabilities>"""
DESCRIBE = b"""<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema"><xsd:element name="roads">
<xsd:complexType><xsd:complexContent><xsd:extension base="gml:AbstractFeatureType"><xsd:sequence>
<xsd:element name="cleabs" type="xsd:string"/><xsd:element name="the_geom" type="gml:MultiSurfacePropertyType"/>
</xsd:sequence></xsd:extension></xsd:complexContent></xsd:complexType></xsd:element></xsd:schema>"""


def page_csv(start, count, total=5):
    rows = [f"f{i},K{i},Name {i}" for i in range(start, min(start + count, total))]
    return ("FID,cleabs,name\n" + "\n".join(rows) + "\n").encode()


class Wire:
    """A fake service that records the requests it receives."""

    def __init__(self, total=5):
        self.total = total
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        low = url.lower()
        if "wfs" in low and "describefeaturetype" in low:
            return DESCRIBE
        if "wfs" in low and "getfeature" in low and "hits" in low:
            return (
                b'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" '
                b'numberMatched="%d" numberReturned="0"/>' % self.total
            )
        if "wfs" in low and "getfeature" in low:
            import re

            start = int((re.search(r"startindex=(\d+)", low) or [0, 0])[1])
            count = int((re.search(r"count=(\d+)", low) or [0, 100])[1])
            return page_csv(start, count, self.total)
        if "wfs" in low:
            return WFS_CAPS
        return fake_fetch(url)


@pytest.fixture
def wire():
    return Wire()


@pytest.fixture
def browser(wire):
    session = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:wfs:0")
    return FeatureBrowser(session, page_size=2)


# ----------------------------------------------------------------- uris


def test_wfs_uri_text():
    assert uris.wfs_uri("https://x/y", "T") == (
        " pagingEnabled='true' restrictToRequestBBOX='1' typename='T'"
        " url='https://x/y' version='2.0.0'"
    )
    assert "restrictToRequestBBOX='0'" in uris.wfs_uri("u", "T", restrict_to_bbox=False)
    assert "srsname='EPSG:2154'" in uris.wfs_uri("u", "T", srsname="EPSG:2154")
    with pytest.raises(ValueError):
        uris.wfs_uri("", "T")


def test_arcgis_uri_text():
    assert uris.arcgis_feature_uri("https://x/0", "EPSG:2154", "A = 1") == (
        " crs='EPSG:2154' url='https://x/0' sql=A = 1"
    )
    assert uris.arcgis_feature_uri("https://x/0") == " url='https://x/0'"


def test_uris_match_what_qgis_writes_for_the_same_parameters(qgis_app):
    from qgis.core import QgsDataSourceUri

    tricky = "name = 'o\\'brien' AND a\\b"
    u = QgsDataSourceUri()
    for k, v in {
        "url": "https://x/y?a=1",
        "typename": "ns:T",
        "version": "2.0.0",
        "pagingEnabled": "true",
        "restrictToRequestBBOX": "0",
        "srsname": "EPSG:2154",
        "filter": tricky,
    }.items():
        u.setParam(k, v)
    assert (
        uris.wfs_uri(
            "https://x/y?a=1", "ns:T", "EPSG:2154", tricky, restrict_to_bbox=False
        )
        == u.uri()
    )
    a = QgsDataSourceUri()
    a.setParam("url", "https://x/0")
    a.setParam("crs", "EPSG:2154")
    a.setSql("name = 'a b' AND x > 1")
    assert uris.arcgis_feature_uri(
        "https://x/0", "EPSG:2154", "name = 'a b' AND x > 1"
    ) == a.uri(False)


def test_filter_tokens():
    assert (
        filters.substitute_tokens("ST_Within($geom,@map_extent)", "g", "POLYGON((0 0))")
        == "WITHIN(g,POLYGON((0 0)))"
    )
    assert filters.substitute_tokens_for_qgis(
        "within($geom,@map_extent)", "POLYGON((0 0))"
    ) == ("within($geometry,geom_from_wkt('POLYGON((0 0))'))")


# --------------------------------------------------------- layer sources


def test_layer_source_for_each_protocol(wire):
    api = SigateApi(seed_sources=SEED, fetch=wire)
    wfs_session = api.connect("demo_fr:wfs:0")
    src = wfs_session.layer_source(wfs_session.layer("ns:roads"), filter="a = 1")
    assert (src.provider, src.kind, src.name) == ("WFS", "vector", "ns:roads")
    assert src.group == ("Demo Agency (France)",)
    assert "filter='a = 1'" in src.uri and "srsname='EPSG:4326'" in src.uri
    wms = api.connect("demo_fr:wmts_wms:0")
    r = wms.layer_source(wms.layer("slope"))
    assert (r.provider, r.kind, r.name) == ("wms", "raster", "Slope")
    arc = api.connect("demo_fr:arcgis_rest:0")
    a = arc.layer_source(arc.layer("1"), filter="OBJECTID IN (1)")
    assert (a.provider, a.kind) == ("arcgisfeatureserver", "vector")
    assert a.uri.endswith("sql=OBJECTID IN (1)")
    stac = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:stac:0")
    with pytest.raises(ProtocolNotSupported):
        stac.layer_source(None)


def test_describe_and_selection_filter(wire):
    api = SigateApi(seed_sources=SEED, fetch=wire)
    arc = api.connect("demo_fr:arcgis_rest:0")
    d = arc.describe("1")
    assert (d.geometry_type, d.id_field, d.queryable) == ("Polygon", "OBJECTID", False)
    assert d.text_field_names == (
        "OBJECTID",
        "NAME",
    )  # the gateway only drops blobs, geometry, rasters
    rows = [{"OBJECTID": "3", "NAME": "x"}, {"OBJECTID": "7", "NAME": "y"}]
    assert arc.selection_filter("1", rows, ["OBJECTID", "NAME"]) == "OBJECTID IN (3, 7)"
    assert arc.selection_filter("1", [{"NAME": "x"}], ["NAME"]) is None
    wfs_session = api.connect("demo_fr:wfs:0")
    assert wfs_session.describe("ns:roads").crs == "EPSG:4326"
    assert wfs_session.geometry_field("ns:roads") == "the_geom"
    n = len(wire.urls)
    wfs_session.geometry_field("ns:roads")
    assert len(wire.urls) == n  # asked once per session


# ------------------------------------------------------------ controller


def test_select_query_and_page(browser):
    assert browser.select_layer("ns:roads").crs == "EPSG:4326"
    assert not browser.can_next and not browser.can_prev
    browser.query(0)
    assert [r["cleabs"] for r in browser.rows] == ["K0", "K1"]
    assert browser.can_next and not browser.can_prev
    browser.query(browser.next_start())
    assert [r["cleabs"] for r in browser.rows] == ["K2", "K3"]
    assert browser.can_prev and browser.prev_start() == 0
    browser.query(4)
    assert [r["cleabs"] for r in browser.rows] == ["K4"]
    assert not browser.can_next  # a short page: no more


def test_switching_layer_clears_everything(browser):
    browser.select_layer("ns:roads")
    browser.set_filter("name = 'x'")
    browser.query(0)
    browser.select_layer("ns:rivers")
    assert (browser.filter_text, browser.rows, browser.fieldnames) == ("", [], [])
    assert browser.start_index == 0 and not browser.filtered_mode


def test_a_failed_query_leaves_no_old_rows(browser, wire):
    browser.select_layer("ns:roads")
    browser.query(0)
    assert browser.rows

    def broken(url):
        if "getfeature" in url.lower():
            raise OSError("boom")
        return wire(url)

    browser.session._api._fetch = broken
    with pytest.raises(ServiceError):
        browser.query(0)
    assert browser.rows == [] and browser.page is None


def test_result_filter_is_local_and_search_everywhere_is_not(browser, wire):
    browser.select_layer("ns:roads")
    browser.query(0)
    n = len(wire.urls)
    assert [r["cleabs"] for r in browser.filter_results("name 1")] == ["K1"]
    assert len(wire.urls) == n  # no request
    assert len(browser.filter_results("")) == 2
    assert browser.count_total() == 5
    matched, fetched = browser.search_everywhere("name 4")
    assert (matched, fetched) == (1, 5)
    assert browser.filtered_mode and not browser.can_next
    browser.leave_search()
    assert len(browser.rows) == 2


def test_filter_tokens_resolve_with_the_servers_geometry_field(browser):
    browser.select_layer("ns:roads")
    browser.set_filter("ST_Within($geom, @map_extent)")
    assert browser.effective_filter(False, lambda qgis_order: "POLYGON((1 2))") == (
        "WITHIN(the_geom, POLYGON((1 2)))"
    )
    assert browser.effective_filter(True, lambda qgis_order: "POLYGON((1 2))") == (
        "WITHIN($geometry, geom_from_wkt('POLYGON((1 2))'))"
    )
    with pytest.raises(ValueError):
        browser.effective_filter(False)  # needs the extent
    browser.clear_filter()
    assert browser.effective_filter() is None


def test_add_request_whole_result_or_selection(browser):
    browser.select_layer("ns:roads")
    browser.set_filter("name = 'x'")
    browser.query(0)
    whole = browser.add_request()
    assert (
        not whole.restricted_to_selection
        and "filter='name = \\'x\\''" in whole.source.uri
    )
    assert "restrictToRequestBBOX='1'" in whole.source.uri
    chosen = browser.add_request([1])
    assert chosen.restricted_to_selection and chosen.selected == 1
    assert "restrictToRequestBBOX='0'" in chosen.source.uri
    assert "cleabs" in chosen.source.uri and "K1" in chosen.source.uri


def test_add_request_without_an_identifier_falls_back(browser):
    browser.select_layer("ns:roads")
    browser.query(0)
    browser.fieldnames = ["name"]  # no identifying column among those shown
    request = browser.add_request([0])
    assert request.no_id_field and not request.restricted_to_selection


def test_arcgis_browsing_clamps_the_page_and_counts(wire):
    session = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:arcgis_rest:0")
    b = FeatureBrowser(session, page_size=50000)
    b.select_layer("1")
    assert b.page_size <= 2000 or b.detail.max_page_size
    page = b.query(0)
    assert [r["NAME"] for r in b.rows] == ["Couloir A", "Couloir B"]
    assert page.total is None or isinstance(page.total, int)
    assert b.effective_filter() is None
    b.set_filter("NAME = 'A'")
    assert b.effective_filter() == "NAME = 'A'"  # no token handling for ArcGIS
    assert b.add_request([0, 1]).restricted_to_selection


# ------------------------------------------------------- file listings

from sigate.api import ListingTooLarge  # noqa: E402
from sigate.controllers import BulkBrowser  # noqa: E402
from sigate.sources.store import GatewayConfig, SourceConfig  # noqa: E402


def _feed(page, pages, title, folder=False):
    link = (
        f'<link href="https://x.test/feed/{title}" type="application/atom+xml" rel="alternate"/>'
        if folder
        else f'<link href="https://x.test/dl/{title}.zip" type="application/zip" length="42"/>'
    )
    return (
        f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:gpf_dl="http://x" '
        f'gpf_dl:page="{page}" gpf_dl:pagesize="1" gpf_dl:pagecount="{pages}" '
        f'gpf_dl:totalentries="{pages}"><title>Feed</title>'
        f"<entry><title>{title}</title><id>{title}</id>{link}</entry></feed>"
    ).encode()


ATOM_SEED = [
    SourceConfig(
        key="atom_demo",
        display_name="Atom Demo (France)",
        country="France",
        gateways=[GatewayConfig("atom", "https://x.test/feed/root")],
    )
]


def _atom_fetch(url):
    if "/sub" in url:
        return _feed(1, 1, "Inner")
    page = 2 if "page=2" in url else 1
    return _feed(page, 2, f"Entry{page}", folder=(page == 1 and "sub" not in url))


@pytest.fixture
def bulk():
    session = SigateApi(seed_sources=ATOM_SEED, fetch=_atom_fetch).connect(
        "atom_demo:atom:0"
    )
    return BulkBrowser(session)


def test_listing_pages_history_and_folders(bulk):
    listing = bulk.open_start()
    assert (listing.page, listing.page_count) == (1, 2)
    assert [e.title for e in bulk.entries] == ["Entry1"]
    assert bulk.entries[0].is_dir and bulk.can_next and not bulk.can_prev
    bulk.next()
    assert [e.title for e in bulk.entries] == ["Entry2"] and bulk.can_prev
    assert not bulk.entries[0].is_dir and bulk.entries[0].size == 42
    bulk.prev()
    assert bulk.page == 1
    assert bulk.enter(5) is None  # a stale index changes nothing


def test_back_returns_to_the_listing_left(bulk):
    bulk.open_start()
    start = bulk.current_url
    bulk.open("https://x.test/feed/sub")
    assert bulk.history == [start]
    assert [e.title for e in bulk.entries] == ["Inner"]
    bulk.back()
    assert bulk.current_url == start


def test_a_failed_load_keeps_the_previous_listing(bulk):
    bulk.open_start()

    def broken(url):
        raise OSError("down")

    bulk.session._api._fetch = broken
    with pytest.raises(ServiceError):
        bulk.open("https://x.test/feed/other")
    assert [e.title for e in bulk.entries] == ["Entry1"]


def test_filter_the_page_or_every_page(bulk, wire):
    bulk.open_start()
    assert bulk.filter_page("zzz") == []
    assert len(bulk.filter_page("")) == 1
    matched, fetched = bulk.search_everywhere("entry2")
    assert (matched, fetched) == (1, 2) and bulk.filtered_mode
    assert bulk.filter_page("x") == bulk.entries  # ignored while searching
    assert bulk.clear_filter() is True and not bulk.filtered_mode


def test_a_very_large_listing_needs_a_go_ahead(bulk, monkeypatch):
    from sigate.api import browse

    bulk.open_start()

    def too_large(url, fetch=None, force=False):
        if not force:
            raise browse.atom.LargeListing(9999)
        return [], 0

    monkeypatch.setattr(browse.atom, "fetch_all_pages", too_large)
    with pytest.raises(ListingTooLarge) as caught:
        bulk.search_everywhere("a")
    assert caught.value.total == 9999
    assert bulk.search_everywhere("a", force=True) == (0, 0)


def test_download_plan_lays_files_out_by_connection_and_entry(bulk):
    bulk.open_start()
    bulk.next()
    (item,) = bulk.download_plan(bulk.selected([0]))
    assert item.url == "https://x.test/dl/Entry2.zip"
    assert item.declared_size == 42 and item.filename == "Entry2.zip"
    assert "Atom Demo" in str(item.subdirectory) and "Entry2" in str(item.subdirectory)
    assert bulk.selected([0, 9]) == bulk.entries  # stale indices dropped


def test_listing_of_an_unsupported_protocol_raises(wire):
    session = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:wfs:0")
    with pytest.raises(ProtocolNotSupported):
        session.browse()


def test_raster_target_falls_back_when_a_server_declares_an_unreadable_crs(wire):
    session = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:wmts_wms:0")
    layer = session.layer("slope")  # a WMS layer: best of its own CRSes
    assert session.raster_target(layer, lambda c: c == "EPSG:4326") == (
        None,
        "EPSG:4326",
    )
    assert session.tilematrixsets == {}


# ---------------------------------------------------------------- export


def _geojson_wire(total=5):
    def fetch(url):
        low = url.lower()
        if (
            "outputformat=application%2fjson" in low
            or "outputformat=application/json" in low
        ):
            import re

            start = int((re.search(r"startindex=(\d+)", low) or [0, 0])[1])
            count = int((re.search(r"count=(\d+)", low) or [0, 100])[1])
            feats = [
                {
                    "type": "Feature",
                    "properties": {"cleabs": f"K{i}"},
                    "geometry": {"type": "Point", "coordinates": [i, i]},
                }
                for i in range(start, min(start + count, total))
            ]
            return json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": feats,
                    "crs": {"type": "name"},
                }
            ).encode()
        if "arcgis" in low and "f=geojson" in low:
            return json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "properties": {"NAME": "A"},
                            "geometry": None,
                        }
                    ],
                    "exceededTransferLimit": False,
                }
            ).encode()
        return Wire(total)(url)

    return fetch


def test_export_geojson_walks_every_page(tmp_path):
    session = SigateApi(seed_sources=SEED, fetch=_geojson_wire()).connect(
        "demo_fr:wfs:0"
    )
    seen = []
    result = session.export(
        "ns:roads", tmp_path / "r.geojson", page_size=2, progress=seen.append
    )
    data = json.loads((tmp_path / "r.geojson").read_text())
    assert [f["properties"]["cleabs"] for f in data["features"]] == [
        f"K{i}" for i in range(5)
    ]
    assert data["crs"] == {"type": "name"}
    assert (result.count, result.truncated, result.format) == (5, False, "geojson")
    assert seen == [2, 4, 5]
    assert not list(tmp_path.glob("*.part"))


def test_export_can_be_capped_and_says_so(tmp_path):
    session = SigateApi(seed_sources=SEED, fetch=_geojson_wire()).connect(
        "demo_fr:wfs:0"
    )
    result = session.export(
        "ns:roads", tmp_path / "r.geojson", page_size=2, max_pages=1
    )
    assert (result.count, result.truncated) == (2, True)


def test_export_csv_and_arcgis(tmp_path):
    wire = _geojson_wire()
    session = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:wfs:0")
    result = session.export("ns:roads", tmp_path / "r.csv", fmt="csv", page_size=2)
    lines = (tmp_path / "r.csv").read_text().splitlines()
    assert lines[0] == "FID,cleabs,name" and len(lines) == 6 and result.count == 5
    arc = SigateApi(seed_sources=SEED, fetch=wire).connect("demo_fr:arcgis_rest:0")
    out = arc.export("1", tmp_path / "a.geojson")
    assert (
        out.count == 1 and json.loads((tmp_path / "a.geojson").read_text())["features"]
    )


def test_export_failures_are_api_errors_and_leave_no_file(tmp_path):
    def html_instead_of_json(url):
        if "outputformat" in url.lower() and "csv" not in url.lower():
            return b"<html>no</html>"
        return Wire()(url)

    session = SigateApi(seed_sources=SEED, fetch=html_instead_of_json).connect(
        "demo_fr:wfs:0"
    )
    with pytest.raises(ServiceError):
        session.export("ns:roads", tmp_path / "x.geojson")
    assert not (tmp_path / "x.geojson").exists()
    with pytest.raises(ValueError):
        session.export("ns:roads", tmp_path / "x.shp", fmt="shp")
    stac = SigateApi(seed_sources=SEED, fetch=Wire()).connect("demo_fr:wmts_wms:0")
    with pytest.raises(ProtocolNotSupported):
        stac.export("slope", tmp_path / "w.geojson")


def test_download_runs_the_pipeline(bulk, tmp_path):
    bulk.open_start()
    bulk.next()
    items = bulk.download_plan(bulk.selected([0]))
    written = []

    def fake_download(url, dest_dir, filename, **kwargs):
        path = dest_dir / filename
        path.write_bytes(b"x" * 42)
        written.append(url)
        return path

    outcomes = bulk.session.download(items, tmp_path, download_fn=fake_download)
    assert written == ["https://x.test/dl/Entry2.zip"] and len(outcomes) == 1
    assert outcomes[0].path.read_bytes() == b"x" * 42 and outcomes[0].byte_count_ok


# ------------------------------------------------- cache and prefetch

import threading  # noqa: E402
import time  # noqa: E402
from urllib.parse import urlsplit  # noqa: E402

LAYER_PROTOCOLS = ("wmts_wms", "wfs", "arcgis_rest")


def _fast(api):
    api.prefetch_pause = 0  # no courtesy pause between requests in tests
    return api


class Tracked:
    """A fake service that records how many requests are in flight per host
    and can be held back until a test lets it go."""

    def __init__(self, delay=0.0, gate=None):
        self.delay, self.gate = delay, gate
        self.lock = threading.Lock()
        self.calls = []
        self.now, self.peak_by_host, self.peak_total = {}, {}, 0

    def __call__(self, url):
        host = urlsplit(url).netloc
        with self.lock:
            self.calls.append(url)
            self.now[host] = self.now.get(host, 0) + 1
            self.peak_by_host[host] = max(
                self.peak_by_host.get(host, 0), self.now[host]
            )
            self.peak_total = max(self.peak_total, sum(self.now.values()))
        try:
            if self.gate is not None:
                self.gate.wait(5)
            time.sleep(self.delay)
            return Wire()(url)
        finally:
            with self.lock:
                self.now[host] -= 1


def test_session_is_reused_until_it_expires():
    api = SigateApi(seed_sources=SEED, fetch=Wire(), cache_ttl=0.2)
    first = api.session("demo_fr:wfs:0")
    assert api.session("demo_fr:wfs:0") is first
    time.sleep(0.25)
    assert api.session("demo_fr:wfs:0") is not first
    never = SigateApi(seed_sources=SEED, fetch=Wire(), cache_ttl=0)
    assert never.session("demo_fr:wfs:0") is not never.session("demo_fr:wfs:0")
    forever = SigateApi(seed_sources=SEED, fetch=Wire())
    assert forever.session("demo_fr:wfs:0") is forever.session("demo_fr:wfs:0")
    assert forever.connect("demo_fr:wfs:0") is not forever.connect("demo_fr:wfs:0")


def test_a_call_made_during_the_prefetch_waits_for_it_and_asks_once():
    gate = threading.Event()
    service = Tracked(gate=gate)
    api = _fast(SigateApi(seed_sources=SEED, fetch=service, cache_ttl=60))
    job = api.prefetch(["demo_fr:wfs:0"])
    for _ in range(100):  # until the worker is inside the request
        if service.calls:
            break
        time.sleep(0.01)
    assert api.cache_state("demo_fr:wfs:0") == "loading"
    result = []
    waiter = threading.Thread(
        target=lambda: result.append(api.session("demo_fr:wfs:0").layers())
    )
    waiter.start()
    time.sleep(0.1)
    assert waiter.is_alive()  # waiting, not asking again
    gate.set()
    waiter.join(5)
    assert job.wait(5) and [layer.name for layer in result[0]] == [
        "ns:roads",
        "ns:rivers",
    ]
    assert len([u for u in service.calls if "GetCapabilities" in u]) == 1
    assert api.cache_state("demo_fr:wfs:0") == "ready"


def test_prefetch_goes_one_request_at_a_time_per_host_but_hosts_in_parallel():
    service = Tracked(delay=0.15)
    api = _fast(SigateApi(seed_sources=SEED, fetch=service, cache_ttl=60))
    job = api.prefetch(protocols=LAYER_PROTOCOLS)  # both countries, two hosts
    assert job.wait(10)
    assert sorted(job.ready) == [
        "demo_ch:wmts_wms:0",
        "demo_fr:arcgis_rest:0",
        "demo_fr:wfs:0",
        "demo_fr:wmts_wms:0",
    ]
    assert set(service.peak_by_host.values()) == {1}  # never two at once on a host
    assert service.peak_total == 2  # but the two hosts overlapped


def test_prefetch_by_country_and_protocol_loads_only_those():
    service = Tracked()
    api = _fast(SigateApi(seed_sources=SEED, fetch=service, cache_ttl=60))
    api.prefetch(country="Switzerland", protocols=LAYER_PROTOCOLS).wait(5)
    assert api.cache_state("demo_ch:wmts_wms:0") == "ready"
    assert api.cache_state("demo_fr:wfs:0") == "idle"
    api.prefetch(country="France", protocols=("wfs",)).wait(5)
    assert api.cache_state("demo_fr:wfs:0") == "ready"
    assert api.cache_state("demo_fr:arcgis_rest:0") == "idle"


def test_a_file_catalog_prefetches_its_first_page():
    api = _fast(SigateApi(seed_sources=ATOM_SEED, fetch=_atom_fetch, cache_ttl=60))
    api.prefetch(["atom_demo:atom:0"]).wait(5)
    session = api.session("atom_demo:atom:0")
    assert session.state == "ready"
    calls = []
    api._fetch = lambda url: calls.append(url) or _atom_fetch(url)
    assert [e.title for e in session.browse().entries] == ["Entry1"]
    assert calls == []  # the first page was already there
    assert session.browse(page=2).entries  # another page is asked for


def test_a_failed_prefetch_is_reported_not_kept():
    state = {"down": True}

    def flaky(url):
        if state["down"]:
            raise OSError("down")
        return Wire()(url)

    api = _fast(SigateApi(seed_sources=SEED, fetch=flaky, cache_ttl=60))
    job = api.prefetch(["demo_fr:wfs:0"])
    job.wait(5)
    assert "demo_fr:wfs:0" in job.failed
    assert api.cache_state("demo_fr:wfs:0") == "error"
    state["down"] = False
    assert [layer.name for layer in api.session("demo_fr:wfs:0").layers()]  # asks again
    assert api.cache_state("demo_fr:wfs:0") == "ready"


def test_a_new_prefetch_cancels_the_pending_part_of_the_old_one():
    gate = threading.Event()
    service = Tracked(gate=gate)
    api = _fast(SigateApi(seed_sources=SEED, fetch=service, cache_ttl=60))
    old = api.prefetch(country="France", protocols=LAYER_PROTOCOLS, workers=1)
    for _ in range(100):
        if service.calls:
            break
        time.sleep(0.01)
    same = api.prefetch(country="France", protocols=LAYER_PROTOCOLS, workers=1)
    assert same is old  # the same request is not started twice
    new = api.prefetch(country="Switzerland", protocols=LAYER_PROTOCOLS, workers=1)
    assert old.cancelled and new is not old
    gate.set()
    assert old.wait(5) and new.wait(5)
    assert len(old.skipped) == 2 and len(old.ready) == 1  # the one in flight finished
    assert new.ready == ["demo_ch:wmts_wms:0"]


def test_sessions_are_kept_per_language():
    api = SigateApi(seed_sources=SEED, fetch=Wire(), cache_ttl=60, lang="fr")
    fr = api.session("demo_fr:wfs:0")
    api.lang = "de"
    assert api.session("demo_fr:wfs:0") is not fr


def test_old_requests_stop_respectfully_and_new_ones_queue_in_the_same_pool():
    gate = threading.Event()
    service = Tracked(gate=gate)
    api = _fast(SigateApi(seed_sources=SEED, fetch=service, cache_ttl=60))
    old = api.prefetch(protocols=LAYER_PROTOCOLS, workers=2)  # 4 connections
    for _ in range(200):
        if len(service.calls) >= 2:
            break
        time.sleep(0.01)
    assert len(service.calls) == 2  # two in flight, two queued
    new = api.prefetch(country="France", protocols=("wfs", "arcgis_rest"), workers=2)
    assert old.cancelled
    assert len(old.skipped) == 2  # the queued part was dropped at once
    assert not old.finished  # the two on the wire are left to finish
    gate.set()
    assert old.wait(5) and new.wait(5)
    assert len(old.ready) == 2
    assert service.peak_total <= 2  # one pool: never more than `workers` at a time
    assert set(new.ready) == {"demo_fr:wfs:0", "demo_fr:arcgis_rest:0"}


def test_requests_to_one_host_are_spaced():
    stamps = []

    def timed(url):
        if "GetCapabilities" in url or "f=json" in url or "wms" in url.lower():
            stamps.append(time.monotonic())
        return Wire()(url)

    api = SigateApi(seed_sources=SEED, fetch=timed, cache_ttl=60)
    api.prefetch_pause = 0.2
    api.prefetch(country="France", protocols=("wfs", "arcgis_rest"), workers=2).wait(10)
    assert len(stamps) >= 2 and stamps[1] - stamps[0] >= 0.19


def test_priority_ids_are_loaded_first():
    order = []

    def recording(url):
        order.append(url)
        return Wire()(url)

    api = _fast(SigateApi(seed_sources=SEED, fetch=recording, cache_ttl=60))
    api.prefetch(
        country="France",
        protocols=LAYER_PROTOCOLS,
        workers=1,
        first=["demo_fr:arcgis_rest:0"],
    ).wait(5)
    assert "arcgis" in order[0]
