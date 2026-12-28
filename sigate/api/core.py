"""
api.core - the SIGate API: one object a script, a console, another plugin or
the command line calls to browse the recorded connections, connect to one and
list its layers. Pure Python: no Qt, no QGIS, no hidden global state.

    from sigate.api import SigateApi
    api = SigateApi(data_dir="~/.sigate")
    api.countries()
    api.connections(protocol="wmts_wms", country="France")
    session = api.connect("ign_fr:wmts_wms:0")
    session.layers()
    session.find("pente")

The transport is injectable: pass `fetch` (url in, bytes out) or a
`fetch_factory(gateway)` to use QGIS's network stack, a proxy, a cache or a
recording for tests. Without one, each gateway module uses its own default.

# @impl 0f87-6af0-cebb-e0c5
"""

import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from ..gateways import arcgis_rest, wfs, wmts_wms
from ..sources.store import AuthConfig, GatewayConfig
from .connections import ConnectionRegistry, _fold
from . import rows as _rows
from .errors import ProtocolNotSupported, ServiceError
from .features import (
    DEFAULT_PAGE_SIZE,
    FeaturePage,
    all_rows,
    count_features,
    query_page,
)
from .layers import FetchFunction, default_fetch_for, list_layers
from .models import (
    API_VERSION,
    Connection,
    CoverageDetail,
    LayerDetail,
    LayerEntry,
    LayerSource,
    SessionInfo,
)
from . import browse as _browse
from . import uris
from .prefetch import DEFAULT_PAUSE, Dispatcher, PrefetchJob, _host
from .export import ExportResult, export_features
from .coverage import (
    DEFAULT_MAX_PIXELS,
    CoverageCut,
    CoverageResult,
    describe_coverage as _describe_coverage,
    plan_cut as _plan_cut,
    download_coverage as _download_coverage,
)


# Connection types whose first screen can be loaded ahead of time.
PREFETCHABLE = (
    "wmts_wms",
    "wfs",
    "wcs",
    "arcgis_rest",
    "atom",
    "stac",
    "geonorge_catalog",
)


class Session:
    """A connected service. Get one from SigateApi.connect (fresh) or SigateApi.session (shared and cached); do not construct it yourself.

    Nothing is fetched until you ask. What you ask for is fetched once and kept for the life of the Session. A Session is safe to use from several threads: a call made while the same data is loading waits for it instead of asking the service again.

    Which calls apply depends on the connection's protocol (`session.connection.protocol`):

    - wmts_wms: layers, find, layer_source, raster_target, tilematrixsets
    - wcs: layers, find, describe_coverage, download_coverage, layer_source
    - wfs and arcgis_rest: layers, find, describe, features, feature_count, all_features, export, layer_source, selection_filter
    - atom, stac, geonorge_catalog: browse, browse_all, files, download_plan, download

    A call that does not apply raises ProtocolNotSupported. A service that does not answer raises ServiceError.
    """

    def __init__(
        self, api: "SigateApi", connection: Connection, gateway: GatewayConfig
    ):
        self._api = api
        self.connection = connection
        self._gateway = gateway
        self._layers: Optional[List[LayerEntry]] = None
        self._protocol = connection.protocol
        self._private: Dict = {}
        self._details: Dict[str, object] = {}
        self._geometry_fields: Dict[str, Optional[str]] = {}
        # One request at a time per session: a call made while the same
        # listing is being loaded (in the background, say) waits for it
        # and reuses the result instead of asking the service again.
        self._lock = threading.RLock()
        self._pages: Dict[tuple, object] = {}
        self.created = time.monotonic()
        self.loading = False
        self.error: Optional[str] = None

    def layers(
        self, refresh: bool = False, force_large: bool = False
    ) -> List[LayerEntry]:
        """The service's layers, in the same shape for every protocol. Fetched on first use and kept; `refresh=True` asks the service again, `force_large=True` allows a very large Atom listing. Raises ProtocolNotSupported for catalog protocols (use browse) and ServiceError when the service does not answer."""
        with self._lock:
            if self._layers is None or refresh:
                self.loading = True
                try:
                    self._protocol, self._layers, self._private = list_layers(
                        self.connection,
                        self._gateway,
                        fetch=self._api._fetch_for(self._gateway),
                        lang=self._api.lang,
                        force_large=force_large,
                    )
                    self.error = None
                except Exception as e:
                    self.error = str(e)
                    raise
                finally:
                    self.loading = False
            return list(self._layers)

    @property
    def state(self) -> str:
        """idle (nothing asked yet) | loading | ready | error. A failed load
        is not kept: the next call asks the service again."""
        if self.loading:
            return "loading"
        if self._layers is not None or self._pages:
            return "ready"
        return "error" if self.error else "idle"

    def prefetch(self) -> None:
        """Loads what the interface shows first for this connection: the
        layers of a layer service, the first page of a file catalog."""
        if self.connection.protocol in _browse.MODULES:
            self.browse()
        else:
            self.layers()

    def find(self, text: str) -> List[LayerEntry]:
        """Layers whose name, title or group path contains every word of `text`, ignoring case and accents.

        session.find("pente raster")   # layers mentioning both words
        """
        words = _fold(text).split()
        return [
            layer
            for layer in self.layers()
            if all(
                w in _fold(f"{layer.name} {layer.title} {layer.path}") for w in words
            )
        ]

    def layer(self, name: str) -> LayerEntry:
        """The layer with this name (as in LayerEntry.name); raises KeyError."""
        for layer in self.layers():
            if layer.name == name:
                return layer
        raise KeyError(name)

    # ----------------------------------------------------------- features

    def features(
        self,
        layer_name: str,
        filter: Optional[str] = None,
        start_index: int = 0,
        page_size: int = DEFAULT_PAGE_SIZE,
        bbox=None,
        bbox_wkid: Optional[int] = None,
    ) -> FeaturePage:
        """One page of attribute rows (no geometry) of a WFS or ArcGIS layer.

        Parameters: `layer_name` is LayerEntry.name; `filter` is a CQL expression for WFS and an SQL where clause for ArcGIS (None: no filter); `start_index` and `page_size` choose the page (the service may cap the size; see describe().max_page_size); `bbox` is (xmin, ymin, xmax, ymax) in the CRS `bbox_wkid` and limits an ArcGIS query to an area.

        Returns a FeaturePage (fieldnames, rows, has_more, total when the service gives it). Raises ProtocolNotSupported for other protocols, ServiceError when the service answers an error (a bad filter is the usual cause: the message carries the server's text).
        """
        layer = self.layer(layer_name)
        return query_page(
            self.connection,
            self._gateway,
            layer,
            self._api._fetch_for(self._gateway),
            filter,
            start_index,
            page_size,
            bbox,
            bbox_wkid,
            detail=self._arcgis_detail(layer),
        )

    def _arcgis_detail(self, layer: LayerEntry):
        """The ArcGIS layer's description, read once per session."""
        if layer.protocol != "arcgis_rest":
            return None
        if layer.name not in self._details:
            self._details[layer.name] = self._read_arcgis_detail(layer)
        return self._details[layer.name]

    def _read_arcgis_detail(self, layer: LayerEntry):
        try:
            return arcgis_rest.arcgis_get_layer(
                self._gateway.base_url,
                int(layer.name),
                fetch=self._api._fetch_for(self._gateway),
            )
        except Exception as e:
            raise ServiceError(f"{self.connection.base_url}: {e}") from e

    def describe(self, layer_name: str) -> LayerDetail:
        """A vector layer's own description as a LayerDetail: fields, geometry type, CRS, identifier column, page limit, whether it can be queried. For ArcGIS this reads the layer's page (one request, then cached); for WFS the listing already says what is known. Raises ServiceError."""
        layer = self.layer(layer_name)
        if layer.protocol == "arcgis_rest":
            d = self._arcgis_detail(layer)
            return LayerDetail(
                name=layer.name,
                title=d.name.strip(),
                geometry_type=d.geometry_type.replace("esriGeometry", ""),
                crs=d.epsg or layer.default_crs,
                field_names=tuple(f.name for f in d.fields),
                text_field_names=tuple(d.text_fieldnames),
                id_field=d.object_id_field,
                max_page_size=d.max_record_count,
                queryable=d.can_query,
            )
        return LayerDetail(
            name=layer.name,
            title=layer.title,
            crs=layer.default_crs,
            queryable=layer.queryable,
        )

    def describe_coverage(self, layer_name: str) -> CoverageDetail:
        """A WCS coverage's own description as a CoverageDetail: native CRS, extent, pixel grid and size, bands, the CRSes and formats a request may use. One request to the service, then kept. Raises ProtocolNotSupported for a layer that is not a coverage, ServiceError."""
        layer = self.layer(layer_name)
        if layer.protocol != "wcs":
            raise ProtocolNotSupported(
                f"{layer.protocol!r} layers are not coverages: describe_coverage is for WCS"
            )
        with self._lock:
            key = ("coverage", layer.name)
            if key not in self._details:
                self._details[key] = _describe_coverage(
                    self.connection,
                    self._gateway,
                    layer.name,
                    self._api._fetch_for(self._gateway),
                )
            return self._details[key]

    def coverage_cut(
        self,
        layer_name: str,
        bbox=None,
        crs: Optional[str] = None,
        resolution=None,
        size=None,
        format: Optional[str] = None,
        max_pixels: Optional[int] = DEFAULT_MAX_PIXELS,
    ) -> CoverageCut:
        """The cut download_coverage would make for these arguments, worked out and checked without downloading: a CoverageCut with the CRS, the area (clipped to the coverage), the pixel width and height, the format and `pixels`. Use it to show a size before asking. Raises InvalidRequest and CoverageTooLarge exactly as download_coverage does (`max_pixels=None` skips the size limit); reads the coverage's description if it has not been read."""
        return _plan_cut(
            self.describe_coverage(layer_name),
            bbox,
            crs,
            resolution,
            size,
            format,
            max_pixels,
        )

    def download_coverage(
        self,
        layer_name: str,
        dest,
        bbox=None,
        crs: Optional[str] = None,
        resolution=None,
        size=None,
        format: Optional[str] = None,
        max_pixels: int = DEFAULT_MAX_PIXELS,
    ) -> CoverageResult:
        """Downloads a piece of a WCS coverage as a raster file and returns a CoverageResult (path, the cut that was made, size, the request URL).

        `bbox` is (min x, min y, max x, max y) in `crs`; leave it out for the whole coverage (only possible in its native CRS, and still limited by `max_pixels`). A bbox in the native CRS is clipped to the coverage. `crs` defaults to the native CRS; a coverage only accepts the CRSes describe_coverage lists. The pixel size is `resolution` (CRS units per pixel, one number or (x, y)) or `size` (width, height in pixels); in the native CRS the coverage's own pixel size is used when neither is given. `format` defaults to GeoTIFF, then any TIFF, then the first the coverage offers. `max_pixels` (default 25 million) refuses an oversized request before it is sent: raises CoverageTooLarge.

        Raises InvalidRequest for an impossible cut (checked before any request), ProtocolNotSupported for a layer that is not a coverage, ServiceError when the service fails. The file is written only after a complete reply.

        session.download_coverage("LMI_raster:ISL_air-density_50m_3057", "air.tif", bbox=(300000, 350000, 400000, 450000), resolution=500)
        """
        detail = self.describe_coverage(layer_name)
        return _download_coverage(
            self.connection,
            self._gateway,
            detail,
            self._api._fetch_for(self._gateway),
            dest,
            bbox,
            crs,
            resolution,
            size,
            format,
            max_pixels,
        )

    def selection_filter(self, layer_name: str, rows, fieldnames) -> Optional[str]:
        """A filter that selects exactly these rows, built from the layer's own identifier and written in the layer's filter dialect (CQL-style for WFS, SQL for ArcGIS). Returns None when the rows carry no identifier to select by."""
        layer = self.layer(layer_name)
        if layer.protocol == "wfs":
            id_field = _rows.guess_id_field(list(fieldnames))
            if id_field is None:
                return None
            return _rows.build_id_list_filter(id_field, list(rows))
        if layer.protocol == "arcgis_rest":
            id_field = self._arcgis_detail(layer).object_id_field
            if not id_field or not all(id_field in r for r in rows):
                return None
            return arcgis_rest.build_object_id_filter(
                id_field, [r[id_field] for r in rows]
            )
        return None

    def feature_count(self, layer_name: str, filter: Optional[str] = None):
        """The number of features, or None when the service cannot say (a WFS count ignores a filter, so None is returned when one is given). Raises ProtocolNotSupported, ServiceError."""
        return count_features(
            self.connection,
            self._gateway,
            self.layer(layer_name),
            self._api._fetch_for(self._gateway),
            filter,
        )

    def all_features(
        self,
        layer_name: str,
        filter: Optional[str] = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        max_pages: Optional[int] = None,
        progress: Optional[Callable[[int], None]] = None,
    ):
        """Every row of a layer, page by page: returns (fieldnames, rows).

        `page_size` is the rows asked per request; `max_pages` stops the walk early; `progress(rows_so_far)` is called after each page. For a WFS without a filter the walk follows the service's own count, so a server that caps pages below the size asked cannot truncate the result silently.
        """
        return all_rows(
            self.connection,
            self._gateway,
            self.layer(layer_name),
            self._api._fetch_for(self._gateway),
            filter,
            page_size,
            max_pages,
            progress,
        )

    @staticmethod
    def download_items(rows, source_name: str, layer_name=None, fields=None):
        """Download items for the rows that carry file links (a url-like column), for Session.download. `source_name` and `layer_name` name the folders they are stored in; `fields` limits which link columns are used (default: all). Rows without a link are skipped."""
        return _rows.build_download_items_from_rows(
            rows, source_name, layer_name, fields
        )

    def info(self) -> SessionInfo:
        """A SessionInfo: the connection, the protocol actually found (a WMTS/WMS connection may turn out to be one or the other) and the number of layers."""
        layers = self.layers()
        return SessionInfo(
            connection_id=self.connection.id,
            protocol=self._protocol,
            layer_count=len(layers),
            detail={
                k: str(v) for k, v in self._private.items() if not isinstance(v, dict)
            },
        )

    def export(
        self,
        layer_name: str,
        dest,
        fmt: str = "geojson",
        filter: Optional[str] = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        max_pages: Optional[int] = None,
        progress: Optional[Callable[[int], None]] = None,
        bbox=None,
    ) -> ExportResult:
        """Writes every feature of a WFS or ArcGIS layer to a file and returns an ExportResult.

        `fmt` is "geojson" (geometry included; ArcGIS gives WGS 84, a WFS gives the layer's CRS and keeps the server's `crs` member) or "csv" (attributes only). `filter` is as in features; `bbox` limits a WFS export to an area; `max_pages` caps the walk (ExportResult.truncated says so); `progress(features_so_far)` is called after each page. The file is written in one go at the end, so a failed fetch leaves no partial file. A WFS must offer application/json output for GeoJSON, otherwise ServiceError says so.
        """
        return export_features(
            self.connection,
            self._gateway,
            self.layer(layer_name),
            self._api._fetch_for(self._gateway),
            dest,
            fmt,
            filter,
            page_size,
            max_pages,
            progress,
            bbox,
        )

    def download(
        self,
        items,
        dest,
        on_file_start=None,
        on_file_progress=None,
        should_continue=None,
        download_fn=None,
    ):
        """Downloads the files of a download plan into the folder `dest` and returns one outcome per item (path, whether it already existed, size and checksum checks, error).

        Files are laid out by connection and layer under `dest`; files already there are skipped. `on_file_start(index, total, item)` and `on_file_progress(bytes_done, bytes_total)` report progress; `should_continue()` returning False cancels. `download_fn` replaces the transfer (tests). Items come from download_plan or download_items.
        """
        from ..download import pipeline

        return pipeline.download_items(
            list(items),
            Path(dest),
            download_fn=download_fn,
            on_file_start=on_file_start,
            on_file_progress=on_file_progress,
            should_continue=should_continue,
        )

    # ------------------------------------------------------------ listings

    def entry_url(self) -> str:
        """The address browsing a file listing starts at (the connection's own, or for STAC its collection's items)."""
        return _browse.entry_url(self.connection, self._gateway)

    def browse(self, url: Optional[str] = None, page: int = 1, refresh: bool = False):
        """One page of a file listing (Atom, STAC, Geonorge) as a Listing: its entries (folders, which open another listing through their `href`, and files) and the page position. `url` defaults to the starting address; `page` starts at 1.

        With the API's cache on (cache_ttl) a page already fetched is returned as is until the session expires; `refresh=True` asks again. Raises ProtocolNotSupported for layer services, ServiceError.
        """
        key = (url or self.entry_url(), page)
        cached = self._api.cache_ttl
        with self._lock:
            if cached and not refresh and key in self._pages:
                return self._pages[key]
            self.loading = True
            try:
                listing = _browse.browse(
                    self.connection,
                    self._gateway,
                    self._api._fetch_for(self._gateway),
                    key[0],
                    page,
                )
                self.error = None
            except Exception as e:
                self.error = str(e)
                raise
            finally:
                self.loading = False
            if cached:
                self._pages[key] = listing
            return listing

    def browse_all(self, url: Optional[str] = None, force: bool = False):
        """Every entry of a listing, page by page, as a list of FileEntry. Raises ListingTooLarge (with `.total`) when the listing is very large, unless `force=True`."""
        return _browse.browse_all(
            self.connection,
            self._gateway,
            self._api._fetch_for(self._gateway),
            url,
            force,
        )

    def files(self, entry):
        """The downloadable files behind a FileEntry as FileLink objects (address, file name, declared size, expected checksum when the service gives one). An Atom folder-like entry may need a further request to resolve its files."""
        return _browse.file_links(
            self.connection, self._gateway, self._api._fetch_for(self._gateway), entry
        )

    def download_plan(self, entries):
        """The download items for these entries (see files), laid out by connection and entry title: pass them to Session.download."""
        return _browse.download_plan(
            self.connection, self._gateway, self._api._fetch_for(self._gateway), entries
        )

    def geometry_field(self, layer_name: str) -> Optional[str]:
        """The geometry attribute of a WFS feature type as the service declares it (DescribeFeatureType, asked once per session), or None when it gives no usable answer. This is what `$geom` stands for in a filter."""
        layer = self.layer(layer_name)
        if layer.protocol != "wfs":
            return None
        if layer.name not in self._geometry_fields:
            try:
                self._geometry_fields[layer.name] = wfs.wfs_describe_geometry_field(
                    self._gateway.base_url,
                    layer.name,
                    fetch=self._api._fetch_for(self._gateway),
                )
            except Exception:
                self._geometry_fields[layer.name] = None
        return self._geometry_fields[layer.name]

    def layer_source(
        self,
        layer: LayerEntry,
        *,
        authcfg: Optional[str] = None,
        filter: Optional[str] = None,
        restrict_to_bbox: bool = True,
        name: Optional[str] = None,
        crs_validator: Callable[[str], bool] = lambda crs: True,
    ) -> LayerSource:
        """What to give QGIS to open a layer: a LayerSource (connection string, provider key, display name, kind, suggested group).

        `filter` is the server-side filter in the layer's own dialect (a QGIS expression for WFS, an SQL where clause for ArcGIS); `restrict_to_bbox` makes a WFS layer load only what is in view; `authcfg` is a QGIS authentication configuration id for gated WMS/WMTS; `name` overrides the display name; `crs_validator(crs) -> bool` lets a QGIS caller reject CRS strings QGIS cannot read (headless callers keep the default).

        Raises ProtocolNotSupported for file catalogs (use browse and download_plan instead). Open the result in QGIS with sigate.qgis_adapter.add_to_project.
        """
        self.layers()
        group = (self.connection.display_name,)
        if layer.protocol in ("wmts", "wms"):
            return LayerSource(
                uri=self._raster_uri(layer, authcfg, crs_validator),
                name=name or layer.title or layer.name,
                provider=uris.WMS_PROVIDER_KEY,
                kind="raster",
                group=group,
            )
        if layer.protocol == "wcs":
            return LayerSource(
                uri=uris.wcs_uri(self._gateway.base_url, layer.name),
                name=name or layer.title or layer.name,
                provider=uris.WCS_PROVIDER_KEY,
                kind="raster",
                group=group,
            )
        if layer.protocol == "wfs":
            return LayerSource(
                uri=uris.wfs_uri(
                    self._gateway.base_url,
                    layer.name,
                    srsname=layer.default_crs or None,
                    filter_expression=filter,
                    restrict_to_bbox=restrict_to_bbox,
                ),
                name=name or layer.name,
                provider=uris.WFS_PROVIDER_KEY,
                kind="vector",
                group=group,
            )
        if layer.protocol == "arcgis_rest":
            detail = self._arcgis_detail(layer)
            layer_url = (
                f"{arcgis_rest.arcgis_service_url(self._gateway.base_url)}/{layer.name}"
            )
            return LayerSource(
                uri=uris.arcgis_feature_uri(layer_url, detail.epsg, filter),
                name=name or layer.title or layer.name,
                provider=uris.ARCGIS_FEATURE_PROVIDER_KEY,
                kind="vector",
                group=group,
            )
        raise ProtocolNotSupported(
            f"no data source for {layer.protocol!r} layers in this API version"
        )

    def data_source_uri(
        self,
        layer: LayerEntry,
        authcfg: Optional[str] = None,
        crs_validator: Callable[[str], bool] = lambda crs: True,
    ) -> str:
        """The connection string alone (see layer_source)."""
        return self.layer_source(
            layer, authcfg=authcfg, crs_validator=crs_validator
        ).uri

    @property
    def tilematrixsets(self) -> Dict:
        """The WMTS tile matrix sets of the service as {id: info with crs, levels, finest_resolution}; empty for a WMS."""
        self.layers()
        return self._private.setdefault("tilematrixsets", {})

    def raster_target(
        self,
        layer: LayerEntry,
        crs_validator: Callable[[str], bool] = lambda crs: True,
    ) -> tuple:
        """The (tile matrix set id, CRS) a raster layer will actually be used with. A WMTS layer uses its default tile matrix set's CRS when `crs_validator` accepts it, else EPSG:3857 (a server can declare a CRS no software can read); a WMS layer uses the CRS its source names (gateway extra `crs`, for data a default would not show: polar maps) when the layer offers it, else the best of its own declared CRSes (the id is None)."""
        self.layers()
        if layer.protocol == "wms":
            # a source may name the projection to use (polar data cannot be
            # shown in Web Mercator); used only when the layer offers it
            preferred = self._gateway.extra.get("crs")
            if preferred and preferred in layer.crs and crs_validator(preferred):
                return None, preferred
            crs = (
                wmts_wms.wms_choose_crs(list(layer.crs), crs_validator)
                if layer.crs
                else "EPSG:3857"
            )
            return None, crs
        set_id = layer.extra.get("tilematrixset") or None
        crs = "EPSG:3857"
        declared = self.tilematrixsets.get(set_id) if set_id else None
        if declared is not None and crs_validator(declared.crs):
            crs = declared.crs
        return set_id, crs

    def _raster_uri(self, layer, authcfg, crs_validator) -> str:
        set_id, crs = self.raster_target(layer, crs_validator)
        return wmts_wms.build_qgis_wms_uri(
            self._gateway.base_url,
            layer=layer.name,
            tile_matrix_set=set_id,
            style=layer.styles[0] if layer.styles else "",
            crs=crs,
            image_format=layer.formats[0] if layer.formats else "image/png",
            authcfg=authcfg,
            wms=layer.protocol == "wms",
        )


class SigateApi:
    """The entry point of the SIGate API (pure Python: no QGIS, no Qt). Browse the recorded connections, connect to one, list its layers, query features, browse file listings, export, download, and build the strings QGIS needs to open a layer.

        api = SigateApi()                          # or SigateApi(data_dir="~/.sigate")
        session = api.connect("ign_fr:wfs:0")
        session.layers()

    Parameters (all optional): data_dir keeps the user's own connections between runs (None: in memory); seed_sources replaces the built-in connections (tests); fetch or fetch_factory replace the network transport (`fetch(url) -> bytes`, or a function giving one per gateway); lang asks services for their text in that language where they can; cache_ttl is how long session() keeps a connected service (None: as long as this object lives, 0: not at all, n: seconds).
    """

    version = API_VERSION

    def __init__(
        self,
        data_dir=None,
        *,
        seed_sources=None,
        fetch: Optional[FetchFunction] = None,
        fetch_factory: Optional[
            Callable[[GatewayConfig], Optional[FetchFunction]]
        ] = None,
        lang: Optional[str] = None,
        cache_ttl: Optional[float] = None,
    ) -> None:
        self.data_dir = Path(data_dir).expanduser() if data_dir else None
        self.registry = ConnectionRegistry(self.data_dir, seed_sources)
        self._fetch = fetch
        self._fetch_factory = fetch_factory
        self.lang = lang
        # How long session() keeps a connected service (its listing with
        # it): None = for as long as the API object lives, 0 = not at all
        # (every session() call connects afresh), n = n seconds.
        self.cache_ttl = cache_ttl
        self._lock = threading.RLock()
        self._sessions: Dict[tuple, Session] = {}
        self._host_locks: Dict[str, threading.Lock] = {}
        self._job: Optional[PrefetchJob] = None
        self.prefetch_pause = DEFAULT_PAUSE
        self.prefetch_enabled = True  # a front end may switch background loading off
        self._dispatcher = Dispatcher(self)

    def _fetch_for(self, gateway: GatewayConfig) -> Optional[FetchFunction]:
        if self._fetch is not None:
            return self._fetch
        if self._fetch_factory is not None:
            return self._fetch_factory(gateway)
        return default_fetch_for(gateway)

    # ------------------------------------------------------------- browse

    def countries(self) -> List[str]:
        """The countries that have a connection, sorted."""
        return self.registry.countries()

    def organisations(self, country: Optional[str] = None) -> List[str]:
        """The organisations that have a connection, optionally only in one country."""
        return self.registry.organisations(country)

    def connections(self, **filters) -> List[Connection]:
        """The connections matching every filter given; no filter: all of them.

        Filters (keywords): `protocol` (wmts_wms, wfs, arcgis_rest, atom, stac,
        geonorge_catalog, csw), `country` (English or local name, e.g. "France"
        or "Frankreich"), `organisation`, `text` (words looked for in the name,
        organisation, country and address, ignoring case and accents), `builtin`
        (True: only the connections shipped with SIGate, False: only yours).
        Nothing is fetched: this reads the recorded list."""
        return self.registry.find(**filters)

    def connection(self, connection_id: str) -> Connection:
        """The connection with this id; raises ConnectionNotFound."""
        return self.registry.get(connection_id)

    # ------------------------------------------------------------- manage

    def add_connection(self, **fields) -> Connection:
        """Records a connection of your own and returns it (it needs a `data_dir`
        to survive the end of the program).

        Keywords: `display_name`, `country`, `protocol` (wmts_wms, wfs,
        arcgis_rest, atom, stac, ...) and `base_url` are required; `organisation`,
        `auth` (an AuthConfig, e.g. AuthConfig("apikey_header", "apikey", "KEY"))
        and `extra` (a dict of gateway details, e.g. {"service": "wms"} for a
        plain WMS) are optional. Raises SigateError when the name or address is
        empty."""
        return self.registry.add(**fields)

    def remove_connection(self, connection_id: str) -> None:
        """Removes a connection the user added; raises ReadOnlyConnection for a built-in one."""
        self.registry.remove(connection_id)

    # -------------------------------------------------------------- cache

    def session(self, connection_id: str) -> Session:
        """Like connect(), but a service already connected is reused while
        its cache entry lives (see cache_ttl), with the listing it loaded.
        What a user interface and the prefetch share."""
        key = (connection_id, self.lang)
        ttl = self.cache_ttl
        with self._lock:
            if ttl != 0:
                kept = self._sessions.get(key)
                if kept is not None and (
                    ttl is None or time.monotonic() - kept.created < ttl
                ):
                    return kept
            fresh = self.connect(connection_id)
            if ttl != 0:
                self._sessions[key] = fresh
            return fresh

    def cache_state(self, connection_id: str) -> str:
        """idle | loading | ready | error for a connection's cached session."""
        with self._lock:
            kept = self._sessions.get((connection_id, self.lang))
        return kept.state if kept is not None else "idle"

    def forget(self, source_key: Optional[str] = None) -> None:
        """Drops the cached sessions of one source (after its connection
        was edited or deleted), or of all of them."""
        with self._lock:
            for key in list(self._sessions):
                if source_key is None or key[0].startswith(f"{source_key}:"):
                    del self._sessions[key]

    def clear_cache(self) -> None:
        """Cancels any running prefetch and drops every cached session."""
        if self._job is not None:
            self._job.cancel()
        with self._lock:
            self._sessions.clear()

    def _host_lock(self, host: str) -> threading.Lock:
        with self._lock:
            return self._host_locks.setdefault(host, threading.Lock())

    def prefetch(
        self,
        connection_ids=None,
        *,
        country: Optional[str] = None,
        protocols=None,
        workers: int = 4,
        on_each=None,
        first=(),
    ) -> PrefetchJob:
        """Loads in the background what a user interface shows first for
        these connections (all of a country's, if `country` is given;
        `protocols` narrows them). Returns at once with a PrefetchJob.
        Requests to one host go one at a time. A new prefetch cancels the
        previous one (what it still had queued is dropped, a request in
        flight finishes) and queues behind it, unless it asks for exactly
        the same connections and is still running. `first` ids are loaded
        before the others."""
        if connection_ids is None:
            connection_ids = [
                c.id
                for c in self.connections(country=country)
                if c.protocol in (protocols or PREFETCHABLE)
            ]
        wanted = list(dict.fromkeys(connection_ids))
        with self._lock:
            job = self._job
            if (
                job is not None
                and not job.finished
                and job.ids
                and set(job.ids) == set(wanted)
            ):
                return job
            if job is not None:
                job.cancel()
            pairs = []
            for cid in wanted:
                _source, gateway = self.registry.gateway_of(cid)
                pairs.append((cid, _host(gateway.base_url)))
            self._dispatcher.pause = self.prefetch_pause
            self._job = self._dispatcher.submit(pairs, workers, on_each, first)
            return self._job

    # ------------------------------------------------------------ connect

    def connect(self, connection_id: str) -> Session:
        """A new Session for a connection id. Nothing is fetched until you ask for layers. Use session() instead to share a cached one."""
        connection = self.registry.get(connection_id)
        _source, gateway = self.registry.gateway_of(connection_id)
        return Session(self, connection, gateway)


__all__ = ["SigateApi", "Session", "AuthConfig"]
