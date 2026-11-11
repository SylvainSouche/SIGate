"""
sigate.qgis_adapter - the only part of SIGate's service layer that touches
QGIS. It turns the API's plain answers into QGIS objects (layers in the
project, canvas extents, network requests) and is what the interface and
any other QGIS plugin call. Import it only inside QGIS; sigate.api and
sigate.controllers never need it.

# @impl 0f87-6af2-0912-664f
"""

from pathlib import Path
from typing import Optional

from ..api.core import SigateApi
from .background import BackgroundRunner
from .canvas import canvas_bbox, canvas_bbox_in, canvas_extent_wkt
from .groups import emit_in_scope, group_scope
from .layers import LayerNotValid, add_to_project, make_layer
from .network import qgis_fetch, qgis_fetch_factory


def make_api(
    data_dir: Optional[Path] = None,
    use_qgis_network: bool = False,
    fetch=None,
    fetch_factory=None,
    cache_ttl: Optional[float] = 0,
) -> SigateApi:
    """A SigateApi wired to this QGIS profile: its user connections folder,
    and optionally QGIS's network stack (proxy and certificates). `fetch`
    or `fetch_factory` replace the transport (tests, caches). `cache_ttl`:
    how long session() keeps a connected service (0 = not at all)."""
    if data_dir is None:
        from ..ui.settings import get_sigate_data_dir

        data_dir = get_sigate_data_dir()
    if fetch_factory is None and fetch is None and use_qgis_network:
        fetch_factory = qgis_fetch_factory
    return SigateApi(
        data_dir, fetch=fetch, fetch_factory=fetch_factory, cache_ttl=cache_ttl
    )


SHARED_CACHE_SECONDS = 15 * 60
_shared: Optional[SigateApi] = None


def shared_api() -> SigateApi:
    """The one API the interface's tabs share, with a cache: a service
    listed once (or loaded ahead by prefetch) is not asked for again for
    fifteen minutes, whichever tab or dialog opens it. Another plugin may
    use it too, to share the same cache."""
    global _shared
    if _shared is None:
        _shared = make_api(cache_ttl=SHARED_CACHE_SECONDS)
    from ..ui.settings import get_locale

    _shared.lang = get_locale()
    return _shared


def set_shared_api(api: Optional[SigateApi]) -> None:
    """Replaces (or with None, drops) the shared API: for tests, and for a
    host that wants its own transport."""
    global _shared
    if _shared is not None and _shared is not api:
        _shared.clear_cache()
    _shared = api


__all__ = [
    "BackgroundRunner",
    "LayerNotValid",
    "add_to_project",
    "canvas_bbox",
    "canvas_bbox_in",
    "canvas_extent_wkt",
    "emit_in_scope",
    "group_scope",
    "make_api",
    "set_shared_api",
    "shared_api",
    "make_layer",
    "qgis_fetch",
    "qgis_fetch_factory",
]
