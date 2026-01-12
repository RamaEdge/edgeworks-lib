# Appending Events

This guide covers how to append events to the Event Journal and handle errors.

## Table of Contents

- [Basic Append](#basic-append)
- [Append with Idempotency Key](#append-with-idempotency-key)
- [AppendResult](#appendresult)
- [Error Handling](#error-handling)

---

## Basic Append

```python
result = client.append(event)
```

---

## Append with Idempotency Key

Always use idempotency keys for events that may be retried:

```python
idempotency_key = f"{adapter_id}:{device_id}:{source_id}:{observed_ts}"
result = client.append(event, idempotency_key=idempotency_key)
```

See [Idempotency Model](./idempotency.md) for detailed guidance on idempotency key format and usage.

---

## AppendResult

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
| `MisconfigError` | Configuration errors (missing/invalid certificates, invalid config) | No (fix configuration first) |
| `BackpressureError` | Journal unavailable or under pressure (after timeout) | No (handle explicitly) |
| `TransportError` | Other transport-level failures | Maybe (depends on context) |

### Handling Errors

```python
from edgeworks_sdk import (
    TransientError,
    JournalError,
    MisconfigError,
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
except MisconfigError as e:
    # Configuration error (missing certificates, invalid config)
    # Do NOT retry without fixing the configuration
    logger.error(f"Configuration error: {e}")
    # Fix the configuration (e.g., verify certificate paths, check env vars)
except BackpressureError as e:
    # Journal is unavailable or under pressure
    # Handle backpressure explicitly (slow down, pause, emit health event)
    logger.warning(f"Backpressure: {e}")
    # Implement backpressure handling (see [Backpressure Handling](./backpressure.md))
except TransportError as e:
    # Other transport errors
    logger.error(f"Transport error: {e}")
```

---

## Related Documentation

- [Quick Start Guide](./usage.md#quick-start) - Get started with the SDK
- [Configuration](./configuration.md) - SDK configuration options
- [Backpressure Handling](./backpressure.md) - Handling backpressure
- [Idempotency Model](./idempotency.md) - Idempotency key format and usage
