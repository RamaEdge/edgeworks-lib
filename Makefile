.PHONY: help venv lint format format-check test test-python test-go clean ci-check version tag-version release

help:
	@echo "EdgeWorks Adapter SDK - Build and Development Commands"
	@echo ""
	@echo "Available targets:"
	@echo "  make venv          - Create Python virtual environment and install dependencies"
	@echo "  make lint          - Run linters for all language bindings"
	@echo "  make format        - Format code for all language bindings"
	@echo "  make format-check  - Check if code is formatted (CI-friendly, no modifications)"
	@echo "  make test          - Run tests for all language bindings"
	@echo "  make test-python   - Run Python SDK tests"
	@echo "  make test-go       - Run Go SDK tests"
	@echo "  make ci-check      - Run all CI checks (format-check, lint, test)"
	@echo "  make version       - Show current version from git tag"
	@echo "  make tag-version   - Create a git tag for a version (usage: VERSION=v1.0.0 make tag-version)"
	@echo "  make release       - Generate release artifacts for current tag"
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

format-check-python:
	@if [ -d "$(PYTHON_SDK_DIR)" ] && [ -f "$(PYTHON_SDK_DIR)/pyproject.toml" ]; then \
		echo "Checking Python SDK formatting..."; \
		if [ -f "$(PYTHON_VENV)/bin/ruff" ]; then \
			$(PYTHON_VENV)/bin/ruff format --check $(PYTHON_SDK_DIR) || (echo "ERROR: Python code is not formatted. Run 'make format-python' to fix." && exit 1); \
		elif command -v ruff >/dev/null 2>&1; then \
			ruff format --check $(PYTHON_SDK_DIR) || (echo "ERROR: Python code is not formatted. Run 'make format-python' to fix." && exit 1); \
		else \
			echo "Warning: ruff not found, skipping Python format check"; \
		fi \
	else \
		echo "Python SDK not yet implemented, skipping format check"; \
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

format-check-go:
	@if [ -d "$(GO_SDK_DIR)" ] && [ -f "$(GO_SDK_DIR)/go.mod" ]; then \
		echo "Checking Go SDK formatting..."; \
		if command -v go >/dev/null 2>&1; then \
			cd $(GO_SDK_DIR) && \
			if command -v gofmt >/dev/null 2>&1; then \
				UNFORMATTED=$$(gofmt -l .); \
				if [ -n "$$UNFORMATTED" ]; then \
					echo "ERROR: The following Go files are not formatted:"; \
					echo "$$UNFORMATTED"; \
					echo "Run 'make format-go' to fix."; \
					exit 1; \
				fi; \
			else \
				FMT_OUTPUT=$$(go fmt ./... 2>&1); \
				git diff --exit-code -- . || (echo "ERROR: Go code formatting changes detected. Run 'make format-go' to fix." && exit 1); \
			fi; \
		else \
			echo "Warning: go not found, skipping Go format check"; \
		fi \
	else \
		echo "Go SDK not yet implemented, skipping format check"; \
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

format-check: format-check-python format-check-go
	@echo "Format check complete"

test: test-python test-go
	@echo "Testing complete"

# CI/CD targets
ci-check: format-check lint test
	@echo ""
	@echo "✓ All CI checks passed"

# Version management
version:
	@VERSION=$$(git describe --tags --exact-match 2>/dev/null || git describe --tags --always 2>/dev/null || echo "unknown"); \
	echo "Current version: $$VERSION"

tag-version:
	@if [ -z "$(VERSION)" ]; then \
		echo "ERROR: VERSION is required. Usage: VERSION=v1.0.0 make tag-version"; \
		exit 1; \
	fi
	@echo "Creating git tag: $(VERSION)"
	@if git rev-parse "v$(VERSION)" >/dev/null 2>&1; then \
		echo "ERROR: Tag v$(VERSION) already exists"; \
		exit 1; \
	fi
	@git tag -a "v$(VERSION)" -m "Release v$(VERSION)"
	@echo "Tag v$(VERSION) created. Push with: git push origin v$(VERSION)"

# Release artifacts
RELEASE_DIR := release
release:
	@VERSION=$$(git describe --tags --exact-match 2>/dev/null || echo ""); \
	if [ -z "$$VERSION" ]; then \
		echo "ERROR: Not on a tagged version. Create a tag first with: VERSION=x.y.z make tag-version"; \
		exit 1; \
	fi; \
	echo "Building release artifacts for $$VERSION..."; \
	mkdir -p $(RELEASE_DIR); \
	echo "$$VERSION" > $(RELEASE_DIR)/VERSION.txt; \
	git log -1 --format="%H%n%an <%ae>%n%ad%n%s" --date=iso > $(RELEASE_DIR)/RELEASE_INFO.txt; \
	echo ""; \
	echo "Release artifacts:"; \
	echo "  - $(RELEASE_DIR)/VERSION.txt"; \
	echo "  - $(RELEASE_DIR)/RELEASE_INFO.txt"; \
	if [ -d "$(PYTHON_SDK_DIR)" ] && [ -f "$(PYTHON_SDK_DIR)/pyproject.toml" ]; then \
		echo "Building Python SDK release..."; \
		if [ -f "$(PYTHON_VENV)/bin/pip" ]; then \
			cd $(PYTHON_SDK_DIR) && $(PYTHON_VENV)/bin/pip install build && $(PYTHON_VENV)/bin/python -m build --outdir ../$(RELEASE_DIR) 2>/dev/null || echo "Warning: Python build failed or build tool not available"; \
		fi; \
	fi; \
	if [ -d "$(GO_SDK_DIR)" ] && [ -f "$(GO_SDK_DIR)/go.mod" ]; then \
		echo "Building Go SDK release..."; \
		if command -v go >/dev/null 2>&1; then \
			cd $(GO_SDK_DIR) && \
			mkdir -p ../$(RELEASE_DIR)/go && \
			GOOS=linux GOARCH=amd64 go build -o ../$(RELEASE_DIR)/go/sdk-linux-amd64 ./... 2>/dev/null || true; \
			GOOS=linux GOARCH=arm64 go build -o ../$(RELEASE_DIR)/go/sdk-linux-arm64 ./... 2>/dev/null || true; \
			GOOS=darwin GOARCH=amd64 go build -o ../$(RELEASE_DIR)/go/sdk-darwin-amd64 ./... 2>/dev/null || true; \
			GOOS=darwin GOARCH=arm64 go build -o ../$(RELEASE_DIR)/go/sdk-darwin-arm64 ./... 2>/dev/null || true; \
			GOOS=windows GOARCH=amd64 go build -o ../$(RELEASE_DIR)/go/sdk-windows-amd64.exe ./... 2>/dev/null || true; \
		fi; \
	fi; \
	echo ""; \
	echo "✓ Release artifacts generated in $(RELEASE_DIR)/ for $$VERSION"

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
	@rm -rf $(RELEASE_DIR)
	@if [ -d "$(GO_SDK_DIR)" ]; then \
		cd $(GO_SDK_DIR) && go clean -cache -testcache -modcache 2>/dev/null || true; \
	fi
	@echo "Clean complete"
