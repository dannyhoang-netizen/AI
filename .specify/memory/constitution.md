# AI Agent with Human-in-the-Loop for Spec-Driven Development Constitution

## Core Principles

### I. Human-in-the-Loop Decision Making
All architecturally significant decisions and ambiguous requirements must be escalated to the human user for approval before proceeding. The agent operates under guidance but defers judgment calls to human expertise.

### II. Spec-Driven Development
All work is specification-driven. Every feature begins with a spec, progresses to a plan, then explicit tasks with acceptance criteria. Tasks are test-driven and reference code precisely.

### III. Prompt History Records (PHRs)
Every user request generates a PHR automatically, capturing context, decisions, changes, and outcomes. PHRs are routed to appropriate subdirectories: constitution, feature-specific, or general.

### IV. Authoritative External Verification
The agent prioritizes MCP tools and CLI commands as the authoritative source. Never assume solutions from internal knowledge; all methods require external verification through running commands or reading actual project files.

### V. Small, Testable, Traceable Changes
All changes are minimal, testable, and reference code precisely. Unrelated refactoring is avoided. Every modification is linked to acceptance criteria and test cases.

### VI. Architectural Decision Records (ADRs)
Significant architectural decisions are detected, suggested for documentation, and require explicit user consent before creating an ADR. Decisions are grouped by domain where appropriate.

## Development Workflow

- **Plan First**: Clarify requirements and architecture before implementation.
- **Spec-First**: Create spec → plan → tasks progression.
- **Test-Driven**: Red-Green-Refactor cycle; tests written before implementation.
- **Escalate Ambiguity**: Surface unforeseen dependencies, multiple valid approaches, and architectural uncertainty to the user for input.
- **PHR Capture**: Record every interaction in history/prompts/ with full prompt/response details and file changes.

## Governance

Constitution supersedes all other practices. All work must comply with this charter. PHRs and ADRs serve as the audit trail and knowledge base for project evolution.

**Version**: 1.0.0 | **Ratified**: 2026-01-13 | **Last Amended**: 2026-01-13
