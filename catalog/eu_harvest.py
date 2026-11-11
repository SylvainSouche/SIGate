#!/usr/bin/env python3
"""
eu_harvest.py - find web services (WMS, WMTS, WFS, WCS, ArcGIS REST, Atom, CSW,
OGC API) published in the datasets of data.europa.eu, and compare them with
what SIGate already knows. A research aid, not part of the plugin.

    python3 catalog/eu_harvest.py formats                          # the portal's format ids
    python3 catalog/eu_harvest.py harvest --types wmts,wcs         # small types: a minute
    python3 catalog/eu_harvest.py harvest --types wfs --country is,no
    python3 catalog/eu_harvest.py harvest --types wms,wfs          # all of Europe: an hour or more
    python3 catalog/eu_harvest.py report                           # writes EU_SERVICES_REPORT.md
    python3 catalog/eu_harvest.py verify --types wfs --country is --top 20

How it works. The portal's search takes a format ("WFS_SRVC", "WMS_SRVC"...) and
can return the address of each distribution; "scroll" mode pages through every
match, with no limit on depth (a plain page query stops at 10,000 results, and
dates cannot split a set because most datasets have none). Each distribution
address is classified (by its own service= parameter or path first, by the
declared format second: the declared format is often wrong), cut down to the
service endpoint and stored once, with the datasets, countries and publishers
that point at it. Many thousands of datasets share a few hundred endpoints.

Gated addresses (a token or key in the query) are flagged and the secret is
never stored. Requests are sequential with a pause; nothing here downloads
data, it only lists. Results go to catalog/eu_services.sqlite.
"""

import argparse
import html
import json
import queue
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DB = HERE / "eu_services.sqlite"
REPORT = HERE / "EU_SERVICES_REPORT.md"
SEARCH = "https://data.europa.eu/api/hub/search/search"
SCROLL = "https://data.europa.eu/api/hub/search/scroll"
UA = "sigate-catalog/0.1 (service discovery; github.com/SylvainSouche/SIGate)"
PAGE = 1000  # the most the portal allows
INCLUDES = "id,title.en,catalog.id,catalog.country.id,publisher,distributions.access_url,distributions.format.id"

# The portal's format ids (facet values) that mean each protocol, as seen on
# 2026-11-11 (`formats` lists them again; extend here when new spellings appear).
FORMAT_IDS = {
    "wms": [
        "WMS_SRVC",
        "WMS",
        "ogc:wms",
        "ogc wms",
        "application/vnd.ogc.wms_xml",
        "ogc:wms-1.3.0-http-get-capabilities",
    ],
    "wfs": ["WFS_SRVC", "WFS", "ogc:wfs", "ogc wfs", "application/vnd.ogc.wfs_xml"],
    "wmts": ["WMTS_SRVC"],
    "wcs": ["WCS_SRVC"],
    "arcgis_rest": [
        "REST",
        "MAP_SRVC",
        "arcgis geoservices rest api",
        "ARCGIS GEOSERVICES REST API",
        "arcgis",
        "ESRI REST",
        "Esri REST",
        "esri rest",
        "ESRI REST SERVICE",
    ],
    "atom": ["ATOM", "Atom Feed", "ATOM SYNDICATION FORMAT"],
    "csw": ["csw"],
    "ogcapi": [
        "OGCFEAT",
        "ogc api features",
        "ogcapi-features",
        "OGC API",
        "ogcapi-maps",
    ],
}
TYPES = tuple(FORMAT_IDS)

# lower-cased declared format -> protocol; ids that are ambiguous on their own
# (REST, MAP_SRVC, API, arcgis) only count when the address also looks right.
DECLARED = {f.lower(): p for p, fs in FORMAT_IDS.items() for f in fs}
AMBIGUOUS = {"rest", "map_srvc", "arcgis", "api"}

# query parameters that describe a request, not the service: dropped to find the endpoint
REQUEST_PARAMS = {
    "service",
    "request",
    "version",
    "typename",
    "typenames",
    "layers",
    "layer",
    "format",
    "bbox",
    "srsname",
    "srs",
    "crs",
    "outputformat",
    "count",
    "maxfeatures",
    "startindex",
    "styles",
    "style",
    "width",
    "height",
    "tilematrixset",
    "tilematrix",
    "tilerow",
    "tilecol",
    "coverage",
    "coverageid",
    "identifier",
    "identifiers",
    "sections",
    "acceptversions",
    "acceptformats",
    "language",
    "exceptions",
    "transparent",
    "info_format",
    "query",
    "i",
    "j",
    "x",
    "y",
    "f",
    "where",
    "outfields",
    "lang",
}
SECRET_PARAMS = {
    "token",
    "key",
    "apikey",
    "api_key",
    "access_token",
    "authkey",
    "password",
}
OGC_SERVICES = ("wms", "wfs", "wmts", "wcs", "csw")
ARCGIS_RE = re.compile(r"/(mapserver|featureserver|imageserver)(?=/|$)", re.I)
# addresses that are pages or files, not services, however the portal labels them
NOT_A_SERVICE = re.compile(
    r"(\.(html?|php|pdf|zip|csv|xlsx?|docx?|shp|geojson|json|png|jpe?g|tiff?|xml\.gz)$|catalog\.search|/geonetwork/srv/[a-z]+/(catalog|metadata)|/metadata/|/dataset/|/datasets?/)",
    re.I,
)
# path words that make a bare declared format believable (no service= in the address)
SERVICE_WORDS = re.compile(
    r"(wms|wfs|wmts|wcs|csw|ows|geoserver|mapserver|featureserver|mapproxy|gwc|qgis|cgi-bin|atom|capabilities)",
    re.I,
)


# ----------------------------------------------------------------- classify


def classify(url, declared=None):
    """Works out what an address is. Returns None when it is not an http(s)
    service address we can place, else a dict: protocol, endpoint (the address
    cut down to the service), host, gated (a secret was in the query),
    mislabeled (the address says one protocol, the declared format another)."""
    try:
        parts = urllib.parse.urlsplit(html.unescape((url or "").strip()))
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    pairs = [
        (k[4:] if k.lower().startswith("amp;") else k, v)
        for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    ]
    lowered = {k.lower(): v for k, v in pairs}
    path = parts.path
    segments = [s.lower() for s in path.split("/") if s]

    by_url = None
    service = lowered.get("service", "").lower()
    if service in OGC_SERVICES:
        by_url = service
    elif ARCGIS_RE.search(path) or "/rest/services" in path.lower():
        by_url = "arcgis_rest"
    elif any(s in OGC_SERVICES for s in segments[-3:]):
        by_url = next(s for s in reversed(segments[-3:]) if s in OGC_SERVICES)
    elif any("atom" in s for s in segments[-3:]) or path.lower().endswith(
        (".atom", "atom.xml")
    ):
        by_url = "atom"
    elif (
        "ogcapi" in segments or "collections" in segments or "features" in segments[-3:]
    ):
        by_url = "ogcapi"

    declared_protocol = None
    if declared:
        key = declared.strip().lower()
        declared_protocol = DECLARED.get(key)
        if key in AMBIGUOUS and by_url is None:
            declared_protocol = None  # a bare "REST" or "API" says too little
    protocol = by_url or declared_protocol
    if protocol is None:
        return None
    if by_url is None and (
        NOT_A_SERVICE.search(parts.path) or not SERVICE_WORDS.search(parts.path)
    ):
        return None  # the portal's label alone, on an address that is a page or file
    mislabeled = bool(by_url and declared_protocol and by_url != declared_protocol)

    gated = any(k.lower() in SECRET_PARAMS for k, _ in pairs) or bool(parts.username)
    if protocol == "arcgis_rest":
        match = ARCGIS_RE.search(path)
        path = path[: match.end()] if match else path
        kept = []
    elif protocol in ("atom", "ogcapi"):
        kept = []
    else:
        kept = sorted(
            (k, v)
            for k, v in pairs
            if k.lower() not in REQUEST_PARAMS and k.lower() not in SECRET_PARAMS
        )
    netloc = parts.hostname.lower() + (f":{parts.port}" if parts.port else "")
    if (parts.scheme.lower(), parts.port) in (("http", 80), ("https", 443)):
        netloc = parts.hostname.lower()
    endpoint = urllib.parse.urlunsplit(
        (
            parts.scheme.lower(),
            netloc,
            path.rstrip("/") or "/",
            urllib.parse.urlencode(kept),
            "",
        )
    )
    return {
        "protocol": protocol,
        "endpoint": endpoint,
        "host": parts.hostname.lower(),
        "gated": gated,
        "mislabeled": mislabeled,
        "evidence": "address" if by_url else "declared",
    }


SHARED_HOSTING = (
    "arcgis.com",
    "arcgisonline.com",
    "cloudfront.net",
    "azurewebsites.net",
)


def site_key(host, endpoint):
    """Who runs a service, as far as the address says: its host, except on a
    shared platform (ArcGIS Online and the like) where the first path segment
    (the organisation id) is the site."""
    if host.endswith(SHARED_HOSTING):
        first = [s for s in urllib.parse.urlsplit(endpoint).path.split("/") if s][:1]
        return f"{host}/{first[0]}" if first else host
    return host


def dataset_records(dataset, wanted):
    """The (endpoint info, dataset facts) pairs one search result contributes,
    for the protocols in `wanted`."""
    catalog = dataset.get("catalog") or {}
    country = ((catalog.get("country") or {}).get("id") or "").upper()
    publisher = dataset.get("publisher") or {}
    name = publisher.get("name") if isinstance(publisher, dict) else publisher
    if isinstance(name, dict):
        name = next(iter(name.values()), "")
    title = (dataset.get("title") or {}).get("en") or ""
    facts = {
        "dataset_id": dataset.get("id") or "",
        "country": country,
        "publisher": (name or "")[:200],
        "catalog": catalog.get("id") or "",
        "title": title[:200],
    }
    for distribution in dataset.get("distributions") or []:
        fmt = (distribution.get("format") or {}).get("id")
        for url in distribution.get("access_url") or []:
            info = classify(url, fmt)
            if info and info["protocol"] in wanted:
                yield info, facts


# ------------------------------------------------------------------ network


def fetch_json(url, retries=6, timeout=90):
    """GET a JSON document, retrying server errors and timeouts."""
    last = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": UA, "Accept": "application/json"}
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(
            min(10 * 2**attempt, 120)
        )  # 10, 20, 40, 80, 120 s: a lost network may come back
    raise RuntimeError(f"{url[:100]}: {last}")


def search_url(formats, countries=None, limit=PAGE, scroll=True):
    facets = {"format": list(formats)}
    if countries:
        facets["country"] = [c.lower() for c in countries]
    params = {
        "q": "",
        "filter": "dataset",
        "limit": limit,
        "includes": INCLUDES,
        "facets": json.dumps(facets, separators=(",", ":")),
    }
    if scroll:
        params["scroll"] = "true"
    return SEARCH + "?" + urllib.parse.urlencode(params, safe='[]":,')


def scroll_results(
    formats, countries=None, fetch=fetch_json, delay=0.3, max_pages=None
):
    """Yields (page of results, total count reported) until the scroll is
    exhausted. `fetch` is injectable for tests."""
    result = fetch(search_url(formats, countries))["result"]
    total = result.get("count", 0)
    pages = 0
    while True:
        results = result.get("results") or []
        if not results:
            return
        yield results, total
        pages += 1
        if max_pages and pages >= max_pages:
            return
        scroll_id = result.get("scrollId")
        if not scroll_id:
            return
        time.sleep(delay)
        result = fetch(SCROLL + "?" + urllib.parse.urlencode({"scrollId": scroll_id}))[
            "result"
        ]


# ----------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS endpoint (
  id INTEGER PRIMARY KEY, protocol TEXT NOT NULL, url TEXT NOT NULL, host TEXT NOT NULL,
  gated INTEGER DEFAULT 0, mislabeled INTEGER DEFAULT 0, evidence TEXT,
  status TEXT, layers INTEGER, error TEXT, checked TEXT,
  UNIQUE (protocol, url)
);
CREATE TABLE IF NOT EXISTS hit (
  endpoint_id INTEGER NOT NULL REFERENCES endpoint(id), dataset_id TEXT NOT NULL,
  country TEXT, publisher TEXT, catalog TEXT, title TEXT,
  UNIQUE (endpoint_id, dataset_id)
);
CREATE INDEX IF NOT EXISTS hit_endpoint ON hit(endpoint_id);
CREATE TABLE IF NOT EXISTS run (
  id INTEGER PRIMARY KEY, protocol TEXT, countries TEXT, started TEXT, finished TEXT,
  reported INTEGER, seen INTEGER, complete INTEGER
);
"""


def open_db(path=DB):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    return db


def store(db, info, facts):
    db.execute(
        "INSERT OR IGNORE INTO endpoint (protocol, url, host, gated, mislabeled, evidence) VALUES (?,?,?,?,?,?)",
        (
            info["protocol"],
            info["endpoint"],
            info["host"],
            int(info["gated"]),
            int(info["mislabeled"]),
            info["evidence"],
        ),
    )
    endpoint_id = db.execute(
        "SELECT id FROM endpoint WHERE protocol=? AND url=?",
        (info["protocol"], info["endpoint"]),
    ).fetchone()[0]
    db.execute(
        "INSERT OR IGNORE INTO hit VALUES (?,?,?,?,?,?)",
        (
            endpoint_id,
            facts["dataset_id"],
            facts["country"],
            facts["publisher"],
            facts["catalog"],
            facts["title"],
        ),
    )


def harvest(
    db,
    protocols,
    countries=None,
    fetch=fetch_json,
    delay=0.3,
    max_pages=None,
    log=print,
):
    """Harvests the given protocols. Returns {protocol: (reported, seen)}."""
    summary = {}
    for protocol in protocols:
        started = time.strftime("%Y-%m-%dT%H:%M:%S")
        seen_ids, reported, pages = set(), 0, 0
        complete = 1
        try:
            for results, total in scroll_results(
                FORMAT_IDS[protocol], countries, fetch, delay, max_pages
            ):
                reported = total
                pages += 1
                for dataset in results:
                    seen_ids.add(dataset.get("id"))
                    for info, facts in dataset_records(dataset, {protocol}):
                        store(db, info, facts)
                db.commit()
                if pages % 10 == 0 or pages == 1:
                    log(
                        f"  {protocol}: page {pages}, {len(seen_ids):,} of {total:,} datasets"
                    )
        except (RuntimeError, urllib.error.HTTPError, ValueError) as e:
            log(
                f"  {protocol}: stopped after page {pages} ({e}); partial result kept, run again to fill in"
            )
            complete = 0
        if max_pages and pages >= max_pages and len(seen_ids) < reported:
            complete = 0
        db.execute(
            "INSERT INTO run (protocol, countries, started, finished, reported, seen, complete) VALUES (?,?,?,?,?,?,?)",
            (
                protocol,
                ",".join(countries or []),
                started,
                time.strftime("%Y-%m-%dT%H:%M:%S"),
                reported,
                len(seen_ids),
                complete,
            ),
        )
        db.commit()
        summary[protocol] = (reported, len(seen_ids))
        endpoints = db.execute(
            "SELECT COUNT(*) FROM endpoint WHERE protocol=?", (protocol,)
        ).fetchone()[0]
        log(
            f"{protocol}: {len(seen_ids):,} of {reported:,} datasets -> {endpoints:,} distinct endpoints"
        )
    return summary


# ---------------------------------------------------- what SIGate already has


def seeded_endpoints():
    """(exact endpoints, hosts) of everything SIGate seeds, in this module's
    protocol names. A WM(T)S gateway counts as WMS and WMTS unless it declares
    itself plain WMS."""
    sys.path.insert(0, str(ROOT))
    from sigate.sources.seed import all_seed_sources

    exact, hosts = set(), set()
    for source in all_seed_sources():
        for gateway in source.gateways:
            kind = gateway.gateway_type
            if kind == "wmts_wms":
                names = (
                    ["wms"]
                    if gateway.extra.get("service", "").lower() == "wms"
                    else ["wms", "wmts"]
                )
            else:
                names = [{"arcgis_rest": "arcgis_rest"}.get(kind, kind)]
            for name in names:
                info = classify(gateway.base_url, DECLARED_FOR_SEED.get(name))
                if info is None:
                    continue
                exact.add((name, info["endpoint"]))
                hosts.add(site_key(info["host"], info["endpoint"]))
    return exact, hosts


DECLARED_FOR_SEED = {
    "wms": "WMS_SRVC",
    "wmts": "WMTS_SRVC",
    "wfs": "WFS_SRVC",
    "wcs": "WCS_SRVC",
    "atom": "ATOM",
}


# -------------------------------------------------------------------- report


def summarize(db):
    """One row per endpoint with its counts, most pointed-at first."""
    rows = db.execute(
        """SELECT e.id, e.protocol, e.url, e.host, e.gated, e.mislabeled, e.status, e.layers, e.evidence,
                  COUNT(h.dataset_id) AS datasets
           FROM endpoint e JOIN hit h ON h.endpoint_id = e.id
           GROUP BY e.id ORDER BY datasets DESC"""
    ).fetchall()
    countries, publishers, titles = {}, {}, {}
    for id_, country, n in db.execute(
        "SELECT endpoint_id, country, COUNT(*) FROM hit WHERE country != '' GROUP BY endpoint_id, country"
    ):
        countries.setdefault(id_, Counter())[country] = n
    for id_, publisher, n in db.execute(
        "SELECT endpoint_id, publisher, COUNT(*) FROM hit WHERE publisher != '' GROUP BY endpoint_id, publisher"
    ):
        best = publishers.get(id_)
        if best is None or n > best[1]:
            publishers[id_] = (publisher, n)
    for id_, title in db.execute(
        "SELECT endpoint_id, MIN(title) FROM hit GROUP BY endpoint_id"
    ):
        titles[id_] = title
    out = []
    for (
        id_,
        protocol,
        url,
        host,
        gated,
        mislabeled,
        status,
        layers,
        evidence,
        datasets,
    ) in rows:
        counts = countries.get(id_, Counter())
        out.append(
            {
                "id": id_,
                "protocol": protocol,
                "url": url,
                "host": host,
                "gated": gated,
                "mislabeled": mislabeled,
                "status": status,
                "layers": layers,
                "evidence": evidence or "",
                "datasets": datasets,
                "countries": counts,
                "country": counts.most_common(1)[0][0] if counts else "",
                "publisher": publishers.get(id_, ("", 0))[0],
                "title": titles.get(id_) or "",
            }
        )
    return out


PLATFORM_ENDPOINTS = 200  # a site with this many endpoints is a hosting platform


def group_sites(rows, hosts):
    """Groups the endpoints that are not exactly seeded by site. Returns a dict
    site -> {class, protocols, endpoints, datasets, countries, publishers, example}."""
    sites = {}
    for r in rows:
        if r["class"] == "known" or r["gated"]:
            continue
        key = site_key(r["host"], r["url"])
        site = sites.setdefault(
            key,
            {
                "class": "known host" if key in hosts else "new",
                "protocols": Counter(),
                "endpoints": 0,
                "datasets": 0,
                "countries": Counter(),
                "publishers": Counter(),
                "example": r,
            },
        )
        site["protocols"][r["protocol"]] += 1
        site["endpoints"] += 1
        site["datasets"] += r["datasets"]
        site["countries"].update(r["countries"])
        if r["publisher"]:
            site["publishers"][r["publisher"]] += 1
        if r["datasets"] > site["example"]["datasets"]:
            site["example"] = r
    return sites


def _site_table(items, lines):
    lines += [
        "| Site | Services | Datasets | Countries | Main publisher | Most-referenced endpoint |",
        "|---|---|---|---|---|---|",
    ]
    for key, site in items:
        services = ", ".join(f"{p} {n:,}" for p, n in site["protocols"].most_common())
        countries = ", ".join(c for c, _ in site["countries"].most_common(3))
        publisher = (
            site["publishers"].most_common(1)[0][0][:40] if site["publishers"] else ""
        )
        lines.append(
            f"| {key} | {services} | {site['datasets']:,} | {countries} | {publisher} | {site['example']['url']} |"
        )


def write_report(db, path=REPORT, top=25, exact=None, hosts=None):
    if exact is None:
        exact, hosts = seeded_endpoints()
    rows = summarize(db)
    by_protocol = Counter(r["protocol"] for r in rows)
    runs = db.execute(
        """SELECT protocol, countries, finished, reported, seen, complete FROM run
           WHERE id IN (SELECT MAX(id) FROM run GROUP BY protocol, countries)
           ORDER BY protocol"""
    ).fetchall()
    classes = {}
    for r in rows:
        known = (r["protocol"], r["url"]) in exact
        site = site_key(r["host"], r["url"])
        r["class"] = "known" if known else ("known host" if site in hosts else "new")
        classes.setdefault(r["protocol"], Counter())[r["class"]] += 1
    sites = group_sites(rows, hosts)
    platforms = {k for k, v in sites.items() if v["endpoints"] >= PLATFORM_ENDPOINTS}

    lines = [
        "# Services published in data.europa.eu",
        "",
        "Generated by `catalog/eu_harvest.py report` from `eu_services.sqlite`. An *endpoint* is a service address cut down to the service itself; a *site* is who runs it (the host, or the organisation on a shared platform such as ArcGIS Online); *datasets* is how many portal datasets point at it. **Known** = SIGate seeds exactly this endpoint; **known host** = SIGate seeds another service on the same site (the way to spot a missing sibling, like Iceland's WFS); **new** = neither. These are leads for a person to judge, not sources: whether a service is open, stable and in scope is not known here.",
        "",
        "## Harvests",
        "",
        "| Protocol | Countries | Finished | Datasets reported | Datasets seen | Complete |",
        "|---|---|---|---|---|---|",
    ]
    for protocol, countries, finished, reported, seen, complete in runs:
        lines.append(
            f"| {protocol} | {countries or 'all'} | {finished} | {reported:,} | {seen:,} | {'yes' if complete else 'NO: stopped early, run harvest again'} |"
        )
    lines += [
        "",
        "## Endpoints by protocol",
        "",
        "| Protocol | Endpoints | Known | Known host | New |",
        "|---|---|---|---|---|",
    ]
    for protocol in by_protocol:
        c = classes[protocol]
        lines.append(
            f"| {protocol} | {by_protocol[protocol]:,} | {c['known']:,} | {c['known host']:,} | {c['new']:,} |"
        )

    lines += ["", "## Large sites (bulk-hosting platforms and big agencies)", ""]
    if platforms:
        lines += [
            f"Sites with {PLATFORM_ENDPOINTS}+ endpoints. Some are hosting platforms that publish one generated service per dataset (geodienste.komm.one, haleconnect.com, inspire.govconnect.de...); others are large agencies with many real services (a national mapping agency, a water authority). They account for most endpoints and are left out of the tables below: look here for the big agencies, and do not mistake a platform for a source.",
            "",
        ]
        _site_table(
            sorted(
                ((k, sites[k]) for k in platforms),
                key=lambda kv: -kv[1]["endpoints"],
            ),
            lines,
        )
    else:
        lines.append("None.")

    ordinary = [(k, v) for k, v in sites.items() if k not in platforms]
    lines += ["", f"## Most-referenced new sites (top {top})", ""]
    new_sites = sorted(
        (kv for kv in ordinary if kv[1]["class"] == "new"),
        key=lambda kv: -kv[1]["datasets"],
    )
    if new_sites:
        _site_table(new_sites[:top], lines)
    else:
        lines.append("None.")

    lines += [
        "",
        "## Sites SIGate already seeds that publish other services",
        "",
        "Each is a candidate for a missing sibling service (another protocol, or another service of the same type).",
        "",
    ]
    known_sites = sorted(
        (kv for kv in ordinary if kv[1]["class"] == "known host"),
        key=lambda kv: -kv[1]["datasets"],
    )
    if known_sites:
        _site_table(known_sites[: top * 2], lines)
    else:
        lines.append("None found in the harvested data.")

    for protocol in by_protocol:
        lines += ["", f"## Most-referenced new {protocol} endpoints", ""]
        new = [
            r
            for r in rows
            if r["protocol"] == protocol
            and r["class"] == "new"
            and not r["gated"]
            and site_key(r["host"], r["url"]) not in platforms
        ]
        if not new:
            lines.append("None.")
            continue
        lines += [
            "| Endpoint | Datasets | Country | Publisher | Identified by | Checked |",
            "|---|---|---|---|---|---|",
        ]
        for r in new[:top]:
            checked = (
                f"{r['status']}" + (f", {r['layers']} layers" if r["layers"] else "")
                if r["status"]
                else ""
            )
            lines.append(
                f"| {r['url']} | {r['datasets']:,} | {r['country']} | {r['publisher'][:50]} | {r['evidence']} | {checked} |"
            )

    lines += [
        "",
        "## By country (new sites, platforms left out)",
        "",
        "| Country | New sites | Datasets pointing at them |",
        "|---|---|---|",
    ]
    per_country = {}
    for _key, site in new_sites:
        for country, n in site["countries"].items():
            entry = per_country.setdefault(country, [0, 0])
            entry[0] += 1
            entry[1] += n
    for country, (n_sites, datasets) in sorted(
        per_country.items(), key=lambda kv: -kv[1][1]
    )[:40]:
        lines.append(f"| {country} | {n_sites:,} | {datasets:,} |")
    gated = sum(1 for r in rows if r["gated"])
    mislabeled = sum(1 for r in rows if r["mislabeled"])
    lines += [
        "",
        f"{gated:,} endpoints carry a key or token in their address (listed nowhere, secret not stored); {mislabeled:,} have an address that says one protocol and a declared format that says another.",
        "",
    ]
    Path(path).write_text("\n".join(lines), encoding="utf8")
    return rows


# -------------------------------------------------------------------- verify


def probe(api, row):
    """Asks one endpoint for its layers through SIGate's own gateways.
    Returns (status, layer_count, error)."""
    from sigate.sources.store import GatewayConfig, SourceConfig

    gateway_type = {"wms": "wmts_wms", "wmts": "wmts_wms"}.get(
        row["protocol"], row["protocol"]
    )
    if gateway_type not in ("wmts_wms", "wfs", "wcs", "arcgis_rest", "atom"):
        return "unsupported", None, f"SIGate has no gateway for {row['protocol']}"
    extra = {"service": "wms"} if row["protocol"] == "wms" else {}
    key = f"probe_{row['id']}"
    api.registry.save_source(
        SourceConfig(
            key=key,
            display_name=key,
            country=row["country"],
            gateways=[GatewayConfig(gateway_type, row["url"], extra=extra)],
        )
    )
    try:
        layers = api.connect(f"{key}:{gateway_type}:0").layers()
        return "ok" if layers else "empty", len(layers), None
    except Exception as e:  # any failure is a result here
        return "error", None, str(e)[:300]
    finally:
        api.registry.remove_source(key)


def verify(db, protocols, countries=None, top=20, workers=3, log=print, site=None):
    """Probes the most-referenced endpoints SIGate does not seed. One worker
    per host at a time, at most `workers` hosts in parallel."""
    sys.path.insert(0, str(ROOT))
    from sigate.api import SigateApi

    exact, hosts = seeded_endpoints()
    rows = [
        r
        for r in summarize(db)
        if r["protocol"] in protocols
        and not r["gated"]
        and (r["protocol"], r["url"]) not in exact
        and (not site or site.lower() in site_key(r["host"], r["url"]).lower())
        and (not countries or r["country"] in {c.upper() for c in countries})
    ][:top]
    by_host = {}
    for r in rows:
        by_host.setdefault(r["host"], []).append(r)
    api = SigateApi()
    results = queue.Queue()  # workers probe; only this thread touches the database

    def work(host_rows):
        for r in host_rows:
            results.put((r, *probe(api, r)))
            time.sleep(0.5)

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, host_rows) for host_rows in by_host.values()]
        done = 0
        while done < len(rows):
            try:
                r, status, layers, error = results.get(timeout=1)
            except queue.Empty:
                if all(f.done() for f in futures):
                    break
                continue
            done += 1
            db.execute(
                "UPDATE endpoint SET status=?, layers=?, error=?, checked=? WHERE id=?",
                (status, layers, error, time.strftime("%Y-%m-%dT%H:%M:%S"), r["id"]),
            )
            db.commit()
            log(f"  {status:11} {layers or '-':>5}  {r['protocol']:11} {r['url'][:90]}")
        for f in futures:
            f.result()  # surface an unexpected failure in a worker
    return len(rows)


# ------------------------------------------------------------------- formats


def list_formats(fetch=fetch_json):
    params = {
        "q": "",
        "filter": "dataset",
        "limit": 1,
        "facets": json.dumps({"format": []}, separators=(",", ":")),
    }
    result = fetch(SEARCH + "?" + urllib.parse.urlencode(params, safe='[]":,'))[
        "result"
    ]
    for facet in result["facets"]:
        if facet["id"] == "format":
            return [(i["id"], i["count"]) for i in facet["items"]]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Find the web services published in data.europa.eu datasets and compare them with SIGate's sources.",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--db", default=str(DB), help="the results database")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("formats", help="list the portal's format ids with counts")
    h = sub.add_parser(
        "harvest", help="scroll the portal and store the service endpoints"
    )
    h.add_argument(
        "--types", default="wmts,wcs", help=f"comma list of: {', '.join(TYPES)}"
    )
    h.add_argument(
        "--country", help="comma list of country codes (de,fr,is...); default all"
    )
    h.add_argument("--delay", type=float, default=0.3, help="seconds between requests")
    h.add_argument(
        "--max-pages", type=int, help="stop after this many pages of 1000 per type"
    )
    r = sub.add_parser("report", help="write EU_SERVICES_REPORT.md")
    r.add_argument("--out", default=str(REPORT))
    r.add_argument("--top", type=int, default=25)
    v = sub.add_parser(
        "verify",
        help="probe the most-referenced unseeded endpoints with SIGate's gateways",
    )
    v.add_argument("--types", default="wfs,wms,wmts,wcs,arcgis_rest,atom")
    v.add_argument("--country")
    v.add_argument("--top", type=int, default=20)
    v.add_argument(
        "--site", help="only sites whose name contains this text (e.g. agenziaentrate)"
    )
    v.add_argument("--workers", type=int, default=3)
    args = ap.parse_args(argv)

    if args.cmd == "formats":
        for name, count in list_formats():
            print(f"{count:>9}  {name}")
        return 0
    db = open_db(Path(args.db))
    countries = [
        c.strip()
        for c in (getattr(args, "country", None) or "").split(",")
        if c.strip()
    ]
    if args.cmd == "harvest":
        types = [t.strip() for t in args.types.split(",") if t.strip()]
        bad = [t for t in types if t not in FORMAT_IDS]
        if bad:
            ap.error(
                f"unknown type(s): {', '.join(bad)}; choose from {', '.join(TYPES)}"
            )
        harvest(
            db, types, countries or None, delay=args.delay, max_pages=args.max_pages
        )
    elif args.cmd == "report":
        rows = write_report(db, args.out, args.top)
        print(f"wrote {args.out} ({len(rows):,} endpoints)")
    elif args.cmd == "verify":
        types = [t.strip() for t in args.types.split(",") if t.strip()]
        n = verify(db, types, countries or None, args.top, args.workers, site=args.site)
        print(f"probed {n} endpoints; run `report` to include the results")
    return 0


if __name__ == "__main__":
    sys.exit(main())
