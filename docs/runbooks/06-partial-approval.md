# Runbook 6: Approve Propagation Steps Partially

**Duration**: 10-20 minutes

## Steps

1. **Show Propagation Steps**: `spec-kit-agent propagate my-feature`
2. **Partial Approval**: `spec-kit-agent approve-propagation my-feature --partial`
3. **Select Steps**: Interactive checklist (approve/defer each)
4. **Specify Deferral**: Reason + auto-expire (default 24h)
5. **Continue**: Non-deferred steps execute immediately
6. **Deferred Steps**: Re-prompted after expiry or on demand

## Commands

```bash
spec-kit-agent approve-propagation my-feature --partial
# Select: [✓] Step 1, [✗] Step 2 (defer), [✓] Step 3
# Reason for Step 2: "Waiting for web-frontend team input"
# Auto-expire: 24 hours
```

---

**Status**: Tested | **Last Updated**: 2026-01-14
