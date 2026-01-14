"""
Phase 2.4 RED Tests: Approval Routing Multi-Approver Logic

This module tests the approval routing system with multi-approver support,
sequential approval flow, partial approval/deferral, and escalation.

Test Coverage:
- ApprovalRequest model creation and validation
- Sequential approval routing
- Partial approval and deferral tracking
- Deferral expiry and auto-escalation
- Sequential blocking (N+1 waits for N)
- Multi-approver workflow integration
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path

# These will be imported from the implementation
from spec_kit_agent.models.decision import Decision, ApprovalRequest, DeferralRecord, ApprovalStep
from spec_kit_agent.approval.approver import ApprovalManager, ApprovalRouter
from spec_kit_agent.approval.deferral import DeferralManager
from spec_kit_agent.orchestrator.base import SpecKitOrchestrator


class TestApprovalRequestModel:
    """Test ApprovalRequest data structure and validation."""

    def test_create_approval_request_with_required_fields(self):
        """ApprovalRequest created with minimal required fields."""
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={"change_type": "breaking", "affected_specs": ["auth", "api"]},
        )
        assert req.decision_id == "dec-001"
        assert req.artifact_id == "spec-auth"
        assert len(req.approver_roles) == 3
        assert req.approval_type == "sequential"
        assert req.context["change_type"] == "breaking"

    def test_approval_request_sequential_vs_parallel(self):
        """ApprovalRequest supports both sequential and parallel types."""
        seq_req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead"],
            approval_type="sequential",
            context={},
        )
        assert seq_req.approval_type == "sequential"

        par_req = ApprovalRequest(
            decision_id="dec-002",
            artifact_id="spec-api",
            approver_roles=["architect", "tech-lead"],
            approval_type="parallel",
            context={},
        )
        assert par_req.approval_type == "parallel"

    def test_approval_request_tracks_created_at(self):
        """ApprovalRequest tracks creation timestamp."""
        now = datetime.now()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )
        assert req.created_at is not None
        assert req.created_at >= now
        assert (req.created_at - now).total_seconds() < 1

    def test_approval_request_empty_approver_roles_invalid(self):
        """ApprovalRequest with empty approver_roles is invalid."""
        with pytest.raises((ValueError, AssertionError)):
            ApprovalRequest(
                decision_id="dec-001",
                artifact_id="spec-auth",
                approver_roles=[],
                approval_type="sequential",
                context={},
            )

    def test_approval_request_invalid_approval_type(self):
        """ApprovalRequest with invalid approval_type is invalid."""
        with pytest.raises((ValueError, AssertionError)):
            ApprovalRequest(
                decision_id="dec-001",
                artifact_id="spec-auth",
                approver_roles=["architect"],
                approval_type="invalid_type",
                context={},
            )


class TestSequentialApprovalRouting:
    """Test sequential approval flow (Approver 1 → 2 → 3)."""

    def test_determine_current_approver_sequential_flow(self):
        """Router determines correct approver in sequential flow."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Initial: architect should approve first
        current = router.get_current_approver(req)
        assert current == "architect"

    def test_sequential_approval_blocks_next_step(self):
        """Sequential approval: Step N+1 blocked until N approved."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Tech-lead cannot approve until architect approves
        can_approve = router.can_approve(req, approver_role="tech-lead")
        assert can_approve is False

        # Architect can approve
        can_approve = router.can_approve(req, approver_role="architect")
        assert can_approve is True

    def test_sequential_approval_transitions_after_approval(self):
        """After architect approves, tech-lead becomes current approver."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Architect approves
        router.approve_step(req, approver_role="architect", rationale="Looks good")

        # Now tech-lead is current
        current = router.get_current_approver(req)
        assert current == "tech-lead"

    def test_all_sequential_approvals_required(self):
        """All approvers must approve in sequence for completion."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Approve architect
        router.approve_step(req, approver_role="architect", rationale="")
        assert not router.is_fully_approved(req)

        # Approve tech-lead
        router.approve_step(req, approver_role="tech-lead", rationale="")
        assert not router.is_fully_approved(req)

        # Approve on-call-sre
        router.approve_step(req, approver_role="on-call-sre", rationale="")
        assert router.is_fully_approved(req)


class TestPartialApprovalAndDeferral:
    """Test partial approval (approve step N, defer step M)."""

    def test_defer_approval_step(self):
        """User can defer approval to later time."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Architect defers
        deferral = manager.create_deferral(
            approval_request=req,
            approver_role="architect",
            defer_reason="Need more details",
            auto_expiry_days=1,
        )
        assert deferral.approver_role == "architect"
        assert deferral.defer_reason == "Need more details"
        assert deferral.auto_expiry_days == 1

    def test_deferral_has_expiry_timestamp(self):
        """Deferral record includes expiry timestamp."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=1
        )
        assert deferral.expiry_at is not None
        expected_expiry = datetime.now() + timedelta(days=1)
        # Allow 1 second tolerance
        assert abs((deferral.expiry_at - expected_expiry).total_seconds()) < 1

    def test_sequential_approval_blocked_when_previous_deferred(self):
        """Step N+1 cannot proceed if step N is deferred."""
        router = ApprovalRouter()
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Architect defers
        manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=1
        )

        # Tech-lead cannot approve (previous step deferred)
        can_approve = router.can_approve(req, approver_role="tech-lead")
        assert can_approve is False

    def test_deferral_can_be_overridden_with_approval(self):
        """Deferred step can be approved after deferral."""
        router = ApprovalRouter()
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead"],
            approval_type="sequential",
            context={},
        )

        # Architect defers, then later approves
        manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=1
        )

        # Clear deferral and approve
        manager.clear_deferral(req, approver_role="architect")
        router.approve_step(req, approver_role="architect", rationale="")

        # Tech-lead can now approve
        can_approve = router.can_approve(req, approver_role="tech-lead")
        assert can_approve is True


class TestDeferralTrackingAndExpiry:
    """Test deferral expiry and automatic escalation."""

    def test_deferral_expiry_calculation(self):
        """Deferral expiry calculated correctly."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=2
        )

        # Expiry should be ~2 days from now
        expected_expiry = datetime.now() + timedelta(days=2)
        time_diff = abs((deferral.expiry_at - expected_expiry).total_seconds())
        assert time_diff < 1  # Within 1 second

    def test_deferral_is_expired(self):
        """Check if deferral has expired."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        # Create deferral with 0 days expiry (immediately expired)
        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=0
        )

        # Should be expired
        is_expired = manager.is_expired(deferral)
        assert is_expired is True

    def test_deferral_not_expired_if_time_remaining(self):
        """Deferral not expired if time remaining."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        # Create deferral with 10 days expiry
        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=10
        )

        # Should not be expired
        is_expired = manager.is_expired(deferral)
        assert is_expired is False

    def test_expired_deferral_requires_escalation(self):
        """Expired deferral must escalate to manager."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead"],
            approval_type="sequential",
            context={},
        )

        # Create expired deferral
        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=0
        )

        # Check if escalation triggered
        should_escalate = manager.should_escalate(deferral)
        assert should_escalate is True


class TestAutoEscalation:
    """Test automatic escalation to manager on timeout."""

    def test_escalation_to_manager_on_deferral_expiry(self):
        """Expired deferral escalates to manager."""
        manager = DeferralManager()
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead"],
            approval_type="sequential",
            context={},
        )

        # Create expired deferral
        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=0
        )

        # Escalate
        escalation = manager.escalate_deferral(deferral, escalator_role="manager")
        assert escalation.escalated_to_role == "manager"
        assert escalation.original_approver_role == "architect"

    def test_escalation_tracked_in_approval_request(self):
        """Escalation recorded in ApprovalRequest history."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=0
        )

        escalation = manager.escalate_deferral(
            deferral, escalator_role="manager", approval_request=req
        )

        # Escalation should be recorded
        escalations = manager.get_escalations_for_request(req)
        assert len(escalations) == 1
        assert escalations[0].original_approver_role == "architect"

    def test_escalation_creates_new_approval_step(self):
        """Escalation adds new approver to step."""
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        deferral = manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=0
        )

        escalation = manager.escalate_deferral(deferral, escalator_role="manager")

        # Manager should now be in escalation approvers
        assert escalation.escalated_to_role == "manager"


class TestApprovalGate:
    """Test approval gate (no changes until all approvals received)."""

    def test_changes_blocked_until_fully_approved(self):
        """Changes cannot be applied without full approval."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Architect hasn't approved yet
        can_apply = router.can_apply_changes(req)
        assert can_apply is False

        # Architect approves, but others haven't
        router.approve_step(req, approver_role="architect", rationale="")
        can_apply = router.can_apply_changes(req)
        assert can_apply is False

        # All approvals
        router.approve_step(req, approver_role="tech-lead", rationale="")
        router.approve_step(req, approver_role="on-call-sre", rationale="")
        can_apply = router.can_apply_changes(req)
        assert can_apply is True

    def test_single_approval_sufficient_if_only_approver(self):
        """Single approver's approval gates changes if only approver."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        # Before approval: changes blocked
        can_apply = router.can_apply_changes(req)
        assert can_apply is False

        # After approval: changes allowed
        router.approve_step(req, approver_role="architect", rationale="")
        can_apply = router.can_apply_changes(req)
        assert can_apply is True


class TestApprovalRequestIntegrationWithOrchestrator:
    """Test ApprovalRequest integrated with orchestrator."""

    @pytest.mark.asyncio
    async def test_orchestrator_pauses_for_approval(self, orchestrator):
        """Orchestrator pauses workflow awaiting approval."""
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        # Orchestrator awaits approval
        task = asyncio.create_task(orchestrator.await_approval(req))

        # Let it start waiting
        await asyncio.sleep(0.1)

        # Approval arrives
        orchestrator.record_approval(
            decision_id="dec-001", approver_role="architect", approved=True, rationale="OK"
        )

        # Orchestrator should resume
        result = await asyncio.wait_for(task, timeout=1.0)
        assert result is not None

    @pytest.mark.asyncio
    async def test_orchestrator_rejects_on_rejection(self, orchestrator):
        """Orchestrator fails workflow if approval rejected."""
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        task = asyncio.create_task(orchestrator.await_approval(req))
        await asyncio.sleep(0.1)

        # Rejection received
        orchestrator.record_approval(
            decision_id="dec-001",
            approver_role="architect",
            approved=False,
            rationale="Does not meet requirements",
        )

        # Orchestrator should fail
        with pytest.raises((RuntimeError, ValueError)):
            await asyncio.wait_for(task, timeout=1.0)


class TestParallelApprovals:
    """Test parallel approval flow (concurrent independent approvals)."""

    def test_parallel_approval_allows_concurrent_steps(self):
        """Parallel approval allows multiple approvers concurrently."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="parallel",
            context={},
        )

        # All approvers can approve simultaneously
        assert router.can_approve(req, approver_role="architect") is True
        assert router.can_approve(req, approver_role="tech-lead") is True
        assert router.can_approve(req, approver_role="on-call-sre") is True

    def test_parallel_approval_not_blocked_by_deferral(self):
        """One approver's deferral doesn't block others in parallel."""
        router = ApprovalRouter()
        manager = DeferralManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="parallel",
            context={},
        )

        # Architect defers
        manager.create_deferral(
            approval_request=req, approver_role="architect", defer_reason="", auto_expiry_days=1
        )

        # Tech-lead and on-call-sre can still approve
        assert router.can_approve(req, approver_role="tech-lead") is True
        assert router.can_approve(req, approver_role="on-call-sre") is True


class TestApprovalRejection:
    """Test approval rejection and re-submission."""

    def test_reject_approval_request(self):
        """Approver can reject approval request."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        # Reject
        router.reject_step(req, approver_role="architect", reason="Does not meet requirements")

        # Request should be marked as rejected
        assert req.status == "rejected"
        assert req.rejection_reason is not None

    def test_rejected_request_requires_resubmission(self):
        """Rejected request must be resubmitted."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        router.reject_step(req, approver_role="architect", reason="")

        # Cannot apply changes
        can_apply = router.can_apply_changes(req)
        assert can_apply is False


class TestApprovalAuditTrail:
    """Test approval audit trail and decision recording."""

    def test_approval_records_timestamp_and_approver(self):
        """Approval records exact timestamp and approver."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        now = datetime.now()
        router.approve_step(req, approver_role="architect", rationale="Approved")

        # Approval recorded
        approvals = router.get_approvals(req)
        assert len(approvals) == 1
        assert approvals[0]["approver_role"] == "architect"
        assert approvals[0]["approved_at"] >= now

    def test_approval_includes_rationale(self):
        """Approval includes approver's rationale."""
        router = ApprovalRouter()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect"],
            approval_type="sequential",
            context={},
        )

        rationale = "Meets architectural standards"
        router.approve_step(req, approver_role="architect", rationale=rationale)

        approvals = router.get_approvals(req)
        assert approvals[0]["rationale"] == rationale


class TestApprovalRequestStatePersistence:
    """Test ApprovalRequest state saved/loaded correctly."""

    def test_approval_request_can_be_serialized(self):
        """ApprovalRequest can be serialized to dict."""
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead"],
            approval_type="sequential",
            context={"reason": "Breaking change"},
        )

        req_dict = req.to_dict()
        assert req_dict["decision_id"] == "dec-001"
        assert req_dict["artifact_id"] == "spec-auth"
        assert req_dict["approval_type"] == "sequential"

    def test_approval_request_can_be_deserialized(self):
        """ApprovalRequest can be reconstructed from dict."""
        data = {
            "decision_id": "dec-001",
            "artifact_id": "spec-auth",
            "approver_roles": ["architect", "tech-lead"],
            "approval_type": "sequential",
            "context": {},
            "created_at": datetime.now().isoformat(),
            "status": "pending",
        }

        req = ApprovalRequest.from_dict(data)
        assert req.decision_id == "dec-001"
        assert req.artifact_id == "spec-auth"
        assert req.approval_type == "sequential"


class TestApprovalManagerOrchestration:
    """Test ApprovalManager orchestrating full approval workflow."""

    def test_approval_manager_routes_to_first_approver(self):
        """ApprovalManager routes to first approver initially."""
        manager = ApprovalManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        current = manager.get_current_approver(req)
        assert current == "architect"

    def test_approval_manager_advances_after_approval(self):
        """ApprovalManager advances to next approver."""
        manager = ApprovalManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead", "on-call-sre"],
            approval_type="sequential",
            context={},
        )

        # Architect approves
        manager.approve_step(req, approver_role="architect", rationale="OK")

        # Next is tech-lead
        current = manager.get_current_approver(req)
        assert current == "tech-lead"

    def test_approval_manager_completes_on_final_approval(self):
        """ApprovalManager marks complete on final approval."""
        manager = ApprovalManager()
        req = ApprovalRequest(
            decision_id="dec-001",
            artifact_id="spec-auth",
            approver_roles=["architect", "tech-lead"],
            approval_type="sequential",
            context={},
        )

        manager.approve_step(req, approver_role="architect", rationale="")
        assert not manager.is_fully_approved(req)

        manager.approve_step(req, approver_role="tech-lead", rationale="")
        assert manager.is_fully_approved(req)
