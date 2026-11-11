"""
ui.wfs_widget - content of SIGate's WFS Data Source Manager tab.

Covers both of WFS's two legitimate use patterns:

  - Vector-layer use (the common case: boundaries, hydrography, etc.) -
    "Add to map" hands off directly to QGIS's own native "WFS" data
    provider, with no feature fetching or rendering logic of SIGate's
    own.

  - File-index use (confirmed real for IGN's LiDAR HD ":dalle" layer,
    where each feature's geometry is just a tile footprint and the real
    payload is a "url" attribute pointing to an actual downloadable
    file) - "Query features" actually fetches feature data via
    gateways.wfs and shows it in a table with columns built dynamically
    from whatever the layer returns. A live filter narrows the current
    page instantly; "Search ALL pages" walks the whole layer first
    (hits-driven, via gateways.wfs.wfs_fetch_all_pages, avoiding the
    page-size-truncation risk that pagination naively assuming "short
    page = last page" would have) for finding one specific feature that
    might not be on whatever page is currently displayed. If any result
    row carries a url-like field, "Download selected"/"Download ALL
    pages" become available and run the exact same download pipeline the
    Bulk Listing tab uses (shared via ui.download_flow), rather than a
    separate implementation.

The "Add to map" connection string is built with QgsDataSourceUri rather
than by hand-formatting a string, since that class handles escaping
special characters (confirmed necessary: a filter value containing an
embedded quote must be escaped correctly, which QgsDataSourceUri does
and a naive string join would not). This is why that URI-building logic
lives here in the Qt-dependent ui layer rather than in the pure-Python
gateways.wfs module - unlike the WMS/WMTS case, this connection-string
format is not a plain URL query string that could be built without a Qt
dependency.

The filter expression used by both "Add to map" and "Query features" is
built with a shared ui.expression_builder.ExpressionBuilderWidget
(fields list, sample/all value browsing, a real SQL-syntax editor with
autocompletion), presented as its own separate panel via
ui.query_builder_dialog.QueryBuilderDialog - opened by the "Filter..."
button, rather than permanently embedded inline in this tab's main
layout. The intended flow: browse a feature type's features in the
results grid, hit Filter to open the query builder in its own window,
construct the filter there, and have the grid re-query to show only
matching features once accepted. The dialog is built fresh each time
it's opened rather than kept as one persistent, reparented-in-and-out
instance (see that module's own docstring for why); this tab keeps only
the raw expression text (self._active_filter_text) and the
currently-known field schema between openings, not a live widget
reference. The raw SQLite-syntax text is what's kept and reused across
"Add to map"/"Query features". For "Add to map", this SQLite-style
syntax is a deliberately good fit: QGIS's own native WFS "Build Query"
tool historically parsed exactly this kind of SQL-like dialect (via
QgsSQLComposerDialog, confirmed not exposed to Python, hence building
our own equivalent) before translating it internally to the real OGC
filter sent to the server. For "Query features"'s direct CQL_FILTER-based
HTTP requests, whether an arbitrary expression written in this
SQLite-oriented syntax is also valid CQL is not generally guaranteed -
simple field/value comparisons tend to work for both, but this has not
been verified to hold for every expression shape (a documented, not yet
resolved, open question).

The expression builder's field/value population needs a real
QgsVectorLayer (confirmed: QgsExpressionBuilderWidget's own
loadFieldsAndValues() has been a documented no-op since QGIS 3.14) -
since WFS query rows are plain dicts, an in-memory sample layer is built
from whatever page was last queried, freshly each time the Filter dialog
is opened (see gateways.wfs's own function for the underlying fetch).

Structure: this module is the view. What the tab does - the selected feature
type, the filter, the page being looked at, what "Add to map" resolves to -
lives in sigate.controllers.features.FeatureBrowser, which works through
sigate.api and has no Qt; the QGIS-specific pieces (map canvas, adding
layers) come from sigate.qgis_adapter. The widget keeps the attribute names
its tests and callers use (query_rows, _active_filter_text, ...) as
properties over the controller.
"""

from pathlib import Path
from typing import Dict, List, Optional

from qgis.gui import QgsAbstractDataSourceWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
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
from qgis.utils import iface

from sigate.api.layers import default_fetch_for
from sigate.api.uris import WFS_PROVIDER_KEY  # noqa: F401  (kept for callers)
from sigate.api.uris import wfs_uri as build_wfs_uri  # noqa: F401
from sigate.controllers import FeatureBrowser
from sigate.download.archive import find_7z_executable
from sigate.api.filters import MAP_EXTENT_TOKEN
from sigate.qgis_adapter import (
    BackgroundRunner,
    canvas_extent_wkt,
    make_api,
    shared_api,
)

from . import download_flow
from . import settings as sigate_settings
from .connection_manager import ConnectionManager
from .layer_groups import emit_in_scope, group_scope
from .product_choice_dialog import ProductChoiceDialog
from .query_builder_dialog import QueryBuilderDialog
from .target_picker import TargetPicker

from sigate.api.rows import (  # noqa: F401  (re-exported: the widget's tests import them from here)
    _DOWNLOAD_SCHEMES,
    _FILENAME_FIELD_NAMES,
    _GEOMETRY_FIELD_NAMES,
    _ID_FIELD_NAMES,
    _MD5_FIELD_NAMES,
    build_download_items_from_rows,
    build_id_list_filter,
    filename_for,
    filename_from_url,
    guess_geometry_field,
    guess_id_field,
    is_download_uri,
    md5_field_for,
    product_label_for,
    url_field_for,
    url_fields_for,
)

_DEFAULT_COUNT = 200


class WfsSourceSelectWidget(QgsAbstractDataSourceWidget):
    def __init__(
        self,
        parent=None,
        fl=Qt.WindowType(0),
        widget_mode=None,
        fetch=None,
        download_fn=None,
        progress_runner=None,
        product_chooser=None,
    ) -> None:
        # None means "use QGIS's own constructor default" - a bare int 0 is
        # QgsProviderRegistry.WidgetMode.None in QGIS 3 but that member
        # doesn't exist in QGIS 4 (0 is Standalone there), and Qt 6 rejects
        # a plain int for an enum argument outright.
        if widget_mode is None:
            super().__init__(parent, fl)
        else:
            super().__init__(parent, fl, widget_mode)
        self.fetch = fetch
        self.download_fn = download_fn
        self.progress_runner = progress_runner
        self.product_chooser = product_chooser
        # The service layer: `fetch` (a test's stand-in transport) is
        # forwarded to it unchanged.
        self.session = None
        self.browser = FeatureBrowser(None)
        self._layers = []  # LayerEntry of the connected service
        # Anything that asks a service runs here, off the interface thread.
        self._bg = BackgroundRunner(self)
        self.sevenzip_exe = (
            sigate_settings.get_sevenzip_path_override() or find_7z_executable()
        )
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
        """The transport for a gateway: the injected `fetch` (read at call
        time, so a test or caller may swap it later), else the API's default
        for that gateway."""
        if self.fetch is not None:
            return self.fetch
        return default_fetch_for(gateway)

    # ------------------------------------------------ state kept by the controller
    # (attribute names the tests and the query builder know)

    @property
    def feature_types(self):
        return self._layers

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
        self.browser.rows = value

    @property
    def _all_query_rows(self) -> List[dict]:
        return self.browser.all_rows

    @_all_query_rows.setter
    def _all_query_rows(self, value) -> None:
        self.browser.all_rows = value

    @property
    def query_start_index(self) -> int:
        return self.browser.start_index

    @query_start_index.setter
    def query_start_index(self, value: int) -> None:
        self.browser.start_index = value

    @property
    def query_filtered_mode(self) -> bool:
        return self.browser.filtered_mode

    @query_filtered_mode.setter
    def query_filtered_mode(self, value: bool) -> None:
        self.browser.filtered_mode = value

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        source_row = QHBoxLayout()
        source_row.addWidget(QLabel(self.tr("Connection:")))
        self.connection_manager = ConnectionManager(
            "wfs", data_dir_provider=sigate_settings.get_sigate_data_dir, parent=self
        )
        self.connection_manager.connectionChanged.connect(self._on_connection_changed)
        self.connection_manager.countryChanged.connect(self._prefetch_country)
        source_row.addWidget(self.connection_manager)
        layout.addLayout(source_row)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel(self.tr("Filter feature types:")))
        self.layer_filter_edit = QLineEdit(self)
        self.layer_filter_edit.textChanged.connect(self._apply_layer_filter)
        filter_row.addWidget(self.layer_filter_edit)
        layout.addLayout(filter_row)

        self.list_widget = QListWidget(self)
        self.list_widget.currentItemChanged.connect(self._on_feature_type_changed)
        layout.addWidget(self.list_widget)

        query_row = QHBoxLayout()
        query_row.addWidget(QLabel(self.tr("Count:")))
        self.count_edit = QLineEdit(str(_DEFAULT_COUNT), self)
        self.count_edit.setFixedWidth(60)
        query_row.addWidget(self.count_edit)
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

        query_action_row = QHBoxLayout()
        self.query_button = QPushButton(self.tr("Query features"), self)
        self.query_button.clicked.connect(self._on_query_clicked)
        query_action_row.addWidget(self.query_button)
        layout.addLayout(query_action_row)

        page_row = QHBoxLayout()
        self.prev_page_button = QPushButton(self.tr("< Prev page"), self)
        self.prev_page_button.setEnabled(False)
        self.prev_page_button.clicked.connect(self._prev_query_page)
        page_row.addWidget(self.prev_page_button)
        self.page_label = QLabel(self)
        page_row.addWidget(self.page_label)
        self.next_page_button = QPushButton(self.tr("Next page >"), self)
        self.next_page_button.setEnabled(False)
        self.next_page_button.clicked.connect(self._next_query_page)
        page_row.addWidget(self.next_page_button)
        layout.addLayout(page_row)

        result_filter_row = QHBoxLayout()
        result_filter_row.addWidget(QLabel(self.tr("Filter results (any field):")))
        self.result_filter_edit = QLineEdit(self)
        self.result_filter_edit.textChanged.connect(self._apply_result_filter)
        result_filter_row.addWidget(self.result_filter_edit)
        search_all_button = QPushButton(self.tr("Search ALL pages"), self)
        search_all_button.clicked.connect(self._search_all_pages)
        result_filter_row.addWidget(search_all_button)
        clear_result_filter_button = QPushButton(self.tr("Clear"), self)
        clear_result_filter_button.clicked.connect(self._clear_result_filter)
        result_filter_row.addWidget(clear_result_filter_button)
        layout.addLayout(result_filter_row)

        self.results_tree = QTreeWidget(self)
        self.results_tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        layout.addWidget(self.results_tree)

        self.target_picker = TargetPicker(self)
        layout.addWidget(self.target_picker)

        download_row = QHBoxLayout()
        self.download_button = QPushButton(self.tr("Download selected"), self)
        self.download_button.setEnabled(False)
        self.download_button.clicked.connect(self._on_download_selected_clicked)
        download_row.addWidget(self.download_button)
        self.download_all_button = QPushButton(self.tr("Download ALL pages"), self)
        self.download_all_button.clicked.connect(self._on_download_all_pages_clicked)
        download_row.addWidget(self.download_all_button)
        layout.addLayout(download_row)

        add_to_map_row = QHBoxLayout()
        self.add_button = QPushButton(self.tr("Add to map"), self)
        self.add_button.clicked.connect(self._on_add_clicked)
        add_to_map_row.addWidget(self.add_button)
        add_to_map_row.addWidget(
            QLabel(
                self.tr(
                    "(adds the selected row(s) if any are selected, "
                    "otherwise the full filtered result)"
                ),
                self,
            )
        )
        add_to_map_row.addStretch()
        layout.addLayout(add_to_map_row)

        self.status_label = QLabel(self)
        layout.addWidget(self.status_label)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _log(self, message: str, warning: bool = True) -> None:
        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(
            message,
            "SIGate",
            Qgis.MessageLevel.Warning if warning else Qgis.MessageLevel.Info,
        )

    def _load_initial_connection(self):
        # ConnectionManager's own constructor already fired connectionChanged
        # once internally, before our slot was connected to it - picked up
        # explicitly here instead, now that the rest of the UI exists.
        self._prefetch_country(self.connection_manager.current_country())
        self._on_connection_changed(self.connection_manager.current_connection())

    def _cancel_pending(self) -> None:
        """Drops the answers of requests still under way: they were for a
        connection or layer that is no longer the one selected."""
        for key in ("query", "search", "all_pages", "filter_dialog"):
            self._bg.cancel(key)

    def _on_connection_changed(self, source) -> None:
        """Lists the feature types of the selected connection. The request
        runs in the background: the window stays usable, the status line says
        it is loading, and a newer choice supersedes an older one."""
        if source is None:
            return
        connection_id = self.connection_manager.current_connection_id()
        if connection_id is None:
            return
        self._cancel_pending()
        self.session = None
        self.browser = FeatureBrowser(None)
        self._layers = []
        self._apply_layer_filter()
        self._set_status(self.tr("Loading feature types..."))
        api = self._api()
        base_url = self.connection_manager.current_gateway().base_url

        def work():
            session = api.session(connection_id)
            return session, session.layers()

        def done(result):
            self.session, self._layers = result
            self.browser = FeatureBrowser(self.session)
            self._apply_layer_filter()
            self._set_status(
                self.tr("{} feature type(s) found").format(len(self.feature_types))
            )

        def failed(e):
            self._apply_layer_filter()
            self._set_status(self.tr("Failed to load capabilities: {}").format(e))
            self._log(f"Failed to load WFS capabilities from {base_url!r}: {e!r}")

        self._bg.run("connection", work, done, failed)

    def _apply_layer_filter(self) -> None:
        needle = self.layer_filter_edit.text().strip().lower()
        self.list_widget.clear()
        for ft in self.feature_types:
            name, title = ft.name, ft.title
            if needle and needle not in name.lower() and needle not in title.lower():
                continue
            item = QListWidgetItem(f"{name} - {title}" if title else name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.list_widget.addItem(item)

    def _current_feature_type_crs(self) -> str:
        """The selected feature type's own declared CRS - used both to build
        a spatial filter's geometry literal in the CRS the server expects
        (_get_canvas_extent_wkt) and as the request's SRSNAME, the same value
        for both on purpose: SRSNAME is what tells the server which CRS a
        request's filter geometry is in (and which to return features in).
        EPSG:4326 when the selection can't be matched to a known type."""
        typename = self._current_typename()
        for ft in self.feature_types:
            if ft.name == typename:
                return ft.default_crs
        return "EPSG:4326"

    def _current_typename(self) -> Optional[str]:
        item = self.list_widget.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_feature_type_changed(self, _current, _previous) -> None:
        """A different feature type means a different (or as-yet-unknown)
        field schema - clears every piece of state tied to the previous
        type's results (the controller does; see
        FeatureBrowser.select_layer), not just the filter text: a stale
        column list would make the $geom guess work from a completely
        different layer's real column names. A query still under way for the
        previous type is dropped."""
        self._cancel_pending()
        try:
            if self.session is not None:
                self.browser.select_layer(self._current_typename())
            else:
                self.browser.reset()
        except Exception as e:
            self.browser.reset()
            self._set_status(self.tr("Failed to read the layer: {}").format(e))
            self._log(f"Failed to read WFS feature type: {e!r}")
        self._render_results([], [])  # also resets query_fieldnames/query_rows
        self.page_label.setText(self.tr("Not queried yet"))
        self._update_filter_status_label()

    def _update_filter_status_label(self) -> None:
        if self._active_filter_text:
            self.filter_status_label.setText(
                self.tr("Filter: {}").format(self._active_filter_text)
            )
        else:
            self.filter_status_label.setText(self.tr("Filter: (none)"))

    def _current_geometry_field(self) -> str:
        """The geometry field name for the $geom token: DescribeFeatureType's
        answer (asked once per type), else a guess from the columns seen,
        else 'geom' - see FeatureBrowser.geometry_field."""
        if self._current_typename() is None:
            return "geom"
        return self.browser.geometry_field()

    # @impl 0f87-6aee-df90-393e
    def _get_canvas_extent_wkt(self, qgis_axis_order: bool = False) -> str:
        """The map canvas extent as a WKT polygon in the current feature
        type's own CRS (see sigate.qgis_adapter.canvas.canvas_extent_wkt for
        the axis-order rule, found empirically against a geographic layer)."""
        return canvas_extent_wkt(
            self._current_feature_type_crs(),
            qgis_axis_order,
            canvas=iface.mapCanvas(),
        )

    def _on_filter_button_clicked(self) -> None:
        """Opens the query builder as its own panel (QueryBuilderDialog),
        seeded with the feature schema/sample rows of the selected feature
        type and any filter already active. On accept, replaces the active
        filter and re-runs the query so the grid shows only the matching
        features. On cancel, nothing changes.

        If the selected feature type hasn't been queried yet, a first page is
        fetched automatically first - the panel is always initialised from
        the currently selected layer, not from whatever was queried last.
        Both that fetch and the geometry-field lookup run in the background;
        the panel opens when they are done."""
        typename = self._current_typename()
        if typename is None:
            QMessageBox.information(
                self,
                self.tr("No feature type selected"),
                self.tr("Select a feature type first."),
            )
            return
        if not self.query_fieldnames:
            self.query_start_index = 0
            self._run_query(typename, 0, then=self._prepare_filter_dialog)
        else:
            self._prepare_filter_dialog()

    def _prepare_filter_dialog(self) -> None:
        """Finds the layer's geometry field (a request, the first time for a
        layer) in the background, then opens the query builder."""
        typename = self._current_typename()
        if typename is None:
            return
        browser = self.browser

        def work():
            return browser.geometry_field()

        self._bg.run(
            "filter_dialog",
            work,
            lambda geometry_field: self._open_filter_dialog(typename, geometry_field),
            lambda e: self._set_status(
                self.tr("Could not prepare the filter panel: {}").format(e)
            ),
        )

    def _open_filter_dialog(self, typename: str, geometry_field: str) -> None:
        dialog = QueryBuilderDialog(
            self, get_canvas_extent_wkt=self._get_canvas_extent_wkt
        )
        dialog.set_fields_and_rows(
            self.query_fieldnames,
            self._all_query_rows,
            geometry_field_name=geometry_field,
        )
        if self._active_filter_text:
            dialog.set_expression_text(self._active_filter_text)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._active_filter_text = dialog.expression_text()
        self._update_filter_status_label()
        self.query_start_index = 0
        self._run_query(typename, start_index=0)

    def _on_clear_filter_clicked(self):
        if not self.browser.clear_filter():
            return
        self._update_filter_status_label()
        typename = self._current_typename()
        if typename is not None:
            self.query_start_index = 0
            self._run_query(typename, start_index=0)

    def _current_filter_expression(self, for_qgis: bool = False) -> Optional[str]:
        """The active filter with its tokens resolved. for_qgis=False
        (querying): CQL for the server, geometry literal in the feature
        type's CRS with the authority axis order the server expects.
        for_qgis=True ("Add to map"): a QGIS expression for the native
        provider, same CRS in QGIS's own x,y order - see
        api.filters.substitute_tokens_for_qgis for why the two can't share
        one text. The canvas is only read when @map_extent is used."""
        return self.browser.effective_filter(
            for_qgis, lambda qgis_order: self._get_canvas_extent_wkt(qgis_order)
        )

    def _current_count(self) -> int:
        try:
            return int(self.count_edit.text().strip())
        except ValueError:
            return _DEFAULT_COUNT

    def _on_add_clicked(self) -> None:
        """Adds a layer for exactly the currently selected result rows, if
        any are selected - not the broader active filter. With nothing
        selected, falls back to the whole filtered result (or the whole
        layer). Restricting to the selection needs an identifying field
        among the displayed columns; if none is found it falls back to the
        whole filter too, but says so rather than silently adding more than
        what's selected."""
        typename = self._current_typename()
        if typename is None:
            QMessageBox.information(
                self,
                self.tr("No feature type selected"),
                self.tr("Select a feature type first."),
            )
            return
        selected_indices = [
            self.results_tree.indexOfTopLevelItem(item)
            for item in self.results_tree.selectedItems()
        ]
        request = self.browser.add_request(
            selected_indices, lambda qgis_order: self._get_canvas_extent_wkt(qgis_order)
        )
        if request.no_id_field:
            self._set_status(
                self.tr(
                    "{} row(s) selected, but no identifying field was "
                    "found to restrict the layer to just those - added "
                    "the full filtered result instead."
                ).format(request.selected)
            )
        layer_name = request.source.name
        if request.restricted_to_selection:
            layer_name = self.tr("{} ({} selected)").format(typename, request.selected)
        with group_scope(self.connection_manager.current_connection().display_name):
            emit_in_scope(
                lambda: self.addVectorLayer.emit(
                    request.source.uri, layer_name, request.source.provider
                )
            )

    # --------------------------------------------------------------- querying

    def _render_results(self, fieldnames: List[str], rows: List[dict]) -> None:
        """Renders `rows` into the results tree using `fieldnames` as
        columns. Used for a fresh query, a live result filter, and an
        all-pages search alike - query_rows always reflects whatever is
        actually displayed, since selection indexes into it."""
        self.query_fieldnames = fieldnames
        self.query_rows = rows
        self.results_tree.clear()
        self.results_tree.setColumnCount(len(fieldnames))
        self.results_tree.setHeaderLabels(fieldnames)
        for row in rows:
            values = []
            for field in fieldnames:
                value = row.get(field, "")
                if value and len(value) > 60:
                    value = value[:57] + "..."
                values.append(value)
            self.results_tree.addTopLevelItem(QTreeWidgetItem(values))
        self.download_button.setEnabled(any(url_fields_for(row) for row in rows))

    def _on_query_clicked(self) -> None:
        typename = self._current_typename()
        if typename is None:
            QMessageBox.information(
                self,
                self.tr("No feature type selected"),
                self.tr("Select a feature type first."),
            )
            return
        self.query_start_index = 0
        self._run_query(typename, start_index=0)

    def _extent_supplier(self, filter_text: str):
        """The map extent for a filter that uses @map_extent, read now (the
        canvas belongs to the interface thread) as a function the worker
        thread can call; None when the filter does not use it."""
        if MAP_EXTENT_TOKEN not in filter_text:
            return None
        wkts = {
            False: self._get_canvas_extent_wkt(False),
            True: self._get_canvas_extent_wkt(True),
        }
        return lambda qgis_order: wkts[qgis_order]

    def _run_query(self, typename: str, start_index: int, then=None) -> None:
        """Asks the service for a page of rows in the background and shows it
        when it arrives. `then`, if given, is called after a successful
        query. A query started while another is under way supersedes it."""
        self.browser.requested_page_size = self._current_count()
        try:
            plan = self.browser.plan_query(start_index)
            extent_wkt = self._extent_supplier(plan.filter_text)
        except Exception as e:
            self._set_status(self.tr("Query failed: {}").format(e))
            return
        # Empty the grid immediately, before the fetch even starts - a
        # query in progress should never leave the previous query's rows
        # sitting there looking like they might still be current,
        # whether this attempt succeeds or fails.
        self.browser.clear_rows()
        self.results_tree.clear()
        self.download_button.setEnabled(False)
        self.prev_page_button.setEnabled(False)
        self.next_page_button.setEnabled(False)
        self.page_label.setText(self.tr("Querying..."))
        self._set_status(self.tr("Querying..."))
        session = self.session

        def failed(e):
            filter_expression = getattr(e, "sigate_filter", None)
            self._render_results([], [])
            # A message box makes a query failure impossible to miss
            # (as opposed to only the small status label at the bottom),
            # and names whether a filter was even involved - a filter's
            # server-side rejection is a real, plausible way a failed
            # query could otherwise look like "the filter did nothing".
            # The grid is already empty (cleared above), not showing
            # stale data.
            message = self.tr("Query failed: {}").format(e)
            self._set_status(message)
            self.page_label.setText(self.tr("Query failed"))
            self._log(
                f"WFS query failed for {typename!r} "
                f"(filter={filter_expression!r}): {e!r}"
            )
            QMessageBox.warning(
                self,
                self.tr("Query failed"),
                message
                + (
                    self.tr("\n\nA filter was active for this query:\n{}").format(
                        filter_expression
                    )
                    if filter_expression
                    else ""
                ),
            )

        def done(fetched):
            page = self.browser.apply_page(fetched)
            filter_expression = fetched.filter
            self.result_filter_edit.setText("")
            self._render_results(self.browser.fieldnames, self.browser.all_rows)

            # WFS's CSV output carries no reliable declared total the way
            # Atom's feed attributes do - "a full page came back" is treated
            # as "there might be more," which is a real, accepted limitation
            # for this manual, human-observed pagination.
            rows = page.rows
            self.prev_page_button.setEnabled(self.browser.can_prev)
            self.next_page_button.setEnabled(self.browser.can_next)
            self.page_label.setText(
                self.tr("startIndex {}, {} feature(s) returned (format: {})").format(
                    start_index, len(rows), page.format
                )
            )
            has_download_links = any(url_fields_for(row) for row in rows)
            # Names whether a filter was actually part of this query, not
            # just whether one is currently displayed in the status label -
            # confirms the filter genuinely reached the server for this
            # specific request, since the grid staying the same either way
            # would otherwise be indistinguishable from "the filter was
            # silently ignored" versus "applied but matched everything."
            filter_note = (
                self.tr(" (filter applied: {})").format(filter_expression)
                if filter_expression
                else self.tr(" (no filter)")
            )
            self._set_status(
                self.tr("{} feature(s) returned{}{}").format(
                    len(rows),
                    self.tr(" - has downloadable file(s)")
                    if has_download_links
                    else "",
                    filter_note,
                )
            )
            if then is not None:
                then()

        self._bg.run("query", lambda: plan.fetch(session, extent_wkt), done, failed)

    def _prev_query_page(self) -> None:
        typename = self._current_typename()
        if typename is None or self.query_start_index <= 0:
            return
        self.browser.requested_page_size = self._current_count()
        self._run_query(typename, start_index=self.browser.prev_start())

    def _next_query_page(self) -> None:
        typename = self._current_typename()
        if typename is None:
            return
        self.browser.requested_page_size = self._current_count()
        self._run_query(typename, start_index=self.browser.next_start())

    # --------------------------------------------------------------- result filtering

    def _apply_result_filter(self) -> None:
        """Live, instant filter over whatever page of results is currently
        loaded - no extra fetch. Does nothing while an all-pages search is
        active, since that already is a filtered view spanning more than the
        current page."""
        if self.query_filtered_mode:
            return
        self.browser.filter_results(self.result_filter_edit.text())
        self._render_results(self.query_fieldnames, self.browser.rows)

    def _clear_result_filter(self) -> None:
        self.result_filter_edit.setText("")
        if self.query_filtered_mode:
            self.query_filtered_mode = False
            typename = self._current_typename()
            if typename is not None:
                self._run_query(typename, start_index=0)
        else:
            self._render_results(self.query_fieldnames, self._all_query_rows)

    def _confirm_large(self, typename: str, total) -> bool:
        if not self.browser.needs_confirmation(total):
            return True
        return (
            QMessageBox.question(
                self,
                self.tr("Large layer"),
                self.tr(
                    '"{}" has {} feature(s) total. Searching all pages means fetching all of them first. Continue?'
                ).format(typename, total),
            )
            == QMessageBox.StandardButton.Yes
        )

    def _count_total_in_background(self, typename: str, then) -> None:
        """Asks the server for the feature count in the background and calls
        then(total); total is None when it can't say (a server not supporting
        the hits request is accepted, not an error)."""
        browser = self.browser

        def done(total):
            if total is None:
                self._log(f"Could not get feature count (hits) for {typename!r}", False)
            then(total)

        self._bg.run(
            "all_pages",
            browser.count_total,
            done,
            lambda e: self._set_status(self.tr("Could not count: {}").format(e)),
        )

    def _search_all_pages(self) -> None:
        """Fetches every page first (hits-driven, so a server capping a page
        below what was requested can't silently truncate the result), then
        filters the full result - for finding one specific feature that
        might sit on a page far beyond the one displayed. Counting and
        fetching both run in the background."""
        typename = self._current_typename()
        if typename is None:
            QMessageBox.information(
                self,
                self.tr("No feature type selected"),
                self.tr("Select a feature type first."),
            )
            return
        needle = self.result_filter_edit.text().strip()
        if not needle:
            QMessageBox.information(
                self,
                self.tr("No filter text"),
                self.tr("Type something in the filter field first."),
            )
            return

        self.browser.requested_page_size = self._current_count()
        browser = self.browser
        self._set_status(self.tr("Counting features..."))

        def after_count(total):
            if not self._confirm_large(typename, total):
                self._set_status(self.tr("Search cancelled."))
                return
            self._set_status(self.tr("Fetching all pages..."))

            def done(found):
                fieldnames, matched_rows, fetched = found
                browser.apply_search(fieldnames, matched_rows)
                matched = len(matched_rows)
                self._render_results(browser.fieldnames, browser.rows)
                self.prev_page_button.setEnabled(False)
                self.next_page_button.setEnabled(False)
                self.page_label.setText(
                    self.tr('filtered: {} / {} match "{}" (all pages)').format(
                        matched, fetched, needle
                    )
                )
                self._set_status(
                    self.tr("Searched all pages: {} of {} feature(s) match.").format(
                        matched, fetched
                    )
                )

            def failed(e):
                self._set_status(self.tr("Failed to fetch all pages: {}").format(e))
                self._log(f"Failed to fetch all pages for {typename!r}: {e!r}")

            self._bg.run(
                "search", lambda: browser.find_everywhere(needle), done, failed
            )

        self._count_total_in_background(typename, after_count)

    # --------------------------------------------------------------- download

    def _choose_download_fields(self, rows: List[dict]) -> Optional[List[str]]:
        """Which download-link fields to fetch for `rows`. With one link
        column there is nothing to ask; with several (e.g. LiDAR HD's
        url_mnt/mns/mnh/npl) asks via ProductChoiceDialog, pre-ticking
        everything except point clouds (far larger). Returns None when
        the user cancels or ticks nothing. `product_chooser` is
        injectable (a callable taking the products dict, the
        preselected set and the row count, returning a field list or
        None) so tests need no real dialog."""
        products: Dict[str, str] = {}
        for row in rows:
            for field in url_fields_for(row):
                products.setdefault(field, product_label_for(field))
        if len(products) <= 1:
            return list(products)
        sample = next(
            (r for r in rows if all(f in url_fields_for(r) for f in products)), rows[0]
        )
        preselected = {
            f
            for f in products
            if not str(filename_from_url(str(sample.get(f, ""))))
            .lower()
            .endswith((".laz", ".las"))
        }
        chooser = self.product_chooser or self._show_product_dialog
        chosen = chooser(products, preselected, len(rows))
        return chosen or None

    def _show_product_dialog(
        self, products: Dict[str, str], preselected, feature_count: int
    ) -> Optional[List[str]]:
        dialog = ProductChoiceDialog(self, products, set(preselected), feature_count)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.chosen_fields()

    def _on_download_selected_clicked(self) -> None:
        selected_indices = [
            self.results_tree.indexOfTopLevelItem(item)
            for item in self.results_tree.selectedItems()
        ]
        if not selected_indices:
            QMessageBox.information(
                self,
                self.tr("Nothing selected"),
                self.tr("Select one or more result rows first."),
            )
            return

        selected_rows = [
            self.query_rows[i]
            for i in selected_indices
            if 0 <= i < len(self.query_rows)
        ]
        fields = self._choose_download_fields(selected_rows)
        if fields is None:
            return
        items = build_download_items_from_rows(
            selected_rows,
            self.connection_manager.current_connection().display_name,
            layer_name=self._current_typename(),
            fields=fields,
        )
        if not items:
            QMessageBox.information(
                self,
                self.tr("Nothing to download"),
                self.tr(
                    "None of the selected rows have a downloadable file - only some WFS layers carry one."
                ),
            )
            return

        download_flow.run_download_and_add_layers(
            self,
            items,
            self.target_picker,
            self.sevenzip_exe,
            set_status=self._set_status,
            add_layer=self._add_layer,
            download_fn=self.download_fn,
            progress_runner=self.progress_runner,
            group_base=[self.connection_manager.current_connection().display_name],
        )

    def _on_download_all_pages_clicked(self) -> None:
        """Fetches every page of the layer first (ignoring whatever filter
        is currently displayed - this is deliberately "every downloadable
        file this layer would ever return," not just what's on screen; use
        Download selected on a filtered view for a targeted subset), then
        downloads every row with a url-like field. Counting and fetching run
        in the background; the questions are asked when the answers arrive."""
        typename = self._current_typename()
        if typename is None:
            QMessageBox.information(
                self,
                self.tr("No feature type selected"),
                self.tr("Select a feature type first."),
            )
            return

        self.browser.requested_page_size = self._current_count()
        browser = self.browser
        self._set_status(self.tr("Counting features..."))

        def after_count(total):
            message = self.tr(
                'Fetch and download everything "{}" has to offer?'
            ).format(typename)
            if total is not None:
                message = self.tr('"{}" has {} feature(s) total. {}').format(
                    typename, total, message
                )
            if (
                not QMessageBox.question(self, self.tr("Download all pages"), message)
                == QMessageBox.StandardButton.Yes
            ):
                self._set_status(self.tr("Download cancelled."))
                return
            self._set_status(self.tr("Fetching all pages..."))

            def failed(e):
                self._set_status(self.tr("Failed to fetch all pages: {}").format(e))
                self._log(f"Failed to fetch all pages for {typename!r}: {e!r}")

            self._bg.run(
                "search",
                browser.fetch_everything,
                lambda everything: self._download_fetched_rows(typename, everything[1]),
                failed,
            )

        self._count_total_in_background(typename, after_count)

    def _download_fetched_rows(self, typename: str, rows) -> None:
        fields = self._choose_download_fields(rows)
        if fields is None:
            return
        items = build_download_items_from_rows(
            rows,
            self.connection_manager.current_connection().display_name,
            layer_name=typename,
            fields=fields,
        )
        if not items:
            QMessageBox.information(
                self,
                self.tr("Nothing to download"),
                self.tr(
                    "Fetched {} feature(s) across all pages, but none had a downloadable file."
                ).format(len(rows)),
            )
            return

        download_flow.run_download_and_add_layers(
            self,
            items,
            self.target_picker,
            self.sevenzip_exe,
            set_status=self._set_status,
            add_layer=self._add_layer,
            download_fn=self.download_fn,
            progress_runner=self.progress_runner,
            group_base=[self.connection_manager.current_connection().display_name],
        )

    def _add_layer(self, path: Path) -> None:
        kind = download_flow.guess_layer_kind(path)
        if kind == "raster":
            emit_in_scope(
                lambda: self.addRasterLayer.emit(str(path), path.stem, "gdal")
            )
        elif kind == "vector":
            emit_in_scope(lambda: self.addVectorLayer.emit(str(path), path.stem, "ogr"))
        elif kind == "point_cloud":
            emit_in_scope(
                lambda: self.addPointCloudLayer.emit(
                    str(path), path.name[: -len(".copc.laz")], "copc"
                )
            )
