# EdgeWorks Adapter SDK - Specifications

This directory contains the contract specifications for the EdgeWorks Adapter SDK.

## Files

- `envelope.json` - JSON Schema (v1.0) for the event envelope structure
- `append_result.json` - JSON Schema (v1.0) for the append result response structure
- `validate_envelope.py` - Validation script to test events against the schema
- `contracts.md` - API contracts and behavioral specifications (TODO)

## Event Envelope

The event envelope is the standard structure for all events appended to the Event Journal. The schema is defined in `envelope.json` using JSON Schema Draft 7.

### Schema Version

The envelope schema is versioned using the `schema_version` field within each event. The schema file itself is version 1.0 and follows semantic versioning (MAJOR.MINOR).

### Required Fields

All events must include the following fields:

- **edge_id** (string, 1-255 chars): Identifier for the edge node where the event was observed
- **device_id** (string, 1-255 chars): Identifier for the device or data source that produced the event
- **adapter_id** (string, 1-255 chars): Identifier for the adapter instance that collected and appended the event
- **interface** (string, 1-100 chars): Interface type indicating the protocol used (e.g., 'opcua', 'modbus', 'http', 'file')
- **event_type** (enum): Type of event - one of: `telemetry`, `health`, `alarm`, `event`
- **schema_version** (string, pattern `^\d+\.\d+$`): Version of this envelope schema (e.g., '1.0')
- **observed_ts** (string, ISO 8601 date-time): ISO 8601 timestamp when the event was observed at the source
- **payload** (object): Event-specific payload data (structure defined by adapter/interface)

### Optional Fields

- **trace** (object): W3C Trace Context for distributed tracing
  - **trace_id** (string, 32 hex chars): 128-bit trace identifier
  - **span_id** (string, 16 hex chars): 64-bit span identifier
  - **trace_flags** (string, 2 hex chars): Trace flags (bit 0 = sampled)

### Field Constraints

- All string identifiers have minimum length requirements to prevent empty values
- `schema_version` must match pattern `^\d+\.\d+$` (e.g., "1.0", "1.1")
- `observed_ts` must be a valid ISO 8601 date-time with timezone
- `trace` fields follow W3C Trace Context specification format

### Validation

To validate events against the schema, use the provided validation script:

```bash
# Install jsonschema if needed
pip install jsonschema

# Run validation
python3 spec/validate_envelope.py
```

The validation script tests:
- Valid event examples (should pass)
- Invalid event examples (should fail)
- Schema structure validation

### Assigned by Event Journal

The following fields are **not** part of the envelope but are assigned by the Event Journal:

- `offset` - Sequential offset in the journal
- `ingested_ts` - Timestamp when the event was ingested

These are returned in the append response (see Append Result below).

### Example Events

See `envelope.json` for complete examples of valid events including telemetry, health, alarm, and event types.

---

## Append Result

The append result is the standardized response structure returned by the Event Journal when an event is successfully appended. The schema is defined in `append_result.json` using JSON Schema Draft 7.

### Schema Version

The append result schema is version 1.0 and follows semantic versioning (MAJOR.MINOR).

### Required Fields

All append results must include the following fields:

- **offset** (integer, >= 0): Sequential offset assigned to the event in the journal. Offsets are monotonically increasing and uniquely identify the position of the event in the append-only log.
- **ingested_ts** (string, ISO 8601 date-time): ISO 8601 timestamp when the event was ingested and durably persisted by the Event Journal. This timestamp is assigned by the Journal, not the adapter. Must include timezone (Z or +/-HH:MM).
- **status** (enum): Status of the append operation. One of:
  - `"success"` - The event was successfully appended and persisted
  - `"accepted"` - The event was accepted and will be persisted (used for async acknowledgments)

### Field Constraints

- `offset` must be a non-negative integer
- `ingested_ts` must be a valid ISO 8601 date-time with timezone
- `status` must be one of the enumerated values

### Usage in SDKs

All SDK bindings (Go, Python, etc.) must implement the `AppendResult` type according to this schema. The `append()` method returns an `AppendResult` instance when an event is successfully appended.

### Example Append Results

See `append_result.json` for complete examples of valid append result responses.
