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

## Install (Python SDK)

Install the Python SDK from a GitHub Release or from the repo:

```bash
# From a specific release asset (wheel) — replace v0.1.0 with the desired release tag
pip install https://github.com/RamaEdge/edgeworks-sdk/releases/download/v0.1.0/edgeworks_sdk-0.1.0-py3-none-any.whl

# From a git tag (no pre-built artifact needed)
pip install "edgeworks-sdk @ git+https://github.com/RamaEdge/edgeworks-sdk@v0.1.0"

# From GitHub Packages (after setting GITHUB_TOKEN for auth)
pip install edgeworks-sdk --index-url https://__token__:${GITHUB_TOKEN}@pypi.packages.github.com/RamaEdge/
```

Replace `v0.1.0` (and the wheel filename version) with the release tag you need. For GitHub Packages, use a [personal access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token) with `read:packages` scope and set `GITHUB_TOKEN` in your environment or CI.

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
