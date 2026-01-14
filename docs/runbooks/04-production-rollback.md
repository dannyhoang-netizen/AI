# Runbook 4: Rollback Spec (Production)

**Objective**: Emergency rollback of deployed spec with critical issues

**Triggers**: 
- Critical bug discovered in production
- Grace period expired (>7 days)
- Security vulnerability active
- Severe performance issue

**Duration**: 30 min - 2 hours (depends on approver response)

---

## WARNING: Production Rollback

This is an **EMERGENCY PROCEDURE**. Follow exactly to minimize outage.

---

## Symptoms

```
[12:00] Critical issue detected in deployed my-feature
[12:05] User reports: "OAuth2 validation broken"
[12:10] On-call SRE alerted

Current state:
- Deployed: 8 days ago (grace period expired)
- Issue: Security vulnerability in auth
- Users affected: All users on auth-protected endpoints
- Action: Emergency rollback required
```

---

## Pre-Rollback Checklist

```bash
✅ Severity confirmed (production issue, not false alarm)
✅ Root cause identified (spec design flaw, not code bug)
✅ Rollback is solution (vs. code patch)
✅ Team assembled (architect, SRE, tech-lead available)
✅ Notification chain activated (Slack, PagerDuty, etc.)
✅ Customer communication ready (if applicable)
```

---

## Step 1: Declare Production Rollback

```bash
# Initiates emergency approval chain
spec-kit-agent rollback my-feature --production \
  --reason "Critical security vulnerability in OAuth2 validation" \
  --severity critical

# This:
# - Bypasses grace period check (production override)
# - Routes to 3-role approval chain (architect → SRE → tech-lead)
# - Sends urgent Slack alerts to team
# - Blocks any new approvals for this feature
```

---

## Step 2: Architect Approval (Immediate)

```bash
# Architect confirms production rollback decision
spec-kit-agent approve <decision-id> \
  --role architect \
  --reason "OAuth2 spec has unfixable design flaw"

# Timestamp: T+2 min (usually immediate)
```

---

## Step 3: SRE Approval (Within 30 min)

```bash
# On-call SRE confirms impact and mitigation
spec-kit-agent approve <decision-id> \
  --role sre \
  --reason "Confirmed production impact; no workaround available"

# SRE also verifies:
# - CI/CD tests will pass (>95% threshold)
# - Git status is clean
# - No deployment locks active
# - Rollback won't cause cascading failures

# Timestamp: T+15 min (usually urgent response)
```

---

## Step 4: Tech-Lead Approval (Within 1 hour)

```bash
# Tech-lead confirms technical soundness
spec-kit-agent approve <decision-id> \
  --role tech-lead \
  --reason "Spec design fundamentally flawed; rollback justified"

# Timestamp: T+30 min (automatic if SRE approved)
# (Tech-lead approval can proceed in parallel with SRE)
```

---

## Step 5: Automatic Execution

Once all 3 approvals received:

```bash
# System automatically:
# [1] Runs CI/CD verification (must pass >95% tests)
# [2] Verifies clean git status
# [3] Creates backup commit (before rollback)
# [4] Executes git revert
# [5] Updates specifications
# [6] Commits: "rollback: my-feature (production emergency) [PHR-X]"
# [7] Sends success notification

# Timeline:
# T+0: Rollback initiated
# T+35 min: All 3 approvals obtained
# T+37 min: CI/CD verification completes
# T+38 min: Rollback executed
# T+40 min: Verification complete, users notified
```

---

## Step 6: Verify Successful Rollback

```bash
# Monitor deployment
spec-kit-agent status my-feature

# Should show:
# Status: Rolled back (production emergency)
# Previous version: my-feature v1.2.0
# Current version: my-feature (rolled back to v1.2.0)
# Deployment time: 2026-01-14 12:40:00 UTC

# Verify spec content
cat specs/my-feature/spec.md
# Should show safe, working version

# Check system metrics
# OAuth2 auth success rate: should return to normal
# User errors: should drop to zero
```

---

## Step 7: Incident Response

### Document Root Cause

```bash
# Create detailed incident report
spec-kit-agent adr create "Production rollback: my-feature" \
  --context "Critical OAuth2 vulnerability in spec design" \
  --root_cause "Spec constraint 'validate all oauth2_scopes' was impossible" \
  --impact "All auth-protected endpoints failing for 10 minutes" \
  --resolution "Rolled back spec to safe v1.2.0"
```

### Notify Stakeholders

```bash
# Message to team:
# "Production rollback of my-feature completed at 12:40 UTC"
# "Rolled back to v1.2.0 (deployed 8 days ago)"
# "Users should see immediate improvement"
# "Root cause: Spec design flaw in OAuth2 validation"
# "Post-incident review: [link to ADR]"
```

### Customer Communication

```bash
# If applicable, notify customers:
# "We've successfully resolved the authentication issue"
# "No action required on your end"
# "We'll follow up with root cause analysis"
```

---

## Step 8: Fix and Prevent Recurrence

```bash
# Correct the spec
nano specs/my-feature/spec.md
# Remove impossible OAuth2 requirement
# OR clarify what "validate all scopes" means

# Implement safeguards
# - Add architectural review requirement for auth specs
# - Add security review before OAuth2 specs
# - Create test that validates spec requirements are achievable

# Re-submit for approval
spec-kit-agent approve-spec my-feature --after-fix

# Add this to architectural guidelines
```

---

## Handle Approval Delays

If approvals delayed:

```bash
# At T+30 min (1st escalation):
@architect: Production rollback urgent - OAuth2 vulnerability active
# Escalates to architect's manager if no response

# At T+60 min (2nd escalation):
@cto: Production emergency - manual override required
# CTO can force approval if normal chain delayed

# At T+120 min (final escalation):
# Ops team authorized to execute rollback manually
sudo -u speckit spec-kit-agent rollback my-feature --force-execute
```

---

## Rollback Failed? Emergency Manual Recovery

If automated rollback fails:

```bash
# Manual recovery
cd /var/lib/speckit-agent

# View current commit
git log -1 --oneline

# Revert to previous version
git revert HEAD

# Force update
git push --force

# Verify
spec-kit-agent status my-feature
```

---

## Post-Incident Actions

```
[ ] Incident documented (ADR created)
[ ] Root cause identified (spec vs code issue)
[ ] Fix implemented (corrected spec)
[ ] Architecture review added (prevent similar issues)
[ ] Security review process updated
[ ] Post-incident meeting scheduled
[ ] Team trained on fix
[ ] Customers notified (if applicable)
[ ] Prevention measures implemented
```

---

## Escalation Matrix

| Time | Action | Who |
|------|--------|-----|
| T+0 | Declare emergency | SRE on-call |
| T+2 | Architect approval | Architect |
| T+15 | SRE approval | On-call SRE |
| T+30 | Tech-lead approval | Tech-lead |
| T+30 | Auto-escalate to CTO | (if architect delayed) |
| T+60 | CTO manual override | CTO authorized |
| T+120 | Manual recovery | Ops team |

---

**Status**: Tested | **Last Updated**: 2026-01-14
