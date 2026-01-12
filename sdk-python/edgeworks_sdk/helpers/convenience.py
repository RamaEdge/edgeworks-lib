"""Convenience functions for the EdgeWorks Adapter SDK.

This module provides simple factory functions to create SDK clients and events
with minimal boilerplate, making the "happy path" as simple as possible.
"""

import os
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from edgeworks_sdk.core.client import JournalClient


def create_client(
    *,
    journal_url: str | None = None,
    cert_path: str | None = None,
    key_path: str | None = None,
    verify: str | bool | None = True,
    edge_id: str | None = None,
    device_id: str | None = None,
    adapter_id: str | None = None,
) -> "JournalClient":
    """Create a JournalClient with sensible defaults.

    This is a convenience function that creates a ready-to-use client with
    minimal configuration. It reads defaults from environment variables when
    not explicitly provided.

    Environment Variables:
        EDGEWORKS_JOURNAL_URL: Journal service URL (default: "http://localhost:8080")
        EDGEWORKS_CERT_PATH: Path to client certificate file for mTLS (optional)
        EDGEWORKS_KEY_PATH: Path to client private key file for mTLS (optional)
        EDGEWORKS_CA_PATH: Path to CA certificate file for server verification (optional)
        EDGEWORKS_EDGE_ID: Edge ID for logging (optional)
        EDGEWORKS_DEVICE_ID: Device ID for logging (optional)
        EDGEWORKS_ADAPTER_ID: Adapter ID for logging (optional)

    Args:
        journal_url: Journal service URL. If not provided, reads from
            EDGEWORKS_JOURNAL_URL environment variable or defaults to
            "http://localhost:8080".
        cert_path: Path to client certificate file for mTLS. If not provided,
            reads from EDGEWORKS_CERT_PATH environment variable.
        key_path: Path to client private key file for mTLS. If not provided,
            reads from EDGEWORKS_KEY_PATH environment variable.
        verify: Path to CA certificate file for server verification, or
            True/False to enable/disable verification. If not provided and
            EDGEWORKS_CA_PATH is set, uses that path. Defaults to True.
        edge_id: Edge ID for logging. If not provided, reads from
            EDGEWORKS_EDGE_ID environment variable.
        device_id: Device ID for logging. If not provided, reads from
            EDGEWORKS_DEVICE_ID environment variable.
        adapter_id: Adapter ID for logging. If not provided, reads from
            EDGEWORKS_ADAPTER_ID environment variable.

    Returns:
        A configured JournalClient ready to use.

    Example:
        >>> from edgeworks_sdk import create_client
        >>>
        >>> # Minimal usage with defaults
        >>> client = create_client()
        >>>
        >>> # With environment variables
        >>> # export EDGEWORKS_JOURNAL_URL="https://journal:8080"
        >>> client = create_client()
        >>>
        >>> # With explicit configuration
        >>> client = create_client(
        ...     journal_url="https://journal:8080",
        ...     adapter_id="my-adapter"
        ... )
    """
    # Import here to avoid circular import
    from edgeworks_sdk.core.client import JournalClient
    from edgeworks_sdk.transports.http import HTTPTransport

    # Read from environment variables if not explicitly provided
    if journal_url is None:
        journal_url = os.getenv("EDGEWORKS_JOURNAL_URL", "http://localhost:8080")
    if cert_path is None:
        cert_path = os.getenv("EDGEWORKS_CERT_PATH")
    if key_path is None:
        key_path = os.getenv("EDGEWORKS_KEY_PATH")
    # Handle CA path from environment variable
    # Only override verify if it's still True (default) and EDGEWORKS_CA_PATH is set
    if verify is True:
        ca_path = os.getenv("EDGEWORKS_CA_PATH")
        if ca_path:
            verify = ca_path
    if edge_id is None:
        edge_id = os.getenv("EDGEWORKS_EDGE_ID")
    if device_id is None:
        device_id = os.getenv("EDGEWORKS_DEVICE_ID")
    if adapter_id is None:
        adapter_id = os.getenv("EDGEWORKS_ADAPTER_ID")

    # Create transport with sensible defaults
    transport = HTTPTransport(
        url=journal_url,
        cert_path=cert_path,
        key_path=key_path,
        verify=verify,
        edge_id=edge_id,
        device_id=device_id,
        adapter_id=adapter_id,
    )

    # Create client with defaults
    return JournalClient(
        transport=transport,
        edge_id=edge_id,
        device_id=device_id,
        adapter_id=adapter_id,
    )


def create_event(
    *,
    edge_id: str,
    device_id: str,
    adapter_id: str,
    interface: str,
    event_type: str,
    payload: dict[str, Any],
    schema_version: str = "1.0",
    observed_ts: str | None = None,
    trace: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Create an event envelope with minimal boilerplate.

    This is a convenience function that creates a properly formatted event
    envelope with sensible defaults. It automatically sets the observed_ts
    to the current UTC time if not provided.

    Args:
        edge_id: Edge identifier.
        device_id: Device identifier.
        adapter_id: Adapter identifier.
        interface: Interface type (e.g., "opcua", "modbus", "http").
        event_type: Event type (e.g., "telemetry", "health", "alarm").
        payload: Event payload as a dictionary.
        schema_version: Schema version (default: "1.0").
        observed_ts: ISO 8601 timestamp when the event was observed.
            If not provided, uses current UTC time.
        trace: Optional W3C trace context with trace_id, span_id, and
            trace_flags. See spec/envelope.json for format.

    Returns:
        A properly formatted event envelope dictionary.

    Example:
        >>> from edgeworks_sdk import create_event
        >>>
        >>> event = create_event(
        ...     edge_id="edge-01",
        ...     device_id="device-123",
        ...     adapter_id="opcua-adapter",
        ...     interface="opcua",
        ...     event_type="telemetry",
        ...     payload={"temperature": 23.5}
        ... )
    """
    # Use current UTC time if not provided
    if observed_ts is None:
        observed_ts = datetime.now(UTC).isoformat()

    event: dict[str, Any] = {
        "edge_id": edge_id,
        "device_id": device_id,
        "adapter_id": adapter_id,
        "interface": interface,
        "event_type": event_type,
        "schema_version": schema_version,
        "observed_ts": observed_ts,
        "payload": payload,
    }

    # Add trace context if provided
    if trace is not None:
        event["trace"] = trace

    return event
