# Runbook 9: Handle Concurrent Approvals

**Duration**: 10-30 minutes (depending on escalation)

## Detecting Conflicts

```bash
spec-kit-agent status
# Shows: "Approval conflict detected: architect approved REJECT, 
# tech-lead approved APPROVE"
```

## Conflict Resolution Steps

1. **Check Approval Details**: `spec-kit-agent approval show <id>`
2. **Review Each Decision**: Understand why each approver chose their decision
3. **Identify Root Cause**:
   - Different interpretations of requirement?
   - Conflicting priorities?
   - Risk vs reward disagreement?
4. **Resolve**:
   - **Option A**: Follow higher authority (CTO > SRE > Architect > Tech-Lead)
   - **Option B**: Escalate to manager for consensus
   - **Option C**: Restart approval process with clarifications
   - **Option D**: Modify artifact to address both concerns

## Commands

```bash
# View conflicting decisions
spec-kit-agent approval show <approval-id> --conflicts

# Escalate to manager for tiebreaker
spec-kit-agent escalate <approval-id> --to <manager-id>

# Restart approval with clarifications
spec-kit-agent approval retry <approval-id> \
  --reason "Conflicting decisions; clarifying requirement"

# Accept higher authority decision
spec-kit-agent approval resolve <approval-id> --by-authority
```

## Prevention

- Clarify requirements before approval
- Document rationale in specs
- Create ADR for decisions
- Use partial approval to avoid simultaneous reviews

---

**Status**: Tested | **Last Updated**: 2026-01-14
