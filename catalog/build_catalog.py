#!/usr/bin/env python3
"""
build_catalog.py - build catalog/sigate_catalog.sqlite.

For every seeded entity (organisation) this records the services it offers
and the layer NAMES they serve (never data), by

  1. reading each seeded service (WMS, WMTS, WFS, ArcGIS REST, Atom),
  2. probing sibling services of the same entity under the usual address
     patterns of its server software (a WMS also offered as WFS, WMTS, ArcGIS
     REST, the whole-GeoServer endpoint and so on),
  3. listing the ArcGIS directories of the hosts involved,
  4. probing each host for a CSW catalogue,
  5. cataloguing documents: PDFs supplied locally and links found in the
     capabilities documents (links are recorded, not downloaded).

Capabilities documents are cached gzipped in catalog/cache/ (not committed),
so `--offline` rebuilds the database without any network access.

    python3 catalog/build_catalog.py                 # full run
    python3 catalog/build_catalog.py --offline       # rebuild from the cache
    python3 catalog/build_catalog.py --only ign_es   # one source (plus its siblings)
    python3 catalog/build_catalog.py --pdf-dir DIR   # also catalogue PDFs in DIR

# @impl 0f87-6aef-0ac0-b546
"""

import argparse
import datetime
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from catalog_lib import (  # noqa: E402
    Fetcher,
    endpoint_key,
    parse_service,
)
from sigate.gateways.atom import http_get  # noqa: E402
from sigate.sources.countries import canonical_country  # noqa: E402
from sigate.sources.organisations import organisation_of  # noqa: E402
from sigate.sources.seed import all_seed_sources  # noqa: E402

SCHEMA = """
CREATE TABLE entity (
  id INTEGER PRIMARY KEY, organisation TEXT, country TEXT, website TEXT);
CREATE TABLE source (
  key TEXT PRIMARY KEY, display_name TEXT, entity_id INTEGER REFERENCES entity(id));
CREATE TABLE service (
  id INTEGER PRIMARY KEY,
  source_key TEXT, entity_id INTEGER, role TEXT,
  protocol TEXT, url TEXT, capabilities_url TEXT, version TEXT, software TEXT,
  origin TEXT,                 -- seed | sibling | lead
  status TEXT, error TEXT, checked_at TEXT,
  title TEXT, abstract TEXT, keywords TEXT, fees TEXT, access_constraints TEXT,
  provider_name TEXT, provider_site TEXT, contact_name TEXT, contact_email TEXT,
  layer_count INTEGER, extra TEXT);
CREATE TABLE layer (
  id INTEGER PRIMARY KEY, service_id INTEGER REFERENCES service(id),
  name TEXT, title TEXT, abstract TEXT, keywords TEXT, path TEXT,
  crs TEXT, crs_count INTEGER, bbox TEXT, queryable INTEGER, styles INTEGER, metadata_url TEXT,
  props TEXT);                 -- JSON: scales, attribution, styles, dimensions, formats, ... (protocol dependent)
CREATE TABLE discovered (
  id INTEGER PRIMARY KEY, source_key TEXT, entity_id INTEGER,
  kind TEXT,                   -- sibling-probe | directory-service | csw-probe | lead-probe | sibling-duplicate
  protocol TEXT, url TEXT, found INTEGER, detail TEXT, layer_count INTEGER);
CREATE TABLE document (
  id INTEGER PRIMARY KEY, service_id INTEGER, entity_id INTEGER,
  kind TEXT,                   -- pdf-local | link
  path_or_url TEXT, title TEXT, bytes INTEGER, pages INTEGER, excerpt TEXT, note TEXT);
CREATE TABLE run (started TEXT, finished TEXT, seed_sources INTEGER, notes TEXT);
CREATE VIRTUAL TABLE layer_fts USING fts5(
  name, title, abstract, keywords, path, content='layer', content_rowid='id');
CREATE VIRTUAL TABLE document_fts USING fts5(
  title, excerpt, content='document', content_rowid='id');
CREATE INDEX layer_service ON layer(service_id);
-- One row per layer with everything a future embeddings database would embed
-- (and filter on): see catalog/README.md "Preparing the embeddings database".
CREATE VIEW layer_doc AS
SELECT l.id AS layer_id, s.protocol, s.source_key, e.country, e.organisation,
       s.url AS service_url, s.title AS service_title,
       l.name, l.title, l.path, l.abstract, l.keywords, l.bbox, l.crs, l.metadata_url,
       s.abstract AS service_abstract, s.keywords AS service_keywords, l.props
FROM layer l JOIN service s ON s.id=l.service_id JOIN entity e ON e.id=s.entity_id
WHERE s.status='ok';
CREATE INDEX service_source ON service(source_key);
"""

# ----------------------------------------------------------------- seed reading


def seed_services(only=None):
    out = []
    for s in all_seed_sources():
        if only and s.key not in only:
            continue
        for g in s.gateways:
            if g.auth.kind != "none":
                continue
            if g.gateway_type == "wfs":
                proto = "WFS"
            elif g.gateway_type == "arcgis_rest":
                proto = "ARCGIS_REST"
            elif g.gateway_type == "atom":
                proto = "ATOM"
            elif g.gateway_type == "wmts_wms":
                proto = "WMS" if g.extra.get("service") == "wms" else "WMTS"
            else:
                continue
            out.append(
                {
                    "source_key": s.key,
                    "display_name": s.display_name,
                    "organisation": organisation_of(s),
                    "country": canonical_country(s.country),
                    "role": g.extra.get("role", ""),
                    "protocol": proto,
                    "url": g.base_url,
                }
            )
    return out


# ------------------------------------------------------------ sibling patterns


def sibling_candidates(url, protocol):
    """(protocol, url) pairs the same entity is likely to offer, by server
    software address pattern. Never includes the service itself."""
    p = urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    path = p.path
    c = []
    if url.lower().split("?")[0].endswith(".xml"):
        return c  # a static capabilities file has no siblings by pattern
    low = path.lower()
    if "/geoserver" in low:
        root = path[: low.index("/geoserver")] + "/geoserver"
        rest = path[len(root) :]
        m = re.match(r"^(/[^/]+)?/(ows|wms|wfs|wmts|gwc/service/wmts)$", rest, re.I)
        ws = m.group(1) or "" if m else ""
        for proto, suffix in (
            ("WMS", "/ows"),
            ("WFS", "/ows"),
            ("WMTS", "/gwc/service/wmts"),
        ):
            c.append((proto, f"{base}{root}{ws}{suffix}"))
        if ws:
            c += [("WMS", f"{base}{root}/ows"), ("WFS", f"{base}{root}/ows")]
    m = re.match(
        r"^(.*?)/(?:rest/)?services/(.+?)/(MapServer|ImageServer|FeatureServer)(?:/.*)?$",
        path,
    )
    if m:
        prefix, name, kind = m.groups()
        c += [
            ("WMS", f"{base}{prefix}/services/{name}/{kind}/WMSServer"),
            ("WFS", f"{base}{prefix}/services/{name}/{kind}/WFSServer"),
            (
                "WMTS",
                f"{base}{prefix}/rest/services/{name}/{kind}/WMTS/1.0.0/WMTSCapabilities.xml",
            ),
            ("ARCGIS_REST", f"{base}{prefix}/rest/services/{name}/{kind}"),
        ]
    if re.match(r"^/ows/public/[^/]+$", path):
        c += [("WMS", url), ("WFS", url), ("WMTS", url)]
    if not c:
        c += [("WMS", url), ("WFS", url), ("WMTS", url)]
    return [
        (pr, u)
        for pr, u in c
        if not (pr == protocol and endpoint_key(u) == endpoint_key(url))
    ]


def arcgis_directory_root(url):
    p = urlsplit(url)
    m = re.match(r"^(.*?)/(?:rest/)?services(?:/|$)", p.path)
    if (
        not m
        or "arcgis" not in (p.netloc + p.path).lower()
        and "/server" not in p.path.lower()
        and "enterprise" not in p.path.lower()
    ):
        return None
    return f"{p.scheme}://{p.netloc}{m.group(1)}/rest/services"


# --------------------------------------------------------------------- running


def run_by_host(tasks, workers=8, pause=0.3):
    """tasks: list of (host, callable). One request at a time per host (hosts
    in parallel): parallel hits make servers reset connections."""
    by_host = defaultdict(list)
    for host, fn in tasks:
        by_host[host].append(fn)

    def work(fns):
        res = []
        for fn in fns:
            res.append(fn())
            time.sleep(pause)
        return res

    with ThreadPoolExecutor(workers) as ex:
        return [r for part in ex.map(work, by_host.values()) for r in part]


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def pdf_info(path: Path):
    title, pages, excerpt = "", None, ""
    try:
        info = subprocess.run(
            ["pdfinfo", str(path)], capture_output=True, text=True, timeout=30
        ).stdout
        m = re.search(r"^Title:\s*(.+)$", info, re.M)
        title = m.group(1).strip() if m else ""
        m = re.search(r"^Pages:\s*(\d+)", info, re.M)
        pages = int(m.group(1)) if m else None
        excerpt = subprocess.run(
            ["pdftotext", "-l", "4", "-layout", str(path), "-"],
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout
        excerpt = re.sub(r"\s+", " ", excerpt).strip()[:6000]
    except Exception:  # noqa: BLE001
        pass
    return title or path.stem.replace("_", " "), pages, excerpt


def head_size(url):
    try:
        req = Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=10) as r:
            n = r.headers.get("Content-Length")
            return int(n) if n else None, r.headers.get("Content-Type", "")
    except Exception:  # noqa: BLE001
        return None, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(HERE / "sigate_catalog.sqlite"))
    ap.add_argument("--cache", default=str(HERE / "cache"))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--only", action="append", help="source key (repeatable)")
    ap.add_argument(
        "--pdf-dir", action="append", default=[], help="directory of PDFs to catalogue"
    )
    ap.add_argument(
        "--no-discovery", action="store_true", help="skip siblings, directories, CSW"
    )
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument(
        "--forget-errors",
        action="store_true",
        help="retry addresses that answered an HTTP error last time",
    )
    args = ap.parse_args()
    started = now()
    fetcher = Fetcher(
        http_get,
        Path(args.cache),
        offline=args.offline,
        forget_errors=args.forget_errors,
    )
    seed = seed_services(set(args.only) if args.only else None)
    print(f"{len(seed)} seeded services without authentication", flush=True)

    # 1. seeded services -------------------------------------------------------
    results = []

    def make_seed_task(s):
        def fn():
            r = parse_service(fetcher, s["url"], s["protocol"])
            r.update(
                origin="seed",
                **{
                    k: s[k]
                    for k in (
                        "source_key",
                        "role",
                        "organisation",
                        "country",
                        "display_name",
                    )
                },
            )
            return r

        return fn

    seen = set()
    tasks = []
    for s in seed:
        key = (s["protocol"], s["url"], s["source_key"], s["role"])
        if key in seen:
            continue
        seen.add(key)
        tasks.append((urlsplit(s["url"]).netloc, make_seed_task(s)))
    results += run_by_host(tasks, args.workers)
    ok = sum(1 for r in results if r["status"] == "ok")
    print(f"seeded: {ok}/{len(results)} answered", flush=True)

    fetcher.host_failures.clear()  # a timeout in an earlier phase must not blacklist the host here
    # 2. sibling probes --------------------------------------------------------
    discovered = []
    if not args.no_discovery:
        seeded_keys = {(s["protocol"], endpoint_key(s["url"])) for s in seed}
        planned = {}
        for s in seed:
            for proto, u in sibling_candidates(s["url"], s["protocol"]):
                k = (proto, endpoint_key(u))
                if k in seeded_keys or k in planned:
                    continue
                planned[k] = (s, proto, u)

        def make_sibling_task(s, proto, u):
            def fn():
                r = parse_service(fetcher, u, proto)
                ok_ = r["status"] == "ok" and (r["layers"] or r["protocol"] == "CSW")
                discovered.append(
                    dict(
                        source_key=s["source_key"],
                        kind="sibling-probe",
                        protocol=proto,
                        url=u,
                        found=1 if ok_ else 0,
                        detail="" if ok_ else (r["error"] or "answered without layers"),
                        layer_count=len(r["layers"]),
                    )
                )
                if ok_:
                    r.update(
                        origin="sibling",
                        **{
                            k: s[k]
                            for k in (
                                "source_key",
                                "role",
                                "organisation",
                                "country",
                                "display_name",
                            )
                        },
                    )
                    r["role"] = f"sibling of: {s['role'] or s['display_name']}"
                    return r
                return None

            return fn

        tasks = [
            (urlsplit(u).netloc, make_sibling_task(s, proto, u))
            for (s, proto, u) in planned.values()
        ]
        print(f"probing {len(tasks)} sibling endpoints", flush=True)
        sib = [r for r in run_by_host(tasks, args.workers) if r]
        results += sib
        print(f"siblings found: {len(sib)}", flush=True)

        fetcher.host_failures.clear()  # a timeout in an earlier phase must not blacklist the host here
        # 3. ArcGIS directories ------------------------------------------------
        roots = {}
        for s in seed:
            r = arcgis_directory_root(s["url"])
            if r and r not in roots:
                roots[r] = s

        def make_dir_task(root, s):
            def fn():
                rows = []
                try:
                    top = json.loads(fetcher.get(root + "?f=json"))
                    folders = [""] + list(top.get("folders") or [])
                    for f in folders:
                        data = (
                            top
                            if f == ""
                            else json.loads(fetcher.get(f"{root}/{f}?f=json"))
                        )
                        for svc in data.get("services") or []:
                            name, typ = svc.get("name"), svc.get("type")
                            surl = f"{root}/{name}/{typ}"
                            ext = ""
                            if typ in ("MapServer", "ImageServer", "FeatureServer"):
                                try:
                                    d = json.loads(fetcher.get(surl + "?f=json"))
                                    ext = d.get("supportedExtensions", "") or ""
                                except Exception:  # noqa: BLE001
                                    ext = "?"
                            rows.append(
                                dict(
                                    source_key=s["source_key"],
                                    kind="directory-service",
                                    protocol=typ,
                                    url=surl,
                                    found=1,
                                    detail=ext,
                                    layer_count=None,
                                )
                            )
                            time.sleep(0.15)
                except Exception as e:  # noqa: BLE001
                    rows.append(
                        dict(
                            source_key=s["source_key"],
                            kind="directory-service",
                            protocol="ARCGIS_REST",
                            url=root,
                            found=0,
                            detail=str(e)[:150],
                            layer_count=None,
                        )
                    )
                return rows

            return fn

        tasks = [(urlsplit(r).netloc, make_dir_task(r, s)) for r, s in roots.items()]
        print(f"listing {len(tasks)} ArcGIS directories", flush=True)
        for rows in run_by_host(tasks, args.workers, pause=0.5):
            discovered += rows

        fetcher.host_failures.clear()  # a timeout in an earlier phase must not blacklist the host here
        # 4. CSW probes --------------------------------------------------------
        hosts = {}
        for s in seed:
            p = urlsplit(s["url"])
            hosts.setdefault(p.netloc, (p.scheme, s))

        def make_csw_task(scheme, host, s, path):
            def fn():
                u = f"{scheme}://{host}{path}"
                r = parse_service(fetcher, u, "CSW")
                ok_ = r["status"] == "ok" and r["protocol"] == "CSW"
                discovered.append(
                    dict(
                        source_key=s["source_key"],
                        kind="csw-probe",
                        protocol="CSW",
                        url=u,
                        found=1 if ok_ else 0,
                        detail="" if ok_ else r["error"],
                        layer_count=0,
                    )
                )
                if ok_:
                    r.update(
                        origin="sibling",
                        **{
                            k: s[k]
                            for k in (
                                "source_key",
                                "organisation",
                                "country",
                                "display_name",
                            )
                        },
                    )
                    r["role"] = "catalogue (CSW)"
                    return r
                return None

            return fn

        csw_paths = [
            "/csw",
            "/geonetwork/srv/eng/csw",
            "/geonetwork/srv/fre/csw",
            "/geonetwork/srv/ita/csw",
            "/geonetwork/srv/ger/csw",
        ]
        tasks = [
            (host, make_csw_task(scheme, host, s, path))
            for host, (scheme, s) in hosts.items()
            for path in csw_paths
        ]
        print(f"probing {len(tasks)} CSW addresses", flush=True)
        csw = [r for r in run_by_host(tasks, args.workers, pause=0.1) if r]
        results += csw
        print(f"CSW catalogues found: {len(csw)}", flush=True)

    fetcher.host_failures.clear()  # a timeout in an earlier phase must not blacklist the host here
    # 4b. leads found by search (catalog/leads.txt) --------------------------------
    leads_file = HERE / "leads.txt"
    if leads_file.exists() and not args.no_discovery:
        src_by_key = {s["source_key"]: s for s in seed}
        for line in leads_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, proto, url, note = (line.split("|") + ["", "", "", ""])[:4]
            s = src_by_key.get(key)
            if s is None:
                continue
            r = parse_service(fetcher, url, proto)
            ok_ = r["status"] == "ok" and (r["layers"] or r["protocol"] == "CSW")
            discovered.append(
                dict(
                    source_key=key,
                    kind="lead-probe",
                    protocol=proto,
                    url=url,
                    found=1 if ok_ else 0,
                    detail=note if ok_ else (r["error"] or "answered without layers"),
                    layer_count=len(r["layers"]),
                )
            )
            if ok_:
                r.update(
                    origin="lead",
                    **{
                        k: s[k]
                        for k in (
                            "source_key",
                            "organisation",
                            "country",
                            "display_name",
                        )
                    },
                )
                r["role"] = f"lead: {note}"
                results.append(r)
            time.sleep(0.3)
        print("leads probed", flush=True)

    # Same endpoint reached through two addresses (GeoServer answers WMS and WFS
    # on one /ows path): keep the first, seeded ones before siblings.
    results.sort(key=lambda r: 0 if r["origin"] == "seed" else 1)
    signatures, kept = set(), []
    for r in results:
        if r["origin"] != "seed" and r["status"] == "ok":
            sig = (
                r["protocol"],
                r["organisation"],
                r["meta"].get("title", ""),
                tuple(sorted(l["name"] for l in r["layers"])),
            )
            if sig in signatures:
                discovered.append(
                    dict(
                        source_key=r["source_key"],
                        kind="sibling-duplicate",
                        protocol=r["protocol"],
                        url=r["url"],
                        found=1,
                        detail="same service as one already catalogued",
                        layer_count=len(r["layers"]),
                    )
                )
                continue
            signatures.add(sig)
        elif r["status"] == "ok":
            signatures.add(
                (
                    r["protocol"],
                    r["organisation"],
                    r["meta"].get("title", ""),
                    tuple(sorted(l["name"] for l in r["layers"])),
                )
            )
        kept.append(r)
    results = kept

    # 5. write the database ------------------------------------------------------
    db = Path(args.db)
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    ent_ids = {}
    ent_site = {}
    for r in results:
        if r["status"] == "ok":
            site = r["meta"].get("provider_site") or r["meta"].get("website") or ""
            ent_site.setdefault((r["organisation"], r["country"]), site)
    for r in results:
        k = (r["organisation"], r["country"])
        if k not in ent_ids:
            cur = con.execute(
                "INSERT INTO entity(organisation,country,website) VALUES (?,?,?)",
                (k[0], k[1], ent_site.get(k, "")),
            )
            ent_ids[k] = cur.lastrowid
    for s in all_seed_sources():
        k = (organisation_of(s), canonical_country(s.country))
        if k not in ent_ids:
            cur = con.execute(
                "INSERT INTO entity(organisation,country,website) VALUES (?,?,?)",
                (k[0], k[1], ""),
            )
            ent_ids[k] = cur.lastrowid
        con.execute(
            "INSERT OR IGNORE INTO source VALUES (?,?,?)",
            (s.key, s.display_name, ent_ids[k]),
        )
    stamp = now()
    for r in results:
        m = r["meta"]
        eid = ent_ids[(r["organisation"], r["country"])]
        extra = {k: m[k] for k in ("capabilities", "supported_extensions") if m.get(k)}
        cur = con.execute(
            "INSERT INTO service(source_key,entity_id,role,protocol,url,capabilities_url,version,software,origin,status,error,checked_at,"
            "title,abstract,keywords,fees,access_constraints,provider_name,provider_site,contact_name,contact_email,layer_count,extra) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                r["source_key"],
                eid,
                r.get("role", ""),
                r["protocol"],
                r["url"],
                r.get("cap_url", ""),
                m.get("version", ""),
                r.get("software", ""),
                r["origin"],
                r["status"],
                r.get("error", ""),
                stamp,
                m.get("title", ""),
                m.get("abstract", ""),
                m.get("keywords", ""),
                m.get("fees", ""),
                m.get("access_constraints", ""),
                m.get("provider_name", ""),
                m.get("provider_site", ""),
                m.get("contact_name", ""),
                m.get("contact_email", ""),
                len(r["layers"]),
                json.dumps(extra) if extra else "",
            ),
        )
        sid = cur.lastrowid
        con.executemany(
            "INSERT INTO layer(service_id,name,title,abstract,keywords,path,crs,crs_count,bbox,queryable,styles,metadata_url,props) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    sid,
                    l["name"],
                    l["title"],
                    l["abstract"],
                    l["keywords"],
                    l["path"],
                    ",".join(l["crs"].split(",")[:8]),
                    len([x for x in l["crs"].split(",") if x]),
                    l["bbox"],
                    l["queryable"],
                    l["styles"],
                    l["metadata_url"],
                    json.dumps(l["props"], ensure_ascii=False) if l.get("props") else "",
                )
                for l in r["layers"]
            ],
        )
        # documents: links the service itself publishes
        links = {l["metadata_url"] for l in r["layers"] if l["metadata_url"]}
        for link in sorted(links)[:50]:
            con.execute(
                "INSERT INTO document(service_id,entity_id,kind,path_or_url,title,note) VALUES (?,?,?,?,?,?)",
                (sid, eid, "link", link, "", "layer metadata link, not downloaded"),
            )
    src_entity = {
        s.key: ent_ids[(organisation_of(s), canonical_country(s.country))]
        for s in all_seed_sources()
    }
    for d in discovered:
        con.execute(
            "INSERT INTO discovered(source_key,entity_id,kind,protocol,url,found,detail,layer_count) VALUES (?,?,?,?,?,?,?,?)",
            (
                d["source_key"],
                src_entity.get(d["source_key"]),
                d["kind"],
                d["protocol"],
                d["url"],
                d["found"],
                d["detail"],
                d["layer_count"],
            ),
        )
    # local PDFs
    doc_root = HERE / "documents"
    for pdf_dir in args.pdf_dir:
        for pdf in sorted(Path(pdf_dir).rglob("*.pdf")):
            rel_parts = [
                x
                for x in pdf.relative_to(pdf_dir).parts[:-1]
                if x.lower() not in ("docs", "getcapabilities")
            ]
            dest = doc_root.joinpath(*rel_parts) / pdf.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy2(pdf, dest)
            title, pages, excerpt = pdf_info(dest)
            con.execute(
                "INSERT INTO document(kind,path_or_url,title,bytes,pages,excerpt,note) VALUES (?,?,?,?,?,?,?)",
                (
                    "pdf-local",
                    str(dest.relative_to(HERE)),
                    title,
                    dest.stat().st_size,
                    pages,
                    excerpt,
                    "supplied with the QMS survey of 2026-11-07",
                ),
            )
    con.execute("INSERT INTO layer_fts(layer_fts) VALUES('rebuild')")
    con.execute("INSERT INTO document_fts(document_fts) VALUES('rebuild')")
    con.execute(
        "INSERT INTO run VALUES (?,?,?,?)",
        (
            started,
            now(),
            len(all_seed_sources()),
            json.dumps({"offline": args.offline}),
        ),
    )
    con.commit()
    n = lambda t: con.execute(f"select count(*) from {t}").fetchone()[0]
    print(
        f"database {db.name}: {n('entity')} entities, {n('service')} services, {n('layer')} layers, "
        f"{n('discovered')} probes/listings, {n('document')} documents",
        flush=True,
    )
    con.close()


if __name__ == "__main__":
    main()
