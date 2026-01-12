"""Exception classes for the EdgeWorks Adapter SDK.

The SDK uses a clear error taxonomy to distinguish between:
- Transient errors: Retryable failures (network, timeout, temporary unavailability)
- Permanent errors: Non-retryable failures (validation, authentication, malformed requests)
- Misconfig errors: Configuration errors that must be fixed before proceeding
- Backpressure errors: Explicit signals when the journal is under pressure
"""


class SDKError(Exception):
    """Base exception for all SDK errors.

    All SDK exceptions inherit from this base class. Use specific exception
    types (TransientError, PermanentError, MisconfigError, etc.) for
    proper error handling.
    """

    pass


class TransportError(SDKError):
    """Raised when the transport layer fails.

    This includes network errors, connection refused, timeouts, and other
    transport-level failures that prevent communication with the Journal.

    Transport errors are typically transient and may be retried with the same
    idempotency key.

    Action: Check network connectivity and Journal service availability.
    Retry the operation with the same idempotency key.
    """

    pass


class TransientError(TransportError):
    """Raised for transient, retryable failures.

    These errors indicate temporary conditions that may resolve on retry:
    - Network connectivity issues
    - Request timeouts
    - Temporary service unavailability (5xx errors)
    - Connection refused/reset

    Action: Retry the operation with exponential backoff using the same
    idempotency key. If errors persist, check Journal service health.
    """

    pass


class PermanentError(SDKError):
    """Raised for permanent, non-retryable failures.

    These errors indicate conditions that will not resolve without fixing
    the underlying issue:
    - Validation errors (invalid event schema)
    - Authentication/authorization failures
    - Malformed requests

    Action: Fix the underlying issue before retrying. Do not retry without
    addressing the root cause.
    """

    pass


class MisconfigError(PermanentError):
    """Raised for configuration errors that must be fixed before proceeding.

    These errors indicate misconfiguration that prevents the SDK from operating:
    - Missing or invalid certificates
    - Invalid configuration parameters
    - Missing required environment variables or files
    - Certificate/key mismatch

    Action: Review and fix the configuration. Common fixes:
    - Verify certificate and key paths are correct and files exist
    - Ensure certificates are valid and match (cert/key pair)
    - Check required environment variables are set
    - Validate configuration parameters match expected format

    Do not retry until configuration is corrected.
    """

    pass


class JournalError(PermanentError):
    """Raised when the Journal rejects an event or operation.

    This includes validation errors and other Journal-level rejections that
    indicate the request itself is invalid or cannot be processed.

    Action: Review the event/request format and fix validation issues:
    - Check event schema matches spec/envelope.json
    - Verify required fields are present and correctly formatted
    - Ensure event payload is valid JSON
    - Check adapter_id, device_id, and edge_id are properly set

    Do not retry without fixing the event/request.
    """

    pass


class BackpressureError(SDKError):
    """Raised when the Journal is under pressure and cannot accept events.

    This indicates explicit backpressure conditions:
    - Journal unavailable
    - Disk pressure
    - Rate limiting

    Action: Respond to backpressure by:
    - Slowing polling rate (use throttle_polling helper)
    - Pausing subscriptions temporarily
    - Emitting a health event to signal degraded state
    - Waiting for backpressure to clear before resuming

    Silent drops are forbidden - this error must be handled explicitly.
    Do not retry immediately; wait for backpressure to clear.
    """

    pass
