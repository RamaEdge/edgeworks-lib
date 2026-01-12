"""Helper utilities for the EdgeWorks Adapter SDK."""

from edgeworks_sdk.helpers.certificates import CertificateError
from edgeworks_sdk.helpers.convenience import create_client, create_event
from edgeworks_sdk.helpers.health import emit_health_event
from edgeworks_sdk.helpers.health_taxonomy import (
    HealthReason,
    HealthState,
    get_state_for_reason,
)
from edgeworks_sdk.helpers.logging import (
    CorrelationLoggerAdapter,
    extract_correlation_ids,
    get_logger,
)
from edgeworks_sdk.helpers.secrets import SecretError, read_secret, read_secret_required
from edgeworks_sdk.helpers.throttle import (
    get_throttle_delay,
    should_pause,
    throttle_polling,
    wait_for_ready,
)
from edgeworks_sdk.helpers.tracing import (
    extract_trace_context,
    inject_trace_context,
)

try:
    from edgeworks_sdk.helpers.probes import ProbesServer
except ImportError:
    # Probes module is optional
    ProbesServer = None  # type: ignore

__all__ = [
    "CertificateError",
    "create_client",
    "create_event",
    "emit_health_event",
    "HealthState",
    "HealthReason",
    "get_state_for_reason",
    "get_throttle_delay",
    "should_pause",
    "throttle_polling",
    "wait_for_ready",
    "ProbesServer",
    "get_logger",
    "extract_correlation_ids",
    "CorrelationLoggerAdapter",
    "extract_trace_context",
    "inject_trace_context",
    "SecretError",
    "read_secret",
    "read_secret_required",
]
