"""Interactive approval prompts and user interface for terminal-based interaction.

This module provides user-friendly approval UI with:
- Structured decision display
- Multi-option approval (approve/reject/defer/request details)
- Partial approval support (checkbox-style step selection)
- Timeout warnings
- Conflict visualization
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Tuple

from spec_kit_agent.utils import get_logger

logger = get_logger("approval_prompts")


class ApprovalOption(Enum):
    """Available approval actions."""

    APPROVE = "approve"
    REJECT = "reject"
    DEFER = "defer"
    REQUEST_DETAILS = "request_details"


@dataclass
class StepApproval:
    """Individual step approval within a multi-step decision."""

    step_id: str
    step_name: str
    status: str  # "pending", "approved", "deferred"
    can_defer: bool = True


@dataclass
class ApprovalContext:
    """Context information for approval decision."""

    decision_id: str
    artifact_id: str
    artifact_type: str  # "spec", "plan", "task"
    affected_steps: List[str]
    impact_summary: str
    approver_role: str
    required_approver_roles: List[str]
    current_approver_index: int
    time_pending_hours: float
    is_partial_approval: bool = False
    steps: Optional[List[StepApproval]] = None
    conflict_with_approver: Optional[str] = None


@dataclass
class ApprovalResponse:
    """User's response to approval prompt."""

    decision_id: str
    action: ApprovalOption
    rationale: Optional[str] = None
    defer_reason: Optional[str] = None
    defer_days: int = 1
    timestamp: datetime = None
    approver_id: str = None
    step_approvals: Optional[Dict[str, bool]] = None  # For partial approval

    def __post_init__(self):
        """Initialize timestamp if not provided."""
        if self.timestamp is None:
            self.timestamp = datetime.now()


class ApprovalPrompt:
    """Interactive approval prompt handler."""

    # Color codes for terminal output
    COLORS = {
        "reset": "\033[0m",
        "bold": "\033[1m",
        "dim": "\033[2m",
        "red": "\033[91m",
        "green": "\033[92m",
        "yellow": "\033[93m",
        "blue": "\033[94m",
        "cyan": "\033[96m",
    }

    # Timeout warning thresholds
    TIMEOUT_THRESHOLDS = {
        "warning": 12,  # hours
        "escalation": 24,  # hours
        "critical": 48,  # hours
    }

    def __init__(self, interactive: bool = True, colors_enabled: bool = True):
        """Initialize approval prompt.

        Args:
            interactive: If False, return mock responses for testing
            colors_enabled: If False, disable colored output
        """
        self.interactive = interactive
        self.colors_enabled = colors_enabled

    def display_approval_prompt(self, context: ApprovalContext) -> ApprovalResponse:
        """Display approval prompt and collect user input.

        Args:
            context: Approval context with decision details

        Returns:
            ApprovalResponse with user's decision
        """
        logger.info(f"Displaying approval prompt for {context.decision_id}")

        # Display header
        self._display_header(context)

        # Display decision details
        self._display_decision_details(context)

        # Display timeout warning if applicable
        if context.time_pending_hours > self.TIMEOUT_THRESHOLDS["warning"]:
            self._display_timeout_warning(context.time_pending_hours)

        # Display conflict warning if applicable
        if context.conflict_with_approver:
            self._display_conflict_warning(context.conflict_with_approver)

        # Display steps (if partial approval)
        if context.is_partial_approval and context.steps:
            self._display_partial_approval_ui(context.steps)

        # Get user input
        return self._get_user_input(context)

    def _display_header(self, context: ApprovalContext) -> None:
        """Display prompt header with decision ID and artifact info."""
        print()
        print(self._colorize("═" * 80, "bold"))
        print(self._colorize(f"  APPROVAL REQUEST: {context.decision_id}", "bold"))
        print(
            self._colorize(f"  Artifact: {context.artifact_type} / {context.artifact_id}", "cyan")
        )
        print(
            self._colorize(
                f"  Approver Role: {context.approver_role} "
                f"({context.current_approver_index + 1}/{len(context.required_approver_roles)})",
                "cyan",
            )
        )
        print(self._colorize("═" * 80, "bold"))

    def _display_decision_details(self, context: ApprovalContext) -> None:
        """Display decision details and impact summary."""
        print()
        print(self._colorize("DECISION DETAILS:", "bold"))
        print(f"  Decision ID:    {context.decision_id}")
        print(f"  Artifact Type:  {context.artifact_type}")
        print(f"  Artifact ID:    {context.artifact_id}")
        print()

        print(self._colorize("AFFECTED STEPS:", "bold"))
        for i, step in enumerate(context.affected_steps, 1):
            print(f"  {i}. {step}")
        print()

        print(self._colorize("IMPACT SUMMARY:", "bold"))
        # Wrap impact summary to 80 chars
        for line in self._wrap_text(context.impact_summary, 78):
            print(f"  {line}")
        print()

        print(self._colorize("APPROVAL CHAIN:", "bold"))
        for i, role in enumerate(context.required_approver_roles, 1):
            marker = "→" if i == context.current_approver_index + 1 else " "
            status = (
                self._colorize("(CURRENT)", "yellow")
                if i == context.current_approver_index + 1
                else ""
            )
            print(f"  {marker} {i}. {role} {status}")
        print()

    def _display_timeout_warning(self, hours_pending: float) -> None:
        """Display warning if approval has been pending too long."""
        if hours_pending >= self.TIMEOUT_THRESHOLDS["critical"]:
            level = self._colorize("CRITICAL", "red")
            msg = f"This approval has been pending for {hours_pending:.1f} hours!"
        elif hours_pending >= self.TIMEOUT_THRESHOLDS["escalation"]:
            level = self._colorize("ESCALATION", "red")
            msg = f"Pending {hours_pending:.1f}h; will escalate to manager if not approved soon"
        else:
            level = self._colorize("WARNING", "yellow")
            msg = f"Pending {hours_pending:.1f}h; escalation coming at 24h"

        print(self._colorize("⚠ TIMEOUT STATUS", "yellow"))
        print(f"  {level}: {msg}")
        print()

    def _display_conflict_warning(self, conflicting_approver: str) -> None:
        """Display warning about conflicting concurrent approvals."""
        print(self._colorize("⚠ CONCURRENT APPROVAL CONFLICT", "red"))
        print(f"  Another approver ({conflicting_approver}) submitted decision simultaneously!")
        print("  System detected conflict via version mismatch.")
        print("  This will be escalated to manager for resolution.")
        print()

    def _display_partial_approval_ui(self, steps: List[StepApproval]) -> None:
        """Display checkbox-style UI for partial approval."""
        print(self._colorize("APPROVAL STEPS (Select each):", "bold"))
        for i, step in enumerate(steps, 1):
            status_indicator = "✓" if step.status == "approved" else "○"
            status_color = "green" if step.status == "approved" else "dim"
            defer_note = " (can defer)" if step.can_defer else " (required)"

            print(
                f"  {i}. [{status_indicator}] {step.step_name} "
                f"{self._colorize(defer_note, status_color)}"
            )
        print()

    def _get_user_input(self, context: ApprovalContext) -> ApprovalResponse:
        """Get user input for approval decision.

        Returns:
            ApprovalResponse with user's choice
        """
        if not self.interactive:
            logger.debug(
                f"Interactive mode disabled; returning mock approval for {context.decision_id}"
            )
            return self._get_mock_response(context)

        print(self._colorize("OPTIONS:", "bold"))
        print("  a) Approve")
        print("  r) Reject")
        print("  d) Defer")
        print("  ?) Request details")
        print()

        choice = input(self._colorize("Your decision (a/r/d/?)? ", "cyan")).strip().lower()

        if choice == "a":
            return self._handle_approve(context)
        elif choice == "r":
            return self._handle_reject(context)
        elif choice == "d":
            return self._handle_defer(context)
        elif choice == "?":
            return self._handle_request_details(context)
        else:
            print(self._colorize("Invalid choice. Please try again.", "red"))
            return self._get_user_input(context)

    def _handle_approve(self, context: ApprovalContext) -> ApprovalResponse:
        """Handle approve action."""
        rationale = input(
            self._colorize("Approval rationale (optional, press Enter to skip): ", "cyan")
        ).strip()

        if context.is_partial_approval and context.steps:
            # Get per-step approvals
            step_approvals = self._get_partial_step_approvals(context.steps)
        else:
            step_approvals = None

        return ApprovalResponse(
            decision_id=context.decision_id,
            action=ApprovalOption.APPROVE,
            rationale=rationale if rationale else None,
            step_approvals=step_approvals,
        )

    def _handle_reject(self, context: ApprovalContext) -> ApprovalResponse:
        """Handle reject action."""
        reason = input(self._colorize("Rejection reason (required): ", "cyan")).strip()

        if not reason:
            print(self._colorize("Rejection reason is required.", "red"))
            return self._handle_reject(context)

        return ApprovalResponse(
            decision_id=context.decision_id,
            action=ApprovalOption.REJECT,
            rationale=reason,
        )

    def _handle_defer(self, context: ApprovalContext) -> ApprovalResponse:
        """Handle defer action."""
        reason = input(self._colorize("Deferral reason (required): ", "cyan")).strip()

        if not reason:
            print(self._colorize("Deferral reason is required.", "red"))
            return self._handle_defer(context)

        days_str = input(
            self._colorize(f"Auto-escalate after how many days? (default: 1): ", "cyan")
        ).strip()

        defer_days = 1
        if days_str:
            try:
                defer_days = int(days_str)
            except ValueError:
                defer_days = 1

        return ApprovalResponse(
            decision_id=context.decision_id,
            action=ApprovalOption.DEFER,
            defer_reason=reason,
            defer_days=defer_days,
        )

    def _handle_request_details(self, context: ApprovalContext) -> ApprovalResponse:
        """Handle request details action."""
        details_needed = input(self._colorize("What details do you need? ", "cyan")).strip()

        return ApprovalResponse(
            decision_id=context.decision_id,
            action=ApprovalOption.REQUEST_DETAILS,
            rationale=details_needed if details_needed else None,
        )

    def _get_partial_step_approvals(self, steps: List[StepApproval]) -> Dict[str, bool]:
        """Get per-step approval choices.

        Returns:
            Dict mapping step_id to approval (True=approve, False=defer)
        """
        print(self._colorize("Approve each step (y/n for each):", "bold"))
        step_approvals = {}

        for step in steps:
            if step.status == "approved":
                # Already approved, skip
                step_approvals[step.step_id] = True
                continue

            while True:
                choice = (
                    input(self._colorize(f"  {step.step_name}? (y/n): ", "cyan")).strip().lower()
                )
                if choice in ["y", "n"]:
                    step_approvals[step.step_id] = choice == "y"
                    break
                else:
                    print(self._colorize("  Please enter y or n", "red"))

        return step_approvals

    def _get_mock_response(self, context: ApprovalContext) -> ApprovalResponse:
        """Return mock response for non-interactive mode."""
        return ApprovalResponse(
            decision_id=context.decision_id,
            action=ApprovalOption.APPROVE,
            rationale="Auto-approved in test mode",
        )

    def _wrap_text(self, text: str, width: int) -> List[str]:
        """Wrap text to specified width."""
        words = text.split()
        lines = []
        current_line = []

        for word in words:
            if len(" ".join(current_line + [word])) <= width:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(" ".join(current_line))
                current_line = [word]

        if current_line:
            lines.append(" ".join(current_line))

        return lines

    def _colorize(self, text: str, color: str = "reset") -> str:
        """Apply color to text if enabled."""
        if not self.colors_enabled:
            return text
        return f"{self.COLORS.get(color, '')}{text}{self.COLORS['reset']}"

    def display_approval_recorded(self, response: ApprovalResponse) -> None:
        """Display confirmation after approval recorded."""
        print()
        print(self._colorize("✓ APPROVAL RECORDED", "green"))
        print(f"  Action: {response.action.value}")
        print(f"  Decision ID: {response.decision_id}")
        if response.rationale:
            print(f"  Rationale: {response.rationale[:50]}...")
        print()

    def display_conflict_resolution(self, conflicting_decisions: List[Dict]) -> None:
        """Display conflict between concurrent approvals."""
        print()
        print(self._colorize("CONCURRENT APPROVAL CONFLICT DETECTED", "red"))
        print()

        for i, decision in enumerate(conflicting_decisions, 1):
            print(
                self._colorize(
                    f"Approval #{i}: {decision['approver']} - {decision['action']}",
                    "yellow",
                )
            )
            print(f"  At: {decision['timestamp']}")
            if decision.get("rationale"):
                print(f"  Reason: {decision['rationale'][:50]}...")
            print()

        print("This requires manager escalation for resolution.")
        print()


def get_approval_prompt(interactive: bool = True, colors_enabled: bool = True) -> ApprovalPrompt:
    """Factory function to create approval prompt instance.

    Args:
        interactive: Enable interactive mode
        colors_enabled: Enable colored output

    Returns:
        ApprovalPrompt instance
    """
    return ApprovalPrompt(interactive=interactive, colors_enabled=colors_enabled)
