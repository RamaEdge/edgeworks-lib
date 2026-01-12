#!/usr/bin/env python3
"""Simple adapter example demonstrating EdgeWorks SDK usage.

This example shows how to:
- Create a client using convenience functions
- Create and append events
- Handle errors appropriately
- Emit health events

Run with:
    python examples/simple_adapter.py
"""

import sys
import time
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


def main():
    """Main adapter loop."""
    # Create client with defaults (reads from environment variables)
    # Set EDGEWORKS_JOURNAL_URL to point to your Journal service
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
            edge_id="edge-01",
            device_id="simple-adapter",
            adapter_id="simple-adapter",
            interface="http",
            state="healthy",
        )
        print("✓ Health event emitted")
    except Exception as e:
        print(f"✗ Failed to emit health event: {e}")
        return 1

    # Simulate collecting and appending telemetry events
    print("\nAppending telemetry events...")
    for i in range(3):
        try:
            # Create event using convenience function
            event = create_event(
                edge_id="edge-01",
                device_id="sensor-01",
                adapter_id="simple-adapter",
                interface="http",
                event_type="telemetry",
                payload={
                    "temperature": 20.0 + i * 0.5,
                    "humidity": 50.0 + i * 1.0,
                    "iteration": i + 1,
                },
            )

            # Append event to Journal
            result = client.append(event)
            print(f"✓ Event {i+1} appended at offset {result.offset}")

            # Small delay between events
            time.sleep(0.5)

        except BackpressureError as e:
            print(f"⚠ Backpressure detected: {e}")
            print("  Adapter should slow down or pause")
            # In a real adapter, you would implement backpressure handling
            break

        except TransientError as e:
            print(f"⚠ Transient error: {e}")
            print("  Adapter should retry with same idempotency key")
            # In a real adapter, you would implement retry logic
            break

        except JournalError as e:
            print(f"✗ Permanent error: {e}")
            print("  This indicates a configuration or validation issue")
            return 1

        except Exception as e:
            print(f"✗ Unexpected error: {e}")
            return 1

    print("\n✓ Example completed successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
