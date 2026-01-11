"""Tests for EdgeWorks Adapter SDK OpenTelemetry metrics instrumentation."""

from unittest.mock import patch

from edgeworks_sdk.helpers.metrics import SDKMetrics, get_metrics
from edgeworks_sdk.models.backpressure import BackpressureState


class TestSDKMetrics:
    """Test OpenTelemetry metrics for EdgeWorks Adapter SDK."""

    def test_record_event_appended(self):
        """Test that events_appended_total counter is incremented."""
        metrics = SDKMetrics()

        # Mock the counter
        with patch("edgeworks_sdk.helpers.metrics._events_appended_counter") as mock_counter:
            metrics.record_event_appended()
            mock_counter.add.assert_called_once_with(1)

    def test_record_event_appended_handles_exception(self):
        """Test that record_event_appended handles exceptions gracefully."""
        metrics = SDKMetrics()

        with patch("edgeworks_sdk.helpers.metrics._events_appended_counter") as mock_counter:
            mock_counter.add.side_effect = Exception("Metrics error")

            # Should not raise exception
            metrics.record_event_appended()

    def test_record_append_latency(self):
        """Test that append_latency_ms histogram is recorded."""
        metrics = SDKMetrics()

        # Mock the histogram
        with patch("edgeworks_sdk.helpers.metrics._append_latency_histogram") as mock_histogram:
            metrics.record_append_latency(123.45)
            mock_histogram.record.assert_called_once_with(123.45)

    def test_record_append_latency_handles_exception(self):
        """Test that record_append_latency handles exceptions gracefully."""
        metrics = SDKMetrics()

        with patch("edgeworks_sdk.helpers.metrics._append_latency_histogram") as mock_histogram:
            mock_histogram.record.side_effect = Exception("Metrics error")

            # Should not raise exception
            metrics.record_append_latency(123.45)

    def test_record_append_failure(self):
        """Test that append_failures_total counter is incremented."""
        metrics = SDKMetrics()

        # Mock the counter
        with patch("edgeworks_sdk.helpers.metrics._append_failures_counter") as mock_counter:
            metrics.record_append_failure()
            mock_counter.add.assert_called_once_with(1)

    def test_record_append_failure_handles_exception(self):
        """Test that record_append_failure handles exceptions gracefully."""
        metrics = SDKMetrics()

        with patch("edgeworks_sdk.helpers.metrics._append_failures_counter") as mock_counter:
            mock_counter.add.side_effect = Exception("Metrics error")

            # Should not raise exception
            metrics.record_append_failure()

    def test_update_backpressure_state_ok(self):
        """Test that update_backpressure_state sets gauge to 0 for OK state."""
        metrics = SDKMetrics()

        # Import the actual gauge_values dict to verify it's updated
        from edgeworks_sdk.helpers import metrics as metrics_module

        # Clear any existing state and test
        with patch.object(metrics_module, "_gauge_lock"):
            metrics_module._gauge_values.clear()
            metrics.update_backpressure_state(BackpressureState.OK)
            assert metrics_module._gauge_values["backpressure_active"] == 0

    def test_update_backpressure_state_active(self):
        """Test that update_backpressure_state sets gauge to 1 for active states."""
        metrics = SDKMetrics()

        # Import the actual gauge_values dict to verify it's updated
        from edgeworks_sdk.helpers import metrics as metrics_module

        # Test all non-OK states should set gauge to 1
        with patch.object(metrics_module, "_gauge_lock"):
            metrics_module._gauge_values.clear()
            metrics.update_backpressure_state(BackpressureState.BACKPRESSURE_ACTIVE)
            assert metrics_module._gauge_values["backpressure_active"] == 1

            metrics_module._gauge_values.clear()
            metrics.update_backpressure_state(BackpressureState.JOURNAL_UNAVAILABLE)
            assert metrics_module._gauge_values["backpressure_active"] == 1

            metrics_module._gauge_values.clear()
            metrics.update_backpressure_state(BackpressureState.DISK_PRESSURE)
            assert metrics_module._gauge_values["backpressure_active"] == 1

    def test_update_backpressure_state_handles_exception(self):
        """Test that update_backpressure_state handles exceptions gracefully."""
        metrics = SDKMetrics()

        with patch("edgeworks_sdk.helpers.metrics._gauge_lock") as mock_lock:
            mock_lock.__enter__.side_effect = Exception("Lock error")

            # Should not raise exception
            metrics.update_backpressure_state(BackpressureState.OK)

    def test_get_metrics_returns_singleton(self):
        """Test that get_metrics returns the same instance."""
        metrics1 = get_metrics()
        metrics2 = get_metrics()

        assert metrics1 is metrics2
        assert isinstance(metrics1, SDKMetrics)

    def test_all_metrics_recorded(self):
        """Test that all metrics can be recorded together."""
        metrics = SDKMetrics()

        with patch("edgeworks_sdk.helpers.metrics._events_appended_counter") as mock_counter:
            with patch(
                "edgeworks_sdk.helpers.metrics._append_latency_histogram"
            ) as mock_histogram:
                with patch(
                    "edgeworks_sdk.helpers.metrics._append_failures_counter"
                ) as mock_failures:
                    # Record all metrics
                    metrics.record_event_appended()
                    metrics.record_append_latency(50.0)
                    metrics.record_append_failure()

                    assert mock_counter.add.call_count == 1
                    assert mock_histogram.record.call_count == 1
                    assert mock_failures.add.call_count == 1
