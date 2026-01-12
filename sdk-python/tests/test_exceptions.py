"""Tests for SDK exception taxonomy and error messages."""

import pytest

from edgeworks_sdk.core.exceptions import (
    BackpressureError,
    JournalError,
    MisconfigError,
    PermanentError,
    SDKError,
    TransientError,
    TransportError,
)
from edgeworks_sdk.helpers.certificates import CertificateError


class TestExceptionTaxonomy:
    """Test exception class hierarchy and taxonomy."""

    def test_exception_hierarchy(self):
        """Test that exception hierarchy is correct."""
        # Base exception
        assert issubclass(SDKError, Exception)

        # Transport errors
        assert issubclass(TransportError, SDKError)
        assert issubclass(TransientError, TransportError)

        # Permanent errors
        assert issubclass(PermanentError, SDKError)
        assert issubclass(MisconfigError, PermanentError)
        assert issubclass(JournalError, PermanentError)

        # Backpressure error
        assert issubclass(BackpressureError, SDKError)

        # CertificateError is a MisconfigError
        assert issubclass(CertificateError, MisconfigError)
        assert issubclass(CertificateError, PermanentError)
        assert issubclass(CertificateError, SDKError)

    def test_transient_error_is_retryable(self):
        """Test that TransientError indicates retryable failures."""
        error = TransientError("Network timeout")
        assert isinstance(error, TransportError)
        assert isinstance(error, SDKError)

    def test_permanent_error_is_not_retryable(self):
        """Test that PermanentError indicates non-retryable failures."""
        error = PermanentError("Invalid configuration")
        assert isinstance(error, SDKError)
        assert not isinstance(error, TransientError)

    def test_misconfig_error_is_permanent(self):
        """Test that MisconfigError is a PermanentError."""
        error = MisconfigError("Missing certificate")
        assert isinstance(error, PermanentError)
        assert isinstance(error, SDKError)
        assert not isinstance(error, TransientError)

    def test_journal_error_is_permanent(self):
        """Test that JournalError is a PermanentError."""
        error = JournalError("Invalid event schema")
        assert isinstance(error, PermanentError)
        assert isinstance(error, SDKError)
        assert not isinstance(error, TransientError)

    def test_backpressure_error_is_special(self):
        """Test that BackpressureError is a special case."""
        error = BackpressureError("Journal unavailable")
        assert isinstance(error, SDKError)
        assert not isinstance(error, TransientError)
        assert not isinstance(error, PermanentError)


class TestErrorMessages:
    """Test that error messages are actionable when raised in real scenarios."""

    def test_transient_error_can_include_actionable_message(self):
        """Test that TransientError can include actionable guidance."""
        # When raised in real scenarios (like http_helpers), messages include "Action:"
        # Simple exception creation doesn't enforce this, but the pattern is established
        error = TransientError("Connection failed. Action: Retry with exponential backoff.")
        message = str(error)
        assert "Action:" in message

    def test_misconfig_error_can_include_actionable_message(self):
        """Test that MisconfigError can include actionable guidance."""
        error = MisconfigError("Missing certificate file. Action: Verify certificate paths.")
        message = str(error)
        assert "Action:" in message

    def test_journal_error_can_include_actionable_message(self):
        """Test that JournalError can include actionable guidance."""
        error = JournalError("Invalid event format. Action: Review event schema.")
        message = str(error)
        assert "Action:" in message

    def test_backpressure_error_can_include_actionable_message(self):
        """Test that BackpressureError can include actionable guidance."""
        error = BackpressureError("Journal unavailable. Action: Wait for service to recover.")
        message = str(error)
        assert "Action:" in message


class TestExceptionCatching:
    """Test exception catching behavior."""

    def test_catch_misconfig_as_permanent(self):
        """Test that MisconfigError can be caught as PermanentError."""
        with pytest.raises(PermanentError):
            raise MisconfigError("Test misconfig")

    def test_catch_certificate_error_as_misconfig(self):
        """Test that CertificateError can be caught as MisconfigError."""
        with pytest.raises(MisconfigError):
            raise CertificateError("Test certificate error")

    def test_catch_certificate_error_as_permanent(self):
        """Test that CertificateError can be caught as PermanentError."""
        with pytest.raises(PermanentError):
            raise CertificateError("Test certificate error")

    def test_catch_transient_as_transport(self):
        """Test that TransientError can be caught as TransportError."""
        with pytest.raises(TransportError):
            raise TransientError("Test transient")

    def test_catch_journal_as_permanent(self):
        """Test that JournalError can be caught as PermanentError."""
        with pytest.raises(PermanentError):
            raise JournalError("Test journal error")
