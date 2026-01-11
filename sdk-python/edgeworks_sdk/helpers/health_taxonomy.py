"""Health taxonomy for the EdgeWorks Adapter SDK.

This module defines standardized health states and reasons for health events.
Adapters should use these constants to ensure consistent health reporting.
"""

from enum import Enum


class HealthState(str, Enum):
    """Standardized health states for adapters and systems.

    Health states represent the overall operational status:
    - OK: System is operating normally
    - DEGRADED: System is operating but with reduced functionality
    - PAUSED: System is intentionally paused (not processing events)
    - ERROR: System is in an error state and cannot operate normally
    """

    OK = "ok"
    DEGRADED = "degraded"
    PAUSED = "paused"
    ERROR = "error"


class HealthReason(str, Enum):
    """Standardized health reasons mapped to health states.

    Health reasons provide context for why a particular health state is reported.
    Each reason is associated with a primary health state, though adapters may
    use reasons with different states if appropriate for their context.
    """

    # OK state reasons
    ALL_SYSTEMS_OPERATIONAL = "all_systems_operational"
    NORMAL_OPERATION = "normal_operation"

    # DEGRADED state reasons
    JOURNAL_UNAVAILABLE = "journal_unavailable"
    DISK_PRESSURE = "disk_pressure"
    BACKPRESSURE_ACTIVE = "backpressure_active"
    DEVICE_CONNECTION_DEGRADED = "device_connection_degraded"
    PARTIAL_FUNCTIONALITY = "partial_functionality"
    HIGH_LATENCY = "high_latency"

    # PAUSED state reasons
    INTENTIONALLY_PAUSED = "intentionally_paused"
    MAINTENANCE_MODE = "maintenance_mode"
    CONFIGURATION_UPDATE = "configuration_update"

    # ERROR state reasons
    DEVICE_CONNECTION_LOST = "device_connection_lost"
    AUTHENTICATION_FAILED = "authentication_failed"
    CONFIGURATION_ERROR = "configuration_error"
    RUNTIME_ERROR = "runtime_error"
    JOURNAL_ERROR = "journal_error"


# Mapping of reasons to their primary associated health state
REASON_TO_STATE: dict[HealthReason, HealthState] = {
    # OK reasons
    HealthReason.ALL_SYSTEMS_OPERATIONAL: HealthState.OK,
    HealthReason.NORMAL_OPERATION: HealthState.OK,
    # DEGRADED reasons
    HealthReason.JOURNAL_UNAVAILABLE: HealthState.DEGRADED,
    HealthReason.DISK_PRESSURE: HealthState.DEGRADED,
    HealthReason.BACKPRESSURE_ACTIVE: HealthState.DEGRADED,
    HealthReason.DEVICE_CONNECTION_DEGRADED: HealthState.DEGRADED,
    HealthReason.PARTIAL_FUNCTIONALITY: HealthState.DEGRADED,
    HealthReason.HIGH_LATENCY: HealthState.DEGRADED,
    # PAUSED reasons
    HealthReason.INTENTIONALLY_PAUSED: HealthState.PAUSED,
    HealthReason.MAINTENANCE_MODE: HealthState.PAUSED,
    HealthReason.CONFIGURATION_UPDATE: HealthState.PAUSED,
    # ERROR reasons
    HealthReason.DEVICE_CONNECTION_LOST: HealthState.ERROR,
    HealthReason.AUTHENTICATION_FAILED: HealthState.ERROR,
    HealthReason.CONFIGURATION_ERROR: HealthState.ERROR,
    HealthReason.RUNTIME_ERROR: HealthState.ERROR,
    HealthReason.JOURNAL_ERROR: HealthState.ERROR,
}


def get_state_for_reason(reason: HealthReason) -> HealthState:
    """Get the primary health state associated with a reason.

    Args:
        reason: The health reason to look up.

    Returns:
        The primary health state associated with the reason.

    Example:
        >>> from edgeworks_sdk.helpers.health_taxonomy import HealthReason, get_state_for_reason
        >>> state = get_state_for_reason(HealthReason.JOURNAL_UNAVAILABLE)
        >>> assert state == HealthState.DEGRADED
    """
    return REASON_TO_STATE[reason]
