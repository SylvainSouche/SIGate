"""
ui.wmts_export_task - runs gateways.wmts_export's ensure_wmts_def +
export_wmts_tiles as a real QgsTask, so writing the tiles doesn't block
QGIS's UI thread - the same reason ui.download_task exists for downloads.

Cancelling stops before the next tile: a GDAL command already running is
left to finish (gateways.wmts_export runs it with subprocess.run), and
nothing of a cancelled export is kept.

logMessage is emitted for every GDAL command (also logged to QgsMessageLog's
"SIGate" tab) and progressed after every tile. Both are real Qt signals, not
plain callbacks from the worker thread, since the owning dialog updates
widgets from them, which is only safe through Qt's cross-thread delivery.
"""

from typing import List, Optional, Tuple

from qgis.core import QgsTask
from qgis.PyQt.QtCore import pyqtSignal

from sigate.gateways import wmts_export


class WmtsExportTask(QgsTask):
    finishedExport = pyqtSignal()
    logMessage = pyqtSignal(str)
    progressed = pyqtSignal(int, int)  # tiles done, tiles in all

    def __init__(
        self,
        def_path: str,
        caps_url: str,
        gdal_config: List[str],
        max_connections: int,
        layer: str,
        tilematrixset: str,
        style: Optional[str],
        bbox: Tuple[float, float, float, float],
        out_path: str,
        bbox_crs: Optional[str] = None,
        tilematrix: Optional[str] = None,
        creation_options: Optional[List[str]] = None,
        dst_crs: Optional[str] = None,
    ) -> None:
        super().__init__("SIGate WMTS export", QgsTask.Flag.CanCancel)
        self._def_path = def_path
        self._caps_url = caps_url
        self._gdal_config = gdal_config
        self._max_connections = max_connections
        self._layer = layer
        self._tilematrixset = tilematrixset
        self._style = style
        self._bbox = bbox
        self._bbox_crs = bbox_crs
        self._tilematrix = tilematrix
        self._out_path = out_path
        self._creation_options = creation_options
        self._dst_crs = dst_crs
        self.exception: Optional[Exception] = None
        self.stopped = False  # cancelled before the export was complete
        self.result: Optional[wmts_export.TileExport] = None

    def _log(self, message: str) -> None:
        self.logMessage.emit(message)
        from qgis.core import Qgis, QgsMessageLog

        QgsMessageLog.logMessage(message, "SIGate", Qgis.MessageLevel.Info)

    def run(self) -> bool:
        try:
            source = wmts_export.ensure_wmts_def(
                self._def_path,
                self._caps_url,
                self._gdal_config,
                self._max_connections,
                self._layer,
                self._tilematrixset,
                style=self._style,
                tilematrix=self._tilematrix,
                log=self._log,
            )
            if self.isCanceled():
                self.stopped = True
                return False
            self.result = wmts_export.export_wmts_tiles(
                source,
                self._bbox,
                self._out_path,
                bbox_crs=self._bbox_crs,
                dst_crs=self._dst_crs,
                creation_options=self._creation_options,
                gdal_config=self._gdal_config,
                progress=self.progressed.emit,
                should_continue=lambda: not self.isCanceled(),
                log=self._log,
            )
        except wmts_export.ExportCancelled:
            self.stopped = True
            return False
        except Exception as e:  # noqa: BLE001 - reported via .exception, not raised here
            self.exception = e
            return False
        return True

    def finished(self, result: bool) -> None:
        # Called on the main thread by QGIS's task manager once run()
        # returns - safe to touch Qt widgets from a slot connected to
        # this signal, unlike anything called directly from run() itself.
        self.finishedExport.emit()
