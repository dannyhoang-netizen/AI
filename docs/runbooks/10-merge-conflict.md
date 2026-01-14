# Runbook 10: Resolve Circular Dependency

**Duration**: 15-30 minutes

## Detecting Circular Dependency

```bash
spec-kit-agent validate my-feature
# Error: "Circular dependency detected"
# Cycle: auth-system → token-service → auth-system
```

## Visualization

```bash
spec-kit-agent dependency-graph --feature auth-system
# Shows visual cycle with options
```

## Resolution Options

### Option 1: Split (Break Cycle)

```bash
# Create intermediate spec to break cycle
spec-kit-agent split auth-system \
  --new-spec "token-validator" \
  --reason "Separate token validation from auth"

# Results in:
# auth-system → token-validator (one direction)
# token-validator → [end, no cycle]
```

### Option 2: Consolidate (Merge)

```bash
# Merge related specs into one
spec-kit-agent merge auth-system token-service \
  --into "auth-system-complete"

# Results in:
# Single spec with all functionality (no cycle)
```

### Option 3: Remove Reference

```bash
# Remove one dependency to break cycle
nano specs/auth-system/spec.md
# Remove dependency on token-service

# Or programmatically:
spec-kit-agent remove-dependency auth-system token-service
```

### Option 4: Document as ADR

```bash
# If cycle is intentional/necessary:
spec-kit-agent adr create "Intentional mutual dependency" \
  --context "Mutual dependency justified by [reason]" \
  --decision "Accept circular dependency with documented rationale"

# Creates bypass + documents reasoning
```

## Verification

```bash
# Re-validate after resolution
spec-kit-agent validate my-feature

# Dependency graph should show: ✅ NO CYCLES
```

---

**Status**: Tested | **Last Updated**: 2026-01-14
