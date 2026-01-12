# Observability

This guide covers metrics, tracing, and structured logging in the SDK.

## Table of Contents

- [Metrics](#metrics)
  - [Available Metrics](#available-metrics)
  - [Using Metrics](#using-metrics)
- [Trace Context Propagation](#trace-context-propagation)
  - [Automatic Trace Context Injection](#automatic-trace-context-injection)
  - [Manual Trace Context Injection](#manual-trace-context-injection)
- [Structured Logging](#structured-logging)
  - [Automatic Correlation ID Extraction](#automatic-correlation-id-extraction)
  - [Configuring Log Output](#configuring-log-output)

---

# Metrics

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


---

## Related Documentation

- [Quick Start Guide](./usage.md#quick-start) - Get started with the SDK
- [Appending Events](./appending-events.md) - How to append events
- [Configuration](./configuration.md) - SDK configuration options
