"""Certificate management for mTLS client support.

This module provides certificate validation for mTLS client authentication.
Certificates are loaded from file paths (typically mounted from Kubernetes secrets).
Certificate generation and rotation are handled by cert-manager.

The SDK validates that certificates are properly formatted and match before use.
Actual certificate chain validation happens during the TLS handshake with the Event Journal.
"""

import logging
import ssl
from pathlib import Path

logger = logging.getLogger(__name__)


class CertificateError(Exception):
    """Raised when certificate loading or validation fails."""

    pass


def validate_certificates(cert_path: str, key_path: str) -> None:
    """Validate that certificate files are properly formatted and match.

    This function validates:
    - Certificate file exists and is readable
    - Key file exists and is readable
    - Certificate is valid PEM format
    - Key is valid PEM format
    - Certificate and key match (they're a pair)

    Args:
        cert_path: Path to the client certificate file (from Kubernetes secret).
        key_path: Path to the client private key file (from Kubernetes secret).

    Raises:
        CertificateError: If certificates are missing, unreadable, invalid format,
            or don't match.
    """
    # Check for None or empty strings
    if not cert_path or not key_path:
        raise CertificateError(
            "Client certificate and key paths are required for mTLS. "
            "Set cert_path and key_path when creating HTTPTransport."
        )

    # Check if certificate file exists and is readable
    cert_file = Path(cert_path)
    if not cert_file.exists():
        raise CertificateError(
            f"Client certificate file not found: {cert_path}. "
            "The SDK refuses to start without valid identity configuration."
        )
    if not cert_file.is_file():
        raise CertificateError(
            f"Client certificate path is not a file: {cert_path}."
        )

    # Check if key file exists and is readable
    key_file = Path(key_path)
    if not key_file.exists():
        raise CertificateError(
            f"Client private key file not found: {key_path}. "
            "The SDK refuses to start without valid identity configuration."
        )
    if not key_file.is_file():
        raise CertificateError(
            f"Client private key path is not a file: {key_path}."
        )

    # Validate certificate and key format and that they match
    try:
        # Create SSL context and load certificate chain
        # This validates:
        # - Certificate is valid PEM format
        # - Key is valid PEM format
        # - Certificate and key match (they're a pair)
        context = ssl.create_default_context()
        context.load_cert_chain(cert_path, key_path)
    except ssl.SSLError as e:
        raise CertificateError(
            f"Invalid certificate or key format, or they don't match: {e}. "
            f"cert={cert_path}, key={key_path}"
        ) from e
    except OSError as e:
        raise CertificateError(
            f"Failed to read certificate files: {e}. "
            f"cert={cert_path}, key={key_path}"
        ) from e

    logger.info(
        f"Validated client certificates: cert={cert_path}, key={key_path}"
    )
