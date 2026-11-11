"""
api.models - the plain data the SIGate API returns. Dataclasses only: no Qt,
no QGIS, nothing that needs a network. Every value can be turned into a
dict with `to_dict()` (JSON-ready), so the same results serve a Python
caller, the command line and any future remote interface.
"""

from dataclasses import asdict, dataclass, field
from typing import Dict, Optional, Tuple

API_VERSION = 1

# Layer kinds, from the point of view of what a client does with them.
KIND_TILES = "tiles"  # a WMTS layer: cached tiles
KIND_IMAGE = "image"  # a WMS layer: maps rendered on request
KIND_VECTOR = "vector"  # WFS / ArcGIS: features that can be queried
KIND_FILE = "file"  # an Atom entry: a file or a folder of files
KIND_COVERAGE = (
    "coverage"  # a WCS coverage: a raster of data values you can cut and download
)


@dataclass(frozen=True)
class Connection:
    """One way to reach a provider: a source plus one of its gateways."""

    id: str  # stable, e.g. "ign_fr:wmts_wms:0"
    source_key: str
    display_name: str
    country: str
    organisation: str
    protocol: str  # the gateway type: wmts_wms, wfs, arcgis_rest, atom, stac, csw, ...
    base_url: str
    role: str = ""  # e.g. "public" / "private", when the source declares one
    service: str = ""  # "wms" when a wmts_wms gateway is declared as plain WMS
    auth_kind: str = "none"  # none | apikey_header | token (never the secret)
    builtin: bool = True  # False for a connection the user added

    def to_dict(self) -> Dict:
        """A JSON-ready dict."""
        return asdict(self)


@dataclass(frozen=True)
class LayerEntry:
    """One layer a connection offers, in the same shape for every protocol."""

    connection_id: str
    name: str  # what to ask the service for: WMS name, WMTS identifier, WFS type name, ArcGIS id
    title: str
    protocol: str  # wmts | wms | wfs | wcs | arcgis_rest | atom
    kind: str  # KIND_*
    path: str = ""  # the group path, "" at the top level
    crs: Tuple[str, ...] = ()
    default_crs: str = ""
    formats: Tuple[str, ...] = ()
    styles: Tuple[str, ...] = ()
    queryable: bool = False
    extra: Dict[str, str] = field(default_factory=dict)

    @property
    def label(self) -> str:
        """'name - title' for display, or just the name when there is no distinct title."""
        return (
            f"{self.name} - {self.title}"
            if self.title and self.title != self.name
            else self.name
        )

    def to_dict(self) -> Dict:
        """A JSON-ready dict."""
        return asdict(self)


@dataclass(frozen=True)
class LayerSource:
    """What a client hands to QGIS (or any consumer of provider strings) to
    instantiate a layer: the connection string, the provider key and the
    display name. `kind` says which factory applies: raster or vector."""

    uri: str
    name: str
    provider: str  # "wms", "WFS", "arcgisfeatureserver"
    kind: str  # "raster" | "vector"
    group: Tuple[str, ...] = ()  # where a client may place it: organisation, service...

    def to_dict(self) -> Dict:
        """A JSON-ready dict."""
        return asdict(self)


@dataclass(frozen=True)
class LayerDetail:
    """What a vector layer says about itself, beyond its listing entry."""

    name: str
    title: str
    geometry_type: str = ""  # "Polygon", "Point"... or "" when unknown
    crs: str = ""
    field_names: Tuple[str, ...] = ()
    text_field_names: Tuple[str, ...] = ()  # fields worth offering in a filter
    id_field: Optional[str] = None  # the server's own object id, when it names one
    max_page_size: Optional[int] = None  # the most rows one request returns
    queryable: bool = True

    def to_dict(self) -> Dict:
        """A JSON-ready dict."""
        return asdict(self)


@dataclass(frozen=True)
class CoverageDetail:
    """What a WCS coverage says about itself: its pixel grid, extent, CRSes, bands and the formats it can be returned in."""

    name: str
    title: str
    description: str = ""
    native_crs: str = ""  # the CRS of its pixel grid, e.g. "EPSG:3057"
    crs: Tuple[str, ...] = ()  # the CRSes a request may use
    bbox: Optional[Tuple[float, float, float, float]] = (
        None  # min x, min y, max x, max y in native_crs
    )
    width: Optional[int] = None  # pixels of the whole coverage
    height: Optional[int] = None
    resolution: Optional[Tuple[float, float]] = (
        None  # pixel size (x, y) in native_crs units
    )
    bands: Tuple[str, ...] = ()
    formats: Tuple[str, ...] = ()
    native_format: str = ""
    bbox_wgs84: Optional[Tuple[float, float, float, float]] = (
        None  # min lon, min lat, max lon, max lat
    )

    def to_dict(self) -> Dict:
        """A JSON-ready dict."""
        return asdict(self)


@dataclass(frozen=True)
class SessionInfo:
    """What is known about a connected service."""

    connection_id: str
    protocol: str  # the protocol actually found: wmts, wms, wfs, wcs, arcgis_rest, atom
    layer_count: int
    detail: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        """A JSON-ready dict."""
        return asdict(self)


def optional_str(value: Optional[object]) -> str:
    """'' for None, else str(value)."""
    return "" if value is None else str(value)
