# Phase 3.5: ADR Tracking System (Architectural Decision Records)

**Phase**: 3.5  
**Status**: In Development  
**Date**: 2026-01-13  
**Objective**: Track architectural decisions with versioning, PHR linking, and impact analysis.

---

## Goals

1. Create **ADRStore** class for persistent ADR management
2. Implement **ADR suggestion logic** for architectural significance detection
3. Add automatic **ADR creation** after user consent
4. Link **PHRs to ADRs** bidirectionally
5. Track **decision versioning** and history
6. Implement **decision impact analysis** on dependent specs
7. Create **ADR CLI commands** (adr list, adr show, adr create)
8. Create comprehensive ADR tests (25+ tests)

---

## Architecture

### ADR Components

```
ADRStore (persistently manages ADRs)
├── ADR model: title, status, context, decision, consequences, alternatives
├── ADRSuggestion: Detects architectural significance
│   ├── Long-term consequence? (impacts >3 specs, >1 month to change)
│   ├── Alternatives considered? (>1 option evaluated)
│   ├── Cross-cutting? (affects multiple subsystems)
│   └── Reversible? (can be undone if needed)
└── ADR versioning: Store all versions, track evolution

Decision Integration Points:
├── From validate(): Suggest ADR for validation scope changes
├── From propagate(): Suggest ADR for breaking changes
├── From approval workflow: Suggest ADR for multi-approver decisions
└── Manual: Users can create ADRs via CLI
```

### ADR File Structure

```
File Path: history/adr/<ID>-<slug>.adr.md

Content:
# ADR <ID>: <Title>

**Status**: Proposed | Accepted | Deprecated | Superseded

**Date**: <YYYY-MM-DD>

## Context

<Why is this decision necessary?>
<Background and constraints>
<Affected artifacts: specs, subsystems, teams>

## Decision

<What is being decided?>
<Key requirements>
<Approach taken>

## Consequences

### Positive
- <benefit1>
- <benefit2>

### Negative
- <drawback1>
- <drawback2>

### Mitigation
- <action to reduce negative impact>

## Alternatives Considered

### Option 1: <Name>
- Pros: <benefits>
- Cons: <drawbacks>
- Why rejected: <reason>

### Option 2: <Name>
- Pros: <benefits>
- Cons: <drawbacks>
- Why rejected: <reason>

## Rationale

<Explain why this decision is best given context and constraints>
<Link to relevant specs, PRs, or issues>

## PHRs Referenced

- [PHR-24](../prompts/general/24-phase-3-4-orchestrator-integration.general.prompt.md)

## Related ADRs

- [ADR-1](1-async-workflow-pattern.adr.md)
- [ADR-2](2-timeout-escalation.adr.md)
```

### Suggestion Logic

**Significance Test** (all must be true to suggest):

```python
async def should_suggest_adr(change_event, impact_report) -> bool:
    # 1. Long-term consequence test
    affected_count = len(impact_report.affected_artifacts)
    long_term = affected_count > 3  # Affects >3 specs
    
    # 2. Alternatives considered (from PHR context)
    alternatives = check_phr_alternatives(change_event.phr_id)
    alternatives_considered = len(alternatives) > 1
    
    # 3. Cross-cutting impact (different subsystems)
    subsystems_affected = get_subsystems(impact_report.affected_artifacts)
    cross_cutting = len(subsystems_affected) > 1
    
    # 4. Reversibility assessment
    breaking = change_event.change_type == ChangeType.BREAKING
    reversible = not breaking  # Breaking changes need documentation
    
    return long_term and alternatives_considered and cross_cutting and reversible
```

---

## Implementation Details

### ADR Model

```python
@dataclass
class ADR:
    """Architectural Decision Record."""
    
    adr_id: str                    # "ADR-24"
    title: str                     # "Async Orchestrator Pattern"
    status: str                    # "Proposed" | "Accepted" | "Deprecated" | "Superseded"
    context: str                   # Background and constraints
    decision: str                  # What was decided
    consequences: Dict[str, Any]   # {positive: [], negative: [], mitigation: []}
    alternatives: List[Dict]       # [{name, pros, cons, why_rejected}]
    rationale: str                 # Why this is best
    
    created_at: datetime           # When created
    updated_at: datetime           # Last update
    created_by: str                # User ID
    
    affected_specs: List[str]      # Specs impacted by decision
    phr_ids: List[str]             # Linked PHRs
    related_adrs: List[str]        # Related ADR IDs
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
    
    def to_markdown(self) -> str:
        """Generate markdown format for file storage."""
```

### ADRStore Class

```python
class ADRStore:
    """Persistent storage and management of ADRs."""
    
    async def create_adr(self, adr: ADR) -> str:
        """Create new ADR, return ADR ID."""
        
    async def suggest_adr(
        self, 
        change_event: ChangeEvent,
        impact_report: ImpactReport
    ) -> Optional[ADRSuggestion]:
        """Analyze change and suggest ADR if significant."""
        
    async def get_adr(self, adr_id: str) -> Optional[ADR]:
        """Retrieve ADR by ID."""
        
    async def list_adrs(
        self,
        status: Optional[str] = None,
        spec_ids: Optional[List[str]] = None
    ) -> List[ADR]:
        """List all ADRs, optionally filtered."""
        
    async def update_adr_status(
        self,
        adr_id: str,
        new_status: str,
        reason: str
    ) -> None:
        """Update ADR status (Proposed → Accepted → Deprecated)."""
        
    async def link_phr(self, adr_id: str, phr_id: str) -> None:
        """Link PHR to ADR bidirectionally."""
        
    async def get_impact(self, adr_id: str) -> Dict[str, Any]:
        """Get specs and subsystems affected by decision."""
```

### ADR Suggestion Response

```python
@dataclass
class ADRSuggestion:
    """Suggestion to create an ADR."""
    
    significance_score: float      # 0.0-1.0, >0.7 = worth documenting
    reasoning: List[str]           # Why this is significant
    suggested_title: str           # Recommended ADR title
    affected_count: int            # Number of affected specs
    subsystems_affected: List[str] # Subsystems impacted
    
    async def accept(
        self,
        adr: ADR
    ) -> str:
        """User accepts suggestion, create ADR. Return ADR ID."""
```

---

## Integration Points

### 1. From `orchestrator.validate()`
- After validation completes, check for scope changes
- If scope affects multiple subsystems, suggest ADR for validation strategy

### 2. From `orchestrator.propagate()`
- After change detected, analyze if breaking/high-impact
- If risk_level >= HIGH, suggest ADR for architectural impact

### 3. From Approval Workflow
- After multi-approver decision made
- If 3+ approvers needed, suggest ADR for decision rationale

### 4. CLI Integration
```bash
# List all ADRs
spec-kit-agent adr list

# List accepted ADRs for specific spec
spec-kit-agent adr list --spec auth-system --status accepted

# View specific ADR
spec-kit-agent adr show ADR-24

# Create new ADR (interactive)
spec-kit-agent adr create --title "My Decision"

# Update ADR status
spec-kit-agent adr update ADR-24 --status accepted --reason "Approved in team meeting"
```

---

## Test Strategy (25+ tests)

### Test Organization

```
tests/unit/test_adr_store_green.py (15 tests)
├── TestADRCreation (3 tests)
│   ├── test_create_adr_generates_id
│   ├── test_create_adr_persists_to_file
│   └── test_create_adr_validates_fields
│
├── TestADRRetrieval (3 tests)
│   ├── test_get_adr_by_id
│   ├── test_get_adr_not_found_returns_none
│   └── test_list_adrs_returns_all
│
├── TestADRSuggestion (4 tests)
│   ├── test_suggest_adr_breaking_change
│   ├── test_suggest_adr_multi_subsystem_impact
│   ├── test_suggest_adr_no_suggestion_low_impact
│   └── test_suggestion_score_calculation
│
├── TestADRStatusUpdate (3 tests)
│   ├── test_update_status_accepted
│   ├── test_update_status_deprecated
│   └── test_status_history_tracked
│
├── TestADRPHRLinking (2 tests)
│   ├── test_link_phr_bidirectional
│   └── test_get_phrs_for_adr

tests/unit/test_adr_significance_green.py (8 tests)
├── TestSignificanceDetection (8 tests)
│   ├── test_long_term_consequence_detection
│   ├── test_alternatives_analysis
│   ├── test_cross_cutting_impact_detection
│   ├── test_reversibility_check
│   ├── test_subsystem_impact_analysis
│   ├── test_score_thresholds
│   ├── test_breaking_change_always_significant
│   └── test_multiple_approver_decisions

tests/integration/test_adr_orchestrator_integration.py (5+ tests)
├── TestADRFromValidate (2 tests)
├── TestADRFromPropagate (2 tests)
├── TestADRFromApproval (1 test)
```

---

## Acceptance Criteria

- [ ] ADRStore class created with full API
- [ ] ADR model supports versioning and status tracking
- [ ] ADR significance detection implemented
- [ ] Automatic suggestion on validate/propagate/approval
- [ ] PHR↔ADR bidirectional linking working
- [ ] ADR file generation (markdown format)
- [ ] 25+ tests created, all passing
- [ ] CLI commands functional (list, show, create, update)
- [ ] Zero regressions from Phase 3.4

---

## Success Criteria

- ✅ All 25+ tests passing
- ✅ 510+ total tests passing
- ✅ ADR suggestions working for high-impact changes
- ✅ PHR/ADR linking functional
- ✅ CLI commands working
- ✅ No regressions

---

## Files to Create/Modify

### New Files
- `src/spec_kit_agent/storage/adr_store.py`: ADRStore class (300+ LOC)
- `src/spec_kit_agent/models/adr.py`: ADR and ADRSuggestion models (100+ LOC)
- `src/spec_kit_agent/analysis/adr_significance.py`: Significance detection (150+ LOC)
- `tests/unit/test_adr_store_green.py`: ADRStore tests (400+ LOC)
- `tests/unit/test_adr_significance_green.py`: Significance tests (250+ LOC)
- `tests/integration/test_adr_orchestrator_integration.py`: Integration tests (300+ LOC)

### Modified Files
- `src/spec_kit_agent/orchestrator/base.py`: Add suggest_adr() calls
- `src/spec_kit_agent/cli/main.py`: Add adr commands
- `src/spec_kit_agent/storage/__init__.py`: Export ADRStore

---

## Timeline

- **Implementation**: 3-4 hours (models + store + significance + tests)
- **Testing**: Included (25+ tests)
- **Integration**: 1-2 hours (CLI + orchestrator hooks)
- **Total**: Target 510+ tests passing by end of phase

---

## Next Phase

**Phase 3.6**: Rollback System
- Analyze rollback impact
- Generate rollback plan
- Execute with CI/CD verification
- Implement production safeguards

