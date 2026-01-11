"""Tests for the Journal transport interface."""

import pytest

from edgeworks_sdk.core.transport import JournalTransport
from edgeworks_sdk.models.append_result import AppendResult


class TestJournalTransport:
    """Test the abstract JournalTransport interface."""

    def test_transport_is_abstract(self):
        """Test that JournalTransport cannot be instantiated directly."""
        with pytest.raises(TypeError):
            JournalTransport()

    def test_transport_requires_append_method(self):
        """Test that concrete transports must implement append()."""

        class IncompleteTransport(JournalTransport):
            pass

        with pytest.raises(TypeError):
            IncompleteTransport()

    def test_concrete_transport_implements_append(self):
        """Test that a concrete transport can be created."""

        class MockTransport(JournalTransport):
            def append(self, event, *, idempotency_key=None):
                return AppendResult(
                    offset=1, ingested_ts="2026-01-08T10:15:30.123Z", status="success"
                )

            def get_backpressure_state(self):
                from edgeworks_sdk.backpressure import BackpressureState

                return BackpressureState.OK

        transport = MockTransport()
        result = transport.append({"test": "event"})
        assert isinstance(result, AppendResult)
        assert result.offset == 1
