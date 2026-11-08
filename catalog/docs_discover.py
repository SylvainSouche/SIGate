#!/usr/bin/env python3
"""
docs_discover.py - find the documents (data sheets, product specifications,
licences, terms of use, user guides) that each service provider publishes.
It lists them; it does not download them.

    python3 catalog/docs_discover.py                 # every entity, biggest first
    python3 catalog/docs_discover.py --top 10        # the 10 biggest by layer count
    python3 catalog/docs_discover.py --only ign_fr   # one source key
    python3 catalog/docs_discover.py --pages 40      # pages crawled per entity

Seeds per entity: its website, the sites named in its services' contact data,
the root of each service host, the metadata links in the catalog, and the
addresses in catalog/doc_seeds.txt (pages found by hand, for sites whose
documentation is built by JavaScript). The crawl stays on the entity's own
domains, obeys robots.txt, waits between requests, and follows pages whose
address or text looks like documentation in any of the languages we serve.

Writes the table `doc_candidate` of sigate_catalog.sqlite and
catalog/DOC_INVENTORY.md. Downloading is a separate, approved step.

# @impl 0f87-6aef-3dc1-de08
"""

import argparse
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = HERE / "sigate_catalog.sqlite"
SEEDS = HERE / "doc_seeds.txt"
UA = "sigate-catalog/0.1 (document inventory; github.com/SylvainSouche/SIGate)"

# sites that appear as an entity's "website" only because a server software names itself there
NOT_A_PROVIDER = re.compile(
    r"(^|\.)(geoserver\.org|mapproxy\.org|mapserver\.org|osgeo\.org|qgis\.org|"
    r"esri\.com|arcgis\.com|localhost|example\.(com|org))$|^127\.|^localhost",
    re.I,
)
DOC_EXT = re.compile(r"\.(pdf|docx?|odt|ods|xlsx?)(\?|#|$)", re.I)
ARCHIVE_EXT = re.compile(r"\.(zip|7z|gz)(\?|#|$)", re.I)
# words that make a page or link worth following, in the languages we serve
FOLLOW = re.compile(
    r"doc|spec|descri|licen[cs]|condit|cgu|terms|guide|manu|handbuch|anleitung|"
    r"nutzung|bedingung|metad|servi[cz]|aide|help|ayuda|ajuda|geodienst|geodat|"
    r"download|t[eé]l[eé]charg|descarg|scaric|herunter|donn[eé]es|datos|dati|"
    r"produit|product|producto|prodott|ressource|recurso|risors|about|apropos|"
    r"standard|inspire|wms|wfs|wmts|api",
    re.I,
)
SKIP = re.compile(
    r"\.(jpe?g|png|gif|svg|css|js|ico|woff2?|mp4|mp3)(\?|$)|mailto:|tel:|javascript:",
    re.I,
)


def fetch(url, timeout=20, method="GET"):
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method=method)
    return urllib.request.urlopen(req, timeout=timeout)


def registrable(host):
    parts = host.lower().split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "gov", "com", "org", "gob", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


class Crawler:
    def __init__(self, domains, delay=0.6):
        self.domains = domains
        self.delay = delay
        self.robots = {}
        self.last = {}

    def allowed(self, url):
        host = urllib.parse.urlsplit(url).netloc
        rp = self.robots.get(host)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            try:
                with fetch(f"https://{host}/robots.txt", timeout=10) as r:
                    rp.parse(r.read().decode("utf8", "replace").splitlines())
            except Exception:
                rp.parse([])  # no robots.txt: allowed
            self.robots[host] = rp
        return rp.can_fetch(UA, url)

    def page(self, url):
        host = urllib.parse.urlsplit(url).netloc
        wait = self.delay - (time.time() - self.last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        self.last[host] = time.time()
        try:
            with fetch(url) as r:
                ctype = r.headers.get("Content-Type", "")
                if "html" not in ctype and "xml" not in ctype:
                    return ""
                return r.read(2_000_000).decode("utf8", "replace")
        except Exception:
            return ""

    def ours(self, url):
        return registrable(urllib.parse.urlsplit(url).netloc) in self.domains


def links_of(base, html):
    out = []
    for m in re.finditer(
        r'<a\b[^>]*?href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html, re.S | re.I
    ):
        href, text = (
            m.group(1).replace("&amp;", "&"),
            re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip(),
        )
        out.append((urllib.parse.urljoin(base, href), text[:120]))
    return out


def sitemap_urls(site):
    """Pages listed in a sitemap, when one exists (cheap way into JS-heavy sites)."""
    root = (
        f"{urllib.parse.urlsplit(site).scheme}://{urllib.parse.urlsplit(site).netloc}"
    )
    found = []
    for path in ("/sitemap.xml",):
        try:
            with fetch(root + path, timeout=15) as r:
                xml = r.read(3_000_000).decode("utf8", "replace")
            found += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
        except Exception:
            pass
    return found[:400]


def crawl(seeds, max_pages, delay):
    domains = {registrable(urllib.parse.urlsplit(s).netloc) for s in seeds if s}
    cr = Crawler(domains, delay)
    queue = [(s, 0) for s in seeds]
    seen, docs = set(), {}
    for s in list(seeds)[:3]:  # sitemaps of the first seeds
        for u in sitemap_urls(s):
            if DOC_EXT.search(u):
                docs.setdefault(u.split("#")[0], (s, ""))
            elif FOLLOW.search(u):
                queue.append((u, 1))
    visited = 0
    while queue and visited < max_pages:
        url, depth = queue.pop(0)
        url = url.split("#")[0]
        if url in seen or SKIP.search(url) or not cr.ours(url):
            continue
        seen.add(url)
        if DOC_EXT.search(url) or ARCHIVE_EXT.search(url):
            docs.setdefault(url, (url, ""))
            continue
        if not cr.allowed(url):
            continue
        html = cr.page(url)
        visited += 1
        for link, text in links_of(url, html):
            if SKIP.search(link):
                continue
            if DOC_EXT.search(link):
                docs.setdefault(link.split("#")[0], (url, text))
            elif ARCHIVE_EXT.search(link):
                docs.setdefault(link.split("#")[0], (url, text))
            elif (
                depth < 2
                and cr.ours(link)
                and (FOLLOW.search(link) or FOLLOW.search(text))
            ):
                queue.append((link, depth + 1))
    return docs, visited


def head(url):
    try:
        with fetch(url, timeout=15, method="HEAD") as r:
            return (
                r.status,
                r.headers.get("Content-Type", ""),
                int(r.headers.get("Content-Length") or 0),
            )
    except Exception as e:
        return getattr(e, "code", 0) or 0, "", 0


def merge_leads(path):
    """Leads found by web search: DOC lines become document candidates (address
    checked with a HEAD request); HUB and TERMS pages go to doc_lead and the
    hubs to doc_seeds.txt for the crawler. Nothing is downloaded."""
    con = sqlite3.connect(DB)
    con.executescript(
        """CREATE TABLE IF NOT EXISTS doc_lead (
        id INTEGER PRIMARY KEY, source_key TEXT, kind TEXT, url TEXT UNIQUE,
        title TEXT, status INTEGER, checked TEXT);"""
    )
    ent = dict(con.execute("select s.key, s.entity_id from source s"))
    seeds = SEEDS.read_text(encoding="utf8") if SEEDS.exists() else ""
    add_seeds = []
    counts = {"DOC": [0, 0], "HUB": [0, 0], "TERMS": [0, 0]}
    for line in path.read_text(encoding="utf8").splitlines():
        parts = [x.strip() for x in line.split(" | ")]
        if len(parts) < 3 or parts[0] not in ent:
            continue
        key, kind, url = parts[0], parts[1], parts[2]
        title = parts[3] if len(parts) > 3 else ""
        if kind not in counts:
            continue
        status, ctype, size = head(url)
        ok = 200 <= status < 300 or status in (405, 403)  # some servers refuse HEAD
        counts[kind][0] += 1
        counts[kind][1] += 1 if ok else 0
        if kind == "DOC":
            con.execute(
                "insert or ignore into doc_candidate(entity_id,source_key,url,found_on,title,status,"
                "content_type,bytes,checked) values (?,?,?,?,?,?,?,?,?)",
                (
                    ent[key],
                    key,
                    url,
                    "web search",
                    title,
                    status,
                    ctype,
                    size,
                    time.strftime("%Y-%m-%d"),
                ),
            )
        else:
            con.execute(
                "insert or ignore into doc_lead(source_key,kind,url,title,status,checked) values (?,?,?,?,?,?)",
                (key, kind, url, title, status, time.strftime("%Y-%m-%d")),
            )
            if ok and url not in seeds:
                add_seeds.append(f"{key} {url}")
        con.commit()
    if add_seeds:
        with SEEDS.open("a", encoding="utf8") as f:
            f.write(
                "# --- hubs and terms pages from web search (round 2)\n"
                + "\n".join(add_seeds)
                + "\n"
            )
    for kind, (n, ok) in counts.items():
        print(f"{kind}: {n} leads, {ok} answered")
    write_inventory(con)


def hand_first(seeds, keys, hand):
    """Hand-found addresses first: they are the best leads."""
    return [u for k in keys for u in hand.get(k, [])] + seeds


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--pages", type=int, default=30)
    ap.add_argument("--delay", type=float, default=0.6)
    ap.add_argument(
        "--merge-leads",
        metavar="FILE",
        help="add a leads file (source_key | DOC/HUB/TERMS | url | title) to the inventory",
    )
    args = ap.parse_args()
    if args.merge_leads:
        return merge_leads(Path(args.merge_leads))

    con = sqlite3.connect(DB)
    con.executescript(
        """CREATE TABLE IF NOT EXISTS doc_candidate (
        id INTEGER PRIMARY KEY, entity_id INTEGER, source_key TEXT, url TEXT UNIQUE,
        found_on TEXT, title TEXT, status INTEGER, content_type TEXT, bytes INTEGER,
        checked TEXT, decision TEXT DEFAULT 'pending');"""
    )
    hand = {}
    if SEEDS.exists():
        for line in SEEDS.read_text(encoding="utf8").splitlines():
            if line.strip() and not line.startswith("#"):
                key, _, url = line.strip().partition(" ")
                hand.setdefault(key, []).append(url.strip())

    rows = con.execute(
        """select e.id, e.organisation, e.country, e.website,
                  (select group_concat(distinct s.key) from source s where s.entity_id=e.id),
                  (select count(*) from layer l join service sv on sv.id=l.service_id where sv.entity_id=e.id)
           from entity e order by 6 desc"""
    ).fetchall()
    if args.top:
        rows = rows[: args.top]
    for eid, org, country, website, keys, nlayers in rows:
        keys = (keys or "").split(",")
        if args.only and args.only not in keys:
            continue
        seeds = [website] if website else []
        for (u,) in con.execute(
            "select distinct provider_site from service where entity_id=? and provider_site<>''",
            (eid,),
        ):
            seeds.append(u)
        for (u,) in con.execute(
            "select distinct url from service where entity_id=?", (eid,)
        ):
            p = urllib.parse.urlsplit(u)
            seeds.append(f"{p.scheme}://{p.netloc}/")
        for k in keys:
            seeds += hand.get(k, [])
        seeds = [
            s
            for s in seeds
            if s.startswith("http")
            and not NOT_A_PROVIDER.search(urllib.parse.urlsplit(s).netloc)
        ]
        seeds = list(dict.fromkeys(hand_first(seeds, keys, hand)))[:40]
        # the metadata links the services advertise are documents too
        meta = [
            u
            for (u,) in con.execute(
                "select distinct path_or_url from document where entity_id=? and kind='link'",
                (eid,),
            )
            if DOC_EXT.search(u)
        ]
        t0 = time.time()
        docs, visited = crawl(seeds, args.pages, args.delay)
        for u in meta:
            docs.setdefault(u, ("service metadata link", ""))
        new = 0
        for url, (found_on, title) in docs.items():
            if con.execute(
                "select 1 from doc_candidate where url=?", (url,)
            ).fetchone():
                continue
            status, ctype, size = head(url)
            con.execute(
                "insert into doc_candidate(entity_id,source_key,url,found_on,title,status,content_type,bytes,checked)"
                " values (?,?,?,?,?,?,?,?,?)",
                (
                    eid,
                    keys[0],
                    url,
                    found_on,
                    title,
                    status,
                    ctype,
                    size,
                    time.strftime("%Y-%m-%d"),
                ),
            )
            new += 1
        con.commit()
        print(
            f"{org[:45]:45} {country:12} layers {nlayers:5}  pages {visited:3}  documents {len(docs):4} (new {new})  {time.time() - t0:.0f}s",
            flush=True,
        )
    write_inventory(con)


LIKELY_DOC = re.compile(
    r"manual|guia|guide|especif|specif|descri|licen|condic|condit|normativ|metad|diccion|"
    r"catalog|leyenda|legend|handbuch|prodinfo|produktinfo|objektkatalog|(^|[/_-])(dc|se|dl|pc)_|"
    r"note|tutor|cgu|terms|ficha|datasheet|leggenda|manuale|anleitung|nutzung|release|folleto|"
    r"faq|ayuda|aide|help|standard|inspire|calidad|qualit",
    re.I,
)
MAX_DOC_BYTES = 40 * 1024 * 1024


def classify(url, title, size):
    """doc: looks like documentation; product: a document that is itself a data
    product (printed map, plan); archive: zipped data, never counted."""
    if ARCHIVE_EXT.search(url):
        return "archive"
    name = urllib.parse.unquote(url.rsplit("/", 1)[-1]) + " " + (title or "")
    return "doc" if LIKELY_DOC.search(name) and size < MAX_DOC_BYTES else "product"


def write_inventory(con):
    rows = con.execute(
        """select e.organisation, d.source_key, d.url, d.title, d.bytes from doc_candidate d
           join entity e on e.id=d.entity_id where d.status between 200 and 299"""
    ).fetchall()
    by = {}
    for org, key, url, title, size in rows:
        kind = classify(url, title, size)
        by.setdefault((org, key), []).append((kind, url, title, size))
    out = [
        "# Document inventory\n",
        "Documents the providers publish, found by crawling their own sites and by web searches. "
        "**Listed, not downloaded.** Sizes come from the servers' headers. *Documentation* = looks like "
        "a data sheet, specification, licence, guide or terms (by file name, under 40 MB); "
        "*other documents* are PDFs that are themselves data products (printed maps, plans); "
        "zipped data files are not counted.\n",
        "| Provider | Source | Documentation | MB | Other documents | MB | Zipped data (not counted) |\n|---|---|---|---|---|---|---|",
    ]
    for (org, key), items in sorted(
        by.items(), key=lambda kv: -sum(1 for i in kv[1] if i[0] == "doc")
    ):
        d = [i for i in items if i[0] == "doc"]
        p = [i for i in items if i[0] == "product"]
        z = [i for i in items if i[0] == "archive"]
        out.append(
            f"| {org} | `{key}` | {len(d)} | {sum(i[3] for i in d) // 1048576} | {len(p)} | "
            f"{sum(i[3] for i in p) // 1048576} | {len(z)} |"
        )
    out.append("\n## Documentation by provider\n")
    for (org, key), items in sorted(
        by.items(), key=lambda kv: -sum(1 for i in kv[1] if i[0] == "doc")
    ):
        d = sorted((i for i in items if i[0] == "doc"), key=lambda i: i[1])
        if not d:
            continue
        out.append(f"\n### {org} (`{key}`)\n")
        for _, url, title, size in d:
            label = (title or urllib.parse.unquote(url.rsplit("/", 1)[-1]))[:80]
            out.append(f"- {size // 1024} KB: [{label}]({url})")
    (HERE / "DOC_INVENTORY.md").write_text("\n".join(out) + "\n", encoding="utf8")
    print("wrote", HERE / "DOC_INVENTORY.md")


if __name__ == "__main__":
    sys.exit(main())
