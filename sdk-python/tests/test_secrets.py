"""Tests for secrets helper functionality."""

import os
import tempfile
from pathlib import Path

import pytest

from edgeworks_sdk.helpers.secrets import SecretError, read_secret, read_secret_required


class TestReadSecret:
    """Test read_secret() functionality."""

    def test_read_secret_missing_file(self):
        """Test read_secret() returns None when file does not exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "nonexistent_secret")
            result = read_secret(secret_path)
            assert result is None

    def test_read_secret_path_not_file(self):
        """Test read_secret() returns None when path exists but is not a file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "secret_dir")
            Path(secret_path).mkdir()
            result = read_secret(secret_path)
            assert result is None

    def test_read_secret_success(self):
        """Test read_secret() successfully reads a secret file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            secret_value = "my-secret-api-key-12345"
            Path(secret_path).write_text(secret_value)

            result = read_secret(secret_path)
            assert result == secret_value

    def test_read_secret_strips_whitespace(self):
        """Test read_secret() strips whitespace by default."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            secret_value = "  my-secret-api-key  \n"
            Path(secret_path).write_text(secret_value)

            result = read_secret(secret_path)
            assert result == "my-secret-api-key"

    def test_read_secret_no_strip(self):
        """Test read_secret() preserves whitespace when strip=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            secret_value = "  my-secret-api-key  \n"
            Path(secret_path).write_text(secret_value)

            result = read_secret(secret_path, strip=False)
            assert result == secret_value

    def test_read_secret_permission_denied(self):
        """Test read_secret() raises SecretError on permission denied."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            Path(secret_path).write_text("secret-value")

            # Make file unreadable (Unix-like systems)
            if os.name != "nt":  # Skip on Windows
                os.chmod(secret_path, 0o000)
                try:
                    with pytest.raises(SecretError, match="Permission denied"):
                        read_secret(secret_path)
                finally:
                    # Restore permissions for cleanup
                    os.chmod(secret_path, 0o644)

    def test_read_secret_invalid_encoding(self):
        """Test read_secret() raises SecretError on invalid encoding."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            # Write binary data that's not valid UTF-8
            Path(secret_path).write_bytes(b"\xff\xfe\xfd")

            with pytest.raises(SecretError, match="Invalid encoding"):
                read_secret(secret_path)

    def test_read_secret_path_object(self):
        """Test read_secret() accepts Path objects."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = Path(tmpdir) / "api_key"
            secret_value = "my-secret-api-key"
            secret_path.write_text(secret_value)

            result = read_secret(secret_path)
            assert result == secret_value

    def test_read_secret_empty_file(self):
        """Test read_secret() handles empty files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "empty_secret")
            Path(secret_path).write_text("")

            result = read_secret(secret_path)
            assert result == ""

    def test_read_secret_multiline(self):
        """Test read_secret() handles multiline secrets."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "multiline_secret")
            secret_value = "line1\nline2\nline3"
            Path(secret_path).write_text(secret_value)

            result = read_secret(secret_path, strip=False)
            assert result == secret_value


class TestReadSecretRequired:
    """Test read_secret_required() functionality."""

    def test_read_secret_required_missing_file(self):
        """Test read_secret_required() raises SecretError when file does not exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "nonexistent_secret")
            with pytest.raises(SecretError, match="Required secret not found"):
                read_secret_required(secret_path)

    def test_read_secret_required_success(self):
        """Test read_secret_required() successfully reads a secret file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            secret_value = "my-secret-api-key-12345"
            Path(secret_path).write_text(secret_value)

            result = read_secret_required(secret_path)
            assert result == secret_value

    def test_read_secret_required_strips_whitespace(self):
        """Test read_secret_required() strips whitespace by default."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            secret_value = "  my-secret-api-key  \n"
            Path(secret_path).write_text(secret_value)

            result = read_secret_required(secret_path)
            assert result == "my-secret-api-key"

    def test_read_secret_required_no_strip(self):
        """Test read_secret_required() preserves whitespace when strip=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            secret_value = "  my-secret-api-key  \n"
            Path(secret_path).write_text(secret_value)

            result = read_secret_required(secret_path, strip=False)
            assert result == secret_value

    def test_read_secret_required_permission_denied(self):
        """Test read_secret_required() raises SecretError on permission denied."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = os.path.join(tmpdir, "api_key")
            Path(secret_path).write_text("secret-value")

            # Make file unreadable (Unix-like systems)
            if os.name != "nt":  # Skip on Windows
                os.chmod(secret_path, 0o000)
                try:
                    with pytest.raises(SecretError, match="Permission denied"):
                        read_secret_required(secret_path)
                finally:
                    # Restore permissions for cleanup
                    os.chmod(secret_path, 0o644)

    def test_read_secret_required_path_object(self):
        """Test read_secret_required() accepts Path objects."""
        with tempfile.TemporaryDirectory() as tmpdir:
            secret_path = Path(tmpdir) / "api_key"
            secret_value = "my-secret-api-key"
            secret_path.write_text(secret_value)

            result = read_secret_required(secret_path)
            assert result == secret_value
