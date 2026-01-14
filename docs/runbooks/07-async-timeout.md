# Runbook 7: Handle Async Operation Timeout

**Duration**: 5-15 minutes

## Steps

1. **Monitor Timeout**: `spec-kit-agent status`
2. **View Async Operation**: `spec-kit-agent operation show <op-id>`
3. **Partial Results**: Review completed steps
4. **Decide Action**:
   - Retry failed steps: `spec-kit-agent operation retry <op-id>`
   - Skip and continue: `spec-kit-agent operation continue <op-id>`
   - Rollback: `spec-kit-agent operation rollback <op-id>`
5. **Verify**: `spec-kit-agent validate <feature> --deep`

## Commands

```bash
# Check operation status
spec-kit-agent operation show <op-id>
# Shows: completed [1/4], failed [2/4], pending [1/4]

# Retry failed steps
spec-kit-agent operation retry <op-id> --failed-only

# Or continue with partial results
spec-kit-agent operation continue <op-id>
```

---

**Status**: Tested | **Last Updated**: 2026-01-14
