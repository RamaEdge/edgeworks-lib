#!/usr/bin/env python3
"""OPC UA telemetry adapter example.

This is a minimal "hello adapter" example demonstrating how to:
- Connect to an OPC UA server (simulated)
- Read telemetry data
- Append events to the Journal with proper error handling
- Handle backpressure gracefully

Run with:
    python examples/opcua_adapter.py
"""

import sys
import time
from datetime import UTC, datetime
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


class SimulatedOPCUAClient:
    """Simulated OPC UA client for demonstration purposes."""

    def __init__(self, device_id: str):
        self.device_id = device_id
        self.node_values = {
            "ns=2;s=Temperature": {"value": 20.0, "quality": "Good"},
            "ns=2;s=Pressure": {"value": 1013.25, "quality": "Good"},
            "ns=2;s=Humidity": {"value": 50.0, "quality": "Good"},
        }

    def read_node(self, node_id: str) -> dict:
        """Simulate reading a node value from OPC UA server."""
        if node_id in self.node_values:
            value = self.node_values[node_id]
            # Simulate slight variation in values
            if "Temperature" in node_id:
                value["value"] += 0.1
            elif "Pressure" in node_id:
                value["value"] += 0.5
            elif "Humidity" in node_id:
                value["value"] += 0.2
            return {
                "value": value["value"],
                "quality": value["quality"],
                "timestamp": datetime.now(UTC),
            }
        raise ValueError(f"Node {node_id} not found")


def main():
    """Main adapter loop."""
    # Configuration
    edge_id = "edge-01"
    device_id = "opcua-device-01"
    adapter_id = "opcua-adapter"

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
            edge_id=edge_id,
            device_id=device_id,
            adapter_id=adapter_id,
            interface="opcua",
            state="healthy",
        )
        print("✓ Health event emitted")
    except Exception as e:
        print(f"✗ Failed to emit health event: {e}")
        return 1

    # Initialize simulated OPC UA client
    opcua_client = SimulatedOPCUAClient(device_id)

    # Poll nodes and append telemetry events
    print("\nPolling OPC UA nodes and appending telemetry events...")
    nodes_to_poll = ["ns=2;s=Temperature", "ns=2;s=Pressure", "ns=2;s=Humidity"]

    for iteration in range(5):
        for node_id in nodes_to_poll:
            try:
                # Read from OPC UA device
                node_data = opcua_client.read_node(node_id)

                # Create event using convenience function
                event = create_event(
                    edge_id=edge_id,
                    device_id=device_id,
                    adapter_id=adapter_id,
                    interface="opcua",
                    event_type="telemetry",
                    observed_ts=node_data["timestamp"].isoformat(),
                    payload={
                        "node_id": node_id,
                        "value": node_data["value"],
                        "quality": node_data["quality"],
                    },
                )

                # Generate idempotency key
                idempotency_key = (
                    f"{adapter_id}:{device_id}:{node_id}:{node_data['timestamp'].isoformat()}"
                )

                # Append event to Journal
                result = client.append(event, idempotency_key=idempotency_key)
                print(
                    f"✓ [{iteration+1}] {node_id} = {node_data['value']:.2f} "
                    f"(offset: {result.offset})"
                )

                # Small delay between events
                time.sleep(0.2)

            except BackpressureError as e:
                print(f"⚠ Backpressure detected: {e}")
                print("  Adapter should slow down or pause")
                # In a real adapter, you would implement backpressure handling
                # For example: wait and retry, or pause polling
                time.sleep(5.0)
                continue

            except TransientError as e:
                print(f"⚠ Transient error: {e}")
                print("  Adapter should retry with same idempotency key")
                # In a real adapter, you would implement retry logic
                time.sleep(1.0)
                continue

            except JournalError as e:
                print(f"✗ Permanent error: {e}")
                print("  This indicates a configuration or validation issue")
                return 1

            except Exception as e:
                print(f"✗ Unexpected error: {e}")
                return 1

        print()  # Blank line between iterations
        time.sleep(1.0)

    print("✓ OPC UA adapter example completed successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
