"""HTTP transport implementation for the EdgeWorks Adapter SDK.

This module provides an HTTP-based transport implementation using mTLS
for secure communication with the Event Journal.
"""

import json
from typing import Any

import httpx

from edgeworks_sdk.config import (
    DEFAULT_CONNECT_TIMEOUT,
    DEFAULT_KEEPALIVE_EXPIRY,
    DEFAULT_MAX_CONNECTIONS,
    DEFAULT_MAX_KEEPALIVE_CONNECTIONS,
    DEFAULT_POOL_TIMEOUT,
    DEFAULT_READ_TIMEOUT,
    DEFAULT_TIMEOUT,
    DEFAULT_WRITE_TIMEOUT,
)
from edgeworks_sdk.core.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.core.transport import JournalTransport
from edgeworks_sdk.helpers.certificates import CertificateError, validate_certificates
from edgeworks_sdk.helpers.logging import extract_correlation_ids, get_logger
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.models.backpressure import BackpressureState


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
        cert_path: str | None = None,
        key_path: str | None = None,
        verify: str | bool | None = True,
        timeout: float = DEFAULT_TIMEOUT,
        connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
        read_timeout: float = DEFAULT_READ_TIMEOUT,
        write_timeout: float = DEFAULT_WRITE_TIMEOUT,
        pool_timeout: float = DEFAULT_POOL_TIMEOUT,
        max_connections: int = DEFAULT_MAX_CONNECTIONS,
        max_keepalive_connections: int = DEFAULT_MAX_KEEPALIVE_CONNECTIONS,
        keepalive_expiry: float = DEFAULT_KEEPALIVE_EXPIRY,
        edge_id: str | None = None,
        device_id: str | None = None,
        adapter_id: str | None = None,
        require_cert: bool = False,
    ):
        """Initialize the HTTP transport with connection lifecycle management.

        Args:
            url: Base URL of the Event Journal service (e.g.,
                "https://journal:8080").
            cert: Optional tuple of (cert_path, key_path) for client
                certificate (mTLS). Deprecated: use cert_path and key_path instead.
                If provided, cert_path and key_path are ignored.
            cert_path: Path to client certificate file for mTLS. Required if require_cert is True.
            key_path: Path to client private key file for mTLS. Required if require_cert is True.
            verify: Path to CA certificate file for server verification, or
                True/False to enable/disable verification. Defaults to True.
            timeout: Overall request timeout in seconds. Defaults to DEFAULT_TIMEOUT.
            connect_timeout: Timeout for establishing a connection in seconds.
                Defaults to DEFAULT_CONNECT_TIMEOUT.
            read_timeout: Timeout for reading response data in seconds.
                Defaults to DEFAULT_READ_TIMEOUT.
            write_timeout: Timeout for sending request data in seconds.
                Defaults to DEFAULT_WRITE_TIMEOUT.
            pool_timeout: Timeout for acquiring a connection from the pool
                in seconds. Defaults to DEFAULT_POOL_TIMEOUT.
            max_connections: Maximum number of connections in the pool.
                Defaults to DEFAULT_MAX_CONNECTIONS.
            max_keepalive_connections: Maximum number of keepalive connections
                in the pool. Defaults to DEFAULT_MAX_KEEPALIVE_CONNECTIONS.
            keepalive_expiry: Time in seconds to keep idle connections alive.
                Defaults to DEFAULT_KEEPALIVE_EXPIRY.
            edge_id: Optional edge ID to include in log records.
            device_id: Optional device ID to include in log records.
            adapter_id: Optional adapter ID to include in log records.
            require_cert: If True, client certificates are required and must be valid.
                The SDK will refuse to start without valid certificates. Defaults to False
                (mTLS is optional by default).

        Raises:
            CertificateError: If require_cert is True and certificates are missing,
                invalid, or unreadable.

        See docs/sdk/usage.md for detailed usage examples and configuration guidance.
        """
        self._url = url.rstrip("/")
        self._verify = verify
        self._timeout = timeout
        self._connect_timeout = connect_timeout
        self._read_timeout = read_timeout
        self._write_timeout = write_timeout
        self._pool_timeout = pool_timeout
        self._max_connections = max_connections
        self._max_keepalive_connections = max_keepalive_connections
        self._keepalive_expiry = keepalive_expiry
        self._logger = get_logger(
            __name__, edge_id=edge_id, device_id=device_id, adapter_id=adapter_id
        )

        # Handle certificate configuration
        # Support both old (cert tuple) and new (cert_path/key_path) APIs
        if cert is not None:
            # Legacy API: extract paths from tuple
            cert_path, key_path = cert
            # Check for partial configuration after unpacking
            if (cert_path is None) != (key_path is None):
                # One is None, the other is not - partial config
                raise CertificateError(
                    "Both cert_path and key_path must be provided for mTLS. "
                    "Provide both paths or neither."
                )
        elif cert_path is not None and key_path is not None:
            # New API: use provided paths
            pass
        elif cert_path is not None or key_path is not None:
            # Partial certificate configuration - both must be provided
            raise CertificateError(
                "Both cert_path and key_path must be provided for mTLS. "
                "Provide both paths or neither."
            )
        else:
            # No certificates provided
            cert_path = None
            key_path = None

        # Validate certificates if provided
        if require_cert and (cert_path is None or key_path is None):
            # Certificates are required but not provided
            raise CertificateError(
                "Client certificate and key paths are required for mTLS. "
                "Set cert_path and key_path when creating HTTPTransport."
            )
        if cert_path is not None and key_path is not None:
            try:
                validate_certificates(cert_path, key_path)
            except CertificateError as e:
                # Log error and re-raise - SDK refuses to start without valid identity
                self._logger.error(f"Failed to validate client certificates: {e}")
                raise

        # Get certificate tuple for httpx client
        cert_tuple = None
        if cert_path is not None and key_path is not None:
            cert_tuple = (cert_path, key_path)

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
            cert=cert_tuple,
            verify=verify,
            timeout=timeout_config,
            limits=limits,
        )

    def append(self, event: dict[str, Any], *, idempotency_key: str | None = None) -> AppendResult:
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
        # Extract correlation IDs from event for logging
        correlation_ids = extract_correlation_ids(event)
        logger = get_logger(
            __name__,
            edge_id=correlation_ids.get("edge_id")
            if correlation_ids.get("edge_id") is not None
            else self._logger.edge_id,
            device_id=correlation_ids.get("device_id")
            if correlation_ids.get("device_id") is not None
            else self._logger.device_id,
            adapter_id=correlation_ids.get("adapter_id")
            if correlation_ids.get("adapter_id") is not None
            else self._logger.adapter_id,
        )

        url = f"{self._url}/v1/append"
        headers = {"Content-Type": "application/json"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        try:
            logger.debug(f"Appending event to {url}")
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
                    logger.warning(f"Journal unavailable: {status_code} - {e.response.text}")
                    raise BackpressureError(
                        f"Journal unavailable: {status_code} - {e.response.text}"
                    ) from e
                logger.warning(
                    f"Journal service error (retryable): {status_code} - {e.response.text}"
                )
                raise TransientError(
                    f"Journal service error (retryable): {status_code} - {e.response.text}"
                ) from e
            # 429 Too Many Requests indicates backpressure
            elif status_code == 429:
                logger.warning(f"Journal rate limited: {status_code} - {e.response.text}")
                raise BackpressureError(
                    f"Journal rate limited: {status_code} - {e.response.text}"
                ) from e
            # 4xx errors are permanent (client errors, validation failures)
            else:
                logger.error(
                    f"Journal rejected event (permanent): {status_code} - {e.response.text}"
                )
                raise JournalError(
                    f"Journal rejected event (permanent): {status_code} - {e.response.text}"
                ) from e
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            # Connection errors are transient
            logger.warning(f"Connection failed (retryable): {e}")
            raise TransientError(f"Connection failed (retryable): {e}") from e
        except httpx.TimeoutException as e:
            # Timeouts are transient
            logger.warning(f"Request timeout (retryable): {e}")
            raise TransientError(f"Request timeout (retryable): {e}") from e
        except httpx.HTTPError as e:
            # Other HTTP errors are transient
            logger.warning(f"HTTP transport error (retryable): {e}")
            raise TransientError(f"HTTP transport error (retryable): {e}") from e

        # Parse response - this must succeed for the append to be considered successful
        try:
            data = response.json()
        except json.JSONDecodeError as e:
            # Invalid JSON response is a transport error (should not happen)
            logger.error(f"Invalid JSON response from Journal: {e}")
            raise TransportError(f"Invalid JSON response from Journal: {e}") from e

        # Validate response is a dictionary
        if not isinstance(data, dict):
            logger.error(
                f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
            )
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
            logger.error(
                f"Invalid response format from Journal: missing required field '{e.args[0]}'"
            )
            raise TransportError(
                f"Invalid response format from Journal: missing required field '{e.args[0]}'"
            ) from e

        logger.debug(f"Event appended successfully at offset {offset}")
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
            self._logger.debug(f"Querying backpressure state from {url}")
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code
            # 5xx errors are transient (server errors, temporary unavailability)
            if status_code >= 500:
                self._logger.warning(
                    f"Journal service error (retryable): {status_code} - {e.response.text}"
                )
                raise TransientError(
                    f"Journal service error (retryable): {status_code} - {e.response.text}"
                ) from e
            # 4xx errors are permanent (client errors)
            else:
                self._logger.error(
                    f"Journal rejected backpressure query (permanent): "
                    f"{status_code} - {e.response.text}"
                )
                raise TransportError(
                    f"Journal rejected backpressure query (permanent): "
                    f"{status_code} - {e.response.text}"
                ) from e
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            # Connection errors are transient, but indicate journal is unavailable
            self._logger.warning(f"Connection failed (retryable): {e}")
            raise TransientError(f"Connection failed (retryable): {e}") from e
        except httpx.TimeoutException as e:
            # Timeouts are transient
            self._logger.warning(f"Request timeout (retryable): {e}")
            raise TransientError(f"Request timeout (retryable): {e}") from e
        except httpx.HTTPError as e:
            # Other HTTP errors are transient
            self._logger.warning(f"HTTP transport error (retryable): {e}")
            raise TransientError(f"HTTP transport error (retryable): {e}") from e

        # Parse response
        try:
            data = response.json()
        except (json.JSONDecodeError, ValueError) as e:
            self._logger.error(f"Invalid JSON response from Journal: {e}")
            raise TransportError(f"Invalid JSON response from Journal: {e}") from e

        # Validate response is a dictionary
        if not isinstance(data, dict):
            self._logger.error(
                f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
            )
            raise TransportError(
                f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
            )

        # Extract state from response
        state_str = data.get("state", "")
        if not state_str or not isinstance(state_str, str):
            self._logger.error(
                "Invalid response format from Journal: missing or invalid 'state' field"
            )
            raise TransportError(
                "Invalid response format from Journal: missing or invalid 'state' field"
            )

        state_str = state_str.upper()
        # Map string to BackpressureState enum
        try:
            state = BackpressureState(state_str)
            self._logger.debug(f"Backpressure state: {state.value}")
            return state
        except ValueError:
            # If state is not recognized, raise error
            self._logger.error(f"Unknown backpressure state from Journal: {state_str}")
            raise TransportError(f"Unknown backpressure state from Journal: {state_str}") from None
