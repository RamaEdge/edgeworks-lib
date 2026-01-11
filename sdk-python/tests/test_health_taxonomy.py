"""Tests for health taxonomy module."""


from edgeworks_sdk.helpers.health_taxonomy import (
    REASON_TO_STATE,
    HealthReason,
    HealthState,
    get_state_for_reason,
)


class TestHealthState:
    """Test HealthState enum."""

    def test_health_state_values(self):
        """Test that health states have correct string values."""
        assert HealthState.OK == "ok"
        assert HealthState.DEGRADED == "degraded"
        assert HealthState.PAUSED == "paused"
        assert HealthState.ERROR == "error"

    def test_health_state_enum_membership(self):
        """Test that all expected health states exist."""
        expected_states = {"ok", "degraded", "paused", "error"}
        actual_states = {state.value for state in HealthState}
        assert actual_states == expected_states


class TestHealthReason:
    """Test HealthReason enum."""

    def test_ok_state_reasons(self):
        """Test OK state reasons."""
        assert HealthReason.ALL_SYSTEMS_OPERATIONAL == "all_systems_operational"
        assert HealthReason.NORMAL_OPERATION == "normal_operation"

    def test_degraded_state_reasons(self):
        """Test DEGRADED state reasons."""
        assert HealthReason.JOURNAL_UNAVAILABLE == "journal_unavailable"
        assert HealthReason.DISK_PRESSURE == "disk_pressure"
        assert HealthReason.BACKPRESSURE_ACTIVE == "backpressure_active"
        assert HealthReason.DEVICE_CONNECTION_DEGRADED == "device_connection_degraded"
        assert HealthReason.PARTIAL_FUNCTIONALITY == "partial_functionality"
        assert HealthReason.HIGH_LATENCY == "high_latency"

    def test_paused_state_reasons(self):
        """Test PAUSED state reasons."""
        assert HealthReason.INTENTIONALLY_PAUSED == "intentionally_paused"
        assert HealthReason.MAINTENANCE_MODE == "maintenance_mode"
        assert HealthReason.CONFIGURATION_UPDATE == "configuration_update"

    def test_error_state_reasons(self):
        """Test ERROR state reasons."""
        assert HealthReason.DEVICE_CONNECTION_LOST == "device_connection_lost"
        assert HealthReason.AUTHENTICATION_FAILED == "authentication_failed"
        assert HealthReason.CONFIGURATION_ERROR == "configuration_error"
        assert HealthReason.RUNTIME_ERROR == "runtime_error"
        assert HealthReason.JOURNAL_ERROR == "journal_error"


class TestReasonToStateMapping:
    """Test REASON_TO_STATE mapping."""

    def test_ok_reasons_mapped_to_ok_state(self):
        """Test that OK reasons map to OK state."""
        assert REASON_TO_STATE[HealthReason.ALL_SYSTEMS_OPERATIONAL] == HealthState.OK
        assert REASON_TO_STATE[HealthReason.NORMAL_OPERATION] == HealthState.OK

    def test_degraded_reasons_mapped_to_degraded_state(self):
        """Test that DEGRADED reasons map to DEGRADED state."""
        assert (
            REASON_TO_STATE[HealthReason.JOURNAL_UNAVAILABLE] == HealthState.DEGRADED
        )
        assert REASON_TO_STATE[HealthReason.DISK_PRESSURE] == HealthState.DEGRADED
        assert (
            REASON_TO_STATE[HealthReason.BACKPRESSURE_ACTIVE] == HealthState.DEGRADED
        )
        assert (
            REASON_TO_STATE[HealthReason.DEVICE_CONNECTION_DEGRADED]
            == HealthState.DEGRADED
        )
        assert (
            REASON_TO_STATE[HealthReason.PARTIAL_FUNCTIONALITY]
            == HealthState.DEGRADED
        )
        assert REASON_TO_STATE[HealthReason.HIGH_LATENCY] == HealthState.DEGRADED

    def test_paused_reasons_mapped_to_paused_state(self):
        """Test that PAUSED reasons map to PAUSED state."""
        assert (
            REASON_TO_STATE[HealthReason.INTENTIONALLY_PAUSED] == HealthState.PAUSED
        )
        assert REASON_TO_STATE[HealthReason.MAINTENANCE_MODE] == HealthState.PAUSED
        assert (
            REASON_TO_STATE[HealthReason.CONFIGURATION_UPDATE] == HealthState.PAUSED
        )

    def test_error_reasons_mapped_to_error_state(self):
        """Test that ERROR reasons map to ERROR state."""
        assert (
            REASON_TO_STATE[HealthReason.DEVICE_CONNECTION_LOST] == HealthState.ERROR
        )
        assert (
            REASON_TO_STATE[HealthReason.AUTHENTICATION_FAILED] == HealthState.ERROR
        )
        assert (
            REASON_TO_STATE[HealthReason.CONFIGURATION_ERROR] == HealthState.ERROR
        )
        assert REASON_TO_STATE[HealthReason.RUNTIME_ERROR] == HealthState.ERROR
        assert REASON_TO_STATE[HealthReason.JOURNAL_ERROR] == HealthState.ERROR

    def test_all_reasons_have_mapping(self):
        """Test that all health reasons have a mapping to a state."""
        all_reasons = set(HealthReason)
        mapped_reasons = set(REASON_TO_STATE.keys())
        assert all_reasons == mapped_reasons, "All reasons must have a state mapping"


class TestGetStateForReason:
    """Test get_state_for_reason function."""

    def test_get_state_for_ok_reason(self):
        """Test getting state for OK reasons."""
        assert (
            get_state_for_reason(HealthReason.ALL_SYSTEMS_OPERATIONAL)
            == HealthState.OK
        )
        assert get_state_for_reason(HealthReason.NORMAL_OPERATION) == HealthState.OK

    def test_get_state_for_degraded_reason(self):
        """Test getting state for DEGRADED reasons."""
        assert (
            get_state_for_reason(HealthReason.JOURNAL_UNAVAILABLE)
            == HealthState.DEGRADED
        )
        assert (
            get_state_for_reason(HealthReason.DISK_PRESSURE) == HealthState.DEGRADED
        )

    def test_get_state_for_paused_reason(self):
        """Test getting state for PAUSED reasons."""
        assert (
            get_state_for_reason(HealthReason.INTENTIONALLY_PAUSED)
            == HealthState.PAUSED
        )
        assert (
            get_state_for_reason(HealthReason.MAINTENANCE_MODE) == HealthState.PAUSED
        )

    def test_get_state_for_error_reason(self):
        """Test getting state for ERROR reasons."""
        assert (
            get_state_for_reason(HealthReason.DEVICE_CONNECTION_LOST)
            == HealthState.ERROR
        )
        assert (
            get_state_for_reason(HealthReason.AUTHENTICATION_FAILED)
            == HealthState.ERROR
        )

    def test_get_state_for_all_reasons(self):
        """Test that get_state_for_reason works for all reasons."""
        for reason in HealthReason:
            state = get_state_for_reason(reason)
            assert state in HealthState
            # Verify it matches the mapping
            assert state == REASON_TO_STATE[reason]
