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
