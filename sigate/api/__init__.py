"""
sigate.api - the callable SIGate API: browse the recorded connections,
connect, list layers. Pure Python (no Qt, no QGIS), usable from the QGIS
Python console, another plugin, a script or the command line:

    python3 -m sigate.api connections --country France

See api.core for the entry point.
"""

from .core import Session, SigateApi
from .errors import (
    ConnectionNotFound,
    ProtocolNotSupported,
    ReadOnlyConnection,
    ServiceError,
    SigateError,
)
from .features import FeaturePage
from .models import API_VERSION, Connection, LayerEntry, SessionInfo

__all__ = [
    "API_VERSION",
    "Connection",
    "ConnectionNotFound",
    "FeaturePage",
    "LayerEntry",
    "ProtocolNotSupported",
    "ReadOnlyConnection",
    "ServiceError",
    "Session",
    "SessionInfo",
    "SigateApi",
    "SigateError",
]
