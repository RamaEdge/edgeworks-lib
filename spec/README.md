# EdgeWorks Adapter SDK - Specifications

This directory contains the contract specifications for the EdgeWorks Adapter SDK.

## Files

- `envelope.json` - JSON Schema for the event envelope structure
- `contracts.md` - API contracts and behavioral specifications (TODO)

## Event Envelope

The event envelope is the standard structure for all events appended to the Event Journal. See `envelope.json` for the complete schema.

### Key Fields

- **edge_id**: Identifier for the edge node
- **device_id**: Identifier for the device or data source
- **adapter_id**: Identifier for the adapter instance
- **interface**: Interface type (e.g., 'opcua', 'modbus', 'http', 'file')
- **event_type**: Type of event ('telemetry', 'health', 'alarm', 'event')
- **schema_version**: Schema version (e.g., '1.0')
- **observed_ts**: ISO 8601 timestamp when the event was observed
- **payload**: Event-specific payload data
- **trace**: Optional W3C trace context for distributed tracing

### Assigned by Event Journal

The following fields are **not** part of the envelope but are assigned by the Event Journal:

- `offset` - Sequential offset in the journal
- `ingested_ts` - Timestamp when the event was ingested

These are returned in the append response.
