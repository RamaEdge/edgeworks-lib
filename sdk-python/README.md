# EdgeWorks Adapter SDK - Python

Python bindings for the EdgeWorks Adapter SDK.

## Status

🚧 **Under Development**

Core transport interface and client implementation are available. Additional features (backpressure, health, observability) are planned.

## Current Structure

```
sdk-python/
├── edgeworks_sdk/
│   ├── __init__.py
│   ├── append_result.py   # Append result types
│   ├── client.py          # Journal client
│   ├── exceptions.py      # Exception classes
│   ├── transport.py       # Abstract transport interface
│   └── transports/
│       ├── __init__.py
│       └── http.py        # HTTP transport implementation
├── tests/
│   ├── __init__.py
│   ├── test_client.py     # Client tests
│   └── test_transport.py  # Transport interface tests
├── pyproject.toml
└── README.md
```

## Quick Start

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Create transport (can be swapped for gRPC, unix socket, etc.)
transport = HTTPTransport(url="https://journal:8080")

# Create client with transport
client = JournalClient(transport=transport)

# Append an event
event = {
    "edge_id": "edge-01",
    "device_id": "device-123",
    "adapter_id": "test-adapter",
    "interface": "test",
    "event_type": "telemetry",
    "schema_version": "1.0",
    "observed_ts": "2026-01-08T10:15:30.123Z",
    "payload": {"temperature": 23.5}
}

result = client.append(event, idempotency_key="key-123")
print(f"Appended at offset {result.offset}")
```

## Transport Interface

The SDK uses a pluggable transport interface (`JournalTransport`) that allows different transport mechanisms to be swapped without changing caller code. Currently, `HTTPTransport` is implemented as an example. Future implementations may include gRPC and unix socket transports.

## Retry Policy and Idempotency

The `JournalClient` implements bounded retries for transient failures:

- **Automatic retries**: The client automatically retries on `TransientError` (network errors, timeouts, 5xx server errors)
- **Bounded retries**: Default maximum of 2 retries (3 total attempts: initial + 2 retries)
- **Exponential backoff**: Retries use exponential backoff (1s, 2s, 4s, ...)
- **Idempotency preserved**: The same `idempotency_key` is used across all retry attempts to prevent duplicate events
- **No retry on permanent errors**: `JournalError` (4xx client errors) and `BackpressureError` are not retried

**Example with retries:**

```python
# Client with default retry policy (max_retries=2)
client = JournalClient(transport=transport)

# Client with custom retry policy
client = JournalClient(transport=transport, max_retries=3)

# Client with retries disabled
client = JournalClient(transport=transport, max_retries=0)
```

**Important**: Always provide an `idempotency_key` when appending events that may be retried. This ensures that if a retry occurs after a successful append (e.g., due to a timeout), the Journal will deduplicate the event and return the original result. See [Idempotency Model](../docs/sdk/idempotency.md) for details.

## Requirements

- Python 3.12+
- httpx >= 0.27.0 (for HTTP transport)

## Installation

```bash
cd sdk-python
pip install -e .
```

## Development

```bash
# Create virtual environment
make venv

# Run tests
make test-python

# Run linter
make lint-python

# Format code
make format-python
```
