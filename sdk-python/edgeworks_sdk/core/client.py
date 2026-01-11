"""Journal client for the EdgeWorks Adapter SDK.

This module provides the main JournalClient that adapters use to append
events to the Event Journal. The client uses a transport interface that
can be swapped without changing caller code.
"""

import time
from typing import Any

from edgeworks_sdk.config import (
    BACKOFF_BASE,
    DEFAULT_BLOCK_RETRY_INTERVAL,
    DEFAULT_MAX_BLOCK_TIME,
    DEFAULT_MAX_RETRIES,
)
from edgeworks_sdk.core.exceptions import BackpressureError, TransientError
from edgeworks_sdk.core.transport import JournalTransport
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.models.backpressure import BackpressureState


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

    def __init__(
        self,
        transport: JournalTransport,
        *,
        max_retries: int = DEFAULT_MAX_RETRIES,
        max_block_time: float = DEFAULT_MAX_BLOCK_TIME,
        block_retry_interval: float = DEFAULT_BLOCK_RETRY_INTERVAL,
    ):
        """Initialize the Journal client.

        Args:
            transport: Transport implementation to use for communication
                with the Event Journal. Must implement the JournalTransport
                interface.
            max_retries: Maximum number of retry attempts for transient failures.
                Defaults to DEFAULT_MAX_RETRIES. Set to 0 to disable retries.
            max_block_time: Maximum time in seconds to block when backpressure is
                active. Defaults to DEFAULT_MAX_BLOCK_TIME.
            block_retry_interval: Interval in seconds between backpressure state
                checks when blocking. Defaults to DEFAULT_BLOCK_RETRY_INTERVAL.

        See docs/sdk/usage.md for detailed usage examples and configuration guidance.
        """
        self._transport = transport
        self._max_retries = max_retries
        self._max_block_time = max_block_time
        self._block_retry_interval = block_retry_interval

    def append(
        self, event: dict[str, Any], *, idempotency_key: str | None = None
    ) -> AppendResult:
        """Append an event to the Event Journal.

        This method implements strict semantics with blocking behavior rules:
        - Only returns AppendResult after durable acknowledgment from the Journal
        - All failures raise exceptions (no silent drops)
        - Clear error taxonomy for retry decisions
        - Blocks on backpressure (JOURNAL_UNAVAILABLE, DISK_PRESSURE, BACKPRESSURE_ACTIVE)
        - Fails fast on permanent errors (validation, 4xx client errors)
        - Retries transient failures with exponential backoff (preserves idempotency key)

        Blocking Behavior:
        - When backpressure is detected, append() blocks (waits and retries) until:
          * Backpressure clears (state becomes OK), or
          * max_block_time is reached (raises BackpressureError)
        - This ensures events are not dropped when the Journal is temporarily unavailable
          or under pressure.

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
                accept events, and max_block_time is reached. This indicates
                the Journal has been unavailable or under pressure for too long.
            TransportError: For other transport-level failures (fallback).
        """
        # Check backpressure state and block if necessary
        start_time = time.time()
        while True:
            try:
                state = self._transport.get_backpressure_state()
                if state == BackpressureState.OK:
                    # Journal is healthy, proceed with append
                    break
                # Backpressure is active, check if we should continue blocking
                elapsed = time.time() - start_time
                if elapsed >= self._max_block_time:
                    raise BackpressureError(
                        f"Journal backpressure persisted for {elapsed:.1f}s "
                        f"(max_block_time={self._max_block_time}s). "
                        f"State: {state.value}"
                    )
                # Block and retry after interval
                time.sleep(self._block_retry_interval)
            except TransientError:
                # If we can't query backpressure state, treat as transient
                # and proceed to append attempt (which will handle it)
                break

        # Attempt append with retry logic for transient errors and backpressure
        last_error: Exception | None = None
        append_start_time = time.time()
        attempt = 0

        while True:
            try:
                return self._transport.append(event, idempotency_key=idempotency_key)
            except BackpressureError as e:
                # Backpressure detected during append (state may have changed)
                # Block and retry until max_block_time is reached
                elapsed = time.time() - append_start_time
                if elapsed >= self._max_block_time:
                    raise BackpressureError(
                        f"Journal backpressure persisted for {elapsed:.1f}s "
                        f"(max_block_time={self._max_block_time}s). "
                        f"Original error: {e}"
                    ) from e
                # Block and retry after interval
                time.sleep(self._block_retry_interval)
                # Continue to retry (backpressure blocking is not bounded by max_retries)
                continue
            except TransientError as e:
                last_error = e
                # Only retry if we haven't exhausted all attempts
                if attempt < self._max_retries:
                    # Simple exponential backoff: 1s, 2s, 4s, ...
                    backoff_seconds = BACKOFF_BASE**attempt
                    time.sleep(backoff_seconds)
                    attempt += 1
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
