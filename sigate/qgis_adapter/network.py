"""
qgis_adapter.network - fetching through QGIS's own network stack, so a
call made from QGIS follows the user's proxy, certificate and
authentication settings instead of the plain Python defaults.
"""

from typing import Callable, Optional

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

from ..sources.store import GatewayConfig


def qgis_fetch(
    url: str, authcfg: Optional[str] = None, headers: Optional[dict] = None
) -> bytes:
    """GET `url` through QGIS; raises OSError on failure (the gateways turn
    that into their own errors)."""
    request = QNetworkRequest(QUrl(url))
    for key, value in (headers or {}).items():
        request.setRawHeader(key.encode(), str(value).encode())
    blocking = QgsBlockingNetworkRequest()
    if authcfg:
        blocking.setAuthCfg(authcfg)
    error = blocking.get(request)
    if error != QgsBlockingNetworkRequest.ErrorCode.NoError:
        raise OSError(f"{url}: {blocking.errorMessage()}")
    return bytes(blocking.reply().content())


def qgis_fetch_factory(
    gateway: GatewayConfig,
) -> Optional[Callable[[str], bytes]]:
    """A fetch for one gateway, carrying its API-key header when it has
    one. Pass as SigateApi(fetch_factory=qgis_fetch_factory)."""
    headers = None
    if gateway.auth.kind == "apikey_header" and gateway.auth.header_name:
        headers = {gateway.auth.header_name: gateway.auth.value or ""}
    return lambda url: qgis_fetch(url, headers=headers)
