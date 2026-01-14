"""Timeout escalation workflow for approval timeouts.

Implements reminder timeline (1h, 6h, 12h, 24h) with manager escalation.
No auto-approve: escalations go to manager for manual action.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass, field

from spec_kit_agent.utils import get_logger
from spec_kit_agent.models.decision import ApprovalRequest

logger = get_logger(__name__)


@dataclass
class EscalationReminder:
    """Record of an escalation reminder sent."""

    hours_pending: int
    reminder_type: str  # "soft" (notification) or "hard" (escalation)
    sent_at: datetime
    suppressed: bool = False
    suppression_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "hours_pending": self.hours_pending,
            "reminder_type": self.reminder_type,
            "sent_at": self.sent_at.isoformat(),
            "suppressed": self.suppressed,
            "suppression_reason": self.suppression_reason,
        }


@dataclass
class AlertSuppression:
    """Record of alert suppression (user can defer alerts up to 24h)."""

    suppressed_at: datetime
    suppression_duration_hours: int
    expires_at: datetime
    reason: Optional[str] = None

    def is_active(self) -> bool:
        """Check if suppression is still active."""
        return datetime.now() < self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "suppressed_at": self.suppressed_at.isoformat(),
            "suppression_duration_hours": self.suppression_duration_hours,
            "expires_at": self.expires_at.isoformat(),
            "reason": self.reason,
        }


class EscalationWorkflow:
    """Manages timeout escalation for approval requests.

    Tracks pending approvals, sends reminders at configured intervals (1h, 6h, 12h, 24h),
    escalates to manager on timeout, and respects alert suppression (max 24h).

    No auto-approve: Manager receives escalation and decides (approve, extend, escalate higher).
    """

    # Default reminder thresholds (hours)
    DEFAULT_REMINDER_THRESHOLDS = [1, 6, 12, 24]

    def __init__(
        self,
        reminder_thresholds: Optional[List[int]] = None,
        manager_escalation_callback: Optional[Callable] = None,
    ):
        """Initialize EscalationWorkflow.

        Args:
            reminder_thresholds: Hours at which to send reminders (default: [1, 6, 12, 24])
            manager_escalation_callback: Callback function when escalating to manager
                                        Called with (decision_id, approval_request, escalation_record)
        """
        self.reminder_thresholds = reminder_thresholds or self.DEFAULT_REMINDER_THRESHOLDS
        self.manager_escalation_callback = manager_escalation_callback

        # Track pending approvals by decision_id
        self.pending_approvals: Dict[str, Dict[str, Any]] = {}

        # Track reminders sent per decision
        self.reminders_sent: Dict[str, List[EscalationReminder]] = {}

        # Track alert suppressions per decision
        self.suppressions: Dict[str, List[AlertSuppression]] = {}

        logger.info(
            "EscalationWorkflow initialized",
            context={"reminder_thresholds": self.reminder_thresholds},
        )

    def track_approval(
        self, approval_request: ApprovalRequest, created_at: Optional[datetime] = None
    ) -> None:
        """Start tracking an approval request for escalation.

        Args:
            approval_request: The approval request to track
            created_at: When the approval was created (default: now)
        """
        decision_id = approval_request.decision_id
        self.pending_approvals[decision_id] = {
            "approval_request": approval_request,
            "created_at": created_at or datetime.now(),
            "reminders_sent": [],
            "escalated": False,
            "escalated_at": None,
        }
        self.reminders_sent[decision_id] = []
        self.suppressions[decision_id] = []

        logger.info(
            f"Tracking approval for escalation: {decision_id}",
            context={
                "approver_role": (
                    approval_request.approver_roles[0]
                    if approval_request.approver_roles
                    else "unknown"
                )
            },
        )

    def complete_approval(self, decision_id: str) -> None:
        """Mark an approval as complete (remove from tracking).

        Args:
            decision_id: ID of the approval decision
        """
        if decision_id in self.pending_approvals:
            del self.pending_approvals[decision_id]
            logger.info(f"Approval completed, stopped tracking: {decision_id}")

    def suppress_alerts(
        self, decision_id: str, duration_hours: int = 24, reason: Optional[str] = None
    ) -> None:
        """Suppress escalation alerts for a decision (max 24h).

        Args:
            decision_id: ID of the approval decision
            duration_hours: How long to suppress (max 24, default 24)
            reason: Optional reason for suppression
        """
        if duration_hours > 24:
            duration_hours = 24
            logger.warning(
                f"Alert suppression duration capped at 24h: {decision_id}",
                context={"requested": duration_hours},
            )

        if decision_id not in self.suppressions:
            self.suppressions[decision_id] = []

        suppression = AlertSuppression(
            suppressed_at=datetime.now(),
            suppression_duration_hours=duration_hours,
            expires_at=datetime.now() + timedelta(hours=duration_hours),
            reason=reason,
        )
        self.suppressions[decision_id].append(suppression)

        logger.info(
            f"Alerts suppressed for {duration_hours}h: {decision_id}",
            context={"reason": reason},
        )

    def _is_suppressed(self, decision_id: str) -> bool:
        """Check if alerts are currently suppressed for a decision."""
        if decision_id not in self.suppressions:
            return False
        for suppression in self.suppressions[decision_id]:
            if suppression.is_active():
                return True
        return False

    def check_reminders(self) -> Dict[str, List[EscalationReminder]]:
        """Check all tracked approvals and send due reminders.

        Returns:
            Dict mapping decision_id to list of reminders to send
        """
        reminders_due: Dict[str, List[EscalationReminder]] = {}

        for decision_id, approval_data in list(self.pending_approvals.items()):
            if approval_data["escalated"]:
                continue

            if self._is_suppressed(decision_id):
                logger.debug(f"Alerts suppressed, skipping reminders: {decision_id}")
                continue

            created_at = approval_data["created_at"]
            now = datetime.now()
            hours_pending = int((now - created_at).total_seconds() / 3600)

            # Find due reminders
            sent_hours = {r.hours_pending for r in self.reminders_sent[decision_id]}
            due_reminders = []

            for threshold in self.reminder_thresholds:
                if threshold <= hours_pending and threshold not in sent_hours:
                    reminder = EscalationReminder(
                        hours_pending=threshold,
                        reminder_type="soft" if threshold < 24 else "hard",
                        sent_at=now,
                    )
                    due_reminders.append(reminder)
                    self.reminders_sent[decision_id].append(reminder)

            if due_reminders:
                reminders_due[decision_id] = due_reminders
                logger.info(
                    f"Escalation reminders due: {decision_id}",
                    context={"count": len(due_reminders), "hours_pending": hours_pending},
                )

        return reminders_due

    async def escalate_to_manager(
        self, decision_id: str, approval_request: ApprovalRequest
    ) -> bool:
        """Escalate an approval to the manager (no auto-approve).

        Args:
            decision_id: ID of the approval decision
            approval_request: The approval request being escalated

        Returns:
            True if escalation was successful, False otherwise
        """
        if decision_id not in self.pending_approvals:
            logger.warning(f"Approval not tracked: {decision_id}")
            return False

        if self.pending_approvals[decision_id]["escalated"]:
            logger.debug(f"Already escalated: {decision_id}")
            return False

        now = datetime.now()
        approval_data = self.pending_approvals[decision_id]
        created_at = approval_data["created_at"]
        hours_pending = int((now - created_at).total_seconds() / 3600)

        # Mark as escalated
        self.pending_approvals[decision_id]["escalated"] = True
        self.pending_approvals[decision_id]["escalated_at"] = now

        # Determine escalation target
        original_approver = (
            approval_request.approver_roles[0] if approval_request.approver_roles else "unknown"
        )
        escalated_to = f"{original_approver}_manager"

        logger.info(
            f"Escalating to manager: {decision_id}",
            context={
                "from": original_approver,
                "to": escalated_to,
                "hours_pending": hours_pending,
            },
        )

        # Call escalation callback if provided
        if self.manager_escalation_callback:
            try:
                is_async = asyncio.iscoroutinefunction(self.manager_escalation_callback)
                if is_async:
                    await self.manager_escalation_callback(
                        decision_id, approval_request, escalated_to
                    )
                else:
                    self.manager_escalation_callback(decision_id, approval_request, escalated_to)
            except Exception as e:
                logger.error(
                    f"Manager escalation callback failed: {decision_id}",
                    context={"error": str(e)},
                )
                return False

        return True

    def get_escalation_status(self, decision_id: str) -> Optional[Dict[str, Any]]:
        """Get current escalation status for a decision.

        Args:
            decision_id: ID of the approval decision

        Returns:
            Status dict or None if not tracked
        """
        if decision_id not in self.pending_approvals:
            return None

        approval_data = self.pending_approvals[decision_id]
        created_at = approval_data["created_at"]
        now = datetime.now()
        hours_pending = int((now - created_at).total_seconds() / 3600)

        return {
            "decision_id": decision_id,
            "hours_pending": hours_pending,
            "created_at": created_at.isoformat(),
            "escalated": approval_data["escalated"],
            "escalated_at": (
                approval_data["escalated_at"].isoformat() if approval_data["escalated_at"] else None
            ),
            "reminders_sent": [r.to_dict() for r in self.reminders_sent[decision_id]],
            "suppressed": self._is_suppressed(decision_id),
            "suppression_expires_at": (
                self.suppressions[decision_id][-1].expires_at.isoformat()
                if self.suppressions[decision_id] and self._is_suppressed(decision_id)
                else None
            ),
        }

    def get_all_pending(self) -> Dict[str, Dict[str, Any]]:
        """Get all pending approvals and their escalation status.

        Returns:
            Dict mapping decision_id to status dict
        """
        return {
            decision_id: self.get_escalation_status(decision_id)
            for decision_id in self.pending_approvals.keys()
        }
