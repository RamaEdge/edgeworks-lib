"""Helper utilities for the EdgeWorks Adapter SDK."""

import importlib
from typing import Any

from edgeworks_sdk.helpers.certificates import CertificateError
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
from edgeworks_sdk.helpers.tracing import extract_trace_context, inject_trace_context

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


def __getattr__(name: str) -> Any:
    if name in {"create_client", "create_event"}:
        module = importlib.import_module("edgeworks_sdk.helpers.convenience")
        return getattr(module, name)
    if name == "ProbesServer":
        try:
            module = importlib.import_module("edgeworks_sdk.helpers.probes")
            return module.ProbesServer
        except ImportError:
            return None
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
