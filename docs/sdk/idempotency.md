# Idempotency Model

## Purpose

The Adapter SDK supports idempotent event appends to prevent duplicate events when retrying after transient failures. This document defines the idempotency key format, scope, TTL expectations, and retry behavior.

## Core Principle

**An event appended with the same idempotency key within the TTL window will be deduplicated by the Event Journal. The Journal returns the original append result (offset, ingested_ts) without creating a duplicate event.**

---

## Idempotency Key Format

### Format Rules

- **Type:** String (UTF-8)
- **Length:** 1-128 characters
- **Characters:** Alphanumeric, hyphens (`-`), underscores (`_`), dots (`.`)
- **Pattern:** `^[a-zA-Z0-9._-]{1,128}$`
- **Case-sensitive:** Yes

### Recommended Format

Adapters should generate idempotency keys using a deterministic scheme that combines:
- Adapter identity
- Device identity  
- Event source identifier (e.g., OPC UA node ID, Modbus register address)
- Event observation timestamp or sequence number

**Example formats:**
```
{adapter_id}:{device_id}:{source_id}:{observed_ts}
{adapter_id}:{device_id}:{sequence_number}
{adapter_id}:{device_id}:{source_id}:{hash(payload)}
```

**Examples:**
```
opcua-adapter:device-123:ns=2;s=Temperature:2026-01-08T10:15:30.123Z
modbus-adapter:plc-01:40001:12345
http-ingest:sensor-01:req-abc123def456
```

---

## Scope

### Per-Adapter Scope

Idempotency keys are **scoped per adapter instance** (`adapter_id`). This means:

- The same idempotency key can be used by different adapters without conflict
- The same idempotency key can be used by the same adapter for different devices without conflict (though this is not recommended)
- **Best practice:** Include `device_id` in the key to ensure uniqueness per device

### Uniqueness Guarantee

Within a single adapter instance, an idempotency key must uniquely identify a specific event observation. If an adapter re-observes the same event (e.g., same sensor reading at the same timestamp), it should reuse the same idempotency key.

---

## TTL (Time-To-Live) Expectations

### Default TTL

- **Default:** 24 hours from the time of the first successful append
- **Minimum:** 1 hour (Journal must honor at least this duration)
- **Maximum:** 7 days (Journal may enforce a maximum)

### TTL Behavior

1. **First append:** Journal records the idempotency key with a TTL timestamp
2. **Subsequent appends (within TTL):** Journal returns the original append result (deduplication)
3. **After TTL expires:** Journal treats the key as new, allowing a new append (this should be rare in practice)

### Adapter Responsibilities

- Adapters should not rely on TTL expiration for normal operation
- Adapters should generate unique keys for each distinct event observation
- If an adapter must retry after TTL expiration, it should treat this as a new event observation

---

## Retry Scenarios

### Scenario 1: Transient Network Failure

**Situation:** Adapter calls `append()` but network fails before receiving response.

**Adapter behavior:**
1. Retry the same `append()` call with the **same idempotency key**
2. Journal deduplicates and returns original result
3. Adapter receives success response with original `offset` and `ingested_ts`

**Example:**
```python
# First attempt (network fails)
result = sdk.append(event, idempotency_key="opcua-adapter:device-123:temp:2026-01-08T10:15:30.123Z")
# NetworkError raised

# Retry with same key
result = sdk.append(event, idempotency_key="opcua-adapter:device-123:temp:2026-01-08T10:15:30.123Z")
# Success: returns original offset=1000, ingested_ts="2026-01-08T10:15:30.500Z"
# No duplicate event created
```

### Scenario 2: Timeout with Unknown Status

**Situation:** Adapter calls `append()` but request times out. Unknown if Journal received it.

**Adapter behavior:**
1. Retry with the **same idempotency key**
2. If original append succeeded: Journal returns original result (deduplication)
3. If original append never reached Journal: New append proceeds normally

**Example:**
```python
# First attempt (timeout)
try:
    result = sdk.append(event, idempotency_key="modbus-adapter:plc-01:40001:12345")
except TimeoutError:
    pass

# Retry with same key
result = sdk.append(event, idempotency_key="modbus-adapter:plc-01:40001:12345")
# Either:
# - Returns original result (if first append succeeded)
# - Creates new event (if first append never reached Journal)
```

### Scenario 3: Adapter Restart After Successful Append

**Situation:** Adapter successfully appended an event, then restarted. Adapter re-reads the same event from device.

**Adapter behavior:**
1. Generate idempotency key using **same deterministic scheme** (same key as before)
2. Call `append()` with the same key
3. Journal deduplicates and returns original result
4. **No duplicate event created**

**Example:**
```python
# Before restart: event observed at 10:15:30.123Z
key = f"{adapter_id}:{device_id}:{source_id}:2026-01-08T10:15:30.123Z"
result1 = sdk.append(event, idempotency_key=key)
# offset=1000

# After restart: adapter re-reads same event
key = f"{adapter_id}:{device_id}:{source_id}:2026-01-08T10:15:30.123Z"  # Same key
result2 = sdk.append(event, idempotency_key=key)
# Returns offset=1000 (original), ingested_ts same as result1
# No duplicate created
```

### Scenario 4: New Event Observation (No Retry)

**Situation:** Adapter observes a new event (different timestamp or source).

**Adapter behavior:**
1. Generate a **new idempotency key** (different from previous keys)
2. Call `append()` with the new key
3. Journal creates new event normally

**Example:**
```python
# First event
key1 = f"{adapter_id}:{device_id}:temp:2026-01-08T10:15:30.123Z"
result1 = sdk.append(event1, idempotency_key=key1)

# New event (different timestamp)
key2 = f"{adapter_id}:{device_id}:temp:2026-01-08T10:15:31.456Z"  # Different key
result2 = sdk.append(event2, idempotency_key=key2)
# New event created with offset=1001
```

### Scenario 5: Permanent Failure (No Retry)

**Situation:** Journal returns a permanent error (e.g., invalid event schema, authentication failure).

**Adapter behavior:**
1. **Do not retry** with the same idempotency key
2. Fix the underlying issue (schema, auth, etc.)
3. For the same event observation, use the same idempotency key on retry
4. For a new event observation, use a new idempotency key

**Example:**
```python
# First attempt (schema validation error)
try:
    result = sdk.append(invalid_event, idempotency_key="opcua-adapter:device-123:temp:2026-01-08T10:15:30.123Z")
except ValidationError:
    # Fix the event schema
    pass

# Retry with corrected event (same key for same observation)
corrected_event = fix_schema(invalid_event)
result = sdk.append(corrected_event, idempotency_key="opcua-adapter:device-123:temp:2026-01-08T10:15:30.123Z")
# New append proceeds (previous attempt was rejected, not accepted)
```

---

## SDK API Contract

### Append Method Signature

```python
def append(
    event: EventEnvelope,
    *,
    idempotency_key: str | None = None
) -> AppendResult:
    """
    Append an event to the Event Journal.
    
    Args:
        event: Event envelope to append
        idempotency_key: Optional idempotency key for deduplication.
                        If provided, must be 1-128 characters matching
                        pattern ^[a-zA-Z0-9._-]{1,128}$
    
    Returns:
        AppendResult with offset, ingested_ts, and status
    
    Raises:
        ValidationError: If idempotency_key format is invalid
        TransientError: For retryable failures (network, timeout)
        PermanentError: For non-retryable failures (auth, schema)
        MisconfigError: For configuration errors (missing certificates, invalid config)
    """
```

### AppendResult Contract

```python
class AppendResult:
    offset: int              # Journal-assigned offset
    ingested_ts: str      # ISO 8601 timestamp when Journal accepted the event
    status: str              # "accepted" | "deduplicated"
    idempotency_key: str | None  # Echo of the provided key (if any)
```

### Deduplication Response

When an idempotency key matches a previous append within TTL:
- `status` is set to `"deduplicated"`
- `offset` and `ingested_ts` are the **original** values from the first append
- No new event is created in the Journal

---

## Best Practices

### For Adapter Developers

1. **Always include idempotency keys** for events that may be retried
2. **Use deterministic key generation** based on event identity (adapter, device, source, timestamp)
3. **Never reuse keys for different events** (different timestamp = different key)
4. **Retry transient failures** with the same key
5. **Do not retry permanent failures** without fixing the underlying issue

### Key Generation Guidelines

- **Include timestamp:** Use `observed_ts` from the event to ensure uniqueness
- **Include source identifier:** Use device-specific identifiers (OPC UA node, Modbus address, etc.)
- **Keep it readable:** Use a format that's easy to debug (e.g., colon-separated)
- **Avoid randomness:** Do not use random UUIDs unless absolutely necessary (makes debugging harder)

### Anti-Patterns

❌ **Don't:** Use random UUIDs for each retry attempt  
✅ **Do:** Use deterministic keys based on event identity

❌ **Don't:** Omit idempotency keys for retryable operations  
✅ **Do:** Always provide keys for events that may be retried

❌ **Don't:** Reuse the same key for different event observations  
✅ **Do:** Generate unique keys for each distinct event

---

## Implementation Notes

### Journal Responsibilities

- Maintain idempotency key index with TTL
- Return original append result on key match
- Enforce key format validation
- Provide metrics for deduplication rate

### SDK Responsibilities

- Validate idempotency key format before sending to Journal
- Retry transient failures with the same key
- Surface deduplication status in AppendResult
- Emit metrics for idempotency key usage

---

## Version History

- **v1.0** (2026-01-11): Initial specification
