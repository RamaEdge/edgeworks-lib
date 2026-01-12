"""Tests for certificate validation and mTLS client support."""

import os
import tempfile
from pathlib import Path

import pytest

from edgeworks_sdk.core.exceptions import MisconfigError
from edgeworks_sdk.helpers.certificates import CertificateError, validate_certificates


class TestValidateCertificates:
    """Test certificate validation functionality."""

    def test_certificate_error_is_misconfig_error(self):
        """Test that CertificateError is a subclass of MisconfigError."""
        assert issubclass(CertificateError, MisconfigError)
        # Verify that raising CertificateError can be caught as MisconfigError
        with pytest.raises(MisconfigError):
            raise CertificateError("Test error")

    def test_validate_certificates_missing_both_paths(self):
        """Test validate_certificates() raises error when both paths are missing."""
        with pytest.raises(CertificateError, match="Client certificate and key paths are required"):
            validate_certificates(None, None)

    def test_validate_certificates_empty_paths(self):
        """Test validate_certificates() raises error when paths are empty strings."""
        with pytest.raises(CertificateError, match="Client certificate and key paths are required"):
            validate_certificates("", "")

    def test_validate_certificates_missing_cert_file(self):
        """Test validate_certificates() raises error when certificate file is missing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "nonexistent_cert.pem")
            key_path = os.path.join(tmpdir, "key.pem")

            # Create a dummy key file
            dummy_key = "-----BEGIN PRIVATE KEY-----\ndummy\n-----END PRIVATE KEY-----\n"
            Path(key_path).write_text(dummy_key)

            with pytest.raises(CertificateError, match="Client certificate file not found"):
                validate_certificates(cert_path, key_path)

    def test_validate_certificates_missing_key_file(self):
        """Test validate_certificates() raises error when key file is missing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "cert.pem")
            key_path = os.path.join(tmpdir, "nonexistent_key.pem")

            # Create a dummy cert file
            dummy_cert = "-----BEGIN CERTIFICATE-----\ndummy\n-----END CERTIFICATE-----\n"
            Path(cert_path).write_text(dummy_cert)

            with pytest.raises(CertificateError, match="Client private key file not found"):
                validate_certificates(cert_path, key_path)

    def test_validate_certificates_invalid_format(self):
        """Test validate_certificates() raises error for invalid certificate format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "cert.pem")
            key_path = os.path.join(tmpdir, "key.pem")

            # Write invalid certificate content
            Path(cert_path).write_text("not a valid certificate")
            Path(key_path).write_text("not a valid key")

            with pytest.raises(CertificateError, match="Invalid certificate or key format"):
                validate_certificates(cert_path, key_path)

    def test_validate_certificates_mismatched_cert_and_key(self):
        """Test validate_certificates() raises error when cert and key don't match."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "cert.pem")
            key_path = os.path.join(tmpdir, "key.pem")

            # Generate a self-signed certificate and key
            # Then use a different key that doesn't match
            try:
                # Try to create a valid cert/key pair using openssl if available
                import subprocess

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

                # Create a different key that doesn't match the cert
                subprocess.run(
                    [
                        "openssl",
                        "genrsa",
                        "-out",
                        key_path,
                        "2048",
                    ],
                    check=True,
                    capture_output=True,
                    timeout=5,
                )

                with pytest.raises(CertificateError, match="Invalid certificate or key format"):
                    validate_certificates(cert_path, key_path)
            except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
                # Skip test if openssl is not available
                pytest.skip("openssl not available for generating test certificates")

    def test_validate_certificates_valid_pair(self):
        """Test validate_certificates() succeeds with valid matching cert and key."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cert_path = os.path.join(tmpdir, "cert.pem")
            key_path = os.path.join(tmpdir, "key.pem")

            try:
                # Generate a valid self-signed certificate and key
                import subprocess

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

                # Should not raise
                validate_certificates(cert_path, key_path)
            except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
                # Skip test if openssl is not available
                pytest.skip("openssl not available for generating test certificates")
