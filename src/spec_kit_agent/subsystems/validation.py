"""Consistency validation subsystem for spec-plan-task-code-test alignment.

Validates consistency across the artifact hierarchy:
- Spec → Plan (plan covers all spec acceptance_criteria)
- Plan → Task (tasks cover all plan sections)
- Task → Code (code references match task IDs)
- Task → Test (tests cover task acceptance_criteria)
- Code → Spec (code changes align with spec constraints)

Supports shallow (structure) and deep (AST analysis, coverage) validation
with bypass mechanism and escalation thresholds.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from spec_kit_agent.utils import get_logger
from spec_kit_agent.models.spec import Spec

logger = get_logger(__name__)


class ValidationLevel(str, Enum):
    """Validation severity levels."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ValidationType(str, Enum):
    """Types of consistency validation."""

    SPEC_PLAN = "spec_plan"  # Spec → Plan coverage
    PLAN_TASK = "plan_task"  # Plan → Task coverage
    TASK_CODE = "task_code"  # Task → Code alignment
    TASK_TEST = "task_test"  # Task → Test coverage
    CODE_SPEC = "code_spec"  # Code changes vs spec constraints
    STRUCTURE = "structure"  # Basic structure and IDs


@dataclass
class ValidationIssue:
    """A single validation issue found."""

    validation_type: ValidationType
    level: ValidationLevel
    artifact_id: str
    artifact_type: str  # "spec", "plan", "task", "code", "test"
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    affected_artifacts: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "validation_type": self.validation_type.value,
            "level": self.level.value,
            "artifact_id": self.artifact_id,
            "artifact_type": self.artifact_type,
            "message": self.message,
            "details": self.details,
            "affected_artifacts": self.affected_artifacts,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class BypassRecord:
    """Record of a validation bypass."""

    bypass_id: str
    artifact_id: str
    validation_type: ValidationType
    reason: str
    approver_role: str
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: datetime = field(default_factory=lambda: datetime.now() + timedelta(days=30))
    is_active: bool = True

    @property
    def is_expired(self) -> bool:
        """Check if bypass has expired."""
        return datetime.now() > self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "bypass_id": self.bypass_id,
            "artifact_id": self.artifact_id,
            "validation_type": self.validation_type.value,
            "reason": self.reason,
            "approver_role": self.approver_role,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "is_active": self.is_active,
            "is_expired": self.is_expired,
        }


@dataclass
class ValidationResult:
    """Result of a validation run."""

    artifact_id: str
    validation_mode: str  # "shallow" or "deep"
    passed: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    bypassed_issues: List[ValidationIssue] = field(default_factory=list)
    validation_elapsed_ms: int = 0
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def issue_count(self) -> int:
        """Total issues (including bypassed)."""
        return len(self.issues) + len(self.bypassed_issues)

    @property
    def error_count(self) -> int:
        """Count of ERROR or CRITICAL issues."""
        return sum(
            1 for i in self.issues if i.level in [ValidationLevel.ERROR, ValidationLevel.CRITICAL]
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "artifact_id": self.artifact_id,
            "validation_mode": self.validation_mode,
            "passed": self.passed,
            "issue_count": self.issue_count,
            "error_count": self.error_count,
            "issues": [i.to_dict() for i in self.issues],
            "bypassed_issues": [i.to_dict() for i in self.bypassed_issues],
            "validation_elapsed_ms": self.validation_elapsed_ms,
            "timestamp": self.timestamp.isoformat(),
        }


class ValidationException(Exception):
    """Base exception for validation errors."""

    pass


class EscalationThreshold(Exception):
    """Raised when escalation threshold is exceeded."""

    pass


class ConsistencyValidator:
    """Validates consistency across artifacts."""

    def __init__(self, bypass_limit_per_artifact: int = 3):
        """Initialize validator.

        Args:
            bypass_limit_per_artifact: Max bypasses per artifact (4th requires CTO approval)
        """
        self.bypass_limit = bypass_limit_per_artifact
        self.bypasses: Dict[str, List[BypassRecord]] = {}
        self.validation_history: Dict[str, List[ValidationResult]] = {}

        logger.info(
            "ConsistencyValidator initialized",
            context={"bypass_limit": bypass_limit_per_artifact},
        )

    def validate_structure(
        self, artifact: Dict[str, Any], artifact_type: str
    ) -> List[ValidationIssue]:
        """Perform shallow validation: check structure, IDs, required fields.

        Args:
            artifact: Artifact to validate (dict)
            artifact_type: Type of artifact ("spec", "plan", "task", "code", "test")

        Returns:
            List of validation issues found
        """
        issues = []
        artifact_id = artifact.get("id", "unknown")

        # Check required fields based on type
        required_fields = {
            "spec": ["id", "title", "summary", "acceptance_criteria"],
            "plan": ["id", "spec_id", "title"],
            "task": ["id", "plan_id", "title"],
            "code": ["id", "task_id", "file_path"],
            "test": ["id", "task_id", "name"],
        }

        required = required_fields.get(artifact_type, ["id"])
        missing_fields = [f for f in required if f not in artifact or not artifact[f]]

        if missing_fields:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.STRUCTURE,
                    level=ValidationLevel.ERROR,
                    artifact_id=artifact_id,
                    artifact_type=artifact_type,
                    message=f"Missing required fields: {', '.join(missing_fields)}",
                    details={"missing_fields": missing_fields},
                )
            )

        # Check for ID format consistency
        if artifact_id and not self._is_valid_id(artifact_id):
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.STRUCTURE,
                    level=ValidationLevel.WARNING,
                    artifact_id=artifact_id,
                    artifact_type=artifact_type,
                    message=f"Invalid ID format: {artifact_id}",
                    details={"artifact_id": artifact_id},
                )
            )

        return issues

    def validate_spec_plan_coverage(
        self, spec: Dict[str, Any], plan: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Validate that plan covers all spec acceptance_criteria.

        Args:
            spec: Spec artifact
            plan: Plan artifact

        Returns:
            List of validation issues
        """
        issues = []
        spec_id = spec.get("id", "unknown")
        plan_id = plan.get("id", "unknown")

        # Check spec_id references
        if plan.get("spec_id") != spec_id:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.SPEC_PLAN,
                    level=ValidationLevel.ERROR,
                    artifact_id=spec_id,
                    artifact_type="spec",
                    message=f"Plan spec_id mismatch: plan references {plan.get('spec_id')}, expected {spec_id}",
                    details={"spec_id": spec_id, "plan_spec_id": plan.get("spec_id")},
                    affected_artifacts=[plan_id],
                )
            )

        # Check that plan has tasks/sections
        plan_sections = plan.get("sections", [])
        if not plan_sections:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.SPEC_PLAN,
                    level=ValidationLevel.WARNING,
                    artifact_id=spec_id,
                    artifact_type="spec",
                    message="Plan has no sections/tasks",
                    affected_artifacts=[plan_id],
                )
            )

        # Check criteria coverage (basic: at least one task per criteria)
        criteria_count = len(spec.get("acceptance_criteria", []))
        task_count = len(plan_sections)

        if task_count == 0 and criteria_count > 0:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.SPEC_PLAN,
                    level=ValidationLevel.ERROR,
                    artifact_id=spec_id,
                    artifact_type="spec",
                    message=f"Plan has no tasks for {criteria_count} spec criteria",
                    details={"criteria_count": criteria_count, "task_count": task_count},
                    affected_artifacts=[plan_id],
                )
            )

        return issues

    def validate_plan_task_coverage(
        self, plan: Dict[str, Any], tasks: List[Dict[str, Any]]
    ) -> List[ValidationIssue]:
        """Validate that tasks cover all plan sections.

        Args:
            plan: Plan artifact
            tasks: List of task artifacts

        Returns:
            List of validation issues
        """
        issues = []
        plan_id = plan.get("id", "unknown")
        task_ids = {t.get("id") for t in tasks}

        # Check that all plan sections reference valid tasks
        for section in plan.get("sections", []):
            section_tasks = section.get("tasks", [])
            invalid_tasks = [t for t in section_tasks if t not in task_ids]

            if invalid_tasks:
                issues.append(
                    ValidationIssue(
                        validation_type=ValidationType.PLAN_TASK,
                        level=ValidationLevel.WARNING,
                        artifact_id=plan_id,
                        artifact_type="plan",
                        message=f"Section references invalid task IDs: {invalid_tasks}",
                        details={
                            "invalid_task_ids": invalid_tasks,
                            "section": section.get("title"),
                        },
                    )
                )

        # Check that all tasks reference this plan
        for task in tasks:
            if task.get("plan_id") != plan_id:
                issues.append(
                    ValidationIssue(
                        validation_type=ValidationType.PLAN_TASK,
                        level=ValidationLevel.WARNING,
                        artifact_id=plan_id,
                        artifact_type="plan",
                        message=f"Task {task.get('id')} has wrong plan_id: {task.get('plan_id')}",
                        affected_artifacts=[task.get("id")],
                    )
                )

        return issues

    def validate_task_code_alignment(
        self, task: Dict[str, Any], code_files: List[Dict[str, Any]]
    ) -> List[ValidationIssue]:
        """Validate that code changes align with task requirements.

        Args:
            task: Task artifact
            code_files: List of code file artifacts

        Returns:
            List of validation issues
        """
        issues = []
        task_id = task.get("id", "unknown")
        code_file_count = len([c for c in code_files if c.get("task_id") == task_id])

        if code_file_count == 0:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.TASK_CODE,
                    level=ValidationLevel.WARNING,
                    artifact_id=task_id,
                    artifact_type="task",
                    message="Task has no associated code files",
                )
            )

        return issues

    def validate_task_test_coverage(
        self, task: Dict[str, Any], tests: List[Dict[str, Any]]
    ) -> List[ValidationIssue]:
        """Validate that tests cover task acceptance_criteria.

        Args:
            task: Task artifact
            tests: List of test artifacts

        Returns:
            List of validation issues
        """
        issues = []
        task_id = task.get("id", "unknown")
        criteria_count = len(task.get("acceptance_criteria", []))
        task_tests = [t for t in tests if t.get("task_id") == task_id]
        test_count = len(task_tests)

        if criteria_count > 0 and test_count == 0:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.TASK_TEST,
                    level=ValidationLevel.ERROR,
                    artifact_id=task_id,
                    artifact_type="task",
                    message=f"Task has {criteria_count} criteria but no tests",
                    details={"criteria_count": criteria_count, "test_count": test_count},
                )
            )
        elif test_count > 0 and test_count < criteria_count:
            issues.append(
                ValidationIssue(
                    validation_type=ValidationType.TASK_TEST,
                    level=ValidationLevel.WARNING,
                    artifact_id=task_id,
                    artifact_type="task",
                    message=f"Incomplete test coverage: {test_count} tests for {criteria_count} criteria",
                    details={"criteria_count": criteria_count, "test_count": test_count},
                )
            )

        return issues

    def validate_code_spec_compliance(
        self, spec: Dict[str, Any], code_changes: Dict[str, Any]
    ) -> List[ValidationIssue]:
        """Validate that code changes comply with spec constraints.

        Args:
            spec: Spec artifact
            code_changes: Dict with changed files and operations

        Returns:
            List of validation issues
        """
        issues = []
        spec_id = spec.get("id", "unknown")
        constraints = spec.get("constraints", [])

        # Check for backwards compatibility constraint violations
        if any("backwards" in c.lower() for c in constraints):
            deleted_files = code_changes.get("deleted_files", [])
            if deleted_files:
                issues.append(
                    ValidationIssue(
                        validation_type=ValidationType.CODE_SPEC,
                        level=ValidationLevel.WARNING,
                        artifact_id=spec_id,
                        artifact_type="spec",
                        message=f"Spec requires backwards compatibility but {len(deleted_files)} files deleted",
                        details={"deleted_files": deleted_files},
                    )
                )

        return issues

    def check_escalation(self, artifact_id: str, validation_type: ValidationType) -> bool:
        """Check if escalation threshold exceeded for this artifact.

        Returns:
            True if escalation needed (4+ failures), False otherwise
        """
        history = self.validation_history.get(artifact_id, [])

        # Count failures of this type
        failures = sum(
            1
            for r in history
            if not r.passed and any(i.validation_type == validation_type for i in r.issues)
        )

        return failures >= 4

    def can_bypass(self, artifact_id: str) -> bool:
        """Check if artifact can be bypassed (< bypass_limit bypasses).

        Returns:
            True if can bypass, False if exceeded limit
        """
        bypasses = self.bypasses.get(artifact_id, [])
        active_bypasses = [b for b in bypasses if b.is_active and not b.is_expired]
        return len(active_bypasses) < self.bypass_limit

    def create_bypass(
        self,
        artifact_id: str,
        validation_type: ValidationType,
        reason: str,
        approver_role: str,
    ) -> BypassRecord:
        """Create a bypass record for an issue.

        Args:
            artifact_id: ID of artifact to bypass
            validation_type: Type of validation to bypass
            reason: Reason for bypass
            approver_role: Role of approver

        Returns:
            BypassRecord

        Raises:
            ValidationException if bypass limit exceeded
        """
        if not self.can_bypass(artifact_id):
            raise ValidationException(
                f"Bypass limit exceeded for {artifact_id}. Requires CTO approval for additional bypasses."
            )

        bypass_id = f"bypass-{artifact_id}-{len(self.bypasses.get(artifact_id, []))}"
        bypass = BypassRecord(
            bypass_id=bypass_id,
            artifact_id=artifact_id,
            validation_type=validation_type,
            reason=reason,
            approver_role=approver_role,
        )

        if artifact_id not in self.bypasses:
            self.bypasses[artifact_id] = []

        self.bypasses[artifact_id].append(bypass)

        logger.info(
            f"Bypass created: {bypass_id}",
            context={"artifact_id": artifact_id, "reason": reason},
        )

        return bypass

    def _is_valid_id(self, artifact_id: str) -> bool:
        """Check if ID has valid format (alphanumeric with dashes)."""
        return bool(artifact_id) and all(c.isalnum() or c == "-" for c in artifact_id)
