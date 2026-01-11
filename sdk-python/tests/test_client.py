"""Tests for the Journal client."""

from unittest.mock import Mock

import pytest

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.client import JournalClient
from edgeworks_sdk.exceptions import JournalError, TransportError
from edgeworks_sdk.transport import JournalTransport


class TestJournalClient:
    """Test the Journal client."""

    def test_client_init(self):
        """Test JournalClient initialization."""
        mock_transport = Mock(spec=JournalTransport)
        client = JournalClient(transport=mock_transport)
        assert client._transport == mock_transport

    def test_client_append_delegates_to_transport(self):
        """Test that client.append() delegates to transport.append()."""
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

        expected_result = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        mock_transport = Mock(spec=JournalTransport)
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)
        result = client.append(event, idempotency_key="key-123")

        assert result == expected_result
        mock_transport.append.assert_called_once_with(event, idempotency_key="key-123")

    def test_client_append_propagates_transport_error(self):
        """Test that TransportError is propagated from transport."""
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

        mock_transport = Mock(spec=JournalTransport)
        mock_transport.append.side_effect = TransportError("Connection refused")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(TransportError) as exc_info:
            client.append(event)
        assert "Connection refused" in str(exc_info.value)

    def test_client_append_propagates_journal_error(self):
        """Test that JournalError is propagated from transport."""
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

        mock_transport = Mock(spec=JournalTransport)
        mock_transport.append.side_effect = JournalError("Invalid event format")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(JournalError) as exc_info:
            client.append(event)
        assert "Invalid event format" in str(exc_info.value)

    def test_client_transport_swappable(self):
        """Test that transport can be swapped without changing client code."""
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

        # First transport
        transport1 = Mock(spec=JournalTransport)
        transport1.append.return_value = AppendResult(
            offset=1, ingested_ts="2026-01-08T10:15:30.123Z", status="success"
        )

        client = JournalClient(transport=transport1)
        result1 = client.append(event)
        assert result1.offset == 1

        # Swap to different transport
        transport2 = Mock(spec=JournalTransport)
        transport2.append.return_value = AppendResult(
            offset=2, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=transport2)
        result2 = client.append(event)
        assert result2.offset == 2

        # Client code remains the same, only transport changed
        assert client.append(event).offset == 2
