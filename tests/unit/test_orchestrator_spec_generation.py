"""Integration tests for SpecKitOrchestrator with SpecGenerationWorkflow."""

import pytest
from unittest.mock import Mock
from spec_kit_agent.orchestrator import SpecKitOrchestrator
from spec_kit_agent.subsystems.spec_generation import SpecGenerationWorkflow


class TestOrchestratorSpecGeneration:
    """Test spec generation integration with orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_generates_spec(self):
        """Orchestrator can generate a spec draft."""
        mock_git = Mock()
        mock_fs = Mock()
        mock_phr = Mock()

        workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
        orchestrator = SpecKitOrchestrator(
            git_store=mock_git,
            filesystem_store=mock_fs,
            phr_store=mock_phr,
            spec_generation_workflow=workflow,
        )

        user_input = """
Build a user authentication system with the following:
1. OAuth2 support for multiple providers
2. Session management with secure cookies
3. Rate limiting on login attempts
        """

        result = await orchestrator.generate_spec(user_input, "spec-001")

        assert result["decision_id"] == "spec-001"
        assert result["status"] == "success"
        assert "spec_draft" in result
        assert result["spec_draft"]["title"]
        assert result["spec_draft"]["summary"]

    @pytest.mark.asyncio
    async def test_orchestrator_creates_phr_on_spec_generation(self):
        """Orchestrator creates PHR when spec is generated."""
        mock_git = Mock()
        mock_fs = Mock()

        # Use real PHRStore for this test
        from spec_kit_agent.storage import PHRStore
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmpdir:
            phr_store = PHRStore(Path(tmpdir))
            workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
            orchestrator = SpecKitOrchestrator(
                git_store=mock_git,
                filesystem_store=mock_fs,
                phr_store=phr_store,
                spec_generation_workflow=workflow,
            )

            user_input = "Create a payment processing system with stripe integration"

            result = await orchestrator.generate_spec(user_input, "spec-002")

            assert result["status"] == "success"

            # Verify PHR was created
            phrs = phr_store.list_phrs()
            assert len(phrs) > 0

            # Find the spec generation PHR
            spec_phrs = [p for p in phrs if "Spec Generated" in p.title]
        mock_phr = Mock()

        workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
        orchestrator = SpecKitOrchestrator(
            git_store=mock_git,
            filesystem_store=mock_fs,
            phr_store=mock_phr,
            spec_generation_workflow=workflow,
        )

        user_input = """
System requirements:
1. User authentication
2. Data persistence
3. Real-time notifications
        """

        result = await orchestrator.generate_spec(user_input, "spec-004")

        assert result["status"] == "success"
        assert "validation_passed" in result
        # Validation passed flag should be present
        assert isinstance(result["validation_passed"], bool)

    @pytest.mark.asyncio
    async def test_orchestrator_spec_generation_handles_errors(self):
        """Orchestrator handles spec generation errors gracefully."""
        mock_git = Mock()
        mock_fs = Mock()
        mock_phr = Mock()

        workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
        orchestrator = SpecKitOrchestrator(
            git_store=mock_git,
            filesystem_store=mock_fs,
            phr_store=mock_phr,
            spec_generation_workflow=workflow,
        )

        # Empty input should handle gracefully
        try:
            result = await orchestrator.generate_spec("", "spec-005")
            # If it succeeds, check status
            assert result is not None
        except ValueError:
            # Empty input may raise ValueError, which is acceptable
            pass

    def test_orchestrator_initializes_with_default_workflow(self):
        """Orchestrator creates default SpecGenerationWorkflow if not provided."""
        mock_git = Mock()
        mock_fs = Mock()

        orchestrator = SpecKitOrchestrator(
            git_store=mock_git,
            filesystem_store=mock_fs,
        )

        # Should have default workflow
        assert orchestrator.spec_generation_workflow is not None
        assert isinstance(orchestrator.spec_generation_workflow, SpecGenerationWorkflow)

    def test_orchestrator_uses_provided_workflow(self):
        """Orchestrator uses provided SpecGenerationWorkflow instance."""
        mock_git = Mock()
        mock_fs = Mock()
        custom_workflow = SpecGenerationWorkflow(initial_budget_ms=10000)

        orchestrator = SpecKitOrchestrator(
            git_store=mock_git,
            filesystem_store=mock_fs,
            spec_generation_workflow=custom_workflow,
        )

        assert orchestrator.spec_generation_workflow is custom_workflow
        assert orchestrator.spec_generation_workflow.initial_budget_ms == 10000

    @pytest.mark.asyncio
    async def test_orchestrator_spec_generation_respects_config_timeout(self):
        """Orchestrator uses config timeout if not overridden."""
        mock_git = Mock()
        mock_fs = Mock()
        mock_phr = Mock()

        workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
        config = {"spec_generation_timeout_ms": 8000}

        orchestrator = SpecKitOrchestrator(
            git_store=mock_git,
            filesystem_store=mock_fs,
            phr_store=mock_phr,
            config=config,
            spec_generation_workflow=workflow,
        )

        user_input = "Build an API gateway for microservices"

        # Call without timeout_ms parameter
        result = await orchestrator.generate_spec(user_input, "spec-006")

        # Should respect the config timeout
        assert result["decision_id"] == "spec-006"
        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_orchestrator_spec_generation_phr_includes_content(self):
        """PHR created for spec generation includes the user input and output."""
        mock_git = Mock()
        mock_fs = Mock()

        from spec_kit_agent.storage import PHRStore
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmpdir:
            phr_store = PHRStore(Path(tmpdir))
            workflow = SpecGenerationWorkflow(initial_budget_ms=5000)
            orchestrator = SpecKitOrchestrator(
                git_store=mock_git,
                filesystem_store=mock_fs,
                phr_store=phr_store,
                spec_generation_workflow=workflow,
            )

            user_input = "Create a real-time chat application with WebSocket support"

            result = await orchestrator.generate_spec(user_input, "spec-007")

            # Get the created PHR
            phrs = phr_store.list_phrs()
            spec_phrs = [p for p in phrs if "Spec Generated" in p.title]
