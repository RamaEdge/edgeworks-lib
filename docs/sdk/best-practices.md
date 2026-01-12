# Best Practices

This guide covers best practices for using the EdgeWorks Adapter SDK.

## Table of Contents

- [Always Use Idempotency Keys](#1-always-use-idempotency-keys)
- [Handle Errors Explicitly](#2-handle-errors-explicitly)
- [Use Context Managers for Resource Cleanup](#3-use-context-managers-for-resource-cleanup)
- [Configure Timeouts Appropriately](#4-configure-timeouts-appropriately)
- [Monitor Backpressure State](#5-monitor-backpressure-state)

---



## 1. Always Use Idempotency Keys

```python
# Good: Deterministic idempotency key
idempotency_key = f"{adapter_id}:{device_id}:{source_id}:{observed_ts}"
result = client.append(event, idempotency_key=idempotency_key)

# Bad: No idempotency key (risks duplicates on retry)
result = client.append(event)
```

## 2. Handle Errors Explicitly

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

## 3. Use Context Managers for Resource Cleanup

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

## 4. Configure Timeouts Appropriately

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

## 5. Monitor Backpressure State

```python
# Periodically check backpressure state
state = client.get_backpressure_state()
if state != BackpressureState.OK:
    logger.warning(f"Backpressure detected: {state}")
    adjust_ingest_rate(state)
```

---


---

## Related Documentation

- [Quick Start Guide](./usage.md#quick-start) - Get started with the SDK
- [Appending Events](./appending-events.md) - How to append events
- [Error Handling](./appending-events.md#error-handling) - Understanding SDK errors
- [Backpressure Handling](./backpressure.md) - Handling backpressure
- [Anti-Patterns](./anti-patterns.md) - Forbidden behaviors and what to avoid
- [Examples](./examples.md) - Code examples
