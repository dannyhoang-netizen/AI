# SpecKit Agent User Guide

**Version**: 1.0.0-draft  
**Last Updated**: 2026-01-14

This guide covers typical workflows and how to use SpecKit Agent for specification management, validation, and approval workflows.

---

## Table of Contents

1. [Getting Started](#getting-started)
2. [Spec Generation Workflow](#spec-generation-workflow)
3. [Validation Workflow](#validation-workflow)
4. [Change Propagation Workflow](#change-propagation-workflow)
5. [Approval Workflows](#approval-workflows)
6. [Rollback Workflows](#rollback-workflows)
7. [Troubleshooting](#troubleshooting)

---

## Getting Started

### Initialize Your Project

```bash
spec-kit-agent init
```

This command:
- Creates `config.yaml` with default settings
- Initializes `.git` repository
- Creates directory structure (`specs/`, `history/`)
- Generates example artifacts

### Check Status

```bash
spec-kit-agent status
```

Shows:
- Total specs count
- Validation status (passed/failed/bypassed)
- Pending approvals
- Recent changes

---

## Spec Generation Workflow

### Step 1: Generate Spec from Natural Language

```bash
spec-kit-agent gen-spec "Authentication system for microservices"
```

System will:
1. **Parse input**: Detect format (unstructured, numbered, template)
2. **Generate sections**: Create title, summary, acceptance criteria, constraints, dependencies
3. **Show draft**: Display generated spec for review
4. **Create PHR**: Document the generation decision

### Step 2: Review Draft

The system shows:

```
Generated Spec Draft
====================

Title: Microservices Authentication System
Summary: [Generated summary text]
Acceptance Criteria:
  1. [Generated criterion 1]
  2. [Generated criterion 2]
  ...

Open Questions:
  - [Question 1]
  - [Question 2]
```

### Step 3: Approve or Revise

**Approve the spec**:
```bash
spec-kit-agent approve-spec auth-system
```

**Request completion** (if partial):
```bash
spec-kit-agent request-completion auth-system --section "constraints"
```

**Revise the spec**:
```bash
spec-kit-agent gen-spec "Same requirements but with..." --feature auth-system --mode revise
```

### Output

- **Spec file**: `specs/auth-system/spec.md`
- **PHR file**: `history/prompts/auth-system/001-auth-system-spec.spec.prompt.md`
- **Git commit**: `spec: initial auth-system [PHR-001]`

---

## Validation Workflow

### Objective

Verify that spec, plan, tasks, code, and tests are consistent and complete.

### Quick Validation

```bash
spec-kit-agent validate auth-system
```

This runs **shallow validation** (5 seconds):
- ✅ Spec structure valid (has title, summary, acceptance criteria)
- ✅ Plan structure valid (has tasks, dependencies)
- ✅ Task references valid (code files exist, tests referenced)
- ✅ No circular dependencies

**Output**:
```
Validation Results: auth-system
===============================
Shallow Validation: PASSED (3.2s)

✅ Spec structure: valid
✅ Plan structure: valid
✅ Task references: valid
✅ No circular dependencies

Bypass Count: 0/3 (no exceptions)
```

### Deep Validation

For comprehensive checks including AST analysis and coverage:

```bash
spec-kit-agent validate auth-system --deep
```

This runs **deep validation** (30 seconds):
- ✅ AST analysis (code matches spec requirements)
- ✅ Test coverage (tests cover acceptance criteria)
- ✅ Business logic validation
- ✅ Security checks

**Output**:
```
Validation Results: auth-system
===============================
Deep Validation: PASSED (27.4s)

✅ AST analysis: 95% requirement coverage
✅ Test coverage: 92% of acceptance criteria covered
✅ Business logic: consistent
✅ Security: no exposed credentials detected

Bypass Count: 1/3 (1 exception: deployment lock during grace period)
```

### Fix Issues Automatically

If validation fails, attempt auto-fix:

```bash
spec-kit-agent validate auth-system --fix
```

This will:
- Regenerate missing plans
- Add missing task references
- Update inconsistent acceptance criteria
- Create new tests for uncovered criteria

### Bypass Mechanism

If you want to acknowledge but ignore validation issues:

```bash
spec-kit-agent validate auth-system --bypass "deployment lock intentionally active"
```

**Important**: Only 3 bypasses per artifact per release. The 4th bypass requires CTO approval.

---

## Change Propagation Workflow

### Objective

When you modify a spec, automatically detect impact on downstream artifacts (plans, tasks, code) and propose updates.

### Step 1: Edit Spec

```bash
# Edit specs/auth-system/spec.md
# Add new acceptance criterion, change constraint, etc.

# Git will detect the change
```

### Step 2: Analyze Impact

```bash
spec-kit-agent propagate auth-system
```

System will:
1. **Detect changes**: What specifically changed in the spec
2. **Build dependency graph**: Find all affected specs/plans/tasks
3. **Impact analysis**: Categorize as low/medium/high
4. **Propose sequence**: Order of updates to maintain consistency

**Output**:
```
Change Propagation Analysis: auth-system
=========================================

Changed in spec:
  - Added acceptance criterion: "OAuth2 scope validation"
  - Modified constraint: "Latency <100ms" (was <200ms)

Affected artifacts:
  - auth-service/plan.md (HIGH impact)
  - web-frontend/plan.md (MEDIUM impact)
  - mobile-app/tasks.md (LOW impact)

Total: 3 specs affected
Estimated effort: 2-3 hours

Propagation sequence:
  [1] auth-service: Update plan (30 min)
  [2] web-frontend: Update plan (20 min)
  [3] mobile-app: Update tasks (15 min)
  [4] Validate consistency (10 min)
```

### Step 3: Review Impact Summary

High-impact changes (affecting >5 specs) require explicit confirmation:

```bash
Propagation affects 7 specs. Continue? (yes/no)
yes
```

### Step 4: Approve Propagation

```bash
spec-kit-agent approve-propagation auth-system
```

This routes to **Tech Lead** for approval (sequential: architect → tech-lead).

### Step 5: Partial Approval

You can approve some steps and defer others:

```bash
spec-kit-agent approve-propagation auth-system --partial
```

System shows:
```
Propagation Steps
=================

[ ] Step 1: Update auth-service plan (30 min)
[ ] Step 2: Update web-frontend plan (20 min)
[ ] Step 3: Update mobile-app tasks (15 min)
[ ] Step 4: Validate consistency (10 min)

Select defer for: [2]
Selected: Step 1, 3, 4 approved; Step 2 deferred

Reason for deferral: "Waiting for web-frontend team input"
Auto-expire in: 24 hours (default)
```

System will:
- Approve and apply steps 1, 3, 4 immediately
- Defer step 2 (re-prompt after 24h or on demand)
- Create PHR documenting the partial approval

---

## Approval Workflows

### Workflow 1: Approve Spec Generation

**Triggered when**: `spec-kit-agent gen-spec` completed

**Approver**: Architect

**Decision options**:
- ✅ **Approve**: Accept spec draft
- ❌ **Reject**: Return for revision with feedback
- ⏸️ **Defer**: Postpone decision for later (auto-expire 24h)

**Example**:
```bash
spec-kit-agent approve <decision-id>
# or
spec-kit-agent reject <decision-id> --reason "Need clarification on OAuth2 scope requirements"
# or
spec-kit-agent defer <decision-id> --days 2 --reason "Waiting for product team input"
```

### Workflow 2: Approve Propagation

**Triggered when**: `spec-kit-agent propagate` analysis completed

**Approver**: Tech Lead (after architect review)

**Decision options**:
- ✅ **Approve all**: Accept all propagation steps
- ⏸️ **Approve partial**: Approve some steps, defer others
- ❌ **Reject**: Return for revision

**Example (Partial Approval)**:
```bash
spec-kit-agent approve-propagation auth-system --partial

# System shows interactive checklist:
# [✓] Approve step 1 (auth-service plan update)
# [✓] Approve step 3 (mobile-app tasks update)
# [✗] Defer step 2 (web-frontend plan update)
# [✓] Approve step 4 (consistency validation)
```

### Workflow 3: Approve Rollback

**Triggered when**: `spec-kit-agent rollback` requested

**Approver**: 
- Pre-deployment: Architect + Tech Lead (2 sequential approvals)
- Production: Architect → On-Call SRE → Tech Lead (3 sequential)

**Decision options**:
- ✅ **Approve**: Confirm rollback to previous version
- ❌ **Reject**: Prevent rollback with reason

**Example**:
```bash
spec-kit-agent rollback auth-system --dry-run
# Review what will be rolled back

spec-kit-agent rollback auth-system
# Initiates approval chain

# Architect approval:
spec-kit-agent approve <decision-id>

# Tech Lead approval (sequential):
spec-kit-agent approve <decision-id>

# Rollback executed after all approvals
```

---

## Rollback Workflows

### Pre-Deployment Rollback

Use when:
- Spec error detected before deployment
- Within 7-day grace period
- Need to revert recent changes

**Process**:

```bash
# 1. Preview rollback
spec-kit-agent rollback auth-system --dry-run

# Shows:
# Rollback target: auth-system v1.2.0 (2026-01-10)
# Current version: auth-system v1.2.5 (2026-01-14)
# Changes to revert:
#   - Added field: oauth2_scope_validation
#   - Modified constraint: latency requirement
# Affected downstream: 3 specs
# Grace period: 5 days remaining

# 2. Request rollback
spec-kit-agent rollback auth-system

# 3. Approvals required:
#    - Architect (immediate)
#    - Tech Lead (within 1 hour)

# 4. Automatic execution after approvals
```

**Timing**: 5-15 minutes (depends on approver response)

### Production Rollback

Use when:
- Critical issue discovered post-deployment
- Emergency action required
- Grace period expired (>7 days)

**Process**:

```bash
# 1. Initiate production rollback with reason
spec-kit-agent rollback auth-system --production --reason "Critical OAuth2 vulnerability discovered"

# 2. Approvals required (sequential):
#    - Architect (immediate)
#    - On-Call SRE (within 30 min)
#    - Tech Lead (within 1 hour)

# 3. CI/CD verification runs:
#    - >95% test pass rate required
#    - Linting passes
#    - Security scan passes

# 4. Automatic rollback + deployment after all approvals
```

**Timing**: 30 min to 2 hours (depends on approvers)

**Escalation**:
- If architect doesn't respond within 30 min → escalate to CTO
- If SRE doesn't respond within 1 hour → escalate to architect
- If tech-lead doesn't respond within 2 hours → auto-escalate

**Safeguards**:
- ✅ Deployment lock check (enforced if set)
- ✅ Grace period validation (7 days)
- ✅ Sequential approval enforcement (no skipping)
- ✅ CI/CD verification (mandatory)

---

## Troubleshooting

### Issue: Validation Fails with "Circular Dependency Detected"

**Cause**: Spec A depends on Spec B, but Spec B also depends on Spec A.

**Resolution**:
1. Review which specs are involved
2. Choose one of these options:
   - **Split**: Create intermediate spec to break cycle
   - **Consolidate**: Merge related specs
   - **Remove reference**: Eliminate one dependency
   - **Document**: Create ADR explaining intentional cycle

**Command**:
```bash
spec-kit-agent adr create "Intentional cycle in auth specs" \
  --reason "Mutual dependency justified by [explanation]"
```

### Issue: Approval Timeout - No Response After 24 Hours

**Cause**: Approver didn't respond within configured timeout.

**What happens automatically**:
1. Reminder sent at 1h, 6h, 12h, 24h
2. At 24h timeout: Escalate to approver's manager
3. Manager receives decision with full context

**What you can do**:
```bash
# Check status of pending approval
spec-kit-agent status

# Manually escalate
spec-kit-agent escalate <decision-id> --to <manager-id>

# Extend deadline
spec-kit-agent extend-deadline <decision-id> --days 1 --reason "Awaiting input"
```

### Issue: Cannot Rollback - Grace Period Active

**Cause**: Trying to rollback within 7 days of deployment.

**Resolution**:
1. Wait for grace period to expire (shows remaining days), OR
2. Create ADR justifying emergency rollback
3. Request CTO override

**Command**:
```bash
# Check grace period
spec-kit-agent rollback auth-system --dry-run

# Request override (requires CTO)
spec-kit-agent rollback auth-system --force --reason "Critical security issue"
```

### Issue: Spec Generation Times Out

**Cause**: Natural language input too complex or network issue.

**Resolution**:
```bash
# Retry with simpler input
spec-kit-agent gen-spec "Simpler description"

# Or request completion in stages
spec-kit-agent gen-spec "Part 1: Requirements"
spec-kit-agent request-completion auth-system --section "constraints"
spec-kit-agent request-completion auth-system --section "dependencies"
```

---

## Best Practices

### 1. Break Down Complex Specs

Instead of:
```
"Build a complete microservices platform with authentication, 
 payment processing, inventory management, and analytics"
```

Try:
```
# First spec
spec-kit-agent gen-spec "Authentication service for microservices"

# Second spec
spec-kit-agent gen-spec "Payment processing microservice"

# Third spec
spec-kit-agent gen-spec "Inventory management system"
```

### 2. Use Partial Approval for Large Changes

When propagating changes to many specs:
```bash
spec-kit-agent approve-propagation my-feature --partial
# Approve high-priority steps immediately
# Defer lower-priority steps for later review
```

### 3. Document Decisions with ADRs

For significant architectural choices:
```bash
spec-kit-agent adr create "OAuth2 over custom auth" \
  --context "Security and industry standard" \
  --alternatives "Custom JWT, SAML" \
  --rationale "OAuth2 widely supported, better security"
```

### 4. Monitor Validation Bypass Count

Check before adding more bypasses:
```bash
spec-kit-agent validate my-feature --status

# If approaching limit (3/3):
# - Fix underlying issue, OR
# - Request CTO override, OR  
# - Create new release (bypasses reset per release)
```

### 5. Use --dry-run Before Destructive Operations

```bash
# Preview what will be rolled back
spec-kit-agent rollback my-feature --dry-run

# Preview what will be propagated
spec-kit-agent propagate my-feature

# Review before executing
```

---

## See Also

- **[Operator Guide](operator-guide.md)** - Deployment and operations
- **[Troubleshooting Guide](troubleshooting.md)** - Common issues
- **[Configuration Guide](config-guide.md)** - System settings
- **[Runbooks](runbooks/)** - Step-by-step procedures

---

**Last Updated**: 2026-01-14  
**Status**: Production Ready
