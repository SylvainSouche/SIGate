"""
ui.wcs_widget - content of SIGate's WCS Data Source Manager tab: pick a
connection, filter the coverages the service offers (rasters whose pixels are
data, such as elevation or wind), see what one says about itself, and either
download a piece of it as a GeoTIFF (the area of the map view or the whole
coverage, at a pixel size you choose) or add it to the map through QGIS's own
WCS provider.

A view over sigate.api: every request to a service runs in the background
(sigate.qgis_adapter.BackgroundRunner), so the window stays usable while a
service answers; a newer choice supersedes an older one. The size of the
cut is worked out by the API (Session.coverage_cut) and shown before anything
is downloaded; a cut above the API's pixel limit cannot be started.
"""

from pathlib import Path
from typing import Optional

from qgis.gui import QgsAbstractDataSourceWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from sigate.api import InvalidRequest, SigateError
from sigate.api.coverage import plan_cut
from sigate.api.layers import default_fetch_for
from sigate.api.uris import WCS_PROVIDER_KEY
from sigate.controllers import human_size
from sigate.qgis_adapter import (
    BackgroundRunner,
    canvas_bbox_in,
    make_api,
    shared_api,
)
from . import settings as sigate_settings
from .connection_manager import ConnectionManager
from .layer_groups import emit_in_scope, group_scope

GATEWAY_TYPE = "wcs"


def _log_exception(context: str, exception: Exception) -> None:
    """Logs the real exception to QGIS's Log Messages panel under "SIGate"."""
    from qgis.core import Qgis, QgsMessageLog

    QgsMessageLog.logMessage(
        f"{context}: {exception!r}", "SIGate", Qgis.MessageLevel.Warning
    )


class WcsSourceSelectWidget(QgsAbstractDataSourceWidget):
    def __init__(
        self,
        parent=None,
        fl=Qt.WindowType(0),
        widget_mode=None,
        fetch=None,
        canvas_bbox_provider=None,
    ) -> None:
        # None -> QGIS's own default; see WfsSourceSelectWidget.__init__.
        if widget_mode is None:
            super().__init__(parent, fl)
        else:
            super().__init__(parent, fl, widget_mode)
        self.fetch = fetch
        # Injectable like `fetch`: (crs) -> (xmin, ymin, xmax, ymax) or None;
        # production reads the map canvas.
        self.canvas_bbox_provider = canvas_bbox_provider or canvas_bbox_in
        self.layers = []
        self.detail = None  # the CoverageDetail of the selected coverage
        self._cut = None  # the CoverageCut now shown, or None
        self._bg = BackgroundRunner(self)
        self._build_ui()
        self._load_initial_connection()

    # ------------------------------------------------------------ plumbing

    def _transport_for(self, gateway):
        """The injected `fetch` (read at call time), else the API's default
        for the gateway."""
        if self.fetch is not None:
            return self.fetch
        return default_fetch_for(gateway)

    def _api(self):
        """The cached API the tabs share, unless a test injected its own
        transport: then a private one (no cache)."""
        if self.fetch is None:
            return shared_api()
        return make_api(
            data_dir=self.connection_manager.data_dir_provider(),
            fetch_factory=self._transport_for,
            cache_ttl=0,
        )

    @property
    def api(self):
        return self._api()

    def _prefetch_country(self, country) -> None:
        if self.fetch is not None or not country:
            return
        api = shared_api()
        if api.prefetch_enabled:
            api.prefetch(country=country)

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        source_row = QHBoxLayout()
        source_row.addWidget(QLabel(self.tr("Connection:")))
        self.connection_manager = ConnectionManager(
            GATEWAY_TYPE,
            data_dir_provider=sigate_settings.get_sigate_data_dir,
            parent=self,
        )
        self.connection_manager.connectionChanged.connect(self._on_connection_changed)
        self.connection_manager.countryChanged.connect(self._prefetch_country)
        source_row.addWidget(self.connection_manager)
        layout.addLayout(source_row)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel(self.tr("Filter coverages:")))
        self.layer_filter_edit = QLineEdit(self)
        self.layer_filter_edit.textChanged.connect(self._apply_layer_filter)
        filter_row.addWidget(self.layer_filter_edit)
        layout.addLayout(filter_row)

        self.list_widget = QListWidget(self)
        self.list_widget.currentItemChanged.connect(self._on_coverage_changed)
        layout.addWidget(self.list_widget)

        self.info_label = QLabel(self)
        self.info_label.setWordWrap(True)
        self.info_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self.info_label)

        form = QFormLayout()
        area_row = QHBoxLayout()
        self.area_view_radio = QRadioButton(self.tr("Map view"), self)
        self.area_whole_radio = QRadioButton(self.tr("Whole coverage"), self)
        self.area_view_radio.setChecked(True)
        for radio in (self.area_view_radio, self.area_whole_radio):
            radio.toggled.connect(self._update_cut)
            area_row.addWidget(radio)
        form.addRow(self.tr("Area:"), area_row)

        self.pixel_size_spin = QDoubleSpinBox(self)
        self.pixel_size_spin.setDecimals(6)
        self.pixel_size_spin.setRange(0.000001, 1_000_000.0)
        self.pixel_size_spin.setValue(1.0)
        self.pixel_size_spin.valueChanged.connect(self._update_cut)
        self.pixel_size_label = QLabel(self)
        pixel_row = QHBoxLayout()
        pixel_row.addWidget(self.pixel_size_spin)
        pixel_row.addWidget(self.pixel_size_label)
        form.addRow(self.tr("Pixel size:"), pixel_row)

        self.format_combo = QComboBox(self)
        form.addRow(self.tr("Format:"), self.format_combo)
        layout.addLayout(form)

        self.cut_label = QLabel(self)
        self.cut_label.setWordWrap(True)
        layout.addWidget(self.cut_label)

        self.add_downloaded_check = QCheckBox(
            self.tr("Add the downloaded file to the map"), self
        )
        self.add_downloaded_check.setChecked(True)
        layout.addWidget(self.add_downloaded_check)

        self.download_button = QPushButton(self.tr("Download GeoTIFF..."), self)
        self.download_button.clicked.connect(self._on_download_clicked)
        layout.addWidget(self.download_button)

        self.add_button = QPushButton(self.tr("Add to map (live WCS)"), self)
        self.add_button.setToolTip(
            self.tr("QGIS's own WCS provider reads the coverage as you pan and zoom")
        )
        self.add_button.clicked.connect(self._on_add_clicked)
        layout.addWidget(self.add_button)

        self.status_label = QLabel(self)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self._set_enabled(False)

    def _set_enabled(self, has_detail: bool) -> None:
        for widget in (
            self.area_view_radio,
            self.area_whole_radio,
            self.pixel_size_spin,
            self.format_combo,
            self.add_downloaded_check,
        ):
            widget.setEnabled(has_detail)
        self.download_button.setEnabled(False)
        self.add_button.setEnabled(self.list_widget.currentItem() is not None)

    def _load_initial_connection(self) -> None:
        self._prefetch_country(self.connection_manager.current_country())
        self._on_connection_changed(self.connection_manager.current_connection())

    # --------------------------------------------------------- connection

    def _cancel_pending(self) -> None:
        self._bg.cancel("describe")
        self._bg.cancel("download")

    def _on_connection_changed(self, source) -> None:
        """Lists the selected service's coverages in the background."""
        self.layer_filter_edit.setText("")
        self.layers = []
        self._clear_detail()
        self._apply_layer_filter()
        self._cancel_pending()
        connection_id = self.connection_manager.current_connection_id()
        if source is None or connection_id is None:
            self._bg.cancel("connection")
            return
        self.status_label.setText(self.tr("Loading coverages..."))
        api = self._api()

        def work():
            session = api.session(connection_id)
            return session.layers()

        def done(layers):
            self.layers = list(layers)
            self._apply_layer_filter()
            self.status_label.setText(
                self.tr("{} coverage(s) found").format(len(self.layers))
            )

        def failed(e):
            _log_exception(f"Could not list the coverages of {connection_id!r}", e)
            self.status_label.setText(
                self.tr("Could not load the coverages: {}").format(e)
            )

        self._bg.run("connection", work, done, failed)

    def _apply_layer_filter(self) -> None:
        words = self.layer_filter_edit.text().strip().lower().split()
        self.list_widget.clear()
        for layer in self.layers:
            label = layer.label.lower()
            if all(w in label for w in words):
                item = QListWidgetItem(layer.label)
                item.setData(Qt.ItemDataRole.UserRole, layer)
                self.list_widget.addItem(item)

    def _current_layer(self):
        item = self.list_widget.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    # ----------------------------------------------------------- coverage

    def _clear_detail(self) -> None:
        self.detail = None
        self._cut = None
        self.info_label.setText("")
        self.cut_label.setText("")
        self.format_combo.clear()
        self.pixel_size_label.setText("")
        self._set_enabled(False)

    def _on_coverage_changed(self, current=None, previous=None) -> None:
        """Reads the selected coverage's description in the background."""
        self._bg.cancel("describe")
        self._clear_detail()
        layer = self._current_layer()
        if layer is None:
            return
        self.add_button.setEnabled(True)
        connection_id = self.connection_manager.current_connection_id()
        api = self._api()
        self.status_label.setText(self.tr("Reading the coverage..."))

        def work():
            return api.session(connection_id).describe_coverage(layer.name)

        def done(detail):
            self._show_detail(detail)

        def failed(e):
            _log_exception(f"Could not describe {layer.name!r}", e)
            self.status_label.setText(
                self.tr("Could not read the coverage: {}").format(e)
            )

        self._bg.run("describe", work, done, failed)

    def _show_detail(self, detail) -> None:
        self.detail = detail
        lines = [f"<b>{detail.title}</b>"]
        if detail.description:
            lines.append(detail.description)
        facts = [self.tr("CRS: {}").format(detail.native_crs or "?")]
        if detail.width and detail.height:
            facts.append(
                self.tr("{} x {} pixels").format(
                    f"{detail.width:,}", f"{detail.height:,}"
                )
            )
        if detail.resolution:
            facts.append(
                self.tr("pixel {} x {}").format(
                    f"{detail.resolution[0]:g}", f"{detail.resolution[1]:g}"
                )
            )
        if detail.bands:
            facts.append(self.tr("band(s): {}").format(", ".join(detail.bands)))
        lines.append(" - ".join(facts))
        self.info_label.setText("<br>".join(lines))
        self.format_combo.clear()
        self.format_combo.addItems(list(detail.formats))
        preferred = next(
            (
                i
                for i, f in enumerate(detail.formats)
                if f.lower() in ("geotiff", "image/tiff")
            ),
            0,
        )
        self.format_combo.setCurrentIndex(preferred)
        self.pixel_size_label.setText(
            self.tr("(units of {})").format(detail.native_crs or "the CRS")
        )
        if detail.resolution:
            self.pixel_size_spin.blockSignals(True)
            self.pixel_size_spin.setValue(max(detail.resolution))
            self.pixel_size_spin.blockSignals(False)
        self._set_enabled(True)
        self.status_label.setText("")
        self._update_cut()

    # ---------------------------------------------------------------- cut

    def _requested_bbox(self):
        """The area to ask for: the map view in the coverage's CRS, or None
        for the whole coverage. Returns (ok, bbox)."""
        if self.area_whole_radio.isChecked():
            return True, None
        bbox = self.canvas_bbox_provider(self.detail.native_crs)
        return bbox is not None, bbox

    def _update_cut(self, *args) -> None:
        """Works out and shows what a download would ask for; the Download
        button is enabled only when that is a valid request."""
        self._cut = None
        self.download_button.setEnabled(False)
        if self.detail is None:
            return
        ok, bbox = self._requested_bbox()
        if not ok:
            self.cut_label.setText(
                self.tr("The map view cannot be expressed in {}.").format(
                    self.detail.native_crs
                )
            )
            return
        try:
            # pure arithmetic on the description already read: no request
            cut = plan_cut(
                self.detail,
                bbox=bbox,
                resolution=self.pixel_size_spin.value(),
                fmt=self.format_combo.currentText() or None,
            )
        except SigateError as e:  # outside the coverage, too many pixels...
            self.cut_label.setText(str(e))
            return
        self._cut = cut
        self.cut_label.setText(
            self.tr("{} x {} pixels, about {} uncompressed").format(
                f"{cut.width:,}", f"{cut.height:,}", human_size(cut.pixels)
            )
        )
        self.download_button.setEnabled(True)

    # ------------------------------------------------------------ actions

    def _suggested_filename(self) -> str:
        name = (self.detail.name if self.detail else "coverage").split(":")[-1]
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
        return f"{safe}.tif"

    def _on_download_clicked(self, *args, out_path: Optional[str] = None) -> None:
        """Downloads the cut shown, in the background, and (if ticked) adds
        the file to the map."""
        if self.detail is None or self._cut is None:
            return
        if out_path is None:
            out_path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Download GeoTIFF"),
                self._suggested_filename(),
                self.tr("GeoTIFF (*.tif)"),
            )
        if not out_path:
            return
        if not out_path.lower().endswith(".tif"):
            out_path += ".tif"
        cut = self._cut
        connection_id = self.connection_manager.current_connection_id()
        api = self._api()
        name = self.detail.name
        title = self.detail.title
        group = self._group_name()
        add_it = self.add_downloaded_check.isChecked()
        self.download_button.setEnabled(False)
        self.status_label.setText(self.tr("Downloading..."))

        def work():
            return api.session(connection_id).download_coverage(
                name,
                out_path,
                bbox=cut.bbox,
                crs=cut.crs,
                size=(cut.width, cut.height),
                format=cut.format,
            )

        def done(result):
            self.status_label.setText(
                self.tr("Saved {} ({} x {} pixels, {})").format(
                    result.path,
                    f"{result.width:,}",
                    f"{result.height:,}",
                    human_size(result.size_bytes, 1),
                )
            )
            self.download_button.setEnabled(self._cut is not None)
            if add_it:
                with group_scope(group):
                    emit_in_scope(
                        lambda: self.addRasterLayer.emit(
                            result.path, Path(result.path).stem or title, "gdal"
                        )
                    )

        def failed(e):
            _log_exception(f"Could not download {name!r}", e)
            self.download_button.setEnabled(self._cut is not None)
            self.status_label.setText(self.tr("Download failed: {}").format(e))
            if isinstance(e, InvalidRequest):
                QMessageBox.warning(self, self.tr("Download failed"), str(e))

        self._bg.run("download", work, done, failed)

    def _group_name(self) -> str:
        source = self.connection_manager.current_connection()
        return source.display_name if source is not None else "SIGate"

    def _on_add_clicked(self) -> None:
        """Adds the coverage through QGIS's own WCS provider. The string is
        built by the API; whether this QGIS opens it is QGIS's answer, shown
        in its own message bar."""
        layer = self._current_layer()
        if layer is None:
            return
        connection_id = self.connection_manager.current_connection_id()
        api = self._api()
        group = self._group_name()

        def work():
            return api.session(connection_id).layer_source(layer)

        def done(source):
            with group_scope(group):
                emit_in_scope(
                    lambda: self.addRasterLayer.emit(
                        source.uri, source.name, WCS_PROVIDER_KEY
                    )
                )

        def failed(e):
            _log_exception(f"Could not add {layer.name!r}", e)
            self.status_label.setText(
                self.tr("Could not add the coverage: {}").format(e)
            )

        self._bg.run("add", work, done, failed)
