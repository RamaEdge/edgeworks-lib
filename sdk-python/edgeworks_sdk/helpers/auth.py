"""Authentication helpers for the EdgeWorks Adapter SDK.

This module provides utilities for handling authentication, including
Kubernetes ServiceAccount token support.
"""

import logging
from pathlib import Path

# Standard path where Kubernetes mounts ServiceAccount token
KUBERNETES_TOKEN_PATH = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")

logger = logging.getLogger(__name__)


class ServiceAccountTokenManager:
    """Manages Kubernetes ServiceAccount token reading and caching.

    This class handles reading ServiceAccount tokens from the standard
    Kubernetes mount point and caching them for reuse.
    """

    def __init__(self):
        """Initialize the token manager."""
        self._token: str | None = None

    def get_token(self) -> str | None:
        """Get ServiceAccount token from Kubernetes mount point.

        Returns:
            JWT token string, or None if token cannot be read
        """
        if self._token:
            return self._token

        try:
            if KUBERNETES_TOKEN_PATH.exists():
                self._token = KUBERNETES_TOKEN_PATH.read_text().strip()
                logger.debug("Loaded ServiceAccount token from Kubernetes mount")
                return self._token
            else:
                logger.debug(
                    f"ServiceAccount token not found at {KUBERNETES_TOKEN_PATH}. "
                    "Running outside Kubernetes or token not mounted."
                )
                return None
        except Exception as e:
            logger.warning(f"Failed to read ServiceAccount token: {e}")
            return None

    def get_auth_headers(self) -> dict[str, str]:
        """Get authentication headers for requests.

        Returns:
            Dictionary with Authorization header if token is available
        """
        token = self.get_token()
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}
