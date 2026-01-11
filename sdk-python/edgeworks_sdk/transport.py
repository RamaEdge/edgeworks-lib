"""Transport interface for the EdgeWorks Adapter SDK.

This module defines the abstract transport interface that allows different
transport implementations (HTTP, gRPC, unix socket) to be swapped without
changing caller code.
"""

from abc import ABC, abstractmethod
from typing import Any

from edgeworks_sdk.append_result import AppendResult


class JournalTransport(ABC):
    """Abstract interface for Journal transport implementations.

    This interface allows different transport mechanisms (mTLS HTTP, gRPC,
    unix socket) to be used interchangeably. All concrete transport
    implementations must implement the append() method.

    The transport is responsible for:
    - Serializing the event envelope
    - Communicating with the Event Journal service
    - Deserializing the append result response
    - Handling transport-specific errors

    Example:
        >>> transport = HTTPTransport(url="https://journal:8080")
        >>> client = JournalClient(transport=transport)
        >>> result = client.append(event, idempotency_key="key-123")
    """

    @abstractmethod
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
            TransportError: If the transport layer fails (network error,
                connection refused, etc.).
            JournalError: If the Journal rejects the event (validation
                error, backpressure, etc.).
        """
        pass  # pragma: no cover
