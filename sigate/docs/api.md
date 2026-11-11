# SIGate API — guide for third parties

For people writing **another QGIS plugin** that wants to search SIGate's
sources and put their layers in the project, or **a plain Python script or
light application** that wants to browse the same sources and pull data out.
Nothing here needs the SIGate screens.

- This page: concepts and worked recipes.
- [`../api/reference.md`](../api/reference.md): every public name with its
  signature and documentation (generated from the source; also
  `python3 -m sigate.api reference`).
- In Python: `import sigate.api; help(sigate.api)`, and `help(SigateApi)`,
  `help(Session)` for the classes.
- On the command line: `python3 -m sigate.api --help` (also `sigate-api` after
  `pip install .`).

## 1. What there is

| Package | Needs QGIS | Use it to |
|---|---|---|
| `sigate.api` | **no** (standard library only) | browse the recorded connections, list layers, query and export features, browse file listings, download, and build the strings QGIS opens a layer with |
| `sigate.controllers` | no | keep the state of a browsing session (filter, pages, search, "what to add"): what the SIGate tabs do, without any widget |
| `sigate.qgis_adapter` | **yes** | turn the API's answers into QGIS objects: add a layer to the project, read the map canvas, use QGIS's network stack |

The dependency runs one way: `qgis_adapter` and the tabs use `controllers`,
which use `api`. `api` and `controllers` never import QGIS or Qt (a test
enforces it).

### Getting at it

- **Inside QGIS**, with SIGate installed: `import sigate.api` works from the
  Python console or from another plugin (the plugin folder is on `sys.path`).
  Import `sigate.qgis_adapter` only inside QGIS.
- **Outside QGIS**: `pip install .` from the repository gives `sigate.api`,
  `sigate.controllers` and the `sigate-api` command (no dependencies). Or put
  the folder that contains `sigate/` on `sys.path`.

## 2. The words

| Word | Meaning |
|---|---|
| **connection** | one way to reach a provider: a source (e.g. "IGN France") plus one of its gateways. Has an id like `ign_fr:wfs:0` (source key, protocol, index among the source's gateways of that protocol). |
| **protocol** | what the connection speaks: `wmts_wms`, `wfs`, `wcs`, `arcgis_rest` (layer services); `atom`, `stac`, `geonorge_catalog` (file catalogs); `csw` is recorded but not usable yet. |
| **session** | a connected service. `api.connect(id)` gives a fresh one; `api.session(id)` a shared, cached one. Nothing is fetched until you ask. |
| **layer** (`LayerEntry`) | one thing a layer service offers, in the same shape for every protocol: `name`, `title`, `protocol`, `kind` (`tiles`/`image`/`vector`/`coverage`/`file`), CRSes, formats, styles. |
| **layer source** (`LayerSource`) | what QGIS needs to open a layer: connection string `uri`, provider key, display `name`, `kind` (raster/vector), suggested `group`. |
| **listing** (`Listing`, `FileEntry`) | a page of a file catalog: folders (open another listing) and files. |

Which session calls apply depends on the protocol:

| Protocol | Calls |
|---|---|
| `wmts_wms` | `layers`, `find`, `layer_source`, `raster_target`, `tilematrixsets` |
| `wcs` | `layers`, `find`, `describe_coverage`, `download_coverage`, `layer_source` |
| `wfs`, `arcgis_rest` | `layers`, `find`, `describe`, `features`, `feature_count`, `all_features`, `export`, `layer_source`, `selection_filter` |
| `atom`, `stac`, `geonorge_catalog` | `browse`, `browse_all`, `files`, `download_plan`, `download` |

A call that does not apply raises `ProtocolNotSupported`.

## 3. Recipes

### 3.1 Find a connection

```python
from sigate.api import SigateApi

api = SigateApi()  # SigateApi(data_dir="~/.sigate") keeps your own connections
api.countries()  # ['Argentina', 'Austria', ...]
api.organisations("France")  # ['IGN', 'CRAIG', ...]
api.connections(
    country="France", protocol="wfs"
)  # [Connection(id='ign_fr:wfs:0', ...), ...]
api.connections(text="lidar")  # words in name, organisation, country, address
api.connection("ign_fr:wfs:0").base_url
```

Nothing is fetched: this is the recorded list.

### 3.2 List and search layers

```python
session = api.connect("ign_fr:wmts_wms:0")
layers = session.layers()  # asks the service once, then keeps the answer
session.find("orthophoto")  # layers whose name/title/group has every word
layer = session.layer("ORTHOIMAGERY.ORTHOPHOTOS")  # KeyError if unknown
session.info().protocol  # 'wmts' - a WMTS/WMS connection turns out to be one or the other
```

### 3.3 Open a layer in QGIS (another plugin)

```python
from sigate.qgis_adapter import make_api, add_to_project

api = make_api()  # your QGIS profile's own connections
session = api.connect("ign_fr:wfs:0")
source = session.layer_source(
    session.layer("BDTOPO_V3:batiment"), filter="hauteur > 20"
)
add_to_project(source)  # into the group "IGN (France)"
```

- `filter` is in the layer's own dialect: a QGIS expression for WFS, an SQL
  where clause for ArcGIS. It is applied on the server side by QGIS's provider.
- `add_to_project(source, project=None, group=None, name=None)`: `group=()`
  puts the layer at the top of the layer tree; `name` overrides the display
  name. It raises `LayerNotValid` if QGIS cannot open the layer.
- For a gated WMS/WMTS pass `authcfg="<QGIS authentication id>"` to
  `layer_source`.
- To get only the string (a script, a test): `source.uri`, `source.provider`.

### 3.4 Read features

```python
session = api.connect("ign_fr:wfs:0")
name = "IGNF_LIDAR-HD_METADONNEE:metadata"
detail = session.describe(name)  # fields, CRS, page limit...
page = session.features(name, filter="capteur = 'A'", page_size=100)
page.fieldnames, page.rows, page.has_more
session.feature_count(name)  # 524687, or None if the service cannot say
fieldnames, rows = session.all_features(name, max_pages=10)
```

Rows are attributes only (strings); geometry is for `export`. A WFS count
ignores a filter (you get `None`). Filter dialect: CQL for `features`,
`all_features` and `export` on a WFS; SQL where clause on ArcGIS.

### 3.5 Get the data out

```python
result = session.export(name, "roads.geojson", filter="classe = 'A'", max_pages=20)
(
    result.count,
    result.truncated,
)  # truncated: stopped at max_pages with more on the server
session.export(name, "roads.csv", fmt="csv")  # attributes only
```

GeoJSON has geometry: from ArcGIS in WGS 84, from a WFS in the layer's CRS (the
server's `crs` member is kept). The WFS must offer `application/json` output,
otherwise a `ServiceError` says so. The file is written in one go at the end: a
failed fetch leaves no partial file.

#### Rasters as data: WCS coverages

A WCS serves *coverages*: rasters whose pixels are values (elevation, wind, land
cover), not a picture. They are listed like any layer (`kind == "coverage"`) and
you download a **cut** of one, because a whole coverage can be gigabytes:

```python
session = api.connect("lmi_is:wcs:0")
layer = session.find("air-density")[0]
coverage = session.describe_coverage(layer.name)
(
    coverage.native_crs,
    coverage.resolution,
    coverage.formats,
)  # EPSG:3057, (147.0, 147.0), ('GeoTIFF', ...)
raster = session.download_coverage(
    layer.name,
    "air.tif",
    bbox=(
        300000,
        350000,
        400000,
        450000,
    ),  # min x, min y, max x, max y, in the coverage's CRS
    resolution=500,  # CRS units per pixel; or size=(200, 200)
)
raster.width, raster.height, raster.size_bytes, raster.path

# What a download would ask for, worked out and checked without downloading it:
cut = session.coverage_cut(
    layer.name, bbox=(300000, 350000, 400000, 450000), resolution=500
)
(
    cut.width,
    cut.height,
    cut.pixels,
    cut.bbox,
)  # 200, 200, 40000, (300000.0, 350000.0, 400000.0, 450000.0)
```

The bbox is in `crs` (default: the coverage's own CRS; it can only be left out for
the native CRS, where it means the whole coverage). A bbox in the native CRS is
clipped to the coverage; without `resolution` or `size` the native pixel size is
used. The format is GeoTIFF unless you ask for another one the coverage offers.
Every check runs *before* the request is sent: a CRS the coverage does not offer, a
bbox outside it or a format it lacks raise `InvalidRequest`, and a cut with more
than `max_pixels` (default 25 million) raises `CoverageTooLarge`. The file is
written only after a complete reply. WCS version 1.0.0 is used.

`layer_source` gives the connection string for QGIS's `wcs` provider, built in the
form QGIS writes for such a layer. **Opening it in a running QGIS has not been
checked** by this project's tests (the provider did not open the Icelandic
coverages in the headless setup used), so prefer `download_coverage` and open the
GeoTIFF with the `gdal` provider until that is confirmed.

### 3.6 Browse a file catalog and download

```python
session = api.connect("ign_fr:atom:0")
listing = session.browse()  # first page: Listing
for entry in listing.entries:
    entry.title, entry.is_dir, entry.href, entry.size
sub = session.browse(listing.entries[0].href)  # open a folder
everything = session.browse_all(
    listing.url
)  # all pages; ListingTooLarge unless force=True
links = session.files(entry)  # FileLink: url, filename, size, expected_hash
plan = session.download_plan([entry])  # items laid out by connection and entry
outcomes = session.download(
    plan, "/data/sigate", on_file_progress=lambda done, total: None
)
```

Files already present are skipped; sizes and checksums are checked and
reported per item.

### 3.7 Browse like the tabs do (controllers)

```python
from sigate.controllers import FeatureBrowser, BulkBrowser

browser = FeatureBrowser(api.session("ign_fr:wfs:0"), page_size=100)
browser.select_layer("BDTOPO_V3:batiment")
browser.set_filter("ST_Within($geom, @map_extent)")  # SIGate tokens, see below
browser.query(
    0, extent_wkt=lambda qgis_order: wkt
)  # raises SigateError; old rows dropped first
browser.can_next, browser.next_start()
browser.filter_results("mairie")  # on what is loaded, no request
browser.search_everywhere("mairie")  # every page, then filter
request = browser.add_request([0, 3], extent_wkt=...)  # AddRequest
request.source  # a LayerSource
request.restricted_to_selection, request.no_id_field
```

Filter tokens, resolved before the filter is sent: `$geom` is the layer's
geometry field (asked from the server), `@map_extent` the map extent as a WKT
polygon your `extent_wkt(qgis_axis_order)` supplies. `BulkBrowser` does the same
for file catalogs: `open_start()`, `next()`, `prev()`, `back()`, `enter(i)`,
`filter_page(text)`, `search_everywhere(text)`, `selected(indices)`,
`download_plan(entries)`.

#### Without blocking a user interface

`query`, `open` and `search_everywhere` wait for the service. A screen that must
stay responsive uses the three steps they are made of, with only the middle one
on a worker thread:

```python
plan = browser.plan_query(0)  # interface thread: copies what the query needs
fetched = plan.fetch(
    session, extent_wkt
)  # worker thread: asks the service, changes nothing
browser.apply_page(fetched)  # interface thread: becomes the current page
```

`BulkBrowser` has `fetch(url, page)` / `apply(listing, url, page)` and
`find_everywhere` / `apply_search`; `FeatureBrowser` also has `find_everywhere` /
`apply_search`, `select_layer(name, load_detail=False)` with `set_detail`, and
`clear_rows`. Inside QGIS, `sigate.qgis_adapter.BackgroundRunner` does the
threading for you (this is what SIGate's own tabs use):

```python
from sigate.qgis_adapter import BackgroundRunner

runner = BackgroundRunner(parent_widget)
runner.run("page", lambda: plan.fetch(session), on_done=show_page, on_error=report)
```

`work` runs on a worker thread and must not touch Qt or QGIS objects (read the
canvas, widget text and anything else of that kind first, and pass plain
values). `on_done(result)` and `on_error(exception)` run on the interface
thread. Starting a call with a `key` that is already running supersedes the
older one: its result is dropped, so a slow answer to an earlier choice never
overwrites a later one; `runner.cancel(key)` drops it too.

### 3.8 Be fast: cache and background loading

```python
api = SigateApi(cache_ttl=900)  # keep connected services for 15 minutes
session = api.session("ign_fr:wfs:0")  # reused while it lives
job = api.prefetch(country="France")  # returns at once
job.wait(60)
job.ready, job.failed, job.skipped
api.cache_state("ign_fr:wfs:0")  # idle | loading | ready | error
api.forget("ign_fr")  # after a connection was edited
```

`cache_ttl`: `None` keeps a session as long as the API object lives, `0`
caches nothing, a number is seconds. The prefetch loads each service's first
screen (layers for a layer service, first page for a file catalog).

- Requests to one host go one at a time with a short pause (`api.prefetch_pause`,
  0.2 s); different hosts go in parallel, in one pool of at most `workers` (4).
- A new `prefetch` cancels the previous one: its queued requests are dropped at
  once, one already on the wire finishes, and the new ones queue behind. Asking
  for exactly the same connections again returns the running job.
- A call made while the same listing is loading waits for it instead of asking
  the service again. A failed load is not kept: the next call asks again.
- Background threads only do plain HTTP. `on_each(connection_id, ok)` runs on a
  worker thread: do not touch a user interface from it.

Inside QGIS, `sigate.qgis_adapter.shared_api()` is the one cached API SIGate's
own tabs use; using it too shares their cache and their prefetch.

### 3.9 Your own connections and the network

```python
from sigate.api import AuthConfig

api = SigateApi(data_dir="~/.sigate")
c = api.add_connection(
    display_name="My WFS",
    country="France",
    protocol="wfs",
    base_url="https://example.org/wfs",
    auth=AuthConfig("apikey_header", "apikey", "KEY"),
)
api.remove_connection(c.id)  # built-in connections raise ReadOnlyConnection
```

The transport is replaceable: `SigateApi(fetch=f)` with `f(url) -> bytes`, or
`fetch_factory=g` with `g(gateway) -> f` (for a proxy, a cache, a recording in
tests). In QGIS, `make_api(use_qgis_network=True)` sends requests through QGIS's
network stack (proxy, certificates). A connection with an API key sends it as
the header it declares.

## 4. Errors

All derive from `SigateError`; a bare network exception does not escape.

| Error | Raised when |
|---|---|
| `ConnectionNotFound` | the id is not a recorded connection |
| `ReadOnlyConnection` | you remove a built-in connection |
| `InvalidRequest` | what you asked for cannot be sent: a WCS cut outside the coverage, a CRS or format it does not offer, a missing pixel size |
| `CoverageTooLarge` | (an `InvalidRequest`) a WCS cut would have more than `max_pixels` pixels |
| `ProtocolNotSupported` | the call does not apply to this protocol (e.g. `features` on a WMTS, `layers` on a STAC catalog: use `browse`) |
| `ServiceError` | the service does not answer or answers nonsense; the message names the address. A rejected filter carries the server's text. |
| `ListingTooLarge` | `browse_all` on a very large listing without `force=True` (`.total` says how many) |
| `LayerNotValid` | (`sigate.qgis_adapter`) QGIS cannot open the layer |

## 5. Threads and time

A `Session` is safe to share between threads. Calls are synchronous and can take
seconds on a slow service (IGN's WFS capabilities took between 3 and 38 seconds
in testing): a user interface must not call them on its own thread. Use
`BackgroundRunner` (section 3.7) or your own worker, and `prefetch` to have
things ready ahead of time. Timeouts are 30 seconds per read.

## 6. Command line

```sh
python3 -m sigate.api connections --country France --protocol wfs
python3 -m sigate.api layers ign_fr:wfs:0 --text lidar --limit 5
python3 -m sigate.api features ign_fr:wfs:0 IGNF_LIDAR-HD_METADONNEE:metadata --page-size 3
python3 -m sigate.api export ign_fr:wfs:0 BDTOPO_V3:commune communes.geojson --max-pages 2
python3 -m sigate.api uri ign_fr:wmts_wms:0 ORTHOIMAGERY.ORTHOPHOTOS
python3 -m sigate.api browse ign_fr:atom:0
python3 -m sigate.api coverage lmi_is:wcs:0 LMI_raster:ISL_air-density_50m_3057
python3 -m sigate.api download-coverage lmi_is:wcs:0 LMI_raster:ISL_air-density_50m_3057 air.tif --bbox 300000 350000 400000 450000 --resolution 500
python3 -m sigate.api reference | less
```

Everything prints JSON except `uri` (the string) and `reference` (Markdown).
`--data-dir DIR` points at your own connections, `--lang fr` asks services for
their text in French where they can. Errors go to stderr with exit code 1.

## 7. Compatibility

`API_VERSION` (in `sigate.api`) is 1. Names exported from `sigate.api`,
`sigate.controllers` and `sigate.qgis_adapter` (the reference lists them) are
only added to within a version; a removal or a changed meaning bumps it.
`sigate.ui`, `sigate.gateways`, `sigate.sources` and `sigate.download` are
internal: use them at your own risk. Two helper modules are public although not
re-exported: `sigate.api.uris` (the connection strings, built without QGIS)
and `sigate.api.filters` (the `$geom` / `@map_extent` tokens).

Every public name of the three packages has a docstring, and the reference is
regenerated from them (`make api-docs`); a test fails when it is stale.
