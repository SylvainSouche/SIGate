#!/usr/bin/env python3
"""
report.py - write catalog/CATALOG_REPORT.md from catalog/sigate_catalog.sqlite.

    python3 catalog/report.py

# @impl 0f87-6aef-0ac0-b546
"""

import collections
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
con = sqlite3.connect(HERE / "sigate_catalog.sqlite")
q = lambda sql, *a: con.execute(sql, a).fetchall()
out = []
w = out.append

run = q("select started, finished, seed_sources from run")[0]
w("# Service catalog report\n")
w(
    f"Built {run[1]} from the seed of {run[2]} sources. The database is `catalog/sigate_catalog.sqlite`; see `catalog/README.md` for the schema and example queries. It holds **layer names and service descriptions, never data**.\n"
)

n = lambda sql: q(sql)[0][0]
w("## In numbers\n")
w("| | |\n|---|---|")
w(f"| Entities (organisations) | {n('select count(*) from entity')} |")
answered = q("select count(*) from service where status='ok'")[0][0]
w(f"| Services that answered | {answered} |")
for origin, label in (
    ("seed", "seeded"),
    ("sibling", "found by address pattern (siblings)"),
    ("lead", "found by search (leads)"),
):
    count = q("select count(*) from service where status='ok' and origin=?", origin)[0][
        0
    ]
    w(f"| \u2003of which {label} | {count} |")
not_answering = q("select count(*) from service where origin='seed' and status<>'ok'")[
    0
][0]
w(f"| Seeded services not answering at build time | {not_answering} |")
w(f"| Layer / feature-type names | {n('select count(*) from layer')} |")
directory_entries = q(
    "select count(*) from discovered where kind='directory-service' and found=1"
)[0][0]
w(f"| Directory entries listed (ArcGIS servers) | {directory_entries} |")
csw_count = q("select count(*) from service where protocol='CSW'")[0][0]
w(f"| CSW metadata catalogues found | {csw_count} |")
w(f"| Documents (local PDFs and links) | {n('select count(*) from document')} |\n")

w("## Services and layers by protocol\n")
w("| Protocol | Services | Layers or types |\n|---|---|---|")
for proto, k, l in q(
    "select protocol, count(*), sum(layer_count) from service where status='ok' group by 1 order by 2 desc"
):
    w(f"| {proto} | {k} | {l or 0} |")

w("\n## Other service types the same entity offers (found, not yet seeded)\n")
w(
    "An entity that was seeded with one protocol and also answers with another one, by the address patterns of its server software or from a lead. Counts are layers or types as read from the capabilities.\n"
)
rows = q("""select e.country, s.source_key, s.origin, s.protocol, count(*), sum(s.layer_count)
            from service s join entity e on e.id=s.entity_id where s.status='ok' group by 1,2,3,4""")
d = collections.defaultdict(lambda: {"seed": {}, "extra": {}})
for country, key, origin, proto, k, l in rows:
    d[(country, key)]["seed" if origin == "seed" else "extra"][proto] = (k, l or 0)
w("| Country | Source | Seeded with | Also offers |\n|---|---|---|---|")
for (country, key), v in sorted(d.items()):
    new = [f"{p} ×{k} ({l})" for p, (k, l) in v["extra"].items() if p not in v["seed"]]
    if new:
        w(
            f"| {country} | `{key}` | {', '.join(sorted(v['seed']))} | {', '.join(new)} |"
        )
none = [
    f"`{k}`"
    for (c, k), v in sorted(d.items())
    if not [p for p in v["extra"] if p not in v["seed"]]
]
w(f"\nNo additional protocol found for: {', '.join(none)}.\n")

w("## Metadata catalogues (CSW) found\n")
w("| Source | Address | Title |\n|---|---|---|")
for key, url, title in q(
    "select source_key, url, title from service where protocol='CSW' order by 1"
):
    w(f"| `{key}` | {url} | {title[:60]} |")

w("\n## Other entry points: ArcGIS server directories\n")
w(
    "Services listed by each ArcGIS host involved, and how many advertise a WMS or WFS extension.\n"
)
w("| Host | Services | with WMS | with WFS |\n|---|---|---|---|")
hosts = collections.defaultdict(lambda: [0, 0, 0])
for url, det in q(
    "select url, detail from discovered where kind='directory-service' and found=1"
):
    host = url.split("/rest/services")[0]
    h = hosts[host]
    h[0] += 1
    h[1] += 1 if "WMS" in det else 0
    h[2] += 1 if "WFS" in det else 0
for host, (a, b, c) in sorted(hosts.items(), key=lambda x: -x[1][0]):
    w(f"| {host} | {a} | {b} | {c} |")
fails = q(
    "select source_key, url, detail from discovered where kind='directory-service' and found=0"
)
if fails:
    w("\nDirectories that could not be listed:\n")
    for key, url, det in fails:
        w(f"- `{key}` {url}: {det}")

w("\n## Leads found by search\n")
w("| Source | Address | Result |\n|---|---|---|")
for key, url, found, det, lc in q(
    "select source_key, url, found, detail, layer_count from discovered where kind='lead-probe' order by 1"
):
    w(
        f"| `{key}` | {url} | {'answers, ' + str(lc) + ' layers' if found else 'no: ' + det[:60]} |"
    )

w("\n## Stated terms of use\n")
w(
    "From the services' own capabilities (fees and access constraints). An empty or generic statement is not a licence.\n"
)
w("| Source | Fees | Access constraints |\n|---|---|---|")
seen = set()
for key, fees, ac in q(
    "select source_key, fees, access_constraints from service where status='ok' and origin='seed' and (fees<>'' or access_constraints<>'') order by 1"
):
    k = (key, fees, ac)
    if k in seen:
        continue
    seen.add(k)
    w(f"| `{key}` | {fees[:50]} | {ac[:90].replace('|', '/')} |")

w("\n## Documents\n")
for kind, k in q("select kind, count(*) from document group by 1"):
    w(f"- {kind}: {k}")
w("\nLocal PDFs (copied to `catalog/documents/`):\n")
w("| Title | Pages | Size | File |\n|---|---|---|---|")
for title, pages, size, path in q(
    "select title, pages, bytes, path_or_url from document where kind='pdf-local' order by path_or_url"
):
    w(f"| {title[:70]} | {pages or ''} | {size // 1024} KB | `{path}` |")
w(
    "\nLinks found in the capabilities (layer metadata links) are recorded but **not downloaded**.\n"
)

w("## Seeded services not answering at build time\n")
w("| Source | Protocol | Address | Error |\n|---|---|---|---|")
for key, proto, url, err in q(
    "select source_key, protocol, url, error from service where origin='seed' and status<>'ok' order by 1"
):
    w(f"| `{key}` | {proto} | {url[:80]} | {err[:70].replace('|', '/')} |")

(HERE / "CATALOG_REPORT.md").write_text("\n".join(out) + "\n")
print("wrote", HERE / "CATALOG_REPORT.md")
