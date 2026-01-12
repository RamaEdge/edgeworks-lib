# EdgeWorks Adapter SDK – Usage Guide

This guide explains how to use the EdgeWorks Adapter SDK in your adapters to append events to the Event Journal.

## Quick Start

### Minimal Happy Path (< 20 lines)

The simplest way to get started is using the convenience functions:

```python
from edgeworks_sdk import create_client, create_event

# Create client with defaults (reads from environment variables)
client = create_client()

# Create and append an event
event = create_event(
    edge_id="edge-01",
    device_id="device-123",
    adapter_id="opcua-adapter",
    interface="opcua",
    event_type="telemetry",
    payload={"temperature": 23.5}
)

result = client.append(event)
print(f"Appended at offset {result.offset}")
```

**Environment Variables (optional):**
- `EDGEWORKS_JOURNAL_URL`: Journal service URL (default: "http://localhost:8080")
- `EDGEWORKS_ADAPTER_ID`: Adapter ID for logging
- `EDGEWORKS_EDGE_ID`: Edge ID for logging
- `EDGEWORKS_DEVICE_ID`: Device ID for logging

### Basic Usage (Explicit Configuration)

For more control, you can configure everything explicitly:

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Create transport
transport = HTTPTransport(url="https://journal:8080")

# Create client
client = JournalClient(transport=transport)

# Append an event
event = {
    "edge_id": "edge-01",
    "device_id": "device-123",
    "adapter_id": "opcua-adapter",
    "interface": "opcua",
    "event_type": "telemetry",
    "schema_version": "1.0",
    "observed_ts": "2026-01-08T10:15:30.123Z",
    "payload": {"temperature": 23.5}
}

result = client.append(event, idempotency_key="opcua-adapter:device-123:temp:2026-01-08T10:15:30.123Z")
print(f"Appended at offset {result.offset}")
```

---

## Documentation Guide

The SDK documentation is organized into focused guides:

### Core Features

- **[Configuration](./configuration.md)** - Configure the SDK, mTLS, ServiceAccount tokens, and secrets
- **[Appending Events](./appending-events.md)** - Append events to the Journal and handle errors
- **[Backpressure Handling](./backpressure.md)** - Handle backpressure and throttle operations

### Health & Observability

- **[Health Events & HTTP Probes](./health.md)** - Report health status and enable Kubernetes probes
- **[Observability](./observability.md)** - Metrics, tracing, and structured logging

### Best Practices & Examples

- **[How to Build an Adapter](./how-to-build-an-adapter.md)** - Step-by-step guide with templates and do's/don'ts
- **[Best Practices](./best-practices.md)** - Recommended patterns and practices
- **[Anti-Patterns](./anti-patterns.md)** - Forbidden behaviors and what to avoid
- **[Code Examples](./examples.md)** - Complete adapter examples (OPC UA, Modbus, HTTP)

---

## Related Documentation

- [Design Specification](./design.md) - SDK architecture and design principles
- [Idempotency Model](./idempotency.md) - Idempotency key format and usage
- [Issues](./issues.md) - Known issues and limitations

---

## Getting Help

For detailed information on specific topics, see the guides above. Each guide includes:

- Detailed explanations
- Code examples
- Configuration options
- Best practices
- Related documentation links
