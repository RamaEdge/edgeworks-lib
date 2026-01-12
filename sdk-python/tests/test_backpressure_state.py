"""Tests for backpressure state API."""

import json
from unittest.mock import Mock, patch

import httpx
import pytest

from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.core.exceptions import TransientError, TransportError
from edgeworks_sdk.core.transport import JournalTransport
from edgeworks_sdk.models.backpressure import BackpressureState
from edgeworks_sdk.transports.http import HTTPTransport


class TestBackpressureStateEnum:
    """Test BackpressureState enum."""

    def test_backpressure_state_values(self):
        """Test that BackpressureState has all required values."""
        assert BackpressureState.OK == "OK"
        assert BackpressureState.BACKPRESSURE_ACTIVE == "BACKPRESSURE_ACTIVE"
        assert BackpressureState.JOURNAL_UNAVAILABLE == "JOURNAL_UNAVAILABLE"
        assert BackpressureState.DISK_PRESSURE == "DISK_PRESSURE"

    def test_backpressure_state_from_string(self):
        """Test creating BackpressureState from string values."""
        assert BackpressureState("OK") == BackpressureState.OK
        assert BackpressureState("BACKPRESSURE_ACTIVE") == BackpressureState.BACKPRESSURE_ACTIVE
        assert BackpressureState("JOURNAL_UNAVAILABLE") == BackpressureState.JOURNAL_UNAVAILABLE
        assert BackpressureState("DISK_PRESSURE") == BackpressureState.DISK_PRESSURE


class TestJournalClientBackpressureState:
    """Test JournalClient.get_backpressure_state()."""

    def test_client_get_backpressure_state_delegates_to_transport(self):
        """Test that client.get_backpressure_state() delegates to transport."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK

        client = JournalClient(transport=mock_transport)
        result = client.get_backpressure_state()

        assert result == BackpressureState.OK
        mock_transport.get_backpressure_state.assert_called_once()

    def test_client_get_backpressure_state_all_states(self):
        """Test that client.get_backpressure_state() returns all states."""
        mock_transport = Mock(spec=JournalTransport)

        states = [
            BackpressureState.OK,
            BackpressureState.BACKPRESSURE_ACTIVE,
            BackpressureState.JOURNAL_UNAVAILABLE,
            BackpressureState.DISK_PRESSURE,
        ]

        for state in states:
            mock_transport.get_backpressure_state.return_value = state
            client = JournalClient(transport=mock_transport)
            result = client.get_backpressure_state()
            assert result == state

    def test_client_get_backpressure_state_propagates_error(self):
        """Test that errors from transport are propagated."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.side_effect = TransientError("Connection failed")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(TransientError) as exc_info:
            client.get_backpressure_state()

        assert "Connection failed" in str(exc_info.value)


class TestHTTPTransportBackpressureState:
    """Test HTTPTransport.get_backpressure_state()."""

    def test_http_transport_get_backpressure_state_ok(self):
        """Test that OK state is returned correctly."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": "OK"}
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.get_backpressure_state()

            assert result == BackpressureState.OK
            mock_client.get.assert_called_once()
            call_args = mock_client.get.call_args
            assert call_args[0][0] == "https://journal:8080/v1/backpressure"
            # Headers may or may not be present (depending on ServiceAccount token)
            assert "headers" in call_args[1] or len(call_args[0]) == 1

    def test_http_transport_get_backpressure_state_backpressure_active(self):
        """Test that BACKPRESSURE_ACTIVE state is returned correctly."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": "BACKPRESSURE_ACTIVE"}
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.get_backpressure_state()

            assert result == BackpressureState.BACKPRESSURE_ACTIVE

    def test_http_transport_get_backpressure_state_journal_unavailable(self):
        """Test that JOURNAL_UNAVAILABLE state is returned correctly."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": "JOURNAL_UNAVAILABLE"}
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.get_backpressure_state()

            assert result == BackpressureState.JOURNAL_UNAVAILABLE

    def test_http_transport_get_backpressure_state_disk_pressure(self):
        """Test that DISK_PRESSURE state is returned correctly."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": "DISK_PRESSURE"}
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.get_backpressure_state()

            assert result == BackpressureState.DISK_PRESSURE

    def test_http_transport_get_backpressure_state_case_insensitive(self):
        """Test that state values are case-insensitive (converted to uppercase)."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": "ok"}  # lowercase
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.get_backpressure_state()

            assert result == BackpressureState.OK

    def test_http_transport_get_backpressure_state_5xx_error(self):
        """Test that 5xx errors raise TransientError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 500
            mock_response.text = "Internal Server Error"
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server Error", request=Mock(), response=mock_response
            )
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.get_backpressure_state()

            assert "500" in str(exc_info.value)
            assert "retryable" in str(exc_info.value)

    def test_http_transport_get_backpressure_state_4xx_error(self):
        """Test that 4xx errors raise TransportError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 400
            mock_response.text = "Bad Request"
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Bad Request", request=Mock(), response=mock_response
            )
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.get_backpressure_state()

            assert "400" in str(exc_info.value)
            assert "permanent" in str(exc_info.value)

    def test_http_transport_get_backpressure_state_connection_error(self):
        """Test that connection errors raise TransientError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.get.side_effect = httpx.ConnectError("Connection refused")
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.get_backpressure_state()

            assert "Connection refused" in str(exc_info.value)
            assert "retryable" in str(exc_info.value)

    def test_http_transport_get_backpressure_state_timeout(self):
        """Test that timeouts raise TransientError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.get.side_effect = httpx.TimeoutException("Request timeout")
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransientError) as exc_info:
                transport.get_backpressure_state()

            assert "timeout" in str(exc_info.value).lower()
            assert "retryable" in str(exc_info.value)

    def test_http_transport_get_backpressure_state_invalid_json(self):
        """Test that invalid JSON responses raise TransportError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.get_backpressure_state()

            assert "Invalid JSON" in str(exc_info.value)

    def test_http_transport_get_backpressure_state_missing_state_field(self):
        """Test that missing state field raises TransportError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}  # Missing 'state' field
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.get_backpressure_state()

            assert "state" in str(exc_info.value).lower()
            error_msg = str(exc_info.value).lower()
            assert "missing" in error_msg or "invalid" in error_msg

    def test_http_transport_get_backpressure_state_non_string_value(self):
        """Test that non-string state values raise TransportError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": 123}  # Non-string value
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.get_backpressure_state()

            assert "state" in str(exc_info.value).lower()
            error_msg = str(exc_info.value).lower()
            assert "missing" in error_msg or "invalid" in error_msg

    def test_http_transport_get_backpressure_state_unknown_state(self):
        """Test that unknown state values raise TransportError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"state": "UNKNOWN_STATE"}
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.get_backpressure_state()

            assert "UNKNOWN_STATE" in str(exc_info.value)
            assert "Unknown backpressure state" in str(exc_info.value)

    def test_http_transport_get_backpressure_state_non_dict_response(self):
        """Test that non-dict JSON responses raise TransportError."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = ["not", "a", "dict"]  # List instead of dict
            mock_response.raise_for_status = Mock()
            mock_client.get.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(TransportError) as exc_info:
                transport.get_backpressure_state()

            assert "expected dict" in str(exc_info.value).lower()
            assert "list" in str(exc_info.value).lower()
