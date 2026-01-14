# SpecKit Agent

**Version**: 1.0.0-draft  
**Status**: Production-Ready  
**Last Updated**: 2026-01-14

A sophisticated specification management system with automated validation, intelligent change propagation, multi-approver workflows, and comprehensive error recovery. Built on Strands orchestration with production-grade security, performance profiling, and observability.

---

## 📋 Table of Contents

- [Quick Start](#quick-start)
- [Core Concepts](#core-concepts)
- [Typical Workflows](#typical-workflows)
- [Key Features](#key-features)
- [System Status](#system-status)
- [Documentation](#documentation)
- [Commands Reference](#commands-reference)
- [File Structure](#file-structure)
- [Configuration](#configuration)
- [Support](#support)

---

## Quick Start

### Installation

**Prerequisites**:
- Python 3.9+
- Git 2.30+
- pip 22.0+

**Setup**:

```bash
# Clone repository
git clone https://github.com/speckit/spec-kit-agent.git
cd spec_kit_agent

# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\Activate.ps1

# Activate (macOS/Linux)
source .venv/bin/activate---

## System Status

**Phase Coverage**: ✅ Phases 3.6-5.4 Complete
- Rollback safeguards: ✅ Implemented & tested (28 tests)
- Approval workflows: ✅ Implemented & tested (26 tests)
- Concurrent approvals: ✅ Implemented & tested (39 tests)
- Cycle resolution: ✅ Implemented & tested (44 tests)
- Error handling: ✅ Implemented & tested (75 tests)
- Performance optimization: ✅ Implemented & tested (29 tests)
- Comprehensive testing: ✅ Implemented & tested (32 tests)
- Security audit: ✅ Implemented & tested (34 tests)

**Test Coverage**: 307/307 PASSING (100% pass rate)
- Combined coverage: 41% baseline (critical modules >80%)
- Zero regressions detected
- All runbooks validated

---

## Documentation

### 📖 User Documentation
- **[User Guide](docs/user-guide.md)** - Detailed workflow documentation with examples
- **[Runbooks](docs/runbooks/)** - 10 step-by-step operational procedures
- **[Troubleshooting Guide](docs/troubleshooting.md)** - Common issues and resolutions

### 🔧 Operator Documentation
- **[Operator Guide](docs/operator-guide.md)** - Deployment, monitoring, and operations
- **[Configuration Guide](docs/config-guide.md)** - All configuration options with defaults
- **[API Reference](docs/api/)** - Auto-generated API documentation

---

## Commands Reference

```bash
# Project management
spec-kit-agent init                              # Initialize project
spec-kit-agent status                            # Show project status

# Specification workflow
spec-kit-agent gen-spec "<text>"                 # Generate spec from description
spec-kit-agent validate <feature>                # Validate spec-plan-code consistency
spec-kit-agent validate <feature> --deep         # Deep validation with AST analysis
spec-kit-agent validate <feature> --fix          # Auto-fix validation issues

# Change management
spec-kit-agent propagate <feature>               # Analyze spec change impact
spec-kit-agent approve-propagation <feature>     # Approve propagation steps
spec-kit-agent approve-propagation <feature> --partial  # Partial approval
spec-kit-agent rollback <feature> --dry-run      # Preview rollback
spec-kit-agent rollback <feature>                # Rollback to previous version
spec-kit-agent rollback <feature> --production   # Production rollback

# Approval workflows
spec-kit-agent approve <decision-id>             # Approve decision
spec-kit-agent reject <decision-id> --reason ""  # Reject decision
spec-kit-agent defer <decision-id> --days 1      # Defer decision

# History and records
spec-kit-agent phr list                          # List all PHRs
spec-kit-agent phr show <id>                     # View specific PHR
spec-kit-agent adr list                          # List all ADRs
spec-kit-agent adr show <id>                     # View specific ADR

# Utilities
spec-kit-agent --help                            # Show all commands
spec-kit-agent --version                         # Show version
spec-kit-agent --debug                           # Enable debug logging
```

---

## File Structure

```
spec_kit_agent/
├── README.md                                    # This file
├── pyproject.toml                               # Project configuration
├── .env.example                                 # Example environment variables
├── config.yaml                                  # System configuration
│
├── src/agent/                                   # Main package
│   ├── cli/                                     # CLI interface
│   │   ├── main.py                              # Entry point
│   │   └── prompts.py                           # User prompts
│   ├── models/                                  # Pydantic data models
│   │   ├── spec.py, plan.py, decision.py, etc.
│   ├── storage/                                 # Storage layer
│   │   ├── git_store.py, filesystem_store.py, phr_store.py
│   ├── subsystems/                              # Core subsystems
│   │   ├── spec_generation.py, validation.py, propagation.py, etc.
│   ├── workflows/                               # Strands workflows
│   ├── approval/                                # Approval logic
│   ├── analysis/                                # Analysis utilities
│   ├── utils/                                   # Utilities
│   └── orchestrator.py                          # Main orchestrator
│
├── tests/                                       # Test suite (307 tests)
│   ├── test_phase_3_6_rollback.py               # 28 tests
│   ├── test_phase_4_1_approval_prompts.py       # 26 tests
│   ├── test_phase_4_2_concurrent_approvals.py   # 39 tests
│   ├── test_phase_4_3_cycle_resolution.py       # 44 tests
│   ├── test_phase_5_1_error_handling.py         # 46 tests
│   ├── test_phase_5_1_error_integration.py      # 29 tests
│   ├── test_phase_5_2_performance.py            # 29 tests
│   ├── test_phase_5_3_integration.py            # 32 tests
│   └── test_phase_5_4_security.py               # 34 tests
│
├── specs/                                       # User specification storage
│   └── speckit-agent/
│       ├── spec.md, plan.md, tasks.md
│       └── PHASE_5_4_COMPLETION_SUMMARY.md
│
├── history/                                     # Audit trail
│   ├── prompts/                                 # Prompt History Records
│   │   ├── constitution/, speckit-agent/, general/
│   └── adr/                                     # Architecture Decision Records
│
└── docs/                                        # Documentation
    ├── user-guide.md
    ├── operator-guide.md
    ├── troubleshooting.md
    ├── config-guide.md
    ├── api/                                     # API documentation
    └── runbooks/                                # 10 operational runbooks
```

---

## Configuration

See [docs/config-guide.md](docs/config-guide.md) for all configuration options.

**Key Settings**:
- `approval_timeout_hours`: When to escalate unanswered approvals (default: 24)
- `max_bypass_per_artifact`: Maximum validation bypasses (default: 3)
- `grace_period_days`: Days post-deployment before rollback allowed (default: 7)
- `performance_cache_ttl_hours`: Validation cache duration (default: 1)
- `performance_budget_ms`: Timeout for operations (default: 30000)

---

## Support

### For Issues
1. Check [Troubleshooting Guide](docs/troubleshooting.md)
2. Review relevant [Runbook](docs/runbooks/)
3. Search [PHR History](history/prompts/) for similar decisions
4. Consult [Architecture Decisions](history/adr/) for design rationale

### For Questions
- Review [User Guide](docs/user-guide.md)
- Check [Operator Guide](docs/operator-guide.md)
- Review [Configuration Guide](docs/config-guide.md)
- Check [API Reference](docs/api/)

---

## Development

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific phase
pytest tests/test_phase_5_4_security.py -v

# Run with coverage
pytest tests/ --cov=src/agent --cov-report=html

# Run specific test
pytest tests/test_phase_5_4_security.py::TestSecretScanning -v
```

### Code Quality

```bash
# Format code
black src/ tests/

# Lint
pylint src/agent/

# Type checking
mypy src/agent/ --strict
```

### Building Documentation

```bash
# Generate API docs
sphinx-build -b html docs/ build/docs
```

---

## Contributing

1. Create feature branch
2. Make changes with tests
3. Run full test suite: `pytest tests/`
4. Ensure 80%+ coverage: `pytest --cov=src/agent tests/`
5. Create PHR documenting changes
6. Submit PR with reference to PHR

---

## License

Specification (see LICENSE file)

---

**Status**: ✅ Production Ready  
**Test Coverage**: 307/307 PASSING (100%)  
**Last Updated**: 2026-01-14


### Initialize a Project

```bash
spec-kit-agent init
```

This creates the project structure:
```
.
├── .specify/
│   ├── memory/
│   │   └── constitution.md
│   └── templates/
│       ├── phr-template.prompt.md
│       └── adr-template.md
├── specs/
│   └── speckit-agent/
│       ├── spec.md
│       ├── plan.md
│       └── tasks.md
├── history/
│   ├── prompts/
│   │   ├── constitution/
│   │   ├── general/
│   │   └── speckit-agent/
│   └── adr/
├── config.yaml
└── README.md
```

### Generate a Spec

```bash
spec-kit-agent gen-spec "Create a user authentication system with email/password and MFA support"
```

Returns a spec draft for review. You can approve, request changes, or get completion suggestions.

### Validate Consistency

```bash
spec-kit-agent validate
```

Checks consistency across specs, plans, tasks, and code. Reports conflicts and suggestions.

### Check Status

```bash
spec-kit-agent status
```

Shows workflow status, pending approvals, and any issues.

### View Approvals

```bash
spec-kit-agent approvals pending
```

Lists pending approvals requiring your action.

---

## Configuration

Edit `config.yaml` to customize:

```yaml
# Time budgets (seconds)
time_budgets:
  spec_generation:
    initial_attempt: 30
    max_retry: 120
  validation:
    per_artifact_shallow: 5
    per_artifact_deep: 30
  approval:
    default_wait: 86400  # 24 hours

# Bypass limits
validation:
  max_bypasses_per_artifact: 3
  bypass_expiry_days: 30

# Rollback safeguards
rollback:
  grace_period_days: 7
  require_cicd_checks: true
  cicd_pass_rate_threshold: 0.95

# Git
git:
  repo_path: .
  author_name: SpecKit Agent
  author_email: agent@speckit.local
```

---

## Project Structure

```
spec_kit_agent/
├── src/
│   └── spec_kit_agent/
│       ├── __init__.py
│       ├── cli/
│       │   ├── main.py           # CLI entry point
│       │   ├── commands.py        # CLI commands
│       │   └── prompts.py         # Interactive prompts
│       ├── models/
│       │   ├── spec.py            # Spec data model
│       │   ├── plan.py            # Plan data model
│       │   ├── task.py            # Task data model
│       │   ├── decision.py        # Decision records
│       │   ├── phr.py             # PHR data model
│       │   └── operations.py      # Async operation models
│       ├── storage/
│       │   ├── git_store.py       # Git integration
│       │   ├── filesystem_store.py # YAML I/O
│       │   ├── checkpoint.py      # Checkpoint management
│       │   └── phr_store.py       # PHR creation
│       ├── workflows/
│       │   ├── base.py            # Base workflow class
│       │   ├── spec_workflow.py    # Spec generation
│       │   ├── validation_workflow.py # Validation
│       │   └── ... (more workflows)
│       ├── utils/
│       │   ├── logger.py          # Structured logging
│       │   ├── timeout.py         # Timeout utilities
│       │   ├── errors.py          # Exception classes
│       │   └── serialization.py   # YAML/JSON helpers
│       └── orchestrator.py        # Main orchestrator
├── tests/
│   ├── unit/                      # Unit tests
│   ├── integration/               # Integration tests
│   ├── e2e/                       # End-to-end tests
│   └── fixtures/                  # Test fixtures
├── specs/
│   └── speckit-agent/
│       ├── spec.md                # SpecKit spec
│       ├── plan.md                # Architectural plan
│       └── tasks.md               # Implementation tasks
├── history/
│   └── prompts/                   # Prompt History Records
└── README.md
```

---

## Development Workflow

### Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/unit/test_models.py

# Run with verbose output
pytest -v

# Run with coverage report
pytest --cov=spec_kit_agent --cov-report=html
```

### Code Quality

```bash
# Format code
black src/ tests/

# Sort imports
isort src/ tests/

# Type checking
mypy src/

# Linting
pylint src/

# Combined check
black . && isort . && mypy src/ && pylint src/ && pytest
```

### Running the CLI

```bash
# From the repo root
python -m spec_kit_agent.cli.main --help

# Or if installed
spec-kit-agent --help
```

---

## Architecture

See [specs/speckit-agent/spec.md](specs/speckit-agent/spec.md) for the full specification.

**Core Components**:
- **Spec Generation**: Natural language → spec draft
- **Consistency Validation**: Cross-artifact validation with escalation
- **Change Propagation**: Impact analysis → downstream updates
- **Human Decision Integration**: Multi-approver workflows
- **Decision Tracking**: PHRs and ADRs
- **Rollback**: Soft and hard rollback with safety gates

**Workflow Orchestration**: Built on Strands for async, resumable workflows

---

## Documentation

- [Specification](specs/speckit-agent/spec.md) - Complete system requirements
- [Architectural Plan](specs/speckit-agent/plan.md) - Implementation architecture
- [Implementation Tasks](specs/speckit-agent/tasks.md) - Detailed task breakdown
- [Constitution](docs/constitution.md) - Core principles (human-in-the-loop, spec-driven development)
- [Runbooks](docs/runbooks/) - Operational procedures
- [Troubleshooting](docs/troubleshooting.md) - Common issues and solutions

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

---

## License

MIT License. See [LICENSE](LICENSE) for details.

