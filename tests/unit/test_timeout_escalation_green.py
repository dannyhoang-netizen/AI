"""Tests for EscalationWorkflow (timeout escalation with reminders)."""

import pytest
import asyncio
from datetime import datetime, timedelta
from spec_kit_agent.workflows.timeout_escalation import (
    EscalationWorkflow,
    EscalationReminder,
    AlertSuppression,
)
from spec_kit_agent.models.decision import ApprovalRequest


class TestEscalationWorkflowInitialization:
    """Test EscalationWorkflow initialization."""

    def test_escalation_workflow_initializes_with_defaults(self):
        """EscalationWorkflow initializes with default reminder thresholds."""
        workflow = EscalationWorkflow()
        assert workflow.reminder_thresholds == [1, 6, 12, 24]
        assert workflow.pending_approvals == {}
        assert workflow.reminders_sent == {}
        assert workflow.suppressions == {}

    def test_escalation_workflow_accepts_custom_thresholds(self):
        """EscalationWorkflow accepts custom reminder thresholds."""
        thresholds = [2, 8, 16]
        workflow = EscalationWorkflow(reminder_thresholds=thresholds)
        assert workflow.reminder_thresholds == thresholds

    def test_escalation_workflow_accepts_callback(self):
        """EscalationWorkflow accepts manager escalation callback."""

        def callback(decision_id, approval_request, escalated_to):
            pass

        workflow = EscalationWorkflow(manager_escalation_callback=callback)
        assert workflow.manager_escalation_callback is callback


class TestApprovalTracking:
    """Test tracking approvals for escalation."""

    def test_track_approval_stores_request(self):
        """track_approval stores approval request."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-1",
            artifact_id="spec-1",
            approver_roles=["tech-lead"],
            approval_type="sequential",
        )

        workflow.track_approval(req)
        assert "test-1" in workflow.pending_approvals
        assert workflow.pending_approvals["test-1"]["approval_request"] == req

    def test_track_approval_with_custom_timestamp(self):
        """track_approval respects custom created_at timestamp."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-2",
            artifact_id="spec-2",
            approver_roles=["tech-lead"],
        )
        created_at = datetime.now() - timedelta(hours=5)

        workflow.track_approval(req, created_at=created_at)
        assert workflow.pending_approvals["test-2"]["created_at"] == created_at

    def test_complete_approval_removes_from_tracking(self):
        """complete_approval removes approval from tracking."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-3",
            artifact_id="spec-3",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)
        assert "test-3" in workflow.pending_approvals

        workflow.complete_approval("test-3")
        assert "test-3" not in workflow.pending_approvals


class TestReminderGeneration:
    """Test escalation reminder generation."""

    def test_check_reminders_sends_at_1h(self):
        """check_reminders sends reminder at 1 hour threshold."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-4",
            artifact_id="spec-4",
            approver_roles=["tech-lead"],
        )
        created_at = datetime.now() - timedelta(hours=1, minutes=5)

        workflow.track_approval(req, created_at=created_at)
        reminders = workflow.check_reminders()

        assert "test-4" in reminders
        assert len(reminders["test-4"]) == 1
        assert reminders["test-4"][0].hours_pending == 1

    def test_check_reminders_multiple_thresholds(self):
        """check_reminders sends reminders at all due thresholds."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-5",
            artifact_id="spec-5",
            approver_roles=["tech-lead"],
        )
        created_at = datetime.now() - timedelta(hours=13)

        workflow.track_approval(req, created_at=created_at)
        reminders = workflow.check_reminders()

        assert "test-5" in reminders
        assert len(reminders["test-5"]) >= 3  # 1h, 6h, 12h
        hours_sent = [r.hours_pending for r in reminders["test-5"]]
        assert 1 in hours_sent
        assert 6 in hours_sent
        assert 12 in hours_sent

    def test_check_reminders_not_duplicated(self):
        """check_reminders does not send same reminder twice."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-6",
            artifact_id="spec-6",
            approver_roles=["tech-lead"],
        )
        created_at = datetime.now() - timedelta(hours=2)

        workflow.track_approval(req, created_at=created_at)
        workflow.check_reminders()
        reminders_second = workflow.check_reminders()

        assert "test-6" not in reminders_second


class TestAlertSuppression:
    """Test alert suppression functionality."""

    def test_suppress_alerts_stores_suppression(self):
        """suppress_alerts stores suppression record."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-7",
            artifact_id="spec-7",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)

        workflow.suppress_alerts("test-7", duration_hours=12, reason="On PTO")
        assert "test-7" in workflow.suppressions
        assert len(workflow.suppressions["test-7"]) == 1
        assert workflow.suppressions["test-7"][0].suppression_duration_hours == 12

    def test_suppress_alerts_caps_at_24h(self):
        """suppress_alerts caps duration at 24 hours."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-8",
            artifact_id="spec-8",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)

        workflow.suppress_alerts("test-8", duration_hours=48)
        assert workflow.suppressions["test-8"][0].suppression_duration_hours == 24

    def test_suppressed_alerts_blocks_reminders(self):
        """Suppressed alerts prevent reminders from being sent."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-9",
            artifact_id="spec-9",
            approver_roles=["tech-lead"],
        )
        created_at = datetime.now() - timedelta(hours=2)

        workflow.track_approval(req, created_at=created_at)
        workflow.suppress_alerts("test-9", duration_hours=24)

        reminders = workflow.check_reminders()
        assert "test-9" not in reminders


class TestManagerEscalation:
    """Test manager escalation."""

    @pytest.mark.asyncio
    async def test_escalate_to_manager_marks_escalated(self):
        """escalate_to_manager marks approval as escalated."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-10",
            artifact_id="spec-10",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)

        success = await workflow.escalate_to_manager("test-10", req)
        assert success
        assert workflow.pending_approvals["test-10"]["escalated"]
        assert workflow.pending_approvals["test-10"]["escalated_at"] is not None

    @pytest.mark.asyncio
    async def test_escalate_to_manager_calls_callback(self):
        """escalate_to_manager calls manager callback."""
        callback_called = []

        def callback(decision_id, approval_request, escalated_to):
            callback_called.append((decision_id, escalated_to))

        workflow = EscalationWorkflow(manager_escalation_callback=callback)
        req = ApprovalRequest(
            decision_id="test-11",
            artifact_id="spec-11",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)

        await workflow.escalate_to_manager("test-11", req)
        assert len(callback_called) == 1
        assert callback_called[0][0] == "test-11"
        assert "manager" in callback_called[0][1]

    @pytest.mark.asyncio
    async def test_escalate_to_manager_async_callback(self):
        """escalate_to_manager supports async callbacks."""
        callback_called = []

        async def async_callback(decision_id, approval_request, escalated_to):
            callback_called.append((decision_id, escalated_to))
            await asyncio.sleep(0.01)

        workflow = EscalationWorkflow(manager_escalation_callback=async_callback)
        req = ApprovalRequest(
            decision_id="test-12",
            artifact_id="spec-12",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)

        await workflow.escalate_to_manager("test-12", req)
        assert len(callback_called) == 1


class TestEscalationStatus:
    """Test escalation status queries."""

    def test_get_escalation_status_returns_dict(self):
        """get_escalation_status returns status dict."""
        workflow = EscalationWorkflow()
        req = ApprovalRequest(
            decision_id="test-13",
            artifact_id="spec-13",
            approver_roles=["tech-lead"],
        )
        workflow.track_approval(req)

        status = workflow.get_escalation_status("test-13")
        assert status is not None
        assert status["decision_id"] == "test-13"
        assert status["escalated"] is False
        assert status["hours_pending"] >= 0

    def test_get_escalation_status_none_for_untracked(self):
        """get_escalation_status returns None for untracked approval."""
        workflow = EscalationWorkflow()
        status = workflow.get_escalation_status("nonexistent")
        assert status is None

    def test_get_all_pending_returns_all_tracked(self):
        """get_all_pending returns all tracked approvals."""
        workflow = EscalationWorkflow()
        req1 = ApprovalRequest(
            decision_id="test-14",
            artifact_id="spec-14",
            approver_roles=["tech-lead"],
        )
        req2 = ApprovalRequest(
            decision_id="test-15",
            artifact_id="spec-15",
            approver_roles=["architect"],
        )

        workflow.track_approval(req1)
        workflow.track_approval(req2)

        all_pending = workflow.get_all_pending()
        assert len(all_pending) == 2
        assert "test-14" in all_pending
        assert "test-15" in all_pending


class TestAlertSuppressionRecord:
    """Test AlertSuppression data class."""

    def test_alert_suppression_is_active_when_not_expired(self):
        """AlertSuppression.is_active() returns True before expiry."""
        suppression = AlertSuppression(
            suppressed_at=datetime.now(),
            suppression_duration_hours=24,
            expires_at=datetime.now() + timedelta(hours=12),
        )
        assert suppression.is_active()

    def test_alert_suppression_is_inactive_when_expired(self):
        """AlertSuppression.is_active() returns False after expiry."""
        suppression = AlertSuppression(
            suppressed_at=datetime.now() - timedelta(hours=25),
            suppression_duration_hours=24,
            expires_at=datetime.now() - timedelta(hours=1),
        )
        assert not suppression.is_active()


class TestEscalationReminder:
    """Test EscalationReminder data class."""

    def test_escalation_reminder_serializes_to_dict(self):
        """EscalationReminder.to_dict() serializes correctly."""
        reminder = EscalationReminder(
            hours_pending=6,
            reminder_type="soft",
            sent_at=datetime.now(),
        )
        reminder_dict = reminder.to_dict()
        assert reminder_dict["hours_pending"] == 6
        assert reminder_dict["reminder_type"] == "soft"
        assert "sent_at" in reminder_dict
