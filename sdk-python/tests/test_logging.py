"""Tests for structured logging with correlation IDs."""

import logging

from edgeworks_sdk.helpers.logging import (
    CorrelationLoggerAdapter,
    extract_correlation_ids,
    get_logger,
)


class TestCorrelationLoggerAdapter:
    """Tests for CorrelationLoggerAdapter."""

    def test_logger_with_correlation_ids(self):
        """Test logger adapter adds correlation IDs via extra parameter."""
        # Create a handler that captures the log record
        captured_record = None

        class RecordCapturingHandler(logging.Handler):
            def emit(self, record):
                nonlocal captured_record
                captured_record = record

        handler = RecordCapturingHandler()
        base_logger = logging.getLogger("test")
        base_logger.setLevel(logging.INFO)
        base_logger.addHandler(handler)

        adapter = CorrelationLoggerAdapter(
            base_logger, edge_id="edge-01", device_id="device-123", adapter_id="opcua"
        )

        adapter.info("Test message")

        # Verify correlation IDs are in extra
        assert captured_record is not None
        assert captured_record.msg == "Test message"
        assert hasattr(captured_record, "edge_id")
        assert captured_record.edge_id == "edge-01"
        assert hasattr(captured_record, "device_id")
        assert captured_record.device_id == "device-123"
        assert hasattr(captured_record, "adapter_id")
        assert captured_record.adapter_id == "opcua"

    def test_logger_with_partial_ids(self):
        """Test logger adapter with only some correlation IDs."""
        captured_record = None

        class RecordCapturingHandler(logging.Handler):
            def emit(self, record):
                nonlocal captured_record
                captured_record = record

        handler = RecordCapturingHandler()
        base_logger = logging.getLogger("test")
        base_logger.setLevel(logging.INFO)
        base_logger.addHandler(handler)

        adapter = CorrelationLoggerAdapter(base_logger, edge_id="edge-01")

        adapter.info("Test message")

        assert captured_record is not None
        assert hasattr(captured_record, "edge_id")
        assert captured_record.edge_id == "edge-01"
        assert not hasattr(captured_record, "device_id")
        assert not hasattr(captured_record, "adapter_id")

    def test_logger_without_ids(self):
        """Test logger adapter without correlation IDs."""
        captured_record = None

        class RecordCapturingHandler(logging.Handler):
            def emit(self, record):
                nonlocal captured_record
                captured_record = record

        handler = RecordCapturingHandler()
        base_logger = logging.getLogger("test")
        base_logger.setLevel(logging.INFO)
        base_logger.addHandler(handler)

        adapter = CorrelationLoggerAdapter(base_logger)

        adapter.info("Test message")

        assert captured_record is not None
        assert captured_record.msg == "Test message"
        assert not hasattr(captured_record, "edge_id")
        assert not hasattr(captured_record, "device_id")
        assert not hasattr(captured_record, "adapter_id")

    def test_logger_preserves_existing_extra(self):
        """Test logger adapter preserves existing extra fields."""
        captured_record = None

        class RecordCapturingHandler(logging.Handler):
            def emit(self, record):
                nonlocal captured_record
                captured_record = record

        handler = RecordCapturingHandler()
        base_logger = logging.getLogger("test")
        base_logger.setLevel(logging.INFO)
        base_logger.addHandler(handler)

        adapter = CorrelationLoggerAdapter(base_logger, edge_id="edge-01")

        # Log with additional extra fields
        adapter.info("Test message", extra={"custom_field": "custom_value"})

        assert captured_record is not None
        assert captured_record.edge_id == "edge-01"
        assert hasattr(captured_record, "custom_field")
        assert captured_record.custom_field == "custom_value"

    def test_logger_handles_none_extra(self):
        """Test logger adapter handles None extra parameter."""
        captured_record = None

        class RecordCapturingHandler(logging.Handler):
            def emit(self, record):
                nonlocal captured_record
                captured_record = record

        handler = RecordCapturingHandler()
        base_logger = logging.getLogger("test")
        base_logger.setLevel(logging.INFO)
        base_logger.addHandler(handler)

        adapter = CorrelationLoggerAdapter(base_logger, edge_id="edge-01")

        # Log with None extra (defensive check)
        adapter.info("Test message", extra=None)

        assert captured_record is not None
        assert captured_record.edge_id == "edge-01"


class TestGetLogger:
    """Tests for get_logger function."""

    def test_get_logger_with_ids(self):
        """Test get_logger with correlation IDs."""
        logger = get_logger("test", edge_id="edge-01", device_id="device-123", adapter_id="opcua")

        assert isinstance(logger, CorrelationLoggerAdapter)
        assert logger.edge_id == "edge-01"
        assert logger.device_id == "device-123"
        assert logger.adapter_id == "opcua"

    def test_get_logger_without_ids(self):
        """Test get_logger without correlation IDs."""
        logger = get_logger("test")

        assert isinstance(logger, CorrelationLoggerAdapter)
        assert logger.edge_id is None
        assert logger.device_id is None
        assert logger.adapter_id is None


class TestExtractCorrelationIds:
    """Tests for extract_correlation_ids function."""

    def test_extract_all_ids(self):
        """Test extracting all correlation IDs from event."""
        event = {
            "edge_id": "edge-01",
            "device_id": "device-123",
            "adapter_id": "opcua-adapter",
            "event_type": "telemetry",
            "payload": {},
        }

        ids = extract_correlation_ids(event)

        assert ids["edge_id"] == "edge-01"
        assert ids["device_id"] == "device-123"
        assert ids["adapter_id"] == "opcua-adapter"

    def test_extract_partial_ids(self):
        """Test extracting partial correlation IDs."""
        event = {
            "edge_id": "edge-01",
            "event_type": "telemetry",
            "payload": {},
        }

        ids = extract_correlation_ids(event)

        assert ids["edge_id"] == "edge-01"
        assert ids["device_id"] is None
        assert ids["adapter_id"] is None

    def test_extract_no_ids(self):
        """Test extracting from event without correlation IDs."""
        event = {
            "event_type": "telemetry",
            "payload": {},
        }

        ids = extract_correlation_ids(event)

        assert ids["edge_id"] is None
        assert ids["device_id"] is None
        assert ids["adapter_id"] is None

    def test_extract_empty_event(self):
        """Test extracting from empty event."""
        event = {}

        ids = extract_correlation_ids(event)

        assert ids["edge_id"] is None
        assert ids["device_id"] is None
        assert ids["adapter_id"] is None
