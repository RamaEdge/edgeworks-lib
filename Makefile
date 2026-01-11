.PHONY: help venv lint format test test-python test-go clean

help:
	@echo "EdgeWorks Adapter SDK - Build and Development Commands"
	@echo ""
	@echo "Available targets:"
	@echo "  make venv          - Create Python virtual environment and install dependencies"
	@echo "  make lint          - Run linters for all language bindings"
	@echo "  make format        - Format code for all language bindings"
	@echo "  make test          - Run tests for all language bindings"
	@echo "  make test-python   - Run Python SDK tests"
	@echo "  make test-go       - Run Go SDK tests"
	@echo "  make clean         - Clean build artifacts"
	@echo ""

# Python SDK targets
PYTHON_SDK_DIR := sdk-python
PYTHON_VENV := $(PYTHON_SDK_DIR)/.venv

venv:
	@echo "Checking for Python 3.12..."
	@if ! command -v python3.12 >/dev/null 2>&1; then \
		echo "ERROR: python3.12 is not found in PATH."; \
		echo ""; \
		echo "Please install Python 3.12. Options:"; \
		echo "  - macOS (Homebrew): brew install python@3.12"; \
		echo "  - pyenv: pyenv install 3.12.x"; \
		echo "  - Download from: https://www.python.org/downloads/"; \
		echo ""; \
		exit 1; \
	fi
	@echo "Python 3.12 found: $$(python3.12 --version)"
	@if [ ! -d "$(PYTHON_SDK_DIR)" ]; then \
		echo "ERROR: Python SDK directory $(PYTHON_SDK_DIR) does not exist."; \
		exit 1; \
	fi
	@echo "Creating virtual environment in $(PYTHON_SDK_DIR)/.venv..."
	@if [ -d "$(PYTHON_VENV)" ]; then \
		echo "Virtual environment already exists. Removing old one..."; \
		rm -rf $(PYTHON_VENV); \
	fi
	@python3.12 -m venv $(PYTHON_VENV)
	@echo "Upgrading pip, setuptools, and wheel..."
	@$(PYTHON_VENV)/bin/pip install --upgrade pip setuptools wheel
	@if [ -f "$(PYTHON_SDK_DIR)/pyproject.toml" ]; then \
		echo "Installing dependencies from pyproject.toml..."; \
		$(PYTHON_VENV)/bin/pip install -e $(PYTHON_SDK_DIR)[dev] 2>/dev/null || $(PYTHON_VENV)/bin/pip install -e $(PYTHON_SDK_DIR); \
	elif [ -f "$(PYTHON_SDK_DIR)/requirements.txt" ]; then \
		echo "Installing dependencies from requirements.txt..."; \
		$(PYTHON_VENV)/bin/pip install -r $(PYTHON_SDK_DIR)/requirements.txt; \
	else \
		echo "Warning: No pyproject.toml or requirements.txt found in $(PYTHON_SDK_DIR)"; \
		echo "Virtual environment created but no dependencies installed."; \
	fi
	@echo "Virtual environment created successfully!"

lint-python:
	@if [ -d "$(PYTHON_SDK_DIR)" ] && [ -f "$(PYTHON_SDK_DIR)/pyproject.toml" ]; then \
		echo "Linting Python SDK..."; \
		if [ -f "$(PYTHON_VENV)/bin/ruff" ]; then \
			$(PYTHON_VENV)/bin/ruff check $(PYTHON_SDK_DIR); \
		elif command -v ruff >/dev/null 2>&1; then \
			ruff check $(PYTHON_SDK_DIR); \
		else \
			echo "Warning: ruff not found, skipping Python lint"; \
		fi \
	else \
		echo "Python SDK not yet implemented, skipping lint"; \
	fi

format-python:
	@if [ -d "$(PYTHON_SDK_DIR)" ] && [ -f "$(PYTHON_SDK_DIR)/pyproject.toml" ]; then \
		echo "Formatting Python SDK..."; \
		if [ -f "$(PYTHON_VENV)/bin/ruff" ]; then \
			$(PYTHON_VENV)/bin/ruff format $(PYTHON_SDK_DIR); \
		elif command -v ruff >/dev/null 2>&1; then \
			ruff format $(PYTHON_SDK_DIR); \
		else \
			echo "Warning: ruff not found, skipping Python format"; \
		fi \
	else \
		echo "Python SDK not yet implemented, skipping format"; \
	fi

test-python:
	@if [ -d "$(PYTHON_SDK_DIR)" ] && [ -f "$(PYTHON_SDK_DIR)/pyproject.toml" ]; then \
		echo "Running Python SDK tests..."; \
		if [ -f "$(PYTHON_VENV)/bin/pytest" ]; then \
			$(PYTHON_VENV)/bin/pytest $(PYTHON_SDK_DIR)/tests -v; \
		elif command -v pytest >/dev/null 2>&1; then \
			pytest $(PYTHON_SDK_DIR)/tests -v; \
		else \
			echo "Warning: pytest not found, skipping Python tests"; \
		fi \
	else \
		echo "Python SDK not yet implemented, skipping tests"; \
	fi

# Go SDK targets
GO_SDK_DIR := sdk-go

lint-go:
	@if [ -d "$(GO_SDK_DIR)" ] && [ -f "$(GO_SDK_DIR)/go.mod" ]; then \
		echo "Linting Go SDK..."; \
		if command -v golangci-lint >/dev/null 2>&1; then \
			cd $(GO_SDK_DIR) && golangci-lint run; \
		elif command -v go >/dev/null 2>&1; then \
			cd $(GO_SDK_DIR) && go vet ./...; \
		else \
			echo "Warning: Go tooling not found, skipping Go lint"; \
		fi \
	else \
		echo "Go SDK not yet implemented, skipping lint"; \
	fi

format-go:
	@if [ -d "$(GO_SDK_DIR)" ] && [ -f "$(GO_SDK_DIR)/go.mod" ]; then \
		echo "Formatting Go SDK..."; \
		if command -v go >/dev/null 2>&1; then \
			cd $(GO_SDK_DIR) && go fmt ./...; \
		else \
			echo "Warning: go not found, skipping Go format"; \
		fi \
	else \
		echo "Go SDK not yet implemented, skipping format"; \
	fi

test-go:
	@if [ -d "$(GO_SDK_DIR)" ] && [ -f "$(GO_SDK_DIR)/go.mod" ]; then \
		echo "Running Go SDK tests..."; \
		if command -v go >/dev/null 2>&1; then \
			cd $(GO_SDK_DIR) && go test -v ./...; \
		else \
			echo "Warning: go not found, skipping Go tests"; \
		fi \
	else \
		echo "Go SDK not yet implemented, skipping tests"; \
	fi

# Aggregate targets
lint: lint-python lint-go
	@echo "Linting complete"

format: format-python format-go
	@echo "Formatting complete"

test: test-python test-go
	@echo "Testing complete"

clean:
	@echo "Cleaning build artifacts..."
	@rm -rf $(PYTHON_SDK_DIR)/.venv
	@rm -rf $(PYTHON_SDK_DIR)/__pycache__
	@rm -rf $(PYTHON_SDK_DIR)/**/__pycache__
	@rm -rf $(PYTHON_SDK_DIR)/.pytest_cache
	@rm -rf $(PYTHON_SDK_DIR)/.ruff_cache
	@rm -rf $(PYTHON_SDK_DIR)/*.egg-info
	@rm -rf $(PYTHON_SDK_DIR)/dist
	@rm -rf $(PYTHON_SDK_DIR)/build
	@if [ -d "$(GO_SDK_DIR)" ]; then \
		cd $(GO_SDK_DIR) && go clean -cache -testcache -modcache 2>/dev/null || true; \
	fi
	@echo "Clean complete"
