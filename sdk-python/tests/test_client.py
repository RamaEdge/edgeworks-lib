"""Tests for the Journal client."""

from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.core.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.core.transport import JournalTransport
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.models.backpressure import BackpressureState


class TestJournalClient:
    """Test the Journal client."""

    def test_client_init(self):
        """Test JournalClient initialization."""
        mock_transport = Mock(spec=JournalTransport)
        client = JournalClient(transport=mock_transport)
        assert client._transport == mock_transport
        assert client._max_retries == 2
        assert client._max_block_time == 300.0
        assert client._block_retry_interval == 1.0

    def test_client_init_with_custom_params(self):
        """Test JournalClient initialization with custom parameters."""
        mock_transport = Mock(spec=JournalTransport)
        client = JournalClient(
            transport=mock_transport,
            max_retries=5,
            max_block_time=600.0,
            block_retry_interval=2.0,
        )
        assert client._max_retries == 5
        assert client._max_block_time == 600.0
        assert client._block_retry_interval == 2.0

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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = JournalError("Invalid event format")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(JournalError) as exc_info:
            client.append(event)
        assert "Invalid event format" in str(exc_info.value)
        # Should not retry permanent errors
        assert mock_transport.append.call_count == 1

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
        transport1.get_backpressure_state.return_value = BackpressureState.OK
        transport1.append.return_value = AppendResult(
            offset=1, ingested_ts="2026-01-08T10:15:30.123Z", status="success"
        )

        client = JournalClient(transport=transport1)
        result1 = client.append(event)
        assert result1.offset == 1

        # Swap to different transport
        transport2 = Mock(spec=JournalTransport)
        transport2.get_backpressure_state.return_value = BackpressureState.OK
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = JournalError("Invalid event format")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(JournalError) as exc_info:
            client.append(event)

        assert "Invalid event format" in str(exc_info.value)
        # Should not retry permanent errors
        assert mock_transport.append.call_count == 1

    def test_client_append_blocks_on_backpressure_then_succeeds(self):
        """Test that append() blocks when backpressure is active, then succeeds when it clears."""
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
        # First check shows backpressure, second shows OK, then append succeeds
        mock_transport.get_backpressure_state.side_effect = [
            BackpressureState.JOURNAL_UNAVAILABLE,
            BackpressureState.OK,
        ]
        mock_transport.append.return_value = expected_result

        with patch("time.sleep"):  # Speed up test by mocking sleep
            client = JournalClient(
                transport=mock_transport, max_block_time=60.0, block_retry_interval=0.1
            )
            result = client.append(event)

        assert result.offset == 42
        # Should have checked backpressure state twice (once blocked, once OK)
        assert mock_transport.get_backpressure_state.call_count == 2
        # Should have called append once after backpressure cleared
        assert mock_transport.append.call_count == 1

    def test_client_append_blocks_on_backpressure_timeout(self):
        """Test that append() raises BackpressureError when blocking timeout is reached."""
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
        # Always return backpressure
        mock_transport.get_backpressure_state.return_value = BackpressureState.DISK_PRESSURE

        # Use a counter to simulate time advancing
        # Start at 0, advance by block_retry_interval each sleep, then jump to 301
        time_counter = [0.0]
        call_count = [0]

        def mock_time():
            call_count[0] += 1
            # After first check (start_time) and second check (elapsed), advance time
            if call_count[0] == 2:
                time_counter[0] = 301.0
            return time_counter[0]

        def mock_sleep(duration):
            # Advance time by the sleep duration
            time_counter[0] += duration

        with patch("time.sleep", side_effect=mock_sleep), patch("time.time", side_effect=mock_time):
            client = JournalClient(
                transport=mock_transport, max_block_time=300.0, block_retry_interval=0.1
            )
            with pytest.raises(BackpressureError) as exc_info:
                client.append(event)

        assert "max_block_time" in str(exc_info.value)
        assert "DISK_PRESSURE" in str(exc_info.value)

    def test_client_append_blocks_on_backpressure_from_append_then_succeeds(self):
        """Test that append() blocks when BackpressureError is raised from append().

        Then succeeds when backpressure clears.
        """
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
        # Backpressure state check passes (OK), but append raises BackpressureError
        # (state may have changed between check and append)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = [
            BackpressureError("Journal unavailable"),
            expected_result,
        ]

        with patch("time.sleep"):  # Speed up test by mocking sleep
            client = JournalClient(
                transport=mock_transport, max_block_time=60.0, block_retry_interval=0.1
            )
            result = client.append(event)

        assert result.offset == 42
        # Should have called append twice (first blocked, second succeeded)
        assert mock_transport.append.call_count == 2

    def test_client_append_blocks_on_backpressure_from_append_timeout(self):
        """Test that append() raises BackpressureError when blocking on append() timeout."""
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
        # Backpressure state check passes (OK), but append always raises BackpressureError
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = BackpressureError("Journal unavailable")

        # Use a counter to simulate time advancing
        # Start at 0, advance by block_retry_interval each sleep, then jump to 301
        time_counter = [0.0]
        call_count = [0]

        def mock_time():
            call_count[0] += 1
            # After append_start_time and first elapsed check, advance time past timeout
            if call_count[0] == 3:
                time_counter[0] = 301.0
            return time_counter[0]

        def mock_sleep(duration):
            # Advance time by the sleep duration
            time_counter[0] += duration

        with patch("time.sleep", side_effect=mock_sleep), patch("time.time", side_effect=mock_time):
            client = JournalClient(
                transport=mock_transport, max_block_time=300.0, block_retry_interval=0.1
            )
            with pytest.raises(BackpressureError) as exc_info:
                client.append(event)

        assert "max_block_time" in str(exc_info.value)
        assert "Journal unavailable" in str(exc_info.value)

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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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

    def test_client_append_skips_backpressure_check_when_transient_error(self):
        """Test that append() skips backpressure check.

        If get_backpressure_state raises TransientError, proceed to append.
        """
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
        # Can't query backpressure state (transient error), but append succeeds
        mock_transport.get_backpressure_state.side_effect = TransientError("Connection failed")
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)
        result = client.append(event)

        assert result.offset == 42
        # Should have tried to check backpressure state
        assert mock_transport.get_backpressure_state.call_count == 1
        # Should have called append
        assert mock_transport.append.call_count == 1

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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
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

    def test_client_append_records_metrics_on_success(self):
        """Test that metrics are recorded on successful append."""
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)

        # Patch get_metrics at the point where it's used in client.py
        with patch("edgeworks_sdk.core.client.get_metrics") as mock_get_metrics:
            mock_metrics = Mock()
            mock_get_metrics.return_value = mock_metrics

            result = client.append(event)

            assert result == expected_result
            # Verify metrics were called
            mock_metrics.record_event_appended.assert_called_once()
            mock_metrics.record_append_latency.assert_called_once()
            # Latency should be a positive number
            call_args = mock_metrics.record_append_latency.call_args[0][0]
            assert call_args >= 0

    def test_client_append_records_failure_metrics(self):
        """Test that failure metrics are recorded on append failure."""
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = JournalError("Validation error")

        client = JournalClient(transport=mock_transport, max_retries=0)

        # Patch get_metrics at the point where it's used in client.py
        with patch("edgeworks_sdk.core.client.get_metrics") as mock_get_metrics:
            mock_metrics = Mock()
            mock_get_metrics.return_value = mock_metrics

            with pytest.raises(JournalError):
                client.append(event)

            # Verify failure metric was called
            mock_metrics.record_append_failure.assert_called_once()
            # Success metrics should not be called
            mock_metrics.record_event_appended.assert_not_called()

    def test_client_get_backpressure_state_updates_metrics(self):
        """Test that get_backpressure_state updates backpressure metrics."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.BACKPRESSURE_ACTIVE

        client = JournalClient(transport=mock_transport)

        # Patch get_metrics at the point where it's used in client.py
        with patch("edgeworks_sdk.core.client.get_metrics") as mock_get_metrics:
            mock_metrics = Mock()
            mock_get_metrics.return_value = mock_metrics

            state = client.get_backpressure_state()

            assert state == BackpressureState.BACKPRESSURE_ACTIVE
            # Verify metrics were updated
            mock_metrics.update_backpressure_state.assert_called_once_with(
                BackpressureState.BACKPRESSURE_ACTIVE
            )

    def test_client_append_injects_trace_context(self):
        """Test that client.append() injects trace context when available."""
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

        trace_context = {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7",
            "trace_flags": "01",
        }

        expected_result = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)

        # Mock inject_trace_context to add trace context
        with patch("edgeworks_sdk.core.client.inject_trace_context") as mock_inject:
            mock_inject.side_effect = lambda e: e.update({"trace": trace_context}) or e

            result = client.append(event)

            assert result == expected_result
            # Verify trace context was injected
            mock_inject.assert_called_once()
            # Verify the event passed to transport has trace context
            call_args = mock_transport.append.call_args
            assert call_args is not None
            event_passed = call_args[0][0]
            assert "trace" in event_passed
            assert event_passed["trace"] == trace_context

    def test_client_append_no_trace_context_when_none_available(self):
        """Test that client.append() works when no trace context is available."""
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
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)

        # Mock inject_trace_context to do nothing (no trace context available)
        with patch("edgeworks_sdk.core.client.inject_trace_context") as mock_inject:
            mock_inject.return_value = event

            result = client.append(event)

            assert result == expected_result
            # Verify inject_trace_context was called
            mock_inject.assert_called_once_with(event)
            # Verify the event passed to transport does not have trace context
            call_args = mock_transport.append.call_args
            assert call_args is not None
            event_passed = call_args[0][0]
            assert "trace" not in event_passed
