#!/usr/bin/env python3
"""HTTP ingest adapter example.

This is a minimal "hello adapter" example demonstrating how to:
- Accept HTTP POST requests with telemetry data
- Validate incoming data
- Append events to the Journal with proper error handling
- Handle backpressure gracefully
- Return appropriate HTTP responses

Run with:
    python examples/http_adapter.py
"""

import json
import sys
import uuid
from pathlib import Path

# Add parent directory to path to import SDK
sys.path.insert(0, str(Path(__file__).parent.parent / "sdk-python"))

from edgeworks_sdk import (
    BackpressureError,
    JournalError,
    TransientError,
    create_client,
    create_event,
    emit_health_event,
)

# Try to import Flask, but handle gracefully if not available
try:
    from flask import Flask, request
except ImportError:
    print("✗ Flask is required for the HTTP adapter example")
    print("  Install with: pip install flask")
    sys.exit(1)

app = Flask(__name__)

# Configuration
EDGE_ID = "edge-01"
ADAPTER_ID = "http-ingest-adapter"

# Global client (initialized in main)
client = None


@app.route("/healthz", methods=["GET"])
def healthz():
    """Health check endpoint for Kubernetes probes."""
    return {"status": "ok"}, 200


@app.route("/readyz", methods=["GET"])
def readyz():
    """Readiness check endpoint for Kubernetes probes."""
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
        # Parse request data
        if not request.is_json:
            return {"status": "error", "message": "Content-Type must be application/json"}, 400

        try:
            data = request.get_json()
        except Exception:
            return {"status": "error", "message": "Invalid JSON in request body"}, 400

        if not data:
            return {"status": "error", "message": "Empty request body"}, 400

        # Extract device_id and payload from request
        device_id = data.get("device_id")
        if not device_id:
            return {"status": "error", "message": "device_id is required"}, 400

        payload = data.get("payload")
        if not payload:
            return {"status": "error", "message": "payload is required"}, 400

        # Get or generate request ID for idempotency
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        # Create event using convenience function
        event = create_event(
            edge_id=EDGE_ID,
            device_id=device_id,
            adapter_id=ADAPTER_ID,
            interface="http",
            event_type="telemetry",
            payload=payload,
        )

        # Generate idempotency key
        idempotency_key = f"{ADAPTER_ID}:{device_id}:{request_id}"

        # Append event to Journal
        result = client.append(event, idempotency_key=idempotency_key)

        return {
            "status": "success",
            "offset": result.offset,
            "ingested_ts": result.ingested_ts,
        }, 200

    except BackpressureError as e:
        return {
            "status": "backpressure",
            "message": str(e),
        }, 503

    except TransientError as e:
        return {
            "status": "error",
            "message": f"Transient error: {str(e)}",
        }, 503

    except JournalError as e:
        return {
            "status": "error",
            "message": f"Invalid event: {str(e)}",
        }, 400

    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}",
        }, 500


def main():
    """Main adapter entry point."""
    global client

    # Create SDK client
    try:
        client = create_client()
        print("✓ SDK client created successfully")
    except Exception as e:
        print(f"✗ Failed to create client: {e}")
        print("  Hint: Set EDGEWORKS_JOURNAL_URL environment variable")
        return 1

    # Emit initial health event
    try:
        emit_health_event(
            client,
            edge_id=EDGE_ID,
            device_id="http-ingest",
            adapter_id=ADAPTER_ID,
            interface="http",
            state="healthy",
        )
        print("✓ Health event emitted")
    except Exception as e:
        print(f"✗ Failed to emit health event: {e}")
        return 1

    # Start HTTP server
    print("\n✓ HTTP ingest adapter started")
    print("  POST to http://localhost:8081/ingest with JSON body:")
    print('  {"device_id": "device-123", "payload": {"temperature": 23.5}}')
    print("\n  Health check: GET http://localhost:8081/healthz")
    print("  Readiness check: GET http://localhost:8081/readyz")
    print("\n  Press Ctrl+C to stop\n")

    try:
        app.run(host="0.0.0.0", port=8081, debug=False)
    except KeyboardInterrupt:
        print("\n✓ HTTP adapter stopped")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
