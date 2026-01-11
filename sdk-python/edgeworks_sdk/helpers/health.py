"""Health event emission helper for the EdgeWorks Adapter SDK.

This module provides a simple utility for adapters to emit health events
into the Event Journal. Health events are the preferred mechanism for
reporting adapter and system health status.

For standardized health states and reasons, use the health taxonomy:
    from edgeworks_sdk.helpers.health_taxonomy import HealthState, HealthReason
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from edgeworks_sdk.helpers.health_taxonomy import HealthReason, HealthState
from edgeworks_sdk.models.append_result import AppendResult

if TYPE_CHECKING:
    from edgeworks_sdk.core.client import JournalClient


def emit_health_event(
    client: "JournalClient",
    *,
    edge_id: str,
    device_id: str,
    adapter_id: str,
    interface: str,
    status: str | HealthState,
    reason: str | HealthReason | None = None,
    details: dict[str, Any] | None = None,
    schema_version: str = "1.0",
) -> AppendResult:
    """Emit a health event into the Event Journal.

    This helper creates a health event envelope and appends it to the Journal
    using the provided client. Health events are the preferred mechanism for
    reporting adapter and system health status.

    For standardized health states and reasons, use the health taxonomy:
        from edgeworks_sdk.helpers.health_taxonomy import HealthState, HealthReason

    Args:
        client: JournalClient instance to use for appending the health event.
        edge_id: Identifier for the edge node where the event was observed.
        device_id: Identifier for the device or data source. For adapter health,
            this is typically the adapter itself or a system identifier.
        adapter_id: Identifier for the adapter instance that is emitting the event.
        interface: Interface type indicating the protocol or mechanism (e.g., 'opcua',
            'modbus', 'http', 'file').
        status: Health status. Can be a HealthState enum value (recommended) or a string.
            Standard states: HealthState.OK, HealthState.DEGRADED, HealthState.PAUSED,
            HealthState.ERROR. Legacy string values ('healthy', 'degraded', 'unhealthy')
            are also supported for backward compatibility.
        reason: Optional reason for the health status. Can be a HealthReason enum value
            (recommended) or a string. See health_taxonomy module for standard reasons.
        details: Optional dictionary with additional health information (e.g.,
            uptime_seconds, connected_devices, error_count).
        schema_version: Schema version for the event envelope (default: "1.0").

    Returns:
        AppendResult containing the offset, ingested_ts, and status assigned
        by the Event Journal.

    Raises:
        TransientError: For retryable failures after all retry attempts are exhausted.
        JournalError: For permanent failures (validation errors, 4xx client errors).
        BackpressureError: When the Journal is under pressure and cannot accept events.
        TransportError: For other transport-level failures.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.transports import HTTPTransport
        >>> from edgeworks_sdk.helpers.health import emit_health_event
        >>> from edgeworks_sdk.helpers.health_taxonomy import HealthState, HealthReason
        >>>
        >>> client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))
        >>> result = emit_health_event(
        ...     client,
        ...     edge_id="edge-01",
        ...     device_id="adapter-health",
        ...     adapter_id="opcua-adapter",
        ...     interface="opcua",
        ...     status=HealthState.OK,
        ...     reason=HealthReason.ALL_SYSTEMS_OPERATIONAL,
        ...     details={"uptime_seconds": 3600, "connected_devices": 5}
        ... )
        >>> print(f"Health event appended at offset {result.offset}")

    Example with backpressure handling:
        >>> try:
        ...     result = client.append(event)
        ... except BackpressureError:
        ...     # Emit health event when journal is unavailable
        ...     emit_health_event(
        ...         client,
        ...         edge_id="edge-01",
        ...         device_id="adapter-health",
        ...         adapter_id="opcua-adapter",
        ...         interface="opcua",
        ...         status=HealthState.DEGRADED,
        ...         reason=HealthReason.JOURNAL_UNAVAILABLE
        ...     )
    """
    # Normalize status and reason to strings
    status_str = status.value if isinstance(status, HealthState) else str(status)
    if isinstance(reason, HealthReason):
        reason_str = reason.value
    elif reason is not None:
        reason_str = str(reason)
    else:
        reason_str = None

    # Build payload
    payload: dict[str, Any] = {"status": status_str}
    if reason_str is not None:
        payload["reason"] = reason_str
    if details is not None:
        payload.update(details)

    # Create health event envelope
    event = {
        "edge_id": edge_id,
        "device_id": device_id,
        "adapter_id": adapter_id,
        "interface": interface,
        "event_type": "health",
        "schema_version": schema_version,
        "observed_ts": datetime.now(UTC).isoformat(),
        "payload": payload,
    }

    # Append to journal
    return client.append(event)
