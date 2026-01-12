# How to Build an Adapter

This guide provides an opinionated, step-by-step approach to building adapters for EdgeWorks. Follow these patterns to ensure your adapter is correct, maintainable, and production-ready.

## Table of Contents

- [Overview](#overview)
- [Step-by-Step Guide](#step-by-step-guide)
- [Do's and Don'ts](#dos-and-donts)
- [Adapter Templates](#adapter-templates)
- [Common Patterns](#common-patterns)
- [Testing Your Adapter](#testing-your-adapter)
- [Deployment Checklist](#deployment-checklist)

---

## Overview

An **adapter** is a service that:
1. Connects to an external system (device, API, file, etc.)
2. Reads or receives data from that system
3. Appends events to the Event Journal using the EdgeWorks SDK

**Key Principles:**
- **Lossless**: Never drop accepted events
- **Observable**: Emit health events and handle errors explicitly
- **Resilient**: Handle backpressure and transient failures gracefully
- **Simple**: Focus on protocol logic, let the SDK handle durability

---

## Step-by-Step Guide

### Step 1: Initialize the SDK Client

**DO:**
```python
from edgeworks_sdk import create_client, create_event, emit_health_event

# Use convenience function with environment variables
client = create_client()
```

**DON'T:**
```python
# Don't create multiple clients unnecessarily
client1 = create_client()
client2 = create_client()  # Bad: creates duplicate connections
```

**Configuration:**
- Set `EDGEWORKS_JOURNAL_URL` environment variable (default: `http://localhost:8080`)
- For production, configure mTLS certificates (see [Configuration Guide](./configuration.md))

---

### Step 2: Emit Initial Health Event

**DO:**
```python
# Emit health event on startup
emit_health_event(
    client,
    edge_id="edge-01",
    device_id="my-device",
    adapter_id="my-adapter",
    interface="opcua",  # or "modbus", "http", "file", etc.
    status="healthy",
)
```

**DON'T:**
```python
# Don't skip health events
# Don't use non-standard status values
status="working"  # Bad: use "healthy", "degraded", "paused", or "error"
```

**Why:** Health events enable observability and help diagnose issues in production.

---

### Step 3: Implement Your Protocol Logic

**DO:**
```python
# Polling adapter pattern
while True:
    # Read from device/API
    data = read_from_device()
    
    # Create event
    event = create_event(
        edge_id="edge-01",
        device_id="device-123",
        adapter_id="my-adapter",
        interface="opcua",
        event_type="telemetry",
        payload=data,
    )
    
    # Generate deterministic idempotency key
    idempotency_key = f"{adapter_id}:{device_id}:{data['source_id']}:{data['timestamp']}"
    
    # Append to Journal
    result = client.append(event, idempotency_key=idempotency_key)
    
    # Throttle based on backpressure
    delay = throttle_polling(client)
    time.sleep(delay)
```

**DON'T:**
```python
# Don't append without idempotency keys
result = client.append(event)  # Bad: risks duplicates on retry

# Don't ignore backpressure
result = client.append(event)
time.sleep(1.0)  # Bad: fixed delay ignores backpressure

# Don't drop events silently
try:
    result = client.append(event)
except Exception:
    pass  # Bad: silently drops events
```

---

### Step 4: Handle Errors Explicitly

**DO:**
```python
from edgeworks_sdk import (
    BackpressureError,
    JournalError,
    TransientError,
    MisconfigError,
)

try:
    result = client.append(event, idempotency_key=key)
except BackpressureError as e:
    # Journal is unavailable or under pressure
    logger.warning(f"Backpressure: {e}")
    emit_health_event(
        client,
        edge_id="edge-01",
        device_id="adapter-health",
        adapter_id="my-adapter",
        interface="opcua",
        status="degraded",
        reason="journal_unavailable",
    )
    # Slow down or pause operations
    time.sleep(10.0)
except TransientError as e:
    # Network issue - SDK already retried, but you may want to retry again
    logger.warning(f"Transient error: {e}")
    # Retry with same idempotency key
    time.sleep(1.0)
    continue
except JournalError as e:
    # Invalid event - fix the issue before retrying
    logger.error(f"Invalid event: {e}")
    # Don't retry - fix the event structure
    break
except MisconfigError as e:
    # Configuration error - fix configuration
    logger.error(f"Configuration error: {e}")
    sys.exit(1)
```

**DON'T:**
```python
# Don't catch-all exceptions
try:
    result = client.append(event)
except Exception as e:
    logger.error(f"Error: {e}")  # Bad: doesn't handle different error types appropriately
    continue

# Don't retry permanent errors
except JournalError as e:
    result = client.append(event)  # Bad: will fail again
```

---

### Step 5: Handle Backpressure

**DO:**
```python
from edgeworks_sdk import throttle_polling, should_pause, wait_for_ready

# Option 1: Automatic throttling in polling loops
while True:
    data = read_from_device()
    event = create_event(...)
    result = client.append(event, idempotency_key=key)
    
    # Automatically throttle based on backpressure state
    delay = throttle_polling(client)
    time.sleep(delay)

# Option 2: Pause subscriptions when Journal is unavailable
state = client.get_backpressure_state()
if should_pause(state):
    pause_subscriptions()
    wait_for_ready(client, timeout=60.0)
    resume_subscriptions()
```

**DON'T:**
```python
# Don't ignore backpressure
while True:
    result = client.append(event)
    time.sleep(1.0)  # Bad: fixed delay doesn't respond to backpressure

# Don't drop events when backpressure is active
except BackpressureError:
    pass  # Bad: silently drops events
```

---

### Step 6: Emit Periodic Health Events

**DO:**
```python
import time
import threading

def health_reporter():
    """Emit health events every 60 seconds."""
    while True:
        emit_health_event(
            client,
            edge_id="edge-01",
            device_id="adapter-health",
            adapter_id="my-adapter",
            interface="opcua",
            status="healthy",
            details={
                "uptime_seconds": int(time.time() - start_time),
                "connected_devices": get_connected_device_count(),
            },
        )
        time.sleep(60.0)

# Start health reporter in background thread
health_thread = threading.Thread(target=health_reporter, daemon=True)
health_thread.start()
```

**DON'T:**
```python
# Don't emit health events too frequently
time.sleep(1.0)  # Bad: emits health events every second

# Don't forget to update health status on errors
# Bad: health status becomes stale
```

---

### Step 7: Add HTTP Probes (Optional)

**DO:**
```python
from edgeworks_sdk import ProbesServer
import signal

# Create probes server
probes = ProbesServer(client=client, port=8080)
probes.start()

# Handle shutdown gracefully
def shutdown_handler(signum, frame):
    probes.stop()
    transport.close()
    sys.exit(0)

signal.signal(signal.SIGINT, shutdown_handler)
signal.signal(signal.SIGTERM, shutdown_handler)
```

**DON'T:**
```python
# Don't forget to stop probes on shutdown
# Bad: leaves port open

# Don't use custom ports without documenting them
probes = ProbesServer(client=client, port=9999)  # Bad: non-standard port
```

---

## Do's and Don'ts

### ✅ Do's

1. **Always use idempotency keys**
   ```python
   idempotency_key = f"{adapter_id}:{device_id}:{source_id}:{observed_ts}"
   result = client.append(event, idempotency_key=idempotency_key)
   ```

2. **Handle all error types explicitly**
   - `BackpressureError`: Slow down or pause
   - `TransientError`: Retry with same idempotency key
   - `JournalError`: Fix the issue before retrying
   - `MisconfigError`: Fix configuration

3. **Emit health events**
   - On startup
   - On errors (degraded/error status)
   - Periodically (every 60 seconds)

4. **Use throttle helpers**
   - `throttle_polling()` for polling loops
   - `should_pause()` to check if operations should pause
   - `wait_for_ready()` to wait for Journal to become available

5. **Generate deterministic idempotency keys**
   - Include adapter_id, device_id, source_id, and timestamp
   - Same event should generate same key

6. **Use structured logging**
   - Include correlation IDs
   - Log at appropriate levels (ERROR, WARNING, INFO)

7. **Handle shutdown gracefully**
   - Stop probes server
   - Close transport connections
   - Flush pending events if possible

### ❌ Don'ts

1. **Don't drop events silently**
   ```python
   # Bad
   try:
       result = client.append(event)
   except Exception:
       pass
   ```

2. **Don't append without idempotency keys**
   ```python
   # Bad
   result = client.append(event)  # Risks duplicates on retry
   ```

3. **Don't ignore backpressure**
   ```python
   # Bad
   while True:
       result = client.append(event)
       time.sleep(1.0)  # Fixed delay ignores backpressure
   ```

4. **Don't retry permanent errors**
   ```python
   # Bad
   except JournalError:
       result = client.append(event)  # Will fail again
   ```

5. **Don't create multiple SDK clients unnecessarily**
   ```python
   # Bad
   client1 = create_client()
   client2 = create_client()  # Creates duplicate connections
   ```

6. **Don't use non-standard health status values**
   ```python
   # Bad
   status="working"  # Use "healthy", "degraded", "paused", or "error"
   ```

7. **Don't forget to emit health events**
   - On startup
   - On errors
   - Periodically

8. **Don't hardcode configuration**
   ```python
   # Bad
   url = "http://journal:8080"  # Use environment variables
   ```

---

## Adapter Templates

### Template 1: Polling Adapter

```python
#!/usr/bin/env python3
"""Polling adapter template.

This template shows how to build a polling adapter that reads from a device
and appends events to the Event Journal.
"""

import sys
import time
import logging
from pathlib import Path

# Add SDK to path
sys.path.insert(0, str(Path(__file__).parent.parent / "sdk-python"))

from edgeworks_sdk import (
    create_client,
    create_event,
    emit_health_event,
    BackpressureError,
    JournalError,
    TransientError,
    throttle_polling,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Configuration
EDGE_ID = "edge-01"
DEVICE_ID = "my-device"
ADAPTER_ID = "my-adapter"
INTERFACE = "opcua"  # or "modbus", "http", "file", etc.


def read_from_device():
    """Read data from device. Implement your protocol logic here."""
    # TODO: Implement device reading logic
    return {
        "source_id": "sensor-01",
        "timestamp": "2026-01-08T10:15:30.123Z",
        "temperature": 23.5,
        "humidity": 50.0,
    }


def main():
    """Main adapter loop."""
    # Initialize SDK client
    try:
        client = create_client()
        logger.info("SDK client created successfully")
    except Exception as e:
        logger.error(f"Failed to create client: {e}")
        return 1

    # Emit initial health event
    try:
        emit_health_event(
            client,
            edge_id=EDGE_ID,
            device_id=DEVICE_ID,
            adapter_id=ADAPTER_ID,
            interface=INTERFACE,
            status="healthy",
        )
        logger.info("Initial health event emitted")
    except Exception as e:
        logger.error(f"Failed to emit health event: {e}")
        return 1

    # Main polling loop
    logger.info("Starting polling loop...")
    while True:
        try:
            # Read from device
            data = read_from_device()

            # Create event
            event = create_event(
                edge_id=EDGE_ID,
                device_id=DEVICE_ID,
                adapter_id=ADAPTER_ID,
                interface=INTERFACE,
                event_type="telemetry",
                observed_ts=data["timestamp"],
                payload={
                    "source_id": data["source_id"],
                    "temperature": data["temperature"],
                    "humidity": data["humidity"],
                },
            )

            # Generate idempotency key
            idempotency_key = f"{ADAPTER_ID}:{DEVICE_ID}:{data['source_id']}:{data['timestamp']}"

            # Append to Journal
            result = client.append(event, idempotency_key=idempotency_key)
            logger.info(f"Event appended at offset {result.offset}")

            # Throttle based on backpressure
            delay = throttle_polling(client)
            time.sleep(delay)

        except BackpressureError as e:
            logger.warning(f"Backpressure detected: {e}")
            emit_health_event(
                client,
                edge_id=EDGE_ID,
                device_id="adapter-health",
                adapter_id=ADAPTER_ID,
                interface=INTERFACE,
                status="degraded",
                reason="journal_unavailable",
            )
            time.sleep(10.0)
            continue

        except TransientError as e:
            logger.warning(f"Transient error: {e}")
            time.sleep(1.0)
            continue

        except JournalError as e:
            logger.error(f"Invalid event: {e}")
            return 1

        except KeyboardInterrupt:
            logger.info("Shutting down...")
            break

        except Exception as e:
            logger.error(f"Unexpected error: {e}", exc_info=True)
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### Template 2: HTTP Ingest Adapter

```python
#!/usr/bin/env python3
"""HTTP ingest adapter template.

This template shows how to build an HTTP adapter that accepts POST requests
and appends events to the Event Journal.
"""

import sys
import uuid
import logging
from pathlib import Path

# Add SDK to path
sys.path.insert(0, str(Path(__file__).parent.parent / "sdk-python"))

from edgeworks_sdk import (
    create_client,
    create_event,
    emit_health_event,
    BackpressureError,
    JournalError,
    TransientError,
    ProbesServer,
)

# Try to import Flask
try:
    from flask import Flask, request
except ImportError:
    print("✗ Flask is required for HTTP adapter")
    print("  Install with: pip install flask")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Configuration
EDGE_ID = "edge-01"
ADAPTER_ID = "http-ingest-adapter"
INTERFACE = "http"

app = Flask(__name__)
client = None


@app.route("/healthz", methods=["GET"])
def healthz():
    """Health check endpoint."""
    return {"status": "ok"}, 200


@app.route("/readyz", methods=["GET"])
def readyz():
    """Readiness check endpoint."""
    if client is None:
        return {"status": "not ready"}, 503
    return {"status": "ready"}, 200


@app.route("/ingest", methods=["POST"])
def ingest():
    """Ingest telemetry data via HTTP POST."""
    global client

    if client is None:
        return {"status": "error", "message": "Adapter not initialized"}, 500

    try:
        # Parse request
        if not request.is_json:
            return {"status": "error", "message": "Content-Type must be application/json"}, 400

        data = request.get_json()
        if not data:
            return {"status": "error", "message": "Empty request body"}, 400

        # Extract device_id and payload
        device_id = data.get("device_id")
        if not device_id:
            return {"status": "error", "message": "device_id is required"}, 400

        payload = data.get("payload")
        if not payload:
            return {"status": "error", "message": "payload is required"}, 400

        # Get or generate request ID for idempotency
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        # Create event
        event = create_event(
            edge_id=EDGE_ID,
            device_id=device_id,
            adapter_id=ADAPTER_ID,
            interface=INTERFACE,
            event_type="telemetry",
            payload=payload,
        )

        # Generate idempotency key
        idempotency_key = f"{ADAPTER_ID}:{device_id}:{request_id}"

        # Append to Journal
        result = client.append(event, idempotency_key=idempotency_key)

        return {
            "status": "success",
            "offset": result.offset,
            "ingested_ts": result.ingested_ts,
        }, 200

    except BackpressureError as e:
        return {"status": "backpressure", "message": str(e)}, 503

    except TransientError as e:
        return {"status": "error", "message": f"Transient error: {str(e)}"}, 503

    except JournalError as e:
        return {"status": "error", "message": f"Invalid event: {str(e)}"}, 400

    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return {"status": "error", "message": f"Unexpected error: {str(e)}"}, 500


def main():
    """Main adapter entry point."""
    global client

    # Initialize SDK client
    try:
        client = create_client()
        logger.info("SDK client created successfully")
    except Exception as e:
        logger.error(f"Failed to create client: {e}")
        return 1

    # Emit initial health event
    try:
        emit_health_event(
            client,
            edge_id=EDGE_ID,
            device_id="http-ingest",
            adapter_id=ADAPTER_ID,
            interface=INTERFACE,
            status="healthy",
        )
        logger.info("Initial health event emitted")
    except Exception as e:
        logger.error(f"Failed to emit health event: {e}")
        return 1

    # Start probes server (optional)
    probes = ProbesServer(client=client, port=8080)
    probes.start()
    logger.info("Probes server started on port 8080")

    # Start HTTP server
    logger.info("HTTP ingest adapter started")
    logger.info("POST to http://localhost:8081/ingest with JSON body")
    try:
        app.run(host="0.0.0.0", port=8081, debug=False)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        probes.stop()
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### Template 3: Subscription-Based Adapter

```python
#!/usr/bin/env python3
"""Subscription-based adapter template.

This template shows how to build an adapter that subscribes to events
from a device (e.g., OPC UA subscriptions, MQTT subscriptions) and appends
events to the Event Journal.
"""

import sys
import time
import logging
import threading
from pathlib import Path

# Add SDK to path
sys.path.insert(0, str(Path(__file__).parent.parent / "sdk-python"))

from edgeworks_sdk import (
    create_client,
    create_event,
    emit_health_event,
    BackpressureError,
    JournalError,
    TransientError,
    should_pause,
    wait_for_ready,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Configuration
EDGE_ID = "edge-01"
DEVICE_ID = "my-device"
ADAPTER_ID = "my-adapter"
INTERFACE = "opcua"

# Global state
subscription_active = False
client = None


def on_device_event(data):
    """Callback for device events. Implement your protocol logic here."""
    global client, subscription_active

    if not subscription_active:
        return

    try:
        # Create event
        event = create_event(
            edge_id=EDGE_ID,
            device_id=DEVICE_ID,
            adapter_id=ADAPTER_ID,
            interface=INTERFACE,
            event_type="telemetry",
            observed_ts=data["timestamp"],
            payload=data,
        )

        # Generate idempotency key
        idempotency_key = f"{ADAPTER_ID}:{DEVICE_ID}:{data['source_id']}:{data['timestamp']}"

        # Append to Journal
        result = client.append(event, idempotency_key=idempotency_key)
        logger.info(f"Event appended at offset {result.offset}")

    except BackpressureError as e:
        logger.warning(f"Backpressure detected: {e}")
        emit_health_event(
            client,
            edge_id=EDGE_ID,
            device_id="adapter-health",
            adapter_id=ADAPTER_ID,
            interface=INTERFACE,
            status="degraded",
            reason="journal_unavailable",
        )
        # Pause subscription
        pause_subscription()
        # Wait for Journal to become ready
        if wait_for_ready(client, timeout=60.0):
            resume_subscription()
        else:
            logger.error("Journal not ready after 60 seconds")

    except TransientError as e:
        logger.warning(f"Transient error: {e}")
        # Retry with same idempotency key
        time.sleep(1.0)
        on_device_event(data)  # Retry

    except JournalError as e:
        logger.error(f"Invalid event: {e}")
        # Don't retry - fix the event structure

    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)


def pause_subscription():
    """Pause device subscription."""
    global subscription_active
    subscription_active = False
    logger.info("Subscription paused")


def resume_subscription():
    """Resume device subscription."""
    global subscription_active
    subscription_active = True
    logger.info("Subscription resumed")


def start_device_subscription():
    """Start device subscription. Implement your protocol logic here."""
    # TODO: Implement device subscription logic
    # Example: OPC UA subscription, MQTT subscription, etc.
    # Call on_device_event(data) when events are received
    pass


def health_reporter():
    """Emit health events periodically."""
    global client
    start_time = time.time()

    while True:
        try:
            emit_health_event(
                client,
                edge_id=EDGE_ID,
                device_id="adapter-health",
                adapter_id=ADAPTER_ID,
                interface=INTERFACE,
                status="healthy",
                details={
                    "uptime_seconds": int(time.time() - start_time),
                    "subscription_active": subscription_active,
                },
            )
            time.sleep(60.0)
        except Exception as e:
            logger.error(f"Failed to emit health event: {e}")
            time.sleep(60.0)


def main():
    """Main adapter entry point."""
    global client

    # Initialize SDK client
    try:
        client = create_client()
        logger.info("SDK client created successfully")
    except Exception as e:
        logger.error(f"Failed to create client: {e}")
        return 1

    # Emit initial health event
    try:
        emit_health_event(
            client,
            edge_id=EDGE_ID,
            device_id=DEVICE_ID,
            adapter_id=ADAPTER_ID,
            interface=INTERFACE,
            status="healthy",
        )
        logger.info("Initial health event emitted")
    except Exception as e:
        logger.error(f"Failed to emit health event: {e}")
        return 1

    # Start health reporter
    health_thread = threading.Thread(target=health_reporter, daemon=True)
    health_thread.start()

    # Start device subscription
    resume_subscription()
    start_device_subscription()

    # Keep running
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        pause_subscription()
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
```

---

## Common Patterns

### Pattern 1: Retry with Idempotency

```python
def append_with_retry(client, event, idempotency_key, max_retries=3):
    """Append event with retry logic."""
    for attempt in range(max_retries):
        try:
            result = client.append(event, idempotency_key=idempotency_key)
            return result
        except TransientError as e:
            if attempt == max_retries - 1:
                raise
            logger.warning(f"Transient error (attempt {attempt + 1}/{max_retries}): {e}")
            time.sleep(2 ** attempt)  # Exponential backoff
    raise Exception("Max retries exceeded")
```

### Pattern 2: Batch Processing

```python
def process_batch(client, events):
    """Process a batch of events."""
    results = []
    for event in events:
        try:
            # Generate deterministic idempotency key
            idempotency_key = f"{event['adapter_id']}:{event['device_id']}:{event['payload']['source_id']}:{event['observed_ts']}"
            result = client.append(event, idempotency_key=idempotency_key)
            results.append(result)
        except BackpressureError:
            # Slow down on backpressure
            time.sleep(5.0)
            break
        except Exception as e:
            logger.error(f"Failed to append event: {e}")
            # Continue with next event
    return results
```

### Pattern 3: Graceful Shutdown

```python
import signal
import sys

shutdown_requested = False

def shutdown_handler(signum, frame):
    """Handle shutdown signals."""
    global shutdown_requested
    logger.info("Shutdown requested...")
    shutdown_requested = True

signal.signal(signal.SIGINT, shutdown_handler)
signal.signal(signal.SIGTERM, shutdown_handler)

# Main loop
while not shutdown_requested:
    # ... adapter logic ...
    pass

# Cleanup
logger.info("Shutting down gracefully...")
```

---

## Testing Your Adapter

### Unit Tests

Test your adapter logic independently of the SDK:

```python
import pytest
from unittest.mock import Mock, patch

def test_read_from_device():
    """Test device reading logic."""
    data = read_from_device()
    assert "temperature" in data
    assert "humidity" in data

def test_idempotency_key_generation():
    """Test idempotency key generation."""
    adapter_id = "my-adapter"
    device_id = "my-device"
    data = {"source_id": "sensor-01", "timestamp": "2026-01-08T10:15:30.123Z"}
    key = f"{adapter_id}:{device_id}:{data['source_id']}:{data['timestamp']}"
    assert key.startswith("my-adapter:my-device:")
```

### Integration Tests

Test your adapter with a mock Journal:

```python
import pytest
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

@pytest.fixture
def mock_journal():
    """Mock Journal server for testing."""
    # Use a test Journal instance or mock
    pass

def test_adapter_appends_events(mock_journal):
    """Test that adapter appends events correctly."""
    client = JournalClient(transport=HTTPTransport(url=mock_journal.url))
    # Test adapter logic
    pass
```

### Manual Testing

1. **Start a local Journal** (if available)
2. **Run your adapter** with test data
3. **Verify events** are appended correctly
4. **Test error handling** by stopping the Journal
5. **Test backpressure** by slowing down the Journal

---

## Deployment Checklist

Before deploying your adapter to production:

- [ ] **Configuration**
  - [ ] Environment variables are documented
  - [ ] mTLS certificates are configured (if required)
  - [ ] Timeouts are appropriate for your use case

- [ ] **Error Handling**
  - [ ] All error types are handled explicitly
  - [ ] Health events are emitted on errors
  - [ ] No silent failures

- [ ] **Idempotency**
  - [ ] All appends use idempotency keys
  - [ ] Idempotency keys are deterministic
  - [ ] Same event generates same key

- [ ] **Backpressure**
  - [ ] Backpressure is handled (throttle or pause)
  - [ ] Health events are emitted on backpressure
  - [ ] Operations slow down or pause appropriately

- [ ] **Observability**
  - [ ] Health events are emitted on startup
  - [ ] Health events are emitted periodically
  - [ ] Structured logging is used
  - [ ] HTTP probes are configured (if needed)

- [ ] **Testing**
  - [ ] Unit tests cover adapter logic
  - [ ] Integration tests cover SDK integration
  - [ ] Manual testing is completed

- [ ] **Documentation**
  - [ ] README explains how to run the adapter
  - [ ] Configuration is documented
  - [ ] Error handling is documented

---

## Related Documentation

- [Quick Start Guide](./usage.md) - Get started with the SDK
- [Design Specification](./design.md) - SDK architecture and principles
- [Best Practices](./best-practices.md) - Recommended patterns
- [Code Examples](./examples.md) - Complete adapter examples
- [Configuration Guide](./configuration.md) - SDK configuration options
- [Appending Events](./appending-events.md) - How to append events
- [Backpressure Handling](./backpressure.md) - Handling backpressure
- [Health Events](./health.md) - Emitting health events

---

## Getting Help

If you encounter issues:

1. **Check the documentation** - Most common questions are answered in the guides above
2. **Review examples** - See `examples/` directory for working adapters
3. **Check error messages** - SDK errors include helpful context
4. **Enable debug logging** - Set log level to DEBUG for more details
