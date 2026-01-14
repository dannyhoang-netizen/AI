"""Approval routing and escalation subsystem.

Multi-approver workflows with sequential/parallel support, deferral tracking,
and automatic escalation to managers (no auto-bypass).
"""

from spec_kit_agent.approval.approver import ApprovalRouter, ApprovalManager
from spec_kit_agent.approval.deferral import DeferralManager, DeferralRecord, EscalationRecord

__all__ = [
    "ApprovalRouter",
    "ApprovalManager",
    "DeferralManager",
    "DeferralRecord",
    "EscalationRecord",
]
