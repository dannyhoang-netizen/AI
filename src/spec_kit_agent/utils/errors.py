"""Error handling and exception hierarchy for SpecKit Agent.

This module defines the complete exception hierarchy for all subsystems,
enabling structured error handling with error codes, context, and audit trails.

Exception Classes:
- SpecKitError: Base exception for all SpecKit Agent errors
- ValidationError: Specification validation failures
- ApprovalTimeoutError: Approval decision timeout
- CircularDependencyError: Circular dependency detection
- RollbackError: Rollback operation failures
- CheckpointError: Checkpoint restore failures
- FileOperationError: File I/O failures
- GitOperationError: Git operation failures
- ConfigurationError: Configuration validation failures

Each exception:
- Has a unique error code (UPPERCASE_WITH_UNDERSCORES)
- Supports optional context dict for structured data
- Inherits from SpecKitError for centralized handling
- Can be caught by type for specific error handling
- Includes message and context in string representation

Usage:
    try:
        validate_spec(spec)
    except ValidationError as e:
        logger.error(f"Validation failed: {e}", context=e.context)
"""


class SpecKitError(Exception):
    """Base exception for all SpecKit Agent errors.

    All domain-specific exceptions inherit from this class,
    enabling centralized error handling and consistent error codes.

    Attributes:
        message: Human-readable error description
        error_code: Machine-readable error identifier (UPPERCASE_WITH_UNDERSCORES)
        context: Optional dict with additional error context
    """

    error_code: str = "SPECKIT_ERROR"

    def __init__(self, message: str, context: dict | None = None) -> None:
        """Initialize SpecKitError.

        Args:
            message: Human-readable error message
            context: Optional dict with error context (spec_id, feature, etc.)
        """
        super().__init__(message)
        self.message = message
        self.context = context or {}

    def __str__(self) -> str:
        """Return formatted error string with code and context."""
        if self.context:
            context_str = ", ".join(f"{k}={v}" for k, v in self.context.items())
            return f"{self.error_code}: {self.message} ({context_str})"
        return f"{self.error_code}: {self.message}"


class ValidationError(SpecKitError):
    """Specification validation failure.

    Raised when specification validation fails, including:
    - Invalid YAML syntax
    - Missing required fields
    - Type mismatches
    - Constraint violations
    - Schema incompatibilities
    """

    error_code = "VALIDATION_ERROR"


class ApprovalTimeoutError(SpecKitError):
    """Approval decision timeout.

    Raised when approval decision times out:
    - Approval wait exceeded timeout duration
    - Escalation required but not configured
    - Timeout during multi-approver workflow
    """

    error_code = "APPROVAL_TIMEOUT"


class CircularDependencyError(SpecKitError):
    """Circular dependency detection.

    Raised when circular dependencies detected in:
    - Spec dependencies
    - Task dependencies
    - Approval chains
    - Workflow states
    """

    error_code = "CIRCULAR_DEPENDENCY"


class RollbackError(SpecKitError):
    """Rollback operation failure.

    Raised when rollback operation fails:
    - Checkpoint not found
    - Rollback target invalid
    - Conflicts during rollback
    - Rollback safety checks failed
    """

    error_code = "ROLLBACK_ERROR"


class CheckpointError(SpecKitError):
    """Checkpoint restore failure.

    Raised when checkpoint operations fail:
    - Checkpoint not found
    - Checkpoint corrupted
    - Restore failed
    - Insufficient permissions for restore
    """

    error_code = "CHECKPOINT_ERROR"


class FileOperationError(SpecKitError):
    """File I/O operation failure.

    Raised when file operations fail:
    - File not found
    - Permission denied
    - Disk full
    - Read/write errors
    - Directory creation failed
    """

    error_code = "FILE_OPERATION_ERROR"


class GitOperationError(SpecKitError):
    """Git operation failure.

    Raised when git operations fail:
    - Commit failed
    - Merge conflict
    - Push/pull failure
    - Repository corrupted
    - Invalid commit reference
    """

    error_code = "GIT_OPERATION_ERROR"


class ConfigurationError(SpecKitError):
    """Configuration validation failure.

    Raised when configuration is invalid:
    - Missing required config
    - Invalid config format
    - Config type mismatch
    - Invalid file paths in config
    """

    error_code = "CONFIGURATION_ERROR"
