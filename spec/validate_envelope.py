#!/usr/bin/env python3
"""
Validation script for the Event Envelope schema.

This script validates sample events against the envelope.json schema
to ensure the schema is correct and can validate real-world events.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema library is required.")
    print("Install with: pip install jsonschema")
    sys.exit(1)


def load_schema(schema_path: Path) -> Dict[str, Any]:
    """Load and parse the JSON schema."""
    with open(schema_path, "r") as f:
        return json.load(f)


def validate_event(schema: Dict[str, Any], event: Dict[str, Any]) -> bool:
    """Validate an event against the schema."""
    try:
        jsonschema.validate(instance=event, schema=schema)
        return True
    except jsonschema.ValidationError as e:
        print(f"  ❌ Validation failed: {e.message}")
        if e.path:
            print(f"     Path: {'/'.join(str(p) for p in e.path)}")
        return False
    except jsonschema.SchemaError as e:
        print(f"  ❌ Schema error: {e.message}")
        return False


def test_valid_events(schema: Dict[str, Any]) -> bool:
    """Test valid event examples."""
    print("\n📋 Testing valid event examples...")
    
    valid_events = [
        {
            "edge_id": "edge-01",
            "device_id": "sensor-temp-01",
            "adapter_id": "opcua-adapter",
            "interface": "opcua",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {
                "temperature": 23.5,
                "humidity": 65.2,
                "unit": "celsius"
            }
        },
        {
            "edge_id": "edge-01",
            "device_id": "adapter-health",
            "adapter_id": "opcua-adapter",
            "interface": "opcua",
            "event_type": "health",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {
                "status": "healthy",
                "uptime_seconds": 3600,
                "connected_devices": 5
            },
            "trace": {
                "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
                "span_id": "00f067aa0ba902b7",
                "trace_flags": "01"
            }
        },
        {
            "edge_id": "edge-west-1",
            "device_id": "plc-line-2",
            "adapter_id": "modbus-adapter-1",
            "interface": "modbus",
            "event_type": "alarm",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123+00:00",
            "payload": {
                "severity": "high",
                "message": "Temperature threshold exceeded",
                "threshold": 80.0,
                "current_value": 85.5
            }
        },
        {
            "edge_id": "factory-floor-3",
            "device_id": "sensor-001",
            "adapter_id": "http-ingest",
            "interface": "http",
            "event_type": "event",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {
                "action": "button_pressed",
                "location": "control_panel_a"
            }
        }
    ]
    
    all_passed = True
    for i, event in enumerate(valid_events, 1):
        print(f"\n  Test {i}: {event['event_type']} event from {event['adapter_id']}")
        if validate_event(schema, event):
            print(f"  ✅ Valid")
        else:
            all_passed = False
    
    return all_passed


def test_invalid_events(schema: Dict[str, Any]) -> bool:
    """Test invalid event examples to ensure schema rejects them."""
    print("\n📋 Testing invalid event examples (should fail)...")
    
    invalid_events = [
        {
            "name": "Missing required field (edge_id)",
            "event": {
                "device_id": "sensor-01",
                "adapter_id": "opcua-adapter",
                "interface": "opcua",
                "event_type": "telemetry",
                "schema_version": "1.0",
                "observed_ts": "2026-01-08T10:15:30.123Z",
                "payload": {}
            }
        },
        {
            "name": "Invalid event_type",
            "event": {
                "edge_id": "edge-01",
                "device_id": "sensor-01",
                "adapter_id": "opcua-adapter",
                "interface": "opcua",
                "event_type": "invalid_type",
                "schema_version": "1.0",
                "observed_ts": "2026-01-08T10:15:30.123Z",
                "payload": {}
            }
        },
        {
            "name": "Invalid schema_version format",
            "event": {
                "edge_id": "edge-01",
                "device_id": "sensor-01",
                "adapter_id": "opcua-adapter",
                "interface": "opcua",
                "event_type": "telemetry",
                "schema_version": "1.0.0",
                "observed_ts": "2026-01-08T10:15:30.123Z",
                "payload": {}
            }
        },
        {
            "name": "Invalid trace_id format (not 32 hex chars)",
            "event": {
                "edge_id": "edge-01",
                "device_id": "sensor-01",
                "adapter_id": "opcua-adapter",
                "interface": "opcua",
                "event_type": "telemetry",
                "schema_version": "1.0",
                "observed_ts": "2026-01-08T10:15:30.123Z",
                "payload": {},
                "trace": {
                    "trace_id": "invalid",
                    "span_id": "00f067aa0ba902b7",
                    "trace_flags": "01"
                }
            }
        },
        {
            "name": "Empty edge_id (violates minLength)",
            "event": {
                "edge_id": "",
                "device_id": "sensor-01",
                "adapter_id": "opcua-adapter",
                "interface": "opcua",
                "event_type": "telemetry",
                "schema_version": "1.0",
                "observed_ts": "2026-01-08T10:15:30.123Z",
                "payload": {}
            }
        }
    ]
    
    all_passed = True
    for i, test_case in enumerate(invalid_events, 1):
        print(f"\n  Test {i}: {test_case['name']}")
        is_valid = validate_event(schema, test_case['event'])
        if not is_valid:
            print(f"  ✅ Correctly rejected")
        else:
            print(f"  ❌ Should have been rejected but passed validation")
            all_passed = False
    
    return all_passed


def main():
    """Main validation function."""
    script_dir = Path(__file__).parent
    schema_path = script_dir / "envelope.json"
    
    if not schema_path.exists():
        print(f"ERROR: Schema file not found: {schema_path}")
        sys.exit(1)
    
    print(f"Loading schema from {schema_path}...")
    try:
        schema = load_schema(schema_path)
        print("✅ Schema loaded successfully")
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in schema file: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Failed to load schema: {e}")
        sys.exit(1)
    
    # Validate the schema itself
    print("\n🔍 Validating schema structure...")
    try:
        jsonschema.Draft7Validator.check_schema(schema)
        print("✅ Schema is valid JSON Schema Draft 7")
    except jsonschema.SchemaError as e:
        print(f"❌ Schema validation failed: {e.message}")
        sys.exit(1)
    
    # Test valid events
    valid_passed = test_valid_events(schema)
    
    # Test invalid events
    invalid_passed = test_invalid_events(schema)
    
    # Summary
    print("\n" + "=" * 60)
    if valid_passed and invalid_passed:
        print("✅ All validation tests passed!")
        print("\nThe envelope schema is finalized and ready for use.")
        return 0
    else:
        print("❌ Some validation tests failed.")
        print("\nPlease review the schema and fix the issues above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
