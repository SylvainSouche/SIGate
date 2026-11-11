"""
api.layers - listing the layers of one connection, in one shape for every
protocol. Wraps the gateway modules; adds nothing that needs Qt or QGIS.
"""

from typing import Callable, Dict, List, Optional, Tuple

from ..gateways import arcgis_rest, atom, wcs, wfs, wmts_wms
from ..sources.store import GatewayConfig
from .errors import ProtocolNotSupported, ServiceError, SigateError
from .models import (
    KIND_COVERAGE,
    KIND_FILE,
    KIND_IMAGE,
    KIND_TILES,
    KIND_VECTOR,
    Connection,
    LayerEntry,
)

FetchFunction = Callable[[str], bytes]

SUPPORTED = ("wmts_wms", "wfs", "wcs", "arcgis_rest", "atom")


def default_fetch_for(gateway: GatewayConfig) -> Optional[FetchFunction]:
    """The transport for a gateway that needs a header; None otherwise, so
    the gateway module uses its own default."""
    if gateway.auth.kind == "apikey_header" and gateway.auth.header_name:
        return atom.fetch_with_header(
            gateway.auth.header_name, gateway.auth.value or ""
        )
    return None


def _unique(values) -> Tuple[str, ...]:
    return tuple(dict.fromkeys(v for v in values if v))


def list_layers(
    connection: Connection,
    gateway: GatewayConfig,
    fetch: Optional[FetchFunction] = None,
    lang: Optional[str] = None,
    force_large: bool = False,
) -> Tuple[str, List[LayerEntry], Dict]:
    """Returns (protocol found, layers, private detail). The detail carries
    what a later step needs (the WMTS tile matrix sets); callers keep it."""
    if connection.protocol in ("stac", "geonorge_catalog"):
        raise ProtocolNotSupported(
            f"a {connection.protocol!r} connection is a catalog of files, not a "
            "list of layers: browse it with session.browse()"
        )
    if connection.protocol not in SUPPORTED:
        raise ProtocolNotSupported(
            f"listing layers is not available for {connection.protocol!r} connections yet"
        )
    try:
        if connection.protocol == "wmts_wms":
            return _wmts_wms(connection, gateway, fetch, lang)
        if connection.protocol == "wfs":
            return _wfs(connection, gateway, fetch)
        if connection.protocol == "wcs":
            return _wcs(connection, gateway, fetch)
        if connection.protocol == "arcgis_rest":
            return _arcgis(connection, gateway, fetch)
        return _atom(connection, gateway, fetch, force_large)
    except SigateError:
        raise
    except Exception as e:  # the gateway modules raise many kinds of error
        raise ServiceError(f"{connection.base_url}: {e}") from e


def _wmts_wms(connection, gateway, fetch, lang):
    # A gateway declared as plain WMS skips the WMTS attempt; an undeclared
    # one tries WMTS first and falls back to WMS when that finds nothing.
    layers, tilematrixsets, wmts_error = [], {}, None
    if connection.service.lower() != "wms":
        try:
            layers, tilematrixsets = wmts_wms.wmts_get_capabilities(
                gateway.base_url, fetch=fetch, lang=lang
            )
        except Exception as e:
            wmts_error = e
    if layers:
        out = []
        for info in layers:
            sets = [
                tilematrixsets[k]
                for k in info.tilematrixset_links
                if k in tilematrixsets
            ]
            crs = _unique(s.crs for s in sets)
            out.append(
                LayerEntry(
                    connection_id=connection.id,
                    name=info.identifier,
                    title=info.title,
                    protocol="wmts",
                    kind=KIND_TILES,
                    crs=crs,
                    default_crs=crs[0] if crs else "",
                    formats=tuple(info.formats),
                    styles=tuple(info.styles),
                    extra={"tilematrixset": info.default_tilematrixset or ""},
                )
            )
        return "wmts", out, {"tilematrixsets": tilematrixsets}
    try:
        wms_layers = wmts_wms.wms_get_capabilities(gateway.base_url, fetch=fetch)
    except Exception as wms_error:
        raise wmts_error or wms_error
    out = [
        LayerEntry(
            connection_id=connection.id,
            name=info.identifier,
            title=info.title,
            protocol="wms",
            kind=KIND_IMAGE,
            crs=tuple(info.crs),
            default_crs=wmts_wms.wms_choose_crs(list(info.crs)) if info.crs else "",
            formats=tuple(info.formats),
            styles=tuple(info.styles),
        )
        for info in wms_layers
    ]
    return "wms", out, {}


def _wfs(connection, gateway, fetch):
    _raw, types, _url = wfs.wfs_get_capabilities(gateway.base_url, fetch=fetch)
    out = [
        LayerEntry(
            connection_id=connection.id,
            name=t.name,
            title=t.title,
            protocol="wfs",
            kind=KIND_VECTOR,
            crs=(t.default_crs,),
            default_crs=t.default_crs,
            queryable=True,
        )
        for t in types
    ]
    return "wfs", out, {}


def _wcs(connection, gateway, fetch):
    coverages = wcs.wcs_get_capabilities(gateway.base_url, fetch=fetch)
    out = [
        LayerEntry(
            connection_id=connection.id,
            name=c.name,
            title=c.title,
            protocol="wcs",
            kind=KIND_COVERAGE,
            extra={
                "description": c.description,
                "bbox_wgs84": ",".join(str(v) for v in c.bbox_wgs84)
                if c.bbox_wgs84
                else "",
            },
        )
        for c in coverages
    ]
    return "wcs", out, {}


def _arcgis(connection, gateway, fetch):
    service = arcgis_rest.arcgis_get_service(gateway.base_url, fetch=fetch)
    crs = f"EPSG:{service.wkid}" if service.wkid else ""
    out = []
    for entry in service.queryable_layers():
        full = service.path_for(entry)
        path = full.rsplit(" › ", 1)[0] if " › " in full else ""
        out.append(
            LayerEntry(
                connection_id=connection.id,
                name=str(entry.id),
                title=entry.name.strip(),
                protocol="arcgis_rest",
                kind=KIND_VECTOR,
                path=path,
                crs=(crs,) if crs else (),
                default_crs=crs,
                queryable=service.can_query,
            )
        )
    return "arcgis_rest", out, {"max_record_count": service.max_record_count}


def _atom(connection, gateway, fetch, force_large):
    try:
        entries, _total = atom.fetch_all_pages(
            gateway.base_url, force=force_large, fetch=fetch
        )
    except atom.LargeListing as e:
        raise ServiceError(
            f"the listing is very large ({e.total} entries); ask for it explicitly"
        ) from e
    out = [
        LayerEntry(
            connection_id=connection.id,
            name=entry.id,
            title=entry.title,
            protocol="atom",
            kind=KIND_FILE,
            extra={
                "href": entry.primary_href() or "",
                "is_dir": "true" if entry.is_dir else "false",
                "summary": entry.summary,
                "updated": entry.updated,
            },
        )
        for entry in entries
    ]
    return "atom", out, {}
