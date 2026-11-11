#!/usr/bin/env python3
"""
geonorge_seed.py - generate SIGate's Norwegian service seed from Geonorge's
own catalogue (kartkatalog.geonorge.no), so Norway's WFS services and Atom
feeds are listed without typing a hundred and fifty addresses by hand.

    python3 catalog/geonorge_seed.py                          # ask the catalogue, rewrite the seed data and its doc
    python3 catalog/geonorge_seed.py --from-json records.json # same, from a saved answer (no network)
    python3 catalog/geonorge_seed.py --status-db catalog/crawl_state/services.sqlite
                                                              # also show, in the doc, what the last crawl found

It asks the catalogue's search API for service records of three kinds, the
query Geonorge's own page uses: WFS ("WFS-tjeneste"), Atom feeds and REST APIs.
From the answer it keeps

  * every WFS (the address is cut down to the service: request parameters
    such as service= and version= are removed, geonorge.no addresses are made
    https),
  * every Atom feed,
  * the REST entries that are ArcGIS REST services, and the one that is really a
    WFS (found by its service=WFS address),

and lists the rest (generic web APIs: address search, weather, place names...)
as not added, with the reason, because SIGate has no gateway for them.

It writes two files, which are committed:

  sigate/sources/geonorge_services.py   the data: organisation, title, protocol, address, record id
  sigate/docs/sources_norway_geonorge.md the same as a table, with the live check when --status-db is given

sigate/sources/seed_geonorge.py turns the data into one SourceConfig per
organisation. Nothing here is edited by hand: run the script again to refresh.
"""

import argparse
import datetime
import json
import re
import sqlite3
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import eu_harvest as eh  # noqa: E402
from sigate.sources.seed_geonorge import ORGANISATION_LABELS, organisation_slug  # noqa: E402

API = "https://kartkatalog.geonorge.no/api/search"
# The query of Geonorge's own page: services and software whose distribution is
# an Atom feed, a REST API or a WFS.
FACETS = (
    ("type", "service"),
    ("type", "software"),
    ("DistributionProtocols", "Atom Feed"),
    ("DistributionProtocols", "REST-API"),
    ("DistributionProtocols", "WFS-tjeneste"),
)
PAGE = 250
UA = "sigate-catalog/0.1 (service discovery; github.com/SylvainSouche/SIGate)"
RECORD_URL = "https://kartkatalog.geonorge.no/metadata/"

DATA_OUT = ROOT / "sigate" / "sources" / "geonorge_services.py"
DOC_OUT = ROOT / "sigate" / "docs" / "sources_norway_geonorge.md"


# ------------------------------------------------------------------ fetching


def query_url(offset=0):
    parts = [("text", ""), ("limit", PAGE), ("offset", offset)]
    for n, (name, value) in enumerate(FACETS):
        parts += [(f"facets[{n}]name", name), (f"facets[{n}]value", value)]
    return API + "?" + urllib.parse.urlencode(parts, safe="[]")


def fetch_records(fetch=None):
    """Every record the query lists, paging if needed. The catalogue counts
    offsets from 1 (offset=0 answers with Offset: 1)."""
    fetch = fetch or _fetch_json
    first = fetch(query_url(0))
    rows = list(first.get("Results") or [])
    total = first.get("NumFound", len(rows))
    while rows and len(rows) < total:
        more = fetch(query_url(len(rows) + 1)).get("Results") or []
        if not more:
            break
        rows += more
    return rows


def _fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)


# ------------------------------------------------------------ classification

GEONORGE_HOSTS = ("geonorge.no",)
_PARAMETER_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
_VERSIONED_REQUEST_WORD = re.compile(r"^(service|request|version)[0-9.]*$", re.I)


def normalise_wfs(url):
    """The WFS address cut down to the service: request parameters removed
    (and malformed ones such as '?=' or 'version1.1.1=' that some records
    carry), host lower-cased, https for geonorge.no. Keeps the path as given."""
    parts = urllib.parse.urlsplit(url.strip())
    kept = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in eh.REQUEST_PARAMS
        and k.lower() not in eh.SECRET_PARAMS
        and _PARAMETER_NAME.match(k)
        and not _VERSIONED_REQUEST_WORD.match(k)
    ]
    host = (parts.hostname or "").lower()
    scheme = parts.scheme.lower()
    if host.endswith(GEONORGE_HOSTS):
        scheme = "https"
    netloc = host + (f":{parts.port}" if parts.port else "")
    path = parts.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit(
        (scheme, netloc, path, urllib.parse.urlencode(kept), "")
    )


def classify_record(record):
    """('wfs'|'arcgis_rest'|'atom', address) for a record SIGate can use, or
    (None, reason) for one it cannot."""
    protocol = record.get("DistributionProtocol") or ""
    url = (record.get("DistributionUrl") or "").strip()
    if not url:
        return None, "no service address in the record"
    if protocol == "OGC:WFS":
        return "wfs", normalise_wfs(url)
    if protocol == "W3C:AtomFeed":
        return "atom", url.split("#")[0]
    if protocol == "W3C:REST":
        found = eh.classify(url)
        if found and found["protocol"] == "wfs":
            return "wfs", normalise_wfs(url)
        if found and found["protocol"] == "arcgis_rest":
            return "arcgis_rest", found["endpoint"]
        return (
            None,
            "a web API (not a map or feature service): SIGate has no gateway for it",
        )
    if protocol == "GEONORGE:DOWNLOAD":
        return (
            None,
            "Geonorge's own download API (the Bulk Download tab reads the catalogue instead)",
        )
    return None, f"{protocol or 'unknown'} is not a kind SIGate reads from this query"


def build_entries(records):
    """(entries, skipped, duplicates). An entry is (organisation, title,
    protocol, address, record id); entries are sorted by organisation, then
    protocol (WFS, ArcGIS REST, Atom), then title."""
    entries, skipped, duplicates, seen = [], [], [], set()
    for record in records:
        protocol, value = classify_record(record)
        organisation = (record.get("Organization") or "").strip() or "Unknown"
        title = (record.get("Title") or "").strip()
        if protocol is None:
            if record.get("Type") != "software":
                skipped.append(
                    (organisation, title, record.get("DistributionUrl") or "", value)
                )
            continue
        key = (protocol, value)
        if key in seen:
            duplicates.append((organisation, title, value))
            continue
        seen.add(key)
        entries.append((organisation, title, protocol, value, record.get("Uuid") or ""))
    order = {"wfs": 0, "arcgis_rest": 1, "atom": 2}
    entries.sort(key=lambda e: (e[0].casefold(), order[e[2]], e[1].casefold(), e[3]))
    skipped.sort(key=lambda s: (s[0].casefold(), s[1].casefold()))
    return entries, skipped, duplicates


# ---------------------------------------------------------------- rendering


def render_data(entries, generated):
    lines = [
        '"""',
        "sources.geonorge_services - Norway's WFS services, ArcGIS REST services and Atom",
        "feeds as Geonorge's catalogue lists them. GENERATED by catalog/geonorge_seed.py:",
        "do not edit; run the script again to refresh.",
        "",
        f"Generated {generated} from {API}",
        f"{len(entries)} entries. Each row: organisation, title, protocol, address, record id",
        "(the record is at https://kartkatalog.geonorge.no/metadata/<id>).",
        '"""',
        "",
        "GEONORGE_SERVICES = (",
    ]
    for row in entries:
        lines.append(
            "    (" + ", ".join(json.dumps(v, ensure_ascii=False) for v in row) + "),"
        )
    lines += [")", ""]
    return "\n".join(lines)


def render_doc(entries, skipped, duplicates, generated, statuses=None):
    statuses = statuses or {}
    by_protocol = {}
    for e in entries:
        by_protocol[e[2]] = by_protocol.get(e[2], 0) + 1
    label = lambda name: ORGANISATION_LABELS.get(name, name)  # noqa: E731
    orgs = sorted({label(e[0]) for e in entries}, key=str.casefold)
    lines = [
        "# Norway: services listed by Geonorge",
        "",
        f"GENERATED by `catalog/geonorge_seed.py` on {generated} from Geonorge's catalogue (`{API}`, filtered to WFS, REST and Atom services). Do not edit: run the script again.",
        "",
        f"**{len(entries)} services from {len(orgs)} organisations**: "
        + ", ".join(
            f"{n} {p.replace('_', ' ').upper() if p != 'atom' else 'Atom'}"
            for p, n in sorted(by_protocol.items())
        )
        + ". Each is a connection of its organisation's source (`gn_<organisation>_no`) in the WFS tab (WFS), the ArcGIS REST tab (ArcGIS REST) or the Bulk Download tab (Atom). All are open data unless the catalogue says otherwise; the *record* link is Geonorge's description of the service.",
        "",
    ]
    if statuses:
        ok = sum(1 for e in entries if statuses.get(e[3], ("",))[0] == "ok")
        failed = sum(1 for e in entries if statuses.get(e[3], ("",))[0] == "error")
        lines += [
            f"Live check by the crawl: **{ok} answered, {failed} did not**, {len(entries) - ok - failed} not checked.",
            "",
        ]
    for org in orgs:
        mine = [e for e in entries if label(e[0]) == org]
        lines += [
            f"## {org} (`gn_{organisation_slug(org)}_no`)",
            "",
            "| Service | Kind | Address | Record |"
            + (" Live check |" if statuses else ""),
            "|---|---|---|---|" + ("---|" if statuses else ""),
        ]
        for _org, title, protocol, address, uuid in mine:
            row = f"| {title.replace('|', '/')} | {protocol} | {address} | [{uuid[:8]}]({RECORD_URL}{uuid}) |"
            if statuses:
                state = statuses.get(address)
                row += (
                    " "
                    + (
                        f"{state[0]}, {state[1]} layers"
                        if state and state[0] == "ok"
                        else (f"{state[0]}: {state[2][:60]}" if state else "-")
                    )
                    + " |"
                )
            lines.append(row)
        lines.append("")
    lines += [
        "## Not added",
        "",
        "Records of the query that SIGate cannot use as a connection.",
        "",
        "| Organisation | Title | Address | Why |",
        "|---|---|---|---|",
    ]
    for org, title, url, why in skipped:
        lines.append(f"| {org} | {title.replace('|', '/')} | {url[:80]} | {why} |")
    if duplicates:
        lines += [
            "",
            f"{len(duplicates)} record(s) pointed at an address already listed and were merged.",
        ]
    lines.append("")
    return "\n".join(lines)


def read_statuses(db_path):
    """{address: (status, layers, error)} from a crawl database."""
    if not db_path or not Path(db_path).exists():
        return {}
    con = sqlite3.connect(db_path)
    try:
        return {
            url: (status, layers or 0, error or "")
            for url, status, layers, error in con.execute(
                "SELECT url, status, layer_count, error FROM service WHERE country='Norway'"
            )
        }
    except sqlite3.DatabaseError:
        return {}
    finally:
        con.close()


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Generate SIGate's Norwegian service seed from Geonorge's catalogue.",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--from-json",
        help="read the catalogue's records from this file instead of asking",
    )
    ap.add_argument("--save-json", help="also save the records asked for")
    ap.add_argument(
        "--status-db", help="a crawl database: show what it found for each address"
    )
    ap.add_argument("--data-out", default=str(DATA_OUT))
    ap.add_argument("--doc-out", default=str(DOC_OUT))
    args = ap.parse_args(argv)

    if args.from_json:
        records = json.loads(Path(args.from_json).read_text(encoding="utf8"))
    else:
        records = fetch_records()
    if args.save_json:
        Path(args.save_json).write_text(
            json.dumps(records, ensure_ascii=False), encoding="utf8"
        )
    entries, skipped, duplicates = build_entries(records)
    generated = datetime.date.today().isoformat()
    Path(args.data_out).write_text(render_data(entries, generated), encoding="utf8")
    Path(args.doc_out).write_text(
        render_doc(
            entries, skipped, duplicates, generated, read_statuses(args.status_db)
        ),
        encoding="utf8",
    )
    print(
        f"{len(records)} records -> {len(entries)} services, {len(skipped)} not added, {len(duplicates)} duplicates"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
