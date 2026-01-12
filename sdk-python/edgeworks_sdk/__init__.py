"""EdgeWorks Adapter SDK for Python.

This SDK provides a minimal, opinionated runtime library for adapters to
ingest data from external systems and append events durably to the Event Journal.
"""

# Import from organized package structure
from edgeworks_sdk.core import (
    BackpressureError,
    JournalClient,
    JournalError,
    JournalTransport,
    MisconfigError,
    PermanentError,
    SDKError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.helpers import (
    HealthReason,
    HealthState,
    ProbesServer,
    create_client,
    create_event,
    emit_health_event,
    extract_trace_context,
    get_state_for_reason,
    get_throttle_delay,
    inject_trace_context,
    should_pause,
    throttle_polling,
    wait_for_ready,
)
from edgeworks_sdk.helpers.metrics import SDKMetrics, get_metrics
from edgeworks_sdk.models import AppendResult, BackpressureState

__all__ = [
    "AppendResult",
    "BackpressureState",
    "JournalClient",
    "JournalTransport",
    "SDKError",
    "TransportError",
    "TransientError",
    "PermanentError",
    "MisconfigError",
    "JournalError",
    "BackpressureError",
    "HealthState",
    "HealthReason",
    "get_state_for_reason",
    "create_client",
    "create_event",
    "emit_health_event",
    "get_throttle_delay",
    "should_pause",
    "throttle_polling",
    "wait_for_ready",
    "ProbesServer",
    "SDKMetrics",
    "get_metrics",
    "extract_trace_context",
    "inject_trace_context",
]
