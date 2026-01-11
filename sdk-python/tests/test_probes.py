"""Tests for HTTP probes module."""

import time
from unittest.mock import MagicMock, patch

import pytest

from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.helpers.probes import ProbesHandler, ProbesServer
from edgeworks_sdk.models.backpressure import BackpressureState
from edgeworks_sdk.transports import HTTPTransport


class TestProbesHandler:
    """Test ProbesHandler HTTP request handler."""

    def test_healthz_always_healthy(self):
        """Test /healthz endpoint returns 200 when health check passes."""
        # Create handler using patch to avoid socket initialization
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
                health_check=lambda: True,
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler._handle_health()

            handler.send_response.assert_called_once_with(200)
            handler.send_header.assert_called_once_with("Content-Type", "text/plain")
            handler.end_headers.assert_called_once()
            handler.wfile.write.assert_called_once_with(b"OK")

    def test_healthz_unhealthy(self):
        """Test /healthz endpoint returns 503 when health check fails."""
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
                health_check=lambda: False,
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler._handle_health()

            handler.send_response.assert_called_once_with(503)
            handler.wfile.write.assert_called_once_with(b"Service Unavailable")

    def test_readyz_ready(self):
        """Test /readyz endpoint returns 200 when ready check passes."""
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
                ready_check=lambda: True,
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler._handle_ready()

            handler.send_response.assert_called_once_with(200)
            handler.wfile.write.assert_called_once_with(b"OK")

    def test_readyz_not_ready(self):
        """Test /readyz endpoint returns 503 when ready check fails."""
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
                ready_check=lambda: False,
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler._handle_ready()

            handler.send_response.assert_called_once_with(503)
            handler.wfile.write.assert_called_once_with(b"Service Unavailable")

    def test_healthz_handles_exception(self):
        """Test /healthz endpoint handles exceptions gracefully."""
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            def failing_check():
                raise Exception("Test error")

            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
                health_check=failing_check,
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler._handle_health()

            handler.send_response.assert_called_once_with(503)

    def test_readyz_handles_exception(self):
        """Test /readyz endpoint handles exceptions gracefully."""
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            def failing_check():
                raise Exception("Test error")

            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
                ready_check=failing_check,
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler._handle_ready()

            handler.send_response.assert_called_once_with(503)

    def test_unknown_path_returns_404(self):
        """Test unknown paths return 404."""
        with patch("edgeworks_sdk.helpers.probes.http.server.SimpleHTTPRequestHandler.__init__"):
            handler = ProbesHandler(
                MagicMock(),
                ("127.0.0.1", 12345),
                MagicMock(),
            )

            handler.send_response = MagicMock()
            handler.send_header = MagicMock()
            handler.end_headers = MagicMock()
            handler.wfile = MagicMock()
            handler.wfile.write = MagicMock()

            handler.path = "/unknown"
            handler.do_GET()

            handler.send_response.assert_called_once_with(404)
            handler.wfile.write.assert_called_once_with(b"Not Found")


class TestProbesServer:
    """Test ProbesServer HTTP server."""

    def test_init_without_client(self):
        """Test ProbesServer initialization without client."""
        server = ProbesServer(port=8080)
        assert server._client is None
        assert server._port == 8080
        assert server._host == "0.0.0.0"
        assert not server.is_running()

    def test_init_with_client(self):
        """Test ProbesServer initialization with client."""
        transport = HTTPTransport(url="https://journal:8080")
        client = JournalClient(transport=transport)
        server = ProbesServer(client=client, port=9090, host="127.0.0.1")
        assert server._client == client
        assert server._port == 9090
        assert server._host == "127.0.0.1"
        assert not server.is_running()

    def test_init_with_custom_checks(self):
        """Test ProbesServer initialization with custom check functions."""
        def health_check():
            return True

        def ready_check():
            return True

        server = ProbesServer(
            health_check=health_check, ready_check=ready_check, port=8080
        )
        assert server._health_check == health_check
        assert server._ready_check == ready_check

    def test_start_stop(self):
        """Test starting and stopping the probes server."""
        server = ProbesServer(port=0)  # Use port 0 for automatic port assignment
        assert not server.is_running()

        server.start()
        # Give server time to start
        time.sleep(0.1)
        assert server.is_running()

        server.stop()
        # Give server time to stop
        time.sleep(0.1)
        assert not server.is_running()

    def test_start_already_running(self):
        """Test starting server when already running."""
        server = ProbesServer(port=0)
        server.start()
        time.sleep(0.1)

        # Should not raise error, just log warning
        server.start()
        assert server.is_running()

        server.stop()
        time.sleep(0.1)

    def test_stop_not_running(self):
        """Test stopping server when not running."""
        server = ProbesServer(port=0)
        # Should not raise error, just log warning
        server.stop()

    def test_ready_check_with_client_ok(self):
        """Test readiness check with client when backpressure is OK."""
        transport = HTTPTransport(url="https://journal:8080")
        client = JournalClient(transport=transport)
        server = ProbesServer(client=client, port=0)

        with patch.object(client, "get_backpressure_state", return_value=BackpressureState.OK):
            check = server._create_ready_check()
            assert check() is True

    def test_ready_check_with_client_not_ok(self):
        """Test readiness check with client when backpressure is not OK."""
        transport = HTTPTransport(url="https://journal:8080")
        client = JournalClient(transport=transport)
        server = ProbesServer(client=client, port=0)

        with patch.object(
            client, "get_backpressure_state", return_value=BackpressureState.JOURNAL_UNAVAILABLE
        ):
            check = server._create_ready_check()
            assert check() is False

    def test_ready_check_with_client_exception(self):
        """Test readiness check with client when exception occurs."""
        transport = HTTPTransport(url="https://journal:8080")
        client = JournalClient(transport=transport)
        server = ProbesServer(client=client, port=0)

        with patch.object(client, "get_backpressure_state", side_effect=Exception("Test error")):
            check = server._create_ready_check()
            assert check() is False

    def test_ready_check_without_client(self):
        """Test readiness check without client always returns True."""
        server = ProbesServer(port=0)
        check = server._create_ready_check()
        assert check() is True

    def test_ready_check_custom_function(self):
        """Test readiness check with custom function."""
        def custom_check():
            return False

        server = ProbesServer(ready_check=custom_check, port=0)
        check = server._create_ready_check()
        assert check() is False

    @pytest.mark.integration
    def test_healthz_endpoint_integration(self):
        """Integration test for /healthz endpoint."""
        server = ProbesServer(port=0)
        server.start()
        time.sleep(0.2)  # Give server time to start

        try:
            import http.client

            # Get the actual port from the server
            port = server._server.server_address[1]
            conn = http.client.HTTPConnection("localhost", port, timeout=1)
            conn.request("GET", "/healthz")
            response = conn.getresponse()
            assert response.status == 200
            assert response.read() == b"OK"
        finally:
            server.stop()
            time.sleep(0.1)

    @pytest.mark.integration
    def test_readyz_endpoint_integration(self):
        """Integration test for /readyz endpoint."""
        server = ProbesServer(port=0)
        server.start()
        time.sleep(0.2)  # Give server time to start

        try:
            import http.client

            port = server._server.server_address[1]
            conn = http.client.HTTPConnection("localhost", port, timeout=1)
            conn.request("GET", "/readyz")
            response = conn.getresponse()
            assert response.status == 200
            assert response.read() == b"OK"
        finally:
            server.stop()
            time.sleep(0.1)

    @pytest.mark.integration
    def test_readyz_with_client_integration(self):
        """Integration test for /readyz endpoint with client."""
        transport = HTTPTransport(url="https://journal:8080")
        client = JournalClient(transport=transport)
        server = ProbesServer(client=client, port=0)
        server.start()
        time.sleep(0.2)

        try:
            import http.client

            port = server._server.server_address[1]

            # Mock client to return OK
            with patch.object(client, "get_backpressure_state", return_value=BackpressureState.OK):
                conn = http.client.HTTPConnection("localhost", port, timeout=1)
                conn.request("GET", "/readyz")
                response = conn.getresponse()
                assert response.status == 200

            # Mock client to return not OK
            with patch.object(
                client, "get_backpressure_state", return_value=BackpressureState.JOURNAL_UNAVAILABLE
            ):
                conn = http.client.HTTPConnection("localhost", port, timeout=1)
                conn.request("GET", "/readyz")
                response = conn.getresponse()
                assert response.status == 503
        finally:
            server.stop()
            time.sleep(0.1)
