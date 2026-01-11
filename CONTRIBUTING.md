# Contributing to EdgeWorks Adapter SDK

Thank you for your interest in contributing to the EdgeWorks Adapter SDK! This document outlines our coding standards, contribution process, and important architectural constraints.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Workflow](#development-workflow)
- [Coding Standards](#coding-standards)
- [Architectural Constraints](#architectural-constraints)
- [Testing Requirements](#testing-requirements)
- [Pull Request Process](#pull-request-process)

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help maintain a welcoming environment for all contributors

## Getting Started

1. **Fork and Clone**: Fork the repository and clone your fork
2. **Set Up Development Environment**:
   ```bash
   make venv          # Create Python virtual environment
   make lint          # Check code quality
   make format        # Format code
   make test          # Run tests
   ```

3. **Create a Branch**: Create a feature branch from `main`:
   ```bash
   git checkout -b your-name/feature-description
   ```

## Development Workflow

### Before You Start

- Check existing issues and pull requests to avoid duplicate work
- For significant changes, consider opening an issue first to discuss the approach
- Ensure you're working on the latest `main` branch

### Making Changes

1. **Write Code**: Follow the coding standards below
2. **Test Locally**: Run `make test` to ensure all tests pass
3. **Format Code**: Run `make format` before committing
4. **Lint Code**: Run `make lint` and fix any issues
5. **Commit Changes**: Write clear, descriptive commit messages

### Commit Messages

Follow conventional commit format:

```
type(scope): subject

body (optional)

footer (optional)
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

Example:
```
feat(python): add idempotency key support to append API

Implements idempotency key handling in the Python SDK to prevent
duplicate event appends during retries.
```

## Coding Standards

### Python

- **Python Version**: Python 3.12+ required
- **Formatter**: Use `ruff format` (configured in `pyproject.toml`)
- **Linter**: Use `ruff check` (configured in `pyproject.toml`)
- **Style Guide**: Follow PEP 8 with ruff-specific overrides
- **Type Hints**: Use type hints for all function signatures
- **Docstrings**: Use Google-style docstrings for public APIs

#### Example

```python
from typing import Optional

def append_event(
    event: dict,
    *,
    idempotency_key: Optional[str] = None,
) -> AppendResult:
    """Append an event to the Event Journal.

    Args:
        event: Event envelope dictionary
        idempotency_key: Optional key for idempotent retries

    Returns:
        AppendResult with offset and ingested timestamp

    Raises:
        JournalUnavailableError: If journal is not accessible
        BackpressureError: If journal is under pressure
    """
    ...
```

### Go

- **Go Version**: Go 1.21+ required
- **Formatter**: Use `gofmt` (run `make format-go`)
- **Linter**: Use `golangci-lint` when available, otherwise `go vet`
- **Style Guide**: Follow [Effective Go](https://go.dev/doc/effective_go) and standard Go conventions
- **Documentation**: Use godoc comments for exported functions and types

#### Example

```go
// AppendEvent appends an event to the Event Journal.
//
// The event is only considered accepted after a successful append.
// If idempotencyKey is provided, duplicate appends with the same key
// are safely ignored.
//
// Returns an error if the journal is unavailable or under backpressure.
func AppendEvent(
    ctx context.Context,
    event Event,
    idempotencyKey string,
) (*AppendResult, error) {
    ...
}
```

### General Principles

- **Clarity over Cleverness**: Write code that is easy to understand and maintain
- **Fail Fast**: Validate inputs early and fail with clear error messages
- **No Silent Failures**: Always propagate errors; never swallow exceptions
- **Observability First**: Include structured logging, metrics, and tracing
- **Documentation**: Update documentation alongside code changes

## Architectural Constraints

### ⚠️ Critical: No Broker Publishing

**The SDK MUST NOT publish to any message broker (MQTT, NATS, Kafka, etc.).**

This is a fundamental architectural constraint. The SDK's sole responsibility is to append events to the Event Journal. Adapters built with the SDK should not include broker publishing logic.

**Rationale**: The SDK is designed for lossless, offline-first ingest. Brokers introduce buffering, retries, and delivery semantics that conflict with the SDK's guarantees.

**What to Do Instead**:
- Append events to the Event Journal using the SDK's `append()` API
- Let the EdgeWorks platform handle downstream delivery via Stream Runtime

**What NOT to Do**:
- ❌ Import MQTT, NATS, or Kafka client libraries in SDK code
- ❌ Add broker connection logic to the SDK
- ❌ Implement publish/subscribe patterns in the SDK
- ❌ Add broker configuration options

If you need broker functionality, implement it in your Adapter code, not in the SDK.

### Other Constraints

- **No Business Logic**: The SDK provides infrastructure only; protocol-specific logic belongs in Adapters
- **No Aggregation**: The SDK does not perform filtering, enrichment, or aggregation
- **No Historical Storage**: The SDK does not maintain databases or caches beyond what's needed for correctness
- **Append-Only**: The SDK only appends events; it never modifies or deletes existing events

## Testing Requirements

### Test Coverage

- **Minimum Coverage**: 80% code coverage for new code
- **Test Types**: Unit tests, integration tests, and failure-path tests
- **Test Location**: Place tests in `tests/` directories within each SDK binding

### Test Guidelines

- **Test Naming**: Use descriptive test names that explain what is being tested
- **Test Isolation**: Each test should be independent and not rely on other tests
- **Failure Testing**: Include tests for error conditions and edge cases
- **Mocking**: Use mocks for external dependencies (e.g., Journal client)

### Running Tests

```bash
make test              # Run all tests
make test-python       # Run Python SDK tests
make test-go           # Run Go SDK tests
```

## Pull Request Process

### Before Submitting

1. ✅ All tests pass (`make test`)
2. ✅ Code is formatted (`make format`)
3. ✅ Linting passes (`make lint`)
4. ✅ Documentation is updated
5. ✅ Commit messages follow conventions

### PR Checklist

- [ ] Description explains the change and why it's needed
- [ ] Code follows style guidelines
- [ ] Tests are added/updated and passing
- [ ] Documentation is updated (README, design docs, etc.)
- [ ] No broker publishing code is introduced
- [ ] Architectural constraints are respected

### Review Process

1. **Automated Checks**: CI will run format checks, linting, and tests
2. **Code Review**: At least one maintainer must approve
3. **Address Feedback**: Respond to review comments and update the PR
4. **Merge**: Once approved, maintainers will merge the PR

### PR Title Format

Use the format: `type(scope): description`

Examples:
- `feat(python): add backpressure signal support`
- `fix(go): handle journal connection errors`
- `docs: update architecture diagram`

## Questions?

- Check [Design Specification](docs/sdk/design.md) for architectural details
- Review [Issues Tracker](docs/sdk/issues.md) for known issues and planned work
- Open an issue for questions or discussions

Thank you for contributing to EdgeWorks Adapter SDK!
