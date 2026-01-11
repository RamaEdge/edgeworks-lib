"""Tests for HTTP transport connection lifecycle management."""

from unittest.mock import Mock, patch

import httpx
import pytest

from edgeworks_sdk.core.exceptions import TransientError
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.transports.http import HTTPTransport


class TestHTTPTransportConnectionPooling:
    """Test connection pooling configuration."""

    def test_http_transport_connection_pooling_config(self):
        """Test that connection pooling is configured correctly."""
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

            HTTPTransport(
                url="https://journal:8080",
                max_connections=50,
                max_keepalive_connections=10,
                keepalive_expiry=10.0,
            )

            # Verify limits were configured with correct values
            mock_limits_class.assert_called_once_with(
                max_connections=50,
                max_keepalive_connections=10,
                keepalive_expiry=10.0,
            )

    def test_http_transport_keepalive_reuses_connections(self):
        """Test that keepalive allows connection reuse across multiple appends."""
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
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits"),
            patch("httpx.Timeout"),
        ):
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(
                url="https://journal:8080",
                max_keepalive_connections=20,
                keepalive_expiry=5.0,
            )

            # Multiple appends should reuse the same client (connection pooling)
            result1 = transport.append(event)
            result2 = transport.append(event)
            result3 = transport.append(event)

            assert result1.offset == 42
            assert result2.offset == 42
            assert result3.offset == 42

            # All calls should use the same client instance (connection reuse)
            assert mock_client.post.call_count == 3
            assert mock_client_class.call_count == 1  # Client created once


class TestHTTPTransportTimeouts:
    """Test timeout configuration."""

    def test_http_transport_timeout_config(self):
        """Test that timeouts are configured correctly."""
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

            HTTPTransport(
                url="https://journal:8080",
                timeout=60.0,
                connect_timeout=15.0,
                read_timeout=45.0,
                write_timeout=45.0,
                pool_timeout=10.0,
            )

            # Verify timeout was configured with correct values
            mock_timeout_class.assert_called_once_with(
                timeout=60.0,
                connect=15.0,
                read=45.0,
                write=45.0,
                pool=10.0,
            )


class TestHTTPTransportReconnection:
    """Test reconnection handling."""

    def test_http_transport_reconnection_on_disconnect(self):
        """Test that transport handles reconnection on simulated disconnects."""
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

        # First attempt: connection error (simulated disconnect)
        # Second attempt: success (reconnected)
        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits"),
            patch("httpx.Timeout"),
        ):
            mock_client = Mock()
            # First call fails with connection error, second succeeds
            mock_client.post.side_effect = [
                httpx.ConnectError("Connection lost"),
                mock_response,
            ]
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")

            # First attempt fails with transient error (connection lost)
            with pytest.raises(TransientError) as exc_info:
                transport.append(event)
            assert "retryable" in str(exc_info.value).lower()
            assert "Connection lost" in str(exc_info.value)

            # Second attempt succeeds (reconnection handled by httpx)
            result = transport.append(event)
            assert isinstance(result, AppendResult)
            assert result.offset == 42

            # Verify both attempts were made
            assert mock_client.post.call_count == 2

    def test_http_transport_append_remains_correct_after_disconnect(self):
        """Test that append remains correct under simulated disconnects (THE-445 acceptance)."""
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
        idempotency_key = "test-key-123"

        # Simulate disconnect-reconnect scenario
        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 100,
            "ingested_ts": "2026-01-08T10:15:30.789Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits"),
            patch("httpx.Timeout"),
        ):
            mock_client = Mock()
            # Simulate: disconnect -> reconnect -> success
            mock_client.post.side_effect = [
                httpx.ConnectError("Connection refused"),
                httpx.ConnectTimeout("Connection timeout"),
                mock_response,  # Success after reconnection
            ]
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")

            # First two attempts fail with connection errors
            with pytest.raises(TransientError):
                transport.append(event, idempotency_key=idempotency_key)
            with pytest.raises(TransientError):
                transport.append(event, idempotency_key=idempotency_key)

            # Third attempt succeeds after reconnection
            result = transport.append(event, idempotency_key=idempotency_key)
            assert isinstance(result, AppendResult)
            assert result.offset == 100
            assert result.ingested_ts == "2026-01-08T10:15:30.789Z"
            assert result.status == "success"

            # Verify all attempts were made with same idempotency key
            assert mock_client.post.call_count == 3
            for call in mock_client.post.call_args_list:
                assert call[1]["headers"]["Idempotency-Key"] == idempotency_key
