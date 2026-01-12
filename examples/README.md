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

### OPC UA Adapter (`opcua_adapter.py`)

A minimal "hello adapter" example demonstrating OPC UA telemetry ingestion:

- Simulated OPC UA client for reading node values
- Polling multiple nodes (Temperature, Pressure, Humidity)
- Event creation with proper timestamps
- Idempotency key generation
- Backpressure and error handling

**Run:**
```bash
# Set the Journal URL (optional, defaults to http://localhost:8080)
export EDGEWORKS_JOURNAL_URL="http://localhost:8080"

# Run the example
python examples/opcua_adapter.py
```

**What it demonstrates:**
- Reading telemetry from OPC UA nodes
- Creating events with `create_event()` convenience function
- Generating idempotency keys for OPC UA data
- Handling backpressure and transient errors
- Emitting health events

### Modbus Adapter (`modbus_adapter.py`)

A minimal "hello adapter" example demonstrating Modbus polling:

- Simulated Modbus client for reading holding registers
- Polling multiple registers (Temperature, Pressure, Humidity)
- Sequence number tracking for idempotency
- Proactive backpressure checking
- Backpressure and error handling

**Run:**
```bash
# Set the Journal URL (optional, defaults to http://localhost:8080)
export EDGEWORKS_JOURNAL_URL="http://localhost:8080"

# Run the example
python examples/modbus_adapter.py
```

**What it demonstrates:**
- Reading holding registers from Modbus devices
- Creating events with register data
- Using sequence numbers for idempotency keys
- Checking backpressure state before appending
- Handling backpressure and transient errors
- Emitting health events

### HTTP Ingest Adapter (`http_adapter.py`)

A minimal "hello adapter" example demonstrating HTTP-based telemetry ingestion:

- Flask-based HTTP server accepting POST requests
- JSON payload validation
- Request ID handling for idempotency
- Health and readiness endpoints for Kubernetes probes
- Backpressure and error handling with appropriate HTTP status codes

**Run:**
```bash
# Set the Journal URL (optional, defaults to http://localhost:8080)
export EDGEWORKS_JOURNAL_URL="http://localhost:8080"

# Run the example
python examples/http_adapter.py
```

**Test with curl:**
```bash
# Send telemetry data
curl -X POST http://localhost:8081/ingest \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: $(uuidgen)" \
  -d '{"device_id": "device-123", "payload": {"temperature": 23.5, "humidity": 50.0}}'

# Health check
curl http://localhost:8081/healthz

# Readiness check
curl http://localhost:8081/readyz
```

**What it demonstrates:**
- Accepting HTTP POST requests with telemetry data
- Validating incoming JSON payloads
- Using request IDs for idempotency
- Returning appropriate HTTP status codes (200, 400, 503)
- Implementing health and readiness endpoints
- Handling backpressure with 503 responses
- Emitting health events

**Note:** This example requires Flask. Install with `pip install flask`.

## Common Patterns

All examples demonstrate:
- SDK client initialization with `create_client()`
- Event envelope construction with `create_event()`
- Append operations with error handling
- Backpressure handling (blocking, retries, or graceful degradation)
- Health event emission with `emit_health_event()`
- Idempotency key generation appropriate to the interface type
