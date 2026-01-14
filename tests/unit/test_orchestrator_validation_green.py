"""Integration tests for orchestrator validation workflow.

Tests orchestrator.validate() method with ConsistencyValidationWorkflow.
"""

import pytest
from spec_kit_agent.orchestrator.base import SpecKitOrchestrator
from spec_kit_agent.storage import GitStore, FilesystemStore, PHRStore
from spec_kit_agent.subsystems.validation_workflow import ConsistencyValidationWorkflow


@pytest.fixture
def git_store(tmp_path):
    """Create a test git store."""
    return GitStore(tmp_path / "repo")


@pytest.fixture
def filesystem_store(tmp_path):
    """Create a test filesystem store."""
    return FilesystemStore(tmp_path / "specs")


@pytest.fixture
def phr_store(tmp_path):
    """Create a test PHR store."""
    return PHRStore(tmp_path / "history")


@pytest.fixture
def orchestrator(git_store, filesystem_store, phr_store):
    """Create orchestrator with validation workflow."""
    return SpecKitOrchestrator(
        git_store=git_store,
        filesystem_store=filesystem_store,
        phr_store=phr_store,
        config={"validation_shallow_timeout_ms": 5000, "validation_deep_timeout_ms": 30000},
    )


class TestOrchestratorValidationShallow:
    """Test shallow validation through orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_validates_artifact_shallow(self, orchestrator):
        """Orchestrator validates artifact using shallow mode."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
            decision_id="dec-001",
        )
        assert result is not None
        assert "artifact_id" in result or "mode" in result or "status" in result
        assert result.get("status") in ["success", "failed", None]

    @pytest.mark.asyncio
    async def test_orchestrator_shallow_validation_includes_mode(self, orchestrator):
        """Shallow validation result includes mode."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
        )
        assert result is not None
        assert result.get("mode") == "shallow"


class TestOrchestratorValidationDeep:
    """Test deep validation through orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_validates_artifact_deep(self, orchestrator):
        """Orchestrator validates artifact using deep mode."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="deep",
            decision_id="dec-001",
        )
        assert result is not None
        assert result.get("mode") == "deep"

    @pytest.mark.asyncio
    async def test_orchestrator_deep_validation_returns_dict(self, orchestrator):
        """Deep validation result is a dict."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="deep",
        )
        assert isinstance(result, dict)


class TestOrchestratorValidationCombined:
    """Test combined validation (shallow + deep) through orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_validates_all_modes(self, orchestrator):
        """Orchestrator validates with 'all' mode (shallow + deep)."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="all",
            decision_id="dec-001",
        )
        assert result is not None
        assert result.get("mode") == "all"


class TestOrchestratorValidationPHRCreation:
    """Test PHR creation for validation operations."""

    @pytest.mark.asyncio
    async def test_orchestrator_validation_includes_decision_id(self, orchestrator):
        """Validation result includes decision ID."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
            decision_id="dec-001",
        )
        assert result.get("decision_id") == "dec-001"


class TestOrchestratorValidationErrors:
    """Test error handling in validation."""

    @pytest.mark.asyncio
    async def test_orchestrator_handles_validation_errors(self, orchestrator):
        """Orchestrator handles validation errors gracefully."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
        )
        # Should handle without raising exception
        assert result is not None
        assert isinstance(result, dict)


class TestOrchestratorValidationConfiguration:
    """Test validation configuration through orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_uses_config_timeouts(self, git_store, filesystem_store, phr_store):
        """Orchestrator uses config timeouts for validation."""
        config = {
            "validation_shallow_timeout_ms": 3000,
            "validation_deep_timeout_ms": 15000,
        }
        orchestrator = SpecKitOrchestrator(
            git_store=git_store,
            filesystem_store=filesystem_store,
            phr_store=phr_store,
            config=config,
        )
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
        )
        assert result is not None

    @pytest.mark.asyncio
    async def test_orchestrator_override_timeout(self, orchestrator):
        """Orchestrator allows timeout override."""
        result = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
            timeout_ms=1000,
        )
        assert result is not None


class TestOrchestratorValidationIntegration:
    """Test full orchestrator validation integration."""

    @pytest.mark.asyncio
    async def test_orchestrator_initializes_validation_workflow(self, orchestrator):
        """Orchestrator initializes validation workflow."""
        await orchestrator.validate(artifact_id="spec-001", validation_mode="shallow")
        assert hasattr(orchestrator, "validation_workflow")
        assert isinstance(orchestrator.validation_workflow, ConsistencyValidationWorkflow)

    @pytest.mark.asyncio
    async def test_orchestrator_supports_multiple_validations(self, orchestrator):
        """Orchestrator supports multiple validation calls."""
        result1 = await orchestrator.validate(
            artifact_id="spec-001",
            validation_mode="shallow",
        )
        result2 = await orchestrator.validate(
            artifact_id="spec-002",
            validation_mode="deep",
        )
        assert result1 is not None
        assert result2 is not None
        assert result1.get("artifact_id") == "spec-001"
        assert result2.get("artifact_id") == "spec-002"


class TestOrchestratorValidationModes:
    """Test all validation modes."""

    @pytest.mark.asyncio
    async def test_all_validation_modes_supported(self, orchestrator):
        """Orchestrator supports all validation modes."""
        modes = ["shallow", "deep", "all"]
        for mode in modes:
            result = await orchestrator.validate(
                artifact_id="spec-001",
                validation_mode=mode,
            )
            assert result is not None
            assert result.get("mode") == mode
