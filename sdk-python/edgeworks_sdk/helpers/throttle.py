"""Throttle helpers for adapters to respond to backpressure.

This module provides simple utilities for adapters to slow polling or pause
subscriptions based on the current backpressure state of the Event Journal.
"""

import time
from typing import TYPE_CHECKING

from edgeworks_sdk.config import (
    DEFAULT_THROTTLE_DELAY_BACKPRESSURE,
    DEFAULT_THROTTLE_DELAY_DISK_PRESSURE,
    DEFAULT_THROTTLE_DELAY_OK,
    DEFAULT_THROTTLE_DELAY_UNAVAILABLE,
)
from edgeworks_sdk.core.exceptions import TransientError, TransportError
from edgeworks_sdk.models.backpressure import BackpressureState

if TYPE_CHECKING:
    from edgeworks_sdk.core.client import JournalClient


def get_throttle_delay(
    state: BackpressureState,
    *,
    delay_ok: float = DEFAULT_THROTTLE_DELAY_OK,
    delay_backpressure: float = DEFAULT_THROTTLE_DELAY_BACKPRESSURE,
    delay_disk_pressure: float = DEFAULT_THROTTLE_DELAY_DISK_PRESSURE,
    delay_unavailable: float = DEFAULT_THROTTLE_DELAY_UNAVAILABLE,
) -> float:
    """Get recommended delay in seconds based on backpressure state.

    This helper returns the recommended delay that adapters should wait
    before the next polling operation or event processing cycle.

    Args:
        state: Current backpressure state from the Event Journal.
        delay_ok: Delay when state is OK (default: 0.0, no delay).
        delay_backpressure: Delay when BACKPRESSURE_ACTIVE (default: 1.0s).
        delay_disk_pressure: Delay when DISK_PRESSURE (default: 5.0s).
        delay_unavailable: Delay when JOURNAL_UNAVAILABLE (default: 10.0s).

    Returns:
        Recommended delay in seconds for the given backpressure state.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.backpressure import BackpressureState
        >>> from edgeworks_sdk.throttle import get_throttle_delay
        >>>
        >>> client = JournalClient(transport=transport)
        >>> state = client.get_backpressure_state()
        >>> delay = get_throttle_delay(state)
        >>> time.sleep(delay)  # Slow down polling
    """
    if state == BackpressureState.OK:
        return delay_ok
    elif state == BackpressureState.BACKPRESSURE_ACTIVE:
        return delay_backpressure
    elif state == BackpressureState.DISK_PRESSURE:
        return delay_disk_pressure
    elif state == BackpressureState.JOURNAL_UNAVAILABLE:
        return delay_unavailable
    else:
        # Unknown state, use unavailable delay as safe default
        return delay_unavailable


def should_pause(state: BackpressureState) -> bool:
    """Check if operations should be paused based on backpressure state.

    This helper returns True when the Journal is unavailable and adapters
    should pause subscriptions or polling operations.

    Args:
        state: Current backpressure state from the Event Journal.

    Returns:
        True if operations should be paused (JOURNAL_UNAVAILABLE),
        False otherwise.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.throttle import should_pause
        >>>
        >>> client = JournalClient(transport=transport)
        >>> state = client.get_backpressure_state()
        >>> if should_pause(state):
        ...     pause_subscriptions()
        ... else:
        ...     continue_polling()
    """
    return state == BackpressureState.JOURNAL_UNAVAILABLE


def throttle_polling(
    client: "JournalClient",
    *,
    delay_ok: float = DEFAULT_THROTTLE_DELAY_OK,
    delay_backpressure: float = DEFAULT_THROTTLE_DELAY_BACKPRESSURE,
    delay_disk_pressure: float = DEFAULT_THROTTLE_DELAY_DISK_PRESSURE,
    delay_unavailable: float = DEFAULT_THROTTLE_DELAY_UNAVAILABLE,
) -> float:
    """Check backpressure state and return recommended delay for polling.

    This is a convenience function that queries the client's backpressure state
    and returns the recommended delay. Use this in polling loops to automatically
    slow down when the Journal is under pressure.

    Args:
        client: JournalClient instance to query for backpressure state.
        delay_ok: Delay when state is OK (default: 0.0, no delay).
        delay_backpressure: Delay when BACKPRESSURE_ACTIVE (default: 1.0s).
        delay_disk_pressure: Delay when DISK_PRESSURE (default: 5.0s).
        delay_unavailable: Delay when JOURNAL_UNAVAILABLE (default: 10.0s).

    Returns:
        Recommended delay in seconds based on current backpressure state.

    Raises:
        TransientError: If querying backpressure state fails due to a transient
            error. Adapters may want to retry or use a default delay.
        TransportError: For other transport-level failures.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.transports import HTTPTransport
        >>> from edgeworks_sdk.throttle import throttle_polling
        >>>
        >>> client = JournalClient(transport=HTTPTransport(url="https://journal:8080"))
        >>> while True:
        ...     # Do polling work
        ...     data = poll_device()
        ...     client.append(create_event(data))
        ...
        ...     # Throttle based on backpressure
        ...     delay = throttle_polling(client)
        ...     time.sleep(delay)
    """
    state = client.get_backpressure_state()
    return get_throttle_delay(
        state,
        delay_ok=delay_ok,
        delay_backpressure=delay_backpressure,
        delay_disk_pressure=delay_disk_pressure,
        delay_unavailable=delay_unavailable,
    )


def wait_for_ready(
    client: "JournalClient",
    *,
    check_interval: float = 1.0,
    timeout: float | None = None,
) -> bool:
    """Wait until the Journal is ready (backpressure state is OK).

    This helper polls the backpressure state until it becomes OK, or until
    a timeout is reached. Use this to pause operations until the Journal
    becomes available again.

    Args:
        client: JournalClient instance to query for backpressure state.
        check_interval: Interval in seconds between backpressure state checks
            (default: 1.0s).
        timeout: Maximum time in seconds to wait. If None, waits indefinitely
            (default: None).

    Returns:
        True if Journal became ready (state is OK), False if timeout was reached.

    Raises:
        TransientError: If querying backpressure state fails due to a transient
            error. The function will retry on the next check interval.
        TransportError: For other transport-level failures.

    Example:
        >>> from edgeworks_sdk import JournalClient
        >>> from edgeworks_sdk.throttle import wait_for_ready
        >>>
        >>> client = JournalClient(transport=transport)
        >>> if wait_for_ready(client, timeout=60.0):
        ...     # Journal is ready, resume operations
        ...     resume_subscriptions()
        ... else:
        ...     # Timeout reached, Journal still not ready
        ...     logger.warning("Journal not ready after 60 seconds")
    """
    start_time = time.time()

    while True:
        try:
            state = client.get_backpressure_state()
            if state == BackpressureState.OK:
                return True

            # Check timeout
            if timeout is not None:
                elapsed = time.time() - start_time
                if elapsed >= timeout:
                    return False

            time.sleep(check_interval)
        except (TransientError, TransportError):
            # On transport errors, check timeout and retry
            if timeout is not None:
                elapsed = time.time() - start_time
                if elapsed >= timeout:
                    return False
            time.sleep(check_interval)
