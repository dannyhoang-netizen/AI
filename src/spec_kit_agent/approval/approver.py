"""Approval routing system for multi-approver sequential/parallel flows.

Handles approval request routing, sequential approval blocking, partial approval,
and deferral tracking. Coordinates multi-approver workflows with no auto-bypass.
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from spec_kit_agent.models.decision import ApprovalRequest


@dataclass
class ApprovalRecord:
    """Record of a single approval decision."""

    approver_role: str
    approved: bool
    approved_at: datetime
    rationale: str
    deferred: bool = False
    defer_reason: Optional[str] = None


class ApprovalRouter:
    """Routes approval requests through approver chain.

    Enforces sequential blocking, parallel independence, and gates changes
    until all approvals received.
    """

    def __init__(self):
        self.approvals: Dict[str, List[ApprovalRecord]] = {}
        self.current_index: Dict[str, int] = {}

    def get_current_approver(self, req: ApprovalRequest) -> Optional[str]:
        """Get current approver for sequential flow.

        Returns:
            Role name of current approver, or None if fully approved.
        """
        if req.decision_id not in self.current_index:
            self.current_index[req.decision_id] = 0

        idx = self.current_index[req.decision_id]
        if idx < len(req.approver_roles):
            return req.approver_roles[idx]
        return None

    def can_approve(self, req: ApprovalRequest, approver_role: str) -> bool:
        """Check if approver can approve now.

        For sequential: Only current approver can approve.
        For parallel: Any approver can approve.
        """
        if req.approval_type == "parallel":
            # Any approver can approve in parallel
            return approver_role in req.approver_roles

        # Sequential: check if this is the current approver
        current = self.get_current_approver(req)
        return approver_role == current

    def approve_step(self, req: ApprovalRequest, approver_role: str, rationale: str) -> None:
        """Record an approval step.

        Args:
            req: Approval request
            approver_role: Role of approver
            rationale: Approval rationale
        """
        # Ensure current_index is initialized
        if req.decision_id not in self.current_index:
            self.current_index[req.decision_id] = 0

        if req.decision_id not in self.approvals:
            self.approvals[req.decision_id] = []

        record = ApprovalRecord(
            approver_role=approver_role,
            approved=True,
            approved_at=datetime.now(),
            rationale=rationale,
        )
        self.approvals[req.decision_id].append(record)

        # Advance to next approver in sequential flow
        if req.approval_type == "sequential":
            self.current_index[req.decision_id] += 1

    def reject_step(self, req: ApprovalRequest, approver_role: str, reason: str) -> None:
        """Record an approval rejection.

        Args:
            req: Approval request
            approver_role: Role of rejecting approver
            reason: Rejection reason
        """
        if req.decision_id not in self.approvals:
            self.approvals[req.decision_id] = []

        record = ApprovalRecord(
            approver_role=approver_role,
            approved=False,
            approved_at=datetime.now(),
            rationale=reason,
        )
        self.approvals[req.decision_id].append(record)
        req.status = "rejected"
        req.rejection_reason = reason

    def is_fully_approved(self, req: ApprovalRequest) -> bool:
        """Check if all approvals received.

        Returns:
            True if all approvers in chain have approved.
        """
        # If never approved, not fully approved
        if req.decision_id not in self.approvals:
            return False

        approvals = self.approvals[req.decision_id]

        # Count unique roles that have approved (not deferred)
        approved_roles = set()
        for a in approvals:
            if a.approved and not a.deferred:
                approved_roles.add(a.approver_role)

        # All roles must have approved (not counting rejections/deferrals)
        return len(approved_roles) == len(req.approver_roles)

    def can_apply_changes(self, req: ApprovalRequest) -> bool:
        """Check if changes can be applied.

        Changes only apply when all approvals received (approval gate).
        """
        if req.status == "rejected":
            return False
        return self.is_fully_approved(req)

    def get_approvals(self, req: ApprovalRequest) -> List[Dict[str, Any]]:
        """Get all approval records for request.

        Returns:
            List of approval records with timestamps and rationales.
        """
        if req.decision_id not in self.approvals:
            return []

        result = []
        for record in self.approvals[req.decision_id]:
            result.append(
                {
                    "approver_role": record.approver_role,
                    "approved": record.approved,
                    "approved_at": record.approved_at,
                    "rationale": record.rationale,
                }
            )
        return result


class ApprovalManager:
    """Manages complete approval workflow orchestration.

    Coordinates routing, deferral, escalation, and approval gates.
    """

    def __init__(self):
        self.router = ApprovalRouter()

    def get_current_approver(self, req: ApprovalRequest) -> Optional[str]:
        """Get current approver."""
        return self.router.get_current_approver(req)

    def approve_step(self, req: ApprovalRequest, approver_role: str, rationale: str) -> None:
        """Record approval."""
        self.router.approve_step(req, approver_role, rationale)

    def reject_step(self, req: ApprovalRequest, approver_role: str, reason: str) -> None:
        """Record rejection."""
        self.router.reject_step(req, approver_role, reason)

    def is_fully_approved(self, req: ApprovalRequest) -> bool:
        """Check full approval."""
        return self.router.is_fully_approved(req)

    def can_apply_changes(self, req: ApprovalRequest) -> bool:
        """Check if changes can be applied."""
        return self.router.can_apply_changes(req)
