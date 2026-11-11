"""
controllers.features - browsing the features of one vector layer (WFS or
ArcGIS FeatureServer): select a layer, filter, page through the rows, search
every page, pick rows, and say what to add to the map or download.

The caller (a view, a script) supplies only what needs the outside world:
the current map extent as a WKT polygon, when a filter uses @map_extent.

# @impl 0f87-6af0-cebb-e0c5
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from ..api import rows as _rows
from ..api.core import Session
from ..api.features import DEFAULT_PAGE_SIZE, FeaturePage
from ..api.filters import (
    MAP_EXTENT_TOKEN,
    substitute_tokens,
    substitute_tokens_for_qgis,
)
from ..api.models import LayerDetail, LayerEntry, LayerSource

# Where a query for the whole layer starts to deserve a confirmation.
LARGE_LAYER = 2000

# Given qgis_axis_order, returns the map extent as WKT in the layer's CRS.
ExtentWkt = Callable[[bool], str]


@dataclass(frozen=True)
class AddRequest:
    """What "add to the map" resolves to."""

    source: LayerSource
    selected: int = 0  # rows the user had selected
    restricted_to_selection: bool = False  # the source selects exactly those rows
    no_id_field: bool = False  # rows selected, but nothing to select them by


def resolve_filter(
    session: Session,
    layer_name: str,
    protocol: str,
    text: str,
    fieldnames: Sequence[str] = (),
    for_qgis: bool = False,
    extent_wkt: Optional[ExtentWkt] = None,
) -> Optional[str]:
    """A filter as typed, with its tokens resolved (see
    FeatureBrowser.effective_filter). A function of its arguments only, so a
    worker thread can run it: it may ask the service for the geometry field."""
    if not text:
        return None
    if protocol != "wfs":
        return text
    wkt = None
    if MAP_EXTENT_TOKEN in text:
        if extent_wkt is None:
            raise ValueError("the filter uses @map_extent: pass extent_wkt")
        wkt = extent_wkt(for_qgis)
    if for_qgis:
        resolved = substitute_tokens_for_qgis(text, wkt)
    else:
        geometry = session.geometry_field(layer_name) or (
            _rows.guess_geometry_field(list(fieldnames)) if fieldnames else "geom"
        )
        resolved = substitute_tokens(text, geometry, wkt)
    return resolved or None


@dataclass(frozen=True)
class FetchedPage:
    """The answer to a QueryPlan, ready to be applied to the browser."""

    page: FeaturePage
    filter: Optional[str]  # the filter actually sent, tokens resolved
    start_index: int


@dataclass(frozen=True)
class QueryPlan:
    """Everything a page query needs, copied out of the browser so that the
    request can run on a worker thread while the interface goes on. Made by
    FeatureBrowser.plan_query on the interface thread; `fetch` is the slow,
    thread-safe part; FeatureBrowser.apply_page puts the answer back."""

    layer_name: str
    protocol: str
    filter_text: str
    fieldnames: Tuple[str, ...]
    page_size: int
    start_index: int

    def fetch(
        self,
        session: Session,
        extent_wkt: Optional[ExtentWkt] = None,
        bbox: Optional[Tuple[float, float, float, float]] = None,
        bbox_wkid: Optional[int] = None,
    ) -> FetchedPage:
        """Asks the service for the page. On failure the exception carries
        the filter that was sent as `sigate_filter`."""
        flt = None
        try:
            flt = resolve_filter(
                session,
                self.layer_name,
                self.protocol,
                self.filter_text,
                self.fieldnames,
                False,
                extent_wkt,
            )
            page = session.features(
                self.layer_name, flt, self.start_index, self.page_size, bbox, bbox_wkid
            )
        except Exception as e:
            e.sigate_filter = flt
            raise
        return FetchedPage(page, flt, self.start_index)


class FeatureBrowser:
    """Browsing the features of one WFS or ArcGIS layer the way the tabs do: select a layer, set a filter, page through the rows, filter what is loaded, search every page, pick rows and ask what to add to the map or download. Holds the state; a view only shows it.

    browser = FeatureBrowser(api.session("ign_fr:wfs:0"), page_size=100)
    browser.select_layer("BDTOPO_V3:batiment")
    browser.set_filter("hauteur > 20")
    page = browser.query(0)
    request = browser.add_request([0, 3])      # AddRequest: .source is a LayerSource
    """

    def __init__(self, session: Session, page_size: int = DEFAULT_PAGE_SIZE):
        self.session = session
        self.requested_page_size = page_size
        self.layer: Optional[LayerEntry] = None
        self.detail: Optional[LayerDetail] = None
        self.reset()

    # -------------------------------------------------------------- state

    def reset(self) -> None:
        """Forget everything tied to the previous layer's results."""
        self.filter_text = ""  # as typed: tokens not yet resolved
        self.fieldnames: List[str] = []
        self.rows: List[Dict[str, str]] = []  # what is shown (after the result filter)
        self.all_rows: List[Dict[str, str]] = []  # the raw current page
        self.start_index = 0
        self.filtered_mode = False  # rows come from a search over every page
        self.total: Optional[int] = None
        self.page: Optional[FeaturePage] = None
        self.last_filter: Optional[str] = None  # what the last query sent

    @property
    def layer_name(self) -> Optional[str]:
        """The selected layer's name, or None."""
        return self.layer.name if self.layer else None

    @property
    def layer_crs(self) -> str:
        """The selected layer's CRS (EPSG:4326 when unknown)."""
        return (self.layer.default_crs if self.layer else "") or "EPSG:4326"

    @property
    def protocol(self) -> str:
        """The selected layer's protocol ('wfs', 'arcgis_rest'), or ''."""
        return self.layer.protocol if self.layer else ""

    def select_layer(
        self, name: Optional[str], load_detail: bool = True
    ) -> Optional[LayerDetail]:
        """Selects a layer (or none) and clears the old layer's results.
        Reads the layer's description when the protocol has one (one request
        for ArcGIS); a failure raises SigateError with the layer still
        selected, detail unset. A caller that must not block passes
        load_detail=False, runs `session.describe(name)` on a worker thread
        and hands the answer to set_detail."""
        self.reset()
        self.detail = None
        self.layer = None if name is None else self.session.layer(name)
        if self.layer is not None and load_detail:
            self.detail = self.session.describe(self.layer.name)
        return self.detail

    def set_detail(self, detail: Optional[LayerDetail]) -> None:
        """Stores a layer description read elsewhere (see select_layer)."""
        self.detail = detail

    @property
    def page_size(self) -> int:
        """The rows asked per request: the requested size, limited by the service's own maximum when it states one."""
        size = max(1, self.requested_page_size)
        limit = self.detail.max_page_size if self.detail else None
        return min(size, limit) if limit else size

    # ------------------------------------------------------------- filter

    def set_filter(self, text: str) -> None:
        """Sets the filter as typed (tokens such as $geom and @map_extent are resolved when it is used)."""
        self.filter_text = (text or "").strip()

    def clear_filter(self) -> bool:
        """True when there was a filter to clear."""
        had = bool(self.filter_text)
        self.filter_text = ""
        return had

    def geometry_field(self) -> str:
        """The name that stands for $geom: the server's own answer, else a
        guess from the columns seen, else 'geom'."""
        if self.layer is None:
            return "geom"
        authoritative = self.session.geometry_field(self.layer.name)
        if authoritative:
            return authoritative
        return (
            _rows.guess_geometry_field(self.fieldnames) if self.fieldnames else "geom"
        )

    def effective_filter(
        self, for_qgis: bool = False, extent_wkt: Optional[ExtentWkt] = None
    ) -> Optional[str]:
        """The active filter with its tokens resolved. for_qgis=False: the
        text the server takes (CQL for WFS, geometry in the layer's CRS with
        the authority axis order the server expects). for_qgis=True: a QGIS
        expression for the native provider (x,y order)."""
        if self.layer is None:
            return None
        return resolve_filter(
            self.session,
            self.layer.name,
            self.protocol,
            self.filter_text,
            self.fieldnames,
            for_qgis,
            extent_wkt,
        )

    # -------------------------------------------------------------- query

    def plan_query(self, start_index: int = 0) -> QueryPlan:
        """A copy of what the next page query needs (see QueryPlan), taken on
        the interface thread."""
        if self.layer is None:
            raise ValueError("no layer selected")
        return QueryPlan(
            self.layer.name,
            self.protocol,
            self.filter_text,
            tuple(self.fieldnames),
            self.page_size,
            start_index,
        )

    def clear_rows(self) -> None:
        """Drops the loaded rows, so that a query under way never leaves old
        rows looking current."""
        self.rows, self.all_rows, self.fieldnames = [], [], []
        self.page = None

    def apply_page(self, fetched: FetchedPage) -> FeaturePage:
        """Makes a fetched page the current one."""
        page = fetched.page
        self.last_filter = fetched.filter
        self.filtered_mode = False
        self.page = page
        self.start_index = fetched.start_index
        self.fieldnames = list(page.fieldnames)
        self.all_rows = list(page.rows)
        self.rows = list(page.rows)
        if fetched.start_index == 0 or page.total is not None:
            self.total = page.total
        return page

    def query(
        self,
        start_index: int = 0,
        extent_wkt: Optional[ExtentWkt] = None,
        bbox: Optional[Tuple[float, float, float, float]] = None,
        bbox_wkid: Optional[int] = None,
    ) -> FeaturePage:
        """One page of rows, blocking: plan_query, fetch, apply_page in a
        row. The previous rows are dropped first, so a failed query never
        leaves old rows looking current; the failure is raised (SigateError)
        after that. A view that must not block does the three steps itself,
        the middle one on a worker thread."""
        plan = self.plan_query(start_index)  # before the rows are dropped
        try:
            fetched = plan.fetch(self.session, extent_wkt, bbox, bbox_wkid)
        except Exception as e:
            self.last_filter = getattr(e, "sigate_filter", None)
            self.clear_rows()
            raise
        self.clear_rows()
        return self.apply_page(fetched)

    @property
    def can_prev(self) -> bool:
        """True when a previous page exists (never while a search over all pages is shown)."""
        return self.start_index > 0 and not self.filtered_mode

    @property
    def can_next(self) -> bool:
        """True when a next page may exist."""
        if self.page is None or self.filtered_mode:
            return False
        return self.page.has_more or len(self.page.rows) == self.page.page_size

    def next_start(self) -> int:
        """The start index of the next page."""
        return self.start_index + self.page_size

    def prev_start(self) -> int:
        """The start index of the previous page."""
        return max(0, self.start_index - self.page_size)

    # ------------------------------------------------------ result filter

    def filter_results(self, needle: str) -> List[Dict[str, str]]:
        """Shows only the loaded rows that contain the text in any field."""
        if self.filtered_mode:
            return self.rows
        needle = (needle or "").strip().lower()
        if not needle:
            self.rows = list(self.all_rows)
        else:
            self.rows = [r for r in self.all_rows if _matches(r, needle)]
        return self.rows

    def count_total(self) -> Optional[int]:
        """The layer's feature count, or None when the server cannot say."""
        if self.layer is None:
            return None
        try:
            return self.session.feature_count(self.layer.name)
        except Exception:
            return None

    def needs_confirmation(self, total: Optional[int]) -> bool:
        """True when a feature count is large enough that fetching every page deserves a confirmation."""
        return total is not None and total > LARGE_LAYER

    def fetch_everything(self) -> Tuple[List[str], List[Dict[str, str]]]:
        """Every row of the layer (the filter is not applied), page by page."""
        fieldnames, rows = self.session.all_features(
            self.layer.name, None, self.page_size
        )
        return list(fieldnames), rows

    def find_everywhere(
        self, needle: str
    ) -> Tuple[List[str], List[Dict[str, str]], int]:
        """Fetches every page and returns (fieldnames, matching rows, rows
        fetched). Changes nothing: safe on a worker thread."""
        fieldnames, rows = self.fetch_everything()
        lowered = needle.strip().lower()
        return fieldnames, [r for r in rows if _matches(r, lowered)], len(rows)

    def apply_search(
        self, fieldnames: List[str], matched: List[Dict[str, str]]
    ) -> None:
        """Shows the result of find_everywhere."""
        self.filtered_mode = True
        self.fieldnames = fieldnames
        self.rows = matched

    def search_everywhere(self, needle: str) -> Tuple[int, int]:
        """Fetches every page, keeps the rows that match, and shows them.
        Returns (matched, fetched)."""
        fieldnames, matched, fetched = self.find_everywhere(needle)
        self.apply_search(fieldnames, matched)
        return len(matched), fetched

    def leave_search(self) -> None:
        """Goes back from a search over all pages to the loaded page."""
        self.filtered_mode = False
        self.rows = list(self.all_rows)

    # -------------------------------------------------------- add / download

    def add_request(
        self,
        selected_indices: Sequence[int] = (),
        extent_wkt: Optional[ExtentWkt] = None,
    ) -> AddRequest:
        """What to add to the map: the selected rows when there are any (and
        they carry an identifier to select by), else the filtered result."""
        if self.layer is None:
            raise ValueError("no layer selected")
        flt = self.effective_filter(True, extent_wkt)
        restrict_to_bbox = True
        restricted = False
        no_id = False
        chosen = [self.rows[i] for i in selected_indices if 0 <= i < len(self.rows)]
        if selected_indices:
            by_id = (
                self.session.selection_filter(self.layer.name, chosen, self.fieldnames)
                if chosen
                else None
            )
            if by_id is None:
                no_id = True
            else:
                flt, restricted = by_id, True
                # a fixed set of ids is complete on its own; a bbox would only
                # risk dropping a selected feature that has scrolled out of view
                restrict_to_bbox = False
        source = self.session.layer_source(
            self.layer,
            filter=flt,
            restrict_to_bbox=restrict_to_bbox,
            name=self.layer.name if self.protocol == "wfs" else None,
        )
        return AddRequest(
            source=source,
            selected=len(selected_indices),
            restricted_to_selection=restricted,
            no_id_field=no_id,
        )

    @staticmethod
    def download_fields(rows: Sequence[Dict[str, str]]) -> Dict[str, str]:
        """The download-link columns in these rows: field -> product label."""
        products: Dict[str, str] = {}
        for row in rows:
            for field in _rows.url_fields_for(row):
                products.setdefault(field, _rows.product_label_for(field))
        return products

    def has_downloads(self) -> bool:
        """True when the shown rows carry download links."""
        return any(_rows.url_fields_for(r) for r in self.rows)

    def download_items(self, rows, fields=None):
        """Download items for these rows (all of them or the chosen link columns)."""
        return self.session.download_items(
            rows,
            self.session.connection.display_name,
            layer_name=self.layer_name,
            fields=fields,
        )


def _matches(row: Dict[str, str], lowered_needle: str) -> bool:
    return any(lowered_needle in str(v).lower() for v in row.values())
