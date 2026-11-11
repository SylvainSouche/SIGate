"""
api.prefetch - loading the listings of many connections in the background,
so that opening one later finds it ready.

How it behaves towards the services and the caller:

- One bounded pool of daemon threads serves every job; requests to one host
  go one at a time (parallel requests get rate-limited or reset), with a
  short pause between two on the same host; different hosts go in parallel.
- Starting a new job cancels the previous one: what it still had queued is
  dropped at once, a request already on the wire is left to finish (cutting
  it would only waste the server's work), and the new job's requests queue
  behind it in the same pool.
- A foreground call for something in flight waits for it instead of asking
  the service again (see Session).

# @impl 0f87-6af2-0912-664f
"""

import threading
from collections import deque
from typing import Callable, Dict, List, Optional, Sequence
from urllib.parse import urlsplit

DEFAULT_WORKERS = 4
DEFAULT_PAUSE = 0.2  # seconds between two background requests to one host


def _host(url: str) -> str:
    return (urlsplit(url).netloc or url).lower()


def _interleave(ids_hosts):
    """Order (id, host) so that consecutive items are on different hosts when
    possible: one slow host does not hold the others back."""
    by_host: Dict[str, deque] = {}
    for item in ids_hosts:
        by_host.setdefault(item[1], deque()).append(item)
    order, queues = [], list(by_host.values())
    while queues:
        for q in list(queues):
            order.append(q.popleft())
            if not q:
                queues.remove(q)
    return order


class PrefetchJob:
    """A running (or finished) background load. Thread-safe."""

    def __init__(self, ids: Sequence[str], dispatcher: "Dispatcher" = None):
        self.ids: List[str] = list(ids)
        self._dispatcher = dispatcher
        self._cancel = threading.Event()
        self._lock = threading.Lock()
        self._finished = threading.Event()
        self.ready: List[str] = []  # loaded (or already was)
        self.failed: Dict[str, str] = {}  # id -> why
        self.skipped: List[str] = []  # dropped by cancel
        if not self.ids:
            self._finished.set()

    def cancel(self) -> None:
        """Drops what is still queued; a request in flight finishes."""
        self._cancel.set()
        if self._dispatcher is not None:
            self._dispatcher.drop(self)

    @property
    def cancelled(self) -> bool:
        """True once cancel() was called."""
        return self._cancel.is_set()

    @property
    def finished(self) -> bool:
        """True when every connection of the job is ready, failed or skipped."""
        return self._finished.is_set()

    def wait(self, timeout: Optional[float] = None) -> bool:
        """Blocks until the job is over; False if the timeout came first."""
        return self._finished.wait(timeout)

    def _record(self, kind: str, connection_id: str, why: str = "") -> None:
        with self._lock:
            if kind == "ready":
                self.ready.append(connection_id)
            elif kind == "failed":
                self.failed[connection_id] = why
            else:
                self.skipped.append(connection_id)
            if len(self.ready) + len(self.failed) + len(self.skipped) >= len(self.ids):
                self._finished.set()


class Dispatcher:
    """The queue and the bounded set of worker threads behind an API's
    prefetch jobs. Workers exist only while there is something queued."""

    def __init__(self, api, pause: float = DEFAULT_PAUSE):
        self._api = api
        self.pause = pause
        self._lock = threading.Lock()
        self._pending: deque = deque()  # (job, connection id, host, on_each)
        self._alive = 0

    def submit(
        self,
        ids_hosts,
        workers: int = DEFAULT_WORKERS,
        on_each: Optional[Callable[[str, bool], None]] = None,
        first: Sequence[str] = (),
    ) -> PrefetchJob:
        """Queues (connection id, host) pairs behind what is already queued
        and returns the job at once. `first` ids go to the front of this
        job. `on_each(connection_id, ok)` runs on a worker thread after each
        one: do not touch a user interface from it."""
        ordered = _interleave(ids_hosts)
        ordered.sort(key=lambda item: item[0] not in first)  # stable
        job = PrefetchJob([i for i, _h in ordered], self)
        with self._lock:
            for connection_id, host in ordered:
                self._pending.append((job, connection_id, host, on_each))
            wanted = min(max(1, workers), len(self._pending))
            while self._alive < wanted:
                self._alive += 1
                threading.Thread(
                    target=self._work, name="sigate-prefetch", daemon=True
                ).start()
        return job

    def drop(self, job: PrefetchJob) -> None:
        """Removes a job's queued requests and counts them as skipped; requests already running are not touched."""
        with self._lock:
            kept = deque()
            dropped = []
            for entry in self._pending:
                (dropped if entry[0] is job else kept).append(entry)
            self._pending = kept
        for _job, connection_id, _host_, _cb in dropped:
            job._record("skipped", connection_id)

    def _next(self):
        with self._lock:
            if not self._pending:
                self._alive -= 1
                return None
            return self._pending.popleft()

    def _work(self) -> None:
        while True:
            entry = self._next()
            if entry is None:
                return
            job, connection_id, host, on_each = entry
            ok = False
            try:
                session = self._api.session(connection_id)
                with self._api._host_lock(host):
                    if job.cancelled:
                        job._record("skipped", connection_id)
                        continue
                    session.prefetch()
                    # be courteous: a breath before the next request here
                    if self.pause:
                        job._cancel.wait(self.pause)
                job._record("ready", connection_id)
                ok = True
            except Exception as e:  # a failed service must not stop the others
                job._record("failed", connection_id, str(e))
            if on_each:
                try:
                    on_each(connection_id, ok)
                except Exception:
                    pass
