"""
controllers.bulk - browsing a file listing (Atom feed, STAC collection,
Geonorge catalog) the way the Bulk tab does: open a listing, page through
it, go back, filter the page or every page, descend into a folder, and say
which files the selected entries stand for.

# @impl 0f87-6af2-0912-664f
"""

from typing import List, Optional, Sequence

from ..api.browse import FileEntry, Listing
from ..api.core import Session


class BulkBrowser:
    """Browsing a file listing (Atom feed, STAC collection, Geonorge catalog) the way the Bulk tab does: open a page, go to the next or previous, go back, descend into a folder, filter the page or every page, and ask which files the selected entries stand for. Holds the state; a view only shows it.

    browser = BulkBrowser(api.session("ign_fr:atom:0"))
    browser.open_start()
    browser.entries           # FileEntry list of the page
    items = browser.download_plan(browser.selected([0, 2]))
    """

    def __init__(self, session: Optional[Session] = None):
        self.session = session
        self.history: List[str] = []
        self.current_url: Optional[str] = None
        self.page = 1
        self.page_count: Optional[int] = None
        self.total: Optional[int] = None
        self.title = ""
        self.entries: List[FileEntry] = []  # what is shown
        self.page_entries: List[FileEntry] = []  # the raw current page
        self.filtered_mode = False  # entries come from a search over every page

    # --------------------------------------------------------- navigation

    @property
    def start_url(self) -> str:
        """Where browsing starts for this connection."""
        return self.session.entry_url()

    def fetch(self, url: str, page: int = 1) -> Listing:
        """Asks the service for a page of a listing. Changes nothing: safe on
        a worker thread."""
        return self.session.browse(url, page)

    def apply(
        self, listing: Listing, url: str, page: int = 1, push_history: bool = True
    ) -> Listing:
        """Makes a fetched page the current one."""
        if push_history and self.current_url and self.current_url != url:
            self.history.append(self.current_url)
        self.current_url = url
        self.page = page
        self.page_count = listing.page_count
        self.total = listing.total
        self.title = listing.title
        self.page_entries = list(listing.entries)
        self.entries = list(listing.entries)
        self.filtered_mode = False
        return listing

    def open(self, url: str, push_history: bool = True, page: int = 1) -> Listing:
        """Loads a page of a listing, blocking (fetch, then apply). On failure
        (SigateError) nothing changes: the previous listing stays current."""
        return self.apply(self.fetch(url, page), url, page, push_history)

    def open_start(self) -> Listing:
        """Opens the first page of the starting listing."""
        return self.open(self.start_url, push_history=False)

    @property
    def can_prev(self) -> bool:
        """True when there is a previous page."""
        return self.page > 1

    @property
    def can_next(self) -> bool:
        """True when a next page may exist."""
        return self.page_count is None or self.page < self.page_count

    def prev(self) -> Optional[Listing]:
        """Opens the previous page; None when already on the first."""
        if self.current_url and self.can_prev:
            return self.open(self.current_url, push_history=False, page=self.page - 1)
        return None

    def next(self) -> Optional[Listing]:
        """Opens the next page."""
        if self.current_url:
            return self.open(self.current_url, push_history=False, page=self.page + 1)
        return None

    def back(self) -> Optional[Listing]:
        """Returns to the listing left when a folder was opened; None when there is no history."""
        if self.history:
            return self.open(self.history.pop(), push_history=False)
        return None

    def enter(self, index: int) -> Optional[Listing]:
        """Opens the folder at this position of the shown entries; None when
        the index is stale or the entry is a file."""
        if not (0 <= index < len(self.entries)):
            return None
        entry = self.entries[index]
        return self.open(entry.href) if entry.is_dir else None

    # ------------------------------------------------------------- filter

    def filter_page(self, needle: str) -> List[FileEntry]:
        """Shows only the entries of the loaded page whose title contains
        the text. No request. Ignored while an all-pages search is shown."""
        if self.filtered_mode:
            return self.entries
        needle = (needle or "").strip().lower()
        self.entries = (
            [e for e in self.page_entries if needle in e.title.lower()]
            if needle
            else list(self.page_entries)
        )
        return self.entries

    def find_everywhere(self, needle: str, force: bool = False):
        """Fetches every page of the listing and returns (matching entries,
        entries fetched). Raises ListingTooLarge unless forced. Changes
        nothing: safe on a worker thread."""
        everything = self.session.browse_all(self.current_url, force)
        lowered = needle.strip().lower()
        return [e for e in everything if lowered in e.title.lower()], len(everything)

    def apply_search(self, matched: List[FileEntry]) -> None:
        """Shows the result of find_everywhere."""
        self.entries = list(matched)
        self.filtered_mode = True

    def search_everywhere(self, needle: str, force: bool = False):
        """Fetches every page of the listing and shows the entries whose
        title contains the text. Raises ListingTooLarge unless forced.
        Returns (matched, fetched)."""
        matched, fetched = self.find_everywhere(needle, force)
        self.apply_search(matched)
        return len(matched), fetched

    def clear_filter(self) -> bool:
        """Back to the loaded page. True when an all-pages search was shown,
        so the page must be loaded again (its entries were replaced)."""
        was = self.filtered_mode
        self.filtered_mode = False
        self.entries = list(self.page_entries)
        return was

    # ----------------------------------------------------------- download

    def selected(self, indices: Sequence[int]) -> List[FileEntry]:
        """The shown entries at these positions; positions that no longer exist are ignored."""
        return [self.entries[i] for i in indices if 0 <= i < len(self.entries)]

    def download_plan(self, entries: Sequence[FileEntry]):
        """The download items for these entries, ready for Session.download."""
        return self.session.download_plan(entries)
