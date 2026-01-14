# SpecKit Agent Operator Guide

**Version**: 1.0.0-draft  
**Last Updated**: 2026-01-14  
**Audience**: DevOps, SREs, and System Operators

This guide covers deployment, monitoring, operations, and incident response for SpecKit Agent in production.

---

## Table of Contents

1. [Deployment](#deployment)
2. [Configuration](#configuration)
3. [Monitoring](#monitoring)
4. [Alert Thresholds](#alert-thresholds)
5. [Maintenance](#maintenance)
6. [Incident Response](#incident-response)
7. [Performance Tuning](#performance-tuning)

---

## Deployment

### Prerequisites

- Python 3.9+
- Git 2.30+
- 2+ CPU cores
- 4GB+ RAM
- 50GB+ disk space (for 100+ specs)
- Network access to artifact repository

### Installation Steps

#### 1. Prepare Environment

```bash
# Create service user
sudo useradd -m -s /bin/bash speckit

# Create directories
sudo mkdir -p /opt/speckit-agent
sudo mkdir -p /var/log/speckit-agent
sudo mkdir -p /var/lib/speckit-agent

# Set permissions
sudo chown -R speckit:speckit /opt/speckit-agent
sudo chown -R speckit:speckit /var/lib/speckit-agent
sudo chown -R speckit:speckit /var/log/speckit-agent
```

#### 2. Install Package

```bash
cd /opt/speckit-agent
sudo -u speckit git clone <repository-url> .
sudo -u speckit python -m venv .venv
sudo -u speckit .venv/bin/pip install -e .
```

#### 3. Configure System

```bash
# Copy configuration template
sudo -u speckit cp config.yaml.example config.yaml

# Edit configuration (see Configuration section)
sudo -u speckit nano config.yaml

# Set file permissions (sensitive files: 600)
sudo chmod 600 config.yaml
sudo chmod 600 .env
```

#### 4. Setup Systemd Service

Create `/etc/systemd/system/speckit-agent.service`:

```ini
[Unit]
Description=SpecKit Agent Specification Management Service
After=network.target
Requires=network.target

[Service]
Type=notify
User=speckit
Group=speckit
WorkingDirectory=/opt/speckit-agent
Environment="PATH=/opt/speckit-agent/.venv/bin"
ExecStart=/opt/speckit-agent/.venv/bin/python -m spec_kit_agent.cli serve
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=speckit-agent

# Resource limits
MemoryLimit=4G
CPUQuota=200%
TasksMax=1000

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable speckit-agent
sudo systemctl start speckit-agent
sudo systemctl status speckit-agent
```

#### 5. Verify Installation

```bash
# Check service status
sudo systemctl status speckit-agent

# Check logs
sudo journalctl -u speckit-agent -f

# Test CLI
sudo -u speckit spec-kit-agent status

# Test API (if HTTP endpoint configured)
curl http://localhost:8000/health
```

---

## Configuration

### Configuration File Structure

`config.yaml`:

```yaml
# System settings
system:
  environment: production  # production | staging | development
  debug: false
  log_level: INFO         # DEBUG | INFO | WARNING | ERROR
  log_file: /var/log/speckit-agent/agent.log
  max_log_size: 104857600 # 100MB
  backup_count: 10

# Storage settings
storage:
  git_repo: /var/lib/speckit-agent/.git
  specs_dir: /var/lib/speckit-agent/specs
  history_dir: /var/lib/speckit-agent/history
  checkpoint_expiry_days: 7
  auto_commit: true

# Performance settings
performance:
  cache_ttl_hours: 1
  max_specs_load: 100
  validation_timeout_seconds: 30
  propagation_timeout_seconds: 120
  batch_size: 10

# Approval settings
approval:
  timeout_hours: 24
  reminder_hours: [1, 6, 12, 24]
  escalation_enabled: true
  max_deferral_days: 30

# Validation settings
validation:
  shallow_timeout_seconds: 5
  deep_timeout_seconds: 30
  max_bypass_per_artifact: 3
  auto_fix_enabled: false

# Security settings
security:
  require_git_author: true
  validate_signatures: false
  secret_scan_enabled: true
  file_permissions:
    sensitive_files: 0o600
    spec_files: 0o644
    directories: 0o700

# Rollback settings
rollback:
  grace_period_days: 7
  min_approval_roles: 2
  production_approval_roles: [architect, sre, tech-lead]
  require_ci_pass: true
  ci_pass_threshold: 0.95

# Monitoring settings
monitoring:
  enabled: true
  prometheus_port: 9090
  metrics_path: /metrics
  health_check_interval_seconds: 30
```

### Environment Variables

Create `.env`:

```bash
# Git configuration
GIT_AUTHOR_NAME="SpecKit Agent"
GIT_AUTHOR_EMAIL="speckit@example.com"

# API keys (if using LLM for spec generation)
OPENAI_API_KEY="sk-..."
ANTHROPIC_API_KEY="sk-ant-..."

# Database (if using external state store)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=speckit
DB_USER=speckit
DB_PASSWORD="secure-password"

# Monitoring
DATADOG_API_KEY="dd-..."
SLACK_WEBHOOK_URL="https://hooks.slack.com/..."

# Security
SECRET_SCANNING_ENABLED=true
ENABLE_AUDIT_LOGGING=true
```

---

## Monitoring

### Health Checks

```bash
# Manual health check
curl http://localhost:8000/health

# Response (healthy):
{
  "status": "healthy",
  "timestamp": "2026-01-14T10:30:00Z",
  "uptime_seconds": 3600,
  "git_ok": true,
  "storage_ok": true,
  "pending_decisions": 2
}
```

### Key Metrics

Monitor these metrics via Prometheus:

```
# Workflow metrics
speckit_workflow_duration_seconds     # Histogram of workflow execution time
speckit_workflow_errors_total         # Counter of failed workflows
speckit_workflow_timeouts_total       # Counter of workflow timeouts
speckit_workflow_escalations_total    # Counter of escalations

# Approval metrics
speckit_approval_pending_count        # Gauge of pending approvals
speckit_approval_duration_hours       # Histogram of approval wait time
speckit_approval_timeout_count        # Counter of timeouts
speckit_approval_escalation_count     # Counter of escalations

# Validation metrics
speckit_validation_duration_seconds   # Histogram of validation time
speckit_validation_pass_rate          # Gauge of passing validations
speckit_validation_bypass_count       # Counter of bypasses

# Performance metrics
speckit_cache_hit_ratio               # Gauge of cache effectiveness
speckit_spec_load_time_seconds        # Histogram of spec loading time
speckit_git_operation_duration_seconds # Histogram of git operations

# Storage metrics
speckit_git_repo_size_bytes           # Gauge of git repository size
speckit_specs_count                   # Gauge of total specs
speckit_history_files_count           # Gauge of PHR/ADR files
```

### Logging

**Log Levels**:
- **DEBUG**: Detailed operation flow (not recommended for production)
- **INFO**: Major operations, decisions, approvals
- **WARNING**: Bypasses, timeouts, escalations
- **ERROR**: Failures, exceptions

**Example log entries**:

```
2026-01-14 10:30:15 [INFO] Spec generation started: auth-system
2026-01-14 10:30:45 [INFO] Spec generation completed: auth-system (30s)
2026-01-14 10:30:46 [INFO] PHR created: history/prompts/auth-system/001-*.spec.prompt.md
2026-01-14 10:31:00 [INFO] Approval request sent to architect@example.com
2026-01-14 10:45:30 [INFO] Approval received from architect@example.com
2026-01-14 10:45:31 [INFO] PHR updated with approval decision
2026-01-14 10:45:32 [INFO] Git commit: "spec: auth-system [PHR-001]"
```

### Alert Integration

**Slack Integration**:

```bash
# Configure in .env
SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."

# Alerts sent to Slack:
# - Approval timeout (24h)
# - Validation failures (repeated)
# - Escalations
# - Deployment locks
# - Grace period expiry
```

---

## Alert Thresholds

### Warning Alerts

| Metric | Threshold | Action |
|--------|-----------|--------|
| Pending approvals | >5 | Notify channel |
| Validation bypass count | 2/3 | Warn tech-lead |
| Cache hit ratio | <60% | Check performance |
| Workflow timeout | >120s | Investigate |
| Error rate | >1% | Alert on-call |

### Critical Alerts

| Metric | Threshold | Action |
|--------|-----------|--------|
| Approval timeout | 24h+ | Auto-escalate |
| Validation bypass | 3/3 | Require CTO |
| Deployment lock | Active >7d | Alert SRE |
| Git repo size | >10GB | Cleanup required |
| Disk space | <5GB free | Alert ops |
| Service down | Any duration | Page on-call |
| Error rate | >5% | Page on-call |

### Configure Alerts

In Prometheus/Grafana:

```yaml
groups:
  - name: speckit_agent
    interval: 1m
    rules:
      - alert: SpecKitAgentDown
        expr: up{job="speckit-agent"} == 0
        for: 5m
        annotations:
          summary: "SpecKit Agent is down"

      - alert: SpecKitApprovalTimeout
        expr: speckit_approval_timeout_count > 0
        for: 30m
        annotations:
          summary: "Approval pending >24h"

      - alert: SpecKitValidationFailures
        expr: rate(speckit_validation_errors_total[5m]) > 0.01
        for: 10m
        annotations:
          summary: "High validation failure rate"

      - alert: SpecKitDiskSpace
        expr: node_filesystem_avail_bytes{mountpoint="/var/lib/speckit-agent"} < 5e9
        annotations:
          summary: "SpecKit Agent disk space <5GB"
```

---

## Maintenance

### Regular Tasks

**Daily**:
```bash
# Check service status
systemctl status speckit-agent

# Check recent errors
journalctl -u speckit-agent --since "24h ago" | grep ERROR
```

**Weekly**:
```bash
# Review pending approvals
sudo -u speckit spec-kit-agent status

# Check disk usage
du -sh /var/lib/speckit-agent

# Review bypass count
sudo -u speckit spec-kit-agent validate --report
```

**Monthly**:
```bash
# Cleanup old checkpoints
sudo -u speckit spec-kit-agent checkpoint cleanup --older-than 30d

# Rotate logs
sudo logrotate -f /etc/logrotate.d/speckit-agent

# Performance report
sudo -u speckit spec-kit-agent performance-report

# Verify backups
sudo -u speckit git -C /var/lib/speckit-agent fsck
```

### Backup & Recovery

**Backup Strategy**:

```bash
# Daily backup
0 2 * * * /usr/local/bin/backup-speckit.sh

# Backup script: /usr/local/bin/backup-speckit.sh
#!/bin/bash
BACKUP_DIR=/backups/speckit-agent
DATE=$(date +%Y%m%d-%H%M%S)

# Backup git repo
tar -czf $BACKUP_DIR/specs-$DATE.tar.gz /var/lib/speckit-agent/specs
tar -czf $BACKUP_DIR/history-$DATE.tar.gz /var/lib/speckit-agent/history

# Keep last 30 days
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete
```

**Recovery**:

```bash
# Restore from backup
tar -xzf /backups/speckit-agent/specs-20260114-020000.tar.gz -C /

# Verify integrity
git -C /var/lib/speckit-agent fsck
git -C /var/lib/speckit-agent log --oneline | head -5
```

---

## Incident Response

### Scenario 1: Service Down

**Detection**: Alert triggers (service not responding)

**Immediate Actions**:
```bash
# Check status
sudo systemctl status speckit-agent

# View recent errors
sudo journalctl -u speckit-agent -n 50

# Restart service
sudo systemctl restart speckit-agent

# Verify recovery
curl http://localhost:8000/health
```

**If restart fails**:
```bash
# Check disk space
df -h /var/lib/speckit-agent

# Check git repo
git -C /var/lib/speckit-agent fsck --full

# Restore from backup if corrupted
# (See Backup & Recovery section)
```

### Scenario 2: Approval Timeout Not Escalating

**Detection**: Approval pending >24h, no escalation sent

**Investigation**:
```bash
# Check pending approval
sudo -u speckit spec-kit-agent status

# View approval details
sudo -u speckit spec-kit-agent approval show <approval-id>

# Check configuration
grep -A5 "approval:" config.yaml
```

**Fix**:
```bash
# Manual escalation
sudo -u speckit spec-kit-agent escalate <approval-id> --to <manager>

# Or notify manager directly
# Then update configuration if necessary
```

### Scenario 3: Validation Bypass Limit Reached

**Detection**: 4th validation bypass attempted, should be rejected

**Resolution**:
```bash
# Check current bypass count
sudo -u speckit spec-kit-agent validate <feature> --status

# Option 1: Request CTO override
sudo -u speckit spec-kit-agent approval request-cto-override \
  --feature <feature> \
  --reason "Critical production fix required"

# Option 2: Fix underlying issue
sudo -u speckit spec-kit-agent validate <feature> --fix

# Option 3: Start new release (bypasses reset)
sudo -u speckit spec-kit-agent release create <version>
```

### Scenario 4: Git Merge Conflict During Rollback

**Detection**: Rollback fails due to merge conflict

**Resolution**:
```bash
# Manual conflict resolution
cd /var/lib/speckit-agent
git status

# Edit conflicted files
nano specs/auth-system/spec.md

# Mark resolved
git add specs/auth-system/spec.md

# Complete merge
git commit -m "Resolve merge conflict during rollback"

# Retry rollback
sudo -u speckit spec-kit-agent rollback <feature> --retry
```

---

## Performance Tuning

### Cache Configuration

```yaml
performance:
  cache_ttl_hours: 1           # Longer = better performance, staler data
  max_specs_load: 100          # Lazy load; only load on demand
```

**Optimization**:
- For <50 specs: `cache_ttl_hours: 2`
- For 50-200 specs: `cache_ttl_hours: 1`
- For >200 specs: `cache_ttl_hours: 0.5` (aggressive caching needed)

### Batch Operation Tuning

```yaml
performance:
  batch_size: 10  # Process 10 specs in parallel
```

**Recommendations**:
- For 2 CPU cores: `batch_size: 2`
- For 4 CPU cores: `batch_size: 4`
- For 8+ CPU cores: `batch_size: 8-16`

### Memory Optimization

```yaml
system:
  # Limit memory for safety
  memory_limit_mb: 4096
  
storage:
  # Lazy load specs (don't load all at startup)
  lazy_load: true
  # Unload cached specs after 1h inactivity
  cache_eviction_minutes: 60
```

### Database Query Optimization

If using external database:

```sql
-- Indexes for common queries
CREATE INDEX idx_specs_feature ON specs(feature);
CREATE INDEX idx_phrs_created_at ON phrs(created_at DESC);
CREATE INDEX idx_approvals_status ON approvals(status, created_at);

-- Statistics
ANALYZE specs;
ANALYZE phrs;
ANALYZE approvals;
```

---

## Runbooks

For operational procedures, see [Runbooks](runbooks/):
- [Runbook 1: Consistency Conflict](runbooks/01-consistency-conflict.md)
- [Runbook 2: Validation Failures](runbooks/02-validation-failures.md)
- [Runbook 3: Pre-deployment Rollback](runbooks/03-predeployment-rollback.md)
- [Runbook 4: Production Rollback](runbooks/04-production-rollback.md)
- ... (8 more runbooks available)

---

## Support

For operational issues:
1. Check [Troubleshooting Guide](troubleshooting.md)
2. Review relevant [Runbook](runbooks/)
3. Check logs: `journalctl -u speckit-agent -f`
4. Contact on-call SRE

---

**Last Updated**: 2026-01-14  
**Status**: Production Ready
