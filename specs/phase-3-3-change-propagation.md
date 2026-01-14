# Phase 3.3: Change Propagation Subsystem Specification

## Overview

The Change Propagation subsystem detects changes in any artifact (spec, plan, task, code, or test) and automatically propagates impact analysis and notifications through dependent artifacts. This ensures consistency maintenance and risk awareness.

## Goals

1. **Change Detection**: Identify what changed in any artifact
2. **Impact Analysis**: Calculate ripple effects across dependent artifacts
3. **Propagation**: Notify stakeholders and flag affected artifacts
4. **Rollback Support**: Track change history for safe reversions

## Core Components

### 1. ChangeDetector
- Compares artifact versions (git history)
- Identifies added/removed/modified sections
- Categorizes change type (breaking, non-breaking, enhancement)
- Calculates change magnitude (lines affected, impact surface)

### 2. ImpactAnalyzer
- Maps dependencies (spec → plan → task → code → test)
- Calculates affected artifacts
- Assesses risk level (low/medium/high/critical)
- Identifies cascading changes

### 3. PropagationWorkflow
- Async workflow for change detection and propagation
- Timeout handling (change analysis may be slow)
- Escalation on high-risk changes
- PHR creation for audit trail

### 4. ChangeNotification
- Dataclass for change events
- Includes: change_id, artifact_type, change_type, affected_count, risk_level
- Links to git commit for traceability

## Key Algorithms

### Change Detection
1. Fetch current and previous artifact versions (git)
2. Diff content line-by-line
3. Map changes to semantic sections (title, summary, criteria, etc.)
4. Calculate change magnitude and type

### Impact Propagation
1. For spec changes: trace to all dependent plans
2. For plan changes: trace to all dependent tasks  
3. For task changes: trace to all code implementations
4. For code changes: check test coverage and task alignment
5. For test changes: check task completion percentage

### Risk Calculation
```
Risk = (magnitude_score × 0.4) + (dependency_count × 0.3) + (breaking_change × 0.3)
Breaking change = 1.0 if incompatible, 0.0 otherwise
Magnitude = affected_lines / total_lines (capped at 1.0)
```

## Data Structures

### ChangeEvent
```python
@dataclass
class ChangeEvent:
    change_id: str
    artifact_type: str  # "spec", "plan", "task", "code", "test"
    artifact_id: str
    change_type: str  # "breaking", "non-breaking", "enhancement"
    magnitude: float  # 0.0-1.0
    changed_at: datetime
    changed_by: str  # user/system
    description: str
    git_commit: str
```

### ImpactReport
```python
@dataclass
class ImpactReport:
    change_id: str
    affected_artifacts: List[Dict[str, str]]  # [{"type": "task", "id": "t-1", "risk": "high"}, ...]
    total_affected: int
    risk_level: str  # "low", "medium", "high", "critical"
    cascading_changes: int
    recommendations: List[str]
```

## Timeouts

- **CHANGE_DETECTION_TIMEOUT_MS**: 5000ms (git operations)
- **IMPACT_ANALYSIS_TIMEOUT_MS**: 10000ms (dependency traversal)
- **PROPAGATION_TIMEOUT_MS**: 20000ms (full workflow)

## Integration Points

- **SpecKitOrchestrator**: propagate() method to trigger workflow
- **ValidationSubsystem**: flag artifacts for re-validation
- **PHRStore**: log all changes for audit trail
- **ApprovalWorkflow**: escalate high-risk changes for human review
