"""Append result types for the EdgeWorks Adapter SDK.

This module defines the AppendResult structure returned by the Event Journal
after successfully appending an event. This follows the standardized append
result contract defined in spec/append_result.json.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass
class AppendResult:
    """Response from the Event Journal after successfully appending an event.

    Attributes:
        offset: Sequential offset assigned to the event in the journal.
            Offsets are monotonically increasing and uniquely identify the
            position of the event in the append-only log.
        ingested_ts: ISO 8601 timestamp when the event was ingested and
            durably persisted by the Event Journal. This timestamp is assigned
            by the Journal, not the adapter.
        status: Append operation status. "success" means the event was
            successfully appended and persisted. "accepted" means the event was
            accepted and will be persisted (used for async acknowledgments).
    """

    offset: int
    ingested_ts: str
    status: Literal["success", "accepted"] = "success"
