# SIGate service catalog

A local SQLite database of the services each seeded entity offers and the **layer names** they serve. It holds descriptions and names, never data. It is a development and research aid, not part of the plugin (the plugin zip contains only `sigate/`).

| File | What |
|---|---|
| `sigate_catalog.sqlite` | the database (rebuilt by the script; about 13 MB) |
| `build_catalog.py` | builds it: reads the seed, probes siblings, lists ArcGIS directories, probes CSW addresses and the leads, catalogues PDFs |
| `catalog_lib.py` | the parsers (WMS, WMTS, WFS, CSW, ArcGIS REST, Atom) and the cached fetcher |
| `leads.txt` | other entry points found by search, one per line; the builder probes them |
| `report.py` | writes `CATALOG_REPORT.md` from the database |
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
