"""
qgis_adapter.layers - turns what the API returns (a LayerSource) into a
layer of the QGIS project. This is the call a third-party plugin makes:

    from sigate.api import SigateApi
    from sigate.qgis_adapter import add_to_project

    session = SigateApi().connect("ign_fr:wfs:0")
    source = session.layer_source(session.layer("BDTOPO_V3:batiment"))
    add_to_project(source)
"""

from typing import Optional, Sequence

from qgis.core import QgsMapLayer, QgsProject, QgsRasterLayer, QgsVectorLayer

from ..api.errors import SigateError
from ..api.models import LayerSource
from .groups import ensure_group


class LayerNotValid(SigateError):
    """QGIS could not open the layer the connection string describes."""


def make_layer(source: LayerSource) -> QgsMapLayer:
    """The QGIS layer for a LayerSource; raises LayerNotValid if QGIS
    cannot open it. Nothing is added to a project."""
    if source.kind == "raster":
        layer = QgsRasterLayer(source.uri, source.name, source.provider)
    else:
        layer = QgsVectorLayer(source.uri, source.name, source.provider)
    if not layer.isValid():
        raise LayerNotValid(
            f"QGIS could not open {source.name!r} with the {source.provider!r} "
            f"provider: {layer.error().summary() if hasattr(layer, 'error') else ''}"
        )
    return layer


def add_to_project(
    source: LayerSource,
    project: Optional[QgsProject] = None,
    group: Optional[Sequence[str]] = None,
    name: Optional[str] = None,
) -> QgsMapLayer:
    """Adds the layer to the project and returns it. `group` is the layer
    tree path to put it in (default: the source's own, the connection's
    name); pass () to leave it at the top level."""
    project = project or QgsProject.instance()
    if name:
        source = LayerSource(
            source.uri, name, source.provider, source.kind, source.group
        )
    layer = make_layer(source)
    path = [g for g in (source.group if group is None else group) if g]
    if not path:
        project.addMapLayer(layer)
        return layer
    project.addMapLayer(layer, False)
    ensure_group(project.layerTreeRoot(), path).insertLayer(0, layer)
    return layer
