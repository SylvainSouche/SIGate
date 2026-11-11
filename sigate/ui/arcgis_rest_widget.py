"""
ui.arcgis_rest_widget - the SIGate ArcGIS REST tab in QGIS's Data Source
Manager: browse the layers of an ArcGIS MapServer/FeatureServer service,
filter them with a SQL where clause (and optionally the current map
extent), look at the matching features in a table, and add a layer - or
just the selected rows - to the map.

The WFS tab's counterpart for services that publish vector data through
Esri's REST API rather than OGC WFS (Arpa Piemonte's SIVA avalanche
service is the motivating case: a WMS exists, a WFS does not). The actual
adding is handed to QGIS's own "arcgisfeatureserver" provider, the same
way the WFS tab hands off to the native WFS provider.

A difference worth remembering: that provider takes its filter as an
`sql=` where clause in the connection string (confirmed live: it narrowed
a 4,091-feature layer to 292), not the `filter=` parameter the native WFS
provider uses - an unknown `filter=` is silently ignored.

Structure: this module is the view. What the tab does - the selected layer,
the filter, the page, what "Add to map" resolves to - lives in
sigate.controllers.features.FeatureBrowser, working through sigate.api; the
canvas box comes from sigate.qgis_adapter. The widget keeps the attribute
names its tests use as properties over the controller.
"""

from typing import Callable, List, Optional

from qgis.gui import QgsAbstractDataSourceWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from sigate.api.layers import default_fetch_for
from sigate.api.uris import ARCGIS_FEATURE_PROVIDER_KEY  # noqa: F401
from sigate.api.uris import arcgis_feature_uri as build_afs_uri  # noqa: F401
from sigate.controllers import FeatureBrowser
from sigate.gateways.arcgis_rest import DEFAULT_PAGE_SIZE
from sigate.qgis_adapter import BackgroundRunner, canvas_bbox, make_api, shared_api

from . import settings as sigate_settings
from .connection_manager import ConnectionManager
from .layer_groups import emit_in_scope, group_scope
from .query_builder_dialog import QueryBuilderDialog

GATEWAY_TYPE = "arcgis_rest"


# @impl 0f87-6aee-df90-dfa4
class ArcGisRestSourceSelectWidget(QgsAbstractDataSourceWidget):
    def __init__(
        self,
        parent=None,
        fl=Qt.WindowType(0),
        widget_mode=None,
        fetch: Optional[Callable] = None,
    ) -> None:
        # None -> QGIS's own default; see WfsSourceSelectWidget.__init__.
        if widget_mode is None:
            super().__init__(parent, fl)
        else:
            super().__init__(parent, fl, widget_mode)
        self.fetch = fetch
        self.session = None
        self.browser = FeatureBrowser(None)
        self._layers = []  # LayerEntry of the connected service
        # Anything that asks a service runs here, off the interface thread.
        self._bg = BackgroundRunner(self)
        self._build_ui()
        self._load_initial_connection()

    def _api(self):
        """The cached API the tabs share, unless a test injected its own
        transport: then a private one (no cache) over the connection list
        this tab's manager reads."""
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
        """The country in the lists changed: load that country's services in
        the background, dropping the previous country's queue. A tab opened
        later finds its listing ready, or waits for the one in flight."""
        if self.fetch is not None or not country:
            return
        api = shared_api()
        if api.prefetch_enabled:
            api.prefetch(country=country)

    def _transport_for(self, gateway):
        """The injected `fetch` (read at call time), else the API's default
        for the gateway."""
        if self.fetch is not None:
            return self.fetch
        return default_fetch_for(gateway)

    # --------------------------------------- state kept by the controller

    @property
    def _active_filter_text(self) -> str:
        return self.browser.filter_text

    @_active_filter_text.setter
    def _active_filter_text(self, value: str) -> None:
        self.browser.filter_text = value

    @property
    def query_fieldnames(self) -> List[str]:
        return self.browser.fieldnames

    @query_fieldnames.setter
    def query_fieldnames(self, value) -> None:
        self.browser.fieldnames = list(value)

    @property
    def query_rows(self) -> List[dict]:
        return self.browser.rows

    @query_rows.setter
    def query_rows(self, value) -> None:
        self.browser.rows = list(value)

    @property
    def _all_query_rows(self) -> List[dict]:
        return self.browser.all_rows

    @_all_query_rows.setter
    def _all_query_rows(self, value) -> None:
        self.browser.all_rows = list(value)

    @property
    def query_offset(self) -> int:
        return self.browser.start_index

    @property
    def total_count(self) -> Optional[int]:
        return self.browser.total

    @property
    def layer_detail(self):
        return self.browser.detail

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
        filter_row.addWidget(QLabel(self.tr("Filter layers:")))
        self.layer_filter_edit = QLineEdit(self)
        self.layer_filter_edit.textChanged.connect(self._apply_layer_filter)
        filter_row.addWidget(self.layer_filter_edit)
        layout.addLayout(filter_row)

        self.list_widget = QListWidget(self)
        self.list_widget.currentItemChanged.connect(self._on_layer_changed)
        layout.addWidget(self.list_widget)

        self.layer_info_label = QLabel(self)
        layout.addWidget(self.layer_info_label)

        query_row = QHBoxLayout()
        query_row.addWidget(QLabel(self.tr("Count:")))
        self.count_edit = QLineEdit(str(DEFAULT_PAGE_SIZE), self)
        self.count_edit.setFixedWidth(60)
        query_row.addWidget(self.count_edit)
        self.extent_checkbox = QCheckBox(self.tr("Limit to current map extent"), self)
        query_row.addWidget(self.extent_checkbox)
        query_row.addStretch()
        layout.addLayout(query_row)

        filter_action_row = QHBoxLayout()
        self.filter_button = QPushButton(self.tr("Filter..."), self)
        self.filter_button.clicked.connect(self._on_filter_button_clicked)
        filter_action_row.addWidget(self.filter_button)
        self.clear_filter_button = QPushButton(self.tr("Clear filter"), self)
        self.clear_filter_button.clicked.connect(self._on_clear_filter_clicked)
        filter_action_row.addWidget(self.clear_filter_button)
        self.filter_status_label = QLabel(self.tr("Filter: (none)"), self)
        filter_action_row.addWidget(self.filter_status_label)
        filter_action_row.addStretch()
        layout.addLayout(filter_action_row)

        self.query_button = QPushButton(self.tr("Query features"), self)
        self.query_button.clicked.connect(self._on_query_clicked)
        layout.addWidget(self.query_button)

        page_row = QHBoxLayout()
        self.prev_page_button = QPushButton(self.tr("< Prev page"), self)
        self.prev_page_button.setEnabled(False)
        self.prev_page_button.clicked.connect(self._prev_page)
        page_row.addWidget(self.prev_page_button)
        self.page_label = QLabel(self.tr("Not queried yet"), self)
        page_row.addWidget(self.page_label)
        self.next_page_button = QPushButton(self.tr("Next page >"), self)
        self.next_page_button.setEnabled(False)
        self.next_page_button.clicked.connect(self._next_page)
        page_row.addWidget(self.next_page_button)
        layout.addLayout(page_row)

        result_filter_row = QHBoxLayout()
        result_filter_row.addWidget(QLabel(self.tr("Filter results (any field):")))
        self.result_filter_edit = QLineEdit(self)
        self.result_filter_edit.textChanged.connect(self._apply_result_filter)
        result_filter_row.addWidget(self.result_filter_edit)
        layout.addLayout(result_filter_row)

        self.results_tree = QTreeWidget(self)
        self.results_tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        layout.addWidget(self.results_tree)

        add_row = QHBoxLayout()
        self.add_button = QPushButton(self.tr("Add to map"), self)
        self.add_button.clicked.connect(self._on_add_clicked)
        add_row.addWidget(self.add_button)
        add_row.addWidget(
            QLabel(
                self.tr(
                    "(adds the selected row(s) if any are selected, "
                    "otherwise every feature matching the filter)"
                ),
                self,
            )
        )
        add_row.addStretch()
        layout.addLayout(add_row)

        self.status_label = QLabel(self)
        layout.addWidget(self.status_label)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _log(self, message: str) -> None:
        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(message, "SIGate", Qgis.MessageLevel.Warning)

    # ------------------------------------------------------------ connection

    def _load_initial_connection(self) -> None:
        self._prefetch_country(self.connection_manager.current_country())
        self._on_connection_changed(self.connection_manager.current_connection())

    def _current_gateway(self):
        # The selected combo entry's own gateway - source.gateway(type)
        # would return only the first-declared instance of a source that
        # offers several services of this type.
        return self.connection_manager.current_gateway()

    def _cancel_pending(self) -> None:
        """Drops the answers of requests still under way: they were for a
        connection or layer that is no longer the one selected."""
        for key in ("query", "detail"):
            self._bg.cancel(key)

    def _on_connection_changed(self, source) -> None:
        """Lists the layers of the selected service in the background: the
        window stays usable, and a newer choice supersedes an older one."""
        if source is None:
            return
        connection_id = self.connection_manager.current_connection_id()
        gateway = self._current_gateway()
        if connection_id is None or gateway is None:
            return
        self._cancel_pending()
        self.session = None
        self.browser = FeatureBrowser(None)
        self._layers = []
        self._apply_layer_filter()
        self._set_status(self.tr("Loading layers..."))
        api = self._api()

        def work():
            session = api.session(connection_id)
            return session, session.layers()

        def done(result):
            self.session, self._layers = result
            self.browser = FeatureBrowser(self.session)
            self._apply_layer_filter()
            self._set_status(self.tr("{} layer(s) found").format(len(self._layers)))

        def failed(e):
            self._apply_layer_filter()
            self._set_status(self.tr("Failed to load the service: {}").format(e))
            self._log(f"Failed to load ArcGIS REST service {gateway.base_url!r}: {e!r}")

        self._bg.run("connection", work, done, failed)

    @staticmethod
    def _label_of(layer) -> str:
        return f"{layer.path} › {layer.title}" if layer.path else layer.title

    def _apply_layer_filter(self) -> None:
        needle = self.layer_filter_edit.text().strip().lower()
        self.list_widget.clear()
        for layer in self._layers:
            label = self._label_of(layer)
            if needle and needle not in label.lower():
                continue
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, int(layer.name))
            self.list_widget.addItem(item)

    # ---------------------------------------------------------------- layer

    def _current_layer_id(self) -> Optional[int]:
        item = self.list_widget.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_layer_changed(self, _current, _previous) -> None:
        """A different layer means a different schema: clears every piece
        of state tied to the previous layer's results (the controller does),
        then reads the new layer's own description (fields, geometry type,
        CRS) in the background."""
        self._cancel_pending()
        self._render_results([], [])
        self.page_label.setText(self.tr("Not queried yet"))
        self._update_filter_status_label()
        self.layer_info_label.setText("")
        layer_id = self._current_layer_id()
        if layer_id is None or self.session is None:
            self.browser.reset()
            self.browser.detail = None
            self.browser.layer = None
            return
        try:
            self.browser.select_layer(str(layer_id), load_detail=False)
        except Exception as e:
            self._set_status(self.tr("Failed to read the layer: {}").format(e))
            self._log(f"Failed to read ArcGIS layer {layer_id}: {e!r}")
            return
        session = self.session
        self._set_status(self.tr("Reading the layer..."))

        def done(detail):
            self.browser.set_detail(detail)
            if not detail.queryable:
                self._set_status(self.tr("This layer cannot be queried."))
                return
            self._set_status(self.tr("{} layer(s) found").format(len(self._layers)))
            self.layer_info_label.setText(
                self.tr("{} — {} — {} — {} field(s)").format(
                    detail.title,
                    detail.geometry_type or "?",
                    detail.crs or "?",
                    len(detail.field_names),
                )
            )

        def failed(e):
            self._set_status(self.tr("Failed to read the layer: {}").format(e))
            self._log(f"Failed to read ArcGIS layer {layer_id}: {e!r}")

        self._bg.run("detail", lambda: session.describe(str(layer_id)), done, failed)

    def _update_filter_status_label(self) -> None:
        if self._active_filter_text:
            self.filter_status_label.setText(
                self.tr("Filter: {}").format(self._active_filter_text)
            )
        else:
            self.filter_status_label.setText(self.tr("Filter: (none)"))

    # --------------------------------------------------------------- filter

    def _layer_ready(self) -> bool:
        """True when a layer is selected and its description has arrived;
        otherwise says why not."""
        if self._current_layer_id() is None:
            QMessageBox.information(
                self,
                self.tr("No layer selected"),
                self.tr("Select a layer first."),
            )
            return False
        if self.layer_detail is None:
            self._set_status(self.tr("Still reading the layer, one moment..."))
            return False
        return True

    def _on_filter_button_clicked(self) -> None:
        if not self._layer_ready():
            return
        if not self.query_fieldnames:
            self._run_query(0, then=self._open_filter_dialog)
        else:
            self._open_filter_dialog()

    def _open_filter_dialog(self) -> None:
        dialog = QueryBuilderDialog(self)
        dialog.set_fields_and_rows(
            list(self.layer_detail.text_field_names) or self.query_fieldnames,
            self._all_query_rows,
        )
        if self._active_filter_text:
            dialog.set_expression_text(self._active_filter_text)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.browser.set_filter(dialog.expression_text())
        self._update_filter_status_label()
        self._run_query(0)

    def _on_clear_filter_clicked(self) -> None:
        if not self.browser.clear_filter():
            return
        self._update_filter_status_label()
        if self._current_layer_id() is not None and self.layer_detail is not None:
            self._run_query(0)

    # ---------------------------------------------------------------- query

    def _page_size(self) -> int:
        try:
            requested = int(self.count_edit.text().strip())
        except ValueError:
            requested = DEFAULT_PAGE_SIZE
        self.browser.requested_page_size = requested
        return self.browser.page_size

    def _layer_wkid(self) -> Optional[int]:
        crs = self.layer_detail.crs if self.layer_detail else ""
        if crs.upper().startswith("EPSG:") and crs[5:].isdigit():
            return int(crs[5:])
        return None

    def _canvas_bbox(self):
        """The map canvas extent as (xmin, ymin, xmax, ymax) in the layer's
        own coordinate system, or None when the box is unticked or the
        layer's CRS is unknown."""
        wkid = self._layer_wkid()
        if not self.extent_checkbox.isChecked() or not wkid:
            return None
        from qgis.utils import iface

        return canvas_bbox(wkid, canvas=iface.mapCanvas())

    def _on_query_clicked(self) -> None:
        if not self._layer_ready():
            return
        self._run_query(0)

    def _run_query(self, offset: int, then=None) -> None:
        """Asks the service for a page of rows in the background and shows it
        when it arrives. `then`, if given, is called after a successful
        query. A query started while another is under way supersedes it."""
        if self.session is None or self.layer_detail is None:
            return
        layer_id = self._current_layer_id()
        self._page_size()  # applies the Count box to the controller
        bbox = self._canvas_bbox()
        wkid = self._layer_wkid()
        plan = self.browser.plan_query(offset)
        session = self.session

        # Empty the grid first so a query in progress (or a failed one)
        # never leaves the previous rows looking current.
        self.browser.clear_rows()
        self.results_tree.clear()
        self.prev_page_button.setEnabled(False)
        self.next_page_button.setEnabled(False)
        self.page_label.setText(self.tr("Querying..."))
        self._set_status(self.tr("Querying..."))

        def failed(e):
            self._render_results([], [])
            self.page_label.setText(self.tr("Query failed"))
            self._set_status(self.tr("Query failed: {}").format(e))
            self._log(
                f"ArcGIS REST query failed for layer {layer_id} "
                f"(where={getattr(e, 'sigate_filter', None)!r}): {e!r}"
            )
            note = (
                self.tr("A filter was active: {}").format(self._active_filter_text)
                if self._active_filter_text
                else self.tr("No filter was active.")
            )
            QMessageBox.warning(
                self,
                self.tr("Query failed"),
                self.tr("{}\n\n{}").format(e, note),
            )

        def done(fetched):
            page = self.browser.apply_page(fetched)
            self._render_results(self.browser.fieldnames, self.browser.all_rows)
            rows = page.rows
            self.prev_page_button.setEnabled(self.browser.can_prev)
            self.next_page_button.setEnabled(self.browser.can_next)
            total = (
                self.tr(" of {}").format(self.total_count)
                if self.total_count is not None
                else ""
            )
            self.page_label.setText(
                self.tr("{}-{}{}").format(
                    offset + 1 if rows else offset, offset + len(rows), total
                )
            )
            self._set_status(self.tr("{} feature(s) on this page").format(len(rows)))
            if then is not None:
                then()

        self._bg.run(
            "query", lambda: plan.fetch(session, None, bbox, wkid), done, failed
        )

    def _next_page(self) -> None:
        self._page_size()
        self._run_query(self.browser.next_start())

    def _prev_page(self) -> None:
        self._page_size()
        self._run_query(self.browser.prev_start())

    # -------------------------------------------------------------- results

    def _render_results(self, fieldnames: List[str], rows: List[dict]) -> None:
        self.result_filter_edit.blockSignals(True)
        self.result_filter_edit.clear()
        self.result_filter_edit.blockSignals(False)
        self.browser.fieldnames = list(fieldnames)
        self.browser.all_rows = list(rows)
        self._show_rows(rows)

    def _show_rows(self, rows: List[dict]) -> None:
        self.browser.rows = list(rows)
        self.results_tree.clear()
        self.results_tree.setColumnCount(len(self.query_fieldnames))
        self.results_tree.setHeaderLabels(self.query_fieldnames)
        for row in rows:
            values = []
            for name in self.query_fieldnames:
                value = row.get(name, "")
                if value and len(value) > 60:
                    value = value[:57] + "..."
                values.append(value)
            self.results_tree.addTopLevelItem(QTreeWidgetItem(values))

    def _apply_result_filter(self) -> None:
        self._show_rows(self.browser.filter_results(self.result_filter_edit.text()))

    # ------------------------------------------------------------ add to map

    def _on_add_clicked(self) -> None:
        if not self._layer_ready() or self.session is None:
            return
        selected_indices = [
            self.results_tree.indexOfTopLevelItem(item)
            for item in self.results_tree.selectedItems()
        ]
        request = self.browser.add_request(selected_indices)
        if request.no_id_field:
            self._set_status(
                self.tr(
                    "{} row(s) selected, but the layer's object id column "
                    "is not in the results - added the full filtered "
                    "result instead."
                ).format(request.selected)
            )
        layer_name = request.source.name
        if request.restricted_to_selection:
            layer_name = self.tr("{} ({} selected)").format(
                layer_name, request.selected
            )
        with group_scope(self.connection_manager.current_connection().display_name):
            emit_in_scope(
                lambda: self.addVectorLayer.emit(
                    request.source.uri, layer_name, request.source.provider
                )
            )
