"""Tests for sigate.qgis_adapter: the API's answers turned into QGIS objects.
Offline: layers come from a local GeoJSON file, fetches from file:// URLs."""

import json

import pytest

from sigate.api import LayerSource


@pytest.fixture
def geojson(tmp_path):
    path = tmp_path / "pts.geojson"
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"n": 1},
                        "geometry": {"type": "Point", "coordinates": [6.0, 45.0]},
                    }
                ],
            }
        )
    )
    return path


def test_add_to_project_places_the_layer_in_its_group(qgis_app, geojson):
    from qgis.core import QgsProject

    from sigate.qgis_adapter import add_to_project

    project = QgsProject()
    source = LayerSource(str(geojson), "Points", "ogr", "vector", ("Agency", "Demo"))
    layer = add_to_project(source, project)
    assert layer.isValid() and project.mapLayers()
    root = project.layerTreeRoot()
    group = root.findGroup("Agency").findGroup("Demo")
    assert [n.name() for n in group.children()] == ["Points"]
    # a second layer reuses the same groups
    add_to_project(source, project, name="Again")
    assert [
        n.name() for n in root.findGroup("Agency").findGroup("Demo").children()
    ] == [
        "Again",
        "Points",
    ]


def test_group_can_be_left_out_or_overridden(qgis_app, geojson):
    from sigate.qgis_adapter import add_to_project
    from qgis.core import QgsProject

    project = QgsProject()
    source = LayerSource(str(geojson), "P", "ogr", "vector", ("Agency",))
    add_to_project(source, project, group=())
    assert [n.name() for n in project.layerTreeRoot().children()] == ["P"]
    add_to_project(source, project, group=("Mine",))
    assert project.layerTreeRoot().findGroup("Mine") is not None
    assert project.layerTreeRoot().findGroup("Agency") is None


def test_an_unopenable_layer_raises(qgis_app, tmp_path):
    from sigate.qgis_adapter import LayerNotValid, make_layer

    with pytest.raises(LayerNotValid):
        make_layer(LayerSource(str(tmp_path / "nope.geojson"), "x", "ogr", "vector"))
    with pytest.raises(LayerNotValid):
        make_layer(LayerSource(str(tmp_path / "nope.tif"), "x", "gdal", "raster"))


def test_qgis_fetch_reads_a_url_and_reports_failures(qgis_app, tmp_path):
    from sigate.qgis_adapter import qgis_fetch

    f = tmp_path / "a.txt"
    f.write_bytes(b"hello")
    assert qgis_fetch(f.as_uri()) == b"hello"
    with pytest.raises(OSError):
        qgis_fetch((tmp_path / "missing.txt").as_uri())


def test_make_api_uses_the_given_folder_and_network(qgis_app, tmp_path):
    from sigate.qgis_adapter import make_api

    api = make_api(tmp_path, use_qgis_network=True)
    assert api.data_dir == tmp_path
    assert api._fetch_factory is not None
    assert make_api(tmp_path)._fetch_factory is None


def test_canvas_helpers_follow_the_axis_conventions(qgis_app):
    from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle

    from sigate.qgis_adapter import canvas_bbox, canvas_extent_wkt

    class Settings:
        def destinationCrs(self):
            return QgsCoordinateReferenceSystem("EPSG:4326")

    class Canvas:
        def mapSettings(self):
            return Settings()

        def extent(self):
            return QgsRectangle(5.0, 44.0, 6.0, 45.0)  # x=lon, y=lat

    project = QgsProject()
    swapped = canvas_extent_wkt("EPSG:4326", False, Canvas(), project)
    plain = canvas_extent_wkt("EPSG:4326", True, Canvas(), project)
    assert swapped != plain
    assert plain.replace("  ", " ").startswith("Polygon ((5 44")
    assert swapped.replace("  ", " ").startswith("Polygon ((44 5")
    assert canvas_bbox(4326, Canvas(), project) == (5.0, 44.0, 6.0, 45.0)
