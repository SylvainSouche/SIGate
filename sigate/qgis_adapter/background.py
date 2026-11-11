"""
qgis_adapter.background - doing slow work (network requests) off the user
interface thread, and handing the result back on it.

    runner = BackgroundRunner(parent_widget)
    runner.run("layers", lambda: session.layers(), on_done=show, on_error=report)

`work` runs on a worker thread and must not touch Qt or QGIS objects (the API
and the controllers' fetch steps are written for that). `on_done(result)` and
`on_error(exception)` run on the user interface thread.

Each call has a `key`. Starting a call with a key that is already running
supersedes the older one: the older work is allowed to finish (a request
cannot be cut half way), but its result is dropped, so a slow answer to an
earlier choice never overwrites the answer to a later one.

In synchronous mode (tests, scripts) `work` runs inline and the callbacks are
called before `run` returns.
"""

import threading
from typing import Callable, Dict, Optional

from qgis.PyQt.QtCore import QObject, pyqtSignal


class BackgroundRunner(QObject):
    """Runs functions on worker threads and delivers their results on the
    thread this object lives in (the user interface thread)."""

    # Process-wide default for new runners; the test suite switches it on.
    synchronous_default = False

    _finished = pyqtSignal(str, int, object, object)  # key, ticket, result, error

    def __init__(self, parent=None, synchronous: Optional[bool] = None) -> None:
        super().__init__(parent)
        self.synchronous = (
            self.synchronous_default if synchronous is None else synchronous
        )
        self._lock = threading.Lock()
        self._latest: Dict[str, int] = {}
        self._callbacks: Dict[int, tuple] = {}
        self._tickets = 0
        self._finished.connect(self._deliver)

    def run(
        self,
        key: str,
        work: Callable[[], object],
        on_done: Callable[[object], None],
        on_error: Optional[Callable[[Exception], None]] = None,
    ) -> int:
        """Starts `work`; returns its ticket. A call with the same `key` that
        is still running is superseded: its result will be dropped."""
        with self._lock:
            self._tickets += 1
            ticket = self._tickets
            self._latest[key] = ticket
            self._callbacks[ticket] = (on_done, on_error)
        if self.synchronous:
            try:
                result, error = work(), None
            except Exception as e:  # reported through on_error, as in a thread
                result, error = None, e
            self._deliver(key, ticket, result, error)
            return ticket
        threading.Thread(
            target=self._work,
            args=(key, ticket, work),
            name=f"sigate-{key}",
            daemon=True,
        ).start()
        return ticket

    def busy(self, key: str) -> bool:
        """True while the latest call with this key has not been delivered."""
        with self._lock:
            ticket = self._latest.get(key)
            return ticket is not None and ticket in self._callbacks

    def cancel(self, key: str) -> None:
        """Drops the result of the latest call with this key (the work itself
        runs to its end)."""
        with self._lock:
            ticket = self._latest.pop(key, None)
            if ticket is not None:
                self._callbacks.pop(ticket, None)

    def _work(self, key: str, ticket: int, work: Callable[[], object]) -> None:
        try:
            result, error = work(), None
        except Exception as e:
            result, error = None, e
        try:
            self._finished.emit(key, ticket, result, error)
        except RuntimeError:
            pass  # the widget that asked is gone: nobody wants the result

    def _deliver(self, key: str, ticket: int, result, error) -> None:
        with self._lock:
            callbacks = self._callbacks.pop(ticket, None)
            current = self._latest.get(key) == ticket
        if callbacks is None or not current:
            return  # superseded or cancelled: drop it
        on_done, on_error = callbacks
        if error is not None:
            if on_error is not None:
                on_error(error)
        else:
            on_done(result)
