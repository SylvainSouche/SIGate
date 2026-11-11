"""The WCS tab (sigate.ui.wcs_widget): lists a service's coverages, shows the
size of the cut before downloading, downloads a GeoTIFF and adds it. Runs in a
headless QGIS with a fake WCS service; the widget's requests run synchronously
(see conftest)."""

import pytest

from sigate.tests.test_wcs import NAME, RASTER, Server

VIEW = (10000.0, 20000.0, 30000.0, 40000.0)  # the "map view", in the coverage's CRS


@pytest.fixture
def make_widget(qgis_app):
    from qgis.PyQt.QtCore import Qt

    from sigate.ui.wcs_widget import WcsSourceSelectWidget

    made = []

    def build(server=None, view=VIEW):
        server = server or Server()
        widget = WcsSourceSelectWidget(
            None,
            Qt.WindowType(0),
            fetch=server,
            canvas_bbox_provider=lambda crs: view,
        )
        made.append(widget)
        return widget, server

    return build


def _select(widget, name=NAME):
    row = next(
        i
        for i in range(widget.list_widget.count())
        if name in widget.list_widget.item(i).data(0x0100).name
    )
    widget.list_widget.setCurrentRow(row)


def test_the_tab_lists_the_coverages_of_the_selected_connection(make_widget):
    widget, _ = make_widget()
    assert widget.connection_manager.current_connection_id() == "lmi_is:wcs:0"
    labels = [
        widget.list_widget.item(i).text() for i in range(widget.list_widget.count())
    ]
    assert labels == ["ws:density - Air density", "ws:cover - Land cover"]
    assert "2 coverage" in widget.status_label.text()


def test_the_filter_narrows_the_list(make_widget):
    widget, _ = make_widget()
    widget.layer_filter_edit.setText("cover")
    assert widget.list_widget.count() == 1
    widget.layer_filter_edit.setText("")
    assert widget.list_widget.count() == 2


def test_selecting_a_coverage_shows_its_facts_and_the_cut(make_widget):
    widget, server = make_widget()
    _select(widget)
    assert widget.detail.native_crs == "EPSG:3057"
    text = widget.info_label.text()
    assert "Air density, 50 m" in text and "EPSG:3057" in text and "1,000 x 800" in text
    assert [
        widget.format_combo.itemText(i) for i in range(widget.format_combo.count())
    ] == [
        "GIF",
        "GeoTIFF",
        "PNG",
    ]
    assert widget.format_combo.currentText() == "GeoTIFF"
    assert widget.pixel_size_spin.value() == 100.0
    # 20 km x 20 km at 100 m = 200 x 200 pixels, worked out before any download
    assert (widget._cut.width, widget._cut.height) == (200, 200)
    assert "200 x 200" in widget.cut_label.text()
    assert widget.download_button.isEnabled()
    assert not any("getcoverage" in u.lower() for u in server.urls)


def test_the_whole_coverage_and_the_pixel_size_change_the_cut(make_widget):
    widget, _ = make_widget()
    _select(widget)
    widget.area_whole_radio.setChecked(True)
    assert (widget._cut.width, widget._cut.height) == (1000, 800)
    widget.pixel_size_spin.setValue(1000.0)
    assert (widget._cut.width, widget._cut.height) == (100, 80)


def test_a_cut_that_is_too_large_cannot_be_started(make_widget):
    widget, _ = make_widget(view=(0.0, 0.0, 100000.0, 80000.0))
    _select(widget)
    widget.pixel_size_spin.setValue(0.001)
    assert widget._cut is None and not widget.download_button.isEnabled()
    assert "max_pixels" in widget.cut_label.text()


def test_a_view_outside_the_coverage_cannot_be_started(make_widget):
    widget, _ = make_widget(view=(500000.0, 500000.0, 600000.0, 600000.0))
    _select(widget)
    assert widget._cut is None and not widget.download_button.isEnabled()
    assert "outside the coverage" in widget.cut_label.text()


def test_a_view_that_cannot_be_transformed_is_said_so(make_widget):
    widget, _ = make_widget(view=None)
    _select(widget)
    assert widget._cut is None and "cannot be expressed" in widget.cut_label.text()
    widget.area_whole_radio.setChecked(True)
    assert widget._cut is not None


def test_download_writes_the_file_and_adds_it_to_the_map(make_widget, tmp_path):
    widget, server = make_widget()
    _select(widget)
    added = []
    widget.addRasterLayer.connect(lambda *a: added.append(a))
    target = tmp_path / "air.tif"
    widget._on_download_clicked(out_path=str(target))
    assert target.read_bytes() == RASTER
    request = server.urls[-1]
    assert "WIDTH=200" in request and "HEIGHT=200" in request
    assert "BBOX=10000.0%2C20000.0%2C30000.0%2C40000.0" in request
    assert str(target) in widget.status_label.text()
    assert added == [(str(target), "air", "gdal")]


def test_download_without_adding(make_widget, tmp_path):
    widget, _ = make_widget()
    _select(widget)
    widget.add_downloaded_check.setChecked(False)
    added = []
    widget.addRasterLayer.connect(lambda *a: added.append(a))
    widget._on_download_clicked(out_path=str(tmp_path / "x"))  # .tif is appended
    assert (tmp_path / "x.tif").exists() and added == []


def test_a_failed_download_is_reported_and_leaves_no_file(make_widget, tmp_path):
    from sigate.tests.test_wcs import EXCEPTION

    widget, _ = make_widget(Server(coverage_reply=EXCEPTION))
    _select(widget)
    widget._on_download_clicked(out_path=str(tmp_path / "x.tif"))
    assert "Download failed" in widget.status_label.text()
    assert list(tmp_path.iterdir()) == []
    assert widget.download_button.isEnabled()


def test_add_to_map_hands_qgis_the_wcs_connection_string(make_widget):
    widget, _ = make_widget()
    _select(widget)
    added = []
    widget.addRasterLayer.connect(lambda *a: added.append(a))
    widget._on_add_clicked()
    uri, name, provider = added[0]
    assert provider == "wcs" and name == "Air density"
    assert f"identifier='{NAME}'" in uri and "url='https://gis.lmi.is/" in uri


def test_a_service_that_does_not_answer_is_reported(make_widget):
    def down(url):
        raise OSError("connection refused")

    from qgis.PyQt.QtCore import Qt

    from sigate.ui.wcs_widget import WcsSourceSelectWidget

    widget = WcsSourceSelectWidget(None, Qt.WindowType(0), fetch=down)
    assert "Could not load the coverages" in widget.status_label.text()
    assert widget.list_widget.count() == 0


def test_the_provider_is_registered_with_the_plugin(qgis_app):
    from sigate.ui.wcs_provider import PROVIDER_KEY, WcsSourceSelectProvider

    provider = WcsSourceSelectProvider()
    assert provider.providerKey() == PROVIDER_KEY == "sigate_wcs"
    assert provider.text() == "SIGate WCS"
    assert (
        "WcsSourceSelectProvider"
        in open(
            __import__("sigate.plugin", fromlist=["x"]).__file__, encoding="utf8"
        ).read()
    )


def test_the_canvas_extent_is_read_in_the_coverage_crs(qgis_app):
    from qgis.core import QgsCoordinateReferenceSystem, QgsRectangle

    from sigate.qgis_adapter import canvas_bbox_in

    class Settings:
        def destinationCrs(self):
            return QgsCoordinateReferenceSystem("EPSG:3857")

    class Canvas:
        def mapSettings(self):
            return Settings()

        def extent(self):
            return QgsRectangle(-2000000, 9000000, -1500000, 9500000)

    box = canvas_bbox_in("EPSG:3057", canvas=Canvas())
    assert box is not None and box[0] < box[2] and box[1] < box[3]
    assert canvas_bbox_in("EPSG:3857", canvas=Canvas()) == (
        -2000000.0,
        9000000.0,
        -1500000.0,
        9500000.0,
    )
    assert canvas_bbox_in("not a crs", canvas=Canvas()) is None
