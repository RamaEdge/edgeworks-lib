"""Configuration constants for the EdgeWorks Adapter SDK.

This module defines all default configuration values used throughout the SDK.
All constants should be defined here to ensure consistency and easy maintenance.

All constants can be overridden by adapters when creating SDK instances.
See docs/sdk/usage.md for detailed usage examples and configuration guidance.
"""

# JournalClient configuration constants
DEFAULT_MAX_RETRIES: int = 2
"""Default maximum number of retry attempts for transient failures.

This means up to 3 total attempts (initial + 2 retries).
Set to 0 to disable retries.
"""

DEFAULT_MAX_BLOCK_TIME: float = 300.0
"""Default maximum time in seconds to block when backpressure is active.

When backpressure is detected, append() will wait and retry until the
backpressure clears or this time limit is reached. Defaults to 300.0 (5 minutes).
"""

DEFAULT_BLOCK_RETRY_INTERVAL: float = 1.0
"""Default interval in seconds between backpressure state checks when blocking.

This determines how frequently the SDK checks if backpressure has cleared
while blocking. Defaults to 1.0 second.
"""

BACKOFF_BASE: int = 2
"""Base value for exponential backoff calculation.

Used in the formula: backoff_seconds = BACKOFF_BASE ** attempt
This results in backoff delays of 1s, 2s, 4s, 8s, etc.
"""

# HTTPTransport configuration constants
DEFAULT_TIMEOUT: float = 30.0
"""Default overall request timeout in seconds for HTTP transport.

This is used as a fallback if specific timeouts are not set.
"""

DEFAULT_CONNECT_TIMEOUT: float = 10.0
"""Default timeout for establishing a connection in seconds."""

DEFAULT_READ_TIMEOUT: float = 30.0
"""Default timeout for reading response data in seconds."""

DEFAULT_WRITE_TIMEOUT: float = 30.0
"""Default timeout for sending request data in seconds."""

DEFAULT_POOL_TIMEOUT: float = 5.0
"""Default timeout for acquiring a connection from the pool in seconds."""

DEFAULT_MAX_CONNECTIONS: int = 100
"""Default maximum number of connections in the HTTP connection pool."""

DEFAULT_MAX_KEEPALIVE_CONNECTIONS: int = 20
"""Default maximum number of keepalive connections in the pool."""

DEFAULT_KEEPALIVE_EXPIRY: float = 5.0
"""Default time in seconds to keep idle connections alive."""

# Throttle helper configuration constants
DEFAULT_THROTTLE_DELAY_OK: float = 0.0
"""Default delay when backpressure state is OK (no throttling)."""

DEFAULT_THROTTLE_DELAY_BACKPRESSURE: float = 1.0
"""Default delay when BACKPRESSURE_ACTIVE (slow down polling)."""

DEFAULT_THROTTLE_DELAY_DISK_PRESSURE: float = 5.0
"""Default delay when DISK_PRESSURE (significantly reduce ingest rate)."""

DEFAULT_THROTTLE_DELAY_UNAVAILABLE: float = 10.0
"""Default delay when JOURNAL_UNAVAILABLE (pause operations)."""

# Probes server configuration constants
DEFAULT_PROBES_ENABLED: bool = False
"""Default whether HTTP probes server is enabled.

Set to True to enable /healthz and /readyz endpoints for Kubernetes probes.
"""

DEFAULT_PROBES_PORT: int = 8080
"""Default port for the HTTP probes server."""

DEFAULT_PROBES_HOST: str = "0.0.0.0"
"""Default host to bind the HTTP probes server to (all interfaces)."""
