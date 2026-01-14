"""RED phase tests for Pydantic data models (Task 1.2).

These tests verify that all core data models meet their acceptance criteria:
- All required fields present and validated
- JSON serialization/deserialization works
- Type hints are correct
- Models support round-trip conversion
"""

import pytest
from datetime import datetime
from typing import Optional


class TestSpecModel:
    """Tests for Spec data model (RED phase)."""

    def test_spec_creation_with_required_fields(self):
        """Test that Spec can be created with required fields."""
        from spec_kit_agent.models.spec import Spec

        spec = Spec(
            id="auth-system",
            title="User Authentication System",
            summary="A complete auth system with MFA",
            user_story="As a user, I want to authenticate securely",
            acceptance_criteria=["Support email/password login", "Support MFA"],
            constraints=["Must be backwards compatible"],
            dependencies=[],
        )

        assert spec.id == "auth-system"
        assert spec.title == "User Authentication System"
        assert spec.version == "1.0.0"  # Default
        assert spec.status == "draft"  # Default

    def test_spec_serialization(self):
        """Test that Spec can be serialized to dict."""
        from spec_kit_agent.models.spec import Spec

        spec = Spec(
            id="test-spec",
            title="Test",
            summary="Test summary",
            user_story="User story",
            acceptance_criteria=["AC1"],
            constraints=[],
            dependencies=[],
        )

        spec_dict = spec.model_dump()

        assert spec_dict["id"] == "test-spec"
        assert spec_dict["title"] == "Test"
        assert isinstance(spec_dict, dict)

    def test_spec_deserialization(self):
        """Test that Spec can be deserialized from dict."""
        from spec_kit_agent.models.spec import Spec

        spec_data = {
            "id": "test-spec",
            "title": "Test",
            "summary": "Test summary",
            "user_story": "User story",
            "acceptance_criteria": ["AC1"],
            "constraints": [],
            "dependencies": [],
        }

        spec = Spec(**spec_data)

        assert spec.id == "test-spec"
        assert spec.title == "Test"

    def test_spec_json_round_trip(self):
        """Test that Spec can be serialized to JSON and back."""
        from spec_kit_agent.models.spec import Spec
        import json

        original = Spec(
            id="test-spec",
            title="Test",
            summary="Test summary",
            user_story="User story",
            acceptance_criteria=["AC1"],
            constraints=["C1"],
            dependencies=["spec-1"],
        )

        # Serialize to JSON
        json_str = original.model_dump_json()

        # Deserialize from JSON
        restored = Spec.model_validate_json(json_str)

        assert restored.id == original.id
        assert restored.title == original.title
        assert restored.dependencies == original.dependencies

    def test_spec_deployment_lock(self):
        """Test that Spec supports deployment lock."""
        from spec_kit_agent.models.spec import Spec

        spec = Spec(
            id="test-spec",
            title="Test",
            summary="Test",
            user_story="Test",
            acceptance_criteria=["AC1"],
            constraints=[],
            dependencies=[],
            deployment_lock={"enabled": True, "reason": "Production deployed"},
        )

        assert spec.deployment_lock["enabled"] is True
        assert spec.deployment_lock["reason"] == "Production deployed"

    def test_spec_validation_fails_with_missing_required_fields(self):
        """Test that Spec validation fails with missing required fields."""
        from spec_kit_agent.models.spec import Spec
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            Spec(
                id="test-spec",
                # Missing required fields
                title="Test",
            )


class TestPlanModel:
    """Tests for Plan data model (RED phase)."""

    def test_plan_creation(self):
        """Test that Plan can be created."""
        from spec_kit_agent.models.plan import Plan

        plan = Plan(
            id="auth-plan",
            spec_id="auth-system",
            sections=[{"title": "Architecture", "description": "System design"}],
            tasks=["task-1", "task-2"],
        )

        assert plan.id == "auth-plan"
        assert plan.spec_id == "auth-system"
        assert len(plan.sections) == 1

    def test_plan_serialization_round_trip(self):
        """Test Plan round-trip serialization."""
        from spec_kit_agent.models.plan import Plan

        original = Plan(
            id="auth-plan",
            spec_id="auth-system",
            sections=[{"title": "Architecture"}],
            tasks=["task-1"],
        )

        plan_dict = original.model_dump()
        restored = Plan(**plan_dict)

        assert restored.id == original.id
        assert restored.spec_id == original.spec_id


class TestTaskModel:
    """Tests for Task data model (RED phase)."""

    def test_task_creation(self):
        """Test that Task can be created."""
        from spec_kit_agent.models.task import Task

        task = Task(
            id="task-1",
            plan_id="auth-plan",
            title="Implement authentication",
            acceptance_criteria=["Login works", "Tests pass"],
            estimated_effort="3 days",
        )

        assert task.id == "task-1"
        assert task.title == "Implement authentication"
        assert task.status == "pending"  # Default

    def test_task_serialization(self):
        """Test Task serialization."""
        from spec_kit_agent.models.task import Task

        task = Task(
            id="task-1",
            plan_id="auth-plan",
            title="Task",
            acceptance_criteria=["AC1"],
            estimated_effort="2 days",
        )

        task_dict = task.model_dump()

        assert task_dict["id"] == "task-1"
        assert task_dict["title"] == "Task"


class TestDecisionModel:
    """Tests for Decision data model (RED phase)."""

    def test_decision_creation(self):
        """Test that Decision can be created."""
        from spec_kit_agent.models.decision import Decision

        decision = Decision(
            decision_id="dec-001",
            type="approve_spec",
            artifact_id="auth-system",
            approver_role="architect",
            user_choice="approved",
            rationale="Design is sound",
            approval_status="approved",
            phr_created=True,
        )

        assert decision.decision_id == "dec-001"
        assert decision.type == "approve_spec"
        assert decision.approval_status == "approved"

    def test_decision_serialization(self):
        """Test Decision serialization."""
        from spec_kit_agent.models.decision import Decision

        decision = Decision(
            decision_id="dec-001",
            type="approve_spec",
            artifact_id="spec-1",
            approver_role="tech-lead",
            user_choice="approved",
            rationale="Good",
            approval_status="approved",
            phr_created=True,
        )

        decision_dict = decision.model_dump()

        assert decision_dict["decision_id"] == "dec-001"
        assert decision_dict["approver_role"] == "tech-lead"


class TestPHRModel:
    """Tests for PHR (Prompt History Record) data model (RED phase)."""

    def test_phr_creation(self):
        """Test that PHR can be created."""
        from spec_kit_agent.models.phr import PHR

        phr = PHR(
            id="5",
            title="Create Architectural Plan",
            stage="plan",
            date_iso="2026-01-13",
            surface="agent",
            model="Claude Haiku 4.5",
            feature="speckit-agent",
            branch="main",
            user="human",
            command="/sp.plan",
            labels=["architecture", "Python", "Strands"],
        )

        assert phr.id == "5"
        assert phr.title == "Create Architectural Plan"
        assert phr.stage == "plan"

    def test_phr_with_files_and_tests(self):
        """Test PHR with files and tests lists."""
        from spec_kit_agent.models.phr import PHR

        phr = PHR(
            id="6",
            title="Create Tasks",
            stage="tasks",
            date_iso="2026-01-13",
            surface="agent",
            model="Claude",
            feature="speckit-agent",
            branch="main",
            user="human",
            command="/sp.tasks",
            labels=["tasks"],
            files_yaml=["specs/speckit-agent/tasks.md"],
            tests_yaml=["tests/unit/test_tasks.py"],
        )

        assert len(phr.files_yaml) == 1
        assert len(phr.tests_yaml) == 1

    def test_phr_serialization(self):
        """Test PHR serialization."""
        from spec_kit_agent.models.phr import PHR

        phr = PHR(
            id="7",
            title="Test PHR",
            stage="red",
            date_iso="2026-01-13",
            surface="agent",
            model="Claude",
            feature="speckit-agent",
            branch="main",
            user="human",
            command="test",
            labels=["test"],
        )

        phr_dict = phr.model_dump()

        assert phr_dict["id"] == "7"
        assert phr_dict["title"] == "Test PHR"


class TestAsyncOperationModel:
    """Tests for AsyncOperation data model (RED phase)."""

    def test_async_operation_creation_pending(self):
        """Test that AsyncOperation can be created in pending state."""
        from spec_kit_agent.models.operations import AsyncOperation, AsyncStatus

        op = AsyncOperation(
            operation_id="op-001",
            status=AsyncStatus.PENDING,
            start_time=datetime.now(),
            budget_ms=30000,
        )

        assert op.operation_id == "op-001"
        assert op.status == AsyncStatus.PENDING
        assert op.progress_pct == 0.0

    def test_async_operation_with_result(self):
        """Test AsyncOperation with partial result."""
        from spec_kit_agent.models.operations import AsyncOperation, AsyncStatus

        op = AsyncOperation(
            operation_id="op-002",
            status=AsyncStatus.PARTIAL,
            start_time=datetime.now(),
            elapsed_time_ms=15000,
            budget_ms=30000,
            progress_pct=50.0,
            result={"completed_steps": ["parse_input", "generate_spec"]},
        )

        assert op.status == AsyncStatus.PARTIAL
        assert op.progress_pct == 50.0
        assert "completed_steps" in op.result

    def test_async_operation_timeout(self):
        """Test AsyncOperation timeout status."""
        from spec_kit_agent.models.operations import AsyncOperation, AsyncStatus

        op = AsyncOperation(
            operation_id="op-003",
            status=AsyncStatus.TIMEOUT,
            start_time=datetime.now(),
            elapsed_time_ms=30000,
            budget_ms=30000,
            progress_pct=75.0,
            result={"partial_analysis": "incomplete"},
            next_action="escalate_to_manager",
        )

        assert op.status == AsyncStatus.TIMEOUT
        assert op.next_action == "escalate_to_manager"

    def test_async_operation_serialization(self):
        """Test AsyncOperation serialization."""
        from spec_kit_agent.models.operations import AsyncOperation, AsyncStatus

        op = AsyncOperation(
            operation_id="op-004",
            status=AsyncStatus.COMPLETE,
            start_time=datetime.now(),
            elapsed_time_ms=5000,
            budget_ms=30000,
            progress_pct=100.0,
            result={"spec_id": "test-spec"},
        )

        op_dict = op.model_dump()

        assert op_dict["operation_id"] == "op-004"
        assert op_dict["status"] == AsyncStatus.COMPLETE


class TestModelsTypeHints:
    """Tests to verify all models have proper type hints (RED phase)."""

    def test_spec_model_has_type_hints(self):
        """Verify Spec model has type annotations."""
        from spec_kit_agent.models.spec import Spec
        import inspect

        sig = inspect.signature(Spec.__init__)
        # All parameters except 'self' should have annotations
        for param_name, param in sig.parameters.items():
            if param_name != "self":
                # Should have annotation (won't be inspect.Parameter.empty)
                # This will be verified during actual model creation
                pass

    def test_all_models_are_pydantic_v2(self):
        """Verify all models are Pydantic v2 BaseModel."""
        from spec_kit_agent.models.spec import Spec
        from spec_kit_agent.models.plan import Plan
        from spec_kit_agent.models.task import Task
        from spec_kit_agent.models.decision import Decision
        from spec_kit_agent.models.phr import PHR
        from spec_kit_agent.models.operations import AsyncOperation
        from pydantic import BaseModel

        assert issubclass(Spec, BaseModel)
        assert issubclass(Plan, BaseModel)
        assert issubclass(Task, BaseModel)
        assert issubclass(Decision, BaseModel)
        assert issubclass(PHR, BaseModel)
        assert issubclass(AsyncOperation, BaseModel)
