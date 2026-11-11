"""The interface must never wait for a service. These tests run the tabs with
real worker threads (the rest of the suite runs the same code synchronously)
and a service that is held back on purpose."""

import threading
import time

import pytest


def wait_until(condition, timeout=5.0):
    """Lets the Qt event loop deliver queued results until `condition()`."""
    from qgis.PyQt.QtCore import QCoreApplication

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    QCoreApplication.processEvents()
    return condition()


@pytest.fixture
def threaded(qgis_app):
    from sigate.qgis_adapter import BackgroundRunner

    BackgroundRunner.synchronous_default = False
    yield
    BackgroundRunner.synchronous_default = True


# ------------------------------------------------------------- the runner


def test_the_runner_returns_at_once_and_delivers_on_the_ui_thread(threaded):
    from sigate.qgis_adapter import BackgroundRunner

    gate = threading.Event()
    seen = {}
    runner = BackgroundRunner()

    def work():
        seen["worker"] = threading.current_thread()
        gate.wait(5)
        return 42

    def done(result):
        seen["result"] = result
        seen["delivered_on"] = threading.current_thread()

    started = time.monotonic()
    runner.run("k", work, done)
    assert time.monotonic() - started < 0.5
    assert runner.busy("k") and "result" not in seen
    gate.set()
    assert wait_until(lambda: "result" in seen)
    assert seen["result"] == 42
    assert seen["worker"] is not threading.main_thread()
    assert seen["delivered_on"] is threading.main_thread()
    assert not runner.busy("k")


def test_a_newer_call_supersedes_an_older_one_with_the_same_key(threaded):
    from sigate.qgis_adapter import BackgroundRunner

    release_old = threading.Event()
    got = []
    runner = BackgroundRunner()
    runner.run("k", lambda: (release_old.wait(5), "old")[1], got.append)
    runner.run("k", lambda: "new", got.append)
    assert wait_until(lambda: got == ["new"])
    release_old.set()
    time.sleep(0.2)
    wait_until(lambda: False, timeout=0.2)
    assert got == ["new"]  # the slow, older answer was dropped


def test_different_keys_do_not_supersede_each_other(threaded):
    from sigate.qgis_adapter import BackgroundRunner

    got = []
    runner = BackgroundRunner()
    runner.run("a", lambda: 1, got.append)
    runner.run("b", lambda: 2, got.append)
    assert wait_until(lambda: sorted(got) == [1, 2])


def test_errors_reach_on_error_and_a_cancelled_call_delivers_nothing(threaded):
    from sigate.qgis_adapter import BackgroundRunner

    errors, got = [], []
    runner = BackgroundRunner()

    def boom():
        raise OSError("down")

    runner.run("k", boom, got.append, errors.append)
    assert wait_until(lambda: len(errors) == 1)
    assert isinstance(errors[0], OSError) and got == []
    gate = threading.Event()
    runner.run("c", lambda: (gate.wait(5), 1)[1], got.append)
    runner.cancel("c")
    gate.set()
    wait_until(lambda: False, timeout=0.3)
    assert got == []


def test_synchronous_mode_runs_inline():
    pytest.importorskip("qgis.core")
    from sigate.qgis_adapter import BackgroundRunner

    got = []
    BackgroundRunner(synchronous=True).run("k", lambda: 7, got.append)
    assert got == [7]
    errors = []

    def boom():
        raise ValueError("x")

    BackgroundRunner(synchronous=True).run("k", boom, got.append, errors.append)
    assert isinstance(errors[0], ValueError)


# ---------------------------------------------------------------- the tabs


def test_the_wfs_tab_opens_while_the_service_is_still_answering(threaded):
    from sigate.tests.test_wfs_widget import _capabilities_xml, _make_widget

    gate = threading.Event()

    def slow(url):
        gate.wait(10)
        return _capabilities_xml()

    started = time.monotonic()
    widget = _make_widget(None, fetch=slow)
    assert time.monotonic() - started < 1.0  # building the tab did not wait
    assert "Loading" in widget.status_label.text()
    assert widget.list_widget.count() == 0
    # the window is alive: events are processed, widgets can be used
    widget.layer_filter_edit.setText("dal")
    gate.set()
    assert wait_until(lambda: widget.list_widget.count() > 0)
    assert "feature type" in widget.status_label.text()


def test_the_wfs_tab_keeps_the_newest_choice_when_an_old_answer_comes_late(threaded):
    from sigate.tests.test_wfs_widget import _make_widget

    gate = threading.Event()
    first = {}

    def caps(name):
        return (
            '<wfs:WFS_Capabilities xmlns:wfs="http://www.opengis.net/wfs/2.0">'
            "<wfs:FeatureTypeList><wfs:FeatureType><wfs:Name>%s</wfs:Name>"
            "<wfs:Title>%s</wfs:Title></wfs:FeatureType></wfs:FeatureTypeList>"
            "</wfs:WFS_Capabilities>" % (name, name)
        ).encode()

    claim = threading.Lock()
    started = threading.Event()

    def fetch(url):
        with claim:
            first.setdefault("url", url)
        if url == first["url"]:
            started.set()
            gate.wait(10)
            return caps("OLD_LAYER")
        return caps("NEW_LAYER")

    widget = _make_widget(None, fetch=fetch)  # connection A: held back
    combo = widget.connection_manager.combo
    assert combo.count() > 1
    # A's request must be under way before B is chosen: its thread may start
    # late, and the held-back request must be A's, not B's.
    assert started.wait(10)
    combo.setCurrentIndex(1)  # connection B: answers at once
    assert wait_until(lambda: widget.list_widget.count() == 1)
    assert "NEW_LAYER" in widget.list_widget.item(0).text()
    gate.set()  # A finally answers
    wait_until(lambda: False, timeout=0.4)
    assert widget.list_widget.count() == 1
    assert "NEW_LAYER" in widget.list_widget.item(0).text()


def test_a_query_runs_in_the_background_and_is_dropped_if_the_layer_changes(threaded):
    from sigate.tests.test_wfs_widget import _capabilities_xml, _make_widget

    gate = threading.Event()
    calls = []

    def fetch(url):
        if "GetFeature" in url:
            calls.append(url)
            gate.wait(10)
            return b"wkt_geom\tname\nPolygon ((1 2, 3 4))\tROW\n"
        return _capabilities_xml()

    widget = _make_widget(None, fetch=fetch)
    assert wait_until(lambda: widget.list_widget.count() == 2)
    widget.list_widget.setCurrentRow(0)
    started = time.monotonic()
    widget._on_query_clicked()
    assert time.monotonic() - started < 1.0
    assert widget.page_label.text() == "Querying..."
    widget.list_widget.setCurrentRow(1)  # another layer while the query is under way
    gate.set()
    wait_until(lambda: False, timeout=0.4)
    assert widget.query_rows == []  # the late answer was for the other layer
    assert widget.page_label.text() == "Not queried yet"


def test_the_arcgis_tab_reads_a_layer_without_blocking(threaded):
    from sigate.tests import test_arcgis_rest_widget as t

    gate = threading.Event()
    base = t._make_fetch()

    def fetch(url):
        if url.split("?")[0].endswith("/6"):  # the layer's own description
            gate.wait(10)
        return base(url)

    from qgis.PyQt.QtCore import Qt

    from sigate.ui.arcgis_rest_widget import ArcGisRestSourceSelectWidget

    widget = ArcGisRestSourceSelectWidget(None, Qt.WindowType(0), fetch=fetch)
    assert wait_until(lambda: widget.list_widget.count() > 0)
    row = next(
        i
        for i in range(widget.list_widget.count())
        if widget.list_widget.item(i).data(256) == 6
    )
    started = time.monotonic()
    widget.list_widget.setCurrentRow(row)
    assert time.monotonic() - started < 1.0
    assert widget.layer_detail is None and "Reading" in widget.status_label.text()
    gate.set()
    assert wait_until(lambda: widget.layer_detail is not None)
    assert "field" in widget.layer_info_label.text()


def test_the_bulk_tab_loads_and_pages_in_the_background(threaded):
    from qgis.PyQt.QtCore import Qt

    from sigate.ui.bulk_listing_widget import BulkListingSourceSelectWidget

    gate = threading.Event()

    def feed(page):
        return (
            '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:gpf_dl="http://x" '
            'gpf_dl:page="%d" gpf_dl:pagesize="1" gpf_dl:pagecount="2" gpf_dl:totalentries="2">'
            "<entry><title>Entry %d</title><id>e</id>"
            '<link href="https://x/d/e%d.tif" type="image/tiff"/></entry></feed>'
        ) % (page, page, page)

    def fetch(url):
        gate.wait(10)
        return (feed(2) if "page=2" in url else feed(1)).encode()

    started = time.monotonic()
    widget = BulkListingSourceSelectWidget(None, Qt.WindowType(0), fetch=fetch)
    assert time.monotonic() - started < 1.0
    assert widget.current_entries == []
    gate.set()
    assert wait_until(lambda: len(widget.current_entries) == 1)
    gate.clear()
    started = time.monotonic()
    widget._next_page()
    assert time.monotonic() - started < 1.0
    assert not widget.next_page_button.isEnabled()  # no second click while loading
    gate.set()
    assert wait_until(lambda: widget.current_page == 2)
    assert widget.current_entries[0].title == "Entry 2"
