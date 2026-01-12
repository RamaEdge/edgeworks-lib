# EdgeWorks Adapter SDK – Usage Guide

This guide explains how to use the EdgeWorks Adapter SDK in your adapters to append events to the Event Journal.

## Table of Contents

- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Appending Events](#appending-events)
- [Error Handling](#error-handling)
- [Backpressure Handling](#backpressure-handling)
- [Health Events](#health-events)
- [HTTP Probes (Optional)](#http-probes-optional)
- [Metrics](#metrics)
- [Trace Context Propagation](#trace-context-propagation)
- [Structured Logging](#structured-logging)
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

The SDK supports mTLS (mutual TLS) for secure communication with the Event Journal. mTLS is **optional by default** - you can enable it by providing certificate paths and setting `require_cert=True` if you want the SDK to refuse to start without valid certificates.

#### Certificate Configuration

Certificates are typically mounted from Kubernetes secrets (managed by cert-manager).
The SDK loads certificates from file paths and validates them on initialization.

```python
from edgeworks_sdk.transports import HTTPTransport

# Production: Use cert_path and key_path from Kubernetes secrets
transport = HTTPTransport(
    url="https://journal:8080",
    cert_path="/etc/certs/tls.crt",  # From Kubernetes secret mount
    key_path="/etc/certs/tls.key",   # From Kubernetes secret mount
    verify="/path/to/ca.pem",         # CA certificate for server verification
    require_cert=True,                # Required in production
)
```

#### Legacy API (Still Supported)

```python
# Legacy: Using cert tuple (still supported for backward compatibility)
transport = HTTPTransport(
    url="https://journal:8080",
    cert=("/path/to/cert.pem", "/path/to/key.pem"),  # Client certificate tuple
    verify="/path/to/ca.pem"                         # CA certificate
)
```

#### Certificate Validation

The SDK validates certificates on initialization when provided:
- **Certificate files must exist** - raises `CertificateError` if files are missing
- **Certificate must be valid PEM format** - raises `CertificateError` if format is invalid
- **Key must be valid PEM format** - raises `CertificateError` if format is invalid
- **Certificate and key must match** - raises `CertificateError` if they're not a pair
- **SDK refuses to start** - if `require_cert=True` and certificates are invalid or missing

**Note:** The SDK validates certificate format and matching. Certificate chain validation
and expiration checks happen during the TLS handshake with the Event Journal server.

#### Certificate Rotation

Certificate rotation is handled entirely by cert-manager and Kubernetes:
- cert-manager generates and rotates certificates automatically
- Kubernetes updates the mounted secret files when certificates are rotated
- The SDK uses certificates from the mounted file paths
- No additional rotation logic is needed in the SDK

#### Certificate Requirements

By default, mTLS is optional (`require_cert=False`). You can use the SDK without certificates
for development or when mTLS is not required.

```python
# With mTLS (optional, but recommended for production)
transport = HTTPTransport(
    url="https://journal:8080",
    cert_path="/etc/certs/tls.crt",
    key_path="/etc/certs/tls.key",
    require_cert=True,  # SDK refuses to start without valid certificates
)

# Without mTLS (default, for development or when not required)
transport = HTTPTransport(
    url="https://journal:8080",
    # No certificates needed
)
```

**Note:** When `require_cert=True`, the SDK will refuse to start without valid certificates.
When `require_cert=False` (default), certificates are optional and the SDK will work without them.

### ServiceAccount Token Authentication

The SDK automatically supports Kubernetes ServiceAccount token authentication. When running in a Kubernetes environment, the SDK will automatically read the ServiceAccount token from the standard mount point (`/var/run/secrets/kubernetes.io/serviceaccount/token`) and include it as a Bearer token in the `Authorization` header for all HTTP requests.

**Automatic Behavior:**
- The SDK automatically reads the ServiceAccount token on first use
- The token is cached for the lifetime of the transport instance
- The token is included in all HTTP requests (`append()` and `get_backpressure_state()`)
- If the token is not available (e.g., running outside Kubernetes), the SDK continues to work without it

**No Configuration Required:**
```python
# ServiceAccount token is automatically used if available
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Token is automatically included in requests
result = client.append(event)
```

**Behavior:**
- If the token exists at the standard Kubernetes mount point, it is automatically loaded and used
- If the token does not exist (e.g., running outside Kubernetes), the SDK works without it
- Token reading errors are logged as warnings but do not prevent the SDK from functioning
- The token is cached after first read to avoid repeated file I/O

This enables seamless authentication in Kubernetes environments without requiring explicit configuration.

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
    from edgeworks_sdk import emit_health_event
    emit_health_event(
        client,
        edge_id="edge-01",
        device_id="adapter-health",
        adapter_id="opcua-adapter",
        interface="opcua",
        status="degraded",
        reason="journal_unavailable"
    )
    
    # 2. Pause operations
    pause_operations()
    
    # 3. Reduce ingest rate significantly
    reduce_ingest_rate()
```

### Throttle Helpers

The SDK provides simple throttle helpers to make it easy for adapters to slow polling or pause subscriptions based on backpressure state.

#### Slowing Polling

Use `throttle_polling()` in polling loops to automatically slow down when the Journal is under pressure:

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport
from edgeworks_sdk.throttle import throttle_polling
import time

client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))

# Polling loop with automatic throttling
while True:
    # Do polling work
    data = poll_device()
    event = create_event(data)
    client.append(event, idempotency_key=generate_key(data))
    
    # Automatically throttle based on backpressure state
    delay = throttle_polling(client)
    time.sleep(delay)
```

You can customize the delays for each backpressure state:

```python
# Custom delays (in seconds)
delay = throttle_polling(
    client,
    delay_ok=0.0,              # No delay when OK
    delay_backpressure=2.0,     # 2s delay when BACKPRESSURE_ACTIVE
    delay_disk_pressure=10.0,   # 10s delay when DISK_PRESSURE
    delay_unavailable=30.0,     # 30s delay when JOURNAL_UNAVAILABLE
)
time.sleep(delay)
```

#### Manual Throttle Delay

If you already have the backpressure state, use `get_throttle_delay()`:

```python
from edgeworks_sdk.backpressure import BackpressureState
from edgeworks_sdk.throttle import get_throttle_delay

state = client.get_backpressure_state()
delay = get_throttle_delay(state)
time.sleep(delay)
```

#### Pausing Subscriptions

Use `should_pause()` to check if operations should be paused:

```python
from edgeworks_sdk.throttle import should_pause

state = client.get_backpressure_state()
if should_pause(state):
    # Journal is unavailable, pause subscriptions
    pause_subscriptions()
    # Wait for Journal to become ready
    wait_for_ready(client, timeout=60.0)
    resume_subscriptions()
else:
    # Continue normal operation
    continue_polling()
```

#### Waiting for Journal to Become Ready

Use `wait_for_ready()` to pause operations until the Journal becomes available:

```python
from edgeworks_sdk.throttle import wait_for_ready

# Wait up to 60 seconds for Journal to become ready
if wait_for_ready(client, check_interval=1.0, timeout=60.0):
    # Journal is ready, resume operations
    resume_subscriptions()
else:
    # Timeout reached, Journal still not ready
    logger.warning("Journal not ready after 60 seconds")
    from edgeworks_sdk import emit_health_event
    emit_health_event(
        client,
        edge_id="edge-01",
        device_id="adapter-health",
        adapter_id="opcua-adapter",
        interface="opcua",
        status="degraded",
        reason="journal_unavailable"
    )
```

Wait indefinitely (until Journal becomes ready):

```python
# Wait indefinitely until Journal becomes ready
wait_for_ready(client, check_interval=1.0, timeout=None)
resume_subscriptions()
```

---

## Health Events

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

## Metrics

The SDK automatically instruments all operations with OpenTelemetry metrics. Metrics are emitted automatically when using the SDK - no additional configuration is required.

### Available Metrics

The SDK exports the following metrics:

| Metric Name | Type | Description |
|------------|------|-------------|
| `events_appended_total` | Counter | Total number of events successfully appended to the Event Journal |
| `append_latency_ms` | Histogram | Latency of append operations in milliseconds |
| `append_failures_total` | Counter | Total number of failed append operations |
| `backpressure_active` | Gauge | Indicates if backpressure is currently active (1) or not (0) |

### Metric Details

**events_appended_total**
- Incremented on every successful `append()` call
- No labels/attributes

**append_latency_ms**
- Recorded for every append operation (successful or failed)
- Measured from the start of the append attempt until completion
- Includes retry time and backpressure blocking time

**append_failures_total**
- Incremented when an append operation fails after all retries are exhausted
- Includes both transient and permanent errors

**backpressure_active**
- Set to 1 when backpressure is active (BACKPRESSURE_ACTIVE, JOURNAL_UNAVAILABLE, or DISK_PRESSURE)
- Set to 0 when backpressure is not active (OK state)
- Updated automatically when checking backpressure state

### Using Metrics

Metrics are automatically emitted when using the SDK. To collect and export metrics, configure an OpenTelemetry metrics exporter:

```python
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.prometheus import PrometheusMetricReader

# Configure OpenTelemetry metrics exporter (example with Prometheus)
from opentelemetry.exporter.prometheus import PrometheusMetricReader

reader = PrometheusMetricReader()
provider = MeterProvider(metric_readers=[reader])
metrics.set_meter_provider(provider)

# Now use the SDK - metrics will be automatically collected
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Metrics are automatically recorded for all operations
result = client.append(event)
```

### Metric Collection

The SDK uses OpenTelemetry's global meter provider. Configure your OpenTelemetry setup before using the SDK to ensure metrics are exported to your observability backend (Prometheus, OTLP, etc.).

**Note:** Metrics never fail - if metric recording encounters an error, it is silently ignored to ensure SDK operations are never affected by metrics issues.

---

## Trace Context Propagation

The SDK automatically injects W3C Trace Context into event envelopes when an active OpenTelemetry span exists. This links device read operations to append calls in distributed traces, enabling end-to-end observability across the EdgeWorks platform.

### Automatic Trace Context Injection

Trace context is automatically extracted from the current OpenTelemetry span and added to the event envelope when calling `append()`. If no active span exists, the event is appended without a trace field (trace context is optional).

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

# Configure OpenTelemetry tracing
tracer_provider = TracerProvider()
tracer_provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(tracer_provider)

tracer = trace.get_tracer(__name__)

# Create SDK client
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Create a span for device read operation
with tracer.start_as_current_span("device-read") as span:
    # Read data from device
    temperature = read_device_temperature()
    
    # Append event - trace context is automatically injected
    event = {
        "edge_id": "edge-01",
        "device_id": "device-123",
        "adapter_id": "opcua-adapter",
        "interface": "opcua",
        "event_type": "telemetry",
        "schema_version": "1.0",
        "observed_ts": "2026-01-08T10:15:30.123Z",
        "payload": {"temperature": temperature}
    }
    
    result = client.append(event)
    # Event now contains trace field linking to the "device-read" span
```

### Trace Context Format

The trace context follows the W3C Trace Context specification and is added to the event envelope as an optional `trace` field:

```json
{
  "trace": {
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "span_id": "00f067aa0ba902b7",
    "trace_flags": "01"
  }
}
```

- **trace_id**: 32 lowercase hexadecimal characters (128-bit trace identifier)
- **span_id**: 16 lowercase hexadecimal characters (64-bit span identifier)
- **trace_flags**: 2 lowercase hexadecimal characters (sampling flags, bit 0 indicates sampled)

### Manual Trace Context Injection

You can also manually inject trace context if needed:

```python
from edgeworks_sdk.helpers.tracing import extract_trace_context, inject_trace_context

# Extract trace context from current span
trace_context = extract_trace_context()

if trace_context:
    # Manually add to event
    event["trace"] = trace_context

# Or use the inject function
inject_trace_context(event)
```

### Trace Context Behavior

- **Automatic**: Trace context is automatically injected when calling `client.append()` if an active span exists
- **Optional**: If no active span exists, the event is appended without a trace field
- **Non-blocking**: Trace extraction never fails - if extraction encounters an error, the event is appended without trace context
- **Preserved**: If an event already contains a trace field, it is not overwritten

**Note:** Trace context extraction never fails - if extraction encounters an error, it is silently ignored to ensure SDK operations are never affected by tracing issues.

---

## Structured Logging

The SDK provides structured logging with correlation IDs (edge_id, device_id, adapter_id) that are automatically included in log records where applicable. This enables better observability and log correlation across the EdgeWorks platform.

### Automatic Correlation ID Extraction

The SDK automatically extracts correlation IDs from events when appending, so logs include the relevant context:

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Create transport and client
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Append an event - correlation IDs are automatically extracted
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

# Logs from append() will include edge_id, device_id, adapter_id
result = client.append(event)
```

### Setting Correlation IDs at Initialization

You can also set correlation IDs when creating the client or transport, which will be used for all log records:

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Set correlation IDs at transport level
transport = HTTPTransport(
    url="https://journal:8080",
    edge_id="edge-01",
    adapter_id="opcua-adapter"
)

# Set correlation IDs at client level (overrides transport if both set)
client = JournalClient(
    transport=transport,
    edge_id="edge-01",
    device_id="device-123",
    adapter_id="opcua-adapter"
)
```

### Using Structured Logging in Your Adapter

You can use the SDK's structured logging utilities directly in your adapter code:

```python
from edgeworks_sdk.helpers.logging import get_logger, extract_correlation_ids

# Get a logger with correlation IDs
logger = get_logger(__name__, edge_id="edge-01", adapter_id="opcua-adapter")
logger.info("Adapter started")

# Extract correlation IDs from an event
event = {
    "edge_id": "edge-01",
    "device_id": "device-123",
    "adapter_id": "opcua-adapter",
    # ... other fields
}

correlation_ids = extract_correlation_ids(event)
logger = get_logger(__name__, **correlation_ids)
logger.info("Processing event")
```

### Log Format

The SDK uses Python's standard logging module with the `extra` parameter to pass structured fields. Correlation IDs (edge_id, device_id, adapter_id) are passed via the `extra` parameter and will be included in log records when available.

The application-level formatter (configured by adapters) handles JSON output. This matches the pattern used in EdgeWorks services, where structured fields are passed via `extra` and the formatter outputs JSON.

Example log output (format depends on your formatter configuration):

```json
{
  "timestamp": "2026-01-08T10:15:30.123456",
  "level": "INFO",
  "logger": "edgeworks_sdk.core.client",
  "message": "Event appended successfully at offset 12345",
  "edge_id": "edge-01",
  "device_id": "device-123",
  "adapter_id": "opcua-adapter"
}
```

Correlation IDs (edge_id, device_id, adapter_id) are only included when available. If not present, they are omitted from the log record.

### Configuring Log Output

Configure your logging formatter at the application level to output structured JSON. The SDK passes correlation IDs via the `extra` parameter, which your formatter can access and include in the output.

Example configuration:

```python
import json
import logging
from datetime import datetime

class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Add correlation IDs from extra if present
        if hasattr(record, "edge_id") and record.edge_id:
            log_data["edge_id"] = record.edge_id
        if hasattr(record, "device_id") and record.device_id:
            log_data["device_id"] = record.device_id
        if hasattr(record, "adapter_id") and record.adapter_id:
            log_data["adapter_id"] = record.adapter_id
        # Add any other extra fields
        for key, value in getattr(record, "__dict__", {}).items():
            if key not in ["name", "msg", "args", "created", "filename", "funcName",
                          "levelname", "levelno", "lineno", "module", "msecs", "message",
                          "pathname", "process", "processName", "relativeCreated", "thread",
                          "threadName", "exc_info", "exc_text", "stack_info"]:
                log_data[key] = value
        return json.dumps(log_data)

# Configure root logger
handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
logging.root.addHandler(handler)
logging.root.setLevel(logging.INFO)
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
