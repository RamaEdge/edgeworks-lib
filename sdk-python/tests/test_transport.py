"""Tests for the Journal transport interface."""

from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.transport import JournalTransport
from edgeworks_sdk.transports.http import HTTPTransport


class TestJournalTransport:
    """Test the abstract JournalTransport interface."""

    def test_transport_is_abstract(self):
        """Test that JournalTransport cannot be instantiated directly."""
        with pytest.raises(TypeError):
            JournalTransport()

    def test_transport_requires_append_method(self):
        """Test that concrete transports must implement append()."""

        class IncompleteTransport(JournalTransport):
            pass

        with pytest.raises(TypeError):
            IncompleteTransport()

    def test_concrete_transport_implements_append(self):
        """Test that a concrete transport can be created."""

        class MockTransport(JournalTransport):
            def append(self, event, *, idempotency_key=None):
                return AppendResult(
                    offset=1, ingested_ts="2026-01-08T10:15:30.123Z", status="success"
                )

        transport = MockTransport()
        result = transport.append({"test": "event"})
        assert isinstance(result, AppendResult)
        assert result.offset == 1


class TestHTTPTransport:
    """Test the HTTP transport implementation."""

    def test_http_transport_init(self):
        """Test HTTPTransport initialization."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            assert transport._url == "https://journal:8080"
            assert transport._timeout == 30.0
            assert transport._verify is True
            mock_client_class.assert_called_once()

    def test_http_transport_init_with_cert(self):
        """Test HTTPTransport initialization with mTLS certificate."""
        with patch("httpx.Client"):
            transport = HTTPTransport(
                url="https://journal:8080",
                cert=("/path/to/cert.pem", "/path/to/key.pem"),
                verify="/path/to/ca.pem",
                timeout=60.0,
            )
            assert transport._cert == ("/path/to/cert.pem", "/path/to/key.pem")
            assert transport._verify == "/path/to/ca.pem"
            assert transport._timeout == 60.0

    def test_http_transport_append_success(self):
        """Test successful append via HTTP transport."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {"temperature": 23.5},
        }

        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.append(event)

            assert isinstance(result, AppendResult)
            assert result.offset == 42
            assert result.ingested_ts == "2026-01-08T10:15:30.456Z"
            assert result.status == "success"
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert call_args[0][0] == "https://journal:8080/v1/append"
            assert call_args[1]["json"] == event
            assert "Content-Type" in call_args[1]["headers"]

    def test_http_transport_append_with_idempotency_key(self):
        """Test append with idempotency key."""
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
        mock_response.json.return_value = {
            "offset": 100,
            "ingested_ts": "2026-01-08T10:15:30.789Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.append(event, idempotency_key="key-123")

            assert result.offset == 100
            call_args = mock_client.post.call_args
            assert call_args[1]["headers"]["Idempotency-Key"] == "key-123"

    def test_http_transport_append_network_error(self):
        """Test that network errors raise TransportError."""
        import httpx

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
            # Use httpx.ConnectError which is a subclass of HTTPError
            mock_client.post.side_effect = httpx.ConnectError("Connection refused")
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.append(event)
            assert "Connection refused" in str(exc_info.value)

    def test_http_transport_append_journal_rejection(self):
        """Test that Journal rejections raise JournalError."""
        import httpx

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

    def test_http_transport_append_server_error(self):
        """Test that server errors raise TransportError."""
        import httpx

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
            with pytest.raises(TransportError) as exc_info:
                transport.append(event)
            assert "Journal service error" in str(exc_info.value)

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

    def test_http_transport_context_manager(self):
        """Test HTTPTransport as a context manager."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            with HTTPTransport(url="https://journal:8080") as transport:
                assert transport is not None

            mock_client.close.assert_called_once()

    def test_http_transport_close(self):
        """Test HTTPTransport close method."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            transport.close()

            mock_client.close.assert_called_once()

    def test_http_transport_append_durable_ack_required(self):
        """Test that append() only returns AppendResult after durable ack."""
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

        # Valid response with all required fields
        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.append(event)

            # Only returns after we have offset and ingested_ts (durable ack)
            assert isinstance(result, AppendResult)
            assert result.offset == 42
            assert result.ingested_ts == "2026-01-08T10:15:30.456Z"
            assert result.status == "success"

    def test_http_transport_append_missing_offset_raises_error(self):
        """Test that missing offset in response raises error (no silent drop)."""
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

        # Response missing required 'offset' field
        mock_response = Mock()
        mock_response.json.return_value = {
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.append(event)
            assert "missing required field 'offset'" in str(exc_info.value)

    def test_http_transport_append_missing_ingested_ts_raises_error(self):
        """Test that missing ingested_ts in response raises error (no silent drop)."""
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

        # Response missing required 'ingested_ts' field
        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.append(event)
            assert "missing required field 'ingested_ts'" in str(exc_info.value)

    def test_http_transport_append_transient_error_5xx(self):
        """Test that 5xx errors raise TransientError (retryable)."""
        import httpx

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

    def test_http_transport_append_transient_error_connection(self):
        """Test that connection errors raise TransientError (retryable)."""
        import httpx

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
        import httpx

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

    def test_http_transport_append_permanent_error_4xx(self):
        """Test that 4xx errors raise JournalError (permanent, non-retryable)."""
        import httpx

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

    def test_http_transport_append_backpressure_error_503(self):
        """Test that 503 errors raise BackpressureError."""
        import httpx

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
        import httpx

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

        import httpx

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
            result = transport.append(event, idempotency_key=idempotency_key)
            assert isinstance(result, AppendResult)
            assert result.offset == 42

            # Verify idempotency key was sent in both attempts
            assert mock_client.post.call_count == 2
            first_call_headers = mock_client.post.call_args_list[0][1]["headers"]
            second_call_headers = mock_client.post.call_args_list[1][1]["headers"]
            assert first_call_headers["Idempotency-Key"] == idempotency_key
            assert second_call_headers["Idempotency-Key"] == idempotency_key
