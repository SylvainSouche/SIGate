"""
api.features - querying the features of a vector layer (WFS and ArcGIS REST)
page by page, the way the interface does, without any Qt.

# @impl 0f87-6af0-cebb-e0c5
"""

from dataclasses import asdict, dataclass
from typing import Callable, Dict, List, Optional, Tuple

from ..gateways import arcgis_rest, wfs
from ..sources.store import GatewayConfig
from .errors import ProtocolNotSupported, ServiceError, SigateError
from .models import Connection, LayerEntry

DEFAULT_PAGE_SIZE = 200


@dataclass(frozen=True)
class FeaturePage:
    """One page of attribute rows (geometry stays on the server side, as in
    the widgets: the rows describe the features)."""

    layer: str
    fieldnames: Tuple[str, ...]
    rows: Tuple[Dict[str, str], ...]
    start_index: int
    page_size: int
    format: str
    has_more: bool
    filter: str = ""
    total: Optional[int] = None  # the server's count, when it gives one

    def to_dict(self) -> Dict:
        """A JSON-ready dict of the page."""
        return asdict(self)


def _wrap(connection: Connection, error: Exception) -> SigateError:
    if isinstance(error, SigateError):
        return error
    return ServiceError(f"{connection.base_url}: {error}")


def query_page(
    connection: Connection,
    gateway: GatewayConfig,
    layer: LayerEntry,
    fetch: Optional[Callable],
    filter: Optional[str] = None,
    start_index: int = 0,
    page_size: int = DEFAULT_PAGE_SIZE,
    bbox: Optional[Tuple[float, float, float, float]] = None,
    bbox_wkid: Optional[int] = None,
    detail=None,
) -> FeaturePage:
    """One page. `bbox` (xmin, ymin, xmax, ymax in `bbox_wkid`) limits an
    ArcGIS query to an area; `detail` is the layer's ArcGisLayerDetail when
    the caller already has it (saves a request per page)."""
    total = None
    try:
        if connection.protocol == "wfs":
            _raw, fieldnames, rows, fmt, _url = wfs.wfs_get_features(
                gateway.base_url,
                layer.name,
                count=page_size,
                start_index=start_index,
                cql_filter=filter or None,
                srsname=layer.default_crs or None,
                fetch=fetch,
            )
            # a full page means there may be more; WFS CSV declares no total
            more = len(rows) == page_size
        elif connection.protocol == "arcgis_rest":
            detail = detail or arcgis_rest.arcgis_get_layer(
                gateway.base_url, int(layer.name), fetch=fetch
            )
            fieldnames, rows, more = arcgis_rest.arcgis_query_rows(
                gateway.base_url,
                int(layer.name),
                detail.fields,
                where=filter or "1=1",
                bbox=bbox,
                bbox_wkid=bbox_wkid,
                offset=start_index,
                count=page_size,
                fetch=fetch,
            )
            fmt = "json"
            if start_index == 0:
                try:
                    total = arcgis_rest.arcgis_count(
                        gateway.base_url,
                        int(layer.name),
                        where=filter or "1=1",
                        bbox=bbox,
                        bbox_wkid=bbox_wkid,
                        fetch=fetch,
                    )
                except Exception:
                    total = None  # the count is a nicety
        else:
            raise ProtocolNotSupported(
                f"features cannot be queried on {connection.protocol!r} connections"
            )
    except Exception as e:
        raise _wrap(connection, e) from e
    return FeaturePage(
        layer=layer.name,
        fieldnames=tuple(fieldnames),
        rows=tuple(rows),
        start_index=start_index,
        page_size=page_size,
        format=fmt,
        has_more=bool(more),
        filter=filter or "",
        total=total,
    )


def count_features(
    connection: Connection,
    gateway: GatewayConfig,
    layer: LayerEntry,
    fetch: Optional[Callable],
    filter: Optional[str] = None,
) -> Optional[int]:
    """The number of features, or None when the server cannot say (a WFS
    count ignores a CQL filter, so None is returned when one is given)."""
    try:
        if connection.protocol == "wfs":
            if filter:
                return None
            return wfs.wfs_get_hits(gateway.base_url, layer.name, fetch=fetch)
        if connection.protocol == "arcgis_rest":
            return arcgis_rest.arcgis_count(
                gateway.base_url, int(layer.name), where=filter or "1=1", fetch=fetch
            )
    except Exception as e:
        raise _wrap(connection, e) from e
    raise ProtocolNotSupported(
        f"features cannot be counted on {connection.protocol!r} connections"
    )


def all_rows(
    connection: Connection,
    gateway: GatewayConfig,
    layer: LayerEntry,
    fetch: Optional[Callable],
    filter: Optional[str] = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    max_pages: Optional[int] = None,
    progress: Optional[Callable[[int], None]] = None,
) -> Tuple[Tuple[str, ...], List[Dict[str, str]]]:
    """Every row of a layer, page by page. For WFS the walk is driven by the
    server's own count when it gives one, so a server that caps a page below
    the size asked cannot truncate the result silently."""
    if connection.protocol == "wfs" and not filter:
        try:
            try:
                total = wfs.wfs_get_hits(gateway.base_url, layer.name, fetch=fetch)
            except Exception:
                total = None  # a server without the hits request: walk until a page is empty
            rows, fieldnames, _fmt = wfs.wfs_fetch_all_pages(
                gateway.base_url,
                layer.name,
                page_size=page_size,
                expected_total=total,
                max_pages=max_pages,
                fetch=fetch,
            )
        except Exception as e:
            raise _wrap(connection, e) from e
        return tuple(fieldnames), rows
    names: Tuple[str, ...] = ()
    rows: List[Dict[str, str]] = []
    start, pages = 0, 0
    while True:
        page = query_page(connection, gateway, layer, fetch, filter, start, page_size)
        names = names or page.fieldnames
        rows.extend(page.rows)
        pages += 1
        if progress:
            progress(len(rows))
        if not page.has_more or not page.rows or (max_pages and pages >= max_pages):
            break
        start += len(page.rows)
    return names, rows
