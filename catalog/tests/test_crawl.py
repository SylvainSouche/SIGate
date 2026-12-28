"""Tests for catalog/crawl.py: what is done and todo, the shards, the time
budget, restarting, merging. No network: the scraping is a stand-in.

Run: python3 -m pytest catalog/tests -q
"""

import datetime
import json
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import catalog_lib as lib  # noqa: E402
import crawl  # noqa: E402

NOW = datetime.datetime(2026, 11, 12, 12, 0, tzinfo=datetime.timezone.utc)


def item(id_, country, host=None, protocol="WMS", skip="", url=None):
    host = host or f"{id_.split(':')[0]}.test"
    return {
        "id": id_,
        "source_key": id_.split(":")[0],
        "display_name": id_,
        "organisation": "Org",
        "country": country,
        "role": "",
        "gateway_type": "wmts_wms",
        "protocol": protocol,
        "url": url or f"https://{host}/ows",
        "host": host,
        "skip": skip,
    }


def row(status="ok", days=1, url=None, attempts=0, layers=3, error=""):
    when = NOW - datetime.timedelta(days=days)
    return {
        "status": status,
        "attempts": attempts,
        "checked_at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "url": url,
        "layers": layers,
        "error": error,
    }


# ------------------------------------------------------------- done and todo


def test_what_is_done_and_what_is_todo():
    items = [
        item("a:wms:0", "France"),
        item("b:wms:0", "France"),
        item("c:wms:0", "Spain"),
        item("d:wms:0", "Spain"),
        item("e:wms:0", "Italy"),
        item("f:wms:0", "Italy"),
        item("g:wms:0", "Italy"),
    ]
    state = {
        "a:wms:0": row("ok", days=2, url=items[0]["url"]),  # fresh and worked
        "b:wms:0": row("ok", days=45, url=items[1]["url"]),  # stale
        "c:wms:0": row("ok", days=2, url="https://old.test/ows"),  # address changed
        "d:wms:0": row(
            "error", days=2, url=items[3]["url"], attempts=1, error="HTTP 500"
        ),  # retry
        "e:wms:0": row(
            "error", days=2, url=items[4]["url"], attempts=3, error="HTTP 404"
        ),  # given up
        "f:wms:0": row("skipped", days=2, url=items[5]["url"], layers=0),
    }
    done, todo = crawl.classify(items, state, NOW, refresh_days=30, max_attempts=3)
    assert {d["id"] for d in done} == {"a:wms:0", "e:wms:0", "f:wms:0"}
    why = {t["id"]: t["why"] for t in todo}
    assert why["b:wms:0"].startswith("stale (45 days)")
    assert why["c:wms:0"] == "address changed"
    assert why["d:wms:0"].startswith("retry, attempt 2 of 3: HTTP 500")
    assert why["g:wms:0"] == "never crawled"
    assert [t["attempts"] for t in todo if t["id"] == "d:wms:0"] == [1]


# -------------------------------------------------------------------- shards


def test_no_country_is_in_two_shards_and_the_load_is_balanced():
    todo = [
        item(f"s{i}:wms:0", c)
        for i, c in enumerate(
            ["France"] * 6
            + ["Spain"] * 5
            + ["Italy"] * 3
            + ["Iceland"] * 2
            + ["Norway"] * 2
        )
    ]
    shards = crawl.assign_shards(todo, 3)
    seen = {}
    for s in shards:
        for c in s["countries"]:
            assert c not in seen, f"{c} is in two shards"
            seen[c] = s["shard"]
    assert set(seen) == {"France", "Spain", "Italy", "Iceland", "Norway"}
    loads = sorted(len(s["services"]) for s in shards)
    assert loads == [5, 6, 7] and sum(loads) == len(todo)
    assert sorted(i for s in shards for i in s["services"]) == sorted(
        t["id"] for t in todo
    )


def test_services_of_one_country_are_contiguous_within_a_shard():
    todo = [
        item("a:wms:0", "France"),
        item("b:wms:0", "Spain"),
        item("c:wms:0", "France"),
        item("d:wms:0", "Spain"),
    ]
    (shard,) = crawl.assign_shards(todo, 1)
    countries = [
        next(t["country"] for t in todo if t["id"] == i) for i in shard["services"]
    ]
    changes = sum(1 for x, y in zip(countries, countries[1:]) if x != y)
    assert changes == 1  # France France Spain Spain, not interleaved


def test_countries_sharing_a_host_travel_together_but_shared_platforms_do_not_count():
    items = [
        item("a:wms:0", "Austria", host="geo.shared-agency.test"),
        item("b:wms:0", "Italy", host="geo.shared-agency.test"),
        item("c:wms:0", "Chile", host="services1.arcgis.com"),
        item("d:wms:0", "Spain", host="services1.arcgis.com"),
        item("e:wms:0", "Norway"),
    ]
    groups = crawl.country_groups(items)
    assert ["Austria", "Italy"] in groups
    assert ["Chile"] in groups and ["Spain"] in groups  # arcgis.com says nothing
    shards = crawl.assign_shards(items, 5)
    owner = {c: s["shard"] for s in shards for c in s["countries"]}
    assert owner["Austria"] == owner["Italy"]


def test_empty_shards_are_not_made():
    shards = crawl.assign_shards([item("a:wms:0", "France")], 6)
    assert len(shards) == 1


# ---------------------------------------------------------------- time budget


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


def test_the_budget_stops_before_a_service_that_might_not_fit():
    clock = Clock()
    budget = crawl.Budget(10, reserve=60, clock=clock)  # 600 s
    assert budget.can_start(240)  # 600 >= 300
    clock.t += 299
    assert budget.can_start(240)  # 301 left >= 300
    clock.t += 2
    assert not budget.can_start(240)  # 299 left


def test_the_same_host_is_paced():
    clock = Clock()
    pacer = crawl.HostPacer(2.0, clock=clock, sleep=clock.sleep)
    pacer.wait("a.test")
    start = clock.t
    pacer.wait("b.test")
    assert clock.t == start  # another host: no wait
    pacer.wait("a.test")
    assert clock.t - start == 2.0


def test_a_call_that_does_not_come_back_is_abandoned():
    import time

    ok, value = crawl.call_with_timeout(lambda: time.sleep(5), 0.1)
    assert not ok and "timeout" in value
    assert crawl.call_with_timeout(lambda: 7, 1) == (True, 7)
    ok, value = crawl.call_with_timeout(lambda: 1 / 0, 1)
    assert not ok and "ZeroDivisionError" in value


# ------------------------------------------------------------------ run/resume


def fake_result(layers=2, status="ok"):
    return {
        "status": status,
        "protocol": "WMS",
        "meta": {
            "title": "T",
            "abstract": "A",
            "version": "1.3.0",
            "provider_name": "P",
            "extra_fact": "x",
        },
        "layers": [
            {
                "name": f"l{n}",
                "title": f"L{n}",
                "abstract": "",
                "keywords": "k",
                "path": "",
                "crs": "EPSG:4326,EPSG:3857",
                "bbox": "0,0,1,1",
                "queryable": 1,
                "styles": 1,
                "metadata_url": "",
                "props": {"a": 1},
            }
            for n in range(layers)
        ],
        "software": "GeoServer",
        "cap_url": "https://x.test/ows?SERVICE=WMS",
        "error": "" if status == "ok" else "boom",
    }


def make_plan(items, shards=1):
    plan = crawl.make_plan(items, {}, shards, NOW)
    return plan


def tables(path):
    con = sqlite3.connect(path)
    names = [
        r[0]
        for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
    ]
    con.close()
    return names


def test_a_shard_run_writes_the_two_tables(tmp_path):
    items = [
        item("a:wms:0", "France"),
        item("b:wms:0", "France", skip="needs a key or token"),
    ]
    plan = make_plan(items)
    summary = crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=lambda i: fake_result(),
        pause=0,
        log=lambda *a: None,
    )
    assert summary == {"done": 2, "left": [], "stopped": ""}
    assert tables(tmp_path / "s.sqlite") == ["layer", "service"]
    con = sqlite3.connect(tmp_path / "s.sqlite")
    ok = con.execute(
        "SELECT status, layer_count, version, provider_name, software, extra, attempts FROM service WHERE id='a:wms:0'"
    ).fetchone()
    assert (
        ok[:5] == ("ok", 2, "1.3.0", "P", "GeoServer")
        and json.loads(ok[5]) == {"extra_fact": "x"}
        and ok[6] == 0
    )
    skipped = con.execute(
        "SELECT status, error, layer_count FROM service WHERE id='b:wms:0'"
    ).fetchone()
    assert skipped == ("skipped", "needs a key or token", 0)
    assert (
        con.execute("SELECT COUNT(*) FROM layer WHERE service_id='a:wms:0'").fetchone()[
            0
        ]
        == 2
    )
    layer = con.execute(
        "SELECT name, crs, crs_count, props FROM layer WHERE service_id='a:wms:0' ORDER BY id"
    ).fetchone()
    assert layer == ("l0", "EPSG:4326,EPSG:3857", 2, '{"a": 1}')


def test_a_failing_service_is_recorded_and_the_crawl_goes_on(tmp_path):
    items = [
        item("a:wms:0", "France"),
        item("b:wms:0", "France"),
        item("c:wms:0", "France"),
    ]
    plan = make_plan(items)

    def parse(i):
        if i["id"] == "a:wms:0":
            return fake_result(status="error")
        if i["id"] == "b:wms:0":
            raise RuntimeError("kaput")
        return fake_result()

    crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=parse,
        pause=0,
        log=lambda *a: None,
    )
    con = sqlite3.connect(tmp_path / "s.sqlite")
    rows = {
        r[0]: r[1:]
        for r in con.execute("SELECT id, status, error, attempts FROM service")
    }
    assert rows["a:wms:0"] == ("error", "boom", 1)
    assert (
        rows["b:wms:0"][0] == "error"
        and "kaput" in rows["b:wms:0"][1]
        and rows["b:wms:0"][2] == 1
    )
    assert rows["c:wms:0"] == ("ok", "", 0)


def test_running_out_of_time_stops_cleanly_and_the_next_run_carries_on(tmp_path):
    clock = Clock()
    items = [item(f"s{n}:wms:0", "France") for n in range(6)]
    plan = make_plan(items)
    budget = crawl.Budget(
        10, reserve=60, clock=clock
    )  # 600 s; a service may take 240 s

    def parse(i):
        clock.t += 100  # every service takes 100 s
        return fake_result()

    first = crawl.run_shard(
        plan,
        0,
        tmp_path / "s1.sqlite",
        budget,
        service_timeout=240,
        parse=parse,
        pause=0,
        log=lambda *a: None,
    )
    # starts at 600 left (>=300), 500, 400, 300; at 200 left it must stop
    assert (
        first["done"] == 4
        and len(first["left"]) == 2
        and "out of time" in first["stopped"]
    )
    assert len(crawl.load_state(tmp_path / "s1.sqlite")) == 4

    merged = tmp_path / "state.sqlite"
    crawl.merge(None, [tmp_path / "s1.sqlite"], merged)
    state = crawl.load_state(merged)
    done, todo = crawl.classify(items, state)
    assert len(done) == 4 and sorted(t["id"] for t in todo) == sorted(first["left"])

    plan2 = crawl.make_plan(items, state, 1)
    assert plan2["shards"][0]["services"] == first["left"] and plan2["done"] == 4
    second = crawl.run_shard(
        plan2,
        0,
        tmp_path / "s2.sqlite",
        crawl.Budget(60),
        parse=lambda i: fake_result(),
        pause=0,
        log=lambda *a: None,
    )
    assert second["done"] == 2 and not second["left"]
    crawl.merge(merged, [tmp_path / "s2.sqlite"], merged)
    done, todo = crawl.classify(items, crawl.load_state(merged))
    assert len(done) == 6 and not todo


def test_a_shard_database_that_already_has_services_is_not_redone(tmp_path):
    items = [item("a:wms:0", "France"), item("b:wms:0", "France")]
    plan = make_plan(items)
    calls = []
    parse = lambda i: calls.append(i["id"]) or fake_result()  # noqa: E731
    crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=parse,
        pause=0,
        log=lambda *a: None,
    )
    crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=parse,
        pause=0,
        log=lambda *a: None,
    )
    assert calls == ["a:wms:0", "b:wms:0"]


def test_attempts_count_up_across_runs_until_the_service_is_given_up(tmp_path):
    items = [item("a:wms:0", "France")]
    state = {}
    for expected in (1, 2, 3):
        plan = crawl.make_plan(items, state, 1, NOW)
        assert plan["todo"] == 1
        path = tmp_path / f"s{expected}.sqlite"
        crawl.run_shard(
            plan,
            0,
            path,
            crawl.Budget(60),
            parse=lambda i: fake_result(status="error"),
            pause=0,
            log=lambda *a: None,
        )
        crawl.merge(
            tmp_path / "state.sqlite" if state else None,
            [path],
            tmp_path / "state.sqlite",
        )
        state = crawl.load_state(tmp_path / "state.sqlite")
        assert state["a:wms:0"]["attempts"] == expected
    plan = crawl.make_plan(items, state, 1)
    assert (
        plan["todo"] == 0 and plan["done"] == 1
    )  # three failures: left alone until it is stale


# --------------------------------------------------------------------- merge


def test_merging_replaces_services_and_their_layers_and_renumbers(tmp_path):
    def shard(name, spec):
        path = tmp_path / name
        con = crawl.open_db(path)
        for service_id, layers, title in spec:
            r = crawl.service_row(
                item(service_id, "France"),
                fake_result(layers),
                1,
                0.5,
                "2026-11-12T10:00:00Z",
            )
            r["title"] = title
            crawl.store_service(con, r, fake_result(layers)["layers"])
        con.close()
        return path

    prev = shard("prev.sqlite", [("a:wms:0", 2, "old a"), ("b:wms:0", 3, "old b")])
    new = shard("new.sqlite", [("b:wms:0", 1, "new b"), ("c:wms:0", 4, "new c")])
    out = tmp_path / "out.sqlite"
    assert crawl.merge(prev, [new], out) == (3, 2 + 1 + 4)
    con = sqlite3.connect(out)
    titles = dict(con.execute("SELECT id, title FROM service"))
    assert titles == {"a:wms:0": "old a", "b:wms:0": "new b", "c:wms:0": "new c"}
    counts = dict(
        con.execute("SELECT service_id, COUNT(*) FROM layer GROUP BY service_id")
    )
    assert counts == {"a:wms:0": 2, "b:wms:0": 1, "c:wms:0": 4}
    ids = [r[0] for r in con.execute("SELECT id FROM layer ORDER BY id")]
    assert ids == list(range(1, 8))
    assert tables(out) == ["layer", "service"]
    assert not list(tmp_path.glob("*.merging"))


def test_merging_with_nothing_makes_an_empty_valid_database(tmp_path):
    out = tmp_path / "out.sqlite"
    assert crawl.merge(None, [], out) == (0, 0)
    assert tables(out) == ["layer", "service"]


def test_merging_into_the_previous_file_works(tmp_path):
    path = tmp_path / "state.sqlite"
    con = crawl.open_db(path)
    crawl.store_service(
        con,
        crawl.service_row(
            item("a:wms:0", "France"), fake_result(), 1, 0.1, "2026-11-12T10:00:00Z"
        ),
        fake_result()["layers"],
    )
    con.close()
    assert crawl.merge(path, [], path) == (1, 2)


# ------------------------------------------------------------------ progress


def test_progress_lists_what_is_done_and_what_is_todo(tmp_path):
    items = [item("a:wms:0", "France"), item("b:wms:0", "Spain")]
    state = {"a:wms:0": row("ok", days=3, url=items[0]["url"], layers=12)}
    data = crawl.write_progress(items, state, tmp_path, NOW)
    assert [d["id"] for d in data["done"]] == ["a:wms:0"] and data["done"][0][
        "note"
    ] == "ok, 12 layers"
    assert data["todo"] == [
        {"id": "b:wms:0", "country": "Spain", "why": "never crawled"}
    ]
    text = (tmp_path / "PROGRESS.md").read_text(encoding="utf8")
    assert (
        "1 of 2 services done, 1 to do" in text
        and "`b:wms:0`" in text
        and "| France | 1 | 0 |" in text
    )
    assert (
        json.loads((tmp_path / "progress.json").read_text(encoding="utf8"))["total"]
        == 2
    )


# ---------------------------------------------------------------- the seed


def test_the_seed_is_listed_completely_with_stable_ids():
    items = crawl.all_services()
    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids)) and len(items) > 100
    kinds = {i["gateway_type"] for i in items}
    assert {"wmts_wms", "wfs", "arcgis_rest", "wcs"} <= kinds
    assert "lmi_is:wcs:0" in ids and "lmi_is:wfs:0" in ids
    crawlable = [i for i in items if not i["skip"]]
    assert crawlable and all(i["protocol"] for i in crawlable)
    assert all(
        i["protocol"] == "" and "file catalog" in i["skip"]
        for i in items
        if i["gateway_type"] in ("stac", "geonorge_catalog", "csw")
    )
    assert all(
        "key or token" in i["skip"]
        for i in items
        if i["skip"] and i["gateway_type"] not in ("stac", "geonorge_catalog", "csw")
    )


def test_the_whole_seed_can_be_planned_in_shards():
    plan = crawl.make_plan(crawl.all_services(), {}, 4)
    assert plan["todo"] == plan["total"] and plan["done"] == 0
    assert 1 < len(plan["shards"]) <= 4
    owner = {}
    for s in plan["shards"]:
        for c in s["countries"]:
            assert owner.setdefault(c, s["shard"]) == s["shard"]


# ----------------------------------------------------------------------- WCS


def test_wcs_capabilities_are_parsed_by_the_shared_parser():
    xml = b"""<wcs:WCS_Capabilities version="1.0.0" xmlns:wcs="http://www.opengis.net/wcs"
     xmlns:gml="http://www.opengis.net/gml" xmlns:xlink="http://www.w3.org/1999/xlink">
    <wcs:Service><wcs:description>About</wcs:description><wcs:name>WCS</wcs:name><wcs:label>My WCS</wcs:label>
     <wcs:keywords><wcs:keyword>wind</wcs:keyword></wcs:keywords>
     <wcs:responsibleParty><wcs:individualName>Jo</wcs:individualName><wcs:organisationName>Agency</wcs:organisationName>
      <wcs:contactInfo><wcs:address><wcs:electronicMailAddress>a@b.test</wcs:electronicMailAddress></wcs:address></wcs:contactInfo></wcs:responsibleParty>
     <wcs:fees>NONE</wcs:fees><wcs:accessConstraints>CC BY</wcs:accessConstraints></wcs:Service>
    <wcs:ContentMetadata><wcs:CoverageOfferingBrief>
     <wcs:metadataLink xlink:href="https://meta.test/1"/><wcs:description>Wind</wcs:description>
     <wcs:name>ws:wind</wcs:name><wcs:label>Wind speed</wcs:label>
     <wcs:lonLatEnvelope><gml:pos>-25 63</gml:pos><gml:pos>-13 67</gml:pos></wcs:lonLatEnvelope>
     <wcs:keywords><wcs:keyword>air</wcs:keyword><wcs:keyword>WCS</wcs:keyword></wcs:keywords>
    </wcs:CoverageOfferingBrief></wcs:ContentMetadata></wcs:WCS_Capabilities>"""
    root = ET.fromstring(xml)
    assert lib.detect_ogc(root) == "WCS"
    meta, layers = lib.parse_wcs(root)
    assert (
        meta["title"] == "My WCS"
        and meta["provider_name"] == "Agency"
        and meta["contact_email"] == "a@b.test"
    )
    assert (
        meta["fees"] == "NONE"
        and meta["access_constraints"] == "CC BY"
        and meta["keywords"] == "wind"
    )
    assert layers[0]["name"] == "ws:wind" and layers[0]["title"] == "Wind speed"
    assert (
        layers[0]["bbox"] == "-25,63,-13,67"
        and layers[0]["metadata_url"] == "https://meta.test/1"
    )
    assert layers[0]["keywords"] == "air; WCS"
    assert "request=GetCapabilities" in lib.capabilities_url(
        "https://x.test/ows", "WCS"
    ).replace("REQUEST", "request")


def test_merge_best_keeps_a_success_over_a_later_failure(tmp_path):
    def db(name, spec):
        path = tmp_path / name
        con = crawl.open_db(path)
        for service_id, status, layers, when in spec:
            result = fake_result(layers, status)
            r = crawl.service_row(item(service_id, "France"), result, 1, 0.1, when)
            crawl.store_service(con, r, result["layers"])
        con.close()
        return path

    github = db(
        "gh.sqlite",
        [
            ("a:wms:0", "ok", 3, "2026-11-11T17:12:00Z"),
            ("b:wms:0", "error", 0, "2026-11-11T17:12:00Z"),
            ("c:wms:0", "ok", 5, "2026-11-11T17:12:00Z"),
        ],
    )
    local = db(
        "local.sqlite",
        [
            ("a:wms:0", "error", 0, "2026-11-11T17:30:00Z"),
            ("b:wms:0", "ok", 2, "2026-11-11T17:00:00Z"),
            ("c:wms:0", "ok", 4, "2026-11-11T17:40:00Z"),
            ("d:wms:0", "error", 0, "2026-11-11T17:00:00Z"),
        ],
    )
    last = tmp_path / "last.sqlite"
    best = tmp_path / "best.sqlite"
    crawl.merge(github, [local], last)
    crawl.merge(github, [local], best, best=True)
    rows = lambda p: {
        r[0]: r[1:]
        for r in sqlite3.connect(p).execute(
            "SELECT id, status, layer_count FROM service"
        )
    }  # noqa: E731
    assert rows(last)["a:wms:0"] == ("error", 0)  # the last one wins, however bad
    assert rows(best) == {
        "a:wms:0": ("ok", 3),  # a later failure does not replace a success
        "b:wms:0": ("ok", 2),  # a success replaces an earlier failure
        "c:wms:0": ("ok", 4),  # two successes: the more recent check
        "d:wms:0": ("error", 0),
    }
    layers = dict(
        sqlite3.connect(best).execute(
            "SELECT service_id, COUNT(*) FROM layer GROUP BY service_id"
        )
    )
    assert layers == {
        "a:wms:0": 3,
        "b:wms:0": 2,
        "c:wms:0": 4,
    }  # layers follow the kept row


# ------------------------------------------------- a host that keeps failing


def breaker_result():
    return {
        "status": "error",
        "error": "skipped: host failed 3 times in a row",
        "meta": {},
        "layers": [],
        "protocol": "WFS",
    }


def test_services_refused_by_the_circuit_breaker_are_tried_again_after_a_cool_down(
    tmp_path,
):
    items = [item(f"s{n}:wfs:0", "Norway", host="wfs.test") for n in range(4)]
    plan = make_plan(items)
    state = {"reset": False, "naps": []}

    def parse(i):
        # the host "fails" for the first services, then the breaker refuses the rest
        if not state["reset"] and i["id"] != "s0:wfs:0":
            return breaker_result()
        return fake_result()

    def reset():
        state["reset"] = True

    summary = crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=parse,
        pause=0,
        log=lambda *a: None,
        cooldown=120,
        reset_hosts=reset,
        sleep=state["naps"].append,
    )
    assert state["naps"] == [120]  # waited once, for the cool-down
    assert summary == {"done": 4, "left": [], "stopped": ""}
    con = sqlite3.connect(tmp_path / "s.sqlite")
    assert {
        r[0]: (r[1], r[2])
        for r in con.execute("SELECT id, status, attempts FROM service")
    } == {f"s{n}:wfs:0": ("ok", 0) for n in range(4)}


def test_a_refusal_is_not_a_failed_attempt_when_there_is_no_time_for_a_second_try(
    tmp_path,
):
    items = [
        item("a:wfs:0", "Norway", host="x.test"),
        item("b:wfs:0", "Norway", host="x.test"),
    ]
    plan = crawl.make_plan(items, {}, 1, NOW)
    plan["services"]["b:wfs:0"]["attempts"] = 1  # it has failed once before for real
    clock = Clock()
    # 540 s: less than a 300 s cool-down + a 240 s service + a 60 s reserve
    budget = crawl.Budget(9, reserve=60, clock=clock)
    parse = lambda i: fake_result() if i["id"] == "a:wfs:0" else breaker_result()  # noqa: E731
    crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        budget,
        parse=parse,
        pause=0,
        log=lambda *a: None,
        cooldown=300,
        sleep=clock.sleep,
    )
    con = sqlite3.connect(tmp_path / "s.sqlite")
    row = con.execute(
        "SELECT status, attempts, error FROM service WHERE id='b:wfs:0'"
    ).fetchone()
    assert (
        row[0] == "error" and row[1] == 1 and row[2].startswith("skipped: host failed")
    )  # still 1, not 2
    assert clock.t == 1000.0  # it did not wait


def test_a_service_that_fails_again_after_the_cool_down_counts_as_an_attempt(tmp_path):
    items = [item("a:wfs:0", "Norway", host="x.test")]
    plan = make_plan(items)
    calls = []

    def parse(i):
        calls.append(1)
        return (
            breaker_result() if len(calls) == 1 else fake_result(status="error")
        )  # then it fails for real

    crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=parse,
        pause=0,
        log=lambda *a: None,
        cooldown=1,
        sleep=lambda s: None,
    )
    row = (
        sqlite3.connect(tmp_path / "s.sqlite")
        .execute("SELECT status, attempts, error FROM service")
        .fetchone()
    )
    assert row == ("error", 1, "boom")


def test_a_second_refusal_after_the_cool_down_is_still_not_an_attempt(tmp_path):
    items = [item("a:wfs:0", "Norway", host="x.test")]
    plan = make_plan(items)
    crawl.run_shard(
        plan,
        0,
        tmp_path / "s.sqlite",
        crawl.Budget(60),
        parse=lambda i: breaker_result(),
        pause=0,
        log=lambda *a: None,
        cooldown=1,
        sleep=lambda s: None,
    )
    row = (
        sqlite3.connect(tmp_path / "s.sqlite")
        .execute("SELECT status, attempts FROM service")
        .fetchone()
    )
    assert row == ("error", 0)  # the next run asks again


# ------------------------------------------------- the catalogue-form database


def crawl_db_with(tmp_path, specs):
    """A crawl database with services given as (id, organisation, country, status, layers)."""
    path = tmp_path / "crawl.sqlite"
    con = crawl.open_db(path)
    for service_id, organisation, country, status, layer_count in specs:
        it = dict(
            item(service_id, country),
            organisation=organisation,
            skip="file catalog" if status == "skipped" else "",
        )
        result = None if status == "skipped" else fake_result(layer_count, status)
        row = crawl.service_row(it, result, 1, 0.1, "2026-11-12T08:00:00Z")
        crawl.store_service(con, row, (result or {}).get("layers") or [])
    con.close()
    return path


def objects(path):
    con = sqlite3.connect(path)
    found = {
        (r[0], r[1])
        for r in con.execute(
            "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND name NOT LIKE '%\\_fts\\_%' ESCAPE '\\'"
        )
    }
    con.close()
    return found


def test_the_catalogue_database_has_exactly_the_schema_of_build_catalog(tmp_path):
    import build_catalog

    blank = tmp_path / "blank.sqlite"
    sqlite3.connect(blank).executescript(build_catalog.SCHEMA)
    out = tmp_path / "catalog.sqlite"
    crawl.to_catalog_db(
        crawl_db_with(tmp_path, [("a:wms:0", "Agency", "France", "ok", 2)]),
        out,
        log=lambda *a: None,
    )
    assert objects(out) == objects(
        blank
    )  # entity, source, service, layer, discovered, document, run, fts, layer_doc...


def test_services_are_grouped_by_organisation_into_entities_and_sources(tmp_path):
    src = crawl_db_with(
        tmp_path,
        [
            ("a:wms:0", "Kartverket", "Norway", "ok", 3),
            ("a:wfs:0", "Kartverket", "Norway", "ok", 5),
            ("b:wfs:0", "Kartverket", "Norway", "error", 0),
            ("c:wms:0", "IGN", "France", "ok", 2),
            ("d:stac:0", "IGN", "France", "skipped", 0),
        ],
    )
    out = tmp_path / "catalog.sqlite"
    # layers: the three working services have 3 + 5 + 2; the failed and skipped ones none
    assert crawl.to_catalog_db(src, out, log=lambda *a: None) == (2, 5, 10)
    con = sqlite3.connect(out)
    assert con.execute(
        "SELECT organisation, country FROM entity ORDER BY id"
    ).fetchall() == [("IGN", "France"), ("Kartverket", "Norway")]
    assert con.execute(
        "SELECT s.protocol, s.status, COUNT(*) FROM service s JOIN entity e ON e.id=s.entity_id "
        "WHERE e.organisation='Kartverket' GROUP BY 1,2 ORDER BY 1,2"
    ).fetchall() == [
        ("WMS", "error", 1),
        ("WMS", "ok", 2),
    ]  # the fake services all say WMS
    # one source per source key: a, b, c and d (the two "a" services share one)
    assert con.execute("SELECT COUNT(*) FROM source").fetchone()[0] == 4
    assert (
        con.execute("SELECT COUNT(*) FROM service WHERE origin='seed'").fetchone()[0]
        == 5
    )
    # integer ids, and every layer points at an existing service
    assert (
        con.execute(
            "SELECT COUNT(*) FROM layer WHERE service_id NOT IN (SELECT id FROM service)"
        ).fetchone()[0]
        == 0
    )
    assert con.execute(
        "SELECT status, error FROM service WHERE source_key='d'"
    ).fetchone() == ("skipped", "file catalog")


def test_layer_text_is_searchable_and_the_view_shows_working_services_only(tmp_path):
    src = crawl_db_with(
        tmp_path,
        [
            ("a:wms:0", "Agency", "Italy", "ok", 3),
            ("b:wms:0", "Agency", "Italy", "error", 0),
        ],
    )
    out = tmp_path / "catalog.sqlite"
    crawl.to_catalog_db(src, out, log=lambda *a: None)
    con = sqlite3.connect(out)
    hits = con.execute(
        "SELECT l.name, e.organisation FROM layer_fts f JOIN layer l ON l.id=f.rowid "
        "JOIN service s ON s.id=l.service_id JOIN entity e ON e.id=s.entity_id WHERE layer_fts MATCH 'k'"
    ).fetchall()  # fake_result gives every layer the keyword 'k'
    assert len(hits) == 3 and hits[0][1] == "Agency"
    view = con.execute(
        "SELECT service_url, name, keywords, country FROM layer_doc"
    ).fetchall()
    assert (
        len(view) == 3
        and {v[3] for v in view} == {"Italy"}
        and all(v[2] == "k" for v in view)
    )


def test_metadata_links_become_documents_capped_per_service(tmp_path):
    path = tmp_path / "crawl.sqlite"
    con = crawl.open_db(path)
    result = fake_result(60)
    for n, layer in enumerate(result["layers"]):
        layer["metadata_url"] = f"https://meta.test/{n:03d}" if n < 55 else ""
    row = crawl.service_row(
        item("a:wms:0", "Spain"), result, 1, 0.1, "2026-11-12T08:00:00Z"
    )
    crawl.store_service(con, row, result["layers"])
    con.close()
    out = tmp_path / "catalog.sqlite"
    crawl.to_catalog_db(path, out, log=lambda *a: None)
    docs = (
        sqlite3.connect(out)
        .execute("SELECT kind, path_or_url, note FROM document ORDER BY path_or_url")
        .fetchall()
    )
    assert len(docs) == crawl.MAX_LINKS_PER_SERVICE == 50
    assert docs[0] == (
        "link",
        "https://meta.test/000",
        "layer metadata link, not downloaded",
    )


def test_the_catalogue_database_is_rebuilt_from_scratch_each_time(tmp_path):
    out = tmp_path / "catalog.sqlite"
    crawl.to_catalog_db(
        crawl_db_with(tmp_path, [("a:wms:0", "A", "France", "ok", 2)]),
        out,
        log=lambda *a: None,
    )
    again = crawl.to_catalog_db(
        crawl_db_with(
            tmp_path,
            [("a:wms:0", "A", "France", "ok", 2), ("b:wms:0", "B", "Spain", "ok", 1)],
        ),
        out,
        log=lambda *a: None,
    )
    assert again == (2, 2, 3)
    assert (
        sqlite3.connect(out).execute("SELECT COUNT(*) FROM entity").fetchone()[0] == 2
    )
    assert not list(tmp_path.glob("*.building"))
