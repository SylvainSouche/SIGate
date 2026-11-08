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

from pathlib import Path
from typing import Callable, Dict, List, Optional

from ..gateways import wmts_wms
from ..sources.store import AuthConfig, GatewayConfig
from .connections import ConnectionRegistry, _fold
from . import rows as _rows
from .errors import ProtocolNotSupported
from .features import (
    DEFAULT_PAGE_SIZE,
    FeaturePage,
    all_rows,
    count_features,
    query_page,
)
from .layers import FetchFunction, default_fetch_for, list_layers
from .models import API_VERSION, Connection, LayerEntry, SessionInfo


class Session:
    """A connected service: its layers, fetched once and kept."""

    def __init__(
        self, api: "SigateApi", connection: Connection, gateway: GatewayConfig
    ):
        self._api = api
        self.connection = connection
        self._gateway = gateway
        self._layers: Optional[List[LayerEntry]] = None
        self._protocol = connection.protocol
        self._private: Dict = {}

    def layers(
        self, refresh: bool = False, force_large: bool = False
    ) -> List[LayerEntry]:
        if self._layers is None or refresh:
            self._protocol, self._layers, self._private = list_layers(
                self.connection,
                self._gateway,
                fetch=self._api._fetch_for(self._gateway),
                lang=self._api.lang,
                force_large=force_large,
            )
        return list(self._layers)

    def find(self, text: str) -> List[LayerEntry]:
        """Layers whose name, title or group path contains every word of the
        text, ignoring case and accents."""
        words = _fold(text).split()
        return [
            layer
            for layer in self.layers()
            if all(
                w in _fold(f"{layer.name} {layer.title} {layer.path}") for w in words
            )
        ]

    def layer(self, name: str) -> LayerEntry:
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
    ) -> FeaturePage:
        """One page of attribute rows of a WFS or ArcGIS layer. `filter` is a
        CQL expression for WFS, a SQL where clause for ArcGIS."""
        return query_page(
            self.connection,
            self._gateway,
            self.layer(layer_name),
            self._api._fetch_for(self._gateway),
            filter,
            start_index,
            page_size,
        )

    def feature_count(self, layer_name: str, filter: Optional[str] = None):
        """The number of features, or None when the server cannot say."""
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
        """Every row of a layer: (fieldnames, rows)."""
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
        """Download items for the rows that carry file links (see api.rows)."""
        return _rows.build_download_items_from_rows(
            rows, source_name, layer_name, fields
        )

    def info(self) -> SessionInfo:
        layers = self.layers()
        return SessionInfo(
            connection_id=self.connection.id,
            protocol=self._protocol,
            layer_count=len(layers),
            detail={
                k: str(v) for k, v in self._private.items() if not isinstance(v, dict)
            },
        )

    def data_source_uri(
        self,
        layer: LayerEntry,
        authcfg: Optional[str] = None,
        crs_validator: Callable[[str], bool] = lambda crs: True,
    ) -> str:
        """The connection string QGIS's own WMS/WMTS provider takes for this
        layer. `crs_validator` lets a QGIS caller reject CRS strings QGIS
        cannot read; headless callers keep the default."""
        self.layers()
        if layer.protocol == "wmts":
            sets = self._private.get("tilematrixsets", {})
            set_id = layer.extra.get("tilematrixset") or None
            crs = layer.default_crs or "EPSG:3857"
            if set_id in sets and crs_validator(sets[set_id].crs):
                crs = sets[set_id].crs
            elif not crs_validator(crs):
                crs = "EPSG:3857"
            return wmts_wms.build_qgis_wms_uri(
                self._gateway.base_url,
                layer=layer.name,
                tile_matrix_set=set_id,
                style=layer.styles[0] if layer.styles else "",
                crs=crs,
                image_format=layer.formats[0] if layer.formats else "image/png",
                authcfg=authcfg,
                wms=False,
            )
        if layer.protocol == "wms":
            return wmts_wms.build_qgis_wms_uri(
                self._gateway.base_url,
                layer=layer.name,
                tile_matrix_set=None,
                style=layer.styles[0] if layer.styles else "",
                crs=wmts_wms.wms_choose_crs(list(layer.crs), crs_validator)
                if layer.crs
                else "EPSG:3857",
                image_format=layer.formats[0] if layer.formats else "image/png",
                authcfg=authcfg,
                wms=True,
            )
        raise ProtocolNotSupported(
            f"no data source string for {layer.protocol!r} layers in this API version"
        )


class SigateApi:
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
    ) -> None:
        self.data_dir = Path(data_dir).expanduser() if data_dir else None
        self.registry = ConnectionRegistry(self.data_dir, seed_sources)
        self._fetch = fetch
        self._fetch_factory = fetch_factory
        self.lang = lang

    def _fetch_for(self, gateway: GatewayConfig) -> Optional[FetchFunction]:
        if self._fetch is not None:
            return self._fetch
        if self._fetch_factory is not None:
            return self._fetch_factory(gateway)
        return default_fetch_for(gateway)

    # ------------------------------------------------------------- browse

    def countries(self) -> List[str]:
        return self.registry.countries()

    def organisations(self, country: Optional[str] = None) -> List[str]:
        return self.registry.organisations(country)

    def connections(self, **filters) -> List[Connection]:
        """Filters: protocol, country, organisation, text, builtin."""
        return self.registry.find(**filters)

    def connection(self, connection_id: str) -> Connection:
        return self.registry.get(connection_id)

    # ------------------------------------------------------------- manage

    def add_connection(self, **fields) -> Connection:
        """Adds a user connection: display_name, country, protocol, base_url,
        and optionally organisation, auth (AuthConfig) and extra."""
        return self.registry.add(**fields)

    def remove_connection(self, connection_id: str) -> None:
        self.registry.remove(connection_id)

    # ------------------------------------------------------------ connect

    def connect(self, connection_id: str) -> Session:
        connection = self.registry.get(connection_id)
        _source, gateway = self.registry.gateway_of(connection_id)
        return Session(self, connection, gateway)


__all__ = ["SigateApi", "Session", "AuthConfig"]
