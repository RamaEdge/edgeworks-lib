"""Tests for HTTP transport error handling."""

from unittest.mock import Mock, patch

import httpx
import pytest

from edgeworks_sdk.core.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.transports.http import HTTPTransport


class TestHTTPTransportNetworkErrors:
    """Test network error handling."""

    def test_http_transport_append_network_error(self):
        """Test that network errors raise TransientError (retryable)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits"),
            patch("httpx.Timeout"),
        ):
            mock_client = Mock()
            mock_client.post.side_effect = httpx.ConnectError("Connection refused")
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.append(event)
            assert "Connection refused" in str(exc_info.value)
            assert "retryable" in str(exc_info.value).lower()

    def test_http_transport_append_transient_error_connection(self):
        """Test that connection errors raise TransientError (retryable)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.side_effect = httpx.ConnectError("Connection refused")
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.append(event)
            assert "retryable" in str(exc_info.value).lower()
            assert "Connection refused" in str(exc_info.value)

    def test_http_transport_append_transient_error_timeout(self):
        """Test that timeout errors raise TransientError (retryable)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.side_effect = httpx.TimeoutException("Request timeout")
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.append(event)
            assert "retryable" in str(exc_info.value).lower()
            assert "timeout" in str(exc_info.value).lower()


class TestHTTPTransportServerErrors:
    """Test server error handling."""

    def test_http_transport_append_server_error(self):
        """Test that server errors raise TransientError (retryable)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal server error"

        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits"),
            patch("httpx.Timeout"),
        ):
            mock_client = Mock()
            mock_request = Mock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Internal Server Error", request=mock_request, response=mock_response
            )
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.append(event)
            assert "Journal service error" in str(exc_info.value)
            assert "retryable" in str(exc_info.value).lower()

    def test_http_transport_append_transient_error_5xx(self):
        """Test that 5xx errors raise TransientError (retryable)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal server error"

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_request = Mock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Internal Server Error", request=mock_request, response=mock_response
            )
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.append(event)
            assert "retryable" in str(exc_info.value).lower()
            assert "500" in str(exc_info.value)


class TestHTTPTransportClientErrors:
    """Test client error handling."""

    def test_http_transport_append_journal_rejection(self):
        """Test that Journal rejections raise JournalError."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.status_code = 400
        mock_response.text = "Invalid event format"

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_request = Mock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Bad Request", request=mock_request, response=mock_response
            )
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(JournalError) as exc_info:
                transport.append(event)
            assert "Journal rejected event" in str(exc_info.value)

    def test_http_transport_append_permanent_error_4xx(self):
        """Test that 4xx errors raise JournalError (permanent, non-retryable)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.status_code = 400
        mock_response.text = "Invalid event format"

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_request = Mock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Bad Request", request=mock_request, response=mock_response
            )
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(JournalError) as exc_info:
                transport.append(event)
            assert "permanent" in str(exc_info.value).lower()
            assert "400" in str(exc_info.value)


class TestHTTPTransportBackpressureErrors:
    """Test backpressure error handling."""

    def test_http_transport_append_backpressure_error_503(self):
        """Test that 503 errors raise BackpressureError."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.status_code = 503
        mock_response.text = "Service unavailable"

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_request = Mock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Service Unavailable", request=mock_request, response=mock_response
            )
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(BackpressureError) as exc_info:
                transport.append(event)
            assert "unavailable" in str(exc_info.value).lower()

    def test_http_transport_append_backpressure_error_429(self):
        """Test that 429 errors raise BackpressureError."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.text = "Too many requests"

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_request = Mock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Too Many Requests", request=mock_request, response=mock_response
            )
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(BackpressureError) as exc_info:
                transport.append(event)
            assert "rate limited" in str(exc_info.value).lower()


class TestHTTPTransportResponseErrors:
    """Test response parsing error handling."""

    def test_http_transport_append_invalid_json_response(self):
        """Test that invalid JSON response raises TransportError."""
        import json

        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.json.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.append(event)
            assert "Invalid JSON response" in str(exc_info.value)


class TestHTTPTransportRetrySemantics:
    """Test retry semantics with idempotency."""

    def test_http_transport_append_retry_semantics_with_idempotency(self):
        """Test retry semantics: transient error then success with same idempotency key."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }
        idempotency_key = "test-adapter:device-123:temp:2026-01-08T10:15:30.123Z"

        # First attempt: transient error
        mock_response_error = Mock()
        mock_response_error.status_code = 500
        mock_response_error.text = "Internal server error"

        # Second attempt: success (deduplicated or new)
        mock_response_success = Mock()
        mock_response_success.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response_success.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_request = Mock()

            # First call raises transient error
            mock_response_error.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Internal Server Error", request=mock_request, response=mock_response_error
            )

            # Second call succeeds
            mock_response_success.raise_for_status = Mock()

            mock_client.post.side_effect = [
                mock_response_error,
                mock_response_success,
            ]
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")

            # First attempt fails with transient error
            with pytest.raises(TransientError):
                transport.append(event, idempotency_key=idempotency_key)

            # Retry with same idempotency key succeeds
            from edgeworks_sdk.models.append_result import AppendResult

            result = transport.append(event, idempotency_key=idempotency_key)
            assert isinstance(result, AppendResult)
            assert result.offset == 42

            # Verify idempotency key was sent in both attempts
            assert mock_client.post.call_count == 2
            first_call_headers = mock_client.post.call_args_list[0][1]["headers"]
            second_call_headers = mock_client.post.call_args_list[1][1]["headers"]
            assert first_call_headers["Idempotency-Key"] == idempotency_key
            assert second_call_headers["Idempotency-Key"] == idempotency_key
