# Runbook 3: Rollback Spec (Pre-Deployment)

**Objective**: Safely revert spec changes before they reach production

**Triggers**: 
- Error discovered before deployment
- Within 7-day grace period
- Need to revert recent changes

**Duration**: 10-20 minutes

---

## Symptoms

```
We realized spec has critical error before deployment:
- Conflicting requirements discovered
- Impossible acceptance criteria
- Security vulnerability in design
- Better approach identified

Last deployment: 2026-01-10
Current date: 2026-01-14
Grace period remaining: 3 days ✅ (can rollback)
```

---

## Pre-Rollback Checklist

```bash
# 1. Verify grace period allows rollback
spec-kit-agent rollback my-feature --dry-run

# Output should show:
# Grace period: 4 days remaining ✅
# Rollback allowed: YES

# If shows "Grace period expired", see Runbook 4 (Production Rollback)
```

---

## Step-by-Step Rollback

### Step 1: Analyze Impact

```bash
# Preview what will be rolled back
spec-kit-agent rollback my-feature --dry-run

# Output:
# Rollback Target: my-feature v1.2.0 (2026-01-10)
# Current Version: my-feature v1.2.5 (2026-01-14)
#
# Changes to Revert:
#   [1] Added field: oauth2_scope_validation
#   [2] Modified constraint: "Latency <100ms" (was <200ms)
#   [3] Added requirement: "Support SAML"
#
# Affected Downstream:
#   - auth-service/plan.md
#   - web-frontend/plan.md
#
# Total impact: 2 specs affected
# Estimated time: 30 min
```

### Step 2: Notify Team

```bash
# Announce intention to rollback
# (Prevents others from making dependent changes)

# Message:
# "Rolling back my-feature to v1.2.0 due to [brief reason]"
# "ETA: 15 minutes"
# "Dependent specs: auth-service, web-frontend"
```

### Step 3: Request Rollback

```bash
spec-kit-agent rollback my-feature

# This initiates approval chain:
# [Pending] Architect approval required
# [Pending] Tech Lead approval required
```

### Step 4: Get Approvals

```bash
# Architect approves (immediate)
spec-kit-agent approve <decision-id>

# Tech Lead approves (within 1 hour)
spec-kit-agent approve <decision-id>

# Rollback executes automatically after all approvals
```

**Timeline**:
- Request: T+0
- Architect approval: T+2 min (usually immediate)
- Tech Lead approval: T+5 min (usually quick)
- Automatic execution: T+7 min
- Total time: ~10 minutes

### Step 5: Verify Rollback

```bash
# Check status
spec-kit-agent status my-feature

# Output should show:
# my-feature: Rolled back to v1.2.0 ✅
# Status: Rolled back
# Timestamp: 2026-01-14 14:30:00 UTC

# View the reverted spec
cat specs/my-feature/spec.md
# Should show v1.2.0 content
```

---

## Handle Failed Rollback

If rollback encounters errors:

```bash
# View error
spec-kit-agent rollback my-feature --status

# Common errors and fixes:

# Error: "Merge conflict in dependencies"
# Fix: See Runbook 10 (Merge Conflict)

# Error: "Permission denied on git"
# Fix: Check git permissions
sudo chown -R speckit:speckit .git

# Error: "Deployment lock active"
# Fix: Release lock first
spec-kit-agent deployment-lock release my-feature

# Retry rollback
spec-kit-agent rollback my-feature --retry
```

---

## Post-Rollback Actions

### Step 1: Update Dependent Specs

```bash
# Downstream specs (auth-service, web-frontend) are now orphaned
# They depend on the rolled-back version

# Option A: Revert downstream specs too
spec-kit-agent rollback auth-service
spec-kit-agent rollback web-frontend

# Option B: Re-plan from current state
spec-kit-agent propagate my-feature --after-rollback
# This shows what downstream needs to update
```

### Step 2: Create Incident Report

```bash
# Document what went wrong
spec-kit-agent adr create "Rollback decision: my-feature" \
  --context "Grace period rollback due to design flaw" \
  --reason "Impossible acceptance criteria discovered" \
  --alternatives "[Original approach], [Alternative approach]" \
  --consequences "Downstream specs rolled back; 3 days of work reverted"
```

### Step 3: Fix and Re-deploy

```bash
# Correct the spec
nano specs/my-feature/spec.md
# Fix the issue that caused rollback

# Regenerate plan and tasks
spec-kit-agent gen-plan my-feature
spec-kit-agent gen-tasks my-feature

# Validate
spec-kit-agent validate my-feature --deep

# Re-submit for approval (fresh decision)
spec-kit-agent approve-spec my-feature
```

---

## When Rollback is Denied

If grace period has expired:

```bash
spec-kit-agent rollback my-feature

# Error:
# Rollback rejected: Grace period expired (deployed 8 days ago)
# See Runbook 4 (Production Rollback) for emergency rollback
```

---

## Checklist: Pre-Deployment Rollback

- [ ] Grace period active (>0 days remaining)
- [ ] Issue documented (what went wrong)
- [ ] Impact analyzed (affected specs identified)
- [ ] Team notified (no conflicting work in progress)
- [ ] Approvals obtained (architect + tech-lead)
- [ ] Rollback executed successfully
- [ ] Dependent specs handled (reverted or re-planned)
- [ ] Incident documented (ADR created)
- [ ] Fix implemented (corrected spec prepared)
- [ ] Re-validation passed
- [ ] Re-approval obtained

---

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| "Grace period expired" | Deployed >7 days ago | Use Runbook 4 (Production Rollback) |
| "Merge conflict" | Simultaneous changes | Resolve conflicts manually |
| "Permission denied" | Git ownership issue | Fix permissions (see Failed Rollback) |
| "Approval timeout" | Approver not responding | Escalates after 24h to manager |

---

**Status**: Tested | **Last Updated**: 2026-01-14
