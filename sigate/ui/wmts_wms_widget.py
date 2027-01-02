"""
ui.wmts_wms_widget - content of SIGate's WM(T)S Data Source Manager tab: a
connection manager to pick a source, a real, filterable list of the
layers that source's server actually offers (fetched live from its own
GetCapabilities response, not a fixed example), and an action to add the
selected one to the map using QGIS's own native WMS/WMTS provider rather
than any fetching or rendering logic of SIGate's own.

Auth-gated gateway instances (an API-key header, confirmed to exist for
at least one configured source) are included: an authcfg is provisioned
or reused for the gateway via sigate.ui.authcfg, and its id is embedded
in the connection string exactly as QGIS's own authentication
infrastructure expects (see that module's docstring for the full
mechanism and its still-open verification caveats).

A source with more than one wmts_wms gateway instance (confirmed real:
IGN has a separate public and private/apikey-gated one) gets one
selectable connection-manager entry per instance - see
ui.connection_manager's docstring; this module's own part of it is
collect_layer_choices_for_gateway, handling exactly one gateway instance
per call rather than iterating all of a source's instances.

"Export clipped area as GeoTIFF tiles" (gateways.wmts_export, ui.wmts_export_
task/ui.wmts_export_dialog) is a second, genuinely different capability
alongside "Add to map": rather than handing a live connection off to
QGIS's own provider, it writes the current map canvas extent to disk as
GeoTIFF tiles with a virtual raster (VRT) and pyramids over them. The canvas extent (whatever
CRS the current project happens to use) is reprojected into the
selected layer's own CRS first via QgsCoordinateTransform, since QGIS's
own real transform machinery is available to do this correctly. Runs on
a background QgsTask so the GDAL commands involved don't freeze the UI,
though true cooperative cancellation isn't possible the way it is for a
chunked download - see ui.wmts_export_task's own docstring.
"""

from pathlib import Path
from typing import Optional

from qgis.gui import QgsAbstractDataSourceWidget, QgsProjectionSelectionWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsProject,
)
from qgis.utils import iface

from sigate.download import pipeline
from dataclasses import replace

from sigate.api import SigateApi
from sigate.api.layers import default_fetch_for
from sigate.qgis_adapter import BackgroundRunner, make_api, shared_api
from sigate.api.uris import WMS_PROVIDER_KEY  # noqa: F401  (kept for callers)
from sigate.gateways.wmts_export import (
    build_gdal_http_headers_config,
    estimate_export_size,
    tiles_folder,
    wmts_def_cache_filename,
)
from . import settings as sigate_settings
from .authcfg import ensure_authcfg_for_gateway
from .connection_manager import ConnectionManager
from .layer_groups import emit_in_scope, group_scope
from .wmts_export_dialog import run_modal
from .wmts_zoom_level_dialog import choose_zoom_level


def _log_exception(context: str, exception: Exception) -> None:
    """Logs full diagnostic detail (the real exception, not just its
    string form) to QGIS's Log Messages panel under the "SIGate" tag."""
    from qgis.core import Qgis, QgsMessageLog

    QgsMessageLog.logMessage(
        f"{context}: {exception!r}", "SIGate", Qgis.MessageLevel.Warning
    )


class _LayerInfo:
    """The layer facts the clipped-area export reads (identifier, style,
    declared CRSes), taken from the API's LayerEntry."""

    def __init__(self, layer) -> None:
        self._layer = layer

    @property
    def identifier(self) -> str:
        return self._layer.name

    @property
    def title(self) -> str:
        return self._layer.title

    @property
    def crs(self):
        # only a plain WMS layer has CRSes of its own; a tiled one takes its
        # CRS from its tile matrix set
        return list(self._layer.crs) if self._layer.protocol == "wms" else []

    @property
    def default_style(self) -> str:
        return self._layer.styles[0] if self._layer.styles else ""

    @property
    def default_format(self) -> str:
        return self._layer.formats[0] if self._layer.formats else "image/png"

    @property
    def default_tilematrixset(self):
        return self._layer.extra.get("tilematrixset") or None


class LayerChoice:
    """One selectable entry: a layer of the connected service (an API
    LayerEntry) with the session that can build its connection string."""

    def __init__(
        self,
        source_display_name: str,
        base_url: str,
        layer,
        session,
        authcfg_id: Optional[str] = None,
    ) -> None:
        self.source_display_name = source_display_name
        self.base_url = base_url
        self.layer = layer
        self.session = session
        self.authcfg_id = authcfg_id

    @property
    def layer_info(self) -> _LayerInfo:
        return _LayerInfo(self.layer)

    @property
    def tilematrixsets(self):
        return self.session.tilematrixsets

    @property
    def label(self) -> str:
        return self.layer.label

    @staticmethod
    def _crs_ok(crs: str) -> bool:
        return QgsCoordinateReferenceSystem(crs).isValid()

    def effective_crs_and_tilematrixset(self):
        """The tilematrixset id and CRS this layer will actually be used
        with - shared by build_uri (the live "Add to map" handoff) and the
        "Export clipped area" path, so both agree on which CRS a clip bbox
        needs to be expressed in. Falls back to EPSG:3857 when a server
        declares a CRS QGIS cannot resolve (see Session.raster_target)."""
        return self.session.raster_target(self.layer, self._crs_ok)

    def build_uri(self) -> str:
        return self.session.layer_source(
            self.layer, authcfg=self.authcfg_id, crs_validator=self._crs_ok
        ).uri


def gdal_crs(crs) -> str:
    """How to name a QGIS CRS to GDAL: its authority code when GDAL knows that
    authority, else its full WKT (a custom CRS of this QGIS profile)."""
    authid = crs.authid()
    if authid.split(":")[0].upper() in ("EPSG", "ESRI", "IGNF", "OGC"):
        return authid
    return crs.toWkt(Qgis.CrsWktVariant.Preferred)


def provision_authcfg(source, gateway_config, authcfg_provisioner=None, errors=None):
    """Makes sure an auth-gated gateway has its QGIS authentication
    configuration (via authcfg_provisioner, defaulting to sigate.ui.authcfg's
    real ensure_authcfg_for_gateway). Returns (ok, authcfg id or None): not
    ok when provisioning failed, since layers offered with no working
    authentication would be worse than none. This touches QGIS's
    authentication database: call it on the interface thread."""
    if authcfg_provisioner is None:
        authcfg_provisioner = ensure_authcfg_for_gateway
    gateway_role = gateway_config.extra.get("role", "default")
    try:
        return True, authcfg_provisioner(source.key, gateway_role, gateway_config.auth)
    except Exception as e:
        _log_exception(
            f"Could not provision authcfg for {source.key!r}/{gateway_role!r}", e
        )
        if errors is not None:
            errors.append(str(e))
        return False, None


def list_session_layers(api, connection_id):
    """Connects and lists the layers: (session, layers). Asks the service, so
    a user interface runs it on a worker thread."""
    session = api.session(connection_id)
    return session, session.layers()


def make_layer_choices(source, gateway_config, session, layers, authcfg_id):
    """The selectable entries for the layers of one gateway."""
    return [
        LayerChoice(
            source.display_name,
            gateway_config.base_url,
            layer,
            session,
            authcfg_id=authcfg_id,
        )
        for layer in layers
    ]


def collect_layer_choices_for_gateway(
    source,
    gateway_config,
    fetch=None,
    authcfg_provisioner=None,
    errors=None,
    api=None,
    connection_id=None,
):
    """Every layer found on exactly one wmts_wms gateway instance, through
    the SIGate API, blocking until the service answers (the tab itself does
    the three steps separately so as not to block).

    Auth-gated gateways are provisioned an authcfg rather than being skipped -
    if provisioning fails, an empty list is returned rather than layers
    offered with no working authentication. The listing request itself
    carries the gateway's API-key header (the API's default transport) unless
    the caller injects its own fetch. When `errors` (a list) is given, the
    reason for an empty result is appended to it as text. With `api` and
    `connection_id` the listing comes from that API's cached session (the
    interface's shared one), otherwise from a throwaway one.
    """
    if source is None or gateway_config is None:
        return []
    ok, authcfg_id = provision_authcfg(
        source, gateway_config, authcfg_provisioner, errors
    )
    if not ok:
        return []

    if api is None or connection_id is None:
        one_gateway = replace(source, gateways=[gateway_config])
        api = SigateApi(
            seed_sources=[one_gateway], fetch=fetch, lang=sigate_settings.get_locale()
        )
        connection_id = f"{source.key}:{gateway_config.gateway_type}:0"
    try:
        session, layers = list_session_layers(api, connection_id)
    except Exception as e:
        _log_exception(
            f"Could not fetch capabilities from {gateway_config.base_url!r}", e
        )
        if errors is not None:
            errors.append(str(e))
        return []
    return make_layer_choices(source, gateway_config, session, layers, authcfg_id)


class WmtsWmsSourceSelectWidget(QgsAbstractDataSourceWidget):
    def __init__(
        self,
        parent=None,
        fl=Qt.WindowType(0),
        widget_mode=None,
        fetch=None,
        authcfg_provisioner=None,
    ) -> None:
        # None -> QGIS's own default; see WfsSourceSelectWidget.__init__.
        if widget_mode is None:
            super().__init__(parent, fl)
        else:
            super().__init__(parent, fl, widget_mode)
        self.fetch = fetch
        # Injectable for the same reason `fetch` is: production leaves this
        # None so collect_layer_choices_for_gateway falls back to the real
        # ui.authcfg.ensure_authcfg_for_gateway (a real QGIS auth-database
        # write). Tests should always override this - going through the
        # real QgsAuthManager in a headless/offscreen session with no
        # master password set blocks waiting for interactive input that
        # can never arrive.
        self.authcfg_provisioner = authcfg_provisioner
        self.choices = []
        # Anything that asks a service runs here, off the interface thread.
        self._bg = BackgroundRunner(self)
        self._build_ui()
        self._load_initial_connection()

    def _transport_for(self, gateway):
        """The injected `fetch` (read at call time), else the API's default
        for the gateway."""
        if self.fetch is not None:
            return self.fetch
        return default_fetch_for(gateway)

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

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        source_row = QHBoxLayout()
        source_row.addWidget(QLabel(self.tr("Connection:")))
        self.connection_manager = ConnectionManager(
            "wmts_wms",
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
        layout.addWidget(self.list_widget)

        self.add_button = QPushButton(self.tr("Add to map"), self)
        self.add_button.clicked.connect(self._on_add_clicked)
        layout.addWidget(self.add_button)

        crs_row = QHBoxLayout()
        crs_row.addWidget(QLabel(self.tr("Export CRS:")))
        # the CRS the exported tiles are written in; not set = the layer's own
        self.export_crs = QgsProjectionSelectionWidget(self)
        self.export_crs.setOptionVisible(
            QgsProjectionSelectionWidget.CrsOption.CrsNotSet, True
        )
        self.export_crs.setNotSetText(self.tr("Same as the layer (no reprojection)"))
        self.export_crs.setCrs(QgsCoordinateReferenceSystem())
        crs_row.addWidget(self.export_crs, 1)
        layout.addLayout(crs_row)

        self.export_button = QPushButton(
            self.tr("Export clipped area as GeoTIFF tiles..."), self
        )
        self.export_button.clicked.connect(self._on_export_clicked)
        layout.addWidget(self.export_button)

        self.status_label = QLabel(self)
        layout.addWidget(self.status_label)

    def _load_initial_connection(self) -> None:
        # ConnectionManager's own constructor already fired connectionChanged
        # once internally, before our slot was connected to it - picked up
        # explicitly here instead, now that the rest of the UI exists.
        self._prefetch_country(self.connection_manager.current_country())
        self._on_connection_changed(self.connection_manager.current_connection())

    def _on_connection_changed(self, source) -> None:
        """Lists the selected gateway's layers. Only the authentication
        configuration (QGIS's own database) is prepared here; the request to
        the service runs in the background, so the window stays usable and a
        newer choice supersedes an older one."""
        self.layer_filter_edit.setText("")
        self.choices = []
        self._apply_layer_filter()
        gateway = self.connection_manager.current_gateway()
        connection_id = self.connection_manager.current_connection_id()
        if source is None or gateway is None or connection_id is None:
            self._bg.cancel("connection")
            return
        self.status_label.setText(self.tr("Loading layers..."))
        errors = []
        ok, authcfg_id = provision_authcfg(
            source, gateway, self.authcfg_provisioner, errors
        )
        if not ok:
            self._bg.cancel("connection")
            self.status_label.setText(
                self.tr("Could not load the layers: {}").format(errors[0])
            )
            return
        api = self._api()

        def done(result):
            session, layers = result
            self.choices = make_layer_choices(
                source, gateway, session, layers, authcfg_id
            )
            self._apply_layer_filter()
            self.status_label.setText(
                self.tr("{} layer(s) found").format(len(self.choices))
            )

        def failed(e):
            _log_exception(f"Could not fetch capabilities from {gateway.base_url!r}", e)
            self.status_label.setText(
                self.tr("Could not load the layers: {}").format(e)
            )

        self._bg.run(
            "connection", lambda: list_session_layers(api, connection_id), done, failed
        )

    def _apply_layer_filter(self) -> None:
        needle = self.layer_filter_edit.text().strip().lower()
        self.list_widget.clear()
        for choice in self.choices:
            if needle and needle not in choice.label.lower():
                continue
            item = QListWidgetItem(choice.label)
            item.setData(Qt.ItemDataRole.UserRole, choice)
            self.list_widget.addItem(item)

    def _on_add_clicked(self) -> None:
        item = self.list_widget.currentItem()
        if item is None:
            return
        choice = item.data(Qt.ItemDataRole.UserRole)
        uri = choice.build_uri()
        # The layer's own name/title, not choice.source_display_name
        # (the connection's own display name, e.g. "IGN (France)") -
        # a real reported bug: every layer added from the same
        # connection was landing in the QGIS layers panel under that
        # one shared, generic name, rather than which specific layer
        # it actually was.
        layer_name = choice.layer_info.title or choice.layer_info.identifier
        with group_scope(choice.source_display_name):
            emit_in_scope(
                lambda: self.addRasterLayer.emit(uri, layer_name, WMS_PROVIDER_KEY)
            )

    def _on_export_clicked(self) -> None:
        """Writes the current map canvas extent as GeoTIFF tiles with a VRT
        over them, reprojected into the selected
        layer's own CRS first - a genuinely different capability from
        Add to map's live connection handoff, ported from a standalone
        script (gateways.wmts_export) confirmed working against real
        IGN WMTS endpoints. Runs in the background (ui.wmts_export_task/
        ui.wmts_export_dialog) so the GDAL commands involved don't
        freeze QGIS's UI."""
        item = self.list_widget.currentItem()
        if item is None:
            QMessageBox.information(
                self,
                self.tr("No layer selected"),
                self.tr("Select a layer first."),
            )
            return
        choice = item.data(Qt.ItemDataRole.UserRole)
        tilematrixset_id, crs = choice.effective_crs_and_tilematrixset()
        if tilematrixset_id is None and choice.layer_info.crs:
            # A plain WMS layer: the export works through GDAL's WMTS
            # driver and needs a tile matrix set.
            QMessageBox.information(
                self,
                self.tr("Not available for WMS layers"),
                self.tr(
                    "Export as GeoTIFF needs a tiled (WMTS) layer. "
                    "Use Add to map for this one."
                ),
            )
            return

        target_crs = QgsCoordinateReferenceSystem(crs)
        if not target_crs.isValid():
            QMessageBox.warning(
                self,
                self.tr("Invalid CRS"),
                self.tr("Could not resolve the layer's CRS ({}).").format(crs),
            )
            return

        canvas = iface.mapCanvas()
        source_crs = canvas.mapSettings().destinationCrs()
        transform = QgsCoordinateTransform(
            source_crs, target_crs, QgsProject.instance()
        )
        try:
            bbox_rect = transform.transformBoundingBox(canvas.extent())
        except Exception as e:
            QMessageBox.warning(
                self,
                self.tr("Could not reproject the current view"),
                self.tr(
                    "The current map view could not be reprojected into "
                    "this layer's CRS ({}): {}"
                ).format(crs, e),
            )
            return
        bbox = (
            bbox_rect.xMinimum(),
            bbox_rect.yMinimum(),
            bbox_rect.xMaximum(),
            bbox_rect.yMaximum(),
        )
        # bbox is now in `crs` - passed to run_modal below as both the
        # bbox itself and, explicitly, as bbox_crs (gateways.wmts_export
        # forwards it to GDAL's own --bbox-crs flag) rather than relying
        # on an implicit assumption that this already matches whatever
        # CRS GDAL itself derives for the WMTS dataset - see that
        # module's own docstring for exactly why that distinction
        # matters here.

        # A chosen output CRS: the area written is the map view expressed in
        # it, taken straight from the canvas (going through the layer's CRS
        # first would widen it twice). The size estimates below stay in the
        # layer's CRS, whose resolutions they use.
        export_bbox, export_bbox_crs, dst_crs = bbox, crs, None
        chosen = self.export_crs.crs()
        if chosen.isValid() and chosen != target_crs:
            dst_crs = gdal_crs(chosen)
            try:
                rect = QgsCoordinateTransform(
                    source_crs, chosen, QgsProject.instance()
                ).transformBoundingBox(canvas.extent())
            except Exception as e:
                QMessageBox.warning(
                    self,
                    self.tr("Could not reproject the current view"),
                    self.tr(
                        "The current map view could not be reprojected into "
                        "the export CRS ({}): {}"
                    ).format(chosen.authid(), e),
                )
                return
            export_bbox = (
                rect.xMinimum(),
                rect.yMinimum(),
                rect.xMaximum(),
                rect.yMaximum(),
            )
            export_bbox_crs = dst_crs

        # When a layer's tilematrixset declares more than one real zoom
        # level, let the user pick one directly - each shown with its
        # own estimated size for the current view - rather than only
        # ever warning about the single finest level. Picking a coarser
        # level genuinely constrains what GDAL fetches (passed through
        # as its own tilematrix= parameter), not just a smaller estimate
        # followed by downsampling the same full-resolution fetch. A
        # tilematrixset with only one level (or none parseable) falls
        # back to the simpler threshold-only warning, reusing the same
        # size-warning setting already configured for downloads.
        tilematrixset_info = (
            choice.tilematrixsets.get(tilematrixset_id) if tilematrixset_id else None
        )
        chosen_tilematrix: Optional[str] = None
        if tilematrixset_info and len(tilematrixset_info.levels) > 1:
            chosen_tilematrix = choose_zoom_level(self, tilematrixset_info.levels, bbox)
            if chosen_tilematrix is None:
                return
        elif tilematrixset_info and tilematrixset_info.finest_resolution:
            estimate = estimate_export_size(bbox, tilematrixset_info.finest_resolution)
            if pipeline.exceeds_size_warning_threshold(
                estimate.raw_bytes, sigate_settings.get_size_warning_threshold_bytes()
            ):
                size_gb = estimate.raw_bytes / 1024**3
                proceed = QMessageBox.question(
                    self,
                    self.tr("Large export"),
                    self.tr(
                        "The current map view, at this layer's finest "
                        "available resolution, is approximately {} x {} "
                        "pixels (~{:.1f} GB uncompressed). The actual file "
                        "will likely be smaller once compressed, but this "
                        "may take a long time and use significant disk "
                        "space during the export. Continue?"
                    ).format(estimate.width_px, estimate.height_px, size_gb),
                )
                if proceed != QMessageBox.StandardButton.Yes:
                    return

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export clipped area as GeoTIFF tiles"),
            "",
            self.tr("Virtual raster over GeoTIFF tiles (*.vrt)"),
        )
        if not out_path:
            return
        if out_path.lower().endswith((".tif", ".tiff")):
            out_path = out_path.rsplit(".", 1)[0]
        if not out_path.lower().endswith(".vrt"):
            out_path += ".vrt"

        gateway = self.connection_manager.current_gateway()
        gdal_config = []
        if gateway.auth.kind == "apikey_header" and gateway.auth.header_name:
            # GDAL's own HTTP-header mechanism, not QGIS's authcfg - this
            # module shells out to GDAL's CLI tools directly rather than
            # going through QGIS's own provider, the same reasoning
            # already applied to this tab's capabilities-listing fetch.
            gdal_config = build_gdal_http_headers_config(
                gateway.auth.header_name, gateway.auth.value or ""
            )

        # Colocated with the output file itself, not the QGIS profile's
        # settings directory - a hidden, out-of-the-way location the
        # user doesn't see or control. Next to the output is guaranteed
        # writable, since the user just chose it as a save location, and
        # visible rather than hidden. This does give up reusing one cached definition across
        # exports saved to different output directories - accepted,
        # since predictability and not writing into a location the user
        # didn't choose matters more for a single interactive export
        # action.
        def_filename = wmts_def_cache_filename(
            choice.layer_info.identifier,
            tilematrixset_id or "",
            choice.layer_info.default_style,
            tilematrix=chosen_tilematrix,
        )
        def_path = str(Path(out_path).parent / def_filename)

        succeeded, exception, was_cancelled = run_modal(
            self,
            def_path=def_path,
            caps_url=gateway.base_url,
            gdal_config=gdal_config,
            max_connections=2,
            layer=choice.layer_info.identifier,
            tilematrixset=tilematrixset_id or "",
            style=choice.layer_info.default_style,
            bbox=export_bbox,
            bbox_crs=export_bbox_crs,
            dst_crs=dst_crs,
            tilematrix=chosen_tilematrix,
            out_path=out_path,
        )

        if not succeeded:
            if was_cancelled:
                self.status_label.setText(self.tr("Export cancelled."))
            else:
                QMessageBox.warning(
                    self,
                    self.tr("Export failed"),
                    self.tr("Could not export the clipped area: {}").format(exception),
                )
            return

        self.status_label.setText(
            self.tr("Exported: {} (tiles in {})").format(
                out_path, tiles_folder(out_path).name
            )
        )
        with group_scope(choice.source_display_name):
            emit_in_scope(
                lambda: self.addRasterLayer.emit(out_path, Path(out_path).stem, "gdal")
            )
