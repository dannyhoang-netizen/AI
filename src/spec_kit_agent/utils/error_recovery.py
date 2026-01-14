"""Error recovery and remediation system for SpecKit Agent.

Provides error recovery strategies, remediation suggestions, and partial failure handling
for all subsystems. Enables graceful degradation and user-friendly error messages.

Core Components:
- ErrorRecoveryStrategy: Recovery strategies for each error type
- RemediationSuggestion: User-facing remediation steps
- PartialResult: Partial success with error details
- ErrorRecoveryManager: Centralized error recovery orchestration

Features:
- Specific remediation steps for each error
- Fallback strategies for non-critical operations
- Partial failure handling (completed + error details)
- Structured logging with error context
- Stack traces only with --debug flag
- Error categorization (user-recoverable, system, critical)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Generic, TypeVar

T = TypeVar("T")


class ErrorSeverity(Enum):
    """Error severity levels."""

    INFO = "info"  # Informational
    WARNING = "warning"  # Non-critical
    ERROR = "error"  # User-recoverable
    CRITICAL = "critical"  # System-critical


class ErrorCategory(Enum):
    """Error categories for recovery strategy selection."""

    USER_RECOVERABLE = "user_recoverable"  # User can fix (missing file, invalid input)
    SYSTEM_ERROR = "system_error"  # System issue (git failure, permission denied)
    TIMEOUT = "timeout"  # Timeout/escalation
    VALIDATION = "validation"  # Validation failure
    CONFLICT = "conflict"  # Concurrent modification
    UNKNOWN = "unknown"  # Unknown error


@dataclass
class RemediationSuggestion:
    """User-facing remediation suggestions.

    Attributes:
        step_number: Order of remediation (1, 2, 3, ...)
        action: Action to take (e.g., "Run command X")
        command: Optional command to run
        rationale: Why this action helps
        estimated_time: Estimated time to complete (seconds)
    """

    step_number: int
    action: str
    command: str | None = None
    rationale: str | None = None
    estimated_time: int | None = None

    def format(self) -> str:
        """Format remediation suggestion for display."""
        lines = [f"Step {self.step_number}: {self.action}"]
        if self.command:
            lines.append(f"  Command: {self.command}")
        if self.rationale:
            lines.append(f"  Reason: {self.rationale}")
        if self.estimated_time:
            lines.append(f"  Estimated time: {self.estimated_time}s")
        return "\n".join(lines)


@dataclass
class ErrorRecoveryStrategy:
    """Recovery strategy for specific error types.

    Attributes:
        error_code: Error code this strategy handles
        severity: Error severity level
        category: Error category for recovery selection
        is_recoverable: Whether error is user-recoverable
        fallback_action: Optional fallback for non-critical operations
        remediation_steps: Ordered list of remediation steps
        escalation_needed: Whether escalation required
        retry_enabled: Whether retry is safe
        retry_backoff_ms: Backoff between retries (milliseconds)
    """

    error_code: str
    severity: ErrorSeverity
    category: ErrorCategory
    is_recoverable: bool
    fallback_action: Callable[[], Any] | None = None
    remediation_steps: list[RemediationSuggestion] = field(default_factory=list)
    escalation_needed: bool = False
    retry_enabled: bool = False
    retry_backoff_ms: int = 100


@dataclass
class PartialResult(Generic[T]):
    """Partial success result with error details.

    Used when one or more sub-operations fail but others succeed.
    Enables graceful degradation and partial completion reporting.

    Attributes:
        success: Whether operation partially succeeded
        result: Completed portion of result (may be partial)
        completed_count: Number of successful operations
        failed_count: Number of failed operations
        errors: List of errors that occurred
        partial_data: Any data that was successfully processed
        next_action: Recommended next action
        can_resume: Whether operation can be resumed
    """

    success: bool
    result: T | None = None
    completed_count: int = 0
    failed_count: int = 0
    errors: list[dict] = field(default_factory=list)
    partial_data: dict = field(default_factory=dict)
    next_action: str | None = None
    can_resume: bool = False

    def add_error(
        self,
        error_code: str,
        message: str,
        context: dict | None = None,
    ) -> None:
        """Add error to partial result.

        Args:
            error_code: Machine-readable error code
            message: Human-readable error message
            context: Optional error context
        """
        self.errors.append(
            {
                "error_code": error_code,
                "message": message,
                "context": context or {},
            }
        )
        self.failed_count += 1

    def summary(self) -> str:
        """Get human-readable summary of partial result."""
        if not self.success:
            return f"Operation failed: {self.failed_count} errors"

        if self.completed_count > 0 and self.failed_count > 0:
            return (
                f"Partial success: {self.completed_count} completed, " f"{self.failed_count} failed"
            )

        if self.completed_count > 0:
            return f"Success: {self.completed_count} completed"

        return "No operations completed"


class ErrorRecoveryManager:
    """Centralized error recovery and remediation orchestration.

    Manages recovery strategies for all error types, suggests remediation,
    and coordinates error handling across subsystems.
    """

    def __init__(self) -> None:
        """Initialize ErrorRecoveryManager with default strategies."""
        self.strategies: dict[str, ErrorRecoveryStrategy] = {}
        self._register_default_strategies()

    def _register_default_strategies(self) -> None:
        """Register default recovery strategies for all error types."""
        # Validation errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="VALIDATION_ERROR",
                severity=ErrorSeverity.ERROR,
                category=ErrorCategory.USER_RECOVERABLE,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Review error message for validation issue",
                        rationale="Error message indicates what validation failed",
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Check specification format and required fields",
                        command="python -m spec_kit_agent validate --fix",
                        rationale="Auto-fix can resolve common validation issues",
                        estimated_time=5,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Review .specify/templates for spec format",
                        rationale="Templates show correct spec structure",
                    ),
                ],
                escalation_needed=False,
                retry_enabled=False,
            )
        )

        # Circular dependency errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="CIRCULAR_DEPENDENCY",
                severity=ErrorSeverity.ERROR,
                category=ErrorCategory.CONFLICT,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Review cycle detection output",
                        rationale="Understand which specs are involved in cycle",
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Select resolution strategy (split/consolidate/remove/adr)",
                        rationale="Each strategy has tradeoffs; pick best fit",
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Approve cycle resolution with architect",
                        command="spec-kit-agent approve --resolution <id>",
                        rationale="Architect approval ensures quality",
                        estimated_time=10,
                    ),
                ],
                escalation_needed=True,
                retry_enabled=False,
            )
        )

        # Approval timeout errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="APPROVAL_TIMEOUT",
                severity=ErrorSeverity.WARNING,
                category=ErrorCategory.TIMEOUT,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Check approval status",
                        command="spec-kit-agent status --decision <id>",
                        rationale="See current approval state",
                        estimated_time=2,
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Escalate to manager if needed",
                        command="spec-kit-agent escalate --decision <id>",
                        rationale="Manager can approve or reassign",
                        estimated_time=15,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Wait for approval response",
                        rationale="Manager will respond to escalation",
                    ),
                ],
                escalation_needed=True,
                retry_enabled=False,
            )
        )

        # Rollback errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="ROLLBACK_ERROR",
                severity=ErrorSeverity.ERROR,
                category=ErrorCategory.SYSTEM_ERROR,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Check rollback safety checks",
                        command="spec-kit-agent validate --rollback-safety",
                        rationale="Verify rollback is safe to execute",
                        estimated_time=5,
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Review rollback plan",
                        command="spec-kit-agent rollback --dry-run",
                        rationale="See what will be reverted",
                        estimated_time=3,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Retry rollback with escalation to SRE",
                        command="spec-kit-agent rollback --force",
                        rationale="SRE can force rollback if needed",
                        estimated_time=30,
                    ),
                ],
                escalation_needed=True,
                retry_enabled=False,
            )
        )

        # File operation errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="FILE_OPERATION_ERROR",
                severity=ErrorSeverity.ERROR,
                category=ErrorCategory.SYSTEM_ERROR,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Check file path and permissions",
                        command="ls -la <file_path>",
                        rationale="Verify file exists and is readable",
                        estimated_time=1,
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Check disk space",
                        command="df -h",
                        rationale="File operation may fail if disk full",
                        estimated_time=1,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Fix file permissions or path",
                        rationale="Correct permissions or move file to valid location",
                        estimated_time=5,
                    ),
                ],
                escalation_needed=False,
                retry_enabled=True,
                retry_backoff_ms=500,
            )
        )

        # Git operation errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="GIT_OPERATION_ERROR",
                severity=ErrorSeverity.ERROR,
                category=ErrorCategory.SYSTEM_ERROR,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Check git status",
                        command="git status",
                        rationale="See current git state and conflicts",
                        estimated_time=2,
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Resolve merge conflicts if present",
                        command="git diff",
                        rationale="Manual resolution may be needed",
                        estimated_time=10,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Retry git operation",
                        command="spec-kit-agent --retry",
                        rationale="After conflicts resolved, retry",
                        estimated_time=5,
                    ),
                ],
                escalation_needed=False,
                retry_enabled=True,
                retry_backoff_ms=1000,
            )
        )

        # Checkpoint errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="CHECKPOINT_ERROR",
                severity=ErrorSeverity.WARNING,
                category=ErrorCategory.SYSTEM_ERROR,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="List available checkpoints",
                        command="spec-kit-agent checkpoint --list",
                        rationale="Find valid checkpoint to restore",
                        estimated_time=2,
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Load alternative checkpoint",
                        command="spec-kit-agent checkpoint --load <id>",
                        rationale="Use older checkpoint to restore workflow",
                        estimated_time=5,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Resume workflow from checkpoint",
                        rationale="Workflow continues from checkpoint state",
                    ),
                ],
                escalation_needed=False,
                retry_enabled=False,
            )
        )

        # Configuration errors
        self.register_strategy(
            ErrorRecoveryStrategy(
                error_code="CONFIGURATION_ERROR",
                severity=ErrorSeverity.ERROR,
                category=ErrorCategory.USER_RECOVERABLE,
                is_recoverable=True,
                remediation_steps=[
                    RemediationSuggestion(
                        step_number=1,
                        action="Review configuration error message",
                        rationale="Error indicates which config is invalid",
                    ),
                    RemediationSuggestion(
                        step_number=2,
                        action="Check config.yaml format and required fields",
                        command="cat .specify/config.yaml",
                        rationale="See valid configuration format",
                        estimated_time=2,
                    ),
                    RemediationSuggestion(
                        step_number=3,
                        action="Fix configuration and retry",
                        rationale="Corrected config resolves error",
                        estimated_time=5,
                    ),
                ],
                escalation_needed=False,
                retry_enabled=True,
                retry_backoff_ms=200,
            )
        )

    def register_strategy(self, strategy: ErrorRecoveryStrategy) -> None:
        """Register a recovery strategy for error code.

        Args:
            strategy: ErrorRecoveryStrategy to register
        """
        self.strategies[strategy.error_code] = strategy

    def get_strategy(self, error_code: str) -> ErrorRecoveryStrategy | None:
        """Get recovery strategy for error code.

        Args:
            error_code: Error code to look up

        Returns:
            ErrorRecoveryStrategy or None if not registered
        """
        return self.strategies.get(error_code)

    def get_remediation_steps(self, error_code: str) -> list[RemediationSuggestion]:
        """Get remediation steps for error code.

        Args:
            error_code: Error code to look up

        Returns:
            List of RemediationSuggestion objects
        """
        strategy = self.get_strategy(error_code)
        if strategy:
            return strategy.remediation_steps
        return []

    def format_remediation(self, error_code: str) -> str:
        """Format remediation steps for display.

        Args:
            error_code: Error code to look up

        Returns:
            Formatted string with all remediation steps
        """
        steps = self.get_remediation_steps(error_code)
        if not steps:
            return "No remediation available for this error."

        lines = ["Remediation steps:"]
        for step in steps:
            lines.append(step.format())
        return "\n".join(lines)

    def is_recoverable(self, error_code: str) -> bool:
        """Check if error is user-recoverable.

        Args:
            error_code: Error code to check

        Returns:
            True if recoverable, False otherwise
        """
        strategy = self.get_strategy(error_code)
        if strategy:
            return strategy.is_recoverable
        return False

    def get_fallback(self, error_code: str) -> Callable[[], Any] | None:
        """Get fallback action for non-critical operation.

        Args:
            error_code: Error code to look up

        Returns:
            Callable fallback or None
        """
        strategy = self.get_strategy(error_code)
        if strategy:
            return strategy.fallback_action
        return None


# Singleton instance
_error_recovery_manager = ErrorRecoveryManager()


def get_error_recovery_manager() -> ErrorRecoveryManager:
    """Get singleton ErrorRecoveryManager instance."""
    return _error_recovery_manager
