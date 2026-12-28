#!/usr/bin/env python3
"""
crawl.py - ask every seeded service for all its layers, in shards, within a
time budget, so that a run can stop at any point and the next one carry on.
Built for the GitHub Action .github/workflows/crawl-services.yml, but it runs
anywhere:

    python3 catalog/crawl.py plan     --prev state/services.sqlite --shards 4 --out work/plan.json
    python3 catalog/crawl.py run      --plan work/plan.json --shard 0 --db work/shard-0.sqlite --deadline-minutes 300
    python3 catalog/crawl.py merge    --prev state/services.sqlite --out state/services.sqlite work/shard-*.sqlite
    python3 catalog/crawl.py progress --db state/services.sqlite --out-dir state
    python3 catalog/crawl.py catalog  --db state/services.sqlite --out state/sigate_catalog.sqlite

The scraping itself is catalog_lib.parse_service (the parsers behind
build_catalog.py); this file adds what a long unattended run needs.

The database has exactly two tables: `service` (one row per seeded service
with everything its capabilities said about itself, the outcome and when) and
`layer` (one row per layer, pointing at its service).

How the work is split and kept polite
  * A shard owns whole countries: no country is in two shards, so two shards
    never hit the same country's services at the same time. Countries whose
    services share a host (outside the big shared platforms) are kept in the
    same shard too, for the same reason.
  * Inside a shard everything is sequential, one service at a time, with a
    pause between requests to the same host.

How time is kept
  * `run` gets a deadline. Before starting a service it checks that the
    remaining time covers the longest one service may take (the per-service
    timeout) plus a reserve; if not it stops cleanly. A service that does not
    finish in its timeout is recorded as an error and the crawl goes on.
  * Every service is committed as soon as it is done, so even a killed run
    loses at most the service in progress.

How it restarts
  * The state is the merged database itself. `plan` compares it with the
    seed: a service is *done* when its row is fresh (ok, or skipped, or failed
    too often to retry now) and *todo* otherwise (never crawled, stale, address
    changed, or failed fewer than `--max-attempts` times). `progress` writes
    both lists to progress.json and PROGRESS.md.

Services it does not crawl are still listed, as `skipped` with the reason:
those that need a key or token (the automated run uses none) and file
catalogs (STAC, Geonorge, CSW), whose entries are not layers.
"""

import argparse
import datetime
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from build_catalog import SCHEMA as CATALOG_SCHEMA  # noqa: E402
from build_catalog import protocol_of  # noqa: E402
from catalog_lib import LAYER_COLUMNS, Fetcher, layer_row, parse_service  # noqa: E402

DEFAULT_REFRESH_DAYS = 30
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_SERVICE_TIMEOUT = 240  # seconds one service may take, all requests included
DEFAULT_RESERVE = 60  # seconds kept free at the end of the budget
DEFAULT_PAUSE = 1.0  # seconds between two services on the same host

# Hosts that serve many unrelated organisations: sharing one says nothing
# about sharing infrastructure with a neighbour country.
SHARED_PLATFORMS = (
    "arcgis.com",
    "arcgisonline.com",
    "cloudfront.net",
    "azurewebsites.net",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS service (
  id TEXT PRIMARY KEY,               -- source_key:gateway_type:index, as in sigate.api
  source_key TEXT, display_name TEXT, organisation TEXT, country TEXT, role TEXT,
  gateway_type TEXT, protocol TEXT, url TEXT, capabilities_url TEXT,
  version TEXT, software TEXT,
  status TEXT,                       -- ok | error | skipped
  error TEXT, attempts INTEGER, checked_at TEXT, duration_s REAL,
  title TEXT, abstract TEXT, keywords TEXT, fees TEXT, access_constraints TEXT,
  provider_name TEXT, provider_site TEXT, contact_name TEXT, contact_email TEXT,
  layer_count INTEGER,
  extra TEXT                         -- JSON: any other fact the service gave
);
CREATE TABLE IF NOT EXISTS layer (
  id INTEGER PRIMARY KEY,
  service_id TEXT REFERENCES service(id),
  name TEXT, title TEXT, abstract TEXT, keywords TEXT, path TEXT,
  crs TEXT, crs_count INTEGER, bbox TEXT, queryable INTEGER, styles INTEGER,
  metadata_url TEXT,
  props TEXT                         -- JSON: scales, attribution, formats... (protocol dependent)
);
CREATE INDEX IF NOT EXISTS layer_service ON layer(service_id);
"""
# fmt: off
SERVICE_COLUMNS = [
    "id", "source_key", "display_name", "organisation", "country", "role",
    "gateway_type", "protocol", "url", "capabilities_url", "version", "software",
    "status", "error", "attempts", "checked_at", "duration_s", "title", "abstract",
    "keywords", "fees", "access_constraints", "provider_name", "provider_site",
    "contact_name", "contact_email", "layer_count", "extra",
]
META_COLUMNS = {
    "version", "title", "abstract", "keywords", "fees", "access_constraints",
    "provider_name", "provider_site", "contact_name", "contact_email",
}
# fmt: on


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc
        )
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ the list


def all_services():
    """Every seeded gateway as a work item, in seed order, with the reason it
    is not crawled when it is not (`skip`)."""
    from sigate.sources.countries import canonical_country
    from sigate.sources.organisations import organisation_of
    from sigate.sources.seed import all_seed_sources

    items = []
    for source in all_seed_sources():
        counters = {}
        for gateway in source.gateways:
            index = counters.get(gateway.gateway_type, 0)
            counters[gateway.gateway_type] = index + 1
            protocol = protocol_of(gateway)
            skip = ""
            if gateway.auth.kind != "none":
                skip = "needs a key or token; the automated crawl uses none"
            elif protocol is None:
                skip = f"{gateway.gateway_type} is a file catalog: its entries are files, not layers"
            items.append(
                {
                    "id": f"{source.key}:{gateway.gateway_type}:{index}",
                    "source_key": source.key,
                    "display_name": source.display_name,
                    "organisation": organisation_of(source),
                    "country": canonical_country(source.country) or source.country,
                    "role": gateway.extra.get("role", ""),
                    "gateway_type": gateway.gateway_type,
                    "protocol": protocol or "",
                    "url": gateway.base_url,
                    "host": (urlsplit(gateway.base_url).hostname or "").lower(),
                    "skip": skip,
                }
            )
    return items


# --------------------------------------------------------------------- state


def load_state(db_path):
    """{service id: {status, attempts, checked_at, url, layers}} from a
    database written by this tool; {} when there is none."""
    if not db_path or not Path(db_path).exists():
        return {}
    con = sqlite3.connect(db_path)
    try:
        rows = con.execute(
            "SELECT id, status, attempts, checked_at, url, layer_count, error FROM service"
        ).fetchall()
    except sqlite3.DatabaseError:
        return {}
    finally:
        con.close()
    return {
        r[0]: {
            "status": r[1],
            "attempts": r[2] or 0,
            "checked_at": r[3],
            "url": r[4],
            "layers": r[5] or 0,
            "error": r[6] or "",
        }
        for r in rows
    }


def classify(
    items,
    state,
    now=None,
    refresh_days=DEFAULT_REFRESH_DAYS,
    max_attempts=DEFAULT_MAX_ATTEMPTS,
):
    """Splits the work list into (done, todo). Each todo item gets a `why`;
    each done item a `note`. A service is done when its row is fresh and
    either worked, was skipped, or has failed `max_attempts` times already."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    done, todo = [], []
    for item in items:
        row = state.get(item["id"])
        item = dict(item, attempts=(row or {}).get("attempts", 0))
        if row is None:
            todo.append(dict(item, why="never crawled"))
            continue
        if row["url"] != item["url"]:
            todo.append(dict(item, why="address changed"))
            continue
        checked = parse_time(row["checked_at"])
        age = (now - checked).days if checked else None
        if age is None or age >= refresh_days:
            todo.append(
                dict(item, why=f"stale ({age} days)" if age is not None else "no date")
            )
            continue
        if row["status"] == "error" and row["attempts"] < max_attempts:
            todo.append(
                dict(
                    item,
                    why=f"retry, attempt {row['attempts'] + 1} of {max_attempts}: {row['error'][:80]}",
                )
            )
            continue
        note = row["status"] + (f", {row['layers']} layers" if row["layers"] else "")
        done.append(
            dict(item, note=note, checked_at=row["checked_at"], status=row["status"])
        )
    return done, todo


# -------------------------------------------------------------------- shards


def country_groups(items):
    """Groups of countries that must not be crawled at the same time: each
    country alone, merged with every country whose services share a host
    (shared platforms excepted)."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    by_host = {}
    for item in items:
        find(item["country"])
        host = item["host"]
        if not host or host.endswith(SHARED_PLATFORMS):
            continue
        by_host.setdefault(host, set()).add(item["country"])
    for countries in by_host.values():
        countries = sorted(countries)
        for other in countries[1:]:
            parent[find(other)] = find(countries[0])
    groups = {}
    for country in list(parent):
        groups.setdefault(find(country), set()).add(country)
    return [sorted(g) for g in groups.values()]


def assign_shards(todo, shards):
    """Spreads the todo items over at most `shards` shards, whole country
    groups at a time, heaviest first onto the lightest shard. Returns
    [{"shard": i, "countries": [...], "services": [item ids in crawl order]}]."""
    groups = country_groups(todo)
    weight = {}
    for item in todo:
        weight[item["country"]] = weight.get(item["country"], 0) + 1
    groups.sort(key=lambda g: (-sum(weight.get(c, 0) for c in g), g))
    bins = [{"countries": [], "services": [], "load": 0} for _ in range(max(1, shards))]
    for group in groups:
        load = sum(weight.get(c, 0) for c in group)
        if not load:
            continue
        target = min(bins, key=lambda b: (b["load"], len(b["countries"])))
        target["countries"] += group
        target["load"] += load
    order = {item["id"]: n for n, item in enumerate(todo)}
    out = []
    for b in bins:
        if not b["countries"]:
            continue
        mine = [i for i in todo if i["country"] in set(b["countries"])]
        # one country at a time, in the seed order inside it
        mine.sort(key=lambda i: (b["countries"].index(i["country"]), order[i["id"]]))
        out.append(
            {
                "shard": len(out),
                "countries": sorted(b["countries"]),
                "services": [i["id"] for i in mine],
            }
        )
    return out


def make_plan(
    items,
    state,
    shards,
    now=None,
    refresh_days=DEFAULT_REFRESH_DAYS,
    max_attempts=DEFAULT_MAX_ATTEMPTS,
    countries=None,
):
    if countries:
        wanted = {c.lower() for c in countries}
        items = [i for i in items if i["country"].lower() in wanted]
    done, todo = classify(items, state, now, refresh_days, max_attempts)
    assignment = assign_shards(todo, shards)
    return {
        "generated": now_utc(),
        "total": len(items),
        "done": len(done),
        "todo": len(todo),
        "shards": assignment,
        "services": {i["id"]: i for i in todo},
    }


# ----------------------------------------------------------------- the clock


class Budget:
    """A deadline and the question 'is there time for one more service?'."""

    def __init__(self, minutes, reserve=DEFAULT_RESERVE, clock=time.monotonic):
        self.clock = clock
        self.start = clock()
        self.end = self.start + minutes * 60
        self.reserve = reserve

    def remaining(self):
        return self.end - self.clock()

    def can_start(self, longest_service):
        """True when a service that takes as long as the longest one may,
        plus the reserve, still ends before the deadline."""
        return self.remaining() >= longest_service + self.reserve


class HostPacer:
    """Waits so that two services on the same host start at least `pause`
    seconds apart."""

    def __init__(self, pause, clock=time.monotonic, sleep=time.sleep):
        self.pause, self.clock, self.sleep = pause, clock, sleep
        self.last = {}

    def wait(self, host):
        previous = self.last.get(host)
        if previous is not None:
            gap = self.pause - (self.clock() - previous)
            if gap > 0:
                self.sleep(gap)
        self.last[host] = self.clock()


def call_with_timeout(fn, timeout):
    """(True, result) or (False, error text). A call that outlives its
    timeout is abandoned (its thread is a daemon) and reported as an error."""
    box = {}

    def target():
        try:
            box["value"] = fn()
        except Exception as e:  # noqa: BLE001
            box["error"] = f"{type(e).__name__}: {e}"

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return False, f"timeout: no answer within {timeout:.0f} s"
    if "error" in box:
        return False, box["error"]
    return True, box["value"]


# ------------------------------------------------------------------ database


def open_db(path):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def service_row(item, result, attempts, duration, checked_at):
    """The `service` values for one crawled item. `result` is parse_service's
    dict, or None for a skipped item."""
    meta = (result or {}).get("meta") or {}
    extra = {
        k: v
        for k, v in meta.items()
        if k not in META_COLUMNS and v not in ("", None, [], {})
    }
    status = "skipped" if result is None else result["status"]
    return {
        "id": item["id"],
        "source_key": item["source_key"],
        "display_name": item["display_name"],
        "organisation": item["organisation"],
        "country": item["country"],
        "role": item["role"],
        "gateway_type": item["gateway_type"],
        "protocol": (result or {}).get("protocol") or item["protocol"],
        "url": item["url"],
        "capabilities_url": (result or {}).get("cap_url", ""),
        "version": meta.get("version", ""),
        "software": (result or {}).get("software", ""),
        "status": status,
        "error": item["skip"] if result is None else (result.get("error") or ""),
        "attempts": 0 if status != "error" else attempts,
        "checked_at": checked_at,
        "duration_s": round(duration, 2),
        "title": meta.get("title", ""),
        "abstract": meta.get("abstract", ""),
        "keywords": meta.get("keywords", ""),
        "fees": meta.get("fees", ""),
        "access_constraints": meta.get("access_constraints", ""),
        "provider_name": meta.get("provider_name", ""),
        "provider_site": meta.get("provider_site", ""),
        "contact_name": meta.get("contact_name", ""),
        "contact_email": meta.get("contact_email", ""),
        "layer_count": len((result or {}).get("layers") or []),
        "extra": json.dumps(extra, ensure_ascii=False) if extra else "",
    }


def store_service(con, row, layers):
    """Writes one service and its layers in one transaction, replacing any
    earlier version of the same service."""
    with con:
        con.execute("DELETE FROM layer WHERE service_id=?", (row["id"],))
        con.execute(
            f"INSERT OR REPLACE INTO service ({','.join(SERVICE_COLUMNS)}) VALUES ({','.join('?' * len(SERVICE_COLUMNS))})",
            [row[c] for c in SERVICE_COLUMNS],
        )
        con.executemany(
            f"INSERT INTO layer ({LAYER_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [layer_row(row["id"], layer) for layer in layers],
        )


# ----------------------------------------------------------------------- run


BREAKER_PREFIX = "skipped: host failed"  # the fetcher's circuit breaker: a host that failed 3 times in a row
DEFAULT_COOLDOWN = (
    180  # seconds a tripped host is left alone before its services are tried again
)


def is_breaker_skip(result):
    """True for a result that is not an answer from the service but the
    fetcher refusing to ask because the host had just failed repeatedly."""
    return (
        bool(result)
        and result.get("status") == "error"
        and str(result.get("error") or "").startswith(BREAKER_PREFIX)
    )


def run_shard(
    plan,
    shard,
    db_path,
    budget,
    service_timeout=DEFAULT_SERVICE_TIMEOUT,
    pause=DEFAULT_PAUSE,
    parse=None,
    pacer=None,
    log=print,
    cooldown=DEFAULT_COOLDOWN,
    reset_hosts=None,
    sleep=time.sleep,
):
    """Crawls one shard's services in order until they are done or the budget
    cannot cover another one. Returns {"done": n, "left": [ids], "stopped": reason}.

    A host that fails several times in a row trips the fetcher's circuit
    breaker, which then refuses its other services. Those refusals say nothing
    about the services, so they are not recorded as failed attempts: they are
    put aside, and when the shard's other services are done (and there is time)
    the shard waits `cooldown` seconds, clears the breaker (`reset_hosts`) and
    tries them once more. What is still refused is saved as an error that does
    not count as an attempt, so the next run tries it again."""
    ids = plan["shards"][shard]["services"]
    items = plan["services"]
    con = open_db(db_path)
    already = {
        r[0] for r in con.execute("SELECT id FROM service")
    }  # a rerun of the same shard
    if parse is None:
        cache = Path(tempfile.mkdtemp(prefix="sigate-crawl-"))
        from sigate.gateways.atom import http_get

        fetcher = Fetcher(http_get, cache)
        parse = lambda item: parse_service(fetcher, item["url"], item["protocol"])  # noqa: E731
        reset_hosts = reset_hosts or fetcher.host_failures.clear
    pacer = pacer or HostPacer(pause)
    todo = [i for i in ids if i not in already]
    processed, deferred, stopped = set(), [], ""

    def crawl_one(service_id):
        item = items[service_id]
        started = time.monotonic()
        if item["skip"]:
            return item, None, time.monotonic() - started
        pacer.wait(item["host"])
        ok, value = call_with_timeout(lambda: parse(item), service_timeout)
        result = (
            value
            if ok
            else {
                "status": "error",
                "error": value,
                "meta": {},
                "layers": [],
                "protocol": item["protocol"],
            }
        )
        return item, result, time.monotonic() - started

    def save(item, result, duration, counted=True):
        attempts = item.get("attempts", 0) + (1 if counted else 0)
        row = service_row(item, result, attempts, duration, now_utc())
        store_service(con, row, (result or {}).get("layers") or [])
        processed.add(item["id"])
        log(
            f"[{len(processed)}/{len(todo)}] {row['status']:7} {row['layer_count']:>6} layers "
            f"{duration:5.1f}s  {item['country']}: {item['id']}"
        )

    for service_id in todo:
        if not budget.can_start(service_timeout):
            stopped = (
                f"out of time: {budget.remaining() / 60:.1f} min left, "
                f"a service may take {service_timeout / 60:.1f} min plus a {budget.reserve / 60:.1f} min reserve"
            )
            break
        item, result, duration = crawl_one(service_id)
        if is_breaker_skip(result):
            deferred.append((item, result, duration))
            log(
                f"        deferred: {item['host']} was failing, will try {service_id} again later"
            )
            continue
        save(item, result, duration)

    if deferred:
        time_for_second_try = not stopped and budget.remaining() >= (
            cooldown + service_timeout + budget.reserve
        )
        if time_for_second_try:
            log(
                f"waiting {cooldown} s before trying {len(deferred)} deferred service(s) again"
            )
            sleep(cooldown)
            if reset_hosts:
                reset_hosts()
        for item, first_result, first_duration in deferred:
            if time_for_second_try and budget.can_start(service_timeout):
                item, result, duration = crawl_one(item["id"])
                # answered, or failed for its own reasons: a real attempt; refused again: not
                save(item, result, duration, counted=not is_breaker_skip(result))
            else:
                save(item, first_result, first_duration, counted=False)
    left = [i for i in todo if i not in processed]
    con.close()
    if left and not stopped:
        stopped = "stopped"
    return {"done": len(processed), "left": left, "stopped": stopped}


# --------------------------------------------------------------------- merge


STATUS_RANK = {"ok": 2, "skipped": 1, "error": 0}


def merge(prev, shard_dbs, out, best=False):
    """Concatenates the previous state and the shard databases into `out`.
    A service present in a later database replaces the earlier version of
    itself, layers included; layer ids are renumbered. With `best=True` the
    later version only replaces the earlier one if it is at least as good: a
    service that worked beats one that was skipped, which beats one that
    failed, and between equals the more recent check wins (for combining
    crawls made from different places, where a failure in one may be a
    success in another). Returns the number of (services, layers)."""
    out = Path(out)
    tmp = out.with_name(out.name + ".merging")
    if tmp.exists():
        tmp.unlink()
    con = open_db(tmp)
    sources = [
        p for p in ([prev] if prev else []) + list(shard_dbs) if p and Path(p).exists()
    ]
    for path in sources:
        src = sqlite3.connect(path)
        try:
            cols = ",".join(SERVICE_COLUMNS)
            for row in src.execute(f"SELECT {cols} FROM service ORDER BY rowid"):
                service_id = row[0]
                if best:
                    have = con.execute(
                        "SELECT status, checked_at FROM service WHERE id=?",
                        (service_id,),
                    ).fetchone()
                    mine = (
                        STATUS_RANK.get(row[SERVICE_COLUMNS.index("status")], 0),
                        row[SERVICE_COLUMNS.index("checked_at")] or "",
                    )
                    if have and (STATUS_RANK.get(have[0], 0), have[1] or "") > mine:
                        continue  # what we already have is better
                with con:
                    con.execute("DELETE FROM layer WHERE service_id=?", (service_id,))
                    con.execute(
                        f"INSERT OR REPLACE INTO service ({cols}) VALUES ({','.join('?' * len(SERVICE_COLUMNS))})",
                        row,
                    )
                    layer_cols = LAYER_COLUMNS.split(",")[1:]
                    con.executemany(
                        f"INSERT INTO layer ({LAYER_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [
                            (service_id,) + tuple(r)
                            for r in src.execute(
                                f"SELECT {','.join(layer_cols)} FROM layer WHERE service_id=? ORDER BY id",
                                (service_id,),
                            )
                        ],
                    )
        finally:
            src.close()
    counts = (
        con.execute("SELECT COUNT(*) FROM service").fetchone()[0],
        con.execute("SELECT COUNT(*) FROM layer").fetchone()[0],
    )
    con.execute("VACUUM")
    con.close()
    os.replace(tmp, out)
    return counts


# ------------------------------------------------------------ catalogue form

MAX_LINKS_PER_SERVICE = 50  # metadata links kept per service, as build_catalog does


def to_catalog_db(src, out, log=print):
    """Writes the richer catalogue database (the schema of build_catalog.py:
    entity, source, service, layer, discovered, document, run, the full-text
    tables and the layer_doc view) from a crawl database, without any request.

    The crawl database is the working state: two flat tables, easy to merge and
    restart. This is the form to search and to build on: organisations as
    entities, sources, integer ids, every layer's name, title, abstract and
    keywords in a full-text index, and the layers' metadata links as documents.
    What only build_catalog.py does is not here: probing sibling services,
    listing ArcGIS directories, CSW probes and cataloguing PDFs (`discovered`
    and the PDF `document` rows stay empty). Returns (entities, services,
    layers)."""
    out = Path(out)
    tmp = out.with_name(out.name + ".building")
    if tmp.exists():
        tmp.unlink()
    source = sqlite3.connect(src)
    con = sqlite3.connect(tmp)
    con.executescript(CATALOG_SCHEMA)
    rows = source.execute(
        f"SELECT {','.join(SERVICE_COLUMNS)} FROM service ORDER BY country, organisation, source_key, rowid"
    ).fetchall()
    services = [dict(zip(SERVICE_COLUMNS, r)) for r in rows]

    entity_ids, websites = {}, {}
    for s in services:
        key = (s["organisation"], s["country"])
        site = s["provider_site"] or json.loads(s["extra"] or "{}").get("website", "")
        if site:
            websites.setdefault(key, site)
    for s in services:
        key = (s["organisation"], s["country"])
        if key not in entity_ids:
            entity_ids[key] = con.execute(
                "INSERT INTO entity(organisation,country,website) VALUES (?,?,?)",
                (key[0], key[1], websites.get(key, "")),
            ).lastrowid
    for s in services:
        con.execute(
            "INSERT OR IGNORE INTO source VALUES (?,?,?)",
            (
                s["source_key"],
                s["display_name"],
                entity_ids[(s["organisation"], s["country"])],
            ),
        )
    n_layers = 0
    for s in services:
        eid = entity_ids[(s["organisation"], s["country"])]
        sid = con.execute(
            "INSERT INTO service(source_key,entity_id,role,protocol,url,capabilities_url,version,software,origin,"
            "status,error,checked_at,title,abstract,keywords,fees,access_constraints,provider_name,provider_site,"
            "contact_name,contact_email,layer_count,extra) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                s["source_key"], eid, s["role"], s["protocol"], s["url"], s["capabilities_url"],
                s["version"], s["software"], "seed", s["status"], s["error"], s["checked_at"],
                s["title"], s["abstract"], s["keywords"], s["fees"], s["access_constraints"],
                s["provider_name"], s["provider_site"], s["contact_name"], s["contact_email"],
                s["layer_count"], s["extra"],
            ),
        ).lastrowid  # fmt: skip
        layer_cols = LAYER_COLUMNS.split(",")[1:]
        layers = source.execute(
            f"SELECT {','.join(layer_cols)} FROM layer WHERE service_id=? ORDER BY id",
            (s["id"],),
        ).fetchall()
        con.executemany(
            f"INSERT INTO layer({LAYER_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(sid,) + tuple(r) for r in layers],
        )
        n_layers += len(layers)
        links = sorted(
            {
                r[layer_cols.index("metadata_url")]
                for r in layers
                if r[layer_cols.index("metadata_url")]
            }
        )
        for link in links[:MAX_LINKS_PER_SERVICE]:
            con.execute(
                "INSERT INTO document(service_id,entity_id,kind,path_or_url,title,note) VALUES (?,?,?,?,?,?)",
                (sid, eid, "link", link, "", "layer metadata link, not downloaded"),
            )
    con.execute("INSERT INTO layer_fts(layer_fts) VALUES('rebuild')")
    con.execute("INSERT INTO document_fts(document_fts) VALUES('rebuild')")
    stamp = now_utc()
    con.execute(
        "INSERT INTO run VALUES (?,?,?,?)",
        (stamp, stamp, len({s["source_key"] for s in services}), f"derived from the crawl database {Path(src).name}; no sibling probing, ArcGIS directories, CSW probes or PDFs"),
    )  # fmt: skip
    con.commit()
    con.execute("VACUUM")
    con.close()
    source.close()
    os.replace(tmp, out)
    log(
        f"{out}: {len(entity_ids)} entities, {len(services)} services, {n_layers} layers"
    )
    return len(entity_ids), len(services), n_layers


# ------------------------------------------------------------------ progress


def write_progress(
    items,
    state,
    out_dir,
    now=None,
    refresh_days=DEFAULT_REFRESH_DAYS,
    max_attempts=DEFAULT_MAX_ATTEMPTS,
):
    """progress.json and PROGRESS.md: the lists of what is done and what is
    still to do, with the reason for each todo."""
    done, todo = classify(items, state, now, refresh_days, max_attempts)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = now_utc()
    data = {
        "generated": stamp,
        "total": len(items),
        "done": [
            {
                "id": d["id"],
                "country": d["country"],
                "note": d["note"],
                "checked_at": d["checked_at"],
            }
            for d in done
        ],
        "todo": [
            {"id": t["id"], "country": t["country"], "why": t["why"]} for t in todo
        ],
    }
    (out_dir / "progress.json").write_text(
        json.dumps(data, indent=1, ensure_ascii=False), encoding="utf8"
    )
    by_country = {}
    for d in done:
        by_country.setdefault(d["country"], [0, 0])[0] += 1
    for t in todo:
        by_country.setdefault(t["country"], [0, 0])[1] += 1
    statuses = {}
    for d in done:
        statuses[d["status"]] = statuses.get(d["status"], 0) + 1
    lines = [
        "# Service crawl: progress",
        "",
        f"Generated {stamp}. **{len(done)} of {len(items)} services done, {len(todo)} to do.**",
        f"Done by outcome: {', '.join(f'{k} {v}' for k, v in sorted(statuses.items())) or 'none'}. "
        f"A service is done while its row is under {refresh_days} days old and it worked, was skipped, or failed {max_attempts} times.",
        "",
        "## To do",
        "",
    ]
    if todo:
        lines += ["| Country | Service | Why |", "|---|---|---|"]
        lines += [f"| {t['country']} | `{t['id']}` | {t['why']} |" for t in todo]
    else:
        lines.append("Nothing: every service is up to date.")
    lines += ["", "## By country", "", "| Country | Done | To do |", "|---|---|---|"]
    lines += [f"| {c} | {n[0]} | {n[1]} |" for c, n in sorted(by_country.items())]
    lines += [
        "",
        "## Done",
        "",
        "| Country | Service | Outcome | Checked |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {d['country']} | `{d['id']}` | {d['note']} | {d['checked_at']} |"
        for d in done
    ]
    (out_dir / "PROGRESS.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    return data


# ----------------------------------------------------------------------- CLI


def github_output(**values):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf8") as f:
        for k, v in values.items():
            f.write(f"{k}={v}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Sharded, time-budgeted, restartable crawl of every seeded service.",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser(
        "plan",
        help="work out what is done, what is todo, and split the todo into shards",
    )
    p.add_argument(
        "--prev", help="the state database from the last run (may not exist)"
    )
    p.add_argument("--shards", type=int, default=4)
    p.add_argument("--refresh-days", type=int, default=DEFAULT_REFRESH_DAYS)
    p.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    p.add_argument("--country", help="comma list: only these countries")
    p.add_argument(
        "--force", action="store_true", help="ignore the state: crawl everything again"
    )
    p.add_argument("--out", default="plan.json")

    r = sub.add_parser(
        "run", help="crawl one shard of a plan until done or out of time"
    )
    r.add_argument("--plan", required=True)
    r.add_argument("--shard", type=int, required=True)
    r.add_argument("--db", required=True, help="the shard database to write")
    r.add_argument(
        "--deadline-minutes",
        type=float,
        required=True,
        help="the time this run may take, from now",
    )
    r.add_argument("--service-timeout", type=float, default=DEFAULT_SERVICE_TIMEOUT)
    r.add_argument("--reserve-seconds", type=float, default=DEFAULT_RESERVE)
    r.add_argument("--pause", type=float, default=DEFAULT_PAUSE)
    r.add_argument(
        "--cooldown-seconds",
        type=float,
        default=DEFAULT_COOLDOWN,
        help="how long a host that kept failing is left alone before its services are tried once more",
    )

    m = sub.add_parser(
        "merge", help="concatenate the previous state and the shard databases"
    )
    m.add_argument("--prev")
    m.add_argument(
        "--best",
        action="store_true",
        help="keep the best row of each service (ok beats skipped beats error, then the newest) instead of the last",
    )
    m.add_argument("--out", required=True)
    m.add_argument("shards", nargs="*", help="shard databases, merged in this order")

    c = sub.add_parser(
        "catalog",
        help="write the richer catalogue database (entity, source, service, layer, full-text search) from a crawl database",
    )
    c.add_argument("--db", required=True, help="the crawl database (services.sqlite)")
    c.add_argument("--out", required=True, help="the catalogue database to write")

    g = sub.add_parser("progress", help="write progress.json and PROGRESS.md")
    g.add_argument("--db", required=True)
    g.add_argument("--out-dir", required=True)
    g.add_argument("--refresh-days", type=int, default=DEFAULT_REFRESH_DAYS)
    g.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)

    args = ap.parse_args(argv)

    if args.cmd == "plan":
        state = {} if args.force else load_state(args.prev)
        countries = [c.strip() for c in (args.country or "").split(",") if c.strip()]
        plan = make_plan(
            all_services(),
            state,
            args.shards,
            None,
            args.refresh_days,
            args.max_attempts,
            countries,
        )
        Path(args.out).write_text(
            json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf8"
        )
        matrix = {
            "include": [
                {
                    "shard": s["shard"],
                    "countries": ", ".join(s["countries"])[:200],
                    "services": len(s["services"]),
                }
                for s in plan["shards"]
            ]
        }
        print(
            f"{plan['total']} services: {plan['done']} done, {plan['todo']} todo, {len(plan['shards'])} shard(s)"
        )
        for s in plan["shards"]:
            print(
                f"  shard {s['shard']}: {len(s['services'])} services; {', '.join(s['countries'])}"
            )
        github_output(
            has_work=str(bool(plan["shards"])).lower(),
            matrix=json.dumps(matrix),
            todo=plan["todo"],
            done=plan["done"],
            total=plan["total"],
        )
        return 0

    if args.cmd == "run":
        plan = json.loads(Path(args.plan).read_text(encoding="utf8"))
        if args.shard >= len(plan["shards"]):
            print(f"no shard {args.shard} in the plan")
            return 0
        budget = Budget(args.deadline_minutes, args.reserve_seconds)
        summary = run_shard(
            plan,
            args.shard,
            args.db,
            budget,
            args.service_timeout,
            args.pause,
            cooldown=args.cooldown_seconds,
        )
        print(
            f"shard {args.shard}: {summary['done']} crawled, {len(summary['left'])} left. {summary['stopped']}"
        )
        github_output(
            crawled=summary["done"],
            left=len(summary["left"]),
            stopped=summary["stopped"] or "finished",
        )
        return 0

    if args.cmd == "merge":
        services, layers = merge(args.prev, args.shards, args.out, args.best)
        print(f"{args.out}: {services} services, {layers} layers")
        return 0

    if args.cmd == "catalog":
        to_catalog_db(args.db, args.out)
        return 0

    if args.cmd == "progress":
        state = load_state(args.db)
        data = write_progress(
            all_services(),
            state,
            args.out_dir,
            None,
            args.refresh_days,
            args.max_attempts,
        )
        print(f"{len(data['done'])} done, {len(data['todo'])} todo of {data['total']}")
        github_output(
            todo=len(data["todo"]), done=len(data["done"]), total=data["total"]
        )
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
