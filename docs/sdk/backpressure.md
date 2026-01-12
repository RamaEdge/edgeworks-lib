# Backpressure Handling

The SDK implements **blocking behavior** when backpressure is detected:

- **Blocks** (waits and retries) when backpressure is active
- **Fails fast** on permanent errors
- **Retries** transient errors with exponential backoff

## Table of Contents

- [Blocking Behavior](#blocking-behavior)
- [Checking Backpressure State](#checking-backpressure-state)
- [Handling BackpressureError](#handling-backpressureerror)
- [Throttle Helpers](#throttle-helpers)

---

## Blocking Behavior

When backpressure is detected (`JOURNAL_UNAVAILABLE`, `DISK_PRESSURE`, `BACKPRESSURE_ACTIVE`):

1. The SDK **blocks** (waits and retries) until:
   - Backpressure clears (state becomes `OK`), or
   - `max_block_time` is reached (raises `BackpressureError`)

2. This ensures events are **not dropped** when the Journal is temporarily unavailable

---

## Checking Backpressure State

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

---

## Handling BackpressureError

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

---

## Throttle Helpers

The SDK provides simple throttle helpers to make it easy for adapters to slow polling or pause subscriptions based on backpressure state.

### Slowing Polling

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

### Manual Throttle Delay

If you already have the backpressure state, use `get_throttle_delay()`:

```python
from edgeworks_sdk.backpressure import BackpressureState
from edgeworks_sdk.throttle import get_throttle_delay

state = client.get_backpressure_state()
delay = get_throttle_delay(state)
time.sleep(delay)
```

### Pausing Subscriptions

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

### Waiting for Journal to Become Ready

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

## Related Documentation

- [Appending Events](./appending-events.md) - How to append events
- [Health Events](./health.md) - Emitting health events on backpressure
- [Configuration](./configuration.md) - Configuring backpressure timeouts
