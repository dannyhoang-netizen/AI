---
ID: 5
TITLE: Create Architectural Plan for Python + Strands Implementation
STAGE: plan
DATE_ISO: 2026-01-13
SURFACE: agent
MODEL: Claude Haiku 4.5
FEATURE: speckit-agent
BRANCH: main
USER: human
COMMAND: /sp.plan The Agent is implemented in Python and uses Strands for workflow orchestration.
LABELS: ["architecture", "Python", "Strands", "workflow-design", "implementation-sequence"]
LINKS:
  SPEC: specs/speckit-agent/spec.md
  PLAN: specs/speckit-agent/plan.md
  TICKET: null
  ADR: null
  PR: null
FILES_YAML:
  - specs/speckit-agent/plan.md
TESTS_YAML: []
---

## Prompt Text

```
/sp.plan The Agent is implemented in Python and uses Strands for workflow orchestration.
```

---

## Response Summary

Created comprehensive architectural plan for SpecKit Agent implementation in Python with Strands workflow orchestration. Plan covers:

1. **Architecture Overview**: Event-driven system with six modular subsystems orchestrated by Strands workflows
2. **Technology Stack**: Python 3.11+, Strands (async workflows), Git + Filesystem (state storage), Pydantic (data models), pytest (testing)
3. **Component Breakdown**: Directory structure, module responsibilities, subsystem organization
4. **Strands Workflow Design**: Workflow patterns, state management, checkpointing for resumability
5. **Data Flow**: Event routing, Pydantic data models, event handlers
6. **Implementation Sequence**: 5 phases (8 weeks total)
   - Phase 1: Foundation (data models, storage, CLI)
   - Phase 2: Orchestration (Strands integration, state management, approval logic)
   - Phase 3: Subsystems (spec generation, validation, propagation, decisions, rollback)
   - Phase 4: Approval & Escalation (approval workflows, timeout escalation, concurrent handling)
   - Phase 5: Polish (error handling, performance, documentation)
7. **Strands Workflow Examples**: Propagation with partial approval, timeout escalation with manager override
8. **Key Implementation Details**:
   - Sequential approval locking for multi-approver routing
   - Concurrent approval race condition handling with optimistic locking
   - Validation bypass management with 3-per-artifact limit
   - Rollback with CI/CD verification (>95% pass rate, linting, security)
9. **Testing Strategy**: 80%+ unit coverage, integration tests for subsystem interactions, E2E tests for user workflows
10. **Deployment**: Single-user CLI model (Phase 1), future server mode (Phase 2), configuration management, operator runbooks
11. **Risk Mitigation**: Strands learning curve, git conflict handling, performance scaling, timeout complexity, race conditions
12. **Success Criteria**: All 6 subsystems, Strands async patterns, multi-approver workflows, timeout escalation, 10 runbooks, 100+ specs handling

---

## Key Architectural Decisions

### 1. Modular Subsystem Design (6 independent modules)
- **Rationale**: Each subsystem is a Strands workflow with clear inputs/outputs; enables independent testing, auditing, and upgrading
- **Benefits**: Isolation, testability, auditability, parallel development
- **Tradeoff**: Orchestration complexity (mitigated by Strands)

### 2. Strands for Workflow Orchestration
- **Rationale**: Async-first with native support for timeouts, checkpointing, resumability from failures
- **Benefits**: Built-in state management, partial completion on timeout, automatic checkpoint save/resume
- **Tradeoff**: Learning curve (mitigated by early spike)

### 3. Git + Filesystem for State Storage
- **Rationale**: Git provides version control and commit history; filesystem provides persistence
- **Benefits**: Complete audit trail (all changes traceable to commits), reversibility (git history), collaborative workflow (future)
- **Tradeoff**: No centralized database (mitigated by local model; can add later)

### 4. Event-Driven Architecture with Partial Approval Support
- **Rationale**: Subsystems communicate via events; partial approval allows deferred steps to not block subsequent approval steps
- **Benefits**: Loose coupling, escalation flexibility, user control
- **Tradeoff**: Event ordering complexity (mitigated by checkpoints)

### 5. Optimistic Locking for Concurrent Approvals
- **Rationale**: Detect concurrent approval conflicts via version hashing; escalate conflicts to manager
- **Benefits**: Prevents silent overrides, maintains audit trail, no database locks needed
- **Tradeoff**: Manual conflict resolution (acceptable; rare scenario)

### 6. 8-Week Implementation Timeline (5 phases)
- **Rationale**: Foundation first (2 weeks), core orchestration (1 week), subsystems in parallel (3 weeks), approval/escalation (1 week), polish (1 week)
- **Benefits**: Early validation (core works by week 3), parallel subsystem work, time for integration testing
- **Tradeoff**: Tight schedule (mitigated by clear phases)

---

## Architectural Decision Recommendations

📋 **Architectural Decision Detected**: Strands workflow orchestration for async, resumable subsystems with configurable time budgets and no auto-bypass on timeout.

This decision impacts:
- **Long-term**: All error handling, timeout behavior, approval gates
- **Alternatives**: Direct async/await (simpler, less features), message queues (more complex, overkill), state machines (more rigid)
- **Scope**: Cross-cutting; influences all six subsystems and orchestration logic

**Recommendation**: Document this decision in an ADR covering rationale, alternatives considered, and tradeoffs. Title: "Use Strands Workflow Orchestration for Async, Resumable Subsystems"

---

## Outcomes & Next Steps

**Completed**:
✅ Architectural plan created (12 sections, 50+ pages)
✅ Component breakdown with directory structure
✅ Implementation sequence (5 phases, 8 weeks)
✅ Strands workflow patterns documented
✅ Python + Pydantic data models defined
✅ Multi-approver sequencing with sequential locking
✅ Concurrent approval race condition handling
✅ Validation bypass management (3-limit enforcement)
✅ Rollback with CI/CD verification
✅ Testing strategy (unit/integration/E2E)
✅ Operator guide and deployment architecture
✅ Risk mitigation for implementation

**Pending**:
- ADR creation for Strands workflow decision (requires user consent)
- Task breakdown into explicit acceptance criteria (tasks.md)
- Red-green-refactor implementation (8 weeks)

**User Decision Required**:
Proceed with creating detailed task breakdown (tasks.md) specifying acceptance criteria for each phase/subsystem?

---

## Decision Context

**Problem Addressed**:
Specification did not include implementation architecture, technology choices, or concrete implementation sequence. User requested plan specifying Python + Strands.

**Constraints Honored**:
- ✅ Human-in-the-loop: All approval gates, timeout escalation, multi-approver routing preserved
- ✅ Spec-driven: Specs as source of truth maintained; propagation rules unchanged
- ✅ PHRs/ADRs: All decisions auditable via git + PHRs; ADR suggestion made for Strands choice
- ✅ Small, testable changes: 5-phase breakdown with clear completion criteria
- ✅ No auto-bypass: Timeout escalation to manager, never auto-proceed
- ✅ External verification: MCP tools for git, filesystem, code analysis

**Tradeoffs Documented**:
- Strands learning curve vs. native async/await simplicity (learning spike, documentation, examples)
- No centralized database vs. git-based state (acceptable for single-user model; can migrate later)
- Tight 8-week timeline vs. thorough testing (phases allow for integration testing; E2E suite validates)
- Optimistic locking conflict resolution vs. distributed locks (acceptable for rare scenario)

