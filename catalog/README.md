# SIGate service catalog

A local SQLite database of the services each seeded entity offers and the **layer names** they serve. It holds descriptions and names, never data. It is a development and research aid, not part of the plugin (the plugin zip contains only `sigate/`).

| File | What |
|---|---|
| `sigate_catalog.sqlite` | the database (rebuilt by the script; about 13 MB) |
| `build_catalog.py` | builds it: reads the seed, probes siblings, lists ArcGIS directories, probes CSW addresses and the leads, catalogues PDFs |
| `catalog_lib.py` | the parsers (WMS, WMTS, WFS, CSW, ArcGIS REST, Atom) and the cached fetcher |
| `leads.txt` | other entry points found by search, one per line; the builder probes them |
| `report.py` | writes `CATALOG_REPORT.md` from the database |
| `crawl.py` | the sharded, time-budgeted, restartable crawl of every seeded service, run by `.github/workflows/crawl-services.yml`; see "Crawling every service on GitHub" below |
| `geonorge_seed.py` | generates SIGate's Norwegian service seed (`sources/geonorge_services.py`) and its doc (`docs/sources_norway_geonorge.md`) from Geonorge's catalogue: every WFS, ArcGIS REST service and Atom feed it lists |
| `eu_harvest.py` | finds the web services published in the datasets of data.europa.eu (WMS, WMTS, WFS, WCS, ArcGIS REST, Atom, CSW, OGC API) and compares them with what SIGate seeds; see below |
| `eu_services.sqlite`, `EU_SERVICES_REPORT.md` | its results: the database (not committed, regenerable) and the report |
| `documents/` | PDFs supplied with the 2026-11-07 survey, copied here and catalogued |
| `cache/` | gzipped capabilities documents (not committed); lets `--offline` rebuild without network |

```
python3 catalog/build_catalog.py --workers 3 --pdf-dir <dir with PDFs>   # full run, a few minutes
python3 catalog/build_catalog.py --offline                                # rebuild from the cache
python3 catalog/build_catalog.py --only ign_es                            # one source
python3 catalog/report.py
```

Use at most 3 workers: with more, servers (Tirol, Piemonte) rate-limit or reset connections. `--forget-errors` retries addresses that answered an HTTP error last time.

## Schema

- `entity(organisation, country, website)` and `source(key, display_name, entity_id)`: who, from the seed.
- `service`: one row per reachable service. `origin` is `seed`, `sibling` (found by address pattern) or `lead` (from `leads.txt`). Carries protocol, address, version, server software when recognisable, status and error, and the service's own metadata: title, abstract, keywords, fees, access constraints, provider, contact, `layer_count`.
- `layer`: one row per layer, feature type or ArcGIS layer: name, title, abstract, keywords, group path, first coordinate systems and their count, bounding box (longitude/latitude), queryable, number of styles, metadata link.
- `discovered`: probes and listings: `sibling-probe` (found or not, with the error), `directory-service` (ArcGIS directory entries with their supported extensions in `detail`), `csw-probe`, `lead-probe`, `sibling-duplicate`.
- `document`: `pdf-local` (title, pages, size, text excerpt) and `link` (layer metadata links, not downloaded).
- `layer_fts` and `document_fts`: full-text search.

## Example queries

```sql
-- every layer about slopes, with its service
SELECT e.country, e.organisation, s.protocol, l.name, l.title
FROM layer_fts f JOIN layer l ON l.id = f.rowid
JOIN service s ON s.id = l.service_id JOIN entity e ON e.id = s.entity_id
WHERE layer_fts MATCH 'pente OR slope OR pendiente OR Hangneigung OR pendenza';

-- entities that offer a WFS we have not seeded
SELECT source_key, url, layer_count FROM service
WHERE origin <> 'seed' AND protocol = 'WFS' ORDER BY source_key;

-- the ArcGIS services of a host that advertise WMS
SELECT url, detail FROM discovered
WHERE kind = 'directory-service' AND url LIKE '%webgis.arpa%' AND detail LIKE '%WMS%';

-- stated terms
SELECT source_key, fees, access_constraints FROM service
WHERE status = 'ok' AND origin = 'seed' AND (fees <> '' OR access_constraints <> '');
```

Drawbacks to keep in mind: a service that did not answer when built has no layers (its error is in `service.error`); bounding boxes are as the service declares them; ArcGIS layers carry only id and name (the directory does not list fields).

## Preparing the embeddings database

A second SQLite database, of layer embeddings, is planned (technique of
[qgis-semantic-plugin-search](https://github.com/SylvainSouche/qgis-semantic-plugin-search):
a compact static embedding model, vectors stored in SQLite, query embedded
locally). Where and how the search works inside SIGate is not decided yet.
What this catalog provides for it:

- `layer_doc` view: one row per layer of every answering service, with the
  text fields to embed (title, name, group path, abstract, keywords, service
  title, abstract and keywords) and the fields to filter on (protocol, country,
  organisation, bounding box, CRS, service address, metadata link).
- `layer.props` (JSON, depends on the protocol): scale hints (`min_scale`,
  `max_scale`, inherited down the WMS layer tree), `attribution`,
  `dimensions` (time), `styles` (name, title), `legend_url`, `identifier`,
  `data_url`, `lang` (only when the service states one) for WMS; `formats`,
  `info_formats`, `tile_matrix_sets`, `styles`, `dimensions` for WMTS;
  `default_crs`, `output_formats` for WFS; `geometry_type`, scales, parent
  for ArcGIS; `categories`, `updated`, `rights`, `links` for Atom.

Language: the text is in the language of the publisher (French, German,
Italian, Slovenian, Spanish, ...). An English-only model such as
`potion-base-8M` cannot embed it usefully, see `project-model` observation
`obs-semantic-search-model-english` and proposal `ai-multilingual-static-model`.

Metadata coverage at the last build (share of layers with an abstract / keywords):
WMS 57 % / 62 %, WFS 66 % / 80 %, WMTS 94 % / 46 %, ArcGIS 12 % / 0 %.
About 1,100 of the 16,600 layers have under 25 characters of title, abstract and
keywords together; these need the linked metadata record (`metadata_url`, set for
29 % of WMS and 32 % of WFS layers) or the service description to be searchable.

## Finding services we do not have: `eu_harvest.py`

The European data portal (data.europa.eu) lists, for each dataset, the services that serve it. Its search takes a format (`WFS_SRVC`, `WMS_SRVC`, `WMTS_SRVC`, `WCS_SRVC`, the several spellings of ArcGIS REST, `ATOM`, `csw`, OGC API) and returns the address of each distribution, so the same query finds every protocol. `eu_harvest.py` turns that into a list of **service endpoints** and says which ones SIGate already seeds.

```
python3 catalog/eu_harvest.py formats                              # the portal's format ids and counts
python3 catalog/eu_harvest.py harvest --types wmts,wcs             # about a minute
python3 catalog/eu_harvest.py harvest --types wfs --country is,no  # one country
python3 catalog/eu_harvest.py harvest --types wms,wfs              # all of Europe: an hour or more
python3 catalog/eu_harvest.py verify --types wcs --top 20          # ask the endpoints, with SIGate's own gateways
python3 catalog/eu_harvest.py report                               # writes EU_SERVICES_REPORT.md
```

- **Scrolling, not paging.** A plain page query stops at 10,000 results (WFS alone is 364,000 datasets), and dates cannot split a set because most datasets have none. The portal's *scroll* mode has no depth limit; the tool reads 1000 datasets per request, pausing 0.3 s between requests. A failed scroll keeps what was read, marks the run incomplete and goes on; running again fills in.
- **Classification.** The address decides first (`service=WFS`, a `/wms` path segment, `/rest/services/.../MapServer`), the portal's declared format second, because the declared format is often wrong (a "WFS" distribution pointing at a WMS is common). `evidence` says which was used; a declared format alone, on an address that is a page, a file or has no service word in it, is dropped.
- **Endpoints.** The address is cut down to the service: request parameters (`service`, `request`, `version`, `layers`, `lang`...) are removed, ArcGIS addresses are cut at `MapServer`/`FeatureServer`/`ImageServer`. Thousands of datasets share a few hundred endpoints. An address with a token or key in it is flagged `gated`; the secret is never stored and the address is left out of the report.
- **Known / known host / new.** *Known*: SIGate seeds exactly this endpoint. *Known host*: SIGate seeds another service on the same site (the way to spot a missing sibling, like Iceland's WFS and WCS). On shared platforms such as ArcGIS Online the organisation id in the path counts as the site. *New*: neither.
- **Large sites.** A site with 200+ endpoints is shown in its own table and left out of the others: it is either a hosting platform that publishes one generated service per dataset (three German platforms hold more than half of all WFS and WMS endpoints) or a large agency. Look there for the big agencies; do not mistake a platform for a source.
- **`verify`** (`--site agenziaentrate` to probe one site) lists the layers of the most-referenced unseeded endpoints through SIGate's own gateways (`ok`, `empty`, `error`, or `unsupported` for CSW and OGC API, which SIGate cannot read), one request at a time per host, at most 3 hosts in parallel, and records the result in the database for the report.
- **A lead, not a source.** A portal entry says a dataset claims a service; whether it is open, stable, in scope or licensed for use is a decision for a person. Nothing is added to the seed automatically.

Tests: `python3 -m pytest catalog/tests -q` (no network).

## Crawling every service on GitHub: `crawl.py` and `crawl-services.yml`

`build_catalog.py` rebuilds the whole catalog in one go. For an unattended run on GitHub Actions, where jobs are limited to 6 hours and a run may be cancelled, `crawl.py` does the same scraping (it reuses `catalog_lib.parse_service`) in pieces that can be stopped and resumed. The workflow `.github/workflows/crawl-services.yml` runs it every Monday at 03:17 UTC, or on demand (Actions tab, *crawl-services*, *Run workflow*). Schedule and manual runs need the file on the repository's default branch (GitHub's rule); until it is there, or from another branch, a push to `expand-sources` whose last commit message contains `[crawl]` starts it (any other push does nothing here).

**What it writes.** `services.sqlite` with exactly two tables:
- `service`: one row per seeded service (`source_key:gateway_type:index`, the same ids as `sigate.api`): country, organisation, protocol, address, the capabilities address that was read, version, server software, outcome (`ok`, `error` or `skipped`), the error, attempts, when and how long it took, and everything the service said about itself: title, abstract, keywords, fees, access constraints, provider and contact, layer count, and an `extra` column (JSON) for any other fact.
- `layer`: one row per layer, feature type, coverage or ArcGIS layer, pointing at its service (`service_id`): name, title, abstract, keywords, group path, coordinate systems, bounding box, queryable, styles, metadata link, and protocol-specific `props` (JSON).

WMS, WMTS, WFS, WCS, ArcGIS REST and Atom are read. Services that need a key or token, and the file catalogs (STAC, Geonorge, CSW), are listed as `skipped` with the reason, so the database lists every seeded service. The automated run uses no secrets.

**How the work is split.**
1. *plan* compares the seed with the previous run's database and makes two lists: **done** (the row is under 30 days old and it worked, was skipped, or has failed 3 times) and **todo** (never crawled, stale, address changed, or failed fewer than 3 times). The todo is split into at most 4 shards.
2. A shard owns **whole countries**: no country is in two shards, so two jobs never hit the same country's services at once. Countries whose services share a host (shared platforms such as ArcGIS Online excepted) go to the same shard for the same reason. Inside a shard everything is **sequential**, one service at a time, at least a second apart on one host.
3. One job per shard runs in parallel and writes its own database. *merge* concatenates the previous state and the shard databases (a service in a shard replaces its older version, layers included) and writes `progress.json` and `PROGRESS.md`: the done list and the todo list with the reason for each.

**Time.** A hosted job is stopped by GitHub at 360 minutes. Each shard gets a budget (default 300 minutes, never more); before every service it checks that the time left covers the longest a service may take (240 s) plus a minute's reserve, and stops cleanly if not. A service that does not answer within 240 s is recorded as an error and the crawl goes on. A host that fails three times in a row trips a circuit breaker that refuses its other services; those refusals say nothing about the services, so they are put aside, not counted as failed attempts, and tried once more after a cool-down (`--cooldown-seconds`, 180 by default) if the budget allows (the first GitHub run of 167 Norwegian services lost 38 to this: `wfs.geonorge.no` timed out a few times from GitHub's network). The crawl step is cut 25 minutes after the budget and the job after 40, so there is always time to save; the shard database is uploaded even if the job fails or is cancelled, and every service is committed the moment it is done. The plan job prints the worst case in Actions minutes (shards × (budget + 40)); the `max_total_minutes` input caps it by shrinking the budget. In practice the whole seed (213 services) takes about 20 minutes of crawling.

**Restarting.** The state is the `scrape-state` artifact (database, `progress.json`, `PROGRESS.md`; kept 90 days) of the latest finished run, however it ended. A run that stops early leaves a todo list and the next run starts from it. When everything is fresh the workflow does nothing but re-save the state so it does not expire. Inputs: `shards`, `budget_minutes`, `max_total_minutes`, `refresh_days`, `countries` (only these), `force` (crawl everything again).

**Run the pieces yourself.**
```
python3 catalog/crawl.py plan --shards 4 --out work/plan.json                     # --prev state/services.sqlite to resume
python3 catalog/crawl.py run --plan work/plan.json --shard 0 --db work/shard-0.sqlite --deadline-minutes 30
python3 catalog/crawl.py merge --prev state/services.sqlite --out state/services.sqlite work/shard-*.sqlite
python3 catalog/crawl.py progress --db state/services.sqlite --out-dir state
# combine crawls made from different places, keeping the best row of each service
# (ok beats skipped beats error, then the newest):
python3 catalog/crawl.py merge --best --out combined.sqlite from-github.sqlite from-my-mac.sqlite
```

A service can fail from one place and work from another (Slovakia's `zbgis_sk` times out from GitHub's runners, Tirol resets connections from a home connection), so a crawl from two places gives a more complete database than either.

**Two databases, two jobs.** The crawl database (`services.sqlite`) is the *working state*: two flat tables, easy to merge and to restart from. The catalogue database (`sigate_catalog.sqlite`, the form `build_catalog.py` makes and `report.py` reads) is the one to *search and build on*: organisations as `entity`, `source`, `service`, `layer`, a full-text index over every layer's name, title, abstract and keywords (`layer_fts`), the `layer_doc` view and the layers' metadata links as `document`s. `crawl.py catalog --db services.sqlite --out sigate_catalog.sqlite` derives the second from the first without any request, with exactly `build_catalog.py`'s schema; the workflow does it on every run (artifact `sigate-catalog`). What only `build_catalog.py` does is not in the derived one: probing *sibling* services of the same server (the older database holds 90 found that way), ArcGIS directory listings, CSW probes and PDFs (`discovered` and the PDF documents stay empty). For those, run `build_catalog.py`; for "everything SIGate seeds, as it is today", derive from the crawl.

**Not covered.** The seed only: services found by `eu_harvest.py` or by sibling probing are not crawled until they are seeded. File catalogs list no layers. The workflow itself can only be exercised on GitHub (its shell steps and the whole pipeline were run locally; the artifact download of the previous state was not).

Tests: `python3 -m pytest catalog/tests -q` (no network; includes guards on the workflow file).
