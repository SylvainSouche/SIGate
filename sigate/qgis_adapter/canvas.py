"""
qgis_adapter.canvas - the map canvas as a filter input: its extent as a WKT
polygon (for a WFS filter) or a plain box (for an ArcGIS query), in the CRS
of the layer being queried.
"""

from typing import Optional, Tuple

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
)


def _canvas(canvas=None):
    if canvas is not None:
        return canvas
    from qgis.utils import iface

    return iface.mapCanvas()


def _extent_in(canvas, target_crs: QgsCoordinateReferenceSystem, project):
    source_crs = canvas.mapSettings().destinationCrs()
    if not target_crs.isValid():
        return canvas.extent(), source_crs
    transform = QgsCoordinateTransform(source_crs, target_crs, project)
    try:
        return transform.transformBoundingBox(canvas.extent()), target_crs
    except Exception:
        return canvas.extent(), source_crs


def canvas_extent_wkt(
    crs: str, qgis_axis_order: bool = False, canvas=None, project=None
) -> str:
    """The canvas extent as a WKT polygon in `crs` (e.g. "EPSG:4326").

    For a CRS whose authority order is lat,lon (EPSG:4326 and the like) the
    coordinates are swapped, because that is the order OGC servers expect in
    a filter literal; QGIS's own x,y order (qgis_axis_order=True) is what its
    native provider's expression engine wants. Projected CRSes are never
    swapped."""
    canvas = _canvas(canvas)
    project = project or QgsProject.instance()
    target = QgsCoordinateReferenceSystem(crs)
    extent, used = _extent_in(canvas, target, project)
    if used.hasAxisInverted() and not qgis_axis_order:
        extent = QgsRectangle(
            extent.yMinimum(), extent.xMinimum(), extent.yMaximum(), extent.xMaximum()
        )
    return QgsGeometry.fromRect(extent).asWkt()


def canvas_bbox_in(
    crs: str, canvas=None, project=None
) -> Optional[Tuple[float, float, float, float]]:
    """The canvas extent as (xmin, ymin, xmax, ymax) in `crs` (any authority id QGIS reads, e.g. "EPSG:3057"), x before y. None when QGIS does not know the CRS or cannot transform the extent."""
    canvas = _canvas(canvas)
    project = project or QgsProject.instance()
    target = QgsCoordinateReferenceSystem(crs)
    if not target.isValid():
        return None
    source_crs = canvas.mapSettings().destinationCrs()
    extent = canvas.extent()
    if target != source_crs:
        try:
            extent = QgsCoordinateTransform(
                source_crs, target, project
            ).transformBoundingBox(extent)
        except Exception:
            return None
    return (extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum())


def canvas_bbox(
    wkid: int, canvas=None, project=None
) -> Optional[Tuple[float, float, float, float]]:
    """The canvas extent as (xmin, ymin, xmax, ymax) in EPSG:`wkid`. ArcGIS
    envelopes are plain x,y: no axis swap, unlike an OGC filter."""
    canvas = _canvas(canvas)
    project = project or QgsProject.instance()
    target = QgsCoordinateReferenceSystem(f"EPSG:{wkid}")
    source_crs = canvas.mapSettings().destinationCrs()
    extent = canvas.extent()
    if target.isValid() and target != source_crs:
        extent = QgsCoordinateTransform(
            source_crs, target, project
        ).transformBoundingBox(extent)
    return (extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum())
