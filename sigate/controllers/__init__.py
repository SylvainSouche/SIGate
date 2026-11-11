"""
sigate.controllers - what each tab of the interface does, with no Qt and no
QGIS. A controller holds the state of a tab (the selected layer, the active
filter, the page being looked at) and works through sigate.api; a view only
shows its state and forwards the user's clicks. The same controller serves a
script, a test or another front end.

# @impl 0f87-6af2-0912-664f
"""

from .bulk import BulkBrowser
from .coverage import human_size
from .features import AddRequest, FeatureBrowser, FetchedPage, QueryPlan, resolve_filter

__all__ = [
    "AddRequest",
    "BulkBrowser",
    "FeatureBrowser",
    "FetchedPage",
    "QueryPlan",
    "human_size",
    "resolve_filter",
]
