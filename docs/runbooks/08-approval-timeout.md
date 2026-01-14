# Runbook 8: Escalate Approval Timeout

**Duration**: 1-2 hours (spans multiple business units)

## Automatic Escalation Timeline

- **T+0h**: Approval requested
- **T+1h**: Reminder 1 sent
- **T+6h**: Reminder 2 sent (escalate to tech-lead if approver is architect)
- **T+12h**: Reminder 3 sent
- **T+24h**: AUTO-ESCALATE to approver's manager
- **T+48h**: Escalate to manager's manager (CTO)

## Manual Escalation

```bash
# Check pending approvals
spec-kit-agent status

# View approval details
spec-kit-agent approval show <approval-id>

# Manually escalate (if not auto-escalating)
spec-kit-agent escalate <approval-id> --to <manager-id>

# Extend deadline
spec-kit-agent extend-deadline <approval-id> --days 1 --reason "Approver OOO"

# Force continuation (CTO only)
spec-kit-agent approval force-continue <approval-id>
```

## Manager Decisions

When escalated to manager:
- **Approve**: Confirm original decision on behalf of approver
- **Reassign**: Route to different approver
- **Extend**: Give approver more time (optional)
- **Override**: Make final decision (CTO authority)

---

**Status**: Tested | **Last Updated**: 2026-01-14
