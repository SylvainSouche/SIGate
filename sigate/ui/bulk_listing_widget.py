"""
ui.bulk_listing_widget - content of SIGate's Bulk Listing Data Source
Manager tab: browses an Atom feed, a STAC catalog collection, or a
two-level Theme/Dataset hierarchy built on top of Geonorge's otherwise-
flat search catalog, lets the user select one or more entries, and runs
the full download pipeline (target selection, size and free-space
checks, download, integrity checks, and a format-dependent archive-
extraction or simple-file-placement branch) on the result.

All three gateway types satisfy the same functional contract (see
gateways/stac.py's and gateways/geonorge_catalog.py's own module
docstrings for the detailed mapping onto this tab's atom-originated
directory-tree browsing model - geonorge_catalog.py's is what
particularly explains how a genuinely flat search-and-facets catalog
gets its own real two-level hierarchy, and why that hierarchy
deliberately delegates to gateways.atom the moment it reaches a real
per-dataset Atom feed rather than reimplementing anything) - this widget
dispatches between them via _GATEWAY_MODULES rather than hardcoding one,
and ConnectionManager's combo lists connections of any of these types
together. A source config whose gateway type isn't in _GATEWAY_MODULES
(e.g. a hypothetical future FTP gateway) simply never appears in this
tab's connection list.

Confirmation dialogs here use plain QMessageBox prompts rather than
bespoke custom dialogs, since the goal at this stage is a working,
complete pipeline wired end to end rather than a polished interactive
experience - the latter can be refined once the former is confirmed
correct.

Structure: this module is the view. Listing, paging, filtering and
resolving the files behind an entry are the API's (sigate.api.browse) and
the controller's (sigate.controllers.bulk.BulkBrowser); the widget keeps the
attribute names its tests use as properties over the controller.
"""

from pathlib import Path
from typing import List, Optional

from qgis.gui import QgsAbstractDataSourceWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from sigate.api import ListingTooLarge
from sigate.api.layers import default_fetch_for
from sigate.controllers import BulkBrowser
from sigate.download.archive import find_7z_executable
from sigate.qgis_adapter import BackgroundRunner, make_api, shared_api
from sigate.translation import TranslationStore

from . import download_flow
from . import settings as sigate_settings
from .connection_manager import ConnectionManager
from .layer_groups import emit_in_scope
from .target_picker import TargetPicker


class BulkListingSourceSelectWidget(QgsAbstractDataSourceWidget):
    def __init__(
        self,
        parent=None,
        fl=Qt.WindowType(0),
        widget_mode=None,
        fetch=None,
        download_fn=None,
        progress_runner=None,
    ) -> None:
        # None -> QGIS's own default; see WfsSourceSelectWidget.__init__.
        if widget_mode is None:
            super().__init__(parent, fl)
        else:
            super().__init__(parent, fl, widget_mode)
        self.fetch = fetch
        self.download_fn = download_fn
        self.progress_runner = progress_runner
        self.session = None
        self.browser = BulkBrowser(None)
        # Anything that asks a service runs here, off the interface thread.
        self._bg = BackgroundRunner(self)
        self.sevenzip_exe = (
            sigate_settings.get_sevenzip_path_override() or find_7z_executable()
        )
        # Loaded once and kept for this widget's lifetime rather than
        # re-read on every render pass - see TranslationStore's own
        # docstring for why. Uses the same locale setting as
        # gateways.wmts_wms's ?lang= request - one preferred-language
        # choice serves both "ask the server directly" (when it
        # supports that) and "substitute from the translation memory"
        # (when it doesn't), rather than two separate settings for what
        # is, from the user's point of view, one preference.
        self._translation_store = TranslationStore(
            sigate_settings.get_sigate_data_dir(), sigate_settings.get_locale()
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
        """The injected `fetch` (read at call time), else the API's default
        for the gateway."""
        if self.fetch is not None:
            return self.fetch
        return default_fetch_for(gateway)

    # --------------------------------------- state kept by the controller

    @property
    def history(self) -> List[str]:
        return self.browser.history

    @property
    def current_url(self) -> Optional[str]:
        return self.browser.current_url

    @property
    def current_page(self) -> int:
        return self.browser.page

    @property
    def current_pagecount(self) -> Optional[int]:
        return self.browser.page_count

    @property
    def current_entries(self):
        return self.browser.entries

    @current_entries.setter
    def current_entries(self, value) -> None:
        self.browser.entries = list(value)

    @property
    def _all_page_entries(self):
        return self.browser.page_entries

    @property
    def filtered_mode(self) -> bool:
        return self.browser.filtered_mode

    @filtered_mode.setter
    def filtered_mode(self, value: bool) -> None:
        self.browser.filtered_mode = value

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        source_row = QHBoxLayout()
        source_row.addWidget(QLabel(self.tr("Connection:")))
        self.connection_manager = ConnectionManager(
            ["atom", "stac", "geonorge_catalog"],
            data_dir_provider=sigate_settings.get_sigate_data_dir,
            parent=self,
        )
        self.connection_manager.connectionChanged.connect(self._on_connection_changed)
        self.connection_manager.countryChanged.connect(self._prefetch_country)
        source_row.addWidget(self.connection_manager)
        layout.addLayout(source_row)

        nav_row = QHBoxLayout()
        self.back_button = QPushButton(self.tr("< Back"), self)
        self.back_button.clicked.connect(self._go_back)
        nav_row.addWidget(self.back_button)
        self.url_edit = QLineEdit(self)
        self.url_edit.returnPressed.connect(
            lambda: self._load(self.url_edit.text().strip())
        )
        nav_row.addWidget(self.url_edit)
        go_button = QPushButton(self.tr("Go"), self)
        go_button.clicked.connect(lambda: self._load(self.url_edit.text().strip()))
        nav_row.addWidget(go_button)
        layout.addLayout(nav_row)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel(self.tr("Filter:")))
        self.filter_edit = QLineEdit(self)
        self.filter_edit.textChanged.connect(self._apply_current_page_filter)
        filter_row.addWidget(self.filter_edit)
        filter_all_pages_button = QPushButton(self.tr("Filter (all pages)"), self)
        filter_all_pages_button.clicked.connect(self._filter_all_pages)
        filter_row.addWidget(filter_all_pages_button)
        clear_filter_button = QPushButton(self.tr("Clear"), self)
        clear_filter_button.clicked.connect(self._clear_filter)
        filter_row.addWidget(clear_filter_button)
        layout.addLayout(filter_row)

        self.tree = QTreeWidget(self)
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels([self.tr("Type"), self.tr("Title"), self.tr("Size")])
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.tree)

        page_row = QHBoxLayout()
        self.prev_page_button = QPushButton(self.tr("< Prev page"), self)
        self.prev_page_button.clicked.connect(self._prev_page)
        page_row.addWidget(self.prev_page_button)
        self.page_label = QLabel(self)
        page_row.addWidget(self.page_label)
        self.next_page_button = QPushButton(self.tr("Next page >"), self)
        self.next_page_button.clicked.connect(self._next_page)
        page_row.addWidget(self.next_page_button)
        layout.addLayout(page_row)

        self.target_picker = TargetPicker(self)
        layout.addWidget(self.target_picker)

        self.download_button = QPushButton(self.tr("Download selected"), self)
        self.download_button.clicked.connect(self._on_download_clicked)
        layout.addWidget(self.download_button)

        self.status_label = QLabel(self)
        layout.addWidget(self.status_label)

    def _load_initial_connection(self) -> None:
        # ConnectionManager's own constructor already fired connectionChanged
        # once internally (from its reload_connections() call), before our
        # slot was connected to it - that first emission was missed, so the
        # already-selected connection is picked up explicitly here instead,
        # now that the rest of the UI (self.tree, etc.) actually exists.
        self._prefetch_country(self.connection_manager.current_country())
        self._on_connection_changed(self.connection_manager.current_connection())

    def _on_connection_changed(self, source) -> None:
        """Opens the selected catalog's first page in the background. A newer
        choice supersedes an older one."""
        if source is None:
            return
        # The actually-selected gateway instance - a source can contribute
        # both an atom and a stac instance (or, for Switzerland, several stac
        # instances - one per collection), and picking the wrong one would
        # silently browse the wrong dataset.
        connection_id = self.connection_manager.current_connection_id()
        if connection_id is None:
            return
        self._bg.cancel("load")
        self.session = None
        self.browser = BulkBrowser(None)
        self._render_entries([])
        self._set_status(self.tr("Loading..."))
        api = self._api()

        def work():
            session = api.session(connection_id)
            return session, session.entry_url()

        def done(result):
            self.session, start_url = result
            self.browser = BulkBrowser(self.session)
            self._load(start_url, push_history=False)

        def failed(e):
            self._set_status(self.tr("Failed to open the connection: {}").format(e))
            self._log_exception(f"Failed to open connection {connection_id!r}", e)

        self._bg.run("connection", work, done, failed)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _log_exception(self, context: str, exception: Exception) -> None:
        """Logs full diagnostic detail (the real exception, not just its
        string form) to QGIS's Log Messages panel under the "SIGate" tag
        - the user-facing status label alone only ever shows str(e),
        which can be too terse to actually diagnose a real failure."""
        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(
            f"{context}: {exception!r}", "SIGate", Qgis.MessageLevel.Warning
        )

    # --------------------------------------------------------------- navigation

    def _render_entries(self, entries) -> None:
        """Renders `entries` into the tree. Used for a fresh page load, a
        live current-page filter, and an all-pages filter result alike -
        current_entries always reflects whatever is actually displayed,
        since selection and double-click both index into it."""
        self.current_entries = entries
        self.tree.clear()
        for entry in entries:
            kind = self.tr("DIR") if entry.is_dir else self.tr("FILE")
            size = str(entry.size) if not entry.is_dir and entry.size else ""
            self.tree.addTopLevelItem(QTreeWidgetItem([kind, entry.title, size]))

    def _load(self, url: str, push_history: bool = True, page: int = 1) -> None:
        """Asks for a page of a listing in the background and shows it when it
        arrives; a page asked for meanwhile supersedes this one."""
        if not url or self.session is None:
            return
        browser = self.browser
        self._set_status(self.tr("Loading {}...").format(url))
        self.prev_page_button.setEnabled(False)
        self.next_page_button.setEnabled(False)

        def done(listing):
            browser.apply(listing, url, page, push_history)
            self.filter_edit.setText("")
            self.url_edit.setText(url)
            self._render_entries(listing.entries)

            page_label_text = self.tr("page {}").format(page)
            if listing.page_count:
                page_label_text += self.tr(" / {}").format(listing.page_count)
            if listing.total is not None:
                page_label_text += self.tr("  ({} entries total)").format(listing.total)
            self.page_label.setText(page_label_text)
            self.prev_page_button.setEnabled(browser.can_prev)
            self.next_page_button.setEnabled(browser.can_next)

            self._set_status(
                self.tr("{} - {} entrie(s) on this page").format(
                    listing.title or url, len(listing.entries)
                )
            )

        def failed(e):
            self._set_status(self.tr("Failed to load {}: {}").format(url, e))
            self._log_exception(f"Failed to load listing page {url!r}", e)
            self.prev_page_button.setEnabled(browser.can_prev)
            self.next_page_button.setEnabled(browser.can_next)

        self._bg.run("load", lambda: browser.fetch(url, page), done, failed)

    def _prev_page(self) -> None:
        if self.current_page > 1:
            self._load(self.current_url, push_history=False, page=self.current_page - 1)

    def _next_page(self) -> None:
        self._load(self.current_url, push_history=False, page=self.current_page + 1)

    def _go_back(self) -> None:
        if self.history:
            self._load(self.history.pop(), push_history=False)

    def _apply_current_page_filter(self, _text=None) -> None:
        """Live, instant filter over whatever page is currently loaded - no
        extra fetch. Does nothing while an all-pages filter is active, since
        that already represents a filtered view spanning more than the
        current page."""
        if self.filtered_mode:
            return
        self._render_entries(self.browser.filter_page(self.filter_edit.text()))

    def _filter_all_pages(self) -> None:
        """Fetches every page of the current listing first, then filters
        the full result - for finding one specific entry that might be
        sitting on a page far beyond whatever is currently displayed,
        rather than only ever searching the current page's 50 entries. Runs
        in the background; a very large listing is confirmed when the
        service reports it."""
        needle = self.filter_edit.text().strip()
        if not needle:
            QMessageBox.information(
                self,
                self.tr("No filter text"),
                self.tr("Type something in the filter field first."),
            )
            return
        if not self.current_url:
            return
        self._search(needle, force=False)

    def _search(self, needle: str, force: bool) -> None:
        browser = self.browser
        self._set_status(self.tr("Fetching all pages..."))

        def done(found):
            matched_entries, fetched = found
            browser.apply_search(matched_entries)
            matched = len(matched_entries)
            self._render_entries(browser.entries)
            self.prev_page_button.setEnabled(False)
            self.next_page_button.setEnabled(False)
            self.page_label.setText(
                self.tr('filtered: {} / {} match "{}" (all pages)').format(
                    matched, fetched, needle
                )
            )
            self._set_status(self.tr("Filter applied across all pages."))

        def failed(e):
            if isinstance(e, ListingTooLarge) and not force:
                proceed = QMessageBox.question(
                    self,
                    self.tr("Large listing"),
                    self.tr(
                        "This listing reports {} entries total across many pages. "
                        "Filtering means fetching every page first. Continue?"
                    ).format(e.total),
                )
                if proceed == QMessageBox.StandardButton.Yes:
                    self._search(needle, force=True)
                else:
                    self._set_status(self.tr("Filter cancelled."))
                return
            self._set_status(self.tr("Failed to fetch all pages: {}").format(e))
            self._log_exception(
                f"Failed to fetch all pages for {self.current_url!r}", e
            )

        self._bg.run(
            "search", lambda: browser.find_everywhere(needle, force), done, failed
        )

    def _clear_filter(self) -> None:
        self.filter_edit.setText("")
        if self.browser.clear_filter():
            self._load(self.current_url, push_history=False, page=1)
        else:
            self._render_entries(self._all_page_entries)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        """Descends into item if it's a directory-like entry. Guarded
        against an out-of-range index (a stale index from a re-render, or
        item being None entirely): there is then simply nothing to descend
        into."""
        index = self.tree.indexOfTopLevelItem(item)
        if not (0 <= index < len(self.current_entries)):
            return
        entry = self.current_entries[index]
        if entry.is_dir:
            self._load(entry.href)

    # --------------------------------------------------------------- download

    def _selected_entries(self):
        """Entries currently selected in the tree, mapped back to
        current_entries by index. A selection surviving a re-render could
        reference a now out-of-range index - guarded against by the
        controller rather than letting IndexError propagate."""
        indices = [
            self.tree.indexOfTopLevelItem(item) for item in self.tree.selectedItems()
        ]
        return self.browser.selected(indices)

    def _on_download_clicked(self) -> None:
        """Works out which files the selected entries stand for (a request per
        folder-like entry, in the background), then starts the download."""
        selected = self._selected_entries()
        if not selected:
            QMessageBox.information(
                self,
                self.tr("Nothing selected"),
                self.tr("Select one or more entries first."),
            )
            return

        source_display_name = self.connection_manager.current_connection().display_name
        browser = self.browser
        self._set_status(self.tr("Finding the files..."))

        def failed(e):
            self._set_status(self.tr("Failed to resolve the files: {}").format(e))
            self._log_exception("Failed to resolve downloadable files", e)

        self._bg.run(
            "download_plan",
            lambda: browser.download_plan(selected),
            lambda items: self._start_download(items, source_display_name),
            failed,
        )

    def _start_download(self, items, source_display_name: str) -> None:
        if not items:
            QMessageBox.information(
                self,
                self.tr("Nothing to download"),
                self.tr("No downloadable files were found for the selected entries."),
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
            group_base=[source_display_name],
        )

    def _add_layer(self, path: Path) -> None:
        kind = download_flow.guess_layer_kind(path)
        if kind == "raster":
            emit_in_scope(
                lambda: self.addRasterLayer.emit(str(path), path.stem, "gdal")
            )
        elif kind == "vector":
            emit_in_scope(lambda: self.addVectorLayer.emit(str(path), path.stem, "ogr"))
