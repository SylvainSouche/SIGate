"""
ui.wcs_provider - registers SIGate's WCS category in QGIS's Data Source
Manager.
"""

from qgis.gui import QgsAbstractDataSourceWidget, QgsSourceSelectProvider
from qgis.PyQt.QtGui import QIcon

from .icons import plugin_icon
from .wcs_widget import WcsSourceSelectWidget

PROVIDER_KEY = "sigate_wcs"


class WcsSourceSelectProvider(QgsSourceSelectProvider):
    def providerKey(self) -> str:
        return PROVIDER_KEY

    def text(self) -> str:
        return "SIGate WCS"

    def toolTip(self) -> str:
        return "Browse WCS coverages (rasters of data), download a piece as GeoTIFF and add it to the map"

    def icon(self) -> QIcon:
        return plugin_icon()

    def ordering(self) -> int:
        return 30004

    def createDataSourceWidget(
        self, parent, fl, widget_mode
    ) -> QgsAbstractDataSourceWidget:
        return WcsSourceSelectWidget(parent, fl, widget_mode)
