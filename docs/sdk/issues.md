# EdgeWorks Adapter SDK – Implementation Issues List

This document lists the concrete engineering issues required to build the **EdgeWorks Adapter SDK** as specified in *EdgeWorks Adapter SDK – Design Specification*.

> Guiding rule: **No accepted event is ever dropped.**  
> Acceptance boundary is **Journal append success**.

---

## Epic 0 — Project Setup & Baselines

### SDK-0.1 Create repository structure
- **Description:** Create a clean repo layout for SDK core + language bindings.
- **Deliverables:**
  - `/spec/` (contracts, envelope schema)
  - `/sdk-go/`, `/sdk-python/` (bindings)
  - `/examples/` (sample adapters)
  - `/docs/` (usage + decisions)
- **Acceptance:** Repo builds and runs basic lint/test pipelines.

### SDK-0.2 Establish CI/CD workflows
- **Description:** Add CI for formatting, linting, unit tests, and release tagging.
- **Acceptance:**
  - PR checks required
  - Version tagging produces release artifacts

### SDK-0.3 Define coding standards & contribution rules
- **Description:** Add style guides, security guidelines, and “no broker publishing” rule.
- **Acceptance:** CONTRIBUTING + SECURITY + CODEOWNERS present.

---

## Epic 1 — Contracts & Event Envelope

### SDK-1.1 Finalize event envelope schema
- **Description:** Define canonical envelope fields and types.
- **Deliverables:**
  - JSON Schema (or protobuf/flatbuffers decision)
  - Field definitions: `edge_id`, `device_id`, `adapter_id`, `interface`, `event_type`, `schema_version`, `observed_ts`, `payload`, `trace`
- **Acceptance:** Schema validates sample events and is versioned.

### SDK-1.2 Define idempotency model ✅
- **Description:** Decide idempotency key rules (format, scope, TTL expectations).
- **Acceptance:** Written contract + examples for retry scenarios.
- **Status:** Complete. See [Idempotency Model](./idempotency.md) for specification.

### SDK-1.3 Define append result contract ✅
- **Description:** Standardize Journal response: `offset`, `ingested_ts`, `status`.
- **Acceptance:** API contract documented and used consistently.
- **Status:** Complete. See [Append Result Schema](../../spec/append_result.json) for specification.

---

## Epic 2 — Journal Append Client (Core)

### SDK-2.1 Implement Journal transport interface ✅
- **Description:** Create abstract interface for the Journal client (mTLS HTTP/gRPC/unix socket).
- **Acceptance:** Transport can be swapped without changing caller code.
- **Status:** Complete. Abstract `JournalTransport` interface implemented with `HTTPTransport` as concrete example. `JournalClient` uses transport interface, allowing transport swapping without changing caller code.

### SDK-2.2 Implement append() with strict semantics
- **Description:** Implement `append(event, idempotency_key)` with:
  - durable ack requirement
  - clear error taxonomy
  - no silent drops
- **Acceptance:** Unit tests cover success/failure/retry semantics.

### SDK-2.3 Implement retry policy with idempotency
- **Description:** Add bounded retries for transient failures only.
- **Acceptance:** Retries never duplicate accepted events (verified by idempotency tests).

### SDK-2.4 Implement connection lifecycle management
- **Description:** Connection pooling / keepalive, reconnect handling, timeouts.
- **Acceptance:** Append remains correct under simulated disconnects.

---

## Epic 3 — Backpressure & Flow Control

### SDK-3.1 Define backpressure signals API
- **Description:** Create a simple API for adapters to query backpressure state.
- **Acceptance:** SDK exposes states like:
  - `OK`, `BACKPRESSURE_ACTIVE`, `JOURNAL_UNAVAILABLE`, `DISK_PRESSURE`

### SDK-3.2 Implement blocking behavior rules
- **Description:** Define when `append()` blocks vs fails fast.
- **Acceptance:** Deterministic behavior documented and tested.

### SDK-3.3 Implement adapter-facing throttle helpers
- **Description:** Provide utilities to slow polling or pause subscriptions.
- **Acceptance:** Example adapters use these helpers correctly.

---

## Epic 4 — Health & Liveness

### SDK-4.1 Implement health event emission
- **Description:** Emit `event_type=health` into Journal (preferred mechanism).
- **Acceptance:** Health events are generated for key states and are observable.

### SDK-4.2 Implement optional HTTP probes
- **Description:** Provide optional `/healthz` and `/readyz` server module.
- **Acceptance:** Can be enabled/disabled with config; works in Kubernetes probes.

### SDK-4.3 Define health taxonomy
- **Description:** Standardize health states and reasons.
- **Acceptance:** Documented list (e.g., `DEGRADED`, `PAUSED`, `ERROR`, `OK`) and mappings.

---

## Epic 5 — Observability (Logs, Metrics, Traces)

### SDK-5.1 Structured logging standard
- **Description:** Adopt structured logs with correlation ids.
- **Acceptance:** Logs include `edge_id/device_id/adapter_id` where applicable.

### SDK-5.2 Metrics instrumentation
- **Description:** Export counters/histograms:
  - `events_appended_total`
  - `append_latency_ms`
  - `append_failures_total`
  - `backpressure_active`
- **Acceptance:** Metrics emitted and scraped in a sample deployment.

### SDK-5.3 Trace propagation (W3C / OTEL)
- **Description:** Support trace context injection/extraction.
- **Acceptance:** Traces link device read → append call in sample.

---

## Epic 6 — Security & Identity

### SDK-6.1 mTLS client support
- **Description:** Implement client cert loading, rotation strategy, and validation.
- **Acceptance:** Refuses to start without valid identity config.

### SDK-6.2 ServiceAccount identity enforcement hooks
- **Description:** Add identity metadata headers/claims as required by Journal.
- **Acceptance:** Journal can reject mismatched adapter/device identity.

### SDK-6.3 Secrets handling hardening
- **Description:** Prevent secrets from being logged; validate file permissions.
- **Acceptance:** Security tests ensure secrets never appear in logs.

---

## Epic 7 — Configuration & UX

### SDK-7.1 Unified configuration model
- **Description:** Define config sources:
  - env vars
  - config file
  - explicit constructor options
- **Acceptance:** Predictable precedence rules documented.

### SDK-7.2 Developer ergonomics: minimal “happy path”
- **Description:** Make “append an event correctly” require minimal boilerplate.
- **Acceptance:** Example adapter uses <20 lines to emit first event.

### SDK-7.3 Error taxonomy & messages
- **Description:** Standardize error classes: `Transient`, `Permanent`, `Misconfig`.
- **Acceptance:** Errors are actionable and not vague.

---

## Epic 8 — Language Bindings

### SDK-8.1 Go reference implementation (v1)
- **Description:** Implement full SDK in Go as the canonical reference.
- **Acceptance:** All core epics covered with tests.

### SDK-8.2 Python binding (v1)
- **Description:** Implement Python SDK preserving semantics.
- **Acceptance:** Contract tests pass; examples run.

### SDK-8.3 Contract test suite shared across bindings
- **Description:** Create a language-agnostic test corpus for event + append behaviors.
- **Acceptance:** Both Go and Python pass identical scenarios.

---

## Epic 9 — Examples & Documentation

### SDK-9.1 Build “hello adapter” examples
- **Description:** Minimal examples for:
  - OPC UA telemetry
  - Modbus polling
  - HTTP ingest
- **Acceptance:** Each example produces valid Journal events and handles backpressure.

### SDK-9.2 Write “How to build an adapter” guide
- **Description:** Opinionated guide with do/don’t rules and templates.
- **Acceptance:** New dev can build an adapter without tribal knowledge.

### SDK-9.3 Anti-patterns appendix
- **Description:** Document forbidden behaviors:
  - broker publishing
  - silent drops
  - local DB “history”
- **Acceptance:** Clear examples and SDK safeguards listed.

---

## Epic 10 — Release Engineering

### SDK-10.1 Versioning & compatibility policy
- **Description:** Define semver rules and schema versioning.
- **Acceptance:** Policy published in repo and enforced in CI.

### SDK-10.2 Produce signed releases
- **Description:** Release artifacts with checksums/signatures.
- **Acceptance:** Reproducible builds for Go + Python packages.

### SDK-10.3 Support matrix
- **Description:** Document supported OS/arch combos (edge targets).
- **Acceptance:** Matrix tested in CI.

---

## Optional / Future Epics

### SDK-F1 Compression & batching (only if Journal supports it)
- **Risk:** Can break latency and semantics if done wrong.
- **Acceptance:** Must preserve acceptance boundary.

### SDK-F2 WASM plugin interface for adapters
- **Goal:** Run adapters as sandboxed plugins.
- **Acceptance:** Strict security isolation proven.

### SDK-F3 Rust binding
- **Acceptance:** Contract tests pass.

---

## Suggested Implementation Order

1) **Contracts + Go core append semantics** (Epic 1–2)  
2) **Backpressure + health** (Epic 3–4)  
3) **Observability + security** (Epic 5–6)  
4) **Python binding + shared contract tests** (Epic 8)  
5) **Examples + docs + release engineering** (Epic 9–10)

---

## Definition of Done (Global)

An SDK release is “done” when:
- Append semantics are correct under disconnect/retry
- No accepted event is dropped
- Backpressure is explicit and testable
- Identity and mTLS are enforced
- Metrics/traces/logs are emitted and usable
- Two bindings (Go + Python) pass identical contract tests
