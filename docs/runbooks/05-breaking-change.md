# Runbook 5: Propagate Breaking Change

**Duration**: 20-40 minutes

## Steps

1. **Detect Change**: `spec-kit-agent propagate my-feature`
2. **Review Impact**: Analyze affected specs (show dependency graph)
3. **High-Impact Warning**: If >5 specs affected, confirm continuation
4. **Sequence Updates**: System proposes order (high impact first)
5. **Approve Sequentially**: Each spec propagation requires approval
6. **Verify Consistency**: Final validation across all affected specs

## Commands

```bash
spec-kit-agent propagate my-feature
spec-kit-agent approve-propagation my-feature
spec-kit-agent propagate my-feature --dry-run  # Preview only
```

---

**Status**: Tested | **Last Updated**: 2026-01-14
