"""HTTP transport implementation for the EdgeWorks Adapter SDK.

This module provides an HTTP-based transport implementation using mTLS
for secure communication with the Event Journal.
"""

import json
from typing import Any

import httpx

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.backpressure import BackpressureState
from edgeworks_sdk.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.transport import JournalTransport


class HTTPTransport(JournalTransport):
    """HTTP transport implementation for the Event Journal.

    This transport uses HTTP/HTTPS with mTLS for secure communication.
    It includes connection lifecycle management with connection pooling,
    keepalive, and automatic reconnection handling.

    The transport automatically manages:
    - Connection pooling to reuse connections efficiently
    - Keepalive to maintain idle connections
    - Automatic reconnection on transient failures
    - Configurable timeouts for different phases of requests

    Example:
        >>> transport = HTTPTransport(
        ...     url="https://journal:8080",
        ...     cert=("/path/to/cert.pem", "/path/to/key.pem"),
        ...     verify="/path/to/ca.pem"
        ... )
        >>> client = JournalClient(transport=transport)
    """

    def __init__(
        self,
        url: str,
        *,
        cert: tuple[str, str] | None = None,
        verify: str | bool | None = True,
        timeout: float = 30.0,
        connect_timeout: float = 10.0,
        read_timeout: float = 30.0,
        write_timeout: float = 30.0,
        pool_timeout: float = 5.0,
        max_connections: int = 100,
        max_keepalive_connections: int = 20,
        keepalive_expiry: float = 5.0,
    ):
        """Initialize the HTTP transport with connection lifecycle management.

        Args:
            url: Base URL of the Event Journal service (e.g.,
                "https://journal:8080").
            cert: Optional tuple of (cert_path, key_path) for client
                certificate (mTLS). If None, no client certificate is used.
            verify: Path to CA certificate file for server verification, or
                True/False to enable/disable verification. Defaults to True.
            timeout: Overall request timeout in seconds. Defaults to 30.0.
                This is used as a fallback if specific timeouts are not set.
            connect_timeout: Timeout for establishing a connection in seconds.
                Defaults to 10.0.
            read_timeout: Timeout for reading response data in seconds.
                Defaults to 30.0.
            write_timeout: Timeout for sending request data in seconds.
                Defaults to 30.0.
            pool_timeout: Timeout for acquiring a connection from the pool
                in seconds. Defaults to 5.0.
            max_connections: Maximum number of connections in the pool.
                Defaults to 100.
            max_keepalive_connections: Maximum number of keepalive connections
                in the pool. Defaults to 20.
            keepalive_expiry: Time in seconds to keep idle connections alive.
                Defaults to 5.0.
        """
        self._url = url.rstrip("/")
        self._cert = cert
        self._verify = verify
        self._timeout = timeout

        # Configure connection pool limits for connection lifecycle management
        limits = httpx.Limits(
            max_connections=max_connections,
            max_keepalive_connections=max_keepalive_connections,
            keepalive_expiry=keepalive_expiry,
        )

        # Configure timeouts for connection lifecycle
        timeout_config = httpx.Timeout(
            timeout=timeout,
            connect=connect_timeout,
            read=read_timeout,
            write=write_timeout,
            pool=pool_timeout,
        )

        # Create client with connection pooling and keepalive
        self._client = httpx.Client(
            cert=cert,
            verify=verify,
            timeout=timeout_config,
            limits=limits,
        )

    def append(
        self, event: dict[str, Any], *, idempotency_key: str | None = None
    ) -> AppendResult:
        """Append an event to the Event Journal via HTTP.

        This method implements strict semantics:
        - Only returns AppendResult after durable acknowledgment from the Journal
        - All failures raise exceptions (no silent drops)
        - Clear error taxonomy for retry decisions

        Args:
            event: Event envelope as a dictionary.
            idempotency_key: Optional idempotency key for deduplication.

        Returns:
            AppendResult containing the offset, ingested_ts, and status.
            This is only returned after the Journal has durably acknowledged
            the event.

        Raises:
            TransientError: For retryable failures (network errors, timeouts,
                5xx server errors). Adapters should retry with the same
                idempotency key.
            JournalError: For permanent failures (validation errors, 4xx
                client errors). Do not retry without fixing the issue.
            BackpressureError: When the Journal is under pressure and cannot
                accept events. Adapters must handle this explicitly.
            TransportError: For other transport-level failures (fallback).
        """
        url = f"{self._url}/v1/append"
        headers = {"Content-Type": "application/json"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        try:
            response = self._client.post(
                url,
                json=event,
                headers=headers,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code
            # 5xx errors are transient (server errors, temporary unavailability)
            if status_code >= 500:
                # Check for specific backpressure indicators
                if status_code == 503:  # Service Unavailable
                    raise BackpressureError(
                        f"Journal unavailable: {status_code} - {e.response.text}"
                    ) from e
                raise TransientError(
                    f"Journal service error (retryable): {status_code} - {e.response.text}"
                ) from e
            # 429 Too Many Requests indicates backpressure
            elif status_code == 429:
                raise BackpressureError(
                    f"Journal rate limited: {status_code} - {e.response.text}"
                ) from e
            # 4xx errors are permanent (client errors, validation failures)
            else:
                raise JournalError(
                    f"Journal rejected event (permanent): {status_code} - {e.response.text}"
                ) from e
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            # Connection errors are transient
            raise TransientError(f"Connection failed (retryable): {e}") from e
        except httpx.TimeoutException as e:
            # Timeouts are transient
            raise TransientError(f"Request timeout (retryable): {e}") from e
        except httpx.HTTPError as e:
            # Other HTTP errors are transient
            raise TransientError(f"HTTP transport error (retryable): {e}") from e

        # Parse response - this must succeed for the append to be considered successful
        try:
            data = response.json()
        except json.JSONDecodeError as e:
            # Invalid JSON response is a transport error (should not happen)
            raise TransportError(f"Invalid JSON response from Journal: {e}") from e

        # Validate response is a dictionary
        if not isinstance(data, dict):
            raise TransportError(
                f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
            )

        # Validate required fields - ensure we have a complete, durable acknowledgment
        try:
            offset = data["offset"]
            ingested_ts = data["ingested_ts"]
            status = data.get("status", "success")
        except KeyError as e:
            # Missing required fields means we don't have a durable ack
            raise TransportError(
                f"Invalid response format from Journal: missing required field '{e.args[0]}'"
            ) from e

        # Only return AppendResult after we have confirmed durable acknowledgment
        return AppendResult(
            offset=offset,
            ingested_ts=ingested_ts,
            status=status,
        )

    def close(self) -> None:
        """Close the HTTP client and release resources."""
        self._client.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    def get_backpressure_state(self) -> BackpressureState:
        """Query the current backpressure state of the Event Journal via HTTP.

        This method queries the Journal's backpressure endpoint to determine
        the current state. The Journal returns a state value that indicates
        whether adapters should continue, slow down, or pause operations.

        Returns:
            BackpressureState indicating the current state of the Journal.

        Raises:
            TransientError: For retryable failures (network errors, timeouts,
                5xx server errors). Adapters may retry.
            TransportError: For other transport-level failures (fallback).
        """
        url = f"{self._url}/v1/backpressure"

        try:
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code
            # 5xx errors are transient (server errors, temporary unavailability)
            if status_code >= 500:
                raise TransientError(
                    f"Journal service error (retryable): {status_code} - {e.response.text}"
                ) from e
            # 4xx errors are permanent (client errors)
            else:
                raise TransportError(
                    f"Journal rejected backpressure query (permanent): "
                    f"{status_code} - {e.response.text}"
                ) from e
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            # Connection errors are transient, but indicate journal is unavailable
            raise TransientError(f"Connection failed (retryable): {e}") from e
        except httpx.TimeoutException as e:
            # Timeouts are transient
            raise TransientError(f"Request timeout (retryable): {e}") from e
        except httpx.HTTPError as e:
            # Other HTTP errors are transient
            raise TransientError(f"HTTP transport error (retryable): {e}") from e

        # Parse response
        try:
            data = response.json()
        except (json.JSONDecodeError, ValueError) as e:
            raise TransportError(f"Invalid JSON response from Journal: {e}") from e

        # Validate response is a dictionary
        if not isinstance(data, dict):
            raise TransportError(
                f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
            )

        # Extract state from response
        state_str = data.get("state", "")
        if not state_str or not isinstance(state_str, str):
            raise TransportError(
                "Invalid response format from Journal: missing or invalid 'state' field"
            )

        state_str = state_str.upper()
        # Map string to BackpressureState enum
        try:
            return BackpressureState(state_str)
        except ValueError:
            # If state is not recognized, raise error
            raise TransportError(
                f"Unknown backpressure state from Journal: {state_str}"
            ) from None
