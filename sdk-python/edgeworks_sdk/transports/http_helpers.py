"""HTTP transport helper functions for the EdgeWorks Adapter SDK.

This module provides helper functions for HTTP request/response handling,
error processing, and response validation.
"""

import json
from typing import Any

import httpx

from edgeworks_sdk.core.exceptions import (
    BackpressureError,
    JournalError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.models.append_result import AppendResult
from edgeworks_sdk.models.backpressure import BackpressureState


def handle_http_error(
    error: httpx.HTTPError,
    logger: Any,
    operation: str = "HTTP request",
    *,
    use_transport_error_for_4xx: bool = False,
) -> None:
    """Handle HTTP errors and raise appropriate SDK exceptions.

    Args:
        error: The HTTP error that occurred
        logger: Logger instance for error logging
        operation: Description of the operation that failed
        use_transport_error_for_4xx: If True, raise TransportError for 4xx errors
            instead of JournalError. Used for queries (like backpressure) where
            4xx indicates a transport-level issue rather than a validation error.

    Raises:
        TransientError: For retryable failures (network errors, timeouts,
            5xx server errors)
        JournalError: For permanent failures (validation errors, 4xx
            client errors) - unless use_transport_error_for_4xx is True
        BackpressureError: When the Journal is under pressure (503, 429)
        TransportError: For other transport-level failures, or 4xx errors
            when use_transport_error_for_4xx is True
    """
    if isinstance(error, httpx.HTTPStatusError):
        status_code = error.response.status_code
        # 5xx errors are transient (server errors, temporary unavailability)
        if status_code >= 500:
            # Check for specific backpressure indicators
            if status_code == 503:  # Service Unavailable
                logger.warning(f"Journal unavailable: {status_code} - {error.response.text}")
                raise BackpressureError(
                    f"Journal unavailable: {status_code} - {error.response.text}. "
                    "Action: Wait for Journal service to recover. Slow down or pause "
                    "operations until backpressure clears."
                ) from error
            logger.warning(
                f"Journal service error (retryable): {status_code} - {error.response.text}"
            )
            raise TransientError(
                f"Journal service error (retryable): {status_code} - {error.response.text}. "
                "Action: Retry the operation with exponential backoff using the same "
                "idempotency key. If errors persist, check Journal service health."
            ) from error
        # 429 Too Many Requests indicates backpressure
        elif status_code == 429:
            logger.warning(f"Journal rate limited: {status_code} - {error.response.text}")
            raise BackpressureError(
                f"Journal rate limited: {status_code} - {error.response.text}. "
                "Action: Reduce ingest rate using throttle_polling helper. Wait for "
                "rate limit to clear before resuming normal operations."
            ) from error
        # 4xx errors are permanent (client errors, validation failures)
        else:
            logger.error(
                f"Journal rejected {operation} (permanent): {status_code} - {error.response.text}"
            )
            if use_transport_error_for_4xx:
                error_msg = (
                    f"Journal rejected {operation} (permanent): "
                    f"{status_code} - {error.response.text}. "
                    "Action: Check network connectivity and Journal service configuration. "
                    "Verify the endpoint URL is correct."
                )
                raise TransportError(error_msg) from error
            else:
                error_msg = (
                    f"Journal rejected {operation} (permanent): "
                    f"{status_code} - {error.response.text}. "
                    "Action: Review the event/request format and fix validation issues. "
                    "Check event schema matches spec/envelope.json, "
                    "verify required fields are present, "
                    "and ensure adapter_id, device_id, and edge_id are properly set. "
                    "Do not retry without fixing the issue."
                )
                raise JournalError(error_msg) from error
    elif isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout)):
        # Connection errors are transient
        logger.warning(f"Connection failed (retryable): {error}")
        raise TransientError(
            f"Connection failed (retryable): {error}. "
            "Action: Check network connectivity and Journal service availability. "
            "Retry with exponential backoff using the same idempotency key."
        ) from error
    elif isinstance(error, httpx.TimeoutException):
        # Timeouts are transient
        logger.warning(f"Request timeout (retryable): {error}")
        raise TransientError(
            f"Request timeout (retryable): {error}. "
            "Action: Retry the operation with exponential backoff. "
            "If timeouts persist, check Journal service performance and network latency."
        ) from error
    else:
        # Other HTTP errors are transient
        logger.warning(f"HTTP transport error (retryable): {error}")
        raise TransientError(
            f"HTTP transport error (retryable): {error}. "
            "Action: Retry the operation with exponential backoff using the same "
            "idempotency key. If errors persist, check Journal service health."
        ) from error


def parse_append_response(response: httpx.Response, logger: Any) -> AppendResult:
    """Parse and validate append response from the Event Journal.

    Args:
        response: HTTP response from the append endpoint
        logger: Logger instance for error logging

    Returns:
        AppendResult containing the offset, ingested_ts, and status

    Raises:
        TransportError: If response format is invalid or missing required fields
    """
    # Parse response - this must succeed for the append to be considered successful
    try:
        data = response.json()
    except json.JSONDecodeError as e:
        # Invalid JSON response is a transport error (should not happen)
        logger.error(f"Invalid JSON response from Journal: {e}")
        raise TransportError(
            f"Invalid JSON response from Journal: {e}. "
            "Action: This indicates a Journal service issue. Check Journal service logs. "
            "Retry the operation after verifying Journal service is functioning correctly."
        ) from e

    # Validate response is a dictionary
    if not isinstance(data, dict):
        logger.error(
            f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
        )
        raise TransportError(
            f"Invalid response format from Journal: expected dict, got {type(data).__name__}. "
            "Action: This indicates a Journal service issue. Check Journal service logs. "
            "Retry the operation after verifying Journal service is functioning correctly."
        )

    # Validate required fields - ensure we have a complete, durable acknowledgment
    try:
        offset = data["offset"]
        ingested_ts = data["ingested_ts"]
        status = data.get("status", "success")
    except KeyError as e:
        # Missing required fields means we don't have a durable ack
        logger.error(f"Invalid response format from Journal: missing required field '{e.args[0]}'")
        raise TransportError(
            f"Invalid response format from Journal: missing required field '{e.args[0]}'. "
            "Action: This indicates a Journal service issue. Check Journal service logs. "
            "Retry the operation after verifying Journal service is functioning correctly."
        ) from e

    logger.debug(f"Event appended successfully at offset {offset}")
    # Only return AppendResult after we have confirmed durable acknowledgment
    return AppendResult(
        offset=offset,
        ingested_ts=ingested_ts,
        status=status,
    )


def parse_backpressure_response(response: httpx.Response, logger: Any) -> BackpressureState:
    """Parse and validate backpressure state response from the Event Journal.

    Args:
        response: HTTP response from the backpressure endpoint
        logger: Logger instance for error logging

    Returns:
        BackpressureState indicating the current state of the Journal

    Raises:
        TransportError: If response format is invalid or missing required fields
    """
    # Parse response
    try:
        data = response.json()
    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"Invalid JSON response from Journal: {e}")
        raise TransportError(
            f"Invalid JSON response from Journal: {e}. "
            "Action: This indicates a Journal service issue. Check Journal service logs. "
            "Retry the operation after verifying Journal service is functioning correctly."
        ) from e

    # Validate response is a dictionary
    if not isinstance(data, dict):
        logger.error(
            f"Invalid response format from Journal: expected dict, got {type(data).__name__}"
        )
        raise TransportError(
            f"Invalid response format from Journal: expected dict, got {type(data).__name__}. "
            "Action: This indicates a Journal service issue. Check Journal service logs. "
            "Retry the operation after verifying Journal service is functioning correctly."
        )

    # Extract state from response
    state_str = data.get("state", "")
    if not state_str or not isinstance(state_str, str):
        logger.error("Invalid response format from Journal: missing or invalid 'state' field")
        raise TransportError(
            "Invalid response format from Journal: missing or invalid 'state' field. "
            "Action: This indicates a Journal service issue. Check Journal service logs. "
            "Retry the operation after verifying Journal service is functioning correctly."
        )

    state_str = state_str.upper()
    # Map string to BackpressureState enum
    try:
        state = BackpressureState(state_str)
        logger.debug(f"Backpressure state: {state.value}")
        return state
    except ValueError:
        # If state is not recognized, raise error
        logger.error(f"Unknown backpressure state from Journal: {state_str}")
        raise TransportError(
            f"Unknown backpressure state from Journal: {state_str}. "
            "Action: This indicates a Journal service version mismatch or service issue. "
            "Check Journal service logs and verify SDK version compatibility."
        ) from None
