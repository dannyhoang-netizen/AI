# SpecKit Agent Specification

**Feature**: SpecKit Agent  
**Version**: 1.0.0-draft  
**Date**: 2026-01-13  
**Status**: For Review  
**Author**: AI Agent (Human-in-the-Loop)

---

## 1. Executive Summary

SpecKit Agent is a modular AI-driven system that automates Spec-Driven Development (SDD) workflows while maintaining human oversight at critical decision points. The system comprises six orchestrated subsystems that generate, validate, propagate, and track artifact changes across specs, plans, tasks, code, and tests.

**User Promise**: Spec-driven development without manual busywork; intelligent change propagation with full auditability.

---

## 2. Scope and Dependencies

### In Scope
1. **Spec Generation**: Parse natural language requirements → generate canonical specs
2. **Consistency Validation**: Cross-artifact validation (spec↔plan↔tasks↔code↔tests)
3. **Change Propagation**: Detect spec changes → impact analysis → propose downstream updates
4. **Human-in-the-Loop Gates**: Approval workflows for specs, conflicts, propagation, and rollbacks
5. **Decision Tracking**: Capture all human decisions, approvals, and rationale as PHRs/ADRs
6. **Rollback**: Soft rollback capability to historical spec+plan+tasks checkpoints
7. **Audit Trail**: Complete history of changes and decisions via PHRs and version control

### Out of Scope
- Code generation or test generation (human writes code; agent validates against spec)
- Real-time collaboration (single-user agent model; async human input)
- Custom domain-specific languages (uses Markdown specs and YAML configs)
- Integration with external project management tools (internal filesystem + git)
- Performance optimization of deployed code (focuses on development workflow)

### External Dependencies
- **Git**: Source of truth for code and artifacts; version control and rollback mechanism
- **Filesystem**: Persistent storage for specs, plans, tasks, PHRs, and ADRs
- **MCP Tools**: External verification (reading files, running commands)
- **Human User**: Decision authority at all critical gates

### Invariants
- All changes must be human-approved before application
- All decisions must be auditable (captured in PHRs/ADRs)
- Specs are the source of truth; plans and tasks are derived
- No breaking changes without explicit ADR approval
- Rollback must be reversible (commit history preserved in git)

---

## 3. Key Decisions and Rationale

### 3.1 Modular Subsystems vs. Monolithic Agent
**Decision**: Build six independent subsystems orchestrated by a central coordinator, not a single monolithic agent.

**Options Considered**:
- Monolithic agent (single LLM call for all logic)
- Modular subsystems (each subsystem isolated and testable)

**Rationale**:
- Modularity enables independent testing, auditing, and upgrading of each subsystem
- Isolation reduces blast radius of subsystem failures
- Clearer responsibility boundaries align with human oversight
- Each subsystem has explicit inputs/outputs and approval gates

**Tradeoffs**:
- Complexity: More components to orchestrate
- Latency: Multi-step workflows instead of single call
- Benefit: Auditability, testability, and controlled human escalation

---

### 3.2 Soft Rollback with Approval, Not Auto-Rollback
**Decision**: Rollbacks require human approval; no automatic rollback on conflict or error.

**Rationale**:
- Prevents cascading failures due to erroneous rollback logic
- Ensures human retains control over artifact states
- Forces deliberate decision-making about conflicts

---

### 3.3 PHRs and ADRs as Canonical Audit Trail
**Decision**: Every decision, approval, and rationale captured as PHR or ADR; git commits reference PHR IDs.

**Rationale**:
- Establishes single source of truth for "why" decisions were made
- Enables traceability from code changes back to user intent
- Supports rollback justification and impact analysis

---

### 3.4 Specs as Source of Truth, Plans/Tasks as Derived
**Decision**: Specs drive plans and tasks, not vice versa. Changes to specs ripple downstream; plans/tasks do not change specs.

**Rationale**:
- Prevents plan/task drift from original requirements
- Simplifies impact analysis (single direction)
- Enforces spec-first discipline

---

## 4. Timing and Async Architecture

SpecKit Agent employs **flexible, async-first design** to handle complex workloads without rigid timeouts:

**Core Timing Principles**:
- **No auto-bypass on timeout**: Timeout ≠ failure; escalate to human or defer
- **Configurable time budgets**: Each subsystem has configurable, not fixed, deadlines
- **Partial completion**: Operations can complete partially and resume later
- **Async polling**: Long operations run async; UI polls for status; no blocking
- **Human escalation on timeout**: If operation exceeds budget, escalate to approver; never auto-apply

**Time Budget Configuration** (per subsystem):
```yaml
time_budgets:
  spec_generation:
    initial_attempt_budget: 30s  # First attempt timeout (configurable)
    max_retry_budget: 120s  # Total time across retries (configurable)
    partial_completion_threshold: 20s  # If incomplete after 20s, return partial result
    escalate_on_timeout: true  # Escalate to user if exceeds max_retry_budget
  
  consistency_validation:
    per_artifact_budget: 15s  # Per artifact (configurable)
    total_validation_budget: 300s  # Entire validation set (configurable)
    partial_results_ok: true  # Can return partial validation if timeout
    escalate_on_timeout: true
  
  change_propagation:
    impact_analysis_budget: 60s  # Per spec (configurable)
    plan_generation_budget: 120s  # Per downstream artifact (configurable)
    max_propagation_budget: 600s  # Total propagation (configurable)
    escalate_on_timeout: true
  
  human_decision_integration:
    approval_wait_budget: 86400s  # 24 hours (configurable)
    escalate_on_timeout: true  # Escalate to manager after 24h
    retry_interval: 3600s  # Re-prompt every hour (configurable)
  
  rollback_subsystem:
    analysis_budget: 60s  # Rollback impact analysis (configurable)
    no_timeout_for_approval: true  # Rollback approval never times out; requires explicit response
```

**Async Operation Pattern**:
```yaml
async_operation:
  operation_id: string  # Unique identifier for tracking
  status: 'pending' | 'in-progress' | 'partial' | 'complete' | 'timeout' | 'error'
  start_time: ISO8601
  elapsed_time_ms: number
  budget_ms: number
  progress_pct: float  # 0-100
  result?: object  # Partial or complete result
  next_action: string  # What happens next
  approver_escalation?: object  # If timeout, escalate details
```

---

## 4. Interfaces and API Contracts

### 4.1 Spec Generation Subsystem

**Input**:
```yaml
natural_language: string
  # Unstructured or structured user description (requirements, stories, use cases)
  # Example: "Create a user authentication system with email/password login, MFA support, and session tokens"

format_hint?: string
  # Optional: 'unstructured' | 'numbered' | 'template' (default: 'unstructured')

context?: object
  # Optional: related specs, previous decisions, constraints
```

**Output**:
```yaml
spec_draft:
  title: string
  summary: string
  user_story: string
  acceptance_criteria: array<string>
  constraints: array<string>
  dependencies: array<string>  # References to other specs
  open_questions: array<string>  # Ambiguities flagged for human input

status: 'draft' | 'approved' | 'rejected'
generated_at: ISO8601
phr_id: string  # Links to decision PHR
```

**Error Handling**:
- `InvalidInput`: Natural language too vague; request clarification
- `DependencyMissing`: Referenced spec not found; escalate to user
- `ConflictDetected`: New spec conflicts with existing; flag for review
- `GenerationTimeout`: Spec generation exceeded budget; return draft (partial) and allow review/refinement

**Timeout Handling**:
- Partial spec: If timeout during generation, return draft with completed sections marked and incomplete sections flagged
- User review: User can approve partial spec, request completion, or provide refinement guidance
- Resumable: Incomplete spec generation resumes from checkpoint on next attempt
- No auto-discard: Partial specs retained for later completion

**Approval Gate**: Human must review, approve, or request revisions before spec becomes active. Partial spec approval allowed with explicit acknowledgment of incomplete sections.

---

### 4.2 Cross-Artifact Consistency Validation Subsystem

**Validation Scope** (Clarification):
- **Spec-Plan consistency**: Requirements in spec covered by plan sections
- **Plan-Task consistency**: Plan objectives mapped to tasks with acceptance criteria
- **Task-Code consistency**: Task IDs referenced in code commits (via git commit messages)
- **Task-Test consistency**: Tests exist for ≥80% of task acceptance criteria
- **Code-Spec compliance**: Code review flags functions/features not mentioned in spec (potential drift)
- **Validation depth**: 
  - **Shallow**: Spec/plan/task structure, IDs, references (fast, <5s per artifact)
  - **Deep**: Code AST analysis, test coverage, business logic validation (slow, <30s per artifact)
  - Default: **Shallow** per change; **Deep** on demand or pre-deployment

**Validation Frequency** (Clarification):
- **On change**: Run shallow validation when spec/plan/task changes
- **Pre-propagation**: Run shallow validation before propagation recommendation
- **Pre-deployment**: Run deep validation before code deployment (gated by SRE)
- **Periodic**: Run full deep validation weekly (batch, async)
- **Manual**: User can request validation anytime with specified depth
- **Caching**: Validation results cached for 1h per artifact; invalidated on change

**Input**:
```yaml
spec_version: string
plan_version: string
tasks_version: string
code_paths?: array<string>  # Optional: code to validate against spec
test_paths?: array<string>  # Optional: tests to validate against spec
validation_history?: array<object>  # Prior validation attempts (for escalation)
```

**Output**:
```yaml
validation_report:
  is_consistent: boolean
  issues: array<object>
    - severity: 'error' | 'warning' | 'info'
      artifact_type: 'spec' | 'plan' | 'task' | 'code' | 'test'
      description: string
      affected_lines?: array<number>
      suggested_fix?: string
      bypass_reason?: string  # If user provided validation_exception
  
  coverage_analysis:
    spec_requirements_met: float  # % of spec requirements covered by tasks
    task_coverage_by_code: float  # % of tasks tested

  escalation_status?: object
    failure_count: number  # Consecutive validation failures for this artifact
    threshold_reached: boolean  # If failure_count >= escalation threshold
    escalation_level: 'first' | 'second' | 'critical'  # Escalation stage
    notification_sent_to: array<string>  # ['tech-lead'] if threshold reached

status: 'passed' | 'failed' | 'warnings' | 'bypassed' | 'quarantined'
generated_at: ISO8601
phr_id: string
```

**Validation Bypass Mechanism**:
```yaml
validation_exception:
  reason: string  # Why validation is being bypassed
  exception_id: string  # Unique identifier
  approved_by: string  # Approver role
  expires_at?: ISO8601  # Optional expiry; null = indefinite
  artifacts_affected: array<string>
```

**Escalation Strategy**:
- **Failure Count**: Track consecutive failures for same artifact
- **Threshold 1 (2 failures)**: Alert user with remediation suggestions
- **Threshold 2 (3 failures)**: Escalate to tech-lead; mark artifact as `warning`
- **Threshold 3 (4+ failures)**: Mark artifact as `quarantined`; require explicit ADR and `validation_exception` to bypass
- **No auto-disable**: Manual intervention required for each bypass

**Bypass Impact on Propagation** (Clarification):
- **Validation bypass**: If artifact is bypassed (validation_exception approved), system **flags the propagation step** as `bypassed_validation`
- **Propagation continues**: Bypass does not block propagation; dependent steps proceed but carry the `bypassed_validation` flag
- **Audit trail**: All bypassed steps logged with reason and tech-lead approval in PHR/ADR
- **Code changes affected**: If code/test paths skipped validation, developer must manually verify compliance (system flags as risk)
- **Bypass limit**: Maximum **3 active bypasses per artifact per release**; 4th bypass requires release-level ADR and CTO approval
- **Bypass expiry**: validation_exception expires after configured window (30 days default); expired bypass requires re-validation and new exception

**Error Handling**:
- `SpecNotFound`: Referenced spec missing
- `ValidationFailed`: Critical inconsistencies detected; halt propagation until resolved or bypassed
- `ParseError`: Artifact format invalid
- `QuarantinedArtifact`: Artifact has exceeded escalation threshold; require ADR + validation_exception
- `BypassExpired`: validation_exception expired; re-validate required
- `ValidationTimeout`: Validation exceeded budget; return partial results and escalate

**Timeout Handling**:
- Partial completion: If validation exceeds budget on any artifact, return results for completed artifacts
- Incomplete artifacts: Mark with `timeout_incomplete` status; queue for later completion
- Escalation: Alert user of partial results; allow approval to proceed with incomplete validation or wait for completion
- Resumable: Incomplete validation can resume from checkpoint; no data loss

**Approval Gate**: On failures, human must approve remediation, reject changes, or create validation_exception. On timeout with partial results, human decides to proceed or wait. On quarantine, require ADR justification.

---

### 4.3 Change Propagation Subsystem

**Input**:
```yaml
spec_id: string
old_spec_version: string
new_spec_version: string
change_type: 'added' | 'modified' | 'removed'  # Which requirement changed
affected_areas: array<string>  # e.g., ['acceptance_criteria', 'constraints']
deployment_status?: 'pre-deployment' | 'deployed' | 'production'  # Affects approval chain
```

**Output**:
```yaml
impact_analysis:
  downstream_artifacts:
    - artifact_type: 'plan' | 'task'
      artifact_id: string
      status: 'compatible' | 'requires_update' | 'needs_review'
      rationale: string
      proposed_changes?: object  # Diff or update suggestions
  
  dependent_specs:
    - spec_id: string
      status: 'affected' | 'not_affected'
      reason: string

propagation_plan:
  - step: number
    action: string
    artifact_id: string
    reason: string
    requires_approval: boolean
    approval_chain:
      - approver_role: 'architect' | 'tech-lead' | 'on-call-sre' | 'security-reviewer'
        sequential: boolean  # If false, approval can be parallel with other independent steps
        optional: boolean  # If true, step can be approved or deferred
    status: 'pending' | 'approved' | 'deferred' | 'rejected'
    approved_by?: array<string>  # List of approver roles who approved
    deferred_until?: ISO8601  # If deferred, when to re-prompt

estimated_impact: 'low' | 'medium' | 'high'
generated_at: ISO8601
phr_id: string
```

**Partial Approval Support**:
```yaml
partial_approval:
  approved_steps: array<number>  # Step IDs approved by user
  deferred_steps: array<number>  # Step IDs deferred for later
  auto_expiry_days?: number  # Deferred approvals expire after N days (null = indefinite)
  next_review_date: ISO8601  # When to re-prompt for deferred steps
```

**Error Handling**:
- `NoDownstreamArtifacts`: No derived artifacts; confirm and finalize
- `CircularDependency`: Cyclic reference detected; escalate to user
- `HighImpact`: Changes affect >3 specs; require explicit user confirmation
- `TimeoutPartial`: Impact analysis exceeded budget; return partial analysis and escalate
- `PropagationTimeout`: Propagation exceeded total budget; pause at current step and escalate

**Timeout Handling**:
- Impact analysis timeout: Return partial results (analyzed specs + pending specs); escalate for decision
- Propagation timeout: Pause at current step; create checkpoint; escalate for approval to resume or skip remaining steps
- No auto-skip: Unapplied steps remain in queue until explicit user approval or timeout escalation decision

**Approval Gate**: Human reviews impact analysis and approves propagation plan before applying. Partial approval of individual steps supported. On timeout, escalation prevents auto-bypass.

---

### 4.4 Human Decision Integration Subsystem

**Input**:
```yaml
decision_type: 'approve_spec' | 'approve_changes' | 'resolve_conflict' | 'rollback' | 'skip_propagation' | 'partial_approval' | 'validation_exception'
artifact_id: string
artifact_version: string
context?: object  # Reason, notes, alternatives considered
user_choice: string  # Approval/rejection/alternative selection

# Multi-approver support
approver:
  role: 'architect' | 'tech-lead' | 'on-call-sre' | 'security-reviewer'  # Role of approver
  user_id: string  # Unique identifier of approver
  approval_order?: number  # Sequential order (1=first, 2=second, etc.)

# Partial approval support
partial_approval_choice?: object
  approved_step_ids: array<number>
  deferred_step_ids: array<number>
  auto_expiry_days?: number

# Validation exception support
validation_exception?: object
  reason: string
  exception_type: 'known-issue' | 'breaking-change' | 'intentional-bypass' | 'other'
  mitigation_plan?: string
```

**Output**:
```yaml
decision_record:
  decision_id: string  # Unique identifier
  type: string
  artifact_id: string
  approver_role: string  # Which role approved (enables multi-approver tracking)
  user_choice: string
  rationale: string
  timestamp: ISO8601
  approval_status: 'approved' | 'rejected' | 'deferred' | 'escalated'
  
  partial_approval_record?: object
    approved_steps: array<number>
    deferred_steps: array<number>
    deferral_expires_at?: ISO8601
  
  validation_exception_record?: object
    exception_id: string
    reason: string
    expires_at?: ISO8601
  
  sequential_approval_status?: object
    role_approvals: array<object>
      - role: string
        approved: boolean
        approved_at?: ISO8601
        approver_id: string
  
  phr_created: boolean  # PHR for this decision
  adr_created?: boolean  # ADR if significant architectural decision
  
next_step: string  # What happens next
```

**Multi-Approver Routing Rules**:
- **Sequential (default)**: Approvals must happen in order (architect → tech-lead → on-call-sre)
- **Parallel (for independent steps)**: Roles with sequential=false can approve concurrently
- **Role-based routing**: Decision type determines which roles must approve
  - `approve_spec` → architect
  - `approve_changes` → tech-lead (+ architect if high-impact)
  - `validation_exception` → tech-lead + security-reviewer (parallel)
  - `rollback` (production) → on-call-sre + architect (sequential)

**Partial Approval and Deferred Steps** (Clarifications):
- **Deferred step definition**: Approver explicitly defers a step (not approval, not rejection)
- **Sequential constraint**: If step N is deferred, step N+1 **cannot proceed** until step N is approved or explicitly skipped
  - Example: If architect defers step 2, tech-lead cannot proceed to step 3 until architect approves step 2 or escalates
- **Deferred step expiration**: 
  - On auto-expiry (e.g., `auto_expiry_days: 1`), system **auto-escalates** to approver's manager (not auto-reject)
  - Manager can: approve deferred step, reassign, or explicitly reject
  - If manager action: deferred step moves to approved/rejected; subsequent steps unblock
  - If no manager response after extended window (48h default), mark step as **requires_user_override** and escalate higher
- **Partial approval example**:
  1. Propagation plan: [Step1-plan_update, Step2-task_update, Step3-consistency_check]
  2. Architect approves Step 1
  3. Architect defers Step 2 (task update) until tomorrow
  4. System does NOT apply Step 3 (consistency check) until Step 2 resolved
  5. Next day: Architect reviews Step 2; approves or requests modification
  6. Step 2 approved → Step 3 automatically proceeds (no re-prompt needed unless changes affect it)

**Error Handling**:
- `InvalidChoice`: User choice not in allowed options
- `MissingRationale`: Rationale required for certain decision types
- `InvalidApprover`: User role not authorized for this decision type
- `ApprovalSequenceViolated`: Sequential approval step skipped
- `Timeout`: User did not respond within budget; escalate (not auto-bypass)
- `TimeoutEscalation`: Escalate to approver's manager after repeated timeouts
- `DeferralExpired`: Deferred approval window closed; re-validate required

**Timeout Handling (Not Auto-Bypass)**:
- **Initial timeout**: After `approval_wait_budget` (default 24h), agent escalates to approver's manager
- **Escalation action**: Send alert to manager; mark decision as `escalated`; do not auto-approve
- **Re-prompt interval**: Agent re-prompts approver every `retry_interval` (default 1h) until response or manager override
- **Manager override**: Manager can approve on behalf of approver, or defer to another approver
- **Audit trail**: All timeout escalations logged in PHR with reason and resolution

**Approval Gate**: All decisions are logged with approver role; decisions affecting architecture create ADRs. Multi-approver decisions tracked with sequential/parallel status.

---

### 4.5 Decision Rationale Tracking Subsystem

**Input**:
```yaml
phr_template: object  # From .specify/templates/phr-template.prompt.md
adr_template?: object  # From history/adr/ if available

decision_metadata:
  stage: 'constitution' | 'spec' | 'plan' | 'tasks' | 'red' | 'green' | 'refactor'
  feature_name?: string
  user_input: string  # Full verbatim prompt
  ai_response: string  # Key output (not truncated)
  files_changed: array<string>
  tests_added?: array<string>
```

**Output**:
```yaml
phr_created:
  phr_id: string
  path: string  # history/prompts/[feature|general|constitution]/[ID]-[slug].[stage].prompt.md
  validated: boolean

adr_suggested?: boolean
adr_suggestion?: string  # Formatted suggestion text if significant decision detected

artifacts_created: array<string>
generated_at: ISO8601
```

**Error Handling**:
- `NoTemplateFound`: PHR template missing
- `DuplicatePHR`: PHR already exists for this decision
- `FileSystemError`: Cannot write to history/prompts/

---

### 4.6 Rollback Subsystem

**Input**:
```yaml
rollback_type: 'soft' | 'hard'  # soft=diff+approval, hard=revert to git commit
target_checkpoint: string  # Spec version, date, or git commit hash
scope: 'spec_only' | 'spec_plan_tasks' | 'full_feature'  # What to rollback
reason: string  # Why rollback is needed
deployment_status: 'pre-deployment' | 'deployed' | 'production'  # Affects approval chain
```

**Output**:
```yaml
rollback_plan:
  - step: number
    action: string
    file_path: string
    operation: 'revert' | 'modify' | 'delete' | 'create'
    diff?: string  # For review
    requires_approval: boolean
    approval_chain:
      - approver_role: 'architect'  # Standard
      - approver_role: 'on-call-sre'  # Required for production rollback
      - approver_role: 'tech-lead'  # Secondary for production
    approval_chain_type: 'sequential'  # For production rollback

estimated_scope: object
  files_affected: number
  lines_changed: number
  dependent_artifacts_affected: array<string>

production_rollback_safeguards?: object
  deployment_lock_check: boolean  # Is deployment_lock set on affected specs?
  grace_period_active: boolean  # Within 7 days of deployment?
  grace_period_expires_at?: ISO8601
  code_deployment_required: boolean  # Will code need redeployment?
  
reversibility_check: boolean  # Can this rollback be undone?
generated_at: ISO8601
phr_id: string
```

**Production Rollback Safeguards**:
- **Deployment Lock**: If `deployment_lock: true` set on spec, any propagation changes post-deployment require additional approval (on-call-sre + architect sequential)
- **Grace Period**: Specs cannot be fully deleted within 7 days of code deployment; forces reconsideration of rollback
- **Separate Approval Chain**: Production rollback requires:
  1. Architect approves (evaluates impact on spec/plan/tasks)
  2. On-call SRE approves (evaluates deployment risk)
  3. Tech-lead approves (evaluates code revert requirements)
  - All three must approve (sequential) for production rollback to proceed
- **Code Redeployment**: Agent flags which code changes require revert; human must manually redeploy (no auto-deploy)

**Hard Rollback with CI/CD Verification** (Clarification):
- **Hard rollback**: Revert git commit of spec/plan/tasks
- **Code revert**: Human must identify corresponding code commit and revert manually
- **CI/CD checks**: After code revert, manual CI/CD pipeline run is **mandatory**:
  - Tests must pass (>95% pass rate)
  - Linting/code quality checks pass
  - Security scan passes (no new vulnerabilities introduced)
  - Deployment artifact builds successfully
- **Verification gate**: On-call SRE must approve CI/CD results before final deployment approval
- **Rollback failure**: If CI/CD fails post-revert, escalate to engineering manager; do not deploy

**Soft Rollback with Multi-Artifact Priority** (Clarification):
- **Soft rollback scope**: Multiple artifacts (spec, plan, tasks) may need rollback
- **Priority order** (if rollback is partial):
  1. **Spec first**: Always rollback spec before plan/tasks (source of truth)
  2. **Plan second**: Rollback plan after spec is reverted
  3. **Tasks third**: Rollback tasks last (once spec/plan are stable)
- **Atomic application**: All three must succeed or none apply (no partial soft rollbacks)
- **If partial failure**: Escalate; offer alternatives (manual revert of some artifacts)

**Deployment Lock Enforcement**:
```yaml
deployment_lock:
  enabled: boolean  # If true, locks spec from breaking changes
  locked_since: ISO8601
  locked_until?: ISO8601  # Optional grace period end date
  reason: string  # Why lock is set
```

**Error Handling**:
- `CheckpointNotFound`: Requested checkpoint not in history
- `IrreversibleChange`: Rollback would lose unversioned data; escalate
- `DependentChanges`: Other features depend on current state; confirm scope
- `PartialRollback`: Cannot rollback some artifacts; offer alternatives
- `DeploymentLocked`: Cannot rollback; deployment lock active; contact on-call SRE
- `GracePeriodActive`: Rollback within 7 days of deployment; requires separate approval chain
- `ProductionRollbackDenied`: Missing on-call-sre or architect approval for production rollback
- `RollbackAnalysisTimeout`: Impact analysis exceeded budget; return partial analysis and escalate

**Timeout Handling**:
- Rollback approval: Never times out; requires explicit approval (no deadline pressure)
- Rollback analysis: If impact analysis exceeds budget, return partial results and escalate for decision
- Checkpoint generation: Checkpoints created with or without timeout; no auto-expiry of checkpoints
- Manual intervention: All rollback operations require explicit human decision; no auto-proceed on timeout

**Approval Gate**: 
- Pre-deployment: Human reviews rollback plan and confirms scope (no deadline)
- Production: Requires sequential approval from architect, on-call-sre, and tech-lead. All must sign off before execution (no timeout pressure; escalate only if analysis incomplete)

---

## 5. Non-Functional Requirements and Budgets

### 5.1 Performance
- **Spec generation latency**: <30s initial attempt (configurable); resumable on timeout
- **Consistency validation**: <15s per artifact (configurable); partial results ok on timeout
- **Impact analysis**: <60s per spec (configurable); partial analysis escalates on timeout
- **Decision approval wait**: No deadline (24h default escalation; configurable); approvers have indefinite response time
- **No blocking**: All long operations run async with polling; UI remains responsive
- **Graceful degradation**: On timeout, return partial results and escalate; never auto-bypass core logic
- **Configurable budgets**: All time budgets are operator-configurable per subsystem and operation type

### 5.2 Reliability
- **99% uptime**: Agent restarts safely; no state loss due to git + filesystem persistence
- **Atomicity**: Spec+plan+tasks updates are atomic (all succeed or all fail)
- **Conflict Recovery**: On conflict, automatically revert to last consistent state and escalate
- **Error Budget**: Permit up to 1% of propagation suggestions to have minor inaccuracies; human approval catches these
- **Scaling to 100s of specs**: Lazy loading, incremental validation, caching; no bulk re-validation on single change
- **Failover**: If agent crashes mid-operation, checkpoint saved; operation resumes from checkpoint on restart
- **Alert Retry Strategy**: 
  - Alerts sent at thresholds (high-impact >5 specs, validation failure, timeout >24h)
  - Retry interval: 1h default (configurable)
  - Retry backoff: exponential (1h → 2h → 4h → 8h) up to 48h max
  - Manager escalation: If no human response after 48h, escalate to manager
  - Alert suppression: User can defer alerts up to 24h (once per alert type)

### 5.3 Security
- **No Secrets in Artifacts**: PHRs/ADRs/specs never contain credentials; reference `.env` or external vaults
- **Audit Trail**: All changes must be traceable to a user decision (via PHR)
- **Access Control**: Specs treated as source code (git permissions apply)
- **No Unapproved Auto-Changes**: Spec changes never auto-apply to plans/tasks without explicit human approval

### 5.4 Auditability
- **Complete History**: Every change backed by a git commit and PHR
- **Traceability**: Code changes can be traced back to spec via task IDs and ADRs
- **Reversibility**: All soft rollbacks preserve commit history (git reset, never force-push without audit)
- **Decision Rationale**: Every approval recorded with user reasoning in PHR

### 5.5 Cost (if cloud-hosted)
- **Prioritize batch operations**: Use batch LLM calls for validation to reduce API costs
- **Cache specs and plans**: Avoid regenerating identical artifacts
- **Limit propagation depth**: Warn if change propagation affects >5 specs

---

## 6. Data Management and Migration

### 6.1 Source of Truth
- **Specs**: Filesystem + git (`.specs/<feature>/spec.md`)
- **Plans**: Derived from specs; filesystem + git (`.specs/<feature>/plan.md`)
- **Tasks**: Derived from plans; filesystem + git (`.specs/<feature>/tasks.md`)
- **Decisions**: PHRs (`history/prompts/<route>/<ID>-<slug>.<stage>.prompt.md`)
- **Architecture**: ADRs (`history/adr/<ID>-<title>.adr.md`)
- **Code**: Git repository (external verification source)

### 6.2 Schema Evolution
- **Spec schema**: Markdown with YAML frontmatter (extensible; new fields added as optional)
- **Backward compatibility**: Agent can parse v1.0-v2.0 specs; warns on deprecated fields
- **Migration strategy**: Auto-migrate old specs on first load; human reviews migration diff
- **Migration safety** (Clarification):
  - Migrations validated against PHR/ADR to ensure intent preserved
  - Rollback migration testing: All migrations tested in reverse; rollback validated
  - Failed migration: Revert to original spec; escalate to architect; manual migration on approval

### 6.3 Data Retention and Purge Policy
- **Indefinite retention**: All PHRs and ADRs preserved; git history is append-only
- **Specs/plans/tasks**: Retained indefinitely; can be archived if feature deprecated
- **Archive policy**: Specs marked as `deprecated` auto-archived after 180 days (configurable); can be recovered
- **Purge policy**: Only explicitly marked specs purged; requires CTO approval + 30-day notice in ADR
- **No silent deletion**: All deletes logged in PHR with reason and approver
- **Storage monitoring**: Alert if spec repository exceeds 10GB (configurable threshold)
- **Cleanup**: Archived specs retained in git but not indexed; reduces working set size

### 6.4 Rollback and Recovery
- **Soft rollback**: Diff shown to user; upon approval, spec reverted and git commit created
- **Hard rollback**: Revert to specific git commit; all downstream artifacts regenerated
- **Conflict resolution**: On concurrent changes, require user to choose branch (spec-driven merge)

---

## 7. Operational Readiness

### 7.1 Observability
**Logs**:
- All subsystem invocations logged with inputs/outputs
- Approval gates logged with user ID, timestamp, decision
- Error conditions logged with stack trace and context

**Metrics**:
- Spec generation success rate (%)
- Consistency validation pass rate (%)
- Propagation suggestion accuracy (% approved by user)
- Mean time to approval (hours)
- Rollback frequency (per month)

**Traces**:
- Change propagation flow traced end-to-end (spec → plan → task update)
- PHR creation traced with artifact IDs and user decisions

### 7.2 Alerting
- **Validation failure**: Alert user if consistency check fails; block deployment until resolved
- **High-impact propagation**: Alert if change affects >5 specs
- **Approval timeout**: Alert if user approval pending >24 hours
- **Rollback required**: Alert if conflict detected during propagation

### 7.3 Runbooks

**Runbook 1: Resolve Consistency Conflict**
1. Run validation subsystem
2. Review conflict report
3. Decide: update spec, update plan, or split into multiple specs
4. Human approves decision
5. Re-run validation; confirm pass
6. Create ADR if decision is architectural

**Runbook 2: Handle Continuous Validation Failures**
1. Artifact fails validation (1st failure): Alert user with suggested fix
2. Artifact fails validation again (2nd failure): Send alert + escalate to tech-lead
3. Artifact fails validation again (3rd failure): Mark as `quarantined`; require ADR + `validation_exception` to bypass
4. If user provides `validation_exception`: Record reason, expiry date, and artifacts affected
5. If validation_exception expires: Re-validate; if still failing, escalate again
6. Tech-lead may approve bypass with mitigation plan documented in ADR
7. Once bypassed, continue propagation with `validation_exception` flag

**Runbook 3: Rollback a Spec (Pre-Deployment)**
1. User requests rollback with reason
2. Agent analyzes impact (which plans/tasks affected)
3. Agent proposes rollback plan (architect approval chain)
4. Architect reviews scope and approves
5. Agent reverts spec via git; regenerates plans/tasks
6. Human reviews regenerated artifacts
7. PHR created capturing reason and approvals

**Runbook 4: Rollback a Spec (Production)**
1. User requests production rollback with critical reason
2. Agent checks `deployment_lock` status and grace period
3. If within grace period OR lock active: Escalate requiring separate approval chain
4. If lock active: Agent requires architect + on-call-sre approval (sequential)
5. Architect evaluates spec/plan/task impact; approves if acceptable
6. On-call-SRE evaluates deployment/infrastructure impact; approves if safe
7. Tech-lead evaluates code revert requirements; approves if feasible
8. All three must approve; agent flags code changes needing manual redeployment
9. PHR + ADR created documenting reason, approvals, and mitigation

**Runbook 5: Propagate Breaking Change**
1. User modifies spec in breaking way (e.g., removes requirement)
2. Propagation subsystem detects high impact
3. Agent escalates to user with impact analysis
4. User decides: force propagation, split into separate feature, or revert change
5. If force: All dependent artifacts marked for human review; tech-lead approval required
6. If split: New spec created; original reverted; ADR created
7. If revert: Spec change undone; ADR created documenting decision

**Runbook 6: Approve Propagation Steps Partially**
1. Agent generates propagation plan with multiple steps (e.g., plan update, task update, consistency check)
2. Tech-lead reviews and approves 1st step (plan update)
3. Tech-lead defers 2nd step (task update) until tomorrow with `auto_expiry_days: 1`
4. Agent applies approved step; marks deferred step as `pending`
5. Next day: Agent re-prompts tech-lead for deferred step
6. If not approved by expiry: Deferred step auto-rejected; escalate if critical
7. Once all steps approved or rejected: Propagation completes or halts

**Runbook 7: Handle Async Operation Timeout**
1. Operation (e.g., impact analysis, validation) starts with configurable time budget
2. Operation runs async; UI polls for status every 5 seconds
3. If operation completes within budget: Return full results; proceed normally
4. If operation approaches budget threshold (e.g., 80% elapsed): Return partial results available so far
5. If operation exceeds budget: Mark as `timeout` with partial results; escalate to approver
6. Approver reviews partial results and decides:
   - Approve: Proceed with partial results (e.g., validate what completed)
   - Defer: Resume operation later from checkpoint with extended budget
   - Retry: Retry operation with increased time budget
7. No auto-bypass: Approver must explicitly choose; decision logged in PHR

**Runbook 8: Escalate Approval Timeout to Manager**
1. Approver receives approval request (e.g., tech-lead for plan update)
2. Agent waits for approval up to `approval_wait_budget` (default 24h; configurable)
3. At 1h, 6h, 12h, 24h marks: Agent sends reminders (configurable intervals)
4. If no response after 24h: Agent escalates to approver's manager
5. Manager receives escalation notice; can:
   - Approve on behalf of approver
   - Assign to different approver
   - Extend deadline for current approver
6. If manager extends deadline: Escalation cancelled; approver gets extended window
7. Escalation logged in PHR; no auto-bypass; always requires human decision

**Runbook 9: Handle Concurrent Approvals (Race Condition Prevention)**
1. Multiple approvers for same decision type (e.g., two architects reviewing spec)
2. First approver approves step; system marks as `approved` with `approved_by: [approver1]` and timestamp
3. Second approver simultaneously approves same step
4. System detects concurrent approval attempts via optimistic locking (git commit comparison)
5. **Resolution options**:
   - **Sequential lock**: If sequential approval required, only first approval counts; second approver sees "already approved" and can revoke approval if needed
   - **Parallel approval**: If parallel allowed, both approvals counted; decision marked as `multi-approved`
   - **Conflict**: If outcomes differ (one approves, one rejects), escalate to manager with "approval conflict" flag
6. All concurrent attempts logged in PHR with full audit trail
7. No silent override; system always shows conflicting approvals to user

**Runbook 10: Resolve Spec Merge Conflict (Circular Dependency)**
1. Two specs reference each other (circular dependency detected during validation)
2. System detects cycle: Spec A → Spec B → Spec A
3. **Visualization**: System generates dependency graph highlighting cycle to user
4. **Resolution options**:
   1. **Split**: Create intermediate spec C; A → C, C → B (breaks cycle)
   2. **Consolidate**: Merge A and B into single spec (removes cycle)
   3. **Remove reference**: One spec removes reference to other (asymmetric dependency)
   4. **ADR override**: Document circular dependency as intentional; ADR approves with mitigation plan
5. Architect reviews and chooses option; agent applies (split/consolidate/remove)
6. If ADR override: Document risk and monitoring strategy in ADR
7. Re-run validation; confirm cycle eliminated

### 7.4 Deployment and Rollback Strategies
- **Git-based**: All changes are git commits; deployment triggers test run on code
- **Feature flags**: Specs can include feature flags; plans/tasks reference them
- **Blue-green deployment**: Old and new specs coexist; switchover via plan/task approval
- **Rollback**: Revert git commit; regenerate plan/tasks; human approves; deploy

---

## 8. Evaluation and Validation

### 8.1 Definition of Done
- ✅ All six subsystems implemented and tested
- ✅ Approval gates enforce human review (no auto-changes)
- ✅ PHRs created for every user interaction
- ✅ ADRs suggested for significant decisions
- ✅ Rollback capability verified (soft and hard)
- ✅ Cross-artifact consistency validation passes
- ✅ Change propagation impact analysis accurate (validated against manual review)
- ✅ Audit trail complete (git + PHRs trace all decisions)
- ✅ Error handling covers all subsystem failure modes
- ✅ Performance budgets met (spec gen <10s, validation <5s, etc.)

### 8.2 Acceptance Criteria
1. **Spec generation**: Natural language → valid spec draft → human approves in <5 min
2. **Consistency validation**: Catches >95% of spec-plan-task inconsistencies; escalation threshold enforced (3 failures = quarantine)
3. **Propagation**: Suggests correct downstream updates with >90% accuracy; partial approval tracked and deferred correctly
4. **Human gates**: All architectural changes require explicit human approval (0% bypass); multi-approver routing enforced
5. **Partial approval**: Deferred steps correctly tracked; auto-expiry enforced; escalation on expiry
6. **Audit trail**: All changes traceable to PHR and git commit; approver roles recorded for multi-approver decisions
7. **Validation bypass**: validation_exception created with reason and expiry; quarantine enforced on threshold
8. **Production rollback**: Deployment lock enforced; grace period enforced; on-call-sre + architect approval required
9. **Rollback**: Any checkpoint rollbackable; no data loss; git history preserved; production rollback requires separate approval chain

### 8.3 Test Strategy
- **Unit tests**: Each subsystem tested independently (mocked inputs/outputs)
- **Integration tests**: Subsystems orchestrated; end-to-end workflows tested
- **Human-in-the-loop tests**: Simulated user approvals; validate gate enforcement
- **Regression tests**: Rollback scenarios; no state corruption
- **Acceptance tests**: Run against real specs/plans/tasks; human validates output

---

## 9. Risk Analysis and Mitigation

### Risk 1: Propagation Creates Inconsistent Downstream Artifacts
**Severity**: High | **Blast Radius**: All dependent specs/plans/tasks  
**Mitigation**:
- Re-run consistency validation after every propagation
- Human approves each propagation step (multi-approver routing enforced)
- On failure, auto-rollback and escalate
- Validation escalation threshold prevents repeated failures
- Maintain git history for full auditability

### Risk 2: Loss of Decision Rationale if PHRs Not Created
**Severity**: Medium | **Blast Radius**: Future feature maintenance  
**Mitigation**:
- PHR creation is mandatory gate (no approval without PHR)
- Audit trail verification (every git commit references PHR ID)
- Alerts on failed PHR creation
- Approver roles recorded for multi-approver decisions

### Risk 3: Spec-Plan-Task Circular Dependencies Lead to Deadlock
**Severity**: Medium | **Blast Radius**: Propagation workflow halts  
**Mitigation**:
- Cycle detection in dependency graph during propagation
- Escalate to user with visualization of cycle
- Enforce acyclic graph invariant in validation

### Risk 4: User Approves Breaking Change Without Understanding Impact
**Severity**: High | **Blast Radius**: Large scale code rework  
**Mitigation**:
- Impact analysis always shown before approval
- Require explicit confirmation for high-impact changes (>5 artifacts)
- Grace period: 7 days for production rollback; no deletion within grace period
- Deployment lock enforces separate approval chain for post-deployment changes
- Rollback available within grace period with architect + on-call-sre approval

### Risk 5: Production Rollback Without Adequate Oversight
**Severity**: High | **Blast Radius**: Production downtime or data loss  
**Mitigation**:
- Deployment lock set on specs post-deployment
- Grace period enforced (no deletion within 7 days)
- Separate approval chain required: architect + on-call-sre + tech-lead (sequential)
- Code redeployment flagged; no auto-deploy
- Escalation to on-call SRE if grace period or lock violation

### Risk 6: Approver Overload from Multi-Approver Decisions
**Severity**: Medium | **Blast Radius**: Approval latency  
**Mitigation**:
- Sequential vs. parallel routing: Independent steps approve in parallel
- Partial approval support: Defer non-critical steps
- Auto-expiry on deferred approvals (configurable, default 24 hours)
- Tech-lead can override if business urgency

### Risk 7: Validation Escalation Spiral (Continuous Failures)
**Severity**: Medium | **Blast Radius**: Spec quarantine; propagation halted  
**Mitigation**:
- Escalation threshold (3 failures) with clear escalation levels
- validation_exception mechanism with reason + expiry
- Manual intervention required (no auto-disable)
- Tech-lead approval for exception; mitigation plan documented in ADR
- Alerts sent at each threshold

### Risk 8: Performance Degradation as Project Scales (100s of specs)
**Severity**: Medium | **Blast Radius**: Developer velocity  
**Mitigation**:
- Lazy loading of specs (load on-demand, not all at once)
- Incremental consistency validation (only changed artifacts)
- Caching of impact analysis results
- Batch operations for propagation
- Deferred approvals reduce approval latency at scale

### Risk 9: Race Conditions in Concurrent Approvals
**Severity**: High | **Blast Radius**: Approval conflict; incorrect decision recorded  
**Mitigation**:
- Optimistic locking: Use git commit hash as version; reject concurrent writes
- Sequential approval enforcement: If sequential=true, lock step from second approver until first completes
- Conflict detection: System detects simultaneous approvals; escalates to manager with full audit trail
- Runbook 9: Detailed steps for concurrent approval resolution (no silent override)
- Timeout on lock: If lock held >30min, escalate and break lock

### Risk 10: Agent Failover During Propagation or Rollback
**Severity**: High | **Blast Radius**: Partial state changes; spec/code inconsistency  
**Mitigation**:
- Checkpointing: Before each step, save state to git (commit "checkpoint: step 5 of 10")
- Resume on restart: On agent restart, detect last checkpoint and resume from next step
- Idempotency: All operations idempotent; re-running completed step is safe
- Verification: After resume, re-run consistency validation before final commit
- Escalation: If resume detects inconsistency, escalate to on-call SRE with full state dump

### Risk 11: Spec Merge Conflicts (Circular Dependencies)
**Severity**: Medium | **Blast Radius**: Propagation halted; validation fails  
**Mitigation**:
- Cycle detection: Run during validation; visualize cycle to user
- Resolution options: Split, consolidate, remove reference, or ADR override (Runbook 10)
- ADR requirement: If intentional circular dep, document risk and mitigation in ADR
- Manual enforcement: User must choose resolution; system applies atomically
- Test post-merge: Re-run validation to confirm cycle eliminated

---

## 9a. Flexible Timing and Async Architecture

**Time Budget Philosophy**:
- Avoid rigid deadlines on core logic (specs, validation, rollback decisions)
- All time budgets are configurable; operators tune per workload and environment
- Timeout is an event, not a failure; escalate to human instead of auto-bypass
- Partial completion permitted; operations resumable from checkpoints
- Approval deadlines escalate to management, never auto-proceed

**Timeout Escalation (Not Auto-Bypass)**:
- **Operation timeout**: If analysis/validation/generation exceeds budget, return partial results
- **Human decision**: Approver reviews partial results and chooses: proceed, defer, or retry
- **Approval timeout**: If approver unresponsive after configurable window (24h default), escalate to manager
- **Manager decision**: Manager approves on behalf, reassigns, or extends deadline
- **Audit**: All timeouts logged in PHR; no silent bypass; every escalation requires human action

---

## 10. Conclusion

SpecKit Agent enables spec-driven development at scale with human oversight at every critical gate. By treating specs as the source of truth and propagating changes intelligently, the system reduces manual busywork while maintaining auditability and human control.

**Next Steps**:
1. Human review of this spec; request clarifications or changes
2. Create architectural plan detailing subsystem interactions
3. Create explicit tasks with acceptance criteria for each subsystem
4. Begin test-driven implementation (red-green-refactor)

---

**Approval Status**: Pending human review  
**Questions for Reviewer**:
- Are the six subsystems scoped correctly?
- Is the approval gate strategy adequate?
- Should we add additional NFRs (cost, performance)?
- Are there risks or dependencies missed?

