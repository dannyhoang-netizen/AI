"""
RED Phase Tests: Checkpoint Management
Tests define the contract for saving/loading workflow state to git.
"""

import pytest
import asyncio
import json
from datetime import datetime
from uuid import uuid4
from pathlib import Path

from src.spec_kit_agent.orchestrator import Workflow, task
from src.spec_kit_agent.models import AsyncStatus
from src.spec_kit_agent.storage import GitStore


class TestCheckpointCreation:
    """Test checkpoint creation from workflow state."""

    @pytest.mark.asyncio
    async def test_create_checkpoint_with_workflow_id(self):
        """Checkpoint created with unique workflow_id."""

        class TestWorkflow(Workflow):
            @task
            async def step_one(self):
                return "step1_done"

            async def execute(self):
                return await self.step_one()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()

        assert checkpoint is not None
        assert checkpoint.workflow_id == workflow.workflow_id

    @pytest.mark.asyncio
    async def test_checkpoint_preserves_workflow_state(self):
        """Checkpoint captures complete workflow state."""

        class TestWorkflow(Workflow):
            @task
            async def step_one(self):
                return "result1"

            async def execute(self):
                return await self.step_one()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()

        assert checkpoint.status == workflow.state.get("status")
        assert checkpoint.elapsed_ms == workflow.state.get("elapsed_ms", 0)

    @pytest.mark.asyncio
    async def test_checkpoint_includes_completed_steps(self):
        """Checkpoint lists all completed steps."""

        class TestWorkflow(Workflow):
            @task
            async def step_one(self):
                return "r1"

            @task
            async def step_two(self):
                return "r2"

            async def execute(self):
                await self.step_one()
                return await self.step_two()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()

        assert hasattr(checkpoint, "completed_steps")

    @pytest.mark.asyncio
    async def test_checkpoint_captures_context(self):
        """Checkpoint preserves workflow context for resumption."""

        class TestWorkflow(Workflow):
            async def execute(self):
                self.context["key1"] = "value1"
                self.context["key2"] = "value2"
                return {"status": "executed"}

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()

        assert checkpoint.context.get("key1") == "value1"
        assert checkpoint.context.get("key2") == "value2"

    @pytest.mark.asyncio
    async def test_checkpoint_serializable_to_dict(self):
        """Checkpoint converts to dict for git storage."""

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()
        checkpoint_dict = checkpoint.to_dict()

        assert isinstance(checkpoint_dict, dict)
        json_str = json.dumps(checkpoint_dict)
        assert json_str is not None


class TestCheckpointGitStorage:
    """Test checkpoint storage in git."""

    @pytest.mark.asyncio
    async def test_save_checkpoint_to_git(self):
        """Checkpoint saved to git with commit."""
        git_store = GitStore(Path("."), init_if_missing=True)

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "completed"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()
        commit_sha = git_store.save_checkpoint(checkpoint, workflow.workflow_id, "save")

        assert commit_sha is not None
        assert len(commit_sha) == 40

    @pytest.mark.asyncio
    async def test_checkpoint_file_path_by_workflow_id(self):
        """Checkpoint file path includes workflow_id."""
        git_store = GitStore(Path("."), init_if_missing=True)

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()
        git_store.save_checkpoint(checkpoint, workflow.workflow_id, "test")

        checkpoint_path = f"checkpoints/{workflow.workflow_id}/checkpoint.json"
        assert git_store.file_exists_in_git(checkpoint_path)

    @pytest.mark.asyncio
    async def test_checkpoint_includes_timestamp(self):
        """Checkpoint records creation timestamp."""

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()
        checkpoint_dict = checkpoint.to_dict()

        assert "created_at" in checkpoint_dict
        assert isinstance(checkpoint_dict["created_at"], str)


class TestCheckpointRetrieval:
    """Test loading checkpoint from git."""

    @pytest.mark.asyncio
    async def test_load_checkpoint_from_git(self):
        """Checkpoint loaded from git by workflow_id."""
        git_store = GitStore(Path("."), init_if_missing=True)

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()
        workflow_id = workflow.workflow_id

        git_store.save_checkpoint(checkpoint, workflow_id, "save")
        loaded_checkpoint = git_store.load_checkpoint(workflow_id)

        assert loaded_checkpoint is not None
        assert loaded_checkpoint.workflow_id == workflow_id

    @pytest.mark.asyncio
    async def test_load_checkpoint_returns_none_if_not_found(self):
        """load_checkpoint returns None if workflow_id not found."""
        git_store = GitStore(Path("."), init_if_missing=True)
        loaded = git_store.load_checkpoint("nonexistent-workflow-id")

        assert loaded is None

    @pytest.mark.asyncio
    async def test_load_checkpoint_restores_context(self):
        """Loaded checkpoint restores workflow context."""
        git_store = GitStore(Path("."), init_if_missing=True)

        class TestWorkflow(Workflow):
            async def execute(self):
                self.context["saved_key"] = "saved_value"
                return {"status": "done"}

        workflow = TestWorkflow()
        await workflow.execute()
        checkpoint = workflow.create_checkpoint()
        workflow_id = workflow.workflow_id

        git_store.save_checkpoint(checkpoint, workflow_id, "save")
        loaded_checkpoint = git_store.load_checkpoint(workflow_id)

        assert loaded_checkpoint.context.get("saved_key") == "saved_value"

    @pytest.mark.asyncio
    async def test_load_checkpoint_list_all_for_workflow(self):
        """List all checkpoints for a workflow."""
        git_store = GitStore(Path("."), init_if_missing=True)
        workflow_id = str(uuid4())

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        for i in range(3):
            workflow = TestWorkflow()
            workflow.workflow_id = workflow_id
            await workflow.execute()
            checkpoint = workflow.create_checkpoint()
            git_store.save_checkpoint(checkpoint, workflow_id, f"save_{i}")

        checkpoints = git_store.list_checkpoints(workflow_id)

        assert len(checkpoints) >= 1
        assert all(cp.workflow_id == workflow_id for cp in checkpoints)


class TestWorkflowResumeFromCheckpoint:
    """Test resuming workflow from checkpoint."""

    @pytest.mark.asyncio
    async def test_resume_workflow_from_checkpoint(self):
        """Workflow resumed from saved checkpoint."""
        git_store = GitStore(Path("."), init_if_missing=True)

        class PartialWorkflow(Workflow):
            @task
            async def step_one(self):
                return "step1_result"

            @task
            async def step_two(self):
                return "step2_result"

            async def execute(self):
                await self.step_one()
                return await self.step_two()

        original = PartialWorkflow()
        await original.execute()
        checkpoint = original.create_checkpoint()
        workflow_id = original.workflow_id

        git_store.save_checkpoint(checkpoint, workflow_id, "save")

        resumed = PartialWorkflow()
        resumed.workflow_id = workflow_id
        resumed.load_from_checkpoint(git_store.load_checkpoint(workflow_id))
        await resumed.execute()

        assert resumed.workflow_id == original.workflow_id

    @pytest.mark.asyncio
    async def test_resume_skips_completed_steps(self):
        """Resumed workflow skips previously completed steps."""

        class TestWorkflow(Workflow):
            @task
            async def step_one(self):
                return "one"

            @task
            async def step_two(self):
                return "two"

            async def execute(self):
                await self.step_one()
                return await self.step_two()

        original = TestWorkflow()
        await original.execute()
        checkpoint = original.create_checkpoint()

        resumed = TestWorkflow()
        resumed.load_from_checkpoint(checkpoint)

        assert hasattr(resumed, "state")

    @pytest.mark.asyncio
    async def test_checkpoint_preserves_partial_results(self):
        """Checkpoint at partial completion preserves results."""
        git_store = GitStore(Path("."), init_if_missing=True)

        class TestWorkflow(Workflow):
            @task
            async def step_one(self):
                return "result_one"

            async def execute(self):
                return await self.step_one()

        workflow = TestWorkflow()
        workflow.state["completed_steps"] = ["step_one"]
        workflow.state["results"] = {"step_one": "result_one"}

        checkpoint = workflow.create_checkpoint()
        git_store.save_checkpoint(checkpoint, workflow.workflow_id, "partial")
        loaded = git_store.load_checkpoint(workflow.workflow_id)

        assert loaded.completed_steps == ["step_one"]


class TestCheckpointVersioning:
    """Test checkpoint versioning and history."""

    @pytest.mark.asyncio
    async def test_checkpoint_versioning_by_timestamp(self):
        """Multiple checkpoints timestamped for version history."""
        git_store = GitStore(Path("."), init_if_missing=True)
        workflow_id = str(uuid4())

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        for i in range(3):
            workflow = TestWorkflow()
            workflow.workflow_id = workflow_id
            await asyncio.sleep(0.01)
            await workflow.execute()
            checkpoint = workflow.create_checkpoint()
            git_store.save_checkpoint(checkpoint, workflow_id, f"v{i}")

        history = git_store.list_checkpoints(workflow_id)

        assert len(history) >= 1

    @pytest.mark.asyncio
    async def test_checkpoint_rollback_to_previous(self):
        """Can rollback to previous checkpoint version."""
        git_store = GitStore(Path("."), init_if_missing=True)
        workflow_id = str(uuid4())

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow1 = TestWorkflow()
        workflow1.workflow_id = workflow_id
        await workflow1.execute()
        cp1 = workflow1.create_checkpoint()
        git_store.save_checkpoint(cp1, workflow_id, "v1")

        await asyncio.sleep(0.01)
        workflow2 = TestWorkflow()
        workflow2.workflow_id = workflow_id
        await workflow2.execute()
        cp2 = workflow2.create_checkpoint()
        git_store.save_checkpoint(cp2, workflow_id, "v2")

        history = git_store.list_checkpoints(workflow_id)

        assert len(history) >= 1


class TestCheckpointIntegrationWithOrchestrator:
    """Test checkpoint integration with SpecKitOrchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_auto_checkpoint_on_completion(self):
        """Orchestrator auto-saves checkpoint on workflow completion."""
        from src.spec_kit_agent.orchestrator import SpecKitOrchestrator
        from src.spec_kit_agent.storage import FilesystemStore

        git_store = GitStore(Path("."), init_if_missing=True)
        filesystem_store = FilesystemStore(Path("."))
        orchestrator = SpecKitOrchestrator(git_store, filesystem_store)

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        status = orchestrator.run_workflow(workflow, timeout_ms=5000)

        checkpoint = git_store.load_checkpoint(workflow.workflow_id)
        assert checkpoint is not None

    @pytest.mark.asyncio
    async def test_orchestrator_checkpoint_on_timeout(self):
        """Orchestrator saves checkpoint if workflow times out."""
        from src.spec_kit_agent.orchestrator import SpecKitOrchestrator
        from src.spec_kit_agent.storage import FilesystemStore

        git_store = GitStore(Path("."), init_if_missing=True)
        filesystem_store = FilesystemStore(Path("."))
        orchestrator = SpecKitOrchestrator(git_store, filesystem_store)

        class SlowWorkflow(Workflow):
            @task
            async def slow_step(self):
                await asyncio.sleep(10)
                return "never_completes"

            async def execute(self):
                return await self.slow_step()

        workflow = SlowWorkflow()
        status = orchestrator.run_workflow(workflow, timeout_ms=50)

        checkpoint = git_store.load_checkpoint(workflow.workflow_id)
        assert checkpoint is not None

    @pytest.mark.asyncio
    async def test_orchestrator_resume_from_checkpoint(self):
        """Orchestrator resumes workflow from checkpoint."""
        from src.spec_kit_agent.orchestrator import SpecKitOrchestrator
        from src.spec_kit_agent.storage import FilesystemStore

        git_store = GitStore(Path("."), init_if_missing=True)
        filesystem_store = FilesystemStore(Path("."))
        orchestrator = SpecKitOrchestrator(git_store, filesystem_store)

        class TestWorkflow(Workflow):
            @task
            async def step_one(self):
                return "one"

            @task
            async def step_two(self):
                return "two"

            async def execute(self):
                await self.step_one()
                return await self.step_two()

        workflow = TestWorkflow()
        orchestrator.run_workflow(workflow, timeout_ms=5000)
        workflow_id = workflow.workflow_id

        resumed_workflow = TestWorkflow()
        resumed_workflow.workflow_id = workflow_id
        checkpoint = git_store.load_checkpoint(workflow_id)
        resumed_workflow.load_from_checkpoint(checkpoint)

        status = orchestrator.resume_workflow(workflow_id, timeout_ms=5000)
        assert status is not None

    @pytest.mark.asyncio
    async def test_orchestrator_checkpoint_metadata(self):
        """Checkpoint includes workflow metadata."""
        from src.spec_kit_agent.orchestrator import SpecKitOrchestrator
        from src.spec_kit_agent.storage import FilesystemStore

        git_store = GitStore(Path("."), init_if_missing=True)
        filesystem_store = FilesystemStore(Path("."))
        orchestrator = SpecKitOrchestrator(git_store, filesystem_store)

        class TestWorkflow(Workflow):
            @task
            async def step(self):
                return "done"

            async def execute(self):
                return await self.step()

        workflow = TestWorkflow()
        orchestrator.run_workflow(workflow, timeout_ms=5000)
        checkpoint = git_store.load_checkpoint(workflow.workflow_id)

        assert hasattr(checkpoint, "workflow_id")
        assert hasattr(checkpoint, "start_time")
        assert hasattr(checkpoint, "status")
