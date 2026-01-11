# EdgeWorks Adapter SDK - Python

Python bindings for the EdgeWorks Adapter SDK.

## Status

🚧 **Under Development**

This directory will contain the Python SDK implementation.

## Planned Structure

```
sdk-python/
├── edgeworks_sdk/
│   ├── __init__.py
│   ├── client.py          # Journal client
│   ├── envelope.py        # Event envelope models
│   ├── backpressure.py   # Backpressure signals
│   ├── health.py          # Health endpoints
│   └── observability.py   # Metrics, tracing, logging
├── tests/
│   └── test_client.py
├── pyproject.toml
└── README.md
```

## Requirements

- Python 3.12+
- Async/await support
- OpenTelemetry integration
