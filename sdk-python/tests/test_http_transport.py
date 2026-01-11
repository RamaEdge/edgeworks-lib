"""Tests for HTTP transport initialization and basic functionality."""

from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.transports.http import HTTPTransport


class TestHTTPTransportInit:
    """Test HTTPTransport initialization."""

    def test_http_transport_init(self):
        """Test HTTPTransport initialization."""
        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits") as mock_limits_class,
            patch("httpx.Timeout") as mock_timeout_class,
        ):
            mock_client = Mock()
            mock_client_class.return_value = mock_client
            mock_limits = Mock()
            mock_limits_class.return_value = mock_limits
            mock_timeout = Mock()
            mock_timeout_class.return_value = mock_timeout

            transport = HTTPTransport(url="https://journal:8080")
            assert transport._url == "https://journal:8080"
            assert transport._timeout == 30.0
            assert transport._verify is True
            mock_client_class.assert_called_once()
            # Verify limits and timeout were configured
            mock_limits_class.assert_called_once()
            mock_timeout_class.assert_called_once()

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


class TestHTTPTransportAppend:
    """Test HTTP transport append operations."""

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
            with pytest.raises(Exception) as exc_info:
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
            with pytest.raises(Exception) as exc_info:
                transport.append(event)
            assert "missing required field 'ingested_ts'" in str(exc_info.value)


class TestHTTPTransportContextManager:
    """Test HTTPTransport context manager and resource management."""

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
