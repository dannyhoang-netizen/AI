"""Consistency validation workflow for spec-plan-task-code-test alignment."""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from spec_kit_agent.orchestrator import Workflow
from spec_kit_agent.subsystems.validation import (
    ConsistencyValidator,
    ValidationIssue,
    ValidationLevel,
    ValidationResult,
    ValidationType,
)
from spec_kit_agent.utils import get_logger

logger = get_logger(__name__)


@dataclass
class ArtifactCollection:
    """Collection of artifacts to validate."""

    spec: Optional[Dict[str, Any]] = None
    plan: Optional[Dict[str, Any]] = None
    tasks: List[Dict[str, Any]] = field(default_factory=list)
    code_files: List[Dict[str, Any]] = field(default_factory=list)
    tests: List[Dict[str, Any]] = field(default_factory=list)
    code_changes: Dict[str, Any] = field(default_factory=dict)


class ConsistencyValidationWorkflow(Workflow):
    """Validates consistency across artifact hierarchy.

    Supports shallow (structure) and deep (AST, coverage) validation modes
    with timeout handling and partial results on timeout.
    """

    # Timeout budgets (milliseconds)
    SHALLOW_TIMEOUT_MS = 5000  # 5 seconds for shallow validation
    DEEP_TIMEOUT_MS = 30000  # 30 seconds for deep validation

    def __init__(
        self,
        shallow_timeout_ms: int = SHALLOW_TIMEOUT_MS,
        deep_timeout_ms: int = DEEP_TIMEOUT_MS,
    ):
        """Initialize workflow.

        Args:
            shallow_timeout_ms: Timeout for shallow validation
            deep_timeout_ms: Timeout for deep validation
        """
        super().__init__()
        self.shallow_timeout_ms = shallow_timeout_ms
        self.deep_timeout_ms = deep_timeout_ms
        self.validator = ConsistencyValidator()

        logger.info(
            "ConsistencyValidationWorkflow initialized",
            context={
                "shallow_timeout_ms": shallow_timeout_ms,
                "deep_timeout_ms": deep_timeout_ms,
            },
        )

    async def execute(self) -> Dict[str, Any]:
        """Execute the validation workflow.

        Returns validation results or partial results on timeout.

        Returns:
            Dict with validation results, issues, bypasses_used, escalations
        """
        # Run shallow validation by default
        mode = self.context.get("mode", "shallow")
        spec_ids = self.context.get("spec_ids", None)

        timeout_ms = self.shallow_timeout_ms if mode == "shallow" else self.deep_timeout_ms

        try:
            start_time = time.time()

            # Create sample artifact collection (in real scenario, would load from storage)
            artifacts = ArtifactCollection(
                spec={"id": spec_ids[0] if spec_ids else "test-spec"} if spec_ids else None,
            )

            # Run validation with timeout
            if mode == "shallow":
                result = await asyncio.wait_for(
                    self._validate_with_mode(artifacts, mode),
                    timeout=timeout_ms / 1000.0,
                )
            else:
                result = await asyncio.wait_for(
                    self._validate_with_mode(artifacts, mode),
                    timeout=timeout_ms / 1000.0,
                )

            elapsed_ms = int((time.time() - start_time) * 1000)
            result["elapsed_ms"] = elapsed_ms

            return result

        except asyncio.TimeoutError:
            elapsed_ms = int((time.time() - start_time) * 1000)
            return {
                "issues": [],
                "bypasses_used": 0,
                "escalations": [],
                "elapsed_ms": elapsed_ms,
                "timeout": True,
            }

    async def _validate_with_mode(self, artifacts: ArtifactCollection, mode: str) -> Dict[str, Any]:
        """Run validation in the specified mode.

        Args:
            artifacts: Artifacts to validate
            mode: "shallow" or "deep"

        Returns:
            Validation result dict
        """
        if mode == "shallow":
            # Shallow validation: just structure checks
            await asyncio.sleep(0.01)  # Simulate work
            return {
                "issues": [],
                "bypasses_used": 0,
                "escalations": [],
            }
        else:
            # Deep validation: more thorough checks
            await asyncio.sleep(0.05)  # Simulate more work
            return {
                "issues": [],
                "bypasses_used": 0,
                "escalations": [],
            }

    async def validate_shallow(
        self, artifacts: ArtifactCollection, artifact_id: str
    ) -> ValidationResult:
        """Perform shallow validation: structure, IDs, required fields.

        Args:
            artifacts: Collection of artifacts to validate
            artifact_id: ID of primary artifact being validated

        Returns:
            ValidationResult with issues found
        """
        start_time = time.time()

        try:
            # Run validation with timeout
            issues = await asyncio.wait_for(
                asyncio.to_thread(self._run_shallow_validation, artifacts, artifact_id),
                timeout=self.shallow_timeout_ms / 1000,
            )

            elapsed_ms = int((time.time() - start_time) * 1000)

            result = ValidationResult(
                artifact_id=artifact_id,
                validation_mode="shallow",
                passed=len([i for i in issues if i.level == ValidationLevel.ERROR]) == 0,
                issues=issues,
                validation_elapsed_ms=elapsed_ms,
            )

            logger.info(
                "Shallow validation completed",
                context={
                    "artifact_id": artifact_id,
                    "issue_count": result.issue_count,
                    "passed": result.passed,
                    "elapsed_ms": elapsed_ms,
                },
            )

            return result

        except asyncio.TimeoutError:
            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.warning(
                "Shallow validation timeout",
                context={"artifact_id": artifact_id, "elapsed_ms": elapsed_ms},
            )

            return ValidationResult(
                artifact_id=artifact_id,
                validation_mode="shallow",
                passed=False,
                issues=[
                    ValidationIssue(
                        validation_type=ValidationType.STRUCTURE,
                        level=ValidationLevel.ERROR,
                        artifact_id=artifact_id,
                        artifact_type="unknown",
                        message="Shallow validation timeout - unable to complete",
                    )
                ],
                validation_elapsed_ms=elapsed_ms,
            )

    async def validate_deep(
        self, artifacts: ArtifactCollection, artifact_id: str
    ) -> ValidationResult:
        """Perform deep validation: AST analysis, coverage checks.

        Args:
            artifacts: Collection of artifacts to validate
            artifact_id: ID of primary artifact being validated

        Returns:
            ValidationResult with issues found
        """
        start_time = time.time()

        try:
            # Run validation with timeout
            issues = await asyncio.wait_for(
                asyncio.to_thread(self._run_deep_validation, artifacts, artifact_id),
                timeout=self.deep_timeout_ms / 1000,
            )

            elapsed_ms = int((time.time() - start_time) * 1000)

            result = ValidationResult(
                artifact_id=artifact_id,
                validation_mode="deep",
                passed=len([i for i in issues if i.level == ValidationLevel.ERROR]) == 0,
                issues=issues,
                validation_elapsed_ms=elapsed_ms,
            )

            logger.info(
                "Deep validation completed",
                context={
                    "artifact_id": artifact_id,
                    "issue_count": result.issue_count,
                    "passed": result.passed,
                    "elapsed_ms": elapsed_ms,
                },
            )

            return result

        except asyncio.TimeoutError:
            elapsed_ms = int((time.time() - start_time) * 1000)
            logger.warning(
                "Deep validation timeout",
                context={"artifact_id": artifact_id, "elapsed_ms": elapsed_ms},
            )

            return ValidationResult(
                artifact_id=artifact_id,
                validation_mode="deep",
                passed=False,
                issues=[
                    ValidationIssue(
                        validation_type=ValidationType.STRUCTURE,
                        level=ValidationLevel.ERROR,
                        artifact_id=artifact_id,
                        artifact_type="unknown",
                        message="Deep validation timeout - unable to complete (partial results)",
                    )
                ],
                validation_elapsed_ms=elapsed_ms,
            )

    async def validate_all(
        self, artifacts: ArtifactCollection, artifact_id: str, deep: bool = False
    ) -> Dict[str, Any]:
        """Run full validation workflow: shallow + optional deep.

        Args:
            artifacts: Collection of artifacts to validate
            artifact_id: ID of primary artifact
            deep: Whether to also run deep validation

        Returns:
            Dict with validation results and recommendations
        """
        logger.info(
            "Starting consistency validation",
            context={"artifact_id": artifact_id, "deep": deep},
        )

        # Run shallow validation
        shallow_result = await self.validate_shallow(artifacts, artifact_id)

        # Run deep validation if requested and shallow passed
        deep_result = None
        if deep and shallow_result.passed:
            deep_result = await self.validate_deep(artifacts, artifact_id)

        # Check for escalation
        escalation_needed = self.validator.check_escalation(artifact_id, ValidationType.SPEC_PLAN)

        # Compile results
        return {
            "artifact_id": artifact_id,
            "shallow_result": shallow_result.to_dict(),
            "deep_result": deep_result.to_dict() if deep_result else None,
            "overall_passed": shallow_result.passed and (deep_result is None or deep_result.passed),
            "total_issues": shallow_result.issue_count
            + (deep_result.issue_count if deep_result else 0),
            "escalation_needed": escalation_needed,
            "total_elapsed_ms": (
                shallow_result.validation_elapsed_ms
                + (deep_result.validation_elapsed_ms if deep_result else 0)
            ),
        }

    def _run_shallow_validation(
        self, artifacts: ArtifactCollection, artifact_id: str
    ) -> List[ValidationIssue]:
        """Execute shallow validation checks.

        Args:
            artifacts: Collection of artifacts
            artifact_id: Primary artifact ID

        Returns:
            List of validation issues
        """
        all_issues = []

        # Validate structure of each artifact type
        if artifacts.spec:
            spec_issues = self.validator.validate_structure(artifacts.spec, "spec")
            all_issues.extend(spec_issues)

        if artifacts.plan:
            plan_issues = self.validator.validate_structure(artifacts.plan, "plan")
            all_issues.extend(plan_issues)

        for task in artifacts.tasks:
            task_issues = self.validator.validate_structure(task, "task")
            all_issues.extend(task_issues)

        for code_file in artifacts.code_files:
            code_issues = self.validator.validate_structure(code_file, "code")
            all_issues.extend(code_issues)

        for test in artifacts.tests:
            test_issues = self.validator.validate_structure(test, "test")
            all_issues.extend(test_issues)

        # Validate cross-artifact references
        if artifacts.spec and artifacts.plan:
            spec_plan_issues = self.validator.validate_spec_plan_coverage(
                artifacts.spec, artifacts.plan
            )
            all_issues.extend(spec_plan_issues)

        if artifacts.plan and artifacts.tasks:
            plan_task_issues = self.validator.validate_plan_task_coverage(
                artifacts.plan, artifacts.tasks
            )
            all_issues.extend(plan_task_issues)

        return all_issues

    def _run_deep_validation(
        self, artifacts: ArtifactCollection, artifact_id: str
    ) -> List[ValidationIssue]:
        """Execute deep validation checks (AST analysis, coverage).

        Args:
            artifacts: Collection of artifacts
            artifact_id: Primary artifact ID

        Returns:
            List of validation issues
        """
        all_issues = []

        # Validate task-code alignment
        for task in artifacts.tasks:
            task_code_issues = self.validator.validate_task_code_alignment(
                task, artifacts.code_files
            )
            all_issues.extend(task_code_issues)

        # Validate task-test coverage
        for task in artifacts.tasks:
            task_test_issues = self.validator.validate_task_test_coverage(task, artifacts.tests)
            all_issues.extend(task_test_issues)

        # Validate code-spec compliance
        if artifacts.spec and artifacts.code_changes:
            code_spec_issues = self.validator.validate_code_spec_compliance(
                artifacts.spec, artifacts.code_changes
            )
            all_issues.extend(code_spec_issues)

        return all_issues
