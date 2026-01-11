"""Journal client for the EdgeWorks Adapter SDK.

This module provides the main JournalClient that adapters use to append
events to the Event Journal. The client uses a transport interface that
can be swapped without changing caller code.
"""

import time
from typing import Any

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.backpressure import BackpressureState
from edgeworks_sdk.exceptions import TransientError
from edgeworks_sdk.transport import JournalTransport


class JournalClient:
    """Client for appending events to the Event Journal.

    The JournalClient provides a simple interface for adapters to append
    events. It delegates to a transport implementation that handles the
    actual communication with the Journal service.

    The transport can be swapped (HTTP, gRPC, unix socket) without
    changing the caller code.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.transport import HTTPTransport
        >>>
        >>> transport = HTTPTransport(url="https://journal:8080")
        >>> client = JournalClient(transport=transport)
        >>>
        >>> event = {
        ...     "edge_id": "edge-01",
        ...     "device_id": "device-123",
        ...     "adapter_id": "opcua-adapter",
        ...     "interface": "opcua",
        ...     "event_type": "telemetry",
        ...     "schema_version": "1.0",
        ...     "observed_ts": "2026-01-08T10:15:30.123Z",
        ...     "payload": {"temperature": 23.5}
        ... }
        >>> result = client.append(event, idempotency_key="key-123")
        >>> print(f"Appended at offset {result.offset}")
    """

    def __init__(self, transport: JournalTransport, *, max_retries: int = 2):
        """Initialize the Journal client.

        Args:
            transport: Transport implementation to use for communication
                with the Event Journal. Must implement the JournalTransport
                interface.
            max_retries: Maximum number of retry attempts for transient failures.
                Defaults to 2, meaning up to 3 total attempts (initial + 2 retries).
                Set to 0 to disable retries.
        """
        self._transport = transport
        self._max_retries = max_retries

    def append(
        self, event: dict[str, Any], *, idempotency_key: str | None = None
    ) -> AppendResult:
        """Append an event to the Event Journal.

        This method implements strict semantics:
        - Only returns AppendResult after durable acknowledgment from the Journal
        - All failures raise exceptions (no silent drops)
        - Clear error taxonomy for retry decisions
        - Bounded retries for transient failures only (preserves idempotency key)

        Args:
            event: Event envelope as a dictionary. Must conform to the
                envelope schema defined in spec/envelope.json.
            idempotency_key: Optional idempotency key for deduplication.
                See docs/sdk/idempotency.md for format and usage.
                This key is preserved across retries to ensure idempotency.

        Returns:
            AppendResult containing the offset, ingested_ts, and status
            assigned by the Event Journal. This is only returned after the
            Journal has durably acknowledged the event.

        Raises:
            TransientError: For retryable failures (network errors, timeouts,
                5xx server errors) after all retry attempts are exhausted.
                The same idempotency key is used for all retry attempts.
            JournalError: For permanent failures (validation errors, 4xx
                client errors). Do not retry without fixing the issue.
            BackpressureError: When the Journal is under pressure and cannot
                accept events. Adapters must handle this explicitly.
            TransportError: For other transport-level failures (fallback).
        """
        last_error: Exception | None = None

        for attempt in range(self._max_retries + 1):
            try:
                return self._transport.append(event, idempotency_key=idempotency_key)
            except TransientError as e:
                last_error = e
                # Only retry if we haven't exhausted all attempts
                if attempt < self._max_retries:
                    # Simple exponential backoff: 1s, 2s, 4s, ...
                    backoff_seconds = 2**attempt
                    time.sleep(backoff_seconds)
                    # Continue to next retry attempt with same idempotency key
                    continue
                # All retries exhausted, raise the last error
                raise

        # This should never be reached, but type checker needs it
        if last_error:
            raise last_error
        raise RuntimeError("Unexpected error in append retry logic")

    def get_backpressure_state(self) -> BackpressureState:
        """Query the current backpressure state of the Event Journal.

        This method allows adapters to proactively check the state of the
        Journal before attempting to append events. Adapters should use this
        to adjust their behavior (slow down, pause, or continue normally).

        Returns:
            BackpressureState indicating the current state of the Journal:
            - OK: Journal is healthy and accepting events normally
            - BACKPRESSURE_ACTIVE: Journal is under pressure, adapters should
              slow down
            - JOURNAL_UNAVAILABLE: Journal is unavailable, adapters should pause
            - DISK_PRESSURE: Journal is experiencing disk pressure, adapters
              should reduce ingest rate significantly

        Raises:
            TransientError: If the query fails due to a transient error
                (network issues, timeouts). Adapters may retry.
            TransportError: For other transport-level failures.

        Example:
            >>> state = client.get_backpressure_state()
            >>> if state == BackpressureState.OK:
            ...     # Continue normal operation
            ... elif state == BackpressureState.BACKPRESSURE_ACTIVE:
            ...     # Slow down ingest rate
            ... elif state == BackpressureState.JOURNAL_UNAVAILABLE:
            ...     # Pause operations
            ... elif state == BackpressureState.DISK_PRESSURE:
            ...     # Significantly reduce ingest rate
        """
        return self._transport.get_backpressure_state()
