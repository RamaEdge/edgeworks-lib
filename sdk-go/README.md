# EdgeWorks Adapter SDK - Go

Go bindings for the EdgeWorks Adapter SDK (reference implementation).

## Status

🚧 **Under Development**

This directory will contain the Go SDK implementation.

## Planned Structure

```
sdk-go/
├── client/
│   └── journal.go         # Journal client
├── envelope/
│   └── envelope.go        # Event envelope models
├── backpressure/
│   └── signals.go         # Backpressure signals
├── health/
│   └── endpoints.go       # Health endpoints
├── observability/
│   └── instrumentation.go # Metrics, tracing, logging
├── go.mod
├── go.sum
└── README.md
```

## Requirements

- Go 1.21+
- Context-based cancellation
- OpenTelemetry integration
