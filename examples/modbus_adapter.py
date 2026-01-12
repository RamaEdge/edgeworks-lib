#!/usr/bin/env python3
"""Modbus polling adapter example.

This is a minimal "hello adapter" example demonstrating how to:
- Poll Modbus registers (simulated)
- Read holding registers
- Append events to the Journal with proper error handling
- Handle backpressure gracefully

Run with:
    python examples/modbus_adapter.py
"""

import sys
import time
from datetime import UTC, datetime
from pathlib import Path

# Add parent directory to path to import SDK
sys.path.insert(0, str(Path(__file__).parent.parent / "sdk-python"))

from edgeworks_sdk import (
    BackpressureError,
    BackpressureState,
    JournalError,
    TransientError,
    create_client,
    create_event,
    emit_health_event,
)


class SimulatedModbusClient:
    """Simulated Modbus client for demonstration purposes."""

    def __init__(self, device_id: str):
        self.device_id = device_id
        self.registers = {
            40001: 2500,  # Temperature in 0.1°C units
            40002: 1013,  # Pressure in hPa
            40003: 65,    # Humidity in %
        }
        self.sequence_number = 0

    def read_holding_registers(self, start_address: int, count: int) -> list[int]:
        """Simulate reading holding registers from Modbus device."""
        self.sequence_number += 1
        values = []
        for i in range(count):
            address = start_address + i
            if address in self.registers:
                # Simulate slight variation in values
                base_value = self.registers[address]
                if address == 40001:  # Temperature
                    self.registers[address] = base_value + 1
                elif address == 40002:  # Pressure
                    self.registers[address] = base_value + 2
                elif address == 40003:  # Humidity
                    self.registers[address] = base_value + 1
                values.append(self.registers[address])
            else:
                values.append(0)
        return values

    def get_sequence_number(self) -> int:
        """Get current sequence number for idempotency."""
        return self.sequence_number


def main():
    """Main adapter loop."""
    # Configuration
    edge_id = "edge-01"
    device_id = "modbus-plc-01"
    adapter_id = "modbus-adapter"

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
            interface="modbus",
            state="healthy",
        )
        print("✓ Health event emitted")
    except Exception as e:
        print(f"✗ Failed to emit health event: {e}")
        return 1

    # Initialize simulated Modbus client
    modbus_client = SimulatedModbusClient(device_id)

    # Poll registers and append telemetry events
    print("\nPolling Modbus registers and appending telemetry events...")
    registers_to_poll = [
        (40001, "Temperature"),
        (40002, "Pressure"),
        (40003, "Humidity"),
    ]

    for iteration in range(5):
        for register_address, register_name in registers_to_poll:
            try:
                # Check backpressure state before appending (optional proactive check)
                backpressure_state = client.get_backpressure_state()
                if backpressure_state != BackpressureState.OK:
                    print(
                        f"⚠ Backpressure detected: {backpressure_state}, "
                        "skipping this cycle"
                    )
                    time.sleep(2.0)
                    continue

                # Read from Modbus device
                values = modbus_client.read_holding_registers(register_address, 1)
                value = values[0]

                # Create event using convenience function
                event = create_event(
                    edge_id=edge_id,
                    device_id=device_id,
                    adapter_id=adapter_id,
                    interface="modbus",
                    event_type="telemetry",
                    payload={
                        "register": register_address,
                        "register_name": register_name,
                        "value": value,
                    },
                )

                # Generate idempotency key using sequence number
                sequence_number = modbus_client.get_sequence_number()
                idempotency_key = (
                    f"{adapter_id}:{device_id}:{register_address}:{sequence_number}"
                )

                # Append event to Journal
                result = client.append(event, idempotency_key=idempotency_key)
                print(
                    f"✓ [{iteration+1}] {register_name} (reg {register_address}) = {value} "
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

    print("✓ Modbus adapter example completed successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
