# EdgeWorks Adapter SDK – Design Specification

## Purpose

The **EdgeWorks Adapter SDK** is a minimal, opinionated runtime library used by Adapters to ingest data from external systems (OPC UA, Modbus, HTTP, files, etc.) and **append events durably to the Event Journal**.

The SDK is intentionally boring:
- No business logic
- No broker publishing
- No buffering beyond what is required for correctness
- No hidden retries that change semantics

Its job is to make **lossless, observable, offline‑first ingest** easy and hard to misuse.

---

## Non‑Goals

The SDK explicitly does **not**:
- Publish to MQTT, NATS, Kafka, or any broker
- Perform aggregation, filtering, or enrichment
- Maintain historical databases
- Make routing decisions
- Implement device‑specific protocol logic

Adapters do that. The SDK just keeps them honest.

---

## Architectural Position

```
┌────────────┐      ┌───────────────┐      ┌───────────────┐
│   Device   │ ---> │   Adapter     │ ---> │ Adapter SDK   │
│ (OPC UA,   │      │ (Protocol     │      │ (Append-only  │
│  Modbus…)  │      │  Logic)       │      │  Journal API) │
└────────────┘      └───────────────┘      └──────┬────────┘
                                                   │
                                                   ▼
                                           ┌───────────────┐
                                           │ Event Journal │
                                           │ (Durable WAL) │
                                           └───────────────┘
```

**Acceptance boundary:**  
An event is considered *accepted* **only after a successful Journal append**.

---

## Core Guarantees

The SDK guarantees:

- **Durable ingest**: accepted events are persisted locally via the Journal
- **Explicit backpressure**: if ingest cannot proceed, adapters are forced to slow or pause
- **Idempotent retries**: safe re‑append on transient failures
- **Strict directionality**: adapters never publish downstream
- **Observable behavior**: metrics, logs, and traces are first‑class

---

## Event Model

### Event Envelope (Logical)

```json
{
  "edge_id": "edge-01",
  "device_id": "device-123",
  "adapter_id": "opcua-adapter",
  "interface": "opcua",
  "event_type": "telemetry",
  "schema_version": "1.0",
  "observed_ts": "2026-01-08T10:15:30.123Z",
  "payload": { },
  "trace": {
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "span_id": "00f067aa0ba902b7",
    "trace_flags": "01"
  }
}
```

**Note:** The `trace` field is optional. When present, it must follow W3C Trace Context format with `trace_id` (32 hex chars), `span_id` (16 hex chars), and `trace_flags` (2 hex chars). See `spec/envelope.json` for the complete schema.

### Assigned by Event Journal

The SDK **does not** assign:
- `offset`
- `ingested_ts`

These are added by the Journal and returned in the append response. See [Append Result Schema](../spec/append_result.json) for the complete response structure.

---

## SDK Responsibilities

### 1. Journal Client

Primary responsibility.

- Append events to the local Event Journal
- Enforce append‑only semantics
- Support idempotency keys
- Block or fail fast when durability cannot be guaranteed

**Transport Interface:** The SDK uses a pluggable transport interface (`JournalTransport`) that allows different transport mechanisms (mTLS HTTP, gRPC, unix socket) to be swapped without changing caller code. The `JournalClient` delegates to the transport implementation.

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Create transport (can be HTTP, gRPC, unix socket, etc.)
transport = HTTPTransport(url="https://journal:8080")

# Create client with transport
client = JournalClient(transport=transport)

# Append event
result = client.append(event, idempotency_key="key-123")
```

The `AppendResult` contains:
- `offset`: Sequential offset assigned by the Journal
- `ingested_ts`: ISO 8601 timestamp when the event was ingested
- `status`: Append operation status ("success" or "accepted")

See [Append Result Schema](../spec/append_result.json) for the complete contract.

If `append()` returns success, the event **will not be lost**.

**Idempotency:** The SDK supports idempotent appends via idempotency keys. See [Idempotency Model](./idempotency.md) for format, scope, TTL expectations, and retry scenarios.

---

### 2. Backpressure Contract

The SDK exposes explicit signals:

- `BACKPRESSURE_ACTIVE`
- `JOURNAL_UNAVAILABLE`
- `DISK_PRESSURE`

Adapters must respond by:
- Slowing polling
- Pausing subscriptions
- Emitting a health event

Silent drops are forbidden.

---

### 3. Health & Liveness

The SDK supports **two compatible mechanisms**:

**A. Health Events (Preferred)**  
Emit `event_type=health` events into the Journal.

**B. HTTP Endpoint**  
Expose `/healthz` and `/readyz` for Supervisor / Kubernetes probes.

The SDK does not publish health via brokers.

---

### 4. Observability

Built‑in instrumentation:

- **Metrics**
  - events_appended_total
  - append_latency_ms
  - append_failures_total
- **Tracing**
  - W3C trace context propagation
- **Logs**
  - Structured, leveled, correlation‑aware

OTEL is the default.

---

### 5. Security Model

- mTLS or local unix socket to Journal
- ServiceAccount‑scoped identity
- Server‑side enforcement of `adapter_id` / `device_id`
- No shared credentials between adapters

The SDK refuses to start if identity is misconfigured.

---

## Failure Semantics

| Scenario | SDK Behavior |
|-------|-------------|
| Journal unavailable | Block append (wait and retry until backpressure clears or timeout), emit health signal |
| Disk pressure | Block append (wait and retry until backpressure clears or timeout) |
| Backpressure active | Block append (wait and retry until backpressure clears or timeout) |
| Transient failure | Retry with idempotency (exponential backoff) |
| Permanent failure | Fail fast, do not accept (no retry) |

**No accepted event may be dropped. Ever.**

### Blocking Behavior Rules

The SDK implements deterministic blocking behavior to ensure events are not lost when the Journal is temporarily unavailable or under pressure:

1. **Block on Backpressure**: When backpressure is detected (via `get_backpressure_state()` or `BackpressureError` from `append()`), the SDK blocks (waits and retries) instead of failing fast. This applies to:
   - `JOURNAL_UNAVAILABLE`: Journal service is unavailable
   - `DISK_PRESSURE`: Journal is experiencing disk pressure
   - `BACKPRESSURE_ACTIVE`: Journal is under general pressure

2. **Blocking Timeout**: If backpressure persists beyond `max_block_time` (default: 300 seconds), the SDK raises `BackpressureError` to prevent indefinite blocking.

3. **Fail Fast on Permanent Errors**: Permanent errors (validation failures, authentication errors, 4xx client errors) fail fast without blocking or retrying. These indicate issues that must be fixed before proceeding.

4. **Retry on Transient Errors**: Transient errors (network failures, timeouts, 5xx server errors) are retried with exponential backoff, preserving the idempotency key across retries.

**Configuration:**
- `max_block_time`: Maximum time to block when backpressure is active (default: 300.0 seconds)
- `block_retry_interval`: Interval between backpressure state checks when blocking (default: 1.0 second)

---

## Language Bindings

Planned bindings:

- Go (reference implementation)
- Python
- Rust (future)

All bindings must preserve identical semantics.

### Contract Test Suite

A language-agnostic contract test suite is provided in `contract-tests/test-spec.json` that defines test scenarios for core SDK behaviors. All SDK bindings must pass these identical scenarios to ensure consistent behavior across implementations.

The contract tests cover:
- Basic append operations
- Idempotency key handling
- Backpressure behavior
- Error handling and retries

See `contract-tests/README.md` for details on running and extending the contract tests.

---

## Versioning & Compatibility

- Envelope versioned via `schema_version`
- SDK follows semver
- Backward compatibility guaranteed within major versions

---

## Design Philosophy

The Adapter SDK exists to make the **right thing the easy thing**.

If an adapter developer can accidentally:
- drop data,
- bypass durability,
- or publish directly to a broker,

then the SDK has failed.

Boring, strict, and predictable beats clever every time.

---

## Anti-Patterns

For detailed documentation on forbidden behaviors and what to avoid, see [Anti-Patterns](./anti-patterns.md). This includes:
- Broker publishing (forbidden)
- Silent drops (forbidden)
- Local database "history" (forbidden)
