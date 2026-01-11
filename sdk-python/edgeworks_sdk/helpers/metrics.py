"""OpenTelemetry metrics instrumentation for EdgeWorks Adapter SDK.

This module provides metrics for tracking SDK operations:
- events_appended_total: Counter for successful event appends
- append_latency_ms: Histogram for append operation latency
- append_failures_total: Counter for failed append operations
- backpressure_active: Gauge indicating if backpressure is currently active
"""

import logging
from threading import Lock

from opentelemetry import metrics

from edgeworks_sdk.models.backpressure import BackpressureState

logger = logging.getLogger(__name__)

# Get the meter from the global meter provider
_meter = metrics.get_meter(__name__)

# Counters
_events_appended_counter = _meter.create_counter(
    name="events_appended_total",
    description="Total number of events successfully appended to the Event Journal",
    unit="1",
)

_append_failures_counter = _meter.create_counter(
    name="append_failures_total",
    description="Total number of failed append operations",
    unit="1",
)

# Histogram
_append_latency_histogram = _meter.create_histogram(
    name="append_latency_ms",
    description="Latency of append operations in milliseconds",
    unit="ms",
)

# Gauge values (thread-safe storage)
# Store current backpressure state
_gauge_values: dict[str, int] = {}
_gauge_lock = Lock()


def _get_backpressure_gauge_callback():
    """Create a callback function for the backpressure gauge.

    Returns:
        Callback function for ObservableGauge
    """

    def callback(observable_result):
        """Callback for ObservableGauge that reads current backpressure value.

        Args:
            observable_result: ObservableResult object from OpenTelemetry SDK
        """
        try:
            if observable_result is None:
                return
            with _gauge_lock:
                # Report current backpressure state if available
                if "backpressure_active" in _gauge_values:
                    value = _gauge_values["backpressure_active"]
                    try:
                        observable_result.observe(value)
                    except Exception:
                        # Silently ignore individual observation errors
                        pass
        except Exception:
            # Silently ignore all errors - never fail on metrics
            # Don't log here to avoid logging errors during test teardown
            pass

    return callback


# Gauge using ObservableGauge for backpressure state
_backpressure_active_gauge = _meter.create_observable_gauge(
    name="backpressure_active",
    description="Indicates if backpressure is currently active (1) or not (0)",
    unit="1",
    callbacks=[_get_backpressure_gauge_callback()],
)


class SDKMetrics:
    """OpenTelemetry metrics for EdgeWorks Adapter SDK operations."""

    def record_event_appended(self) -> None:
        """Record a successful event append."""
        try:
            _events_appended_counter.add(1)
        except Exception as e:
            # Never fail on metrics - log and continue
            logger.debug(f"Failed to record events_appended_total metric: {e}")

    def record_append_latency(self, latency_ms: float) -> None:
        """Record append operation latency.

        Args:
            latency_ms: Latency in milliseconds
        """
        try:
            _append_latency_histogram.record(latency_ms)
        except Exception as e:
            # Never fail on metrics - log and continue
            logger.debug(f"Failed to record append_latency_ms metric: {e}")

    def record_append_failure(self) -> None:
        """Record a failed append operation."""
        try:
            _append_failures_counter.add(1)
        except Exception as e:
            # Never fail on metrics - log and continue
            logger.debug(f"Failed to record append_failures_total metric: {e}")

    def update_backpressure_state(self, state: BackpressureState) -> None:
        """Update the current backpressure state gauge value.

        Args:
            state: Current backpressure state
        """
        try:
            with _gauge_lock:
                # Set to 1 if backpressure is active, 0 otherwise
                is_active = 1 if state != BackpressureState.OK else 0
                _gauge_values["backpressure_active"] = is_active
        except Exception as e:
            # Never fail on metrics - log and continue
            logger.debug(f"Failed to update backpressure_active gauge: {e}")


# Global metrics instance
_metrics = SDKMetrics()


def get_metrics() -> SDKMetrics:
    """Get the global SDKMetrics instance.

    Returns:
        SDKMetrics instance
    """
    return _metrics
