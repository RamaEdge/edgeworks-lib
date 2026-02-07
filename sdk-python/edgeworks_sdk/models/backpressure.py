"""Backpressure state definitions for the EdgeWorks Adapter SDK.

This module defines the backpressure states that adapters can query to
determine the current state of the Event Journal and adjust their behavior
accordingly.
"""

from enum import StrEnum


class BackpressureState(StrEnum):
    """Backpressure state values for the Event Journal.

    Adapters can query the current backpressure state to determine if they
    should slow down, pause, or continue normal operation.

    States:
        OK: Journal is healthy and accepting events normally.
        BACKPRESSURE_ACTIVE: Journal is under pressure and adapters should
            slow down their ingest rate.
        JOURNAL_UNAVAILABLE: Journal is unavailable and cannot accept events.
            Adapters should pause operations.
        DISK_PRESSURE: Journal is experiencing disk pressure. Adapters should
            reduce ingest rate significantly.
    """

    OK = "OK"
    BACKPRESSURE_ACTIVE = "BACKPRESSURE_ACTIVE"
    JOURNAL_UNAVAILABLE = "JOURNAL_UNAVAILABLE"
    DISK_PRESSURE = "DISK_PRESSURE"
