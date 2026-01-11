"""Optional HTTP probes for Kubernetes health and readiness checks.

This module provides optional `/healthz` and `/readyz` HTTP endpoints that
can be enabled for Kubernetes liveness and readiness probes.

The probes server runs in a separate thread and can be started/stopped
independently of the main adapter logic.
"""

import http.server
import socketserver
import threading
from collections.abc import Callable

from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.helpers.logging import CorrelationLoggerAdapter, get_logger
from edgeworks_sdk.models.backpressure import BackpressureState


class ProbesHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP request handler for health and readiness probes."""

    def __init__(
        self,
        *args,
        health_check: Callable[[], bool] | None = None,
        ready_check: Callable[[], bool] | None = None,
        logger: CorrelationLoggerAdapter | None = None,
        **kwargs,
    ):
        """Initialize the probes handler.

        Args:
            health_check: Optional function that returns True if healthy.
                If None, always returns healthy.
            ready_check: Optional function that returns True if ready.
                If None, always returns ready.
            logger: Optional logger instance to use. If None, creates a new one.
        """
        self._health_check = health_check or (lambda: True)
        self._ready_check = ready_check or (lambda: True)
        self._logger = logger or get_logger(__name__)
        super().__init__(*args, **kwargs)

    def do_GET(self):
        """Handle GET requests for /healthz and /readyz endpoints."""
        if self.path == "/healthz":
            self._handle_health()
        elif self.path == "/readyz":
            self._handle_ready()
        else:
            self._send_response(404, "Not Found")

    def _handle_health(self):
        """Handle /healthz endpoint - checks if the adapter is alive."""
        try:
            if self._health_check():
                self._send_response(200, "OK")
            else:
                self._send_response(503, "Service Unavailable")
        except Exception as e:
            self._logger.error(f"Health check failed: {e}", exc_info=True)
            self._send_response(503, "Service Unavailable")

    def _handle_ready(self):
        """Handle /readyz endpoint - checks if the adapter is ready."""
        try:
            if self._ready_check():
                self._send_response(200, "OK")
            else:
                self._send_response(503, "Service Unavailable")
        except Exception as e:
            self._logger.error(f"Readiness check failed: {e}", exc_info=True)
            self._send_response(503, "Service Unavailable")

    def _send_response(self, status_code: int, message: str):
        """Send HTTP response with status code and message."""
        self.send_response(status_code)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(message.encode("utf-8"))

    def log_message(self, format, *args):
        """Override to use logger instead of stderr."""
        self._logger.debug(f"{self.address_string()} - {format % args}")


class ProbesServer:
    """HTTP server for health and readiness probes.

    This server provides optional `/healthz` and `/readyz` endpoints that
    can be used by Kubernetes for liveness and readiness probes.

    The server runs in a separate thread and can be started/stopped
    independently of the main adapter logic.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.probes import ProbesServer
        >>> from edgeworks_sdk.transports import HTTPTransport
        >>>
        >>> transport = HTTPTransport(url="https://journal:8080")
        >>> client = JournalClient(transport=transport)
        >>>
        >>> # Create probes server with client
        >>> server = ProbesServer(client=client, port=8080)
        >>>
        >>> # Start the server
        >>> server.start()
        >>>
        >>> # ... adapter logic ...
        >>>
        >>> # Stop the server
        >>> server.stop()
    """

    def __init__(
        self,
        client: JournalClient | None = None,
        *,
        port: int = 8080,
        host: str = "0.0.0.0",
        health_check: Callable[[], bool] | None = None,
        ready_check: Callable[[], bool] | None = None,
        edge_id: str | None = None,
        device_id: str | None = None,
        adapter_id: str | None = None,
    ):
        """Initialize the probes server.

        Args:
            client: Optional JournalClient to check readiness state.
                If provided, `/readyz` will check if backpressure state is OK.
            port: Port to listen on. Defaults to 8080.
            host: Host to bind to. Defaults to "0.0.0.0" (all interfaces).
            health_check: Optional custom health check function.
                If None, always returns healthy.
            ready_check: Optional custom readiness check function.
                If None and client is provided, checks backpressure state.
                If None and client is not provided, always returns ready.
            edge_id: Optional edge ID to include in log records.
            device_id: Optional device ID to include in log records.
            adapter_id: Optional adapter ID to include in log records.
        """
        self._client = client
        self._port = port
        self._host = host
        self._health_check = health_check
        self._ready_check = ready_check
        self._server: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._logger = get_logger(
            __name__, edge_id=edge_id, device_id=device_id, adapter_id=adapter_id
        )

    def _create_ready_check(self) -> Callable[[], bool]:
        """Create readiness check function."""
        if self._ready_check:
            return self._ready_check

        if self._client:
            # Check if JournalClient backpressure state is OK
            def check_ready() -> bool:
                try:
                    state = self._client.get_backpressure_state()
                    return state == BackpressureState.OK
                except Exception as e:
                    self._logger.warning(f"Readiness check failed: {e}")
                    return False

            return check_ready

        # No client and no custom check - always ready
        return lambda: True

    def start(self):
        """Start the probes server in a separate thread."""
        if self._running:
            self._logger.warning("Probes server is already running")
            return

        def handler_factory(*args, **kwargs):
            return ProbesHandler(
                *args,
                health_check=self._health_check,
                ready_check=self._create_ready_check(),
                logger=self._logger,
                **kwargs,
            )

        try:
            self._server = socketserver.TCPServer((self._host, self._port), handler_factory)
            self._server.allow_reuse_address = True
        except OSError as e:
            self._logger.error(f"Failed to start probes server on {self._host}:{self._port}: {e}")
            raise

        def run_server():
            self._logger.info(f"Starting probes server on {self._host}:{self._port}")
            self._running = True
            try:
                self._server.serve_forever()
            except Exception as e:
                self._logger.error(f"Probes server error: {e}", exc_info=True)
            finally:
                self._running = False

        self._thread = threading.Thread(target=run_server, daemon=True)
        self._thread.start()
        self._logger.info("Probes server started")

    def stop(self):
        """Stop the probes server."""
        if not self._running:
            self._logger.warning("Probes server is not running")
            return

        if self._server:
            self._logger.info("Stopping probes server")
            self._server.shutdown()
            self._server.server_close()
            self._server = None

        if self._thread:
            self._thread.join(timeout=5.0)
            self._thread = None

        self._running = False
        self._logger.info("Probes server stopped")

    def is_running(self) -> bool:
        """Check if the probes server is running."""
        return self._running
