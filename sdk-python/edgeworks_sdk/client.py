"""Journal client for the EdgeWorks Adapter SDK.

This module provides the main JournalClient that adapters use to append
events to the Event Journal. The client uses a transport interface that
can be swapped without changing caller code.
"""

from typing import Any

from edgeworks_sdk.append_result import AppendResult
from edgeworks_sdk.transport import JournalTransport


class JournalClient:
    """Client for appending events to the Event Journal.

    The JournalClient provides a simple interface for adapters to append
    events. It delegates to a transport implementation that handles the
    actual communication with the Journal service.

    The transport can be swapped (HTTP, gRPC, unix socket) without
    changing the caller code.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.transport import HTTPTransport
        >>>
        >>> transport = HTTPTransport(url="https://journal:8080")
        >>> client = JournalClient(transport=transport)
        >>>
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
        >>> result = client.append(event, idempotency_key="key-123")
        >>> print(f"Appended at offset {result.offset}")
    """

    def __init__(self, transport: JournalTransport):
        """Initialize the Journal client.

        Args:
            transport: Transport implementation to use for communication
                with the Event Journal. Must implement the JournalTransport
                interface.
        """
        self._transport = transport

    def append(
        self, event: dict[str, Any], *, idempotency_key: str | None = None
    ) -> AppendResult:
        """Append an event to the Event Journal.

        Args:
            event: Event envelope as a dictionary. Must conform to the
                envelope schema defined in spec/envelope.json.
            idempotency_key: Optional idempotency key for deduplication.
                See docs/sdk/idempotency.md for format and usage.

        Returns:
            AppendResult containing the offset, ingested_ts, and status
            assigned by the Event Journal.

        Raises:
            TransportError: If the transport layer fails.
            JournalError: If the Journal rejects the event.
        """
        return self._transport.append(event, idempotency_key=idempotency_key)
