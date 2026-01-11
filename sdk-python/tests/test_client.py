"""Tests for the Journal client."""

from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.client import JournalClient
from edgeworks_sdk.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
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

    def test_client_append_retries_on_transient_error(self):
        """Test that client retries on TransientError and succeeds after retry."""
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
        # First attempt fails with transient error, second succeeds
        mock_transport.append.side_effect = [
            TransientError("Connection timeout"),
            AppendResult(offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"),
        ]

        with patch("time.sleep"):  # Speed up test by mocking sleep
            client = JournalClient(transport=mock_transport)
            result = client.append(event, idempotency_key="key-123")

        assert result.offset == 42
        assert mock_transport.append.call_count == 2
        # Verify idempotency key preserved across retries
        assert mock_transport.append.call_args_list[0][1]["idempotency_key"] == "key-123"
        assert mock_transport.append.call_args_list[1][1]["idempotency_key"] == "key-123"

    def test_client_append_retries_exhausted_raises_error(self):
        """Test that after all retries are exhausted, TransientError is raised."""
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
        # All attempts fail with transient error
        mock_transport.append.side_effect = TransientError("Connection timeout")

        with patch("time.sleep"):  # Speed up test by mocking sleep
            client = JournalClient(transport=mock_transport, max_retries=2)
            with pytest.raises(TransientError) as exc_info:
                client.append(event, idempotency_key="key-123")

        assert "Connection timeout" in str(exc_info.value)
        # Should have tried 3 times (initial + 2 retries)
        assert mock_transport.append.call_count == 3
        # Verify idempotency key preserved across all retries
        for call in mock_transport.append.call_args_list:
            assert call[1]["idempotency_key"] == "key-123"

    def test_client_append_no_retry_on_permanent_error(self):
        """Test that permanent errors (JournalError) are not retried."""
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
        # Should not retry permanent errors
        assert mock_transport.append.call_count == 1

    def test_client_append_no_retry_on_backpressure_error(self):
        """Test that BackpressureError is not retried."""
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
        mock_transport.append.side_effect = BackpressureError("Journal unavailable")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(BackpressureError) as exc_info:
            client.append(event)

        assert "Journal unavailable" in str(exc_info.value)
        # Should not retry backpressure errors
        assert mock_transport.append.call_count == 1

    def test_client_append_retry_disabled(self):
        """Test that retries can be disabled by setting max_retries=0."""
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
        mock_transport.append.side_effect = TransientError("Connection timeout")

        client = JournalClient(transport=mock_transport, max_retries=0)
        with pytest.raises(TransientError):
            client.append(event)

        # Should only try once (no retries)
        assert mock_transport.append.call_count == 1

    def test_client_append_retry_exponential_backoff(self):
        """Test that retries use exponential backoff."""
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
        # First two attempts fail, third succeeds
        mock_transport.append.side_effect = [
            TransientError("Connection timeout"),
            TransientError("Connection timeout"),
            AppendResult(offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"),
        ]

        with patch("time.sleep") as mock_sleep:
            client = JournalClient(transport=mock_transport, max_retries=2)
            result = client.append(event)

        assert result.offset == 42
        # Should have slept twice: 1s (2^0), 2s (2^1)
        assert mock_sleep.call_count == 2
        assert mock_sleep.call_args_list[0][0][0] == 1.0  # 2^0 = 1
        assert mock_sleep.call_args_list[1][0][0] == 2.0  # 2^1 = 2

    def test_client_append_propagates_backpressure_error(self):
        """Test that BackpressureError is propagated from transport."""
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
        mock_transport.append.side_effect = BackpressureError("Journal unavailable")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(BackpressureError) as exc_info:
            client.append(event)
        assert "Journal unavailable" in str(exc_info.value)

    def test_client_append_strict_semantics_no_silent_drops(self):
        """Test that append() never silently drops events - always returns or raises."""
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

        # Success case: returns AppendResult
        mock_transport = Mock(spec=JournalTransport)
        expected_result = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)
        result = client.append(event)
        assert isinstance(result, AppendResult)
        assert result.offset == 42

        # Failure case: always raises exception (never returns None)
        mock_transport.append.side_effect = TransientError("Network error")
        with pytest.raises(TransientError):
            client.append(event)

        # Another failure case: permanent error
        mock_transport.append.side_effect = JournalError("Validation error")
        with pytest.raises(JournalError):
            client.append(event)
