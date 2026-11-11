"""
sigate.api - the SIGate service layer, for scripts, other QGIS plugins and the
command line. Pure Python (standard library only): no QGIS, no Qt.

What it does: browse the recorded connections of national mapping agencies,
connect to one, list its layers, query and export features, browse file
listings (Atom, STAC, Geonorge), download files and pieces of raster coverages (WCS), and build the connection
strings QGIS needs to open a layer. Opening a layer in QGIS itself is the job of
sigate.qgis_adapter.

Quick start::

    from sigate.api import SigateApi

    api = SigateApi()                                    # SigateApi(data_dir="~/.sigate") keeps your own connections
    api.countries()                                      # ['Argentina', 'Austria', ...]
    api.connections(protocol="wfs", country="France")    # [Connection(id='ign_fr:wfs:0', ...)]

    session = api.connect("ign_fr:wfs:0")                # nothing is fetched yet
    layers = session.layers()                            # LayerEntry objects, same shape for every protocol
    page = session.features(layers[0].name, page_size=50)
    session.export(layers[0].name, "out.geojson")        # GeoJSON with geometry
    source = session.layer_source(layers[0])             # what QGIS needs: .uri, .provider, .name

Which calls apply depends on the connection's protocol: see the Session class.
Every error derives from SigateError (ConnectionNotFound, ReadOnlyConnection,
ProtocolNotSupported, ServiceError, InvalidRequest, CoverageTooLarge, ListingTooLarge). Nothing here raises a
bare network exception.

Speed: SigateApi(cache_ttl=900) keeps connected services; api.session(id)
reuses them and api.prefetch(country=...) loads a country's services in the
background (see the "Cache and background loading" part of docs/api.md).

Help:
  python3 -m sigate.api --help        the command line (also: sigate-api)
  python3 -m sigate.api reference     every public name with signature and documentation
  docs/api.md                         the guide, with worked examples
  sigate/api/reference.md             the same reference as a file

The API is versioned (API_VERSION): names exported here are only added to within
a version.
"""

from .core import Session, SigateApi
from .errors import (
    ConnectionNotFound,
    CoverageTooLarge,
    InvalidRequest,
    ProtocolNotSupported,
    ReadOnlyConnection,
    ServiceError,
    SigateError,
)
from ..sources.store import AuthConfig
from .browse import FileEntry, FileLink, Listing, ListingTooLarge
from .coverage import CoverageCut, CoverageResult
from .export import ExportResult
from .features import FeaturePage
from .prefetch import PrefetchJob
from .models import (
    API_VERSION,
    Connection,
    CoverageDetail,
    LayerDetail,
    LayerEntry,
    LayerSource,
    SessionInfo,
)

__all__ = [
    "AuthConfig",
    "API_VERSION",
    "Connection",
    "ConnectionNotFound",
    "CoverageCut",
    "CoverageDetail",
    "CoverageResult",
    "CoverageTooLarge",
    "ExportResult",
    "FeaturePage",
    "FileEntry",
    "FileLink",
    "InvalidRequest",
    "LayerDetail",
    "Listing",
    "ListingTooLarge",
    "LayerEntry",
    "LayerSource",
    "PrefetchJob",
    "ProtocolNotSupported",
    "ReadOnlyConnection",
    "ServiceError",
    "Session",
    "SessionInfo",
    "SigateApi",
    "SigateError",
]
