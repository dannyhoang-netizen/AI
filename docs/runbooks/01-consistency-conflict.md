# Runbook 1: Resolve Consistency Conflict

**Objective**: Fix misalignment between spec, plan, tasks, and code

**Triggers**: Validation fails with consistency errors

**Duration**: 15-30 minutes

---

## Symptoms

```
spec-kit-agent validate my-feature
# Output:
# Validation failed: Plan doesn't match spec
#   Spec acceptance criterion: "OAuth2 scope validation"
#   Plan does not reference this requirement
```

---

## Diagnosis

### Step 1: Identify the Conflict

```bash
spec-kit-agent validate my-feature --deep

# Detailed output shows:
# Conflicts:
#   1. Spec references "OAuth2" but plan doesn't implement it
#   2. Task references code file that doesn't exist
#   3. Test coverage for criterion X missing
```

### Step 2: Show the Diff

```bash
spec-kit-agent diff my-feature --type spec-plan

# Shows exactly what differs between spec and plan
```

---

## Resolution

### Option 1: Auto-Fix (Recommended)

```bash
spec-kit-agent validate my-feature --fix

# System will:
# 1. Regenerate missing plan sections
# 2. Add missing task references
# 3. Update inconsistent acceptance criteria
# 4. Create new tests for uncovered criteria
#
# Review changes:
spec-kit-agent diff my-feature

# Approve if satisfied:
spec-kit-agent approve <decision-id>
```

**Time**: 2-5 minutes

---

### Option 2: Manual Fix

#### Step 1: Update Spec

If conflict is in the spec (requirement unclear):

```bash
# Edit specification
nano specs/my-feature/spec.md

# Change:
# - Clarify acceptance criteria
# - Add missing constraints
# - Update dependencies

# Commit change
git add specs/my-feature/spec.md
git commit -m "Clarify spec: [PHR-X]"
```

#### Step 2: Update Plan

If conflict is in the plan (doesn't implement spec):

```bash
# Edit plan
nano specs/my-feature/plan.md

# Update to match spec:
# - Add missing sections
# - Reference all acceptance criteria
# - Update dependencies

# Commit change
git add specs/my-feature/plan.md
git commit -m "Update plan to match spec: [PHR-X]"
```

#### Step 3: Update Tasks

If conflict is in tasks (don't cover plan):

```bash
# Edit tasks
nano specs/my-feature/tasks.md

# Update:
# - Add missing acceptance criteria
# - Reference correct code files
# - Add missing test references

# Commit change
git add specs/my-feature/tasks.md
git commit -m "Update tasks: [PHR-X]"
```

#### Step 4: Re-validate

```bash
spec-kit-agent validate my-feature --deep

# If passing:
# Conflict resolved! ✅

# If still failing:
# Repeat steps above or use auto-fix
```

**Time**: 10-20 minutes (depends on conflict complexity)

---

### Option 3: Bypass (Not Recommended)

If conflict is known and accepted:

```bash
spec-kit-agent validate my-feature --bypass \
  --reason "Intentional design decision documented in ADR-5"

# Bypass count increases (tracked: 1/3)
```

**⚠️ Use only if**:
- Conflict is intentional and documented in ADR
- Approval from architect obtained
- Bypass count < 3

---

## Verification

### Confirm Resolution

```bash
# Validate again
spec-kit-agent validate my-feature --deep

# Should show:
# Validation: PASSED ✅
# Conflicts: 0
```

### Review Changes

```bash
# See all changes made
spec-kit-agent diff my-feature

# Commit changes
git add .
git commit -m "Resolve consistency conflict: [PHR-X]"
```

---

## When to Escalate

If after steps above, conflicts remain:

1. **Contact tech-lead**: `@tech-lead Consistency conflict in my-feature - need review`
2. **Check ADR history**: Similar conflicts may have resolutions documented
3. **Request architect**: For architectural conflicts

---

## Follow-Up

After resolution:

```bash
# 1. Update related features
spec-kit-agent propagate my-feature

# 2. Add PHR for decision record
# (Created automatically)

# 3. Create ADR if architectural decision
spec-kit-agent adr create "Consistency decision for my-feature"

# 4. Monitor for regressions
spec-kit-agent status
```

---

**Status**: Tested | **Last Updated**: 2026-01-14
