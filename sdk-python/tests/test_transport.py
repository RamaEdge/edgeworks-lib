"""Tests for the Journal transport interface."""

from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.exceptions import JournalError, TransportError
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

    def test_http_transport_append_invalid_response(self):
        """Test that invalid response format raises TransportError."""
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
        mock_response.json.side_effect = KeyError("offset")
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.append(event)
            assert "Invalid response format" in str(exc_info.value)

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
