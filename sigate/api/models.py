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
        return asdict(self)


@dataclass(frozen=True)
class LayerEntry:
    """One layer a connection offers, in the same shape for every protocol."""

    connection_id: str
    name: str  # what to ask the service for: WMS name, WMTS identifier, WFS type name, ArcGIS id
    title: str
    protocol: str  # wmts | wms | wfs | arcgis_rest | atom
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
        return (
            f"{self.name} - {self.title}"
            if self.title and self.title != self.name
            else self.name
        )

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass(frozen=True)
class SessionInfo:
    """What is known about a connected service."""

    connection_id: str
    protocol: str  # the protocol actually found: wmts, wms, wfs, arcgis_rest, atom
    layer_count: int
    detail: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return asdict(self)


def optional_str(value: Optional[object]) -> str:
    return "" if value is None else str(value)
