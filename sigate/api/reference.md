# SIGate API reference

Generated from the source by `python3 -m sigate.api._reference` (`make api-docs`
in the repository): do not edit by hand. The guide with worked examples is
`docs/api.md`; this file lists every public name with its signature and
documentation. Print it from the command line with `python3 -m sigate.api reference`.

API version: **1**. Names listed here only grow within a version.

## sigate.api

Browse connections, list layers, query and export features, browse file listings, download, build the strings QGIS opens a layer with. No QGIS, no Qt: usable from a script or the command line.

### class `Connection`

One way to reach a provider: a source plus one of its gateways.

Fields:

- `id: str  # stable, e.g. "ign_fr:wmts_wms:0"`
- `source_key: str`
- `display_name: str`
- `country: str`
- `organisation: str`
- `protocol: str  # the gateway type: wmts_wms, wfs, arcgis_rest, atom, stac, csw, ...`
- `base_url: str`
- `role: str = ''  # e.g. "public" / "private", when the source declares one`
- `service: str = ''  # "wms" when a wmts_wms gateway is declared as plain WMS`
- `auth_kind: str = 'none'  # none | apikey_header | token (never the secret)`
- `builtin: bool = True  # False for a connection the user added`

#### method `Connection.to_dict() -> Dict`

A JSON-ready dict.

### class `ConnectionNotFound()`

No connection has this id.

### class `CoverageCut`

The exact request a download would make: the CRS and area (clipped to the coverage when it is in the native CRS), the pixel size and the format, and the number of pixels.

Fields:

- `crs: str`
- `bbox: Tuple[float, float, float, float]  # min x, min y, max x, max y, in crs`
- `width: int`
- `height: int`
- `format: str`

#### property `CoverageCut.pixels() -> int`

width x height.

#### method `CoverageCut.to_dict()`

A JSON-ready dict.

### class `CoverageDetail`

What a WCS coverage says about itself: its pixel grid, extent, CRSes, bands and the formats it can be returned in.

Fields:

- `name: str`
- `title: str`
- `description: str = ''`
- `native_crs: str = ''  # the CRS of its pixel grid, e.g. "EPSG:3057"`
- `crs: Tuple[str, ...] = ()  # the CRSes a request may use`
- `bbox: Optional[Tuple[float, float, float, float]] = None`
- `width: Optional[int] = None  # pixels of the whole coverage`
- `height: Optional[int] = None`
- `resolution: Optional[Tuple[float, float]] = None`
- `bands: Tuple[str, ...] = ()`
- `formats: Tuple[str, ...] = ()`
- `native_format: str = ''`
- `bbox_wgs84: Optional[Tuple[float, float, float, float]] = None`

#### method `CoverageDetail.to_dict() -> Dict`

A JSON-ready dict.

### class `CoverageResult`

What download_coverage wrote: the file, and the exact cut that was asked for.

Fields:

- `path: str`
- `format: str  # the format name the service was asked for, e.g. "GeoTIFF"`
- `crs: str  # the CRS `bbox` is expressed in`
- `bbox: Tuple[float, float, float, float]  # min x, min y, max x, max y actually requested`
- `width: int  # pixels asked for`
- `height: int`
- `size_bytes: int  # size of the file written`
- `url: str  # the GetCoverage request that was sent`

#### method `CoverageResult.to_dict()`

A JSON-ready dict.

### class `CoverageTooLarge()`

The raster asked for would have more pixels than max_pixels allows. Ask for a smaller bbox or a coarser resolution, or raise max_pixels on purpose.

### class `ExportResult`

What export wrote: the file path, the format, how many features, and whether the walk was cut short by max_pages with more left on the server.

Fields:

- `path: str`
- `format: str`
- `count: int  # features written`
- `truncated: bool = False  # stopped at max_pages with more left on the server`

#### method `ExportResult.to_dict()`

A JSON-ready dict.

### class `FeaturePage`

One page of attribute rows (geometry stays on the server side, as in
the widgets: the rows describe the features).

Fields:

- `layer: str`
- `fieldnames: Tuple[str, ...]`
- `rows: Tuple[Dict[str, str], ...]`
- `start_index: int`
- `page_size: int`
- `format: str`
- `has_more: bool`
- `filter: str = ''`
- `total: Optional[int] = None  # the server's count, when it gives one`

#### method `FeaturePage.to_dict() -> Dict`

A JSON-ready dict of the page.

### class `FileEntry`

A folder or a file of a listing.

Fields:

- `title: str`
- `is_dir: bool`
- `href: str  # where a folder opens, or where the file is`
- `size: Optional[int] = None  # bytes, when the listing says`
- `summary: str = ''`

#### method `FileEntry.to_dict()`

A JSON-ready dict of the entry (without the internal gateway handle).

#### method `FileEntry.primary_href() -> str`

The entry's address (the same as `href`).

### class `FileLink`

A downloadable file behind an entry.

Fields:

- `url: str`
- `filename: str`
- `size: Optional[int] = None  # as the listing declares it`
- `expected_hash: Optional[Tuple[str, str]] = None  # (algorithm, hex digest)`

### class `InvalidRequest()`

What the caller asked for cannot be sent to the service: a bbox outside the coverage, a CRS or format it does not offer, a missing size.

### class `LayerDetail`

What a vector layer says about itself, beyond its listing entry.

Fields:

- `name: str`
- `title: str`
- `geometry_type: str = ''  # "Polygon", "Point"... or "" when unknown`
- `crs: str = ''`
- `field_names: Tuple[str, ...] = ()`
- `text_field_names: Tuple[str, ...] = ()  # fields worth offering in a filter`
- `id_field: Optional[str] = None  # the server's own object id, when it names one`
- `max_page_size: Optional[int] = None  # the most rows one request returns`
- `queryable: bool = True`

#### method `LayerDetail.to_dict() -> Dict`

A JSON-ready dict.

### class `Listing`

One page of a file listing (Atom, STAC or Geonorge): its entries, and where this page stands among the others (page, page_count, total are None when the service does not say).

Fields:

- `url: str`
- `title: str`
- `entries: Tuple[FileEntry, ...]`
- `page: int = 1`
- `page_count: Optional[int] = None`
- `total: Optional[int] = None`

#### property `Listing.has_next() -> bool`

True when another page may follow this one.

#### method `Listing.to_dict()`

A JSON-ready dict of the page and its entries.

### class `ListingTooLarge(total)`

The listing reports so many entries that fetching all of them needs an
explicit go-ahead (call again with force=True).

### class `LayerEntry`

One layer a connection offers, in the same shape for every protocol.

Fields:

- `connection_id: str`
- `name: str  # what to ask the service for: WMS name, WMTS identifier, WFS type name, ArcGIS id`
- `title: str`
- `protocol: str  # wmts | wms | wfs | wcs | arcgis_rest | atom`
- `kind: str  # KIND_*`
- `path: str = ''  # the group path, "" at the top level`
- `crs: Tuple[str, ...] = ()`
- `default_crs: str = ''`
- `formats: Tuple[str, ...] = ()`
- `styles: Tuple[str, ...] = ()`
- `queryable: bool = False`
- `extra: Dict[str, str] = field(default_factory=dict)`

#### property `LayerEntry.label() -> str`

'name - title' for display, or just the name when there is no distinct title.

#### method `LayerEntry.to_dict() -> Dict`

A JSON-ready dict.

### class `LayerSource`

What a client hands to QGIS (or any consumer of provider strings) to
instantiate a layer: the connection string, the provider key and the
display name. `kind` says which factory applies: raster or vector.

Fields:

- `uri: str`
- `name: str`
- `provider: str  # "wms", "WFS", "arcgisfeatureserver"`
- `kind: str  # "raster" | "vector"`
- `group: Tuple[str, ...] = ()  # where a client may place it: organisation, service...`

#### method `LayerSource.to_dict() -> Dict`

A JSON-ready dict.

### class `PrefetchJob(ids: Sequence[str], dispatcher: 'Dispatcher'=None)`

A running (or finished) background load. Thread-safe.

#### method `PrefetchJob.cancel() -> None`

Drops what is still queued; a request in flight finishes.

#### property `PrefetchJob.cancelled() -> bool`

True once cancel() was called.

#### property `PrefetchJob.finished() -> bool`

True when every connection of the job is ready, failed or skipped.

#### method `PrefetchJob.wait(timeout: Optional[float]=None) -> bool`

Blocks until the job is over; False if the timeout came first.

### class `ProtocolNotSupported()`

The connection's protocol has no layer listing in this API version.

### class `ReadOnlyConnection()`

A built-in connection cannot be changed or removed. Copy it into a
user connection first.

### class `ServiceError()`

The service did not answer, or answered with something unusable.
The original exception is kept as __cause__.

### class `Session(api: 'SigateApi', connection: Connection, gateway: GatewayConfig)`

A connected service. Get one from SigateApi.connect (fresh) or SigateApi.session (shared and cached); do not construct it yourself.

Nothing is fetched until you ask. What you ask for is fetched once and kept for the life of the Session. A Session is safe to use from several threads: a call made while the same data is loading waits for it instead of asking the service again.

Which calls apply depends on the connection's protocol (`session.connection.protocol`):

- wmts_wms: layers, find, layer_source, raster_target, tilematrixsets
- wcs: layers, find, describe_coverage, download_coverage, layer_source
- wfs and arcgis_rest: layers, find, describe, features, feature_count, all_features, export, layer_source, selection_filter
- atom, stac, geonorge_catalog: browse, browse_all, files, download_plan, download

A call that does not apply raises ProtocolNotSupported. A service that does not answer raises ServiceError.

#### method `Session.layers(refresh: bool=False, force_large: bool=False) -> List[LayerEntry]`

The service's layers, in the same shape for every protocol. Fetched on first use and kept; `refresh=True` asks the service again, `force_large=True` allows a very large Atom listing. Raises ProtocolNotSupported for catalog protocols (use browse) and ServiceError when the service does not answer.

#### property `Session.state() -> str`

idle (nothing asked yet) | loading | ready | error. A failed load
is not kept: the next call asks the service again.

#### method `Session.prefetch() -> None`

Loads what the interface shows first for this connection: the
layers of a layer service, the first page of a file catalog.

#### method `Session.find(text: str) -> List[LayerEntry]`

Layers whose name, title or group path contains every word of `text`, ignoring case and accents.

session.find("pente raster")   # layers mentioning both words

#### method `Session.layer(name: str) -> LayerEntry`

The layer with this name (as in LayerEntry.name); raises KeyError.

#### method `Session.features(layer_name: str, filter: Optional[str]=None, start_index: int=0, page_size: int=DEFAULT_PAGE_SIZE, bbox=None, bbox_wkid: Optional[int]=None) -> FeaturePage`

One page of attribute rows (no geometry) of a WFS or ArcGIS layer.

Parameters: `layer_name` is LayerEntry.name; `filter` is a CQL expression for WFS and an SQL where clause for ArcGIS (None: no filter); `start_index` and `page_size` choose the page (the service may cap the size; see describe().max_page_size); `bbox` is (xmin, ymin, xmax, ymax) in the CRS `bbox_wkid` and limits an ArcGIS query to an area.

Returns a FeaturePage (fieldnames, rows, has_more, total when the service gives it). Raises ProtocolNotSupported for other protocols, ServiceError when the service answers an error (a bad filter is the usual cause: the message carries the server's text).

#### method `Session.describe(layer_name: str) -> LayerDetail`

A vector layer's own description as a LayerDetail: fields, geometry type, CRS, identifier column, page limit, whether it can be queried. For ArcGIS this reads the layer's page (one request, then cached); for WFS the listing already says what is known. Raises ServiceError.

#### method `Session.describe_coverage(layer_name: str) -> CoverageDetail`

A WCS coverage's own description as a CoverageDetail: native CRS, extent, pixel grid and size, bands, the CRSes and formats a request may use. One request to the service, then kept. Raises ProtocolNotSupported for a layer that is not a coverage, ServiceError.

#### method `Session.coverage_cut(layer_name: str, bbox=None, crs: Optional[str]=None, resolution=None, size=None, format: Optional[str]=None, max_pixels: Optional[int]=DEFAULT_MAX_PIXELS) -> CoverageCut`

The cut download_coverage would make for these arguments, worked out and checked without downloading: a CoverageCut with the CRS, the area (clipped to the coverage), the pixel width and height, the format and `pixels`. Use it to show a size before asking. Raises InvalidRequest and CoverageTooLarge exactly as download_coverage does (`max_pixels=None` skips the size limit); reads the coverage's description if it has not been read.

#### method `Session.download_coverage(layer_name: str, dest, bbox=None, crs: Optional[str]=None, resolution=None, size=None, format: Optional[str]=None, max_pixels: int=DEFAULT_MAX_PIXELS) -> CoverageResult`

Downloads a piece of a WCS coverage as a raster file and returns a CoverageResult (path, the cut that was made, size, the request URL).

`bbox` is (min x, min y, max x, max y) in `crs`; leave it out for the whole coverage (only possible in its native CRS, and still limited by `max_pixels`). A bbox in the native CRS is clipped to the coverage. `crs` defaults to the native CRS; a coverage only accepts the CRSes describe_coverage lists. The pixel size is `resolution` (CRS units per pixel, one number or (x, y)) or `size` (width, height in pixels); in the native CRS the coverage's own pixel size is used when neither is given. `format` defaults to GeoTIFF, then any TIFF, then the first the coverage offers. `max_pixels` (default 25 million) refuses an oversized request before it is sent: raises CoverageTooLarge.

Raises InvalidRequest for an impossible cut (checked before any request), ProtocolNotSupported for a layer that is not a coverage, ServiceError when the service fails. The file is written only after a complete reply.

session.download_coverage("LMI_raster:ISL_air-density_50m_3057", "air.tif", bbox=(300000, 350000, 400000, 450000), resolution=500)

#### method `Session.selection_filter(layer_name: str, rows, fieldnames) -> Optional[str]`

A filter that selects exactly these rows, built from the layer's own identifier and written in the layer's filter dialect (CQL-style for WFS, SQL for ArcGIS). Returns None when the rows carry no identifier to select by.

#### method `Session.feature_count(layer_name: str, filter: Optional[str]=None)`

The number of features, or None when the service cannot say (a WFS count ignores a filter, so None is returned when one is given). Raises ProtocolNotSupported, ServiceError.

#### method `Session.all_features(layer_name: str, filter: Optional[str]=None, page_size: int=DEFAULT_PAGE_SIZE, max_pages: Optional[int]=None, progress: Optional[Callable[[int], None]]=None)`

Every row of a layer, page by page: returns (fieldnames, rows).

`page_size` is the rows asked per request; `max_pages` stops the walk early; `progress(rows_so_far)` is called after each page. For a WFS without a filter the walk follows the service's own count, so a server that caps pages below the size asked cannot truncate the result silently.

#### method `Session.download_items(rows, source_name: str, layer_name=None, fields=None)`

Download items for the rows that carry file links (a url-like column), for Session.download. `source_name` and `layer_name` name the folders they are stored in; `fields` limits which link columns are used (default: all). Rows without a link are skipped.

#### method `Session.info() -> SessionInfo`

A SessionInfo: the connection, the protocol actually found (a WMTS/WMS connection may turn out to be one or the other) and the number of layers.

#### method `Session.export(layer_name: str, dest, fmt: str='geojson', filter: Optional[str]=None, page_size: int=DEFAULT_PAGE_SIZE, max_pages: Optional[int]=None, progress: Optional[Callable[[int], None]]=None, bbox=None) -> ExportResult`

Writes every feature of a WFS or ArcGIS layer to a file and returns an ExportResult.

`fmt` is "geojson" (geometry included; ArcGIS gives WGS 84, a WFS gives the layer's CRS and keeps the server's `crs` member) or "csv" (attributes only). `filter` is as in features; `bbox` limits a WFS export to an area; `max_pages` caps the walk (ExportResult.truncated says so); `progress(features_so_far)` is called after each page. The file is written in one go at the end, so a failed fetch leaves no partial file. A WFS must offer application/json output for GeoJSON, otherwise ServiceError says so.

#### method `Session.download(items, dest, on_file_start=None, on_file_progress=None, should_continue=None, download_fn=None)`

Downloads the files of a download plan into the folder `dest` and returns one outcome per item (path, whether it already existed, size and checksum checks, error).

Files are laid out by connection and layer under `dest`; files already there are skipped. `on_file_start(index, total, item)` and `on_file_progress(bytes_done, bytes_total)` report progress; `should_continue()` returning False cancels. `download_fn` replaces the transfer (tests). Items come from download_plan or download_items.

#### method `Session.entry_url() -> str`

The address browsing a file listing starts at (the connection's own, or for STAC its collection's items).

#### method `Session.browse(url: Optional[str]=None, page: int=1, refresh: bool=False)`

One page of a file listing (Atom, STAC, Geonorge) as a Listing: its entries (folders, which open another listing through their `href`, and files) and the page position. `url` defaults to the starting address; `page` starts at 1.

With the API's cache on (cache_ttl) a page already fetched is returned as is until the session expires; `refresh=True` asks again. Raises ProtocolNotSupported for layer services, ServiceError.

#### method `Session.browse_all(url: Optional[str]=None, force: bool=False)`

Every entry of a listing, page by page, as a list of FileEntry. Raises ListingTooLarge (with `.total`) when the listing is very large, unless `force=True`.

#### method `Session.files(entry)`

The downloadable files behind a FileEntry as FileLink objects (address, file name, declared size, expected checksum when the service gives one). An Atom folder-like entry may need a further request to resolve its files.

#### method `Session.download_plan(entries)`

The download items for these entries (see files), laid out by connection and entry title: pass them to Session.download.

#### method `Session.geometry_field(layer_name: str) -> Optional[str]`

The geometry attribute of a WFS feature type as the service declares it (DescribeFeatureType, asked once per session), or None when it gives no usable answer. This is what `$geom` stands for in a filter.

#### method `Session.layer_source(layer: LayerEntry, *, authcfg: Optional[str]=None, filter: Optional[str]=None, restrict_to_bbox: bool=True, name: Optional[str]=None, crs_validator: Callable[[str], bool]=lambda crs: True) -> LayerSource`

What to give QGIS to open a layer: a LayerSource (connection string, provider key, display name, kind, suggested group).

`filter` is the server-side filter in the layer's own dialect (a QGIS expression for WFS, an SQL where clause for ArcGIS); `restrict_to_bbox` makes a WFS layer load only what is in view; `authcfg` is a QGIS authentication configuration id for gated WMS/WMTS; `name` overrides the display name; `crs_validator(crs) -> bool` lets a QGIS caller reject CRS strings QGIS cannot read (headless callers keep the default).

Raises ProtocolNotSupported for file catalogs (use browse and download_plan instead). Open the result in QGIS with sigate.qgis_adapter.add_to_project.

#### method `Session.data_source_uri(layer: LayerEntry, authcfg: Optional[str]=None, crs_validator: Callable[[str], bool]=lambda crs: True) -> str`

The connection string alone (see layer_source).

#### property `Session.tilematrixsets() -> Dict`

The WMTS tile matrix sets of the service as {id: info with crs, levels, finest_resolution}; empty for a WMS.

#### method `Session.raster_target(layer: LayerEntry, crs_validator: Callable[[str], bool]=lambda crs: True) -> tuple`

The (tile matrix set id, CRS) a raster layer will actually be used with. A WMTS layer uses its default tile matrix set's CRS when `crs_validator` accepts it, else EPSG:3857 (a server can declare a CRS no software can read); a WMS layer uses the CRS its source names (gateway extra `crs`, for data a default would not show: polar maps) when the layer offers it, else the best of its own declared CRSes (the id is None).

### class `SessionInfo`

What is known about a connected service.

Fields:

- `connection_id: str`
- `protocol: str  # the protocol actually found: wmts, wms, wfs, wcs, arcgis_rest, atom`
- `layer_count: int`
- `detail: Dict[str, str] = field(default_factory=dict)`

#### method `SessionInfo.to_dict() -> Dict`

A JSON-ready dict.

### class `SigateApi(data_dir=None, *, seed_sources=None, fetch: Optional[FetchFunction]=None, fetch_factory: Optional[Callable[[GatewayConfig], Optional[FetchFunction]]]=None, lang: Optional[str]=None, cache_ttl: Optional[float]=None) -> None`

The entry point of the SIGate API (pure Python: no QGIS, no Qt). Browse the recorded connections, connect to one, list its layers, query features, browse file listings, export, download, and build the strings QGIS needs to open a layer.

    api = SigateApi()                          # or SigateApi(data_dir="~/.sigate")
    session = api.connect("ign_fr:wfs:0")
    session.layers()

Parameters (all optional): data_dir keeps the user's own connections between runs (None: in memory); seed_sources replaces the built-in connections (tests); fetch or fetch_factory replace the network transport (`fetch(url) -> bytes`, or a function giving one per gateway); lang asks services for their text in that language where they can; cache_ttl is how long session() keeps a connected service (None: as long as this object lives, 0: not at all, n: seconds).

#### method `SigateApi.countries() -> List[str]`

The countries that have a connection, sorted.

#### method `SigateApi.organisations(country: Optional[str]=None) -> List[str]`

The organisations that have a connection, optionally only in one country.

#### method `SigateApi.connections(**filters) -> List[Connection]`

The connections matching every filter given; no filter: all of them.

Filters (keywords): `protocol` (wmts_wms, wfs, arcgis_rest, atom, stac,
geonorge_catalog, csw), `country` (English or local name, e.g. "France"
or "Frankreich"), `organisation`, `text` (words looked for in the name,
organisation, country and address, ignoring case and accents), `builtin`
(True: only the connections shipped with SIGate, False: only yours).
Nothing is fetched: this reads the recorded list.

#### method `SigateApi.connection(connection_id: str) -> Connection`

The connection with this id; raises ConnectionNotFound.

#### method `SigateApi.add_connection(**fields) -> Connection`

Records a connection of your own and returns it (it needs a `data_dir`
to survive the end of the program).

Keywords: `display_name`, `country`, `protocol` (wmts_wms, wfs,
arcgis_rest, atom, stac, ...) and `base_url` are required; `organisation`,
`auth` (an AuthConfig, e.g. AuthConfig("apikey_header", "apikey", "KEY"))
and `extra` (a dict of gateway details, e.g. {"service": "wms"} for a
plain WMS) are optional. Raises SigateError when the name or address is
empty.

#### method `SigateApi.remove_connection(connection_id: str) -> None`

Removes a connection the user added; raises ReadOnlyConnection for a built-in one.

#### method `SigateApi.session(connection_id: str) -> Session`

Like connect(), but a service already connected is reused while
its cache entry lives (see cache_ttl), with the listing it loaded.
What a user interface and the prefetch share.

#### method `SigateApi.cache_state(connection_id: str) -> str`

idle | loading | ready | error for a connection's cached session.

#### method `SigateApi.forget(source_key: Optional[str]=None) -> None`

Drops the cached sessions of one source (after its connection
was edited or deleted), or of all of them.

#### method `SigateApi.clear_cache() -> None`

Cancels any running prefetch and drops every cached session.

#### method `SigateApi.prefetch(connection_ids=None, *, country: Optional[str]=None, protocols=None, workers: int=4, on_each=None, first=()) -> PrefetchJob`

Loads in the background what a user interface shows first for
these connections (all of a country's, if `country` is given;
`protocols` narrows them). Returns at once with a PrefetchJob.
Requests to one host go one at a time. A new prefetch cancels the
previous one (what it still had queued is dropped, a request in
flight finishes) and queues behind it, unless it asks for exactly
the same connections and is still running. `first` ids are loaded
before the others.

#### method `SigateApi.connect(connection_id: str) -> Session`

A new Session for a connection id. Nothing is fetched until you ask for layers. Use session() instead to share a cached one.

### class `SigateError()`

Base class of every error raised by the SIGate API.

## sigate.controllers

The state of a browsing session on one layer or one listing (filter, pages, search, what to add): what the tabs do, without any widget. No QGIS, no Qt.

### class `AddRequest`

What "add to the map" resolves to.

Fields:

- `source: LayerSource`
- `selected: int = 0  # rows the user had selected`
- `restricted_to_selection: bool = False  # the source selects exactly those rows`
- `no_id_field: bool = False  # rows selected, but nothing to select them by`

### class `BulkBrowser(session: Optional[Session]=None)`

Browsing a file listing (Atom feed, STAC collection, Geonorge catalog) the way the Bulk tab does: open a page, go to the next or previous, go back, descend into a folder, filter the page or every page, and ask which files the selected entries stand for. Holds the state; a view only shows it.

browser = BulkBrowser(api.session("ign_fr:atom:0"))
browser.open_start()
browser.entries           # FileEntry list of the page
items = browser.download_plan(browser.selected([0, 2]))

#### property `BulkBrowser.start_url() -> str`

Where browsing starts for this connection.

#### method `BulkBrowser.fetch(url: str, page: int=1) -> Listing`

Asks the service for a page of a listing. Changes nothing: safe on
a worker thread.

#### method `BulkBrowser.apply(listing: Listing, url: str, page: int=1, push_history: bool=True) -> Listing`

Makes a fetched page the current one.

#### method `BulkBrowser.open(url: str, push_history: bool=True, page: int=1) -> Listing`

Loads a page of a listing, blocking (fetch, then apply). On failure
(SigateError) nothing changes: the previous listing stays current.

#### method `BulkBrowser.open_start() -> Listing`

Opens the first page of the starting listing.

#### property `BulkBrowser.can_prev() -> bool`

True when there is a previous page.

#### property `BulkBrowser.can_next() -> bool`

True when a next page may exist.

#### method `BulkBrowser.prev() -> Optional[Listing]`

Opens the previous page; None when already on the first.

#### method `BulkBrowser.next() -> Optional[Listing]`

Opens the next page.

#### method `BulkBrowser.back() -> Optional[Listing]`

Returns to the listing left when a folder was opened; None when there is no history.

#### method `BulkBrowser.enter(index: int) -> Optional[Listing]`

Opens the folder at this position of the shown entries; None when
the index is stale or the entry is a file.

#### method `BulkBrowser.filter_page(needle: str) -> List[FileEntry]`

Shows only the entries of the loaded page whose title contains
the text. No request. Ignored while an all-pages search is shown.

#### method `BulkBrowser.find_everywhere(needle: str, force: bool=False)`

Fetches every page of the listing and returns (matching entries,
entries fetched). Raises ListingTooLarge unless forced. Changes
nothing: safe on a worker thread.

#### method `BulkBrowser.apply_search(matched: List[FileEntry]) -> None`

Shows the result of find_everywhere.

#### method `BulkBrowser.search_everywhere(needle: str, force: bool=False)`

Fetches every page of the listing and shows the entries whose
title contains the text. Raises ListingTooLarge unless forced.
Returns (matched, fetched).

#### method `BulkBrowser.clear_filter() -> bool`

Back to the loaded page. True when an all-pages search was shown,
so the page must be loaded again (its entries were replaced).

#### method `BulkBrowser.selected(indices: Sequence[int]) -> List[FileEntry]`

The shown entries at these positions; positions that no longer exist are ignored.

#### method `BulkBrowser.download_plan(entries: Sequence[FileEntry])`

The download items for these entries, ready for Session.download.

### class `FeatureBrowser(session: Session, page_size: int=DEFAULT_PAGE_SIZE)`

Browsing the features of one WFS or ArcGIS layer the way the tabs do: select a layer, set a filter, page through the rows, filter what is loaded, search every page, pick rows and ask what to add to the map or download. Holds the state; a view only shows it.

browser = FeatureBrowser(api.session("ign_fr:wfs:0"), page_size=100)
browser.select_layer("BDTOPO_V3:batiment")
browser.set_filter("hauteur > 20")
page = browser.query(0)
request = browser.add_request([0, 3])      # AddRequest: .source is a LayerSource

#### method `FeatureBrowser.reset() -> None`

Forget everything tied to the previous layer's results.

#### property `FeatureBrowser.layer_name() -> Optional[str]`

The selected layer's name, or None.

#### property `FeatureBrowser.layer_crs() -> str`

The selected layer's CRS (EPSG:4326 when unknown).

#### property `FeatureBrowser.protocol() -> str`

The selected layer's protocol ('wfs', 'arcgis_rest'), or ''.

#### method `FeatureBrowser.select_layer(name: Optional[str], load_detail: bool=True) -> Optional[LayerDetail]`

Selects a layer (or none) and clears the old layer's results.
Reads the layer's description when the protocol has one (one request
for ArcGIS); a failure raises SigateError with the layer still
selected, detail unset. A caller that must not block passes
load_detail=False, runs `session.describe(name)` on a worker thread
and hands the answer to set_detail.

#### method `FeatureBrowser.set_detail(detail: Optional[LayerDetail]) -> None`

Stores a layer description read elsewhere (see select_layer).

#### property `FeatureBrowser.page_size() -> int`

The rows asked per request: the requested size, limited by the service's own maximum when it states one.

#### method `FeatureBrowser.set_filter(text: str) -> None`

Sets the filter as typed (tokens such as $geom and @map_extent are resolved when it is used).

#### method `FeatureBrowser.clear_filter() -> bool`

True when there was a filter to clear.

#### method `FeatureBrowser.geometry_field() -> str`

The name that stands for $geom: the server's own answer, else a
guess from the columns seen, else 'geom'.

#### method `FeatureBrowser.effective_filter(for_qgis: bool=False, extent_wkt: Optional[ExtentWkt]=None) -> Optional[str]`

The active filter with its tokens resolved. for_qgis=False: the
text the server takes (CQL for WFS, geometry in the layer's CRS with
the authority axis order the server expects). for_qgis=True: a QGIS
expression for the native provider (x,y order).

#### method `FeatureBrowser.plan_query(start_index: int=0) -> QueryPlan`

A copy of what the next page query needs (see QueryPlan), taken on
the interface thread.

#### method `FeatureBrowser.clear_rows() -> None`

Drops the loaded rows, so that a query under way never leaves old
rows looking current.

#### method `FeatureBrowser.apply_page(fetched: FetchedPage) -> FeaturePage`

Makes a fetched page the current one.

#### method `FeatureBrowser.query(start_index: int=0, extent_wkt: Optional[ExtentWkt]=None, bbox: Optional[Tuple[float, float, float, float]]=None, bbox_wkid: Optional[int]=None) -> FeaturePage`

One page of rows, blocking: plan_query, fetch, apply_page in a
row. The previous rows are dropped first, so a failed query never
leaves old rows looking current; the failure is raised (SigateError)
after that. A view that must not block does the three steps itself,
the middle one on a worker thread.

#### property `FeatureBrowser.can_prev() -> bool`

True when a previous page exists (never while a search over all pages is shown).

#### property `FeatureBrowser.can_next() -> bool`

True when a next page may exist.

#### method `FeatureBrowser.next_start() -> int`

The start index of the next page.

#### method `FeatureBrowser.prev_start() -> int`

The start index of the previous page.

#### method `FeatureBrowser.filter_results(needle: str) -> List[Dict[str, str]]`

Shows only the loaded rows that contain the text in any field.

#### method `FeatureBrowser.count_total() -> Optional[int]`

The layer's feature count, or None when the server cannot say.

#### method `FeatureBrowser.needs_confirmation(total: Optional[int]) -> bool`

True when a feature count is large enough that fetching every page deserves a confirmation.

#### method `FeatureBrowser.fetch_everything() -> Tuple[List[str], List[Dict[str, str]]]`

Every row of the layer (the filter is not applied), page by page.

#### method `FeatureBrowser.find_everywhere(needle: str) -> Tuple[List[str], List[Dict[str, str]], int]`

Fetches every page and returns (fieldnames, matching rows, rows
fetched). Changes nothing: safe on a worker thread.

#### method `FeatureBrowser.apply_search(fieldnames: List[str], matched: List[Dict[str, str]]) -> None`

Shows the result of find_everywhere.

#### method `FeatureBrowser.search_everywhere(needle: str) -> Tuple[int, int]`

Fetches every page, keeps the rows that match, and shows them.
Returns (matched, fetched).

#### method `FeatureBrowser.leave_search() -> None`

Goes back from a search over all pages to the loaded page.

#### method `FeatureBrowser.add_request(selected_indices: Sequence[int]=(), extent_wkt: Optional[ExtentWkt]=None) -> AddRequest`

What to add to the map: the selected rows when there are any (and
they carry an identifier to select by), else the filtered result.

#### method `FeatureBrowser.download_fields(rows: Sequence[Dict[str, str]]) -> Dict[str, str]`

The download-link columns in these rows: field -> product label.

#### method `FeatureBrowser.has_downloads() -> bool`

True when the shown rows carry download links.

#### method `FeatureBrowser.download_items(rows, fields=None)`

Download items for these rows (all of them or the chosen link columns).

### class `FetchedPage`

The answer to a QueryPlan, ready to be applied to the browser.

Fields:

- `page: FeaturePage`
- `filter: Optional[str]  # the filter actually sent, tokens resolved`
- `start_index: int`

### class `QueryPlan`

Everything a page query needs, copied out of the browser so that the
request can run on a worker thread while the interface goes on. Made by
FeatureBrowser.plan_query on the interface thread; `fetch` is the slow,
thread-safe part; FeatureBrowser.apply_page puts the answer back.

Fields:

- `layer_name: str`
- `protocol: str`
- `filter_text: str`
- `fieldnames: Tuple[str, ...]`
- `page_size: int`
- `start_index: int`

#### method `QueryPlan.fetch(session: Session, extent_wkt: Optional[ExtentWkt]=None, bbox: Optional[Tuple[float, float, float, float]]=None, bbox_wkid: Optional[int]=None) -> FetchedPage`

Asks the service for the page. On failure the exception carries
the filter that was sent as `sigate_filter`.

### `human_size(pixels: int, bytes_per_pixel: int=4) -> str`

A rough size for an uncompressed raster of `pixels` pixels (4 bytes each by default, a 32-bit value): '800 B', '160.0 kB', '100.0 MB', '1.2 GB'. Pass bytes_per_pixel=1 to format a byte count.

### `resolve_filter(session: Session, layer_name: str, protocol: str, text: str, fieldnames: Sequence[str]=(), for_qgis: bool=False, extent_wkt: Optional[ExtentWkt]=None) -> Optional[str]`

A filter as typed, with its tokens resolved (see
FeatureBrowser.effective_filter). A function of its arguments only, so a
worker thread can run it: it may ask the service for the geometry field.

## sigate.qgis_adapter

Turns the API's answers into QGIS objects (layers in the project, canvas extent, QGIS network, layer groups). Import it only inside QGIS.

### class `BackgroundRunner(parent=None, synchronous: Optional[bool]=None) -> None`

Runs functions on worker threads and delivers their results on the
thread this object lives in (the user interface thread).

#### method `BackgroundRunner.run(key: str, work: Callable[[], object], on_done: Callable[[object], None], on_error: Optional[Callable[[Exception], None]]=None) -> int`

Starts `work`; returns its ticket. A call with the same `key` that
is still running is superseded: its result will be dropped.

#### method `BackgroundRunner.busy(key: str) -> bool`

True while the latest call with this key has not been delivered.

#### method `BackgroundRunner.cancel(key: str) -> None`

Drops the result of the latest call with this key (the work itself
runs to its end).

### class `LayerNotValid()`

QGIS could not open the layer the connection string describes.

### `add_to_project(source: LayerSource, project: Optional[QgsProject]=None, group: Optional[Sequence[str]]=None, name: Optional[str]=None) -> QgsMapLayer`

Adds the layer to the project and returns it. `group` is the layer
tree path to put it in (default: the source's own, the connection's
name); pass () to leave it at the top level.

### `canvas_bbox(wkid: int, canvas=None, project=None) -> Optional[Tuple[float, float, float, float]]`

The canvas extent as (xmin, ymin, xmax, ymax) in EPSG:`wkid`. ArcGIS
envelopes are plain x,y: no axis swap, unlike an OGC filter.

### `canvas_bbox_in(crs: str, canvas=None, project=None) -> Optional[Tuple[float, float, float, float]]`

The canvas extent as (xmin, ymin, xmax, ymax) in `crs` (any authority id QGIS reads, e.g. "EPSG:3057"), x before y. None when QGIS does not know the CRS or cannot transform the extent.

### `canvas_extent_wkt(crs: str, qgis_axis_order: bool=False, canvas=None, project=None) -> str`

The canvas extent as a WKT polygon in `crs` (e.g. "EPSG:4326").

For a CRS whose authority order is lat,lon (EPSG:4326 and the like) the
coordinates are swapped, because that is the order OGC servers expect in
a filter literal; QGIS's own x,y order (qgis_axis_order=True) is what its
native provider's expression engine wants. Projected CRSes are never
swapped.

### `emit_in_scope(emit: Callable[[], None], project=None) -> None`

Runs `emit` (which asks QGIS to add layer(s)) and moves whatever
layers it added into the group named by the current scope. With no
scope open, just runs `emit`.

### `group_scope(*names: Optional[str])`

Appends `names` (blank ones skipped) to the current group path for
the duration of the block.

### `make_api(data_dir: Optional[Path]=None, use_qgis_network: bool=False, fetch=None, fetch_factory=None, cache_ttl: Optional[float]=0) -> SigateApi`

A SigateApi wired to this QGIS profile: its user connections folder,
and optionally QGIS's network stack (proxy and certificates). `fetch`
or `fetch_factory` replace the transport (tests, caches). `cache_ttl`:
how long session() keeps a connected service (0 = not at all).

### `set_shared_api(api: Optional[SigateApi]) -> None`

Replaces (or with None, drops) the shared API: for tests, and for a
host that wants its own transport.

### `shared_api() -> SigateApi`

The one API the interface's tabs share, with a cache: a service
listed once (or loaded ahead by prefetch) is not asked for again for
fifteen minutes, whichever tab or dialog opens it. Another plugin may
use it too, to share the same cache.

### `make_layer(source: LayerSource) -> QgsMapLayer`

The QGIS layer for a LayerSource; raises LayerNotValid if QGIS
cannot open it. Nothing is added to a project.

### `qgis_fetch(url: str, authcfg: Optional[str]=None, headers: Optional[dict]=None) -> bytes`

GET `url` through QGIS; raises OSError on failure (the gateways turn
that into their own errors).

### `qgis_fetch_factory(gateway: GatewayConfig) -> Optional[Callable[[str], bytes]]`

A fetch for one gateway, carrying its API-key header when it has
one. Pass as SigateApi(fetch_factory=qgis_fetch_factory).

## sigate.api.uris

The connection strings QGIS's own providers take, built without QGIS.

### `wfs_uri(base_url: str, typename: str, srsname: Optional[str]=None, filter_expression: Optional[str]=None, restrict_to_bbox: bool=True, version: str=WFS_DEFAULT_VERSION) -> str`

Connection string for QGIS's native WFS provider.

Raises ValueError for an empty base_url or typename: either would give a
string the provider cannot use, with no clear error at the point it is
built.

### `wcs_uri(base_url: str, identifier: str) -> str`

Connection string for QGIS's native WCS provider: the service address and the coverage identifier.

Raises ValueError for an empty base_url or identifier. The string follows the form QGIS writes for a WCS layer in a project; opening it in a running QGIS has not been checked by this project's tests (see docs/api.md).

### `arcgis_feature_uri(layer_url: str, epsg: Optional[str]=None, where: Optional[str]=None) -> str`

Connection string for QGIS's native ArcGIS FeatureServer provider.
The layer's own CRS is stated rather than left to the provider to guess;
the filter goes in sql= (see the ArcGIS widget's notes).

## sigate.api.filters

The filter tokens SIGate adds ($geom, @map_extent) and how they resolve.

### `normalize_spatial_function_names(expression_text: str) -> str`

Rewrites common SQL/PostGIS-style ST_-prefixed spatial predicate
names (ST_Intersects, st_within, ...) to CQL_FILTER's own bare names
(INTERSECTS, WITHIN, ...) - see _ST_PREFIXED_ALIASES's own comment
above for why this exists as an active rewrite rather than only an
autocomplete hint. Matches case-insensitively (SQL conventionally
isn't case-sensitive for function names) and only where the name is
immediately followed by an opening parenthesis (a real function
call), so this won't misfire mid-identifier (e.g.
"field_st_intersects_something") the way a bare substring match
would. Not a real CQL/ECQL tokenizer, though: a quoted string
literal value that happens to itself contain e.g. "st_intersect("
would still be rewritten, since this only looks at surrounding
characters, not string-literal context. Accepted as a real but
vanishingly unlikely edge case for what this expression language is
actually used for, rather than justifying a full parser for it.

### `substitute_tokens(expression_text: str, geometry_field_name: str, map_extent_wkt: Optional[str]) -> str`

Prepares a raw, user-typed expression for actual use: replaces
the two special literal tokens with real values (plain text
substitution, not real QGIS expression evaluation), and normalizes
any SQL/PostGIS-style ST_-prefixed spatial predicate name to
CQL_FILTER's own bare form (see normalize_spatial_function_names).
Applied at the point an expression is actually used (sent as a
query, or handed to QGIS's native WFS provider), not stored
pre-substituted, so the editor always displays what the user
actually typed.

map_extent_wkt is substituted unquoted - confirmed, after the same
real reported failure that fixed DEFAULT_SPATIAL_FUNCTIONS above,
that CQL's own spatial predicate functions take a bare geometry
literal directly (WITHIN(geom, POLYGON((...))), not a quoted string
(WITHIN(geom, 'POLYGON((...))') was a real, confirmed 400 Bad
Request - CQL's parser expects a geometry there, not a string, and a
quoted value is the wrong type entirely, not just wrong syntax).

### `substitute_tokens_for_qgis(expression_text: str, map_extent_wkt: Optional[str]) -> str`

The counterpart of substitute_tokens for the "Add to map" path,
where the filter is handed to QGIS's own native WFS provider, which
parses a QGIS *expression*, not CQL.

Confirmed live against IGN's LiDAR HD metadata layer: given SIGate's
CQL text (WITHIN(geom, POLYGON((...)))) the provider silently drops
the filter and loads every feature, with no error; given the same
predicate as a QGIS expression it returns exactly what the server's
own CQL query does (102 features WITHIN, 151 INTERSECTS for the same
extent). So here $geom becomes $geometry (QGIS's geometry reference,
not a server-side field name) and @map_extent becomes
geom_from_wkt('...') - a function call over a quoted string, where
CQL wants a bare literal. The spatial function names themselves
(within, intersects, contains, ...) are identical in both languages;
ST_-prefixed aliases are normalized the same way. map_extent_wkt must
be in the layer's CRS with QGIS's own x,y order - not the
authority-order swap the CQL path applies for geographic CRSes.
