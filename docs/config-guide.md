# SpecKit Agent Configuration Guide

**Version**: 1.0.0-draft  
**Last Updated**: 2026-01-14

Complete reference for all configuration options with defaults, examples, and recommendations.

---

## Configuration File

Location: `config.yaml` (in project root or `/opt/speckit-agent/config.yaml` for production)

---

## System Settings

```yaml
system:
  # Running environment (production | staging | development)
  environment: production
  
  # Enable debug logging (more verbose output)
  debug: false
  
  # Log level (DEBUG | INFO | WARNING | ERROR)
  log_level: INFO
  
  # Log file path
  log_file: /var/log/speckit-agent/agent.log
  
  # Max log file size (bytes) before rotation
  max_log_size: 104857600  # 100MB
  
  # Number of backup log files to keep
  backup_count: 10
  
  # Memory limit for service (MB)
  memory_limit_mb: 4096
```

**Recommendations**:
- **Development**: `environment: development`, `log_level: DEBUG`
- **Staging**: `environment: staging`, `log_level: INFO`
- **Production**: `environment: production`, `log_level: INFO`, `debug: false`

---

## Storage Settings

```yaml
storage:
  # Git repository root directory
  git_repo: /var/lib/speckit-agent/.git
  
  # Specifications directory
  specs_dir: /var/lib/speckit-agent/specs
  
  # History directory (PHRs, ADRs)
  history_dir: /var/lib/speckit-agent/history
  
  # Days before deleting old checkpoints
  checkpoint_expiry_days: 7
  
  # Auto-commit changes to git
  auto_commit: true
  
  # Load specs on-demand (don't load all at startup)
  lazy_load: true
  
  # Minutes before unloading inactive cached specs
  cache_eviction_minutes: 60
```

**Recommendations**:
- For <50 specs: Standard defaults
- For 50-200 specs: Enable `lazy_load: true`
- For >200 specs: `lazy_load: true`, `cache_eviction_minutes: 30`
- Always enable `auto_commit: true` for auditability

---

## Performance Settings

```yaml
performance:
  # Validation result cache time-to-live (hours)
  cache_ttl_hours: 1
  
  # Maximum specs to load simultaneously
  max_specs_load: 100
  
  # Shallow validation timeout (seconds)
  shallow_timeout_seconds: 5
  
  # Deep validation timeout (seconds)
  deep_timeout_seconds: 30
  
  # Change propagation timeout (seconds)
  propagation_timeout_seconds: 120
  
  # Number of specs to process in parallel
  batch_size: 10
```

**Recommendations**:

| Scale | batch_size | cache_ttl_hours | Notes |
|-------|-----------|-----------------|-------|
| <50 specs, 2 CPU | 2 | 2 | Less parallelism, longer cache |
| 50-100 specs, 4 CPU | 4 | 1 | Balanced performance |
| 100-200 specs, 8 CPU | 8 | 0.5 | More parallelism, shorter cache |
| >200 specs, 16+ CPU | 16 | 0.25 | Aggressive batching/caching |

---

## Approval Settings

```yaml
approval:
  # Timeout for approvals (hours)
  timeout_hours: 24
  
  # When to send reminders (hours)
  reminder_hours: [1, 6, 12, 24]
  
  # Enable auto-escalation to manager
  escalation_enabled: true
  
  # Maximum days to defer a decision
  max_deferral_days: 30
```

**Behavior**:
- Reminders sent at 1h, 6h, 12h, 24h
- At 24h with no response: Auto-escalate to approver's manager
- Manager can approve, extend, or escalate higher
- Deferral expires after 30 days (auto-escalate)

**Example Custom Reminders**:
```yaml
approval:
  reminder_hours: [2, 8, 16]  # 2h, 8h, 16h reminders
  timeout_hours: 20           # Escalate at 20h
  max_deferral_days: 7        # Deferral expires quickly
```

---

## Validation Settings

```yaml
validation:
  # Timeout for shallow validation (seconds)
  shallow_timeout_seconds: 5
  
  # Timeout for deep validation (seconds)
  deep_timeout_seconds: 30
  
  # Maximum validation bypasses per artifact
  max_bypass_per_artifact: 3
  
  # Auto-fix validation issues
  auto_fix_enabled: false
```

**Bypass Behavior**:
- 1st bypass: ✅ Allowed (alerted to tech-lead)
- 2nd bypass: ✅ Allowed (escalated to tech-lead)
- 3rd bypass: ✅ Allowed (escalated to architect)
- 4th bypass: ❌ Rejected (requires CTO approval)
- Bypasses reset per release

---

## Security Settings

```yaml
security:
  # Require git author name/email configured
  require_git_author: true
  
  # Validate git signatures (GPG)
  validate_signatures: false
  
  # Enable secret scanning (API keys, credentials)
  secret_scan_enabled: true
  
  # Automatically sanitize error messages
  sanitize_errors: true
  
  # Sensitive fields to redact from errors
  sensitive_fields:
    - password
    - api_key
    - token
    - secret
    - credential
    - private_key
    - db_password
  
  # File permissions for different file types
  file_permissions:
    # Sensitive files (PHRs, config)
    sensitive_files: 0o600  # -rw-------
    
    # Specification files
    spec_files: 0o644       # -rw-r--r--
    
    # Directories
    directories: 0o700     # drwx------
```

**Permission Modes**:
- `0o600`: Owner read/write only (sensitive)
- `0o644`: Owner read/write, others read (public)
- `0o700`: Owner read/write/execute only (directories)

**Secret Patterns Detected**:
- AWS keys: `AKIA*`, `aws_secret_access_key`
- API keys: `api_key=`, `apikey:`, `sk_*`
- Private keys: `BEGIN PRIVATE KEY`
- OAuth: `oauth_token`, `access_token`
- Credentials: `password:`, `passwd=`

---

## Rollback Settings

```yaml
rollback:
  # Days after deployment before allowing rollback
  grace_period_days: 7
  
  # Number of approvals required
  min_approval_roles: 2
  
  # Roles required for production rollback
  production_approval_roles:
    - architect
    - sre
    - tech-lead
  
  # Require CI/CD tests pass before rollback
  require_ci_pass: true
  
  # Minimum CI/CD pass rate (0.95 = 95%)
  ci_pass_threshold: 0.95
  
  # Require git status clean (no uncommitted changes)
  require_clean_git: true
```

**Grace Period Behavior**:
- Day 0-7: Pre-deployment rollback (2 approvals: architect + tech-lead)
- Day 7+: Production rollback (3 approvals: architect → SRE → tech-lead)
- After day 30: Requires explicit override

**Production Rollback Requirements**:
- Sequential approvals (architect first, then SRE, then tech-lead)
- CI/CD verification (>95% tests pass)
- Clean git status (no uncommitted changes)
- Explicit reason provided

---

## Monitoring Settings

```yaml
monitoring:
  # Enable Prometheus metrics endpoint
  enabled: true
  
  # Prometheus port
  prometheus_port: 9090
  
  # Metrics export path
  metrics_path: /metrics
  
  # Health check interval (seconds)
  health_check_interval_seconds: 30
  
  # Slack integration
  slack:
    # Slack webhook URL (from .env)
    enabled: true
    
    # Alert channels
    channels:
      warnings: "#speckit-warnings"
      critical: "#speckit-critical"
      approvals: "#speckit-approvals"
  
  # Alert thresholds
  thresholds:
    approval_timeout_hours: 24
    validation_bypass_count: 2
    cache_hit_ratio_min: 0.60
    error_rate_max: 0.01
```

**Metrics Exported**:
- `speckit_workflow_duration_seconds`
- `speckit_approval_pending_count`
- `speckit_validation_pass_rate`
- `speckit_cache_hit_ratio`
- `speckit_error_rate`

---

## Example Configurations

### Small Project (1-10 specs)

```yaml
system:
  environment: development
  log_level: INFO

performance:
  cache_ttl_hours: 2
  batch_size: 2

approval:
  timeout_hours: 24

validation:
  max_bypass_per_artifact: 3
  auto_fix_enabled: true
```

### Medium Project (50-100 specs)

```yaml
system:
  environment: staging
  log_level: INFO
  memory_limit_mb: 2048

performance:
  cache_ttl_hours: 1
  batch_size: 4
  deep_timeout_seconds: 20

storage:
  lazy_load: true
  cache_eviction_minutes: 45

validation:
  max_bypass_per_artifact: 2
```

### Large Production (200+ specs)

```yaml
system:
  environment: production
  log_level: WARNING
  memory_limit_mb: 8192

performance:
  cache_ttl_hours: 0.5
  batch_size: 8
  deep_timeout_seconds: 15

storage:
  lazy_load: true
  cache_eviction_minutes: 30

validation:
  max_bypass_per_artifact: 1
  auto_fix_enabled: false

rollback:
  require_ci_pass: true
  ci_pass_threshold: 0.98
```

---

## Environment Variables

File: `.env` (not committed to git)

```bash
# Git Configuration
GIT_AUTHOR_NAME="SpecKit Agent"
GIT_AUTHOR_EMAIL="speckit@example.com"

# LLM Integration (for spec generation)
OPENAI_API_KEY="sk-..."
ANTHROPIC_API_KEY="sk-ant-..."

# External Storage (optional)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=speckit_db
DB_USER=speckit
DB_PASSWORD="secure-password"

# Monitoring
DATADOG_API_KEY="dd-..."
SLACK_WEBHOOK_URL="https://hooks.slack.com/..."

# Security
SECRET_SCANNING_ENABLED=true
ENABLE_AUDIT_LOGGING=true
REQUIRE_GPG_SIGNATURES=false

# Performance
CACHE_BACKEND=redis  # or memory
REDIS_URL="redis://localhost:6379"
```

**Never commit `.env` to git!**

---

## Validation

Check configuration validity:

```bash
spec-kit-agent validate-config

# Output:
# Configuration validation: PASSED
# - 42 settings loaded
# - All required fields present
# - No deprecated settings
# - Performance tuning: optimal for 8 CPU cores
```

---

## Troubleshooting Configuration

**Issue**: Changes not taking effect

```bash
# 1. Verify config is valid
spec-kit-agent validate-config

# 2. Check which config file is loaded
spec-kit-agent --config-info

# 3. Restart service
sudo systemctl restart speckit-agent

# 4. Verify new config loaded
systemctl show -p ExecStart speckit-agent
```

**Issue**: Performance problems

```bash
# Check current config
spec-kit-agent --show-config | grep performance

# Recommendations
spec-kit-agent diagnose --performance

# May suggest:
# - Reduce batch_size
# - Increase cache_ttl_hours
# - Enable lazy_load
```

---

## Best Practices

1. **Start with defaults** - Most projects work with default settings
2. **Tune only if needed** - Profile before changing performance settings
3. **Document changes** - Keep notes on why settings were modified
4. **Validate after changes** - Run `spec-kit-agent validate-config` after edits
5. **Test in staging** - Try configuration changes in staging before production
6. **Monitor metrics** - Watch performance metrics after changes
7. **Backup config** - Keep backup of working configuration

---

## See Also

- **[Operator Guide](operator-guide.md)** - Production deployment
- **[Troubleshooting](troubleshooting.md)** - Common issues
- **[User Guide](user-guide.md)** - Usage examples

---

**Last Updated**: 2026-01-14  
**Status**: Production Ready
