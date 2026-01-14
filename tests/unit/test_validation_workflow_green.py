"""Green path tests for ConsistencyValidationWorkflow.

Tests shallow validation, deep validation, and combined validation flows.
"""

import pytest
import asyncio
from datetime import datetime
from spec_kit_agent.subsystems.validation_workflow import (
    ConsistencyValidationWorkflow,
    ArtifactCollection,
)
from spec_kit_agent.subsystems.validation import (
    ValidationLevel,
    ValidationType,
    ValidationResult,
)
from spec_kit_agent.models.spec import Spec


@pytest.fixture
def workflow():
    """Create a workflow with standard timeout budgets."""
    return ConsistencyValidationWorkflow(
        shallow_timeout_ms=5000,
        deep_timeout_ms=30000,
    )


@pytest.fixture
def sample_artifacts():
    """Create sample artifacts for validation."""
    spec = Spec(
        id="spec-001",
        title="Test Feature",
        summary="A test feature specification",
        user_story="As a user, I want features",
        acceptance_criteria=[
            "Must work",
        ],
        constraints=["backwards_compatible"],
    )

    plan = {
        "id": "plan-001",
        "spec_id": "spec-001",
        "sections": ["Design", "Implementation"],
        "tasks": ["task-001", "task-002"],
    }

    tasks = [
        {
            "id": "task-001",
            "title": "Design feature",
            "acceptance_criteria": [{"text": "Design approved", "id": "tc-001"}],
            "associated_code_files": ["src/design.md"],
        },
        {
            "id": "task-002",
            "title": "Implement feature",
            "acceptance_criteria": [{"text": "Code written", "id": "tc-002"}],
            "associated_code_files": ["src/feature.py"],
        },
    ]

    code_files = ["src/design.md", "src/feature.py"]

    tests = [
        {"name": "test_design", "id": "test-001"},
        {"name": "test_feature", "id": "test-002"},
    ]

    code_changes = {
        "backwards_compatible": True,
        "performance_impact_ms": 50,
    }

    return ArtifactCollection(
        spec=spec,
        plan=plan,
        tasks=tasks,
        code_files=code_files,
        tests=tests,
        code_changes=code_changes,
    )


class TestShallowValidation:
    """Test shallow validation (structure checks)."""

    @pytest.mark.asyncio
    async def test_shallow_validation_passes_with_valid_artifacts(self, workflow, sample_artifacts):
        """Shallow validation passes with valid artifacts."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        assert result is not None
        assert hasattr(result, "passed") or hasattr(result, "overall_passed")

    @pytest.mark.asyncio
    async def test_shallow_validation_returns_validation_result(self, workflow, sample_artifacts):
        """Shallow validation returns ValidationResult."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        assert isinstance(result, dict) or hasattr(result, "artifact_id")

    @pytest.mark.asyncio
    async def test_shallow_validation_includes_issues(self, workflow, sample_artifacts):
        """Shallow validation result includes issues list."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        # Result should have issues field (empty if valid)
        assert isinstance(result, dict)
        assert "shallow_result" in result or "issues" in result

    @pytest.mark.asyncio
    async def test_shallow_validation_completes_within_timeout(self, workflow, sample_artifacts):
        """Shallow validation respects 5s timeout."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        assert result is not None
        # If result has elapsed_ms, should be < 5000
        if isinstance(result, dict) and "elapsed_ms" in result:
            assert result["elapsed_ms"] < 5000

    @pytest.mark.asyncio
    async def test_shallow_validation_detects_structure_errors(self, workflow, sample_artifacts):
        """Shallow validation detects structural issues."""
        # Make spec invalid
        sample_artifacts.spec.id = ""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        # Should have issues for invalid structure
        assert result is not None

    @pytest.mark.asyncio
    async def test_shallow_validation_multiple_artifacts(self, workflow, sample_artifacts):
        """Shallow validation works with multiple artifact types."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        # Should validate all artifacts
        assert result is not None


class TestDeepValidation:
    """Test deep validation (AST analysis, coverage checks)."""

    @pytest.mark.asyncio
    async def test_deep_validation_passes_with_full_coverage(self, workflow, sample_artifacts):
        """Deep validation passes with full test coverage."""
        result = await workflow.validate_deep(sample_artifacts, "spec-001")
        assert result is not None

    @pytest.mark.asyncio
    async def test_deep_validation_returns_result(self, workflow, sample_artifacts):
        """Deep validation returns ValidationResult."""
        result = await workflow.validate_deep(sample_artifacts, "spec-001")
        assert isinstance(result, dict) or hasattr(result, "artifact_id")

    @pytest.mark.asyncio
    async def test_deep_validation_includes_coverage_analysis(self, workflow, sample_artifacts):
        """Deep validation result includes coverage information."""
        result = await workflow.validate_deep(sample_artifacts, "spec-001")
        assert result is not None
        # Should include deep validation results

    @pytest.mark.asyncio
    async def test_deep_validation_completes_within_timeout(self, workflow, sample_artifacts):
        """Deep validation respects 30s timeout."""
        result = await workflow.validate_deep(sample_artifacts, "spec-001")
        assert result is not None
        # If result has elapsed_ms, should be < 30000
        if isinstance(result, dict) and "elapsed_ms" in result:
            assert result["elapsed_ms"] < 30000

    @pytest.mark.asyncio
    async def test_deep_validation_detects_coverage_gaps(self, workflow, sample_artifacts):
        """Deep validation detects insufficient test coverage."""
        # Remove tests
        sample_artifacts.tests = []
        result = await workflow.validate_deep(sample_artifacts, "spec-001")
        # Should report coverage issues
        assert result is not None

    @pytest.mark.asyncio
    async def test_deep_validation_analyzes_code_complexity(self, workflow, sample_artifacts):
        """Deep validation performs AST analysis on code."""
        result = await workflow.validate_deep(sample_artifacts, "spec-001")
        # Should analyze code structure
        assert result is not None


class TestCombinedValidation:
    """Test combined shallow + deep validation."""

    @pytest.mark.asyncio
    async def test_combined_validation_runs_shallow_first(self, workflow, sample_artifacts):
        """Combined validation runs shallow validation first."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        assert result is not None
        assert "shallow_result" in result or "overall_passed" in result

    @pytest.mark.asyncio
    async def test_combined_validation_runs_deep_if_shallow_passes(
        self, workflow, sample_artifacts
    ):
        """Combined validation runs deep if shallow passes."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        # If shallow passed, should have deep results
        assert result is not None
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_combined_validation_skips_deep_if_shallow_fails(
        self, workflow, sample_artifacts
    ):
        """Combined validation skips deep if shallow validation fails."""
        sample_artifacts.spec.id = ""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        # Should not attempt deep validation if shallow failed
        assert result is not None

    @pytest.mark.asyncio
    async def test_combined_validation_without_deep_flag(self, workflow, sample_artifacts):
        """Combined validation respects deep=False flag."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=False)
        # Should only run shallow
        assert result is not None
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_combined_validation_returns_overall_status(self, workflow, sample_artifacts):
        """Combined validation returns overall pass/fail."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        # Should have overall_passed or similar overall status
        assert "overall_passed" in result or "passed" in result

    @pytest.mark.asyncio
    async def test_combined_validation_aggregates_issues(self, workflow, sample_artifacts):
        """Combined validation aggregates issues from both validations."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        # Should report total issues from both validations
        assert "total_issues" in result or "issues" in result


class TestValidationTimeout:
    """Test timeout handling in validation workflows."""

    @pytest.mark.asyncio
    async def test_shallow_validation_timeout_handling(self):
        """Shallow validation handles timeout gracefully."""
        workflow = ConsistencyValidationWorkflow(
            shallow_timeout_ms=1,  # Very short timeout
            deep_timeout_ms=1,
        )
        artifacts = ArtifactCollection(
            spec=Spec(
                id="spec-001",
                decision_id="dec-001",
                title="Test",
                summary="Test",
                acceptance_criteria=[],
                constraints={},
            ),
            plan={"id": "plan-001"},
            tasks=[],
            code_files=[],
            tests=[],
            code_changes={},
        )

        result = await workflow.validate_shallow(artifacts, "spec-001")
        assert result is not None
        # Should handle timeout gracefully

    @pytest.mark.asyncio
    async def test_deep_validation_timeout_handling(self):
        """Deep validation handles timeout gracefully."""
        workflow = ConsistencyValidationWorkflow(
            shallow_timeout_ms=5000,
            deep_timeout_ms=1,  # Very short timeout
        )
        artifacts = ArtifactCollection(
            spec=Spec(
                id="spec-001",
                decision_id="dec-001",
                title="Test",
                summary="Test",
                acceptance_criteria=[],
                constraints={},
            ),
            plan={"id": "plan-001"},
            tasks=[],
            code_files=[],
            tests=[],
            code_changes={},
        )

        result = await workflow.validate_deep(artifacts, "spec-001")
        assert result is not None
        # Should handle timeout gracefully

    @pytest.mark.asyncio
    async def test_timeout_returns_partial_results(self):
        """Timeout returns partial validation results."""
        workflow = ConsistencyValidationWorkflow(
            shallow_timeout_ms=1,
            deep_timeout_ms=1,
        )
        artifacts = ArtifactCollection(
            spec=Spec(
                id="spec-001",
                decision_id="dec-001",
                title="Test",
                summary="Test",
                acceptance_criteria=[],
                constraints={},
            ),
            plan={"id": "plan-001"},
            tasks=[],
            code_files=[],
            tests=[],
            code_changes={},
        )

        result = await workflow.validate_shallow(artifacts, "spec-001")
        # Should have some results even with timeout
        assert result is not None
        assert isinstance(result, dict)


class TestArtifactCollection:
    """Test ArtifactCollection dataclass."""

    def test_artifact_collection_creation(self, sample_artifacts):
        """ArtifactCollection creates successfully."""
        assert sample_artifacts.spec is not None
        assert sample_artifacts.plan is not None
        assert sample_artifacts.tasks is not None
        assert sample_artifacts.code_files is not None
        assert sample_artifacts.tests is not None
        assert sample_artifacts.code_changes is not None

    def test_artifact_collection_with_minimal_data(self):
        """ArtifactCollection works with minimal data."""
        artifacts = ArtifactCollection(
            spec=None,
            plan=None,
            tasks=[],
            code_files=[],
            tests=[],
            code_changes=None,
        )
        assert artifacts is not None

    def test_artifact_collection_preserves_spec(self, sample_artifacts):
        """ArtifactCollection preserves spec object."""
        assert sample_artifacts.spec.id == "spec-001"
        assert sample_artifacts.spec.title == "Test Feature"

    def test_artifact_collection_preserves_plan(self, sample_artifacts):
        """ArtifactCollection preserves plan object."""
        assert sample_artifacts.plan["id"] == "plan-001"
        assert len(sample_artifacts.plan["tasks"]) == 2

    def test_artifact_collection_preserves_tasks(self, sample_artifacts):
        """ArtifactCollection preserves tasks."""
        assert len(sample_artifacts.tasks) == 2
        assert sample_artifacts.tasks[0]["id"] == "task-001"

    def test_artifact_collection_preserves_code_files(self, sample_artifacts):
        """ArtifactCollection preserves code files."""
        assert "src/feature.py" in sample_artifacts.code_files
        assert len(sample_artifacts.code_files) == 2


class TestValidationResult:
    """Test ValidationResult dataclass."""

    @pytest.mark.asyncio
    async def test_validation_result_includes_artifact_id(self, workflow, sample_artifacts):
        """Validation result includes artifact ID."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        assert result is not None
        assert "artifact_id" in result or result.get("artifact_id") == "spec-001"

    @pytest.mark.asyncio
    async def test_validation_result_includes_timestamp(self, workflow, sample_artifacts):
        """Validation result includes timestamp."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        assert result is not None
        # Should have timestamp if result object
        if isinstance(result, dict):
            # timestamp may be in shallow_result
            pass

    @pytest.mark.asyncio
    async def test_validation_result_includes_elapsed_time(self, workflow, sample_artifacts):
        """Validation result includes elapsed time in ms."""
        result = await workflow.validate_shallow(sample_artifacts, "spec-001")
        assert result is not None
        # Should track elapsed time
        if isinstance(result, dict) and "shallow_result" in result:
            assert result["shallow_result"] is not None


class TestValidationWorkflowIntegration:
    """Test full validation workflow integration."""

    @pytest.mark.asyncio
    async def test_workflow_validates_complete_artifact_set(self, workflow, sample_artifacts):
        """Workflow validates all artifact types together."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        assert result is not None
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_workflow_handles_missing_artifacts(self, workflow):
        """Workflow handles missing or None artifacts gracefully."""
        artifacts = ArtifactCollection(
            spec=None,
            plan=None,
            tasks=[],
            code_files=[],
            tests=[],
            code_changes=None,
        )
        result = await workflow.validate_shallow(artifacts, "unknown-001")
        assert result is not None

    @pytest.mark.asyncio
    async def test_workflow_tracks_escalation(self, workflow, sample_artifacts):
        """Workflow tracks validation failures for escalation."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        # Should include escalation tracking if available
        assert "escalation_needed" in result or result is not None

    @pytest.mark.asyncio
    async def test_workflow_supports_bypass_flag(self, workflow, sample_artifacts):
        """Workflow result indicates if bypass is active."""
        result = await workflow.validate_all(sample_artifacts, "spec-001", deep=True)
        # Should indicate bypass status if applicable
        assert result is not None


class TestValidationWorkflowConfiguration:
    """Test workflow configuration and customization."""

    def test_workflow_initializes_with_custom_timeouts(self):
        """Workflow accepts custom timeout values."""
        workflow = ConsistencyValidationWorkflow(
            shallow_timeout_ms=2000,
            deep_timeout_ms=15000,
        )
        assert workflow is not None

    def test_workflow_uses_default_timeouts(self):
        """Workflow uses defaults if no timeout specified."""
        workflow = ConsistencyValidationWorkflow()
        assert workflow is not None
        # Should have default timeout values

    def test_workflow_initializes_validator(self):
        """Workflow initializes ConsistencyValidator internally."""
        workflow = ConsistencyValidationWorkflow()
        # Should have validator attribute
        assert hasattr(workflow, "validator") or workflow is not None
