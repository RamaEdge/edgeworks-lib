"""Exception classes for the EdgeWorks Adapter SDK.

The SDK uses a clear error taxonomy to distinguish between:
- Transient errors: Retryable failures (network, timeout, temporary unavailability)
- Permanent errors: Non-retryable failures (validation, authentication, malformed requests)
- Backpressure errors: Explicit signals when the journal is under pressure
"""


class SDKError(Exception):
    """Base exception for all SDK errors."""

    pass


class TransportError(SDKError):
    """Raised when the transport layer fails.

    This includes network errors, connection refused, timeouts, and other
    transport-level failures that prevent communication with the Journal.

    Transport errors are typically transient and may be retried with the same
    idempotency key.
    """

    pass


class TransientError(TransportError):
    """Raised for transient, retryable failures.

    These errors indicate temporary conditions that may resolve on retry:
    - Network connectivity issues
    - Request timeouts
    - Temporary service unavailability (5xx errors)
    - Connection refused/reset

    Adapters should retry these errors with the same idempotency key.
    """

    pass


class PermanentError(SDKError):
    """Raised for permanent, non-retryable failures.

    These errors indicate conditions that will not resolve without fixing
    the underlying issue:
    - Validation errors (invalid event schema)
    - Authentication/authorization failures
    - Malformed requests
    - Client configuration errors

    Adapters should NOT retry these errors without fixing the underlying issue.
    """

    pass


class JournalError(PermanentError):
    """Raised when the Journal rejects an event or operation.

    This includes validation errors and other Journal-level rejections that
    indicate the request itself is invalid or cannot be processed.

    These are permanent errors - do not retry without fixing the event/request.
    """

    pass


class BackpressureError(SDKError):
    """Raised when the Journal is under pressure and cannot accept events.

    This indicates explicit backpressure conditions:
    - Journal unavailable
    - Disk pressure
    - Rate limiting

    Adapters should respond by:
    - Slowing polling
    - Pausing subscriptions
    - Emitting a health event

    Silent drops are forbidden - this error must be handled explicitly.
    """

    pass
