"""HTTP transport implementation for the EdgeWorks Adapter SDK.

This module provides an HTTP-based transport implementation using mTLS
for secure communication with the Event Journal.
"""

import json
from typing import Any

import httpx

from edgeworks_sdk.append_result import AppendResult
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
    It can be configured with custom certificates and timeouts.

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
    ):
        """Initialize the HTTP transport.

        Args:
            url: Base URL of the Event Journal service (e.g.,
                "https://journal:8080").
            cert: Optional tuple of (cert_path, key_path) for client
                certificate (mTLS). If None, no client certificate is used.
            verify: Path to CA certificate file for server verification, or
                True/False to enable/disable verification. Defaults to True.
            timeout: Request timeout in seconds. Defaults to 30.0.
        """
        self._url = url.rstrip("/")
        self._cert = cert
        self._verify = verify
        self._timeout = timeout
        self._client = httpx.Client(
            cert=cert,
            verify=verify,
            timeout=timeout,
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
