"""EdgeWorks Adapter SDK for Python.

This SDK provides a minimal, opinionated runtime library for adapters to
ingest data from external systems and append events durably to the Event Journal.
"""

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.backpressure import BackpressureState
from edgeworks_sdk.client import JournalClient
from edgeworks_sdk.exceptions import (
    BackpressureError,
    JournalError,
    PermanentError,
    SDKError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.throttle import (
    get_throttle_delay,
    should_pause,
    throttle_polling,
    wait_for_ready,
)
from edgeworks_sdk.transport import JournalTransport

__all__ = [
    "AppendResult",
    "BackpressureState",
    "JournalClient",
    "JournalTransport",
    "SDKError",
    "TransportError",
    "TransientError",
    "PermanentError",
    "JournalError",
    "BackpressureError",
    "get_throttle_delay",
    "should_pause",
    "throttle_polling",
    "wait_for_ready",
]
