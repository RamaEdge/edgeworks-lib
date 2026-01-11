"""Tests for throttle helpers."""

from unittest.mock import Mock, patch

import pytest

from edgeworks_sdk.config import (
    DEFAULT_THROTTLE_DELAY_BACKPRESSURE,
    DEFAULT_THROTTLE_DELAY_DISK_PRESSURE,
    DEFAULT_THROTTLE_DELAY_OK,
    DEFAULT_THROTTLE_DELAY_UNAVAILABLE,
)
from edgeworks_sdk.core.client import JournalClient
from edgeworks_sdk.core.exceptions import TransientError
from edgeworks_sdk.helpers.throttle import (
    get_throttle_delay,
    should_pause,
    throttle_polling,
    wait_for_ready,
)
from edgeworks_sdk.models.backpressure import BackpressureState


class TestGetThrottleDelay:
    """Test get_throttle_delay() function."""

    def test_get_throttle_delay_ok(self):
        """Test that OK state returns default delay (0.0)."""
        delay = get_throttle_delay(BackpressureState.OK)
        assert delay == DEFAULT_THROTTLE_DELAY_OK

    def test_get_throttle_delay_backpressure(self):
        """Test that BACKPRESSURE_ACTIVE returns default delay."""
        delay = get_throttle_delay(BackpressureState.BACKPRESSURE_ACTIVE)
        assert delay == DEFAULT_THROTTLE_DELAY_BACKPRESSURE

    def test_get_throttle_delay_disk_pressure(self):
        """Test that DISK_PRESSURE returns default delay."""
        delay = get_throttle_delay(BackpressureState.DISK_PRESSURE)
        assert delay == DEFAULT_THROTTLE_DELAY_DISK_PRESSURE

    def test_get_throttle_delay_unavailable(self):
        """Test that JOURNAL_UNAVAILABLE returns default delay."""
        delay = get_throttle_delay(BackpressureState.JOURNAL_UNAVAILABLE)
        assert delay == DEFAULT_THROTTLE_DELAY_UNAVAILABLE

    def test_get_throttle_delay_custom_delays(self):
        """Test that custom delays are respected."""
        delay = get_throttle_delay(
            BackpressureState.OK,
            delay_ok=0.5,
            delay_backpressure=2.0,
            delay_disk_pressure=10.0,
            delay_unavailable=20.0,
        )
        assert delay == 0.5

        delay = get_throttle_delay(
            BackpressureState.BACKPRESSURE_ACTIVE,
            delay_ok=0.5,
            delay_backpressure=2.0,
            delay_disk_pressure=10.0,
            delay_unavailable=20.0,
        )
        assert delay == 2.0

        delay = get_throttle_delay(
            BackpressureState.DISK_PRESSURE,
            delay_ok=0.5,
            delay_backpressure=2.0,
            delay_disk_pressure=10.0,
            delay_unavailable=20.0,
        )
        assert delay == 10.0

        delay = get_throttle_delay(
            BackpressureState.JOURNAL_UNAVAILABLE,
            delay_ok=0.5,
            delay_backpressure=2.0,
            delay_disk_pressure=10.0,
            delay_unavailable=20.0,
        )
        assert delay == 20.0


class TestShouldPause:
    """Test should_pause() function."""

    def test_should_pause_ok(self):
        """Test that OK state returns False."""
        assert should_pause(BackpressureState.OK) is False

    def test_should_pause_backpressure(self):
        """Test that BACKPRESSURE_ACTIVE returns False."""
        assert should_pause(BackpressureState.BACKPRESSURE_ACTIVE) is False

    def test_should_pause_disk_pressure(self):
        """Test that DISK_PRESSURE returns False."""
        assert should_pause(BackpressureState.DISK_PRESSURE) is False

    def test_should_pause_unavailable(self):
        """Test that JOURNAL_UNAVAILABLE returns True."""
        assert should_pause(BackpressureState.JOURNAL_UNAVAILABLE) is True


class TestThrottlePolling:
    """Test throttle_polling() function."""

    def test_throttle_polling_ok(self):
        """Test that OK state returns default delay (0.0)."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK

        client = JournalClient(transport=mock_transport)
        delay = throttle_polling(client)

        assert delay == DEFAULT_THROTTLE_DELAY_OK
        mock_transport.get_backpressure_state.assert_called_once()

    def test_throttle_polling_backpressure(self):
        """Test that BACKPRESSURE_ACTIVE returns default delay."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.BACKPRESSURE_ACTIVE

        client = JournalClient(transport=mock_transport)
        delay = throttle_polling(client)

        assert delay == DEFAULT_THROTTLE_DELAY_BACKPRESSURE

    def test_throttle_polling_disk_pressure(self):
        """Test that DISK_PRESSURE returns default delay."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.DISK_PRESSURE

        client = JournalClient(transport=mock_transport)
        delay = throttle_polling(client)

        assert delay == DEFAULT_THROTTLE_DELAY_DISK_PRESSURE

    def test_throttle_polling_unavailable(self):
        """Test that JOURNAL_UNAVAILABLE returns default delay."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.JOURNAL_UNAVAILABLE

        client = JournalClient(transport=mock_transport)
        delay = throttle_polling(client)

        assert delay == DEFAULT_THROTTLE_DELAY_UNAVAILABLE

    def test_throttle_polling_custom_delays(self):
        """Test that custom delays are respected."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.BACKPRESSURE_ACTIVE

        client = JournalClient(transport=mock_transport)
        delay = throttle_polling(
            client,
            delay_ok=0.5,
            delay_backpressure=2.0,
            delay_disk_pressure=10.0,
            delay_unavailable=20.0,
        )

        assert delay == 2.0

    def test_throttle_polling_propagates_transient_error(self):
        """Test that TransientError from client is propagated."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.side_effect = TransientError("Connection failed")

        client = JournalClient(transport=mock_transport)
        with pytest.raises(TransientError) as exc_info:
            throttle_polling(client)

        assert "Connection failed" in str(exc_info.value)


class TestWaitForReady:
    """Test wait_for_ready() function."""

    def test_wait_for_ready_immediate_ok(self):
        """Test that function returns True immediately when state is OK."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.OK

        client = JournalClient(transport=mock_transport)
        result = wait_for_ready(client, timeout=10.0)

        assert result is True
        mock_transport.get_backpressure_state.assert_called_once()

    def test_wait_for_ready_becomes_ok(self):
        """Test that function returns True when state becomes OK after waiting."""
        mock_transport = Mock()
        # First call returns UNAVAILABLE, second returns OK
        mock_transport.get_backpressure_state.side_effect = [
            BackpressureState.JOURNAL_UNAVAILABLE,
            BackpressureState.OK,
        ]

        client = JournalClient(transport=mock_transport)
        with patch("time.sleep") as mock_sleep:
            result = wait_for_ready(client, check_interval=0.1, timeout=10.0)

        assert result is True
        assert mock_transport.get_backpressure_state.call_count == 2
        mock_sleep.assert_called_once_with(0.1)

    def test_wait_for_ready_timeout(self):
        """Test that function returns False when timeout is reached."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.return_value = BackpressureState.JOURNAL_UNAVAILABLE

        client = JournalClient(transport=mock_transport)
        with patch("time.sleep"), patch("time.time") as mock_time:
            # Simulate time progression
            mock_time.side_effect = [0.0, 0.5, 1.0, 1.5, 2.0]  # 2 seconds elapsed
            result = wait_for_ready(client, check_interval=0.5, timeout=1.5)

        assert result is False
        # Should have checked multiple times before timeout
        assert mock_transport.get_backpressure_state.call_count >= 2

    def test_wait_for_ready_no_timeout(self):
        """Test that function waits indefinitely when timeout is None."""
        mock_transport = Mock()
        # First two calls return UNAVAILABLE, third returns OK
        mock_transport.get_backpressure_state.side_effect = [
            BackpressureState.JOURNAL_UNAVAILABLE,
            BackpressureState.JOURNAL_UNAVAILABLE,
            BackpressureState.OK,
        ]

        client = JournalClient(transport=mock_transport)
        with patch("time.sleep") as mock_sleep:
            result = wait_for_ready(client, check_interval=0.1, timeout=None)

        assert result is True
        assert mock_transport.get_backpressure_state.call_count == 3
        assert mock_sleep.call_count == 2

    def test_wait_for_ready_handles_transient_error(self):
        """Test that function retries on TransientError."""
        mock_transport = Mock()
        # First call raises TransientError, second returns OK
        mock_transport.get_backpressure_state.side_effect = [
            TransientError("Connection failed"),
            BackpressureState.OK,
        ]

        client = JournalClient(transport=mock_transport)
        with patch("time.sleep") as mock_sleep:
            result = wait_for_ready(client, check_interval=0.1, timeout=10.0)

        assert result is True
        assert mock_transport.get_backpressure_state.call_count == 2
        mock_sleep.assert_called_once_with(0.1)

    def test_wait_for_ready_timeout_on_transient_error(self):
        """Test that timeout is respected even when errors occur."""
        mock_transport = Mock()
        mock_transport.get_backpressure_state.side_effect = TransientError("Connection failed")

        client = JournalClient(transport=mock_transport)
        with patch("time.sleep"), patch("time.time") as mock_time:
            # Simulate time progression
            mock_time.side_effect = [0.0, 0.5, 1.0, 1.5, 2.0]  # 2 seconds elapsed
            result = wait_for_ready(client, check_interval=0.5, timeout=1.5)

        assert result is False
        # Should have checked multiple times before timeout
        assert mock_transport.get_backpressure_state.call_count >= 2
