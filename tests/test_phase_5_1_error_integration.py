"""Integration error handling tests for Phase 5.1.

Tests error handling integration across subsystems and workflows:
- Error handling in validation subsystem
- Error handling in approval subsystem
- Error handling in rollback subsystem
- Error handling in cycle detection
- Partial failure scenarios
- Error message formatting
"""

import pytest
from datetime import datetime
from spec_kit_agent.utils.errors import (
    ValidationError,
    ApprovalTimeoutError,
    CircularDependencyError,
    RollbackError,
)
from spec_kit_agent.utils.error_recovery import (
    ErrorRecoveryManager,
    PartialResult,
    get_error_recovery_manager,
)


class TestValidationErrorHandling:
    """Test error handling in validation subsystem."""

    def test_validation_error_creation(self):
        """Test creating validation error with context."""
        error = ValidationError(
            "Invalid spec format",
            context={"spec_id": "auth-system", "field": "permissions"},
        )
        assert error.error_code == "VALIDATION_ERROR"
        assert "auth-system" in str(error)

    def test_validation_error_partial_result(self):
        """Test partial result for validation errors."""
        result = PartialResult(success=False, completed_count=3)
        result.add_error("VALIDATION_ERROR", "Invalid permission format")
        result.add_error("VALIDATION_ERROR", "Missing required field")

        assert result.failed_count == 2
        assert result.completed_count == 3
        assert len(result.errors) == 2

    def test_validation_error_recovery_steps(self):
        """Test getting recovery steps for validation."""
        manager = get_error_recovery_manager()
        steps = manager.get_remediation_steps("VALIDATION_ERROR")

        assert len(steps) > 0
        assert any("format" in str(s.action).lower() for s in steps)


class TestApprovalErrorHandling:
    """Test error handling in approval subsystem."""

    def test_approval_timeout_error_creation(self):
        """Test creating approval timeout error."""
        error = ApprovalTimeoutError(
            "Approval timed out after 300 seconds",
            context={"approval_id": "apr-001", "timeout": 300},
        )
        assert error.error_code == "APPROVAL_TIMEOUT"
        assert "apr-001" in str(error)

    def test_approval_timeout_escalation(self):
        """Test approval timeout requires escalation."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("APPROVAL_TIMEOUT")

        assert strategy.escalation_needed is True
        assert strategy.category.value == "timeout"

    def test_approval_timeout_no_auto_retry(self):
        """Test approval timeout doesn't auto-retry."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("APPROVAL_TIMEOUT")

        assert strategy.retry_enabled is False

    def test_approval_partial_approvals(self):
        """Test partial result for multiple approvals."""
        result = PartialResult(success=True, completed_count=2)
        result.add_error("APPROVAL_TIMEOUT", "Approval timed out for feature-auth")

        summary = result.summary()
        assert "Partial success" in summary
        assert "2" in summary


class TestCircularDependencyErrorHandling:
    """Test error handling for circular dependencies."""

    def test_circular_dependency_error_creation(self):
        """Test creating circular dependency error."""
        error = CircularDependencyError(
            "Cycle detected: auth → logging → auth",
            context={"cycle": ["auth", "logging"]},
        )
        assert error.error_code == "CIRCULAR_DEPENDENCY"

    def test_circular_dependency_requires_escalation(self):
        """Test circular dependency escalation."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("CIRCULAR_DEPENDENCY")

        assert strategy.escalation_needed is True
        assert strategy.category.value == "conflict"

    def test_circular_dependency_recovery_steps(self):
        """Test recovery steps for circular dependency."""
        manager = get_error_recovery_manager()
        steps = manager.get_remediation_steps("CIRCULAR_DEPENDENCY")

        assert len(steps) > 0
        assert any("cycle" in str(s.action).lower() for s in steps)


class TestRollbackErrorHandling:
    """Test error handling for rollback operations."""

    def test_rollback_error_creation(self):
        """Test creating rollback error."""
        error = RollbackError(
            "Failed to rollback ADR changes",
            context={"checkpoint_id": "chk-001", "reason": "file locked"},
        )
        assert error.error_code == "ROLLBACK_ERROR"

    def test_rollback_error_escalation(self):
        """Test rollback error requires escalation."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("ROLLBACK_ERROR")

        # Rollback errors are system errors
        assert strategy.category.value == "system_error"
        assert strategy.escalation_needed is True

    def test_rollback_error_allows_retry(self):
        """Test rollback error escalates to SRE instead of auto-retry."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("ROLLBACK_ERROR")

        # Rollback errors escalate to SRE instead of auto-retry
        assert strategy.escalation_needed is True
        assert strategy.retry_backoff_ms > 0


class TestPartialFailureHandling:
    """Test partial failure scenarios."""

    def test_partial_result_with_multiple_errors(self):
        """Test handling multiple errors in partial result."""
        result = PartialResult(success=False, completed_count=5)
        result.add_error("ERROR1", "First error")
        result.add_error("ERROR2", "Second error")
        result.add_error("ERROR1", "Third error")

        assert result.failed_count == 3
        assert len(result.errors) == 3

    def test_partial_result_can_resume(self):
        """Test tracking whether operation can resume."""
        result = PartialResult(success=False)
        result.can_resume = True
        result.next_action = "retry from checkpoint"

        assert result.can_resume is True
        assert "checkpoint" in result.next_action

    def test_partial_result_partial_data(self):
        """Test tracking partial data from failed operation."""
        result = PartialResult(success=False)
        result.partial_data = {"completed_specs": ["spec1", "spec2"]}

        assert "spec1" in result.partial_data["completed_specs"]

    def test_partial_result_summary_with_context(self):
        """Test partial result summary includes context."""
        result = PartialResult(success=True, completed_count=3)
        result.failed_count = 2
        result.add_error("ERROR", "Failed")
        result.next_action = "retry with different strategy"

        summary = result.summary()
        assert "Partial success" in summary
        assert "3" in summary


class TestErrorMessageFormatting:
    """Test error message formatting and display."""

    def test_error_with_context_formatting(self):
        """Test error string includes context."""
        error = ValidationError(
            "Invalid format",
            context={"spec_id": "test-spec", "version": "1.0"},
        )
        error_str = str(error)

        assert "VALIDATION_ERROR" in error_str
        assert "Invalid format" in error_str
        assert "test-spec" in error_str

    def test_remediation_formatting(self):
        """Test remediation steps formatting."""
        manager = get_error_recovery_manager()
        formatted = manager.format_remediation("VALIDATION_ERROR")

        assert "Remediation steps" in formatted
        assert "Step" in formatted
        assert ":" in formatted

    def test_error_category_display(self):
        """Test error category is user-friendly."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("VALIDATION_ERROR")

        assert strategy.category.value in [
            "user_recoverable",
            "system",
            "timeout",
            "validation",
            "conflict",
            "unknown",
        ]


class TestErrorRecoveryIntegration:
    """Test error recovery integration across subsystems."""

    def test_get_recovery_strategy_for_error(self):
        """Test getting recovery strategy for specific error."""
        manager = get_error_recovery_manager()

        error_codes = [
            "VALIDATION_ERROR",
            "APPROVAL_TIMEOUT",
            "CIRCULAR_DEPENDENCY",
            "ROLLBACK_ERROR",
        ]

        for code in error_codes:
            strategy = manager.get_strategy(code)
            assert strategy is not None
            assert strategy.error_code == code

    def test_remediation_steps_ordered(self):
        """Test remediation steps are properly ordered."""
        manager = get_error_recovery_manager()
        steps = manager.get_remediation_steps("FILE_OPERATION_ERROR")

        if len(steps) > 1:
            for i, step in enumerate(steps):
                assert step.step_number == i + 1

    def test_fallback_action_available(self):
        """Test fallback actions for non-critical errors."""
        manager = ErrorRecoveryManager()

        def fallback():
            return {"status": "degraded", "message": "Using fallback"}

        strategy = manager.strategies.get("VALIDATION_ERROR")
        if strategy and strategy.fallback_action:
            result = strategy.fallback_action()
            assert result is not None


class TestErrorHandlingBestPractices:
    """Test error handling follows best practices."""

    def test_error_codes_consistent(self):
        """Test error codes are consistent across system."""
        manager = get_error_recovery_manager()

        # All strategies should have matching error codes
        for code, strategy in manager.strategies.items():
            assert strategy.error_code == code

    def test_error_severity_consistent(self):
        """Test error severity matches category."""
        manager = get_error_recovery_manager()

        for code, strategy in manager.strategies.items():
            # Timeout errors should be WARNING
            if "TIMEOUT" in code:
                assert strategy.severity.value == "warning"
            # Critical system errors should be ERROR or CRITICAL
            elif strategy.category.value == "system":
                assert strategy.severity.value in ["error", "critical"]

    def test_error_all_have_remediation(self):
        """Test all recoverable errors have remediation steps."""
        manager = get_error_recovery_manager()

        for code, strategy in manager.strategies.items():
            if strategy.is_recoverable:
                steps = manager.get_remediation_steps(code)
                assert len(steps) > 0, f"{code} is recoverable but has no steps"

    def test_partial_result_tracks_counts(self):
        """Test PartialResult tracks success/failure counts."""
        result = PartialResult(success=False)

        for i in range(5):
            if i % 2 == 0:
                result.completed_count += 1
            else:
                result.failed_count += 1

        assert result.completed_count == 3
        assert result.failed_count == 2
        assert result.completed_count + result.failed_count == 5


class TestErrorDebugInfo:
    """Test error handling with debug information."""

    def test_error_with_full_context(self):
        """Test error includes all debug context."""
        error = ValidationError(
            "Invalid spec",
            context={
                "spec_id": "test",
                "timestamp": datetime.now().isoformat(),
                "file": "test.py",
                "line": 42,
            },
        )
        error_str = str(error)
        assert "test" in error_str

    def test_error_recovery_manager_consistency(self):
        """Test error recovery manager is consistent."""
        manager1 = get_error_recovery_manager()
        manager2 = get_error_recovery_manager()

        # Same instance
        assert manager1 is manager2

        # Same strategies
        assert len(manager1.strategies) == len(manager2.strategies)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
