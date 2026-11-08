"""
api.errors - the errors the SIGate API raises. Callers catch SigateError
for anything that comes from SIGate, or one of the subclasses for a
specific case; they never need to know the gateway modules' own errors.
"""


class SigateError(Exception):
    """Base class of every error raised by the SIGate API."""


class ConnectionNotFound(SigateError):
    """No connection has this id."""


class ReadOnlyConnection(SigateError):
    """A built-in connection cannot be changed or removed. Copy it into a
    user connection first."""


class ProtocolNotSupported(SigateError):
    """The connection's protocol has no layer listing in this API version."""


class ServiceError(SigateError):
    """The service did not answer, or answered with something unusable.
    The original exception is kept as __cause__."""
