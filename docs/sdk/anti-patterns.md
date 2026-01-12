# Anti-Patterns

This document describes **forbidden behaviors** when using the EdgeWorks Adapter SDK. These patterns violate the SDK's design principles and can lead to data loss, durability violations, or architectural inconsistencies.

## Table of Contents

- [Broker Publishing](#1-broker-publishing)
- [Silent Drops](#2-silent-drops)
- [Local Database "History"](#3-local-database-history)

---

## 1. Broker Publishing

### ❌ Forbidden: Publishing to Message Brokers

**Do NOT** publish events directly to message brokers (MQTT, NATS, Kafka, etc.) from adapters using the SDK.

```python
# ❌ ANTI-PATTERN: Publishing to a broker
import paho.mqtt.client as mqtt

client = mqtt.Client()
client.connect("mqtt.broker.com", 1883)

# This bypasses the Event Journal and violates durability guarantees
client.publish("telemetry/temperature", json.dumps(event))
```

**Why this is forbidden:**
- Brokers introduce buffering, retries, and delivery semantics that conflict with the SDK's lossless, offline-first guarantees
- Events published to brokers are not durably persisted in the Event Journal
- This violates the SDK's strict directionality: adapters append to the Journal, they do not publish downstream
- Brokers can lose messages during network partitions or broker failures

### ✅ Correct: Append to Event Journal Only

The SDK's sole responsibility is to append events to the Event Journal. All events must flow through the Journal.

```python
# ✅ CORRECT: Append to Event Journal
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# All events go through the Journal
result = client.append(event, idempotency_key=key)
```

**SDK Safeguards:**
- The SDK does not provide broker client libraries or publish methods
- The SDK's transport interface only supports Journal communication
- See [Design Specification](./design.md#non-goals) for architectural constraints

**If you need broker functionality:**
- Implement it downstream from the Event Journal (e.g., in Stream Runtime)
- Do not implement it in your adapter code that uses the SDK

---

## 2. Silent Drops

### ❌ Forbidden: Silently Dropping Events

**Do NOT** silently drop events when append operations fail or when backpressure is active.

```python
# ❌ ANTI-PATTERN: Silent failure
try:
    result = client.append(event)
except Exception:
    pass  # Event is silently dropped!
    # This violates durability guarantees
```

```python
# ❌ ANTI-PATTERN: Dropping events during backpressure
try:
    result = client.append(event)
except BackpressureError:
    # Event is dropped instead of being handled
    logger.warning("Backpressure, dropping event")
    continue  # Event is lost!
```

**Why this is forbidden:**
- Silent drops violate the SDK's core guarantee: **no accepted event may be dropped, ever**
- Events represent real-world observations that cannot be recreated
- Dropping events during backpressure defeats the purpose of backpressure signals
- This makes data loss invisible and untraceable

### ✅ Correct: Explicit Error Handling

Always handle errors explicitly. The SDK raises exceptions for all failures—never ignore them.

```python
# ✅ CORRECT: Explicit error handling
try:
    result = client.append(event, idempotency_key=key)
except BackpressureError as e:
    # Handle backpressure explicitly
    logger.warning(f"Backpressure detected: {e}")
    # Slow down or pause operations
    adjust_ingest_rate()
    # Optionally emit a health event
    emit_health_event("backpressure_active")
    # Retry later or wait for backpressure to clear
except TransientError as e:
    # Network or temporary server error
    logger.warning(f"Transient error: {e}")
    # SDK already retried, but you may want to retry again later
    schedule_retry(event, key)
except JournalError as e:
    # Permanent error (validation, authentication)
    logger.error(f"Permanent error: {e}")
    # Fix the issue before retrying
    fix_event_or_config()
```

**SDK Safeguards:**
- The SDK **never** returns `None` or silently fails—all failures raise exceptions
- The `append()` method only returns `AppendResult` after durable acknowledgment from the Journal
- See [Appending Events](./appending-events.md#error-handling) for error handling guidance

**Backpressure Handling:**
- When backpressure is active, the SDK blocks (waits and retries) instead of failing
- If backpressure persists beyond `max_block_time`, the SDK raises `BackpressureError`
- Adapters must respond by slowing down, pausing, or emitting health events
- See [Backpressure Handling](./backpressure.md) for detailed guidance

---

## 3. Local Database "History"

### ❌ Forbidden: Maintaining Local Historical Databases

**Do NOT** maintain local databases or caches that store historical event data in adapters.

```python
# ❌ ANTI-PATTERN: Local SQLite database for "history"
import sqlite3

conn = sqlite3.connect("adapter_history.db")
conn.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY,
        timestamp TEXT,
        payload TEXT
    )
""")

# Store events locally "for history"
conn.execute(
    "INSERT INTO events (timestamp, payload) VALUES (?, ?)",
    (event["observed_ts"], json.dumps(event["payload"]))
)

# Also append to Journal (but why maintain local DB?)
client.append(event)
```

```python
# ❌ ANTI-PATTERN: In-memory cache for "recent events"
event_cache = []

def process_event(event):
    # Cache for "history"
    event_cache.append(event)
    # Keep only last 1000 events
    if len(event_cache) > 1000:
        event_cache.pop(0)
    
    client.append(event)
```

**Why this is forbidden:**
- The Event Journal is the single source of truth for event history
- Local databases create data duplication and consistency issues
- Local storage can be lost (disk failures, container restarts) while the Journal is durable
- This violates the SDK's design: adapters are stateless, the Journal is stateful
- Local databases add complexity without providing value (the Journal already provides history)

### ✅ Correct: Rely on Event Journal for History

The Event Journal is the authoritative, durable store for all events. Do not maintain local copies.

```python
# ✅ CORRECT: Append to Journal, rely on Journal for history
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Append event - Journal is the source of truth
result = client.append(event, idempotency_key=key)

# If you need to query history, use the Query API (not local storage)
# The Query API provides read-only access to journaled data
```

**SDK Safeguards:**
- The SDK does not provide local storage or caching mechanisms
- The SDK's transport interface only supports append operations (no local persistence)
- See [Design Specification](./design.md#non-goals) for architectural constraints

**If you need historical data:**
- Use the Query API to read from the Event Journal
- Do not maintain local databases or caches in adapters
- The Journal provides durable, queryable history

---

## Summary

| Anti-Pattern | Why Forbidden | SDK Safeguard |
|--------------|---------------|---------------|
| **Broker Publishing** | Violates durability guarantees, introduces buffering semantics | SDK has no broker client libraries |
| **Silent Drops** | Data loss, violates "no accepted event may be dropped" guarantee | SDK raises exceptions for all failures |
| **Local DB History** | Data duplication, violates single source of truth | SDK has no local storage mechanisms |

---

## Related Documentation

- [Design Specification](./design.md) - SDK architecture and design principles
- [Appending Events](./appending-events.md) - How to append events correctly
- [Error Handling](./appending-events.md#error-handling) - Explicit error handling patterns
- [Backpressure Handling](./backpressure.md) - Handling backpressure without dropping events
- [Best Practices](./best-practices.md) - Recommended patterns and practices
