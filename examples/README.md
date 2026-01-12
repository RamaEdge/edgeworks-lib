# EdgeWorks Adapter SDK - Examples

Sample adapters demonstrating how to use the EdgeWorks Adapter SDK.

## Examples

### Simple Adapter (`simple_adapter.py`)

A minimal example demonstrating basic SDK usage:

- SDK client initialization with convenience functions
- Event envelope construction
- Append operations with error handling
- Health event emission

**Run:**
```bash
# Set the Journal URL (optional, defaults to http://localhost:8080)
export EDGEWORKS_JOURNAL_URL="http://localhost:8080"

# Run the example
python examples/simple_adapter.py
```

**What it demonstrates:**
- Creating a client using `create_client()` with environment variable defaults
- Creating events using `create_event()` convenience function
- Appending events to the Journal with `client.append()`
- Emitting health events with `emit_health_event()`
- Basic error handling for different error types

## Planned Examples

- `opcua-adapter/` - OPC UA adapter example
- `modbus-adapter/` - Modbus adapter example
- `http-adapter/` - HTTP polling adapter example
- `file-adapter/` - File watcher adapter example

Each example will demonstrate:
- SDK client initialization
- Event envelope construction
- Append operations with error handling
- Backpressure handling
- Health event emission
- Observability integration
