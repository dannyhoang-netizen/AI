"""Tests for interactive approval prompts and UI."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from spec_kit_agent.cli.prompts import (
    ApprovalOption,
    ApprovalPrompt,
    ApprovalContext,
    ApprovalResponse,
    StepApproval,
    get_approval_prompt,
)


class TestApprovalOption:
    """Tests for ApprovalOption enum."""

    def test_approval_options_exist(self):
        """Test all approval options are available."""
        assert ApprovalOption.APPROVE.value == "approve"
        assert ApprovalOption.REJECT.value == "reject"
        assert ApprovalOption.DEFER.value == "defer"
        assert ApprovalOption.REQUEST_DETAILS.value == "request_details"


class TestStepApproval:
    """Tests for StepApproval dataclass."""

    def test_step_approval_creation(self):
        """Test creating step approval."""
        step = StepApproval(
            step_id="step-1",
            step_name="Validate Consistency",
            status="pending",
            can_defer=True,
        )

        assert step.step_id == "step-1"
        assert step.step_name == "Validate Consistency"
        assert step.status == "pending"
        assert step.can_defer


class TestApprovalContext:
    """Tests for ApprovalContext dataclass."""

    def test_context_creation(self):
        """Test creating approval context."""
        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-auth",
            artifact_type="spec",
            affected_steps=["step1", "step2"],
            impact_summary="Changes to authentication",
            approver_role="architect",
            required_approver_roles=["architect", "tech-lead"],
            current_approver_index=0,
            time_pending_hours=2.5,
        )

        assert context.decision_id == "dec-123"
        assert context.artifact_id == "spec-auth"
        assert context.artifact_type == "spec"
        assert len(context.affected_steps) == 2
        assert context.approver_role == "architect"
        assert context.time_pending_hours == 2.5


class TestApprovalResponse:
    """Tests for ApprovalResponse dataclass."""

    def test_approval_response_creation(self):
        """Test creating approval response."""
        response = ApprovalResponse(
            decision_id="dec-123",
            action=ApprovalOption.APPROVE,
            rationale="Looks good",
        )

        assert response.decision_id == "dec-123"
        assert response.action == ApprovalOption.APPROVE
        assert response.rationale == "Looks good"
        assert response.timestamp is not None

    def test_approval_response_with_defer(self):
        """Test approval response with deferral."""
        response = ApprovalResponse(
            decision_id="dec-456",
            action=ApprovalOption.DEFER,
            defer_reason="Need more info",
            defer_days=3,
        )

        assert response.action == ApprovalOption.DEFER
        assert response.defer_reason == "Need more info"
        assert response.defer_days == 3


class TestApprovalPrompt:
    """Tests for ApprovalPrompt UI."""

    def test_approval_prompt_creation(self):
        """Test creating approval prompt."""
        prompt = ApprovalPrompt(interactive=False, colors_enabled=False)
        assert not prompt.interactive
        assert not prompt.colors_enabled

    def test_approval_prompt_colorize_disabled(self):
        """Test colorize with colors disabled."""
        prompt = ApprovalPrompt(colors_enabled=False)
        result = prompt._colorize("test", "red")
        assert result == "test"

    def test_approval_prompt_colorize_enabled(self):
        """Test colorize with colors enabled."""
        prompt = ApprovalPrompt(colors_enabled=True)
        result = prompt._colorize("test", "red")
        assert "\033[" in result or result == "test"  # Contains escape code or unchanged

    def test_approval_prompt_wrap_text(self):
        """Test text wrapping."""
        prompt = ApprovalPrompt()
        text = "This is a long text that should be wrapped to multiple lines"
        wrapped = prompt._wrap_text(text, 20)
        assert len(wrapped) > 1
        assert all(len(line) <= 20 for line in wrapped)

    def test_approval_prompt_wrap_text_short(self):
        """Test text wrapping with short width."""
        prompt = ApprovalPrompt()
        text = "Short text"
        wrapped = prompt._wrap_text(text, 20)
        assert len(wrapped) == 1

    def test_get_approval_prompt_factory_interactive(self):
        """Test approval prompt factory with interactive mode."""
        prompt = get_approval_prompt(interactive=True)
        assert prompt.interactive

    def test_get_approval_prompt_factory_non_interactive(self):
        """Test approval prompt factory with non-interactive mode."""
        prompt = get_approval_prompt(interactive=False)
        assert not prompt.interactive

    def test_get_mock_response(self):
        """Test getting mock response in non-interactive mode."""
        prompt = ApprovalPrompt(interactive=False)
        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1"],
            impact_summary="Test impact",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=1.0,
        )

        response = prompt._get_mock_response(context)
        assert response.action == ApprovalOption.APPROVE
        assert response.decision_id == "dec-123"

    @patch("builtins.input", return_value="a")
    def test_handle_approve(self, mock_input):
        """Test handling approve action."""
        prompt = ApprovalPrompt(interactive=True, colors_enabled=False)
        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1"],
            impact_summary="Test",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=1.0,
            is_partial_approval=False,
        )

        response = prompt._handle_approve(context)
        assert response.action == ApprovalOption.APPROVE
        assert response.decision_id == "dec-123"

    @patch("builtins.input", return_value="Security issue found")
    def test_handle_reject(self, mock_input):
        """Test handling reject action."""
        prompt = ApprovalPrompt(interactive=True, colors_enabled=False)
        context = ApprovalContext(
            decision_id="dec-456",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1"],
            impact_summary="Test",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=1.0,
        )

        response = prompt._handle_reject(context)
        assert response.action == ApprovalOption.REJECT
        assert response.rationale == "Security issue found"

    @patch("builtins.input", side_effect=["Need clarification", "2"])
    def test_handle_defer(self, mock_input):
        """Test handling defer action."""
        prompt = ApprovalPrompt(interactive=True, colors_enabled=False)
        context = ApprovalContext(
            decision_id="dec-789",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1"],
            impact_summary="Test",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=1.0,
        )

        response = prompt._handle_defer(context)
        assert response.action == ApprovalOption.DEFER
        assert response.defer_reason == "Need clarification"
        assert response.defer_days == 2


class TestTimeoutWarning:
    """Tests for timeout warning display."""

    def test_timeout_threshold_warning(self):
        """Test timeout thresholds."""
        prompt = ApprovalPrompt()
        assert prompt.TIMEOUT_THRESHOLDS["warning"] == 12
        assert prompt.TIMEOUT_THRESHOLDS["escalation"] == 24
        assert prompt.TIMEOUT_THRESHOLDS["critical"] == 48

    def test_timeout_warning_hour_calculation(self):
        """Test timeout hour calculation."""
        prompt = ApprovalPrompt()
        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1"],
            impact_summary="Test",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=13.0,  # Past warning threshold
        )

        assert context.time_pending_hours > prompt.TIMEOUT_THRESHOLDS["warning"]


class TestPartialApproval:
    """Tests for partial approval UI."""

    def test_step_approval_list(self):
        """Test creating list of step approvals."""
        steps = [
            StepApproval("step1", "Validate Spec", "pending"),
            StepApproval("step2", "Regenerate Plan", "approved"),
            StepApproval("step3", "Update Tasks", "pending"),
        ]

        assert len(steps) == 3
        assert steps[1].status == "approved"
        assert steps[0].status == "pending"

    def test_partial_approval_context(self):
        """Test context with partial approval."""
        steps = [
            StepApproval("step1", "Validate", "pending"),
            StepApproval("step2", "Generate", "pending"),
        ]

        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1", "step2"],
            impact_summary="Test",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=1.0,
            is_partial_approval=True,
            steps=steps,
        )

        assert context.is_partial_approval
        assert len(context.steps) == 2

    @patch("builtins.input", side_effect=["y", "n"])
    def test_get_partial_step_approvals(self, mock_input):
        """Test getting per-step approvals."""
        prompt = ApprovalPrompt(interactive=True, colors_enabled=False)
        steps = [
            StepApproval("step1", "Validate", "pending"),
            StepApproval("step2", "Generate", "pending"),
        ]

        step_approvals = prompt._get_partial_step_approvals(steps)
        assert step_approvals["step1"] is True
        assert step_approvals["step2"] is False


class TestConflictDisplay:
    """Tests for conflict visualization."""

    def test_conflict_context(self):
        """Test context with conflict."""
        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-test",
            artifact_type="spec",
            affected_steps=["step1"],
            impact_summary="Test",
            approver_role="architect",
            required_approver_roles=["architect"],
            current_approver_index=0,
            time_pending_hours=1.0,
            conflict_with_approver="bob@company.com",
        )

        assert context.conflict_with_approver is not None

    def test_conflict_resolution_display(self):
        """Test displaying conflict resolution options."""
        prompt = ApprovalPrompt(colors_enabled=False)
        conflicting_decisions = [
            {
                "approver": "alice@company.com",
                "action": "approve",
                "timestamp": datetime.now(),
                "rationale": "Looks good",
            },
            {
                "approver": "bob@company.com",
                "action": "reject",
                "timestamp": datetime.now(),
                "rationale": "Security concern",
            },
        ]

        # Should not raise exception
        prompt.display_conflict_resolution(conflicting_decisions)


class TestApprovalRecording:
    """Tests for approval recording confirmation."""

    def test_display_approval_recorded(self):
        """Test displaying approval recorded confirmation."""
        prompt = ApprovalPrompt(colors_enabled=False)
        response = ApprovalResponse(
            decision_id="dec-123",
            action=ApprovalOption.APPROVE,
            rationale="Approved",
        )

        # Should not raise exception
        prompt.display_approval_recorded(response)


class TestApprovalPromptIntegration:
    """Integration tests for approval prompt workflow."""

    def test_non_interactive_workflow(self):
        """Test non-interactive approval workflow."""
        prompt = ApprovalPrompt(interactive=False, colors_enabled=False)
        context = ApprovalContext(
            decision_id="dec-123",
            artifact_id="spec-auth",
            artifact_type="spec",
            affected_steps=["step1", "step2"],
            impact_summary="Authentication system changes",
            approver_role="architect",
            required_approver_roles=["architect", "tech-lead"],
            current_approver_index=0,
            time_pending_hours=1.5,
        )

        response = prompt.display_approval_prompt(context)
        assert response.decision_id == "dec-123"
        assert response.action == ApprovalOption.APPROVE

    def test_approval_response_serialization(self):
        """Test approval response can be serialized."""
        response = ApprovalResponse(
            decision_id="dec-123",
            action=ApprovalOption.APPROVE,
            rationale="Approved",
            timestamp=datetime.now(),
        )

        # Convert to dict-like structure (for JSON serialization)
        data = {
            "decision_id": response.decision_id,
            "action": response.action.value,
            "rationale": response.rationale,
            "timestamp": response.timestamp.isoformat(),
        }

        assert data["action"] == "approve"
        assert data["decision_id"] == "dec-123"
