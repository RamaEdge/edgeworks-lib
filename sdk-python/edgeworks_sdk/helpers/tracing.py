"""W3C Trace Context propagation for the EdgeWorks Adapter SDK.

This module provides utilities for extracting trace context from OpenTelemetry
spans and injecting it into event envelopes following the W3C Trace Context format.

The trace context is optional - if no active span exists, no trace field is added
to the event envelope.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

try:
    from opentelemetry import trace as otel_trace
except ImportError:
    otel_trace = None


def extract_trace_context() -> dict[str, str] | None:
    """Extract W3C Trace Context from the current OpenTelemetry span.

    This function extracts trace context from the current active span (if any)
    and formats it according to the W3C Trace Context specification for inclusion
    in event envelopes.

    Returns:
        Dictionary with trace_id, span_id, and trace_flags keys if an active
        span exists, None otherwise. All values are lowercase hexadecimal strings:
        - trace_id: 32 hex characters (128-bit trace identifier)
        - span_id: 16 hex characters (64-bit span identifier)
        - trace_flags: 2 hex characters (sampling flags)

    Example:
        >>> trace = extract_trace_context()
        >>> if trace:
        ...     event["trace"] = trace
    """
    try:
        if otel_trace is None:
            # OpenTelemetry not available, return None
            logger.debug("OpenTelemetry not available, skipping trace context extraction")
            return None

        # Get the current span from the active context
        span = otel_trace.get_current_span()
        if span is None:
            # No active span, return None (trace context is optional)
            return None

        # Get span context
        span_context = span.get_span_context()
        if span_context is None or not span_context.is_valid:
            # No span context or invalid span context, return None
            return None

        # Format trace_id as 32 lowercase hex characters
        trace_id = format(span_context.trace_id, "032x")

        # Format span_id as 16 lowercase hex characters
        span_id = format(span_context.span_id, "016x")

        # Format trace_flags as 2 lowercase hex characters
        # Bit 0 (0x01) indicates sampled, bit 1 (0x02) is reserved
        trace_flags = format(span_context.trace_flags, "02x")

        return {
            "trace_id": trace_id,
            "span_id": span_id,
            "trace_flags": trace_flags,
        }
    except Exception as e:
        # Never fail on trace extraction - log and continue
        logger.debug(f"Failed to extract trace context: {e}")
        return None


def inject_trace_context(event: dict[str, Any]) -> dict[str, Any]:
    """Inject W3C Trace Context into an event envelope.

    This function extracts trace context from the current OpenTelemetry span
    (if any) and adds it to the event envelope. If no active span exists or
    trace extraction fails, the event is returned unchanged.

    The trace field is only added if:
    - An active OpenTelemetry span exists
    - The span context is valid
    - Trace extraction succeeds

    Args:
        event: Event envelope dictionary. Will be modified in-place if trace
            context is available.

    Returns:
        The same event dictionary (modified in-place if trace context was added).

    Example:
        >>> event = {
        ...     "edge_id": "edge-01",
        ...     "device_id": "device-123",
        ...     "adapter_id": "opcua-adapter",
        ...     "interface": "opcua",
        ...     "event_type": "telemetry",
        ...     "schema_version": "1.0",
        ...     "observed_ts": "2026-01-08T10:15:30.123Z",
        ...     "payload": {"temperature": 23.5}
        ... }
        >>> inject_trace_context(event)
        >>> # event may now contain a "trace" field if an active span exists
    """
    trace_context = extract_trace_context()
    if trace_context:
        # Only add trace field if context was successfully extracted
        # Don't overwrite existing trace field if present
        if "trace" not in event:
            event["trace"] = trace_context
    return event
