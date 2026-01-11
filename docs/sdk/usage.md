# EdgeWorks Adapter SDK – Usage Guide

This guide explains how to use the EdgeWorks Adapter SDK in your adapters to append events to the Event Journal.

## Table of Contents

- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Appending Events](#appending-events)
- [Error Handling](#error-handling)
- [Backpressure Handling](#backpressure-handling)
- [Best Practices](#best-practices)
- [Examples](#examples)

---

## Quick Start

### Basic Usage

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

## Configuration

### Default Configuration Values

All configuration constants are defined in `edgeworks_sdk.config` and can be overridden when creating SDK instances.

#### JournalClient Configuration

| Constant | Default | Description |
|----------|---------|-------------|
| `DEFAULT_MAX_RETRIES` | `2` | Maximum retry attempts for transient failures (3 total attempts) |
| `DEFAULT_MAX_BLOCK_TIME` | `300.0` | Maximum time (seconds) to block when backpressure is active |
| `DEFAULT_BLOCK_RETRY_INTERVAL` | `1.0` | Interval (seconds) between backpressure state checks |
| `BACKOFF_BASE` | `2` | Base for exponential backoff (results in 1s, 2s, 4s, 8s delays) |

#### HTTPTransport Configuration

| Constant | Default | Description |
|----------|---------|-------------|
| `DEFAULT_TIMEOUT` | `30.0` | Overall request timeout (seconds) |
| `DEFAULT_CONNECT_TIMEOUT` | `10.0` | Connection establishment timeout (seconds) |
| `DEFAULT_READ_TIMEOUT` | `30.0` | Response read timeout (seconds) |
| `DEFAULT_WRITE_TIMEOUT` | `30.0` | Request write timeout (seconds) |
| `DEFAULT_POOL_TIMEOUT` | `5.0` | Connection pool acquisition timeout (seconds) |
| `DEFAULT_MAX_CONNECTIONS` | `100` | Maximum connections in pool |
| `DEFAULT_MAX_KEEPALIVE_CONNECTIONS` | `20` | Maximum keepalive connections |
| `DEFAULT_KEEPALIVE_EXPIRY` | `5.0` | Keepalive connection expiry (seconds) |

### Overriding Configuration

You can override any default value when creating SDK instances:

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Override JournalClient defaults
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(
    transport=transport,
    max_retries=5,                    # Override DEFAULT_MAX_RETRIES
    max_block_time=600.0,             # Override DEFAULT_MAX_BLOCK_TIME (10 minutes)
    block_retry_interval=2.0,         # Override DEFAULT_BLOCK_RETRY_INTERVAL
)

# Override HTTPTransport defaults
transport = HTTPTransport(
    url="https://journal:8080",
    timeout=60.0,                     # Override DEFAULT_TIMEOUT
    connect_timeout=20.0,              # Override DEFAULT_CONNECT_TIMEOUT
    max_connections=200,               # Override DEFAULT_MAX_CONNECTIONS
    keepalive_expiry=10.0,            # Override DEFAULT_KEEPALIVE_EXPIRY
)
```

### Using mTLS

```python
from edgeworks_sdk.transports import HTTPTransport

transport = HTTPTransport(
    url="https://journal:8080",
    cert=("/path/to/cert.pem", "/path/to/key.pem"),  # Client certificate
    verify="/path/to/ca.pem"                         # CA certificate
)
```

---

## Appending Events

### Basic Append

```python
result = client.append(event)
```

### Append with Idempotency Key

Always use idempotency keys for events that may be retried:

```python
idempotency_key = f"{adapter_id}:{device_id}:{source_id}:{observed_ts}"
result = client.append(event, idempotency_key=idempotency_key)
```

See [Idempotency Model](./idempotency.md) for detailed guidance on idempotency key format and usage.

### AppendResult

The `append()` method returns an `AppendResult` object:

```python
result = client.append(event)
print(f"Offset: {result.offset}")
print(f"Ingested timestamp: {result.ingested_ts}")
print(f"Status: {result.status}")  # "success" or "accepted"
```

---

## Error Handling

The SDK uses a clear error taxonomy to distinguish between different failure types:

### Error Types

| Exception | When Raised | Should Retry? |
|-----------|-------------|---------------|
| `TransientError` | Network errors, timeouts, 5xx server errors | Yes (with same idempotency key) |
| `JournalError` | Validation errors, 4xx client errors | No (fix the issue first) |
| `BackpressureError` | Journal unavailable or under pressure (after timeout) | No (handle explicitly) |
| `TransportError` | Other transport-level failures | Maybe (depends on context) |

### Handling Errors

```python
from edgeworks_sdk.exceptions import (
    TransientError,
    JournalError,
    BackpressureError,
    TransportError,
)

try:
    result = client.append(event, idempotency_key=key)
except TransientError as e:
    # Network issue or temporary server error
    # SDK already retried, but you may want to retry again later
    logger.warning(f"Transient error: {e}")
    # Consider implementing your own retry logic here
except JournalError as e:
    # Invalid event or authentication failure
    # Do NOT retry without fixing the issue
    logger.error(f"Permanent error: {e}")
    # Fix the event or configuration, then retry
except BackpressureError as e:
    # Journal is unavailable or under pressure
    # Handle backpressure explicitly (slow down, pause, emit health event)
    logger.warning(f"Backpressure: {e}")
    # Implement backpressure handling (see below)
except TransportError as e:
    # Other transport errors
    logger.error(f"Transport error: {e}")
```

---

## Backpressure Handling

The SDK implements **blocking behavior** when backpressure is detected:

- **Blocks** (waits and retries) when backpressure is active
- **Fails fast** on permanent errors
- **Retries** transient errors with exponential backoff

### Blocking Behavior

When backpressure is detected (`JOURNAL_UNAVAILABLE`, `DISK_PRESSURE`, `BACKPRESSURE_ACTIVE`):

1. The SDK **blocks** (waits and retries) until:
   - Backpressure clears (state becomes `OK`), or
   - `max_block_time` is reached (raises `BackpressureError`)

2. This ensures events are **not dropped** when the Journal is temporarily unavailable

### Checking Backpressure State

You can proactively check backpressure state:

```python
from edgeworks_sdk.backpressure import BackpressureState

state = client.get_backpressure_state()

if state == BackpressureState.OK:
    # Continue normal operation
    result = client.append(event)
elif state == BackpressureState.BACKPRESSURE_ACTIVE:
    # Slow down ingest rate
    time.sleep(1.0)
elif state == BackpressureState.JOURNAL_UNAVAILABLE:
    # Pause operations
    pause_operations()
elif state == BackpressureState.DISK_PRESSURE:
    # Significantly reduce ingest rate
    time.sleep(5.0)
```

### Handling BackpressureError

When `BackpressureError` is raised (after `max_block_time` is reached):

```python
try:
    result = client.append(event, idempotency_key=key)
except BackpressureError as e:
    # Journal has been unavailable for too long
    logger.error(f"Backpressure timeout: {e}")
    
    # Options:
    # 1. Emit a health event
    emit_health_event("journal_unavailable")
    
    # 2. Pause operations
    pause_operations()
    
    # 3. Reduce ingest rate significantly
    reduce_ingest_rate()
```

---

## Best Practices

### 1. Always Use Idempotency Keys

```python
# Good: Deterministic idempotency key
idempotency_key = f"{adapter_id}:{device_id}:{source_id}:{observed_ts}"
result = client.append(event, idempotency_key=idempotency_key)

# Bad: No idempotency key (risks duplicates on retry)
result = client.append(event)
```

### 2. Handle Errors Explicitly

```python
# Good: Explicit error handling
try:
    result = client.append(event, idempotency_key=key)
except JournalError as e:
    logger.error(f"Invalid event: {e}")
    # Fix the issue before retrying
except BackpressureError as e:
    logger.warning(f"Backpressure: {e}")
    # Handle backpressure explicitly

# Bad: Silent failure
try:
    result = client.append(event)
except Exception:
    pass  # Don't do this!
```

### 3. Use Context Managers for Resource Cleanup

```python
# Good: Automatic cleanup
with HTTPTransport(url="https://journal:8080") as transport:
    client = JournalClient(transport=transport)
    result = client.append(event)

# Also good: Explicit cleanup
transport = HTTPTransport(url="https://journal:8080")
try:
    client = JournalClient(transport=transport)
    result = client.append(event)
finally:
    transport.close()
```

### 4. Configure Timeouts Appropriately

```python
# For high-latency networks
transport = HTTPTransport(
    url="https://journal:8080",
    timeout=60.0,           # Longer timeout
    connect_timeout=20.0,    # Longer connection timeout
)

# For low-latency networks
transport = HTTPTransport(
    url="https://journal:8080",
    timeout=10.0,           # Shorter timeout
    connect_timeout=5.0,     # Shorter connection timeout
)
```

### 5. Monitor Backpressure State

```python
# Periodically check backpressure state
state = client.get_backpressure_state()
if state != BackpressureState.OK:
    logger.warning(f"Backpressure detected: {state}")
    adjust_ingest_rate(state)
```

---

## Examples

### OPC UA Adapter Example

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport
from edgeworks_sdk.exceptions import JournalError, BackpressureError
import asyncio

# Initialize SDK
transport = HTTPTransport(
    url="https://journal:8080",
    cert=("/path/to/cert.pem", "/path/to/key.pem"),
    verify="/path/to/ca.pem"
)
client = JournalClient(
    transport=transport,
    max_retries=3,
    max_block_time=600.0,  # 10 minutes
)

async def read_and_append():
    # Read from OPC UA device
    node_value = await opcua_client.read_node("ns=2;s=Temperature")
    
    # Create event
    event = {
        "edge_id": "edge-01",
        "device_id": "device-123",
        "adapter_id": "opcua-adapter",
        "interface": "opcua",
        "event_type": "telemetry",
        "schema_version": "1.0",
        "observed_ts": node_value.timestamp.isoformat(),
        "payload": {
            "node_id": "ns=2;s=Temperature",
            "value": node_value.value,
            "quality": node_value.quality.name
        }
    }
    
    # Generate idempotency key
    idempotency_key = f"opcua-adapter:device-123:ns=2;s=Temperature:{node_value.timestamp.isoformat()}"
    
    # Append event
    try:
        result = client.append(event, idempotency_key=idempotency_key)
        logger.info(f"Appended at offset {result.offset}")
    except JournalError as e:
        logger.error(f"Invalid event: {e}")
        # Fix the event and retry
    except BackpressureError as e:
        logger.warning(f"Backpressure: {e}")
        # Slow down or pause
        await asyncio.sleep(5.0)
```

### Modbus Adapter Example

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport
from edgeworks_sdk.backpressure import BackpressureState

# Initialize SDK
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

def read_modbus_register():
    # Read from Modbus device
    value = modbus_client.read_holding_registers(40001, 1)
    
    # Create event
    event = {
        "edge_id": "edge-01",
        "device_id": "plc-01",
        "adapter_id": "modbus-adapter",
        "interface": "modbus",
        "event_type": "telemetry",
        "schema_version": "1.0",
        "observed_ts": datetime.utcnow().isoformat() + "Z",
        "payload": {
            "register": 40001,
            "value": value[0]
        }
    }
    
    # Generate idempotency key
    sequence_number = get_sequence_number()  # Your sequence tracking
    idempotency_key = f"modbus-adapter:plc-01:40001:{sequence_number}"
    
    # Check backpressure before appending
    state = client.get_backpressure_state()
    if state == BackpressureState.OK:
        result = client.append(event, idempotency_key=idempotency_key)
        logger.info(f"Appended at offset {result.offset}")
    else:
        logger.warning(f"Backpressure detected: {state}, skipping append")
        # The SDK will block on append() anyway, but you can skip proactively
```

### HTTP Ingest Adapter Example

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport
from flask import Flask, request

app = Flask(__name__)

# Initialize SDK
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

@app.route("/ingest", methods=["POST"])
def ingest():
    data = request.json
    
    # Create event
    event = {
        "edge_id": "edge-01",
        "device_id": data.get("device_id"),
        "adapter_id": "http-ingest",
        "interface": "http",
        "event_type": "telemetry",
        "schema_version": "1.0",
        "observed_ts": datetime.utcnow().isoformat() + "Z",
        "payload": data.get("payload")
    }
    
    # Use request ID as idempotency key
    idempotency_key = f"http-ingest:{data.get('device_id')}:{request.headers.get('X-Request-ID')}"
    
    try:
        result = client.append(event, idempotency_key=idempotency_key)
        return {"status": "success", "offset": result.offset}, 200
    except JournalError as e:
        return {"status": "error", "message": str(e)}, 400
    except BackpressureError as e:
        return {"status": "backpressure", "message": str(e)}, 503
```

---

## Related Documentation

- [Design Specification](./design.md) - SDK architecture and design principles
- [Idempotency Model](./idempotency.md) - Idempotency key format and usage
- [Issues](./issues.md) - Known issues and limitations
