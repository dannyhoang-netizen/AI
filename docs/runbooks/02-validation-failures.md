# Runbook 2: Handle Continuous Validation Failures

**Objective**: Resolve repeated validation errors and prevent escalation cycles

**Triggers**: Validation fails 3+ times in succession

**Duration**: 30-60 minutes

---

## Symptoms

```
Day 1: spec-kit-agent validate my-feature
# FAILED: Test coverage < 95%

Day 2: spec-kit-agent validate my-feature
# FAILED: Test coverage < 95% (same issue)

Day 3: spec-kit-agent validate my-feature
# FAILED: Test coverage < 95% + escalated to tech-lead
# Alert: "Validation failures escalating"
```

---

## Root Cause Analysis

### Step 1: List Recent Failures

```bash
# View validation history
spec-kit-agent history validate my-feature --last 5

# Shows:
# - Failure 1: 2026-01-12 (Test coverage 92%)
# - Failure 2: 2026-01-13 (Test coverage 92%)
# - Failure 3: 2026-01-14 (Test coverage 92%)
```

### Step 2: Get Detailed Error

```bash
spec-kit-agent validate my-feature --deep --explain

# Shows detailed root cause:
# Reason: OAuth2 scope validation not tested
# Missing test: test_oauth2_scope_validation
# Acceptance criteria: "OAuth2 scope validation"
# Test coverage: 92% (need 95%)
```

### Step 3: Identify Pattern

```bash
# Is this:
# A) Impossible requirement (can't achieve 95%)?
# B) Missing tests (easy to add)?
# C) Acceptance criteria overcomplicated?
```

---

## Resolution

### Case A: Impossible Requirement

If after all efforts, validation target can't be reached:

```bash
# Option 1: Request CTO override
spec-kit-agent approval request-cto-override \
  --feature my-feature \
  --reason "Test coverage plateaued at 92%; adding more tests diminishing return"

# Option 2: Reduce requirement
# Edit specs/my-feature/spec.md
# Remove or simplify acceptance criteria

# Option 3: Create ADR documenting limitation
spec-kit-agent adr create "Test coverage limitation in my-feature" \
  --context "92% coverage achievable with current architecture" \
  --rationale "Remaining 8% requires component rewrite"
```

**Time**: 15-20 minutes

---

### Case B: Missing Tests (Most Common)

If tests can be added:

```bash
# Identify missing tests
spec-kit-agent validate my-feature --deep --report missing-tests

# Output:
# Missing test coverage:
#   - test_oauth2_scope_validation (OAuth2 acceptance criterion)
#   - test_token_expiry_handling (Expiry constraint)

# Add tests
nano tests/test_my_feature.py
# Add test functions:
# - test_oauth2_scope_validation()
# - test_token_expiry_handling()

# Commit
git add tests/
git commit -m "Add missing test coverage for my-feature [PHR-X]"

# Re-validate
spec-kit-agent validate my-feature --deep

# Should now PASS ✅
```

**Time**: 10-30 minutes (depends on test complexity)

---

### Case C: Overcomplicated Acceptance Criteria

If acceptance criteria can be simplified:

```bash
# Review criteria
spec-kit-agent show-criteria my-feature

# Edit spec to simplify
nano specs/my-feature/spec.md
# Simplify acceptance criteria
# Remove optional/nice-to-have items
# Keep only core requirements

# Commit
git add specs/
git commit -m "Simplify acceptance criteria for my-feature [PHR-X]"

# Regenerate plan and tasks (from simplified spec)
spec-kit-agent gen-plan my-feature
spec-kit-agent gen-tasks my-feature

# Re-validate
spec-kit-agent validate my-feature --deep

# Should now PASS ✅
```

**Time**: 15-25 minutes

---

## Escalation Prevention

### Mark as Acknowledged

After identifying root cause (but before fix):

```bash
# Prevents false escalation escalations
spec-kit-agent acknowledge-failure my-feature \
  --reason "Missing tests identified; adding now"
```

### Set Bypass If Needed

While fixing (temporary measure):

```bash
# Prevent cascading escalations during fix
spec-kit-agent validate my-feature --bypass \
  --reason "Test coverage fix in progress (1/3 bypasses)"

# Now you have time to fix without escalation pressure
```

---

## Verification

### Confirm Fix

```bash
# Re-validate
spec-kit-agent validate my-feature --deep

# Should show:
# Validation: PASSED ✅
# Test coverage: 95%+
# Previous failures: 3 (now resolved)
```

### Prevent Recurrence

```bash
# 1. Add CI/CD check
# In CI pipeline:
# pytest tests/test_my_feature.py --cov --cov-report=term

# 2. Monitor going forward
spec-kit-agent monitor my-feature --alert-on-failure

# 3. Document solution
spec-kit-agent adr create "Validation failure resolution for my-feature" \
  --root_cause "Missing test coverage" \
  --solution "Added 2 new tests covering OAuth2 and token expiry"
```

---

## When to Escalate

If problem persists after troubleshooting:

```bash
# Contact tech-lead
@tech-lead: Continuous validation failures in my-feature 
despite fixes. Please review root cause in [link to PHR].

# Actions tech-lead will take:
# 1. Review failing tests
# 2. Assess if requirement is realistic
# 3. Recommend architectural changes if needed
```

---

## Prevention

**Best practices**:

1. **Validate early** - Don't wait for 3 failures
2. **Use --fix flag** - Auto-fix obvious issues
3. **Set appropriate thresholds** - 95% coverage reasonable; 100% rare
4. **Document decisions** - Use ADRs for intentional bypasses
5. **Monitor metrics** - Watch validation pass rate

---

**Status**: Tested | **Last Updated**: 2026-01-14
