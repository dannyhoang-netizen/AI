---
id: 2
title: Build SpecKit Agent Specification
stage: spec
date: 2026-01-13
surface: agent
model: Claude Haiku 4.5
feature: speckit-agent
branch: main
user: admin
command: /sp.specify
labels: ["spec","architecture","six-subsystems","human-in-the-loop","async-timing","flexible-budgets"]
links:
  spec: specs/speckit-agent/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/speckit-agent/spec.md
tests:
  - none
---

## Prompt

Proposed AI Agent System (Summary)
Overall Approach

Build the system as a set of modular subsystems orchestrated by a central agent, rather than a single monolithic agent. Each capability is isolated, testable, and auditable, while the orchestrator enforces workflow and human approvals.

Core Capabilities Mapping

1. Automatic Spec Generation
Natural language inputs (structured or unstructured) are normalized into a canonical spec template, then reviewed by a human.

2. Cross-Artifact Consistency Validation
Validate consistency across specs, plans, tasks, code, tests, and historical decisions.

3. Intelligent Change Propagation
Spec changes trigger impact analysis and proposed updates to dependent artifacts (plans, tasks, related specs). No changes are auto-applied without approval.

4. Human-in-the-Loop Integration
Mandatory human approval at key gates: spec approval, conflict resolution, change propagation, and rollback.

5. Decision Rationale Tracking
All decisions and approvals are recorded as Prompt History Records (PHRs) and Architectural Decision Records (ADRs).

6. Rollback Capability
Support soft rollbacks (diff + approval) at the level of spec + all derived artifacts, with the ability to roll back to historical checkpoints.

## Response snapshot

Created comprehensive SpecKit Agent specification (10+ sections) with flexible timing architecture: (1) Async-first design with configurable, resumable time budgets per subsystem (30-600s configurable), (2) Partial completion on timeout with escalation (not auto-bypass), (3) Approval deadlines escalate to manager after 24h (configurable) with no auto-proceed, (4) Timeout handling across all subsystems (Spec Gen, Validation, Propagation, Rollback) with partial results return and human decision point. Multi-approver support with sequential/parallel routing, partial approval with deferral and auto-expiry, validation escalation thresholds with quarantine, and production rollback safeguards (deployment_lock, grace period, 3-role sequential chain). Eight runbooks including async timeout handling and approval escalation.

## Outcome

- ✅ Impact: Specification provides complete blueprint for AI agent system aligned with constitution principles (human-in-the-loop, spec-driven, external verification, auditable decisions)
- 🧪 Tests: none (spec review pending)
- 📁 Files: specs/speckit-agent/spec.md
- 🔁 Next prompts: Human review of spec; create architectural plan; develop explicit tasks; implement subsystems
- 🧠 Reflection: Specification balances automation (intelligent propagation, validation) with human control (mandatory approval gates). Modular architecture enables independent subsystem testing and auditability.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results: pending human review
- Prompt variant: none
- Next experiment: none

