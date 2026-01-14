"""GREEN phase tests for Pydantic data models (Task 1.2).

These tests verify that all data models implement the acceptance criteria
correctly and pass all validation.
"""

import pytest
import json
from datetime import datetime
from spec_kit_agent.models import (
    Spec,
    Plan,
    Task,
    Decision,
    PHR,
    AsyncOperation,
    AsyncStatus,
)


class TestSpecModelGreen:
    """GREEN phase tests for Spec model."""

    def test_spec_can_be_created_and_serialized(self):
        """Test complete Spec creation and serialization."""
        spec = Spec(
            id="auth-system",
            title="User Authentication System",
            summary="Complete auth system with MFA",
            user_story="As a user, I want to authenticate securely",
            acceptance_criteria=["Support email/password", "Support MFA"],
            constraints=["Backwards compatible"],
            dependencies=["base-framework"],
        )

        # Verify all fields
        assert spec.id == "auth-system"
        assert spec.title == "User Authentication System"
        assert spec.version == "1.0.0"
        assert spec.status == "draft"
        assert len(spec.acceptance_criteria) == 2
        assert len(spec.dependencies) == 1

        # Verify it can be serialized
        spec_dict = spec.model_dump()
        assert isinstance(spec_dict, dict)
        assert spec_dict["id"] == "auth-system"

    def test_spec_json_serialization_and_deserialization(self):
        """Test JSON round-trip for Spec."""
        original = Spec(
            id="test-spec",
            title="Test",
            summary="Test spec",
            user_story="Test story",
            acceptance_criteria=["AC1", "AC2"],
            constraints=["C1"],
            dependencies=["dep-1"],
        )

        # Serialize to JSON
        json_str = original.model_dump_json()

        # Deserialize from JSON
        restored = Spec.model_validate_json(json_str)

        # Verify everything matches
        assert restored.id == original.id
        assert restored.title == original.title
        assert restored.acceptance_criteria == original.acceptance_criteria
        assert restored.dependencies == original.dependencies

    def test_spec_with_deployment_lock(self):
        """Test Spec with deployment lock."""
        spec = Spec(
            id="locked-spec",
            title="Locked Spec",
            summary="Spec in production",
            user_story="Production feature",
            acceptance_criteria=["Works"],
            deployment_lock={
                "enabled": True,
                "locked_since": "2026-01-10T00:00:00Z",
                "reason": "Production deployed",
            },
        )

        assert spec.deployment_lock is not None
        assert spec.deployment_lock["enabled"] is True
        assert "reason" in spec.deployment_lock


class TestPlanModelGreen:
    """GREEN phase tests for Plan model."""

    def test_plan_complete_workflow(self):
        """Test Plan creation, modification, and serialization."""
        plan = Plan(
            id="auth-plan",
            spec_id="auth-system",
            title="Authentication Implementation Plan",
            sections=[
                {
                    "title": "Architecture",
                    "description": "System design and components",
                },
                {
                    "title": "Implementation",
                    "description": "Step-by-step implementation",
                },
            ],
            tasks=["task-1", "task-2", "task-3"],
        )

        assert plan.id == "auth-plan"
        assert plan.spec_id == "auth-system"
        assert len(plan.sections) == 2
        assert len(plan.tasks) == 3

        # JSON round-trip
        json_str = plan.model_dump_json()
        restored = Plan.model_validate_json(json_str)
        assert restored.id == plan.id
        assert len(restored.sections) == 2


class TestTaskModelGreen:
    """GREEN phase tests for Task model."""

    def test_task_complete_lifecycle(self):
        """Test Task creation and modification."""
        task = Task(
            id="task-1",
            plan_id="auth-plan",
            title="Implement email authentication",
            acceptance_criteria=[
                "User can register with email",
                "User can login with email/password",
                "Password hashing is secure",
                "Tests pass with >80% coverage",
            ],
            estimated_effort="3 days",
        )

        assert task.id == "task-1"
        assert task.title == "Implement email authentication"
        assert task.status == "pending"
        assert len(task.acceptance_criteria) == 4

        # Status can change
        task.status = "in_progress"
        assert task.status == "in_progress"

        # Code reference can be set
        task.code_reference = "src/auth/email_auth.py"
        assert task.code_reference == "src/auth/email_auth.py"


class TestDecisionModelGreen:
    """GREEN phase tests for Decision model."""

    def test_decision_creation_and_approval(self):
        """Test Decision creation with approval."""
        decision = Decision(
            decision_id="dec-001",
            type="approve_spec",
            artifact_id="auth-system",
            artifact_version="1.0.0",
            approver_role="architect",
            user_choice="approved",
            rationale="Design is sound and meets all requirements",
            approval_status="approved",
            phr_created=True,
        )

        assert decision.decision_id == "dec-001"
        assert decision.type == "approve_spec"
        assert decision.approval_status == "approved"
        assert decision.phr_created is True

    def test_decision_deferral(self):
        """Test Decision with deferral."""
        decision = Decision(
            decision_id="dec-002",
            type="approve_changes",
            artifact_id="plan-1",
            approver_role="tech-lead",
            user_choice="deferred",
            rationale="Need more time to review",
            approval_status="deferred",
            phr_created=True,
            partial_approval_record={
                "approved_steps": [1],
                "deferred_steps": [2, 3],
                "auto_expiry_days": 1,
            },
        )

        assert decision.approval_status == "deferred"
        assert decision.partial_approval_record is not None


class TestPHRModelGreen:
    """GREEN phase tests for PHR model."""

    def test_phr_creation_and_serialization(self):
        """Test PHR creation and JSON serialization."""
        phr = PHR(
            id="7",
            title="Task 1.2 Implement Pydantic Models",
            stage="red",
            date_iso="2026-01-13",
            surface="agent",
            model="Claude Haiku 4.5",
            feature="speckit-agent",
            branch="main",
            user="human",
            command="/sp.implement",
            labels=["implementation", "models", "pydantic"],
            files_yaml=[
                "src/spec_kit_agent/models/spec.py",
                "src/spec_kit_agent/models/plan.py",
                "tests/unit/test_models_red.py",
            ],
            tests_yaml=[
                "tests/unit/test_models_red.py::TestSpecModel",
                "tests/unit/test_models_green.py::TestSpecModelGreen",
            ],
        )

        assert phr.id == "7"
        assert phr.stage == "red"
        assert len(phr.files_yaml) == 3
        assert len(phr.tests_yaml) == 2

        # JSON round-trip
        json_str = phr.model_dump_json()
        restored = PHR.model_validate_json(json_str)
        assert restored.id == phr.id
        assert restored.stage == phr.stage


class TestAsyncOperationModelGreen:
    """GREEN phase tests for AsyncOperation model."""

    def test_async_operation_pending_to_complete(self):
        """Test AsyncOperation lifecycle from pending to complete."""
        start = datetime.now()

        # Start pending
        op = AsyncOperation(
            operation_id="op-001",
            status=AsyncStatus.PENDING,
            start_time=start,
            budget_ms=30000,
        )

        assert op.status == AsyncStatus.PENDING
        assert op.progress_pct == 0.0

        # Progress to in_progress
        op.status = AsyncStatus.IN_PROGRESS
        op.progress_pct = 25.0
        op.elapsed_time_ms = 7500

        assert op.status == AsyncStatus.IN_PROGRESS
        assert op.progress_pct == 25.0

        # Partial results
        op.status = AsyncStatus.PARTIAL
        op.progress_pct = 50.0
        op.elapsed_time_ms = 15000
        op.result = {"completed_steps": ["step1", "step2"]}

        assert op.status == AsyncStatus.PARTIAL
        assert "completed_steps" in op.result

        # Complete
        op.status = AsyncStatus.COMPLETE
        op.progress_pct = 100.0
        op.elapsed_time_ms = 20000
        op.result = {"final_result": "success"}

        assert op.status == AsyncStatus.COMPLETE
        assert op.progress_pct == 100.0

    def test_async_operation_timeout_with_escalation(self):
        """Test AsyncOperation timeout with manager escalation."""
        op = AsyncOperation(
            operation_id="op-002",
            status=AsyncStatus.TIMEOUT,
            start_time=datetime.now(),
            elapsed_time_ms=30000,
            budget_ms=30000,
            progress_pct=75.0,
            result={"partial_analysis": "incomplete"},
            next_action="escalate_to_manager",
            approver_escalation={
                "reason": "Approval wait timeout",
                "approver_id": "architect-1",
                "escalate_to": "manager",
                "elapsed_minutes": 1440,
            },
        )

        assert op.status == AsyncStatus.TIMEOUT
        assert op.next_action == "escalate_to_manager"
        assert op.approver_escalation is not None


class TestModelsExportedCorrectly:
    """Test that all models are exported from models package."""

    def test_all_models_importable_from_package(self):
        """Test that all models can be imported from spec_kit_agent.models."""
        from spec_kit_agent.models import (
            Spec,
            Plan,
            Task,
            Decision,
            PHR,
            AsyncOperation,
            AsyncStatus,
        )

        assert Spec is not None
        assert Plan is not None
        assert Task is not None
        assert Decision is not None
        assert PHR is not None
        assert AsyncOperation is not None
        assert AsyncStatus is not None

    def test_all_models_are_pydantic_v2(self):
        """Verify all models are Pydantic v2 BaseModel subclasses."""
        from pydantic import BaseModel

        assert issubclass(Spec, BaseModel)
        assert issubclass(Plan, BaseModel)
        assert issubclass(Task, BaseModel)
        assert issubclass(Decision, BaseModel)
        assert issubclass(PHR, BaseModel)
        assert issubclass(AsyncOperation, BaseModel)


class TestModelsWithComplexData:
    """Test models with realistic, complex data."""

    def test_spec_with_complex_deployment_lock(self):
        """Test Spec with realistic deployment lock data."""
        spec = Spec(
            id="prod-feature",
            title="Production Feature",
            summary="Critical feature in production",
            user_story="Business requirement",
            acceptance_criteria=["Works in production", "High availability"],
            deployment_lock={
                "enabled": True,
                "locked_since": "2026-01-10T10:30:00Z",
                "locked_until": "2026-01-17T10:30:00Z",
                "reason": "Critical production deployment",
                "locked_by": "on-call-sre",
            },
        )

        assert spec.deployment_lock["enabled"] is True
        assert "locked_by" in spec.deployment_lock

    def test_plan_with_complex_sections(self):
        """Test Plan with realistic section structure."""
        plan = Plan(
            id="complex-plan",
            spec_id="complex-spec",
            sections=[
                {
                    "title": "Phase 1: Foundation",
                    "description": "Build core infrastructure",
                    "estimated_duration_days": 5,
                    "tasks": ["task-1", "task-2"],
                },
                {
                    "title": "Phase 2: Implementation",
                    "description": "Implement features",
                    "estimated_duration_days": 10,
                    "tasks": ["task-3", "task-4", "task-5"],
                },
                {
                    "title": "Phase 3: Testing",
                    "description": "Comprehensive testing",
                    "estimated_duration_days": 5,
                    "tasks": ["task-6", "task-7"],
                },
            ],
            tasks=["task-1", "task-2", "task-3", "task-4", "task-5", "task-6", "task-7"],
        )

        assert len(plan.sections) == 3
        assert len(plan.tasks) == 7
        assert plan.sections[0]["tasks"] == ["task-1", "task-2"]

    def test_decision_with_multi_approver_tracking(self):
        """Test Decision with multi-approver sequential tracking."""
        decision = Decision(
            decision_id="dec-multi",
            type="approve_propagation",
            artifact_id="spec-1",
            approver_role="architect",
            user_choice="approved",
            rationale="Design approved",
            approval_status="approved",
            phr_created=True,
            sequential_approval_status=[
                {
                    "role": "architect",
                    "approved": True,
                    "approved_at": "2026-01-13T10:00:00Z",
                    "approver_id": "arch-1",
                },
                {
                    "role": "tech-lead",
                    "approved": False,
                    "approved_at": None,
                    "approver_id": None,
                },
                {
                    "role": "on-call-sre",
                    "approved": False,
                    "approved_at": None,
                    "approver_id": None,
                },
            ],
        )

        assert len(decision.sequential_approval_status) == 3
        assert decision.sequential_approval_status[0]["approved"] is True
        assert decision.sequential_approval_status[1]["approved"] is False
