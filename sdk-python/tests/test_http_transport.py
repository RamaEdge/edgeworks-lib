"""Tests for HTTP transport initialization and basic functionality."""

import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.helpers.certificates import CertificateError
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.transports.http import HTTPTransport


class TestHTTPTransportInit:
    """Test HTTPTransport initialization."""

    def test_http_transport_init(self):
        """Test HTTPTransport initialization."""
        with (
            patch("httpx.Client") as mock_client_class,
            patch("httpx.Limits") as mock_limits_class,
            patch("httpx.Timeout") as mock_timeout_class,
        ):
            mock_client = Mock()
            mock_client_class.return_value = mock_client
            mock_limits = Mock()
            mock_limits_class.return_value = mock_limits
            mock_timeout = Mock()
            mock_timeout_class.return_value = mock_timeout

            transport = HTTPTransport(url="https://journal:8080")
            assert transport._url == "https://journal:8080"
            assert transport._timeout == 30.0
            assert transport._verify is True
            mock_client_class.assert_called_once()
            # Verify limits and timeout were configured
            mock_limits_class.assert_called_once()
            mock_timeout_class.assert_called_once()

    def test_http_transport_init_with_cert_paths(self):
        """Test HTTPTransport initialization with mTLS certificate paths."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "cert.pem")
            key_path = os.path.join(tmpdir, "key.pem")

            # Generate valid test certificates
            try:
                import subprocess  # noqa: PLC0415

                subprocess.run(
                    [
                        "openssl",
                        "req",
                        "-x509",
                        "-newkey",
                        "rsa:2048",
                        "-keyout",
                        key_path,
                        "-out",
                        cert_path,
                        "-days",
                        "1",
                        "-nodes",
                        "-subj",
                        "/CN=test",
                    ],
                    check=True,
                    capture_output=True,
                    timeout=5,
                )

                with patch("httpx.Client"):
                    transport = HTTPTransport(
                        url="https://journal:8080",
                        cert_path=cert_path,
                        key_path=key_path,
                        verify="/path/to/ca.pem",
                        timeout=60.0,
                    )
                    assert transport._verify == "/path/to/ca.pem"
                    assert transport._timeout == 60.0
            except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
                # Skip test if openssl is not available, or mock validation
                with (
                    patch("httpx.Client"),
                    patch("edgeworks_sdk.helpers.certificates.validate_certificates"),
                ):
                    transport = HTTPTransport(
                        url="https://journal:8080",
                        cert_path=cert_path,
                        key_path=key_path,
                        verify="/path/to/ca.pem",
                        timeout=60.0,
                    )
                    assert transport._verify == "/path/to/ca.pem"
                    assert transport._timeout == 60.0

    def test_http_transport_init_with_cert_tuple_legacy(self):
        """Test HTTPTransport initialization with legacy cert tuple API."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "cert.pem")
            key_path = os.path.join(tmpdir, "key.pem")

            # Generate valid test certificates
            try:
                import subprocess  # noqa: PLC0415

                subprocess.run(
                    [
                        "openssl",
                        "req",
                        "-x509",
                        "-newkey",
                        "rsa:2048",
                        "-keyout",
                        key_path,
                        "-out",
                        cert_path,
                        "-days",
                        "1",
                        "-nodes",
                        "-subj",
                        "/CN=test",
                    ],
                    check=True,
                    capture_output=True,
                    timeout=5,
                )

                with patch("httpx.Client"):
                    transport = HTTPTransport(
                        url="https://journal:8080",
                        cert=(cert_path, key_path),
                        verify="/path/to/ca.pem",
                        timeout=60.0,
                    )
                    assert transport._verify == "/path/to/ca.pem"
                    assert transport._timeout == 60.0
            except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
                # Skip test if openssl is not available, or mock validation
                with (
                    patch("httpx.Client"),
                    patch("edgeworks_sdk.helpers.certificates.validate_certificates"),
                ):
                    transport = HTTPTransport(
                        url="https://journal:8080",
                        cert=(cert_path, key_path),
                        verify="/path/to/ca.pem",
                        timeout=60.0,
                    )
                    assert transport._verify == "/path/to/ca.pem"
                    assert transport._timeout == 60.0

    def test_http_transport_init_requires_cert_missing(self):
        """Test HTTPTransport raises error when certificates are required but missing."""
        with pytest.raises(CertificateError, match="Client certificate and key paths are required"):
            HTTPTransport(
                url="https://journal:8080",
                cert_path=None,
                key_path=None,
                require_cert=True,
            )

    def test_http_transport_init_optional_cert(self):
        """Test HTTPTransport with optional certificates (require_cert=False)."""
        with patch("httpx.Client"):
            # Should not raise when require_cert=False
            HTTPTransport(
                url="https://journal:8080",
                cert_path=None,
                key_path=None,
                require_cert=False,
            )

    def test_http_transport_init_partial_cert_config(self):
        """Test HTTPTransport raises error when only one certificate path is provided."""
        with pytest.raises(CertificateError, match="Both cert_path and key_path must be provided"):
            HTTPTransport(
                url="https://journal:8080",
                cert_path="/path/to/cert.pem",
                key_path=None,
            )

        with pytest.raises(CertificateError, match="Both cert_path and key_path must be provided"):
            HTTPTransport(
                url="https://journal:8080",
                cert_path=None,
                key_path="/path/to/key.pem",
            )

    def test_http_transport_init_cert_tuple_with_none(self):
        """Test HTTPTransport handles cert tuple with None values."""
        with pytest.raises(CertificateError, match="Both cert_path and key_path must be provided"):
            HTTPTransport(
                url="https://journal:8080",
                cert=(None, "/path/to/key.pem"),
            )

        with pytest.raises(CertificateError, match="Both cert_path and key_path must be provided"):
            HTTPTransport(
                url="https://journal:8080",
                cert=("/path/to/cert.pem", None),
            )


class TestHTTPTransportAppend:
    """Test HTTP transport append operations."""

    def test_http_transport_append_success(self):
        """Test successful append via HTTP transport."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {"temperature": 23.5},
        }

        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.append(event)

            assert isinstance(result, AppendResult)
            assert result.offset == 42
            assert result.ingested_ts == "2026-01-08T10:15:30.456Z"
            assert result.status == "success"
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert call_args[0][0] == "https://journal:8080/v1/append"
            assert call_args[1]["json"] == event
            assert "Content-Type" in call_args[1]["headers"]

    def test_http_transport_append_with_idempotency_key(self):
        """Test append with idempotency key."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 100,
            "ingested_ts": "2026-01-08T10:15:30.789Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.append(event, idempotency_key="key-123")

            assert result.offset == 100
            call_args = mock_client.post.call_args
            assert call_args[1]["headers"]["Idempotency-Key"] == "key-123"

    def test_http_transport_append_durable_ack_required(self):
        """Test that append() only returns AppendResult after durable ack."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        # Valid response with all required fields
        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            result = transport.append(event)

            # Only returns after we have offset and ingested_ts (durable ack)
            assert isinstance(result, AppendResult)
            assert result.offset == 42
            assert result.ingested_ts == "2026-01-08T10:15:30.456Z"
            assert result.status == "success"

    def test_http_transport_append_missing_offset_raises_error(self):
        """Test that missing offset in response raises error (no silent drop)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        # Response missing required 'offset' field
        mock_response = Mock()
        mock_response.json.return_value = {
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(Exception) as exc_info:
                transport.append(event)
            assert "missing required field 'offset'" in str(exc_info.value)

    def test_http_transport_append_missing_ingested_ts_raises_error(self):
        """Test that missing ingested_ts in response raises error (no silent drop)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        # Response missing required 'ingested_ts' field
        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "status": "success",
        }
        mock_response.status_code = 200

        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            with pytest.raises(Exception) as exc_info:
                transport.append(event)
            assert "missing required field 'ingested_ts'" in str(exc_info.value)


class TestHTTPTransportContextManager:
    """Test HTTPTransport context manager and resource management."""

    def test_http_transport_context_manager(self):
        """Test HTTPTransport as a context manager."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            with HTTPTransport(url="https://journal:8080") as transport:
                assert transport is not None

            mock_client.close.assert_called_once()

    def test_http_transport_close(self):
        """Test HTTPTransport close method."""
        with patch("httpx.Client") as mock_client_class:
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            transport = HTTPTransport(url="https://journal:8080")
            transport.close()

            mock_client.close.assert_called_once()


class TestHTTPTransportServiceAccount:
    """Test HTTPTransport ServiceAccount token support."""

    def test_service_account_token_read_success(self):
        """Test reading ServiceAccount token from Kubernetes mount point."""
        test_token = "test-jwt-token-12345"

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "token"
            token_path.write_text(test_token)

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                token = transport._auth_manager.get_token()

                assert token == test_token
                assert transport._auth_manager._token == test_token

    def test_service_account_token_cached(self):
        """Test that ServiceAccount token is cached after first read."""
        test_token = "test-jwt-token-12345"

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "token"
            token_path.write_text(test_token)

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                token1 = transport._auth_manager.get_token()
                # Modify the file to verify caching
                token_path.write_text("different-token")
                token2 = transport._auth_manager.get_token()

                assert token1 == test_token
                assert token2 == test_token  # Should return cached value
                assert token1 == token2

    def test_service_account_token_not_found(self):
        """Test handling when ServiceAccount token is not found."""
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "nonexistent" / "token"

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                token = transport._auth_manager.get_token()

                assert token is None
                assert transport._auth_manager._token is None

    def test_service_account_token_read_error(self):
        """Test handling when reading ServiceAccount token fails."""
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "token"
            # Create a directory instead of a file to cause read error
            token_path.mkdir(parents=True, exist_ok=True)

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                token = transport._auth_manager.get_token()

                assert token is None

    def test_auth_headers_with_token(self):
        """Test auth headers include Authorization when token is available."""
        test_token = "test-jwt-token-12345"

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "token"
            token_path.write_text(test_token)

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                headers = transport._auth_manager.get_auth_headers()

                assert "Authorization" in headers
                assert headers["Authorization"] == f"Bearer {test_token}"

    def test_auth_headers_without_token(self):
        """Test auth headers are empty when token is not available."""
        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "nonexistent" / "token"

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                headers = transport._auth_manager.get_auth_headers()

                assert headers == {}

    def test_append_includes_auth_header(self):
        """Test that append() includes Authorization header when token is available."""
        test_token = "test-jwt-token-12345"
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "token"
            token_path.write_text(test_token)

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client.post.return_value = mock_response
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                transport.append(event)

                call_args = mock_client.post.call_args
                headers = call_args[1]["headers"]
                assert "Authorization" in headers
                assert headers["Authorization"] == f"Bearer {test_token}"

    def test_append_without_token(self):
        """Test that append() works without token (no Authorization header)."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "test-adapter",
            "interface": "test",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {},
        }

        mock_response = Mock()
        mock_response.json.return_value = {
            "offset": 42,
            "ingested_ts": "2026-01-08T10:15:30.456Z",
            "status": "success",
        }
        mock_response.status_code = 200

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "nonexistent" / "token"

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client.post.return_value = mock_response
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                result = transport.append(event)

                assert result.offset == 42
                call_args = mock_client.post.call_args
                headers = call_args[1]["headers"]
                assert "Authorization" not in headers

    def test_get_backpressure_state_includes_auth_header(self):
        """Test get_backpressure_state() includes Authorization header when token available."""
        test_token = "test-jwt-token-12345"

        mock_response = Mock()
        mock_response.json.return_value = {"state": "OK"}
        mock_response.status_code = 200

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "token"
            token_path.write_text(test_token)

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client.get.return_value = mock_response
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                transport.get_backpressure_state()

                call_args = mock_client.get.call_args
                headers = call_args[1]["headers"]
                assert "Authorization" in headers
                assert headers["Authorization"] == f"Bearer {test_token}"

    def test_get_backpressure_state_without_token(self):
        """Test that get_backpressure_state() works without token."""
        mock_response = Mock()
        mock_response.json.return_value = {"state": "OK"}
        mock_response.status_code = 200

        with tempfile.TemporaryDirectory() as tmpdir:
            token_path = Path(tmpdir) / "nonexistent" / "token"

            with (
                patch("httpx.Client") as mock_client_class,
                patch("edgeworks_sdk.helpers.auth.KUBERNETES_TOKEN_PATH", token_path),
            ):
                mock_client = Mock()
                mock_client.get.return_value = mock_response
                mock_client_class.return_value = mock_client

                transport = HTTPTransport(url="https://journal:8080")
                state = transport.get_backpressure_state()

                assert state.value == "OK"
                call_args = mock_client.get.call_args
                headers = call_args[1]["headers"]
                assert "Authorization" not in headers


