"""Structured logging with correlation IDs for the EdgeWorks Adapter SDK.

This module provides structured logging that automatically includes correlation
IDs (edge_id, device_id, adapter_id) in log records where applicable.

The SDK uses Python's standard logging module with the `extra` parameter to pass
structured fields. The application-level formatter (configured by adapters)
handles JSON output. This matches the pattern used in the EdgeWorks services.
"""

import logging
from typing import Any


class CorrelationLoggerAdapter(logging.LoggerAdapter):
    """Logger adapter that adds correlation IDs to log records via extra parameter.

    This adapter follows the EdgeWorks pattern of passing structured fields via
    the `extra` parameter, allowing the application-level formatter to handle
    JSON output.
    """

    def __init__(
        self,
        logger: logging.Logger,
        edge_id: str | None = None,
        device_id: str | None = None,
        adapter_id: str | None = None,
    ):
        """Initialize the logger adapter with correlation IDs.

        Args:
            logger: The underlying logger instance.
            edge_id: Optional edge ID to include in all log records.
            device_id: Optional device ID to include in all log records.
            adapter_id: Optional adapter ID to include in all log records.
        """
        super().__init__(logger, {})
        self.edge_id = edge_id
        self.device_id = device_id
        self.adapter_id = adapter_id

    def process(self, msg: str, kwargs: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Process log message and add correlation IDs via extra parameter."""
        # Get or create extra dict
        # Handle case where extra might be None or not a dict
        if "extra" not in kwargs or kwargs["extra"] is None:
            kwargs["extra"] = {}
        extra = kwargs["extra"]

        # Ensure extra is a dict (defensive check)
        if not isinstance(extra, dict):
            # If extra is not a dict, create a new one and preserve existing
            # This shouldn't happen in normal usage, but be defensive
            extra = {}
            kwargs["extra"] = extra

        # Add correlation IDs to extra if they exist (and are not empty strings)
        if self.edge_id:
            extra["edge_id"] = self.edge_id
        if self.device_id:
            extra["device_id"] = self.device_id
        if self.adapter_id:
            extra["adapter_id"] = self.adapter_id

        return msg, kwargs


def get_logger(
    name: str,
    *,
    edge_id: str | None = None,
    device_id: str | None = None,
    adapter_id: str | None = None,
) -> CorrelationLoggerAdapter:
    """Get a logger with correlation IDs.

    Args:
        name: Logger name (typically __name__).
        edge_id: Optional edge ID to include in all log records.
        device_id: Optional device ID to include in all log records.
        adapter_id: Optional adapter ID to include in all log records.

    Returns:
        Logger adapter configured with correlation IDs.

    Example:
        >>> logger = get_logger(__name__, edge_id="edge-01", adapter_id="opcua-adapter")
        >>> logger.info("Event appended successfully")
    """
    base_logger = logging.getLogger(name)
    return CorrelationLoggerAdapter(
        base_logger, edge_id=edge_id, device_id=device_id, adapter_id=adapter_id
    )


def extract_correlation_ids(event: dict[str, Any]) -> dict[str, str | None]:
    """Extract correlation IDs from an event dictionary.

    Args:
        event: Event dictionary that may contain edge_id, device_id, adapter_id.

    Returns:
        Dictionary with edge_id, device_id, adapter_id keys (values may be None).

    Example:
        >>> event = {"edge_id": "edge-01", "device_id": "device-123", "adapter_id": "opcua"}
        >>> ids = extract_correlation_ids(event)
        >>> logger = get_logger(__name__, **ids)
    """
    return {
        "edge_id": event.get("edge_id"),
        "device_id": event.get("device_id"),
        "adapter_id": event.get("adapter_id"),
    }
