"""Tests for convenience functions."""

import os
from datetime import datetime
from unittest.mock import patch

from edgeworks_sdk import create_client, create_event
from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.transports.http import HTTPTransport


class TestCreateClient:
    """Tests for create_client convenience function."""

    def test_create_client_with_defaults(self):
        """Test creating client with default values."""
        client = create_client()
        assert isinstance(client, JournalClient)
        assert isinstance(client._transport, HTTPTransport)
        assert client._transport._url == "http://localhost:8080"

    def test_create_client_with_explicit_url(self):
        """Test creating client with explicit URL."""
        client = create_client(journal_url="https://journal:8080")
        assert isinstance(client, JournalClient)
        assert client._transport._url == "https://journal:8080"

    def test_create_client_with_environment_variables(self):
        """Test creating client with environment variables."""
        with patch.dict(
            os.environ,
            {
                "EDGEWORKS_JOURNAL_URL": "https://journal:8080",
                "EDGEWORKS_ADAPTER_ID": "test-adapter",
                "EDGEWORKS_EDGE_ID": "test-edge",
                "EDGEWORKS_DEVICE_ID": "test-device",
            },
        ):
            client = create_client()
            assert client._transport._url == "https://journal:8080"
            assert client._logger.adapter_id == "test-adapter"
            assert client._logger.edge_id == "test-edge"
            assert client._logger.device_id == "test-device"

    def test_create_client_with_explicit_overrides(self):
        """Test that explicit parameters override environment variables."""
        with patch.dict(os.environ, {"EDGEWORKS_JOURNAL_URL": "https://journal:8080"}):
            client = create_client(journal_url="https://custom:9090")
            assert client._transport._url == "https://custom:9090"

    def test_create_client_with_certificates(self):
        """Test creating client with mTLS certificates."""
        # Mock certificate validation and httpx.Client to avoid file system dependency
        with (
            patch("edgeworks_sdk.transports.http.validate_certificates"),
            patch("edgeworks_sdk.transports.http.httpx.Client"),
        ):
            client = create_client(
                journal_url="https://journal:8080",
                cert_path="/path/to/cert.pem",
                key_path="/path/to/key.pem",
                verify="/path/to/ca.pem",
            )
            assert isinstance(client, JournalClient)
            # Verify that certificate paths are passed to transport
            assert client._transport._verify == "/path/to/ca.pem"

    def test_create_client_with_ca_from_env(self):
        """Test creating client with CA path from environment variable."""
        # Mock httpx.Client to avoid file system dependency
        with (
            patch("edgeworks_sdk.transports.http.httpx.Client"),
            patch.dict(os.environ, {"EDGEWORKS_CA_PATH": "/path/to/ca.pem"}),
        ):
            client = create_client()
            # When EDGEWORKS_CA_PATH is set, verify should use that path
            assert client._transport._verify == "/path/to/ca.pem"


class TestCreateEvent:
    """Tests for create_event convenience function."""

    def test_create_event_minimal(self):
        """Test creating event with minimal required fields."""
        event = create_event(
            edge_id="edge-01",
            device_id="device-123",
            adapter_id="opcua-adapter",
            interface="opcua",
            event_type="telemetry",
            payload={"temperature": 23.5},
        )

        assert event["edge_id"] == "edge-01"
        assert event["device_id"] == "device-123"
        assert event["adapter_id"] == "opcua-adapter"
        assert event["interface"] == "opcua"
        assert event["event_type"] == "telemetry"
        assert event["schema_version"] == "1.0"
        assert event["payload"] == {"temperature": 23.5}
        assert "observed_ts" in event
        assert isinstance(event["observed_ts"], str)

    def test_create_event_with_observed_ts(self):
        """Test creating event with explicit observed_ts."""
        observed_ts = "2026-01-08T10:15:30.123Z"
        event = create_event(
            edge_id="edge-01",
            device_id="device-123",
            adapter_id="opcua-adapter",
            interface="opcua",
            event_type="telemetry",
            payload={"temperature": 23.5},
            observed_ts=observed_ts,
        )

        assert event["observed_ts"] == observed_ts

    def test_create_event_with_trace(self):
        """Test creating event with trace context."""
        trace = {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7",
            "trace_flags": "01",
        }
        event = create_event(
            edge_id="edge-01",
            device_id="device-123",
            adapter_id="opcua-adapter",
            interface="opcua",
            event_type="telemetry",
            payload={"temperature": 23.5},
            trace=trace,
        )

        assert event["trace"] == trace

    def test_create_event_with_custom_schema_version(self):
        """Test creating event with custom schema version."""
        event = create_event(
            edge_id="edge-01",
            device_id="device-123",
            adapter_id="opcua-adapter",
            interface="opcua",
            event_type="telemetry",
            payload={"temperature": 23.5},
            schema_version="2.0",
        )

        assert event["schema_version"] == "2.0"

    def test_create_event_observed_ts_format(self):
        """Test that observed_ts is in ISO format when auto-generated."""
        event = create_event(
            edge_id="edge-01",
            device_id="device-123",
            adapter_id="opcua-adapter",
            interface="opcua",
            event_type="telemetry",
            payload={"temperature": 23.5},
        )

        # Should be valid ISO format
        datetime.fromisoformat(event["observed_ts"].replace("Z", "+00:00"))

    def test_create_event_without_trace(self):
        """Test that trace is not included when not provided."""
        event = create_event(
            edge_id="edge-01",
            device_id="device-123",
            adapter_id="opcua-adapter",
            interface="opcua",
            event_type="telemetry",
            payload={"temperature": 23.5},
        )

        assert "trace" not in event
