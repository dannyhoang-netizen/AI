# Phase 3.4: Orchestrator Integration (Decision Integration Layer)

**Phase**: 3.4  
**Status**: In Development  
**Date**: 2026-01-13  
**Objective**: Integrate validation and change propagation subsystems into SpecKitOrchestrator, adding workflow methods and PHR tracking.

---

## Goals

1. Integrate **ConsistencyValidationWorkflow** into SpecKitOrchestrator
2. Integrate **ChangePropagationWorkflow** into SpecKitOrchestrator
3. Add async `validate()` method to SpecKitOrchestrator
4. Add async `propagate()` method to SpecKitOrchestrator
5. Wire both into approval workflow for escalation
6. Implement PHR creation for all orchestrator operations
7. Create comprehensive integration tests (20+ tests)

---

## Architecture

### Integration Points

```
SpecKitOrchestrator
├── run_workflow(workflow, timeout_ms) ✅ Existing
├── resume_workflow(workflow_id, timeout_ms) ✅ Existing
├── get_workflow_status(workflow_id) ✅ Existing
├── validate(spec_ids, mode, timeout_ms) ← NEW
│   └── ConsistencyValidationWorkflow
│       ├── Shallow validation (structure, IDs, required fields)
│       └── Deep validation (AST, coverage, business logic)
└── propagate(artifact_type, artifact_id, before, after, timeout_ms) ← NEW
    └── ChangePropagationWorkflow
        ├── ChangeDetector (detects changes)
        ├── ImpactAnalyzer (analyzes cascading effects)
        └── ApprovalRouter (routes to approvers)
```

### Workflow Chain

```
User Input
    │
    ├─→ validate() ─→ ConsistencyValidationWorkflow
    │               └─→ Issues detected?
    │                   ├─ No: Continue
    │                   └─ Yes: Request approval or bypass
    │
    └─→ propagate() ─→ ChangePropagationWorkflow
                    ├─ ChangeDetector
                    ├─ ImpactAnalyzer
                    └─ ApprovalRouter
                        ├─ Low impact: Auto-approve
                        ├─ Medium impact: Architect review
                        └─ High impact: Multi-approver + escalation
```

### PHR Creation Strategy

Every orchestrator operation creates/updates a PHR:

1. **Validation PHR**: Documents validation results, bypasses, escalations
2. **Propagation PHR**: Documents change detection, impact analysis, approval chain
3. **Integration PHR**: Documents orchestrator routing decisions

**PHR Fields**:
- `operation`: "validate" | "propagate"
- `artifact_ids`: List of artifacts involved
- `results`: Validation/impact analysis results
- `escalations`: Any escalations triggered
- `decisions`: User approvals/deferrals
- `timestamp`: When operation started

---

## Implementation Details

### Method 1: `validate()`

**Signature**:
```python
async def validate(
    self,
    spec_ids: Optional[List[str]] = None,
    mode: str = "shallow",
    timeout_ms: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Validate consistency across specs, plans, tasks, code, tests.
    
    Args:
        spec_ids: Optional list of spec IDs to validate (all if None)
        mode: "shallow" (5s) or "deep" (30s) validation
        timeout_ms: Optional timeout in milliseconds
        
    Returns:
        {
            "validation_id": str,
            "status": "complete" | "partial" | "failed",
            "issues": [ValidationIssue],
            "bypasses_used": int,
            "escalations": [str],
            "elapsed_ms": int,
            "phr_id": str,
        }
    """
```

**Implementation Steps**:
1. Create ConsistencyValidationWorkflow instance
2. Configure workflow with spec_ids and mode
3. Call orchestrator.run_workflow() with timeout
4. Create PHR documenting validation results
5. If escalations, route to appropriate approver
6. Return comprehensive result

### Method 2: `propagate()`

**Signature**:
```python
async def propagate(
    self,
    artifact_type: str,
    artifact_id: str,
    before_content: str,
    after_content: str,
    timeout_ms: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Detect changes and propagate to dependent artifacts.
    
    Args:
        artifact_type: "spec" | "plan" | "task"
        artifact_id: ID of artifact being changed
        before_content: Previous version content
        after_content: New version content
        timeout_ms: Optional timeout in milliseconds
        
    Returns:
        {
            "propagation_id": str,
            "status": "complete" | "partial" | "failed",
            "change_event": ChangeEvent,
            "impact_report": ImpactReport,
            "approval_chain": [ApprovalRequest],
            "elapsed_ms": int,
            "phr_id": str,
        }
    """
```

**Implementation Steps**:
1. Create ChangePropagationWorkflow instance
2. Pass change parameters to workflow
3. Call orchestrator.run_workflow() with timeout
4. Analyze risk level from impact report
5. Route to approvers based on risk:
   - LOW: Auto-approve, create PHR, return
   - MEDIUM: Architect review required
   - HIGH: Multi-approver + escalation
   - CRITICAL: Security review + CTO approval
6. Create PHR documenting entire chain
7. Return comprehensive result with approval status

---

## Integration Tests (20+ tests)

### Test Organization

```
tests/integration/test_orchestrator_integration.py
├── TestValidateMethod (6 tests)
│   ├── test_validate_single_spec
│   ├── test_validate_all_specs
│   ├── test_validate_shallow_mode
│   ├── test_validate_deep_mode
│   ├── test_validate_with_timeout
│   └── test_validate_creates_phr
│
├── TestPropagateMethod (6 tests)
│   ├── test_propagate_low_impact_auto_approve
│   ├── test_propagate_medium_impact_architect_review
│   ├── test_propagate_high_impact_multi_approver
│   ├── test_propagate_critical_risk_escalation
│   ├── test_propagate_with_timeout
│   └── test_propagate_creates_phr
│
├── TestWorkflowChaining (4 tests)
│   ├── test_validate_then_propagate_sequence
│   ├── test_parallel_validate_propagate
│   ├── test_partial_validation_continues_propagate
│   └── test_escalation_blocks_propagate
│
├── TestPHRCreation (3 tests)
│   ├── test_validation_phr_structure
│   ├── test_propagation_phr_structure
│   └── test_phr_linked_to_results
│
└── TestErrorHandling (3 tests)
    ├── test_validate_timeout_returns_partial
    ├── test_propagate_timeout_returns_partial
    └── test_both_timeout_cascades_properly
```

---

## Acceptance Criteria

- [ ] `validate()` method added to SpecKitOrchestrator (async, timeout support)
- [ ] `propagate()` method added to SpecKitOrchestrator (async, timeout support)
- [ ] Both methods integrated with run_workflow() framework
- [ ] PHR created for every validate() call
- [ ] PHR created for every propagate() call
- [ ] Risk-based approval routing implemented for propagate()
- [ ] Timeout handling: Both methods support optional timeout_ms parameter
- [ ] Partial result handling: Timeouts return partial results, not failures
- [ ] 20+ integration tests created and all passing
- [ ] 100% test pass rate on full suite
- [ ] Zero regressions from Phase 3.1-3.3

---

## Success Criteria

- ✅ All integration tests passing (20+)
- ✅ Both methods callable and returning valid structures
- ✅ PHRs created and properly formatted
- ✅ Approval routing working correctly
- ✅ Timeout handling consistent across methods
- ✅ Full test suite passing (500+ total)

---

## Files Modified/Created

### New Files
- `src/spec_kit_agent/orchestrator/validators.py`: Orchestrator validate() integration
- `src/spec_kit_agent/orchestrator/propagators.py`: Orchestrator propagate() integration
- `tests/integration/test_orchestrator_integration.py`: 20+ integration tests

### Modified Files
- `src/spec_kit_agent/orchestrator/base.py`: Add validate() and propagate() methods
- `src/spec_kit_agent/subsystems/__init__.py`: Update exports

---

## Timeline

- **Implementation**: 2-3 hours (methods + tests)
- **Testing**: Included (20+ tests created during implementation)
- **Documentation**: Phase 3.4 PHR + inline docstrings
- **Total**: Target 500+ tests passing by end of phase

---

## Next Phase

**Phase 3.5**: ADR Tracking Subsystem
- Track architectural decisions in ADRStore
- Link decisions to specs, PHRs, and changes
- Create decision versioning and impact analysis

