# Contract Test Suite

This directory contains the language-agnostic contract test suite for the EdgeWorks Adapter SDK. All SDK bindings (Python, Go, etc.) must pass these identical test scenarios to ensure consistent behavior across implementations.

## Purpose

The contract test suite validates core SDK behaviors:
- Basic append operations
- Idempotency key handling
- Backpressure behavior
- Error handling and retries

## Test Specification

The test scenarios are defined in `test-spec.json`, which uses a language-agnostic format that can be executed by any SDK binding.

## Running Tests

### Python

```bash
cd sdk-python
pytest tests/test_contract_tests.py -v
```

### Go

(Implementation pending)

## Test Structure

Each test suite contains:
- **name**: Unique identifier for the test suite
- **description**: Human-readable description
- **tests**: Array of test cases

Each test case contains:
- **name**: Unique identifier for the test
- **description**: Human-readable description
- **setup**: Configuration for the test environment
- **action** or **actions**: Operation(s) to perform
- **expect**: Expected outcomes

## Adding New Tests

To add new test scenarios:

1. Edit `test-spec.json`
2. Add a new test case to the appropriate test suite
3. Ensure both Python and Go implementations pass the new test
4. Update this README if needed

## Design Principles

- **Language-agnostic**: Test specification uses JSON, not language-specific code
- **Simple**: Tests focus on core behaviors, not implementation details
- **Deterministic**: Tests produce consistent results across runs
- **Comprehensive**: Covers all critical SDK behaviors
