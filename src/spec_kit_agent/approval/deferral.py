"""Deferral tracking and escalation management.

Handles deferral creation, expiry detection, and automatic escalation
to managers when deferrals expire (no auto-bypass).
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from spec_kit_agent.models.decision import ApprovalRequest


@dataclass
class DeferralRecord:
    """Record of a deferral (deferred approval)."""

    approver_role: str
    defer_reason: str
    deferred_at: datetime
    auto_expiry_days: int
    expiry_at: datetime
    escalated: bool = False
    escalated_to: Optional[str] = None
    escalated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "approver_role": self.approver_role,
            "defer_reason": self.defer_reason,
            "deferred_at": self.deferred_at.isoformat(),
            "auto_expiry_days": self.auto_expiry_days,
            "expiry_at": self.expiry_at.isoformat(),
            "escalated": self.escalated,
            "escalated_to": self.escalated_to,
            "escalated_at": self.escalated_at.isoformat() if self.escalated_at else None,
        }


@dataclass
class EscalationRecord:
    """Record of an escalation (deferral expiry → manager)."""

    original_approver_role: str
    escalated_to_role: str
    escalated_at: datetime
    reason: str = "Deferral expiry"

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "original_approver_role": self.original_approver_role,
            "escalated_to_role": self.escalated_to_role,
            "escalated_at": self.escalated_at.isoformat(),
            "reason": self.reason,
        }


class DeferralManager:
    """Manages deferrals and escalations.

    Tracks deferrals, detects expiry, and escalates to managers
    without auto-bypassing.
    """

    def __init__(self):
        self.deferrals: Dict[str, List[DeferralRecord]] = {}
        self.escalations: Dict[str, List[EscalationRecord]] = {}

    def create_deferral(
        self,
        approval_request: ApprovalRequest,
        approver_role: str,
        defer_reason: str,
        auto_expiry_days: int,
    ) -> DeferralRecord:
        """Create a deferral record.

        Args:
            approval_request: The approval being deferred
            approver_role: Role of approver who deferred
            defer_reason: Reason for deferral
            auto_expiry_days: Days until auto-escalation (0 = immediate)

        Returns:
            Created DeferralRecord
        """
        if approval_request.decision_id not in self.deferrals:
            self.deferrals[approval_request.decision_id] = []

        now = datetime.now()
        expiry = now + timedelta(days=auto_expiry_days)

        record = DeferralRecord(
            approver_role=approver_role,
            defer_reason=defer_reason,
            deferred_at=now,
            auto_expiry_days=auto_expiry_days,
            expiry_at=expiry,
        )

        self.deferrals[approval_request.decision_id].append(record)
        return record

    def is_expired(self, deferral: DeferralRecord) -> bool:
        """Check if deferral has expired.

        Args:
            deferral: DeferralRecord to check

        Returns:
            True if expiry_at is in the past
        """
        return datetime.now() >= deferral.expiry_at

    def should_escalate(self, deferral: DeferralRecord) -> bool:
        """Check if deferral should be escalated.

        Args:
            deferral: DeferralRecord to check

        Returns:
            True if expired and not yet escalated
        """
        return self.is_expired(deferral) and not deferral.escalated

    def escalate_deferral(
        self,
        deferral: DeferralRecord,
        escalator_role: str,
        approval_request: Optional[ApprovalRequest] = None,
    ) -> EscalationRecord:
        """Escalate a deferral to manager.

        Args:
            deferral: DeferralRecord to escalate
            escalator_role: Role escalating (typically "manager")
            approval_request: The approval request being escalated (for tracking)

        Returns:
            Created EscalationRecord
        """
        escalation = EscalationRecord(
            original_approver_role=deferral.approver_role,
            escalated_to_role=escalator_role,
            escalated_at=datetime.now(),
        )

        # Mark deferral as escalated
        deferral.escalated = True
        deferral.escalated_to = escalator_role
        deferral.escalated_at = datetime.now()

        # Track escalation if approval_request provided
        if approval_request:
            self.record_escalation(approval_request, escalation)

        return escalation

    def clear_deferral(self, approval_request: ApprovalRequest, approver_role: str) -> None:
        """Clear deferral for an approver.

        Removes deferral so approver can now approve or reject.

        Args:
            approval_request: The approval request
            approver_role: Role of approver whose deferral to clear
        """
        if approval_request.decision_id not in self.deferrals:
            return

        # Remove deferrals for this approver
        self.deferrals[approval_request.decision_id] = [
            d
            for d in self.deferrals[approval_request.decision_id]
            if d.approver_role != approver_role
        ]

    def get_deferrals_for_request(self, approval_request: ApprovalRequest) -> List[DeferralRecord]:
        """Get all deferrals for request.

        Args:
            approval_request: The approval request

        Returns:
            List of DeferralRecords
        """
        return self.deferrals.get(approval_request.decision_id, [])

    def get_escalations_for_request(
        self, approval_request: ApprovalRequest
    ) -> List[EscalationRecord]:
        """Get all escalations for request.

        Args:
            approval_request: The approval request

        Returns:
            List of EscalationRecords
        """
        if approval_request.decision_id not in self.escalations:
            self.escalations[approval_request.decision_id] = []
        return self.escalations[approval_request.decision_id]

    def record_escalation(
        self, approval_request: ApprovalRequest, escalation: EscalationRecord
    ) -> None:
        """Record an escalation.

        Args:
            approval_request: The approval request
            escalation: EscalationRecord to record
        """
        if approval_request.decision_id not in self.escalations:
            self.escalations[approval_request.decision_id] = []
        self.escalations[approval_request.decision_id].append(escalation)

    def has_active_deferral(self, approval_request: ApprovalRequest, approver_role: str) -> bool:
        """Check if approver has active (non-escalated) deferral.

        Args:
            approval_request: The approval request
            approver_role: Role to check

        Returns:
            True if has non-escalated deferral
        """
        deferrals = self.get_deferrals_for_request(approval_request)
        for d in deferrals:
            if d.approver_role == approver_role and not d.escalated:
                return True
        return False
