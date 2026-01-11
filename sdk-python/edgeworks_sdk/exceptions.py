"""Exception classes for the EdgeWorks Adapter SDK."""


class SDKError(Exception):
    """Base exception for all SDK errors."""

    pass


class TransportError(SDKError):
    """Raised when the transport layer fails.

    This includes network errors, connection refused, timeouts, and other
    transport-level failures that prevent communication with the Journal.
    """

    pass


class JournalError(SDKError):
    """Raised when the Journal rejects an event or operation.

    This includes validation errors, backpressure conditions, and other
    Journal-level rejections.
    """

    pass
