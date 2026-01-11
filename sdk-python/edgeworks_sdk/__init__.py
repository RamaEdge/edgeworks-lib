"""EdgeWorks Adapter SDK for Python.

This SDK provides a minimal, opinionated runtime library for adapters to
ingest data from external systems and append events durably to the Event Journal.
"""

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.client import JournalClient
from edgeworks_sdk.exceptions import JournalError, SDKError, TransportError
from edgeworks_sdk.transport import JournalTransport

__all__ = [
    "AppendResult",
    "JournalClient",
    "JournalTransport",
    "SDKError",
    "TransportError",
    "JournalError",
]
