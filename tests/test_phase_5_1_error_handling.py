"""Comprehensive error handling tests for Phase 5.1.

Tests all error handling, recovery, and remediation functionality:
- Error hierarchy and categorization
- Recovery strategies
- Remediation suggestions
- Partial failure handling
- Error formatting and display
"""

import pytest
from spec_kit_agent.utils.errors import (
    SpecKitError,
    ValidationError,
    ApprovalTimeoutError,
    CircularDependencyError,
    RollbackError,
    CheckpointError,
    FileOperationError,
    GitOperationError,
    ConfigurationError,
)
from spec_kit_agent.utils.error_recovery import (
    ErrorSeverity,
    ErrorCategory,
    RemediationSuggestion,
    ErrorRecoveryStrategy,
    PartialResult,
    ErrorRecoveryManager,
    get_error_recovery_manager,
)


class TestErrorHierarchy:
    """Test error hierarchy and base exception class."""

    def test_speckit_error_creation(self):
        """Test creating SpecKitError with message."""
        error = SpecKitError("Test error message")
        assert error.message == "Test error message"
        assert error.error_code == "SPECKIT_ERROR"
        assert error.context == {}

    def test_speckit_error_with_context(self):
        """Test SpecKitError with context dict."""
        context = {"spec_id": "auth-system", "feature": "auth"}
        error = SpecKitError("Test error", context=context)
        assert error.context == context
        assert "auth-system" in str(error)
        assert "auth" in str(error)

    def test_speckit_error_string_representation(self):
        """Test string representation of SpecKitError."""
        error = SpecKitError("Test error")
        assert str(error) == "SPECKIT_ERROR: Test error"

    def test_speckit_error_with_context_string(self):
        """Test string representation includes context."""
        error = SpecKitError("Test", context={"key": "value"})
        error_str = str(error)
        assert "SPECKIT_ERROR" in error_str
        assert "key=value" in error_str


class TestErrorTypes:
    """Test specific error types and error codes."""

    def test_validation_error(self):
        """Test ValidationError code."""
        error = ValidationError("Invalid spec")
        assert error.error_code == "VALIDATION_ERROR"

    def test_approval_timeout_error(self):
        """Test ApprovalTimeoutError code."""
        error = ApprovalTimeoutError("Approval timed out")
        assert error.error_code == "APPROVAL_TIMEOUT"

    def test_circular_dependency_error(self):
        """Test CircularDependencyError code."""
        error = CircularDependencyError("Cycle detected")
        assert error.error_code == "CIRCULAR_DEPENDENCY"

    def test_rollback_error(self):
        """Test RollbackError code."""
        error = RollbackError("Rollback failed")
        assert error.error_code == "ROLLBACK_ERROR"

    def test_checkpoint_error(self):
        """Test CheckpointError code."""
        error = CheckpointError("Checkpoint not found")
        assert error.error_code == "CHECKPOINT_ERROR"

    def test_file_operation_error(self):
        """Test FileOperationError code."""
        error = FileOperationError("File not found")
        assert error.error_code == "FILE_OPERATION_ERROR"

    def test_git_operation_error(self):
        """Test GitOperationError code."""
        error = GitOperationError("Git commit failed")
        assert error.error_code == "GIT_OPERATION_ERROR"

    def test_configuration_error(self):
        """Test ConfigurationError code."""
        error = ConfigurationError("Missing required config")
        assert error.error_code == "CONFIGURATION_ERROR"


class TestRemediationSuggestion:
    """Test RemediationSuggestion class."""

    def test_create_suggestion(self):
        """Test creating RemediationSuggestion."""
        suggestion = RemediationSuggestion(
            step_number=1,
            action="Check file",
            command="ls -la file.txt",
            rationale="Verify file exists",
            estimated_time=2,
        )
        assert suggestion.step_number == 1
        assert suggestion.action == "Check file"
        assert suggestion.command == "ls -la file.txt"
        assert suggestion.rationale == "Verify file exists"
        assert suggestion.estimated_time == 2

    def test_suggestion_formatting(self):
        """Test formatting suggestion for display."""
        suggestion = RemediationSuggestion(
            step_number=1,
            action="Check file",
            command="ls -la",
            rationale="Verify",
            estimated_time=2,
        )
        formatted = suggestion.format()
        assert "Step 1" in formatted
        assert "Check file" in formatted
        assert "ls -la" in formatted
        assert "Verify" in formatted
        assert "2s" in formatted


class TestErrorRecoveryStrategy:
    """Test ErrorRecoveryStrategy class."""

    def test_create_strategy(self):
        """Test creating ErrorRecoveryStrategy."""
        strategy = ErrorRecoveryStrategy(
            error_code="TEST_ERROR",
            severity=ErrorSeverity.ERROR,
            category=ErrorCategory.USER_RECOVERABLE,
            is_recoverable=True,
        )
        assert strategy.error_code == "TEST_ERROR"
        assert strategy.severity == ErrorSeverity.ERROR
        assert strategy.category == ErrorCategory.USER_RECOVERABLE
        assert strategy.is_recoverable is True

    def test_strategy_with_remediation(self):
        """Test strategy with remediation steps."""
        steps = [
            RemediationSuggestion(1, "Step 1"),
            RemediationSuggestion(2, "Step 2"),
        ]
        strategy = ErrorRecoveryStrategy(
            error_code="TEST_ERROR",
            severity=ErrorSeverity.ERROR,
            category=ErrorCategory.USER_RECOVERABLE,
            is_recoverable=True,
            remediation_steps=steps,
        )
        assert len(strategy.remediation_steps) == 2


class TestPartialResult:
    """Test PartialResult class."""

    def test_create_partial_result(self):
        """Test creating PartialResult."""
        result = PartialResult(success=True, result="data")
        assert result.success is True
        assert result.result == "data"
        assert result.completed_count == 0
        assert result.failed_count == 0
        assert result.errors == []

    def test_partial_result_add_error(self):
        """Test adding errors to partial result."""
        result = PartialResult(success=False)
        result.add_error("TEST_ERROR", "Something failed", {"context": "value"})
        assert result.failed_count == 1
        assert len(result.errors) == 1
        assert result.errors[0]["error_code"] == "TEST_ERROR"
        assert result.errors[0]["message"] == "Something failed"

    def test_partial_result_summary_failed(self):
        """Test summary for failed operation."""
        result = PartialResult(success=False)
        result.add_error("ERROR", "Failed")
        result.add_error("ERROR", "Failed again")
        summary = result.summary()
        assert "failed" in summary.lower()
        assert "2" in summary

    def test_partial_result_summary_partial_success(self):
        """Test summary for partial success."""
        result = PartialResult(success=True, completed_count=5)
        result.failed_count = 2
        summary = result.summary()
        assert "Partial success" in summary
        assert "5" in summary
        assert "2" in summary

    def test_partial_result_summary_full_success(self):
        """Test summary for full success."""
        result = PartialResult(success=True, completed_count=10)
        summary = result.summary()
        assert "Success" in summary
        assert "10" in summary


class TestErrorRecoveryManager:
    """Test ErrorRecoveryManager class."""

    def test_manager_singleton(self):
        """Test ErrorRecoveryManager singleton."""
        manager1 = get_error_recovery_manager()
        manager2 = get_error_recovery_manager()
        assert manager1 is manager2

    def test_manager_has_default_strategies(self):
        """Test manager registers default strategies."""
        manager = ErrorRecoveryManager()
        assert "VALIDATION_ERROR" in manager.strategies
        assert "CIRCULAR_DEPENDENCY" in manager.strategies
        assert "APPROVAL_TIMEOUT" in manager.strategies
        assert "ROLLBACK_ERROR" in manager.strategies

    def test_register_strategy(self):
        """Test registering custom strategy."""
        manager = ErrorRecoveryManager()
        strategy = ErrorRecoveryStrategy(
            error_code="CUSTOM_ERROR",
            severity=ErrorSeverity.WARNING,
            category=ErrorCategory.UNKNOWN,
            is_recoverable=False,
        )
        manager.register_strategy(strategy)
        assert "CUSTOM_ERROR" in manager.strategies
        assert manager.strategies["CUSTOM_ERROR"] is strategy

    def test_get_strategy(self):
        """Test retrieving strategy."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("VALIDATION_ERROR")
        assert strategy is not None
        assert strategy.error_code == "VALIDATION_ERROR"

    def test_get_missing_strategy(self):
        """Test retrieving non-existent strategy."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("NONEXISTENT_ERROR")
        assert strategy is None

    def test_get_remediation_steps(self):
        """Test getting remediation steps."""
        manager = get_error_recovery_manager()
        steps = manager.get_remediation_steps("VALIDATION_ERROR")
        assert len(steps) > 0
        assert all(isinstance(step, RemediationSuggestion) for step in steps)

    def test_get_remediation_empty(self):
        """Test getting remediation for unknown error."""
        manager = get_error_recovery_manager()
        steps = manager.get_remediation_steps("UNKNOWN_ERROR")
        assert steps == []

    def test_format_remediation(self):
        """Test formatting remediation for display."""
        manager = get_error_recovery_manager()
        formatted = manager.format_remediation("VALIDATION_ERROR")
        assert "Remediation steps" in formatted
        assert "Step" in formatted

    def test_format_remediation_unknown(self):
        """Test formatting for unknown error."""
        manager = get_error_recovery_manager()
        formatted = manager.format_remediation("UNKNOWN_ERROR")
        assert "No remediation available" in formatted

    def test_is_recoverable(self):
        """Test checking if error is recoverable."""
        manager = get_error_recovery_manager()
        assert manager.is_recoverable("VALIDATION_ERROR") is True
        assert manager.is_recoverable("UNKNOWN_ERROR") is False

    def test_get_fallback(self):
        """Test getting fallback action."""
        manager = ErrorRecoveryManager()

        def fallback_fn():
            return "fallback"

        strategy = ErrorRecoveryStrategy(
            error_code="TEST_ERROR",
            severity=ErrorSeverity.ERROR,
            category=ErrorCategory.UNKNOWN,
            is_recoverable=True,
            fallback_action=fallback_fn,
        )
        manager.register_strategy(strategy)
        fallback = manager.get_fallback("TEST_ERROR")
        assert fallback is not None
        assert fallback() == "fallback"


class TestErrorCategories:
    """Test error categorization."""

    def test_user_recoverable_category(self):
        """Test user-recoverable errors."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("VALIDATION_ERROR")
        assert strategy.category == ErrorCategory.USER_RECOVERABLE

    def test_system_error_category(self):
        """Test system error category."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("FILE_OPERATION_ERROR")
        assert strategy.category == ErrorCategory.SYSTEM_ERROR

    def test_timeout_category(self):
        """Test timeout error category."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("APPROVAL_TIMEOUT")
        assert strategy.category == ErrorCategory.TIMEOUT

    def test_conflict_category(self):
        """Test conflict error category."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("CIRCULAR_DEPENDENCY")
        assert strategy.category == ErrorCategory.CONFLICT


class TestErrorSeverity:
    """Test error severity levels."""

    def test_severity_levels(self):
        """Test severity level enum."""
        assert ErrorSeverity.INFO.value == "info"
        assert ErrorSeverity.WARNING.value == "warning"
        assert ErrorSeverity.ERROR.value == "error"
        assert ErrorSeverity.CRITICAL.value == "critical"

    def test_validation_error_severity(self):
        """Test validation error is ERROR severity."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("VALIDATION_ERROR")
        assert strategy.severity == ErrorSeverity.ERROR

    def test_timeout_error_severity(self):
        """Test timeout error is WARNING severity."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("APPROVAL_TIMEOUT")
        assert strategy.severity == ErrorSeverity.WARNING


class TestErrorRetryStrategies:
    """Test retry configuration for errors."""

    def test_file_operation_retry_enabled(self):
        """Test file operations allow retries."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("FILE_OPERATION_ERROR")
        assert strategy.retry_enabled is True

    def test_git_operation_retry_enabled(self):
        """Test git operations allow retries."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("GIT_OPERATION_ERROR")
        assert strategy.retry_enabled is True

    def test_approval_timeout_no_retry(self):
        """Test approval timeouts don't auto-retry."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("APPROVAL_TIMEOUT")
        assert strategy.retry_enabled is False

    def test_retry_backoff_ms(self):
        """Test retry backoff configuration."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("FILE_OPERATION_ERROR")
        assert strategy.retry_backoff_ms > 0


class TestErrorEscalation:
    """Test escalation configuration."""

    def test_approval_timeout_escalation(self):
        """Test approval timeout escalation needed."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("APPROVAL_TIMEOUT")
        assert strategy.escalation_needed is True

    def test_circular_dependency_escalation(self):
        """Test circular dependency escalation needed."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("CIRCULAR_DEPENDENCY")
        assert strategy.escalation_needed is True

    def test_validation_error_no_escalation(self):
        """Test validation error doesn't need escalation."""
        manager = get_error_recovery_manager()
        strategy = manager.get_strategy("VALIDATION_ERROR")
        assert strategy.escalation_needed is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
