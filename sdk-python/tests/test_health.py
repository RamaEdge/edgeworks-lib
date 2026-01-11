"""Tests for health event emission helper."""

from datetime import UTC, datetime
from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.core.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
)
from edgeworks_sdk.core.transport import JournalTransport
from edgeworks_sdk.helpers.health import emit_health_event
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.models.backpressure import BackpressureState


class TestEmitHealthEvent:
    """Test the emit_health_event helper function."""

    def test_emit_health_event_success(self):
        """Test successful health event emission."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        expected_result = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )
        mock_transport.append.return_value = expected_result

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            result = emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
            )

        assert result == expected_result
        assert mock_transport.append.call_count == 1

        # Verify the event envelope structure
        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["edge_id"] == "edge-01"
        assert event["device_id"] == "adapter-health"
        assert event["adapter_id"] == "opcua-adapter"
        assert event["interface"] == "opcua"
        assert event["event_type"] == "health"
        assert event["schema_version"] == "1.0"
        assert event["observed_ts"] == "2026-01-08T10:15:30.123000+00:00"
        assert event["payload"]["status"] == "healthy"
        assert "reason" not in event["payload"]

    def test_emit_health_event_with_reason(self):
        """Test health event emission with reason."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="degraded",
                reason="journal_unavailable",
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["payload"]["status"] == "degraded"
        assert event["payload"]["reason"] == "journal_unavailable"

    def test_emit_health_event_with_details(self):
        """Test health event emission with additional details."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
                details={"uptime_seconds": 3600, "connected_devices": 5},
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["payload"]["status"] == "healthy"
        assert event["payload"]["uptime_seconds"] == 3600
        assert event["payload"]["connected_devices"] == 5

    def test_emit_health_event_with_reason_and_details(self):
        """Test health event emission with both reason and details."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="unhealthy",
                reason="device_connection_lost",
                details={"error_count": 3, "last_error": "Connection timeout"},
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["payload"]["status"] == "unhealthy"
        assert event["payload"]["reason"] == "device_connection_lost"
        assert event["payload"]["error_count"] == 3
        assert event["payload"]["last_error"] == "Connection timeout"

    def test_emit_health_event_custom_schema_version(self):
        """Test health event emission with custom schema version."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
                schema_version="1.1",
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["schema_version"] == "1.1"

    def test_emit_health_event_propagates_transient_error(self):
        """Test that TransientError from client.append() is propagated."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = TransientError("Connection timeout")

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), pytest.raises(TransientError) as exc_info:
            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
            )

        assert "Connection timeout" in str(exc_info.value)

    def test_emit_health_event_propagates_journal_error(self):
        """Test that JournalError from client.append() is propagated."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = JournalError("Invalid event format")

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), pytest.raises(JournalError) as exc_info:
            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
            )

        assert "Invalid event format" in str(exc_info.value)

    def test_emit_health_event_propagates_backpressure_error(self):
        """Test that BackpressureError from client.append() is propagated."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.side_effect = BackpressureError("Journal unavailable")

        client = JournalClient(
            transport=mock_transport, max_block_time=300.0, block_retry_interval=0.1
        )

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

        with patch("time.sleep", side_effect=mock_sleep), patch(
            "time.time", side_effect=mock_time
        ), pytest.raises(BackpressureError) as exc_info:
            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="degraded",
                reason="journal_unavailable",
            )

        assert (
            "max_block_time" in str(exc_info.value)
            or "Journal unavailable" in str(exc_info.value)
        )

    def test_emit_health_event_uses_current_timestamp(self):
        """Test that health event uses current UTC timestamp."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        # Test with a specific timestamp
        test_time = datetime(2026, 1, 8, 10, 15, 30, 123456, tzinfo=UTC)
        with patch("time.sleep"), patch("edgeworks_sdk.helpers.health.datetime") as mock_datetime:
            mock_datetime.now.return_value = test_time
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        # Verify timestamp is ISO format with timezone
        assert event["observed_ts"] == test_time.isoformat()
        assert "Z" in event["observed_ts"] or "+00:00" in event["observed_ts"]

    def test_emit_health_event_payload_structure(self):
        """Test that health event payload has correct structure."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",
                reason="all_systems_operational",
                details={"uptime_seconds": 3600, "version": "1.0.0"},
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        payload = event["payload"]

        # Verify payload structure
        assert payload["status"] == "healthy"
        assert payload["reason"] == "all_systems_operational"
        assert payload["uptime_seconds"] == 3600
        assert payload["version"] == "1.0.0"
        # Verify payload is a dict (not None, not empty)
        assert isinstance(payload, dict)
        assert len(payload) >= 1  # At least status

    def test_emit_health_event_with_health_state_enum(self):
        """Test health event emission with HealthState enum."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        from edgeworks_sdk.helpers.health_taxonomy import HealthReason, HealthState

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            result = emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status=HealthState.OK,
                reason=HealthReason.ALL_SYSTEMS_OPERATIONAL,
            )

        assert result.offset == 42
        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["payload"]["status"] == "ok"
        assert event["payload"]["reason"] == "all_systems_operational"

    def test_emit_health_event_with_health_state_degraded(self):
        """Test health event emission with DEGRADED state."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        from edgeworks_sdk.helpers.health_taxonomy import HealthReason, HealthState

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status=HealthState.DEGRADED,
                reason=HealthReason.JOURNAL_UNAVAILABLE,
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["payload"]["status"] == "degraded"
        assert event["payload"]["reason"] == "journal_unavailable"

    def test_emit_health_event_backward_compatibility_strings(self):
        """Test that legacy string values still work for backward compatibility."""
        mock_transport = Mock(spec=JournalTransport)
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK
        mock_transport.append.return_value = AppendResult(
            offset=42, ingested_ts="2026-01-08T10:15:30.456Z", status="success"
        )

        client = JournalClient(transport=mock_transport)

        with patch("time.sleep"), patch(
            "edgeworks_sdk.helpers.health.datetime"
        ) as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 1, 8, 10, 15, 30, 123000, tzinfo=UTC
            )
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            # Test legacy string values
            emit_health_event(
                client,
                edge_id="edge-01",
                device_id="adapter-health",
                adapter_id="opcua-adapter",
                interface="opcua",
                status="healthy",  # Legacy string
                reason="normal_operation",  # Legacy string
            )

        call_args = mock_transport.append.call_args
        event = call_args[0][0]
        assert event["payload"]["status"] == "healthy"
        assert event["payload"]["reason"] == "normal_operation"
