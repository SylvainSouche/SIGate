"""
api.export - getting the features of a layer out to a file: GeoJSON (with
geometry) or CSV (attributes), by walking the layer page by page. For a
script or another tool that wants the data, not a layer in QGIS.

# @impl 0f87-6af0-cebb-e0c5
"""

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional

from ..gateways import arcgis_rest, wfs
from ..sources.store import GatewayConfig
from .errors import ProtocolNotSupported, ServiceError, SigateError
from .features import DEFAULT_PAGE_SIZE, all_rows
from .models import Connection, LayerEntry

FORMATS = ("geojson", "csv")


@dataclass(frozen=True)
class ExportResult:
    """What export wrote: the file path, the format, how many features, and whether the walk was cut short by max_pages with more left on the server."""

    path: str
    format: str
    count: int  # features written
    truncated: bool = False  # stopped at max_pages with more left on the server

    def to_dict(self):
        """A JSON-ready dict."""
        return asdict(self)


def _wrap(connection: Connection, error: Exception) -> SigateError:
    if isinstance(error, SigateError):
        return error
    return ServiceError(f"{connection.base_url}: {error}")


def _geojson_pages(connection, gateway, layer, fetch, filter, page_size, bbox):
    """Yields (features, more, crs_member) per page."""
    start = 0
    while True:
        if connection.protocol == "wfs":
            payload = wfs.wfs_get_features_geojson(
                gateway.base_url,
                layer.name,
                count=page_size,
                start_index=start,
                bbox=bbox,
                cql_filter=filter or None,
                srsname=layer.default_crs or None,
                fetch=fetch,
            )
            features = payload["features"]
            more = len(features) == page_size
            crs = payload.get("crs")
        else:
            features, more = arcgis_rest.arcgis_query_geojson(
                gateway.base_url,
                int(layer.name),
                where=filter or "1=1",
                offset=start,
                count=page_size,
                fetch=fetch,
            )
            crs = None
        yield features, more, crs
        if not more or not features:
            return
        start += len(features)


def export_features(
    connection: Connection,
    gateway: GatewayConfig,
    layer: LayerEntry,
    fetch: Optional[Callable],
    dest,
    fmt: str = "geojson",
    filter: Optional[str] = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    max_pages: Optional[int] = None,
    progress: Optional[Callable[[int], None]] = None,
    bbox=None,
) -> ExportResult:
    """Writes the layer's features to `dest`. `filter` is CQL for WFS and a
    SQL where clause for ArcGIS; `bbox` limits a WFS export to an area. The
    file is written in one go at the end (a partial file is never left
    behind by a failed fetch)."""
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {FORMATS}")
    if connection.protocol not in ("wfs", "arcgis_rest"):
        raise ProtocolNotSupported(
            f"features cannot be exported from {connection.protocol!r} connections"
        )
    dest = Path(dest)
    try:
        if fmt == "csv":
            fieldnames, rows = all_rows(
                connection,
                gateway,
                layer,
                fetch,
                filter,
                page_size,
                max_pages,
                progress,
            )
            tmp = dest.with_name(dest.name + ".part")
            with open(tmp, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f, fieldnames=list(fieldnames), extrasaction="ignore"
                )
                writer.writeheader()
                writer.writerows(rows)
            tmp.replace(dest)
            return ExportResult(str(dest), fmt, len(rows))

        features, crs, pages, more = [], None, 0, False
        for page, more, page_crs in _geojson_pages(
            connection, gateway, layer, fetch, filter, page_size, bbox
        ):
            features.extend(page)
            crs = crs or page_crs
            pages += 1
            if progress:
                progress(len(features))
            if max_pages and pages >= max_pages:
                break
        else:
            more = False
        collection = {"type": "FeatureCollection", "features": features}
        if crs:
            collection["crs"] = crs
        tmp = dest.with_name(dest.name + ".part")
        tmp.write_text(json.dumps(collection, ensure_ascii=False), encoding="utf-8")
        tmp.replace(dest)
        return ExportResult(str(dest), fmt, len(features), truncated=bool(more))
    except Exception as e:
        raise _wrap(connection, e) from e
