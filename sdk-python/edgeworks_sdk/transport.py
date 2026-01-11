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
            TransientError: For retryable failures (network errors, timeouts,
                5xx server errors). Adapters should retry with the same
                idempotency key.
            JournalError: For permanent failures (validation errors, 4xx
                client errors). Do not retry without fixing the issue.
            BackpressureError: When the Journal is under pressure and cannot
                accept events. Adapters must handle this explicitly.
            TransportError: For other transport-level failures (fallback).
        """
        pass  # pragma: no cover
