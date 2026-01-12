# EdgeWorks Adapter SDK

SDK to develop adapters for the EdgeWorks Platform.

## Repository Structure

```
edgeworks-sdk/
├── spec/              # Contracts and envelope schema
├── sdk-go/            # Go bindings (reference implementation)
├── sdk-python/        # Python bindings
├── examples/          # Sample adapter implementations
├── docs/              # Documentation and design decisions
└── Makefile           # Build, lint, and test pipelines
```

## Quick Start

### Build and Test

```bash
make lint    # Run linters for all language bindings
make format  # Format code for all language bindings
make test    # Run tests for all language bindings
make clean   # Clean build artifacts
```

### Language-Specific Targets

```bash
make test-python  # Run Python SDK tests
make test-go      # Run Go SDK tests
```

## Documentation

- [Design Specification](docs/sdk/design.md) - Architecture and design decisions
- [Usage Guide](docs/sdk/usage.md) - Quick start and usage examples
- [Event Envelope Schema](spec/envelope.json) - JSON Schema for event envelopes
- [Specifications](spec/README.md) - API contracts and behavioral specifications
- [Examples](examples/README.md) - Sample adapter implementations

## Status

🚧 **Under Development**

This repository is in active development. See [docs/sdk/issues.md](docs/sdk/issues.md) for tracking.

## License

[To be determined]
