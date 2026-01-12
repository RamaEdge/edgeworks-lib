"""Secrets helper for the EdgeWorks Adapter SDK.

This module provides utilities for reading secrets from Kubernetes-mounted
secret files. Secrets are typically mounted as files in the pod filesystem
from Kubernetes Secret resources.

Example:
    >>> from edgeworks_sdk.helpers.secrets import read_secret
    >>> api_key = read_secret("/etc/secrets/api-key")
    >>> if api_key:
    ...     # Use the secret
    ...     pass
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class SecretError(Exception):
    """Raised when a secret cannot be read or is invalid."""

    pass


def read_secret(secret_path: str | Path, *, strip: bool = True) -> str | None:
    """Read a secret from a file path (typically mounted from Kubernetes Secret).

    This function reads secrets from file paths where Kubernetes mounts Secret
    resources. Secrets are typically mounted as files in the pod filesystem.

    Args:
        secret_path: Path to the secret file (e.g., "/etc/secrets/api-key").
        strip: Whether to strip whitespace from the secret value. Defaults to True.

    Returns:
        Secret value as a string, or None if the secret file does not exist
        or cannot be read. Returns None (not raises) to allow graceful handling
        when secrets are optional.

    Raises:
        SecretError: If the secret file exists but cannot be read (permission
            denied, invalid encoding, etc.). This indicates a configuration
            problem that should be fixed.

    Example:
        >>> # Read a required API key
        >>> api_key = read_secret("/etc/secrets/api-key")
        >>> if not api_key:
        ...     raise ValueError("API key secret not found")
        >>> # Use the API key
        >>> headers = {"Authorization": f"Bearer {api_key}"}

        >>> # Read an optional secret
        >>> optional_token = read_secret("/etc/secrets/optional-token")
        >>> if optional_token:
        ...     # Use the token
        ...     pass
    """
    path = Path(secret_path)

    try:
        if not path.exists():
            logger.debug(
                f"Secret file not found at {path}. Secret may not be mounted or may be optional."
            )
            return None

        if not path.is_file():
            logger.warning(f"Secret path {path} exists but is not a file")
            return None

        # Read the secret
        secret_value = path.read_text(encoding="utf-8")
        if strip:
            secret_value = secret_value.strip()

        logger.debug(f"Successfully read secret from {path}")
        return secret_value

    except PermissionError as e:
        error_msg = f"Permission denied reading secret from {path}: {e}"
        logger.error(error_msg)
        raise SecretError(error_msg) from e
    except UnicodeDecodeError as e:
        error_msg = f"Invalid encoding in secret file {path}: {e}"
        logger.error(error_msg)
        raise SecretError(error_msg) from e
    except Exception as e:
        error_msg = f"Failed to read secret from {path}: {e}"
        logger.error(error_msg)
        raise SecretError(error_msg) from e


def read_secret_required(secret_path: str | Path, *, strip: bool = True) -> str:
    """Read a required secret from a file path.

    This is a convenience function that raises an exception if the secret
    cannot be read, making it clear that the secret is required.

    Args:
        secret_path: Path to the secret file (e.g., "/etc/secrets/api-key").
        strip: Whether to strip whitespace from the secret value. Defaults to True.

    Returns:
        Secret value as a string.

    Raises:
        SecretError: If the secret file does not exist or cannot be read.
            This indicates a configuration problem that must be fixed.

    Example:
        >>> # Read a required API key (raises if missing)
        >>> api_key = read_secret_required("/etc/secrets/api-key")
        >>> headers = {"Authorization": f"Bearer {api_key}"}
    """
    secret = read_secret(secret_path, strip=strip)
    if secret is None:
        raise SecretError(
            f"Required secret not found at {secret_path}. Ensure the secret is mounted in the pod."
        )
    return secret
