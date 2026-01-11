"""HTTP transport implementation for the EdgeWorks Adapter SDK.

This module provides an HTTP-based transport implementation using mTLS
for secure communication with the Event Journal.
"""

import json
from typing import Any

import httpx

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.exceptions import JournalError, TransportError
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

        Args:
            event: Event envelope as a dictionary.
            idempotency_key: Optional idempotency key for deduplication.

        Returns:
            AppendResult containing the offset, ingested_ts, and status.

        Raises:
            TransportError: If the HTTP request fails (network error,
                connection refused, timeout, etc.).
            JournalError: If the Journal rejects the event (validation
                error, backpressure, etc.).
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
            # HTTPStatusError is a subclass of HTTPError, so check it first
            if e.response.status_code >= 500:
                raise TransportError(f"Journal service error: {e.response.status_code}") from e
            else:
                raise JournalError(
                    f"Journal rejected event: {e.response.status_code} - {e.response.text}"
                ) from e
        except httpx.HTTPError as e:
            # Catch other HTTP errors (network errors, timeouts, etc.)
            raise TransportError(f"HTTP transport error: {e}") from e

        try:
            data = response.json()
            return AppendResult(
                offset=data["offset"],
                ingested_ts=data["ingested_ts"],
                status=data.get("status", "success"),
            )
        except (KeyError, json.JSONDecodeError) as e:
            raise TransportError(f"Invalid response format from Journal: {e}") from e

    def close(self) -> None:
        """Close the HTTP client and release resources."""
        self._client.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
