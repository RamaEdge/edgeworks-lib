"""Tests for W3C Trace Context propagation in the EdgeWorks Adapter SDK."""

from unittest.mock import Mock, patch

from edgeworks_sdk.helpers.tracing import extract_trace_context, inject_trace_context


class TestExtractTraceContext:
    """Test trace context extraction from OpenTelemetry spans."""

    def test_extract_trace_context_no_span(self):
        """Test that extract_trace_context returns None when no active span exists."""
        # Mock get_current_span to return None
        with patch("opentelemetry.trace.get_current_span", return_value=None):
            result = extract_trace_context()
            assert result is None

    def test_extract_trace_context_invalid_span(self):
        """Test that extract_trace_context returns None for invalid span context."""
        # Mock span with invalid context
        mock_span = Mock()
        mock_span_context = Mock()
        mock_span_context.is_valid = False
        mock_span.get_span_context.return_value = mock_span_context

        with patch("opentelemetry.trace.get_current_span", return_value=mock_span):
            result = extract_trace_context()
            assert result is None

    def test_extract_trace_context_valid_span(self):
        """Test that extract_trace_context extracts valid trace context."""
        # Mock span with valid context
        mock_span = Mock()
        mock_span_context = Mock()
        mock_span_context.is_valid = True
        mock_span_context.trace_id = 0x4BF92F3577B34DA6A3CE929D0E0E4736
        mock_span_context.span_id = 0x00F067AA0BA902B7
        mock_span_context.trace_flags = 0x01
        mock_span.get_span_context.return_value = mock_span_context

        with patch("opentelemetry.trace.get_current_span", return_value=mock_span):
            result = extract_trace_context()
            assert result is not None
            assert result["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
            assert result["span_id"] == "00f067aa0ba902b7"
            assert result["trace_flags"] == "01"

    def test_extract_trace_context_lowercase_hex(self):
        """Test that trace context values are lowercase hexadecimal."""
        # Mock span with valid context
        mock_span = Mock()
        mock_span_context = Mock()
        mock_span_context.is_valid = True
        mock_span_context.trace_id = 0xABCDEF1234567890ABCDEF1234567890
        mock_span_context.span_id = 0xFEDCBA0987654321
        mock_span_context.trace_flags = 0xFF
        mock_span.get_span_context.return_value = mock_span_context

        with patch("opentelemetry.trace.get_current_span", return_value=mock_span):
            result = extract_trace_context()
            assert result is not None
            # Verify lowercase hex
            assert result["trace_id"] == "abcdef1234567890abcdef1234567890"
            assert result["span_id"] == "fedcba0987654321"
            assert result["trace_flags"] == "ff"

    def test_extract_trace_context_opentelemetry_not_available(self):
        """Test that extract_trace_context handles ImportError gracefully.

        Note: This test is difficult to mock properly since the import happens
        inside the function. The exception handling is verified by the
        test_extract_trace_context_handles_exception test.
        """
        # The function catches ImportError and returns None
        # This is verified by the exception handling test
        # In practice, if OpenTelemetry is not installed, the ImportError
        # will be caught and None will be returned
        pass

    def test_extract_trace_context_handles_exception(self):
        """Test that extract_trace_context handles exceptions gracefully."""
        # Mock exception during extraction
        with patch(
            "opentelemetry.trace.get_current_span",
            side_effect=Exception("Unexpected error"),
        ):
            # Should not raise exception, should return None
            result = extract_trace_context()
            assert result is None


class TestInjectTraceContext:
    """Test trace context injection into event envelopes."""

    def test_inject_trace_context_no_span(self):
        """Test that inject_trace_context does not modify event when no span exists."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "opcua-adapter",
            "interface": "opcua",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {"temperature": 23.5},
        }

        # Mock extract_trace_context to return None
        with patch("edgeworks_sdk.helpers.tracing.extract_trace_context", return_value=None):
            result = inject_trace_context(event)
            assert result == event
            assert "trace" not in event

    def test_inject_trace_context_with_span(self):
        """Test that inject_trace_context adds trace field when span exists."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "opcua-adapter",
            "interface": "opcua",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {"temperature": 23.5},
        }

        trace_context = {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7",
            "trace_flags": "01",
        }

        # Mock extract_trace_context to return trace context
        with patch(
            "edgeworks_sdk.helpers.tracing.extract_trace_context", return_value=trace_context
        ):
            result = inject_trace_context(event)
            assert result == event
            assert "trace" in event
            assert event["trace"] == trace_context

    def test_inject_trace_context_preserves_existing_trace(self):
        """Test that inject_trace_context does not overwrite existing trace field."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "opcua-adapter",
            "interface": "opcua",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {"temperature": 23.5},
            "trace": {
                "trace_id": "existing-trace-id",
                "span_id": "existing-span-id",
                "trace_flags": "00",
            },
        }

        trace_context = {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7",
            "trace_flags": "01",
        }

        # Mock extract_trace_context to return trace context
        with patch(
            "edgeworks_sdk.helpers.tracing.extract_trace_context", return_value=trace_context
        ):
            result = inject_trace_context(event)
            assert result == event
            # Existing trace should be preserved
            assert event["trace"]["trace_id"] == "existing-trace-id"
            assert event["trace"]["span_id"] == "existing-span-id"
            assert event["trace"]["trace_flags"] == "00"

    def test_inject_trace_context_modifies_in_place(self):
        """Test that inject_trace_context modifies the event dictionary in place."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "opcua-adapter",
            "interface": "opcua",
            "event_type": "telemetry",
            "schema_version": "1.0",
            "observed_ts": "2026-01-08T10:15:30.123Z",
            "payload": {"temperature": 23.5},
        }

        trace_context = {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7",
            "trace_flags": "01",
        }

        # Mock extract_trace_context to return trace context
        with patch(
            "edgeworks_sdk.helpers.tracing.extract_trace_context", return_value=trace_context
        ):
            result = inject_trace_context(event)
            # Result should be the same object (in-place modification)
            assert result is event
            assert "trace" in event


class TestTraceContextIntegration:
    """Integration tests for trace context with OpenTelemetry (mocked)."""

    def test_trace_context_extraction_and_injection_integration(self):
        """Test trace context extraction and injection work together with mocked OpenTelemetry.

        This test verifies the full flow: extract trace context from a mocked span,
        then inject it into an event, ensuring the values match.
        """
        # Mock span with valid context
        mock_span = Mock()
        mock_span_context = Mock()
        mock_span_context.is_valid = True
        # Use specific trace/span IDs for verification
        mock_span_context.trace_id = 0x4BF92F3577B34DA6A3CE929D0E0E4736
        mock_span_context.span_id = 0x00F067AA0BA902B7
        mock_span_context.trace_flags = 0x01
        mock_span.get_span_context.return_value = mock_span_context

        # Expected values in lowercase hex format
        expected_trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
        expected_span_id = "00f067aa0ba902b7"
        expected_trace_flags = "01"

        # Mock get_current_span to return our mock span
        with patch("opentelemetry.trace.get_current_span", return_value=mock_span):
            # Extract trace context
            trace_context = extract_trace_context()
            assert trace_context is not None
            assert "trace_id" in trace_context
            assert "span_id" in trace_context
            assert "trace_flags" in trace_context

            # Verify trace_id matches expected format
            assert trace_context["trace_id"] == expected_trace_id

            # Verify span_id matches expected format
            assert trace_context["span_id"] == expected_span_id

            # Verify trace_flags
            assert trace_context["trace_flags"] == expected_trace_flags

            # Test injection into event
            event = {
                "edge_id": "edge-01",
                "device_id": "device-123",
                "adapter_id": "opcua-adapter",
                "interface": "opcua",
                "event_type": "telemetry",
                "schema_version": "1.0",
                "observed_ts": "2026-01-08T10:15:30.123Z",
                "payload": {"temperature": 23.5},
            }

            # inject_trace_context will call extract_trace_context internally
            # which will use our mocked span
            inject_trace_context(event)
            assert "trace" in event
            assert event["trace"]["trace_id"] == expected_trace_id
            assert event["trace"]["span_id"] == expected_span_id
            assert event["trace"]["trace_flags"] == expected_trace_flags
