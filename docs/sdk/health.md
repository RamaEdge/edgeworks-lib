# Health Events and HTTP Probes

This guide covers health event reporting and optional HTTP probes for Kubernetes.

## Table of Contents

- [Health Events](#health-events)
  - [Health Taxonomy](#health-taxonomy)
  - [Emitting Health Events](#emitting-health-events)
  - [Health Event Parameters](#health-event-parameters)
  - [Examples](#examples)
- [HTTP Probes (Optional)](#http-probes-optional)
  - [Enabling HTTP Probes](#enabling-http-probes)
  - [Health Endpoint](#health-endpoint-healthz)
  - [Readiness Endpoint](#readiness-endpoint-readyz)
  - [Kubernetes Integration](#kubernetes-integration)

---

# Health Events

The SDK provides a helper function to emit health events into the Event Journal. Health events are the **preferred mechanism** for reporting adapter and system health status.

### Health Taxonomy

The SDK defines a standardized health taxonomy with states and reasons to ensure consistent health reporting across adapters.

#### Health States

The SDK provides four standardized health states:

- **`HealthState.OK`**: System is operating normally
- **`HealthState.DEGRADED`**: System is operating but with reduced functionality
- **`HealthState.PAUSED`**: System is intentionally paused (not processing events)
- **`HealthState.ERROR`**: System is in an error state and cannot operate normally

#### Health Reasons

Health reasons provide context for why a particular health state is reported. Each reason is associated with a primary health state:

**OK State Reasons:**
- `HealthReason.ALL_SYSTEMS_OPERATIONAL`: All systems are functioning normally
- `HealthReason.NORMAL_OPERATION`: Normal operational state

**DEGRADED State Reasons:**
- `HealthReason.JOURNAL_UNAVAILABLE`: Event Journal is temporarily unavailable
- `HealthReason.DISK_PRESSURE`: Journal is experiencing disk pressure
- `HealthReason.BACKPRESSURE_ACTIVE`: Journal is under general pressure
- `HealthReason.DEVICE_CONNECTION_DEGRADED`: Device connection is degraded but functional
- `HealthReason.PARTIAL_FUNCTIONALITY`: Only partial functionality is available
- `HealthReason.HIGH_LATENCY`: System is experiencing high latency

**PAUSED State Reasons:**
- `HealthReason.INTENTIONALLY_PAUSED`: System is intentionally paused
- `HealthReason.MAINTENANCE_MODE`: System is in maintenance mode
- `HealthReason.CONFIGURATION_UPDATE`: System is paused for configuration update

**ERROR State Reasons:**
- `HealthReason.DEVICE_CONNECTION_LOST`: Connection to device has been lost
- `HealthReason.AUTHENTICATION_FAILED`: Authentication has failed
- `HealthReason.CONFIGURATION_ERROR`: Configuration error detected
- `HealthReason.RUNTIME_ERROR`: Runtime error occurred
- `HealthReason.JOURNAL_ERROR`: Error communicating with Event Journal

#### Using the Health Taxonomy

```python
from edgeworks_sdk import JournalClient, emit_health_event, HealthState, HealthReason
from edgeworks_sdk.transports import HTTPTransport

client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))

# Use standardized health states and reasons
result = emit_health_event(
    client,
    edge_id="edge-01",
    device_id="adapter-health",
    adapter_id="opcua-adapter",
    interface="opcua",
    status=HealthState.OK,
    reason=HealthReason.ALL_SYSTEMS_OPERATIONAL,
    details={"uptime_seconds": 3600, "connected_devices": 5}
)

# Legacy string values are still supported for backward compatibility
result = emit_health_event(
    client,
    edge_id="edge-01",
    device_id="adapter-health",
    adapter_id="opcua-adapter",
    interface="opcua",
    status="healthy",  # Legacy string value
    reason="journal_unavailable"  # Legacy string value
)
```

#### Getting State for Reason

You can get the primary health state associated with a reason:

```python
from edgeworks_sdk.helpers.health_taxonomy import HealthReason, get_state_for_reason

state = get_state_for_reason(HealthReason.JOURNAL_UNAVAILABLE)
# Returns: HealthState.DEGRADED
```

### Emitting Health Events

Use `emit_health_event()` to create and append health events:

```python
from edgeworks_sdk import JournalClient, emit_health_event, HealthState, HealthReason
from edgeworks_sdk.transports import HTTPTransport

client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))

# Emit a healthy status using standardized taxonomy
result = emit_health_event(
    client,
    edge_id="edge-01",
    device_id="adapter-health",
    adapter_id="opcua-adapter",
    interface="opcua",
    status=HealthState.OK,
    reason=HealthReason.ALL_SYSTEMS_OPERATIONAL,
    details={"uptime_seconds": 3600, "connected_devices": 5}
)
print(f"Health event appended at offset {result.offset}")
```

### Health Event Parameters

- **client**: `JournalClient` instance to use for appending the event
- **edge_id**: Identifier for the edge node
- **device_id**: Identifier for the device or data source (typically the adapter itself for health events)
- **adapter_id**: Identifier for the adapter instance
- **interface**: Interface type (e.g., 'opcua', 'modbus', 'http', 'file')
- **status**: Health status. Can be a `HealthState` enum value (recommended) or a string for backward compatibility. Standard states: `HealthState.OK`, `HealthState.DEGRADED`, `HealthState.PAUSED`, `HealthState.ERROR`
- **reason**: Optional reason for the health status. Can be a `HealthReason` enum value (recommended) or a string for backward compatibility. See health taxonomy section for standard reasons.
- **details**: Optional dictionary with additional health information (e.g., uptime_seconds, connected_devices, error_count)
- **schema_version**: Schema version for the event envelope (default: "1.0")

### Example: Emitting Health Event on Backpressure

```python
from edgeworks_sdk import JournalClient, emit_health_event, BackpressureError, HealthState, HealthReason
from edgeworks_sdk.transports import HTTPTransport

client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))

try:
    result = client.append(event, idempotency_key=key)
except BackpressureError:
    # Emit health event when journal is unavailable
    emit_health_event(
        client,
        edge_id="edge-01",
        device_id="adapter-health",
        adapter_id="opcua-adapter",
        interface="opcua",
        status=HealthState.DEGRADED,
        reason=HealthReason.JOURNAL_UNAVAILABLE
    )
```

### Example: Periodic Health Reporting

```python
import time
from edgeworks_sdk import JournalClient, emit_health_event, HealthState, HealthReason
from edgeworks_sdk.transports import HTTPTransport

client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))
start_time = time.time()

# Emit health event every 60 seconds
while True:
    uptime = time.time() - start_time
    emit_health_event(
        client,
        edge_id="edge-01",
        device_id="adapter-health",
        adapter_id="opcua-adapter",
        interface="opcua",
        status=HealthState.OK,
        reason=HealthReason.NORMAL_OPERATION,
        details={
            "uptime_seconds": int(uptime),
            "connected_devices": get_connected_device_count(),
            "version": "1.0.0"
        }
    )
    time.sleep(60.0)
```

### Health Event Payload Structure

The health event payload includes:
- **status** (required): Health status string
- **reason** (optional): Reason for the status
- **details** (optional): Additional health information merged into the payload

The `observed_ts` field is automatically set to the current UTC timestamp when the event is created.

---

## HTTP Probes (Optional)

The SDK provides optional HTTP endpoints (`/healthz` and `/readyz`) for Kubernetes liveness and readiness probes. These endpoints can be enabled when needed and are disabled by default.

### Enabling HTTP Probes

To enable HTTP probes, create a `ProbesServer` instance and start it:

```python
from edgeworks_sdk import JournalClient, ProbesServer
from edgeworks_sdk.transports import HTTPTransport

# Create transport and client
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Create and start probes server
probes = ProbesServer(client=client, port=8080)
probes.start()

# ... adapter logic ...

# Stop probes server when shutting down
probes.stop()
```

### Health Endpoint (`/healthz`)

The `/healthz` endpoint indicates whether the adapter process is alive. It returns:
- `200 OK` if the adapter is healthy (default behavior)
- `503 Service Unavailable` if a custom health check fails

By default, `/healthz` always returns `200 OK`. You can provide a custom health check function:

```python
def custom_health_check() -> bool:
    # Check if adapter is healthy
    return check_internal_state()

probes = ProbesServer(
    client=client,
    port=8080,
    health_check=custom_health_check,
)
probes.start()
```

### Readiness Endpoint (`/readyz`)

The `/readyz` endpoint indicates whether the adapter is ready to accept traffic. It returns:
- `200 OK` if the adapter is ready (JournalClient backpressure state is OK)
- `503 Service Unavailable` if the adapter is not ready

When a `JournalClient` is provided, `/readyz` automatically checks if the backpressure state is `OK`:

```python
# With JournalClient - automatically checks backpressure state
probes = ProbesServer(client=client, port=8080)
probes.start()
```

You can also provide a custom readiness check function:

```python
def custom_ready_check() -> bool:
    # Check if adapter is ready
    return check_dependencies()

probes = ProbesServer(
    client=client,
    port=8080,
    ready_check=custom_ready_check,
)
probes.start()
```

### Configuration

The probes server can be configured with the following options:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `port` | `8080` | Port to listen on |
| `host` | `"0.0.0.0"` | Host to bind to (all interfaces) |
| `health_check` | `None` | Optional custom health check function |
| `ready_check` | `None` | Optional custom readiness check function |

### Kubernetes Integration

Configure Kubernetes liveness and readiness probes:

```yaml
apiVersion: v1
kind: Pod
spec:
  containers:
  - name: adapter
    livenessProbe:
      httpGet:
        path: /healthz
        port: 8080
      initialDelaySeconds: 30
      periodSeconds: 10
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      initialDelaySeconds: 5
      periodSeconds: 5
```

### Complete Example

```python
from edgeworks_sdk import JournalClient, ProbesServer
from edgeworks_sdk.transports import HTTPTransport
import signal
import sys

# Initialize SDK
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Start probes server
probes = ProbesServer(client=client, port=8080)
probes.start()

# Handle shutdown gracefully
def shutdown_handler(signum, frame):
    print("Shutting down...")
    probes.stop()
    transport.close()
    sys.exit(0)

signal.signal(signal.SIGINT, shutdown_handler)
signal.signal(signal.SIGTERM, shutdown_handler)

# Main adapter loop
try:
    while True:
        # ... adapter logic ...
        pass
except KeyboardInterrupt:
    shutdown_handler(None, None)
```

---


---

## Related Documentation

- [Quick Start Guide](./usage.md#quick-start) - Get started with the SDK
- [Backpressure Handling](./backpressure.md) - Handling backpressure scenarios
- [Configuration](./configuration.md) - SDK configuration options
