"""Tests for catalog/eu_harvest.py: classifying service addresses, scrolling the
portal, storing and de-duplicating endpoints. No network.

Run: python3 -m pytest catalog/tests -q
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import eu_harvest as h  # noqa: E402


def test_the_address_wins_over_the_declared_format():
    info = h.classify(
        "https://gis.lmi.is/geoserver/ows?service=WCS&version=1.0.0&request=GetCapabilities",
        "WFS_SRVC",
    )
    assert (
        info["protocol"] == "wcs"
        and info["mislabeled"]
        and info["evidence"] == "address"
    )
    assert info["endpoint"] == "https://gis.lmi.is/geoserver/ows"


def test_request_parameters_are_dropped_and_the_rest_kept_in_order():
    a = h.classify(
        "https://x.test/cgi-bin/mapserv?map=/m/a.map&SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.3.0&lang=de"
    )
    b = h.classify("https://X.test:443/cgi-bin/mapserv?service=wms&map=/m/a.map")
    assert (
        a["endpoint"]
        == b["endpoint"]
        == "https://x.test/cgi-bin/mapserv?map=%2Fm%2Fa.map"
    )
    assert a["protocol"] == "wms"


def test_html_escaped_ampersands_are_repaired():
    info = h.classify("https://x.test/wms?amp;request=GetCapabilities&amp;service=WMS")
    assert info["protocol"] == "wms" and info["endpoint"] == "https://x.test/wms"


def test_a_path_segment_can_name_the_service():
    assert h.classify("https://x.test/geoserver/ws/wfs")["protocol"] == "wfs"
    assert h.classify("https://x.test/gwc/service/wmts")["protocol"] == "wmts"
    assert (
        h.classify("https://x.test/geoserver/ws/wcs", "WCS_SRVC")["mislabeled"] is False
    )


def test_arcgis_addresses_are_cut_at_the_service():
    info = h.classify(
        "https://s.test/arcgis/rest/services/Fold/Thing/FeatureServer/3/query?f=json&where=1%3D1"
    )
    assert info["protocol"] == "arcgis_rest"
    assert (
        info["endpoint"]
        == "https://s.test/arcgis/rest/services/Fold/Thing/FeatureServer"
    )


def test_ogc_api_addresses_are_not_taken_for_wmts():
    info = h.classify(
        "https://wmts.mapama.gob.es/sig-api/ogc/features/v1?request=GetCapabilities",
        "WMTS_SRVC",
    )
    assert info["protocol"] == "ogcapi" and info["mislabeled"]


def test_a_label_alone_on_a_page_or_file_is_not_a_service():
    assert (
        h.classify("https://metadata.vlaanderen.be/srv/dut/catalog.search", "WCS_SRVC")
        is None
    )
    assert h.classify("https://x.test/downloads/data.zip", "WFS_SRVC") is None
    assert (
        h.classify("https://x.test/about", "WMS_SRVC") is None
    )  # nothing says it is a service
    assert h.classify("ftp://x.test/wms", "WMS_SRVC") is None
    assert h.classify("not an address", "WMS_SRVC") is None


def test_a_bare_rest_or_api_label_needs_the_address_to_agree():
    assert h.classify("https://x.test/api/v2/things", "REST") is None
    assert (
        h.classify("https://x.test/arcgis/rest/services/A/MapServer", "REST")[
            "protocol"
        ]
        == "arcgis_rest"
    )
    assert (
        h.classify(
            "https://x.test/arcgis/rest/services/A/MapServer",
            "ARCGIS GEOSERVICES REST API",
        )["mislabeled"]
        is False
    )


def test_secrets_are_flagged_and_never_kept():
    info = h.classify(
        "https://x.test/wms?service=WMS&token=SECRET&request=GetCapabilities"
    )
    assert (
        info["gated"]
        and "SECRET" not in info["endpoint"]
        and "token" not in info["endpoint"]
    )
    assert h.classify("https://user:pw@x.test/wms?service=WMS")["gated"]
    assert not h.classify("https://x.test/wms?service=WMS")["gated"]


def test_shared_hosting_is_told_apart_by_organisation():
    a = h.site_key(
        "services1.arcgis.com",
        "https://services1.arcgis.com/ORG1/arcgis/rest/services/A/FeatureServer",
    )
    b = h.site_key(
        "services1.arcgis.com",
        "https://services1.arcgis.com/ORG2/arcgis/rest/services/A/FeatureServer",
    )
    assert a != b and a.endswith("/ORG1")
    assert h.site_key("gis.lmi.is", "https://gis.lmi.is/geoserver/ows") == "gis.lmi.is"


def dataset(id_, *distributions, country="is", publisher="Agency"):
    return {
        "id": id_,
        "title": {"en": f"Title {id_}"},
        "catalog": {"id": "cat", "country": {"id": country}},
        "publisher": {"name": publisher},
        "distributions": [
            {"format": {"id": fmt}, "access_url": [url]} for fmt, url in distributions
        ],
    }


def test_one_dataset_contributes_only_the_wanted_protocols():
    d = dataset(
        "d1",
        ("WFS_SRVC", "https://x.test/geoserver/ows?service=WFS"),
        ("WMS_SRVC", "https://x.test/geoserver/ows?service=WMS"),
        ("HTML", "https://x.test/page"),
    )
    found = list(h.dataset_records(d, {"wfs"}))
    assert [(i["protocol"], f["country"], f["publisher"]) for i, f in found] == [
        ("wfs", "IS", "Agency")
    ]
    assert {i["protocol"] for i, _ in h.dataset_records(d, {"wfs", "wms"})} == {
        "wfs",
        "wms",
    }


class FakePortal:
    """Serves a result set in scroll pages, like the portal."""

    def __init__(self, datasets, page=2):
        self.datasets, self.page, self.urls = datasets, page, []

    def __call__(self, url):
        self.urls.append(url)
        if "/scroll" in url:
            position = int(url.split("scrollId=")[1])
        else:
            position = 0
        chunk = self.datasets[position : position + self.page]
        return {
            "result": {
                "count": len(self.datasets),
                "results": chunk,
                "scrollId": str(position + self.page),
            }
        }


def test_scrolling_reads_every_page_and_stops_when_empty():
    portal = FakePortal([dataset(f"d{i}") for i in range(5)])
    pages = list(h.scroll_results(["WFS_SRVC"], fetch=portal, delay=0))
    assert [len(p) for p, _ in pages] == [2, 2, 1]
    assert pages[0][1] == 5
    assert "scroll=true" in portal.urls[0] and "format" in portal.urls[0]
    assert len([u for u in portal.urls if "/scroll" in u]) == 3


def test_the_first_url_filters_by_format_and_country():
    url = h.search_url(["WFS_SRVC", "WFS"], ["IS", "no"])
    assert '"format":["WFS_SRVC","WFS"]' in url and '"country":["is","no"]' in url
    assert "limit=1000" in url and "distributions.access_url" in url


def test_harvest_stores_each_endpoint_once_with_all_its_datasets():
    sets = [
        dataset(
            "d1",
            (
                "WFS_SRVC",
                "https://x.test/geoserver/ows?service=WFS&request=GetCapabilities",
            ),
            country="is",
        ),
        dataset(
            "d2",
            ("WFS_SRVC", "https://x.test/geoserver/ows?SERVICE=WFS"),
            country="is",
            publisher="Other",
        ),
        dataset("d3", ("WFS_SRVC", "https://y.test/wfs"), country="no"),
        dataset("d4", ("HTML", "https://x.test/page"), country="no"),
    ]
    db = sqlite3.connect(":memory:")
    db.executescript(h.SCHEMA)
    summary = h.harvest(
        db, ["wfs"], fetch=FakePortal(sets), delay=0, log=lambda *a: None
    )
    assert summary == {"wfs": (4, 4)}
    rows = {r["url"]: r for r in h.summarize(db)}
    assert set(rows) == {"https://x.test/geoserver/ows", "https://y.test/wfs"}
    assert rows["https://x.test/geoserver/ows"]["datasets"] == 2
    assert rows["https://y.test/wfs"]["country"] == "NO"
    # harvesting again changes nothing
    h.harvest(db, ["wfs"], fetch=FakePortal(sets), delay=0, log=lambda *a: None)
    assert db.execute("SELECT COUNT(*) FROM endpoint").fetchone()[0] == 2
    assert db.execute("SELECT COUNT(*) FROM hit").fetchone()[0] == 3


def test_a_capped_harvest_says_it_is_incomplete():
    db = sqlite3.connect(":memory:")
    db.executescript(h.SCHEMA)
    portal = FakePortal(
        [dataset(f"d{i}", ("WFS_SRVC", f"https://x.test/{i}/wfs")) for i in range(6)]
    )
    h.harvest(db, ["wfs"], fetch=portal, delay=0, max_pages=1, log=lambda *a: None)
    reported, seen, complete = db.execute(
        "SELECT reported, seen, complete FROM run"
    ).fetchone()
    assert (reported, seen, complete) == (6, 2, 0)


def test_the_report_separates_known_known_host_and_new(tmp_path):
    db = sqlite3.connect(":memory:")
    db.executescript(h.SCHEMA)
    sets = [
        dataset("d1", ("WFS_SRVC", "https://known.test/wfs"), country="fr"),
        dataset("d2", ("WFS_SRVC", "https://known.test/other/wfs"), country="fr"),
        dataset("d3", ("WFS_SRVC", "https://fresh.test/wfs"), country="de"),
        dataset("d4", ("WFS_SRVC", "https://gated.test/wfs?key=abc"), country="de"),
    ]
    h.harvest(db, ["wfs"], fetch=FakePortal(sets), delay=0, log=lambda *a: None)
    out = tmp_path / "report.md"
    rows = h.write_report(
        db, out, exact={("wfs", "https://known.test/wfs")}, hosts={"known.test"}
    )
    classes = {r["url"]: r["class"] for r in rows}
    assert classes["https://known.test/wfs"] == "known"
    assert classes["https://known.test/other/wfs"] == "known host"
    assert classes["https://fresh.test/wfs"] == "new"
    text = out.read_text(encoding="utf8")
    assert "https://fresh.test/wfs" in text and "known.test" in text
    assert "## Most-referenced new sites" in text and "## Large sites" in text
    assert "gated.test" not in text
    assert "1 endpoints carry a key or token" in text


def test_every_protocol_has_format_ids_and_the_declared_map_covers_them():
    for protocol, ids in h.FORMAT_IDS.items():
        assert ids
        for fmt in ids:
            assert h.DECLARED[fmt.lower()] == protocol


def test_a_scroll_that_fails_keeps_what_was_read_and_goes_on():
    db = sqlite3.connect(":memory:")
    db.executescript(h.SCHEMA)
    portal = FakePortal(
        [dataset(f"d{i}", ("WFS_SRVC", f"https://x.test/{i}/wfs")) for i in range(6)]
    )

    def flaky(url):
        if "/scroll" in url and "scrollId=2" in url:
            raise RuntimeError("scroll context expired")
        return portal(url)

    messages = []
    summary = h.harvest(db, ["wfs", "wmts"], fetch=flaky, delay=0, log=messages.append)
    assert summary["wfs"] == (6, 2)
    assert db.execute("SELECT complete FROM run WHERE protocol='wfs'").fetchone() == (
        0,
    )
    assert any("stopped after page 1" in m for m in messages)
    assert "wmts" in summary  # the next type still ran


def test_a_hosting_platform_is_set_apart_and_the_last_run_is_the_one_reported(tmp_path):
    db = sqlite3.connect(":memory:")
    db.executescript(h.SCHEMA)
    platform = [
        dataset(
            f"p{i}", ("WFS_SRVC", f"https://hosting.test/ows/{i}/wfs"), country="de"
        )
        for i in range(h.PLATFORM_ENDPOINTS + 5)
    ]
    ordinary = [dataset("o1", ("WFS_SRVC", "https://small.test/wfs"), country="fr")]
    portal = FakePortal(platform + ordinary, page=500)

    # a failed first run, then a complete one
    def broken(url):
        raise RuntimeError("network unreachable")

    h.harvest(db, ["wfs"], fetch=broken, delay=0, log=lambda *a: None)
    h.harvest(db, ["wfs"], fetch=portal, delay=0, log=lambda *a: None)
    out = tmp_path / "r.md"
    h.write_report(db, out, exact=set(), hosts=set())
    text = out.read_text(encoding="utf8")
    platforms, rest = text.split("## Large sites")[1].split(
        "## Most-referenced new sites"
    )
    assert "hosting.test" in platforms and "small.test" not in platforms
    assert "## Large sites" in text
    assert "small.test" in rest.split("## By country")[0]
    assert (
        "https://hosting.test/ows/1/wfs" not in text
    )  # platform endpoints are not listed one by one
    assert "| wfs | all |" in text and "NO: stopped early" not in text


def test_a_host_name_alone_does_not_make_a_label_believable():
    assert (
        h.classify(
            "https://service.kreis-heinsberg.de/dienstleistungen/538615/show",
            "WFS_SRVC",
        )
        is None
    )
    assert (
        h.classify("https://x.test/ows/services/org.1_wfs/org.2", "WFS_SRVC")[
            "protocol"
        ]
        == "wfs"
    )
