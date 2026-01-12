# Code Examples

This guide provides complete code examples for common adapter patterns.

## Table of Contents

- [OPC UA Adapter Example](#opc-ua-adapter-example)
- [Modbus Adapter Example](#modbus-adapter-example)
- [HTTP Ingest Adapter Example](#http-ingest-adapter-example)

---

## Quick Start

For complete, runnable "hello adapter" examples, see the [Examples Directory](../../examples/README.md):

- **[OPC UA Adapter](../../examples/opcua_adapter.py)** - Complete OPC UA telemetry example
- **[Modbus Adapter](../../examples/modbus_adapter.py)** - Complete Modbus polling example
- **[HTTP Ingest Adapter](../../examples/http_adapter.py)** - Complete HTTP ingest example

These examples demonstrate:
- SDK client initialization
- Event envelope construction
- Append operations with error handling
- Backpressure handling
- Health event emission
- Idempotency key generation

---

## OPC UA Adapter Example

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport
from edgeworks_sdk import JournalError, BackpressureError, MisconfigError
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

## Modbus Adapter Example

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

## HTTP Ingest Adapter Example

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

- [How to Build an Adapter](./how-to-build-an-adapter.md) - Step-by-step guide with templates
- [Quick Start Guide](./usage.md#quick-start) - Get started with the SDK
- [Configuration](./configuration.md) - SDK configuration options
- [Appending Events](./appending-events.md) - How to append events
- [Best Practices](./best-practices.md) - Best practices for using the SDK
