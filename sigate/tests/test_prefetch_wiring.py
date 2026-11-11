"""The interface and the background cache: a country switch loads that
country's services ahead of time, and a tab opened later uses what is
there. Runs in a real (headless) QGIS application with a fake network."""

import threading

import pytest

from sigate.tests.test_controllers import Wire


class CountingWire(Wire):
    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()

    def __call__(self, url):
        with self.lock:
            self.urls.append(url)
        low = url.lower()
        if "wfs" in low and "getcapabilities" in low:
            return super().__call__(url)
        raise OSError("not served by this fake")


@pytest.fixture
def shared(qgis_app):
    from sigate.qgis_adapter import make_api, set_shared_api

    wire = CountingWire()
    api = make_api(fetch=wire, cache_ttl=60)
    api.prefetch_pause = 0
    api.prefetch_enabled = True
    set_shared_api(api)
    yield api, wire
    set_shared_api(None)


def _pick_country(widget, country):
    combo = widget.connection_manager.country_combo
    combo.setCurrentIndex(combo.findText(country))


def test_switching_country_loads_its_services_ahead_of_time(shared):
    from qgis.PyQt.QtCore import Qt

    from sigate.ui.wfs_widget import WfsSourceSelectWidget

    api, wire = shared
    widget = WfsSourceSelectWidget(None, Qt.WindowType(0))  # no injected fetch
    _pick_country(widget, "Slovenia")
    job = api._job
    assert job is not None and job.wait(10)
    wfs_ids = (
        [
            c.id
            for c in api.connections(country="Slovenia", protocols=None)
            if c.protocol == "wfs"
        ]
        if False
        else [c.id for c in api.connections(country="Slovenia") if c.protocol == "wfs"]
    )
    assert wfs_ids, "the seed has a Slovenian WFS"
    assert all(api.cache_state(i) == "ready" for i in wfs_ids)
    before = len(wire.urls)
    # the tab now finds the listing in the cache: no request
    widget.connection_manager._emit_current()
    assert len(wire.urls) == before
    assert widget.feature_types


def test_switching_country_again_drops_the_old_queue(shared):
    from qgis.PyQt.QtCore import Qt

    from sigate.ui.wfs_widget import WfsSourceSelectWidget

    api, _wire = shared
    widget = WfsSourceSelectWidget(None, Qt.WindowType(0))
    _pick_country(widget, "Germany")
    first = api._job
    _pick_country(widget, "Slovenia")
    assert first.cancelled and api._job is not first
    assert api._job.wait(10)


def test_all_countries_loads_nothing_ahead(shared):
    from qgis.PyQt.QtCore import Qt

    from sigate.ui.wfs_widget import WfsSourceSelectWidget

    api, _wire = shared
    WfsSourceSelectWidget(None, Qt.WindowType(0))
    assert api._job is None  # the tab loads only its own first connection


def test_a_tab_with_an_injected_transport_never_uses_the_shared_cache(shared):
    from qgis.PyQt.QtCore import Qt

    from sigate.ui.wfs_widget import WfsSourceSelectWidget

    api, _wire = shared
    widget = WfsSourceSelectWidget(None, Qt.WindowType(0), fetch=lambda url: b"")
    _pick_country(widget, "Slovenia")
    assert api._job is None


def test_editing_a_connection_forgets_its_cached_listing(shared, tmp_path):
    from sigate.ui.connection_manager import ConnectionManager

    api, _wire = shared
    api.session("ign_fr:wfs:0")
    assert "ign_fr:wfs:0" in [k[0] for k in api._sessions]
    ConnectionManager._forget("ign_fr")
    assert "ign_fr:wfs:0" not in [k[0] for k in api._sessions]
