# SpecKit Agent Troubleshooting Guide

**Version**: 1.0.0-draft  
**Last Updated**: 2026-01-14

Solutions to common issues, errors, and edge cases.

---

## Quick Diagnosis

Run the diagnostic command:

```bash
spec-kit-agent diagnose
```

This checks:
- ✅ Git repository integrity
- ✅ File permissions
- ✅ Configuration validity
- ✅ Storage accessibility
- ✅ Network connectivity
- ✅ Recent errors

---

## Common Issues

### 1. Spec Generation Timeout

**Error Message**:
```
Spec generation timeout after 120s
Partial results returned
```

**Cause**: Complex requirements or network latency

**Solution**:

```bash
# Option 1: Simplify input
spec-kit-agent gen-spec "Simple, focused requirement"

# Option 2: Generate in stages
spec-kit-agent gen-spec "Part 1: Core requirements"
spec-kit-agent request-completion <feature> --section "acceptance_criteria"
spec-kit-agent request-completion <feature> --section "constraints"

# Option 3: Increase timeout in config.yaml
# performance:
#   spec_generation_timeout_seconds: 180
```

---

### 2. Validation Fails: "Circular Dependency Detected"

**Error Message**:
```
Validation failed: Circular dependency detected
Cycle: auth-system → token-service → auth-system
```

**Cause**: Specs depend on each other in a loop

**Investigation**:
```bash
spec-kit-agent dependency-graph --feature auth-system
# Visualizes the dependency chain
```

**Solutions** (choose one):

```bash
# Option 1: Split into separate specs (break cycle)
spec-kit-agent adr create "Split auth and token services"

# Option 2: Consolidate related specs
spec-kit-agent merge auth-system token-service

# Option 3: Remove dependency
# Edit specs/auth-system/spec.md and remove reference to token-service

# Option 4: Document intentional cycle with ADR
spec-kit-agent adr create "Intentional mutual dependency" \
  --context "Token validation requires auth, auth requires tokens"
```

---

### 3. Approval Timeout After 24 Hours

**Symptom**: Approval pending but no escalation

**Check status**:
```bash
spec-kit-agent status
# Shows: Pending approvals: 1 (23h 45m)
```

**What happens automatically** (should have occurred):
- At 24h: Auto-escalate to manager
- Manager receives decision with full context
- Manager can approve on behalf, reassign, or extend deadline

**If escalation didn't occur** (troubleshoot):

```bash
# Check configuration
grep -A5 "approval:" config.yaml
# Should have: escalation_enabled: true

# Check logs for escalation events
journalctl -u speckit-agent | grep -i escalat

# Manually escalate
spec-kit-agent escalate <decision-id> --to <manager-id>
```

---

### 4. Cannot Rollback: Grace Period Active

**Error Message**:
```
Rollback rejected: Grace period active (5 days remaining)
Deployment locked until 2026-01-19
```

**Cause**: Within 7 days of deployment, rollback restricted

**Options**:

```bash
# Option 1: Wait for grace period to expire
# Check remaining time
spec-kit-agent rollback <feature> --dry-run
# Shows grace period countdown

# Option 2: Request emergency override (CTO approval required)
spec-kit-agent rollback <feature> --emergency \
  --reason "Critical security vulnerability" \
  --approver-id "<cto-id>"

# Option 3: Disable deployment lock (if authorized)
spec-kit-agent deployment-lock disable <feature> \
  --reason "Override required due to emergency"
```

---

### 5. Validation Bypass Limit Reached

**Error Message**:
```
Cannot add bypass: Maximum bypasses reached (3/3)
Next bypass requires CTO approval
```

**Cause**: Already used 3 allowed bypasses for this artifact

**Resolution** (choose one):

```bash
# Option 1: Fix the underlying issue
spec-kit-agent validate <feature> --fix

# Option 2: Request CTO override
spec-kit-agent approval request-cto-override \
  --feature <feature> \
  --reason "Critical production deployment"

# Option 3: Start new release (bypasses reset)
spec-kit-agent release create v2.0
spec-kit-agent validate <feature> --bypass "New release"

# Option 4: Create ADR for intentional design decision
spec-kit-agent adr create "Bypass validation for [reason]" \
  --context "Business requirement overrides validation"
```

---

### 6. Validation Fails with "Missing Test Coverage"

**Error Message**:
```
Deep validation failed:
  Acceptance criterion not covered by tests: "OAuth2 scope validation"
  Test coverage: 92% (need 95%+)
```

**Solution**:

```bash
# Option 1: Add missing tests
# Edit tests and add test for OAuth2 scope validation

# Option 2: Use --fix to auto-generate tests
spec-kit-agent validate <feature> --fix

# Option 3: Bypass this acceptance criterion (if not critical)
spec-kit-agent validate <feature> --bypass \
  --criterion "OAuth2 scope validation" \
  --reason "Coverage added in phase 2"

# Option 4: Modify acceptance criteria (remove non-critical)
# Edit specs/<feature>/spec.md and remove criterion
```

---

### 7. Approval Conflict: Concurrent Approvers Disagree

**Error Message**:
```
Approval conflict detected
Architect approved: REJECT
Tech Lead approved: APPROVE
Resolution required
```

**Cause**: Multiple approvers gave conflicting decisions simultaneously

**Resolution**:

```bash
# Check full approval history
spec-kit-agent approval show <approval-id>

# Option 1: Escalate to manager for tiebreaker
spec-kit-agent escalate <approval-id> --to <manager-id>

# Option 2: Restart approval process
spec-kit-agent approval retry <approval-id> \
  --reason "Conflicting decisions; restarting for consensus"

# Option 3: Follow higher authority decision
# If CTO makes decision, accept that (highest authority)
```

---

### 8. Git Merge Conflict During Rollback

**Error Message**:
```
Rollback failed: Git merge conflict in specs/auth-system/spec.md
```

**Resolution**:

```bash
# Check conflicted files
cd /path/to/repo
git status

# Resolve conflict manually
nano specs/auth-system/spec.md
# Edit and remove conflict markers (<<<, ===, >>>)

# Mark as resolved
git add specs/auth-system/spec.md

# Complete rollback
git commit -m "Resolve conflict during rollback"

# Retry rollback operation
spec-kit-agent rollback <feature> --retry
```

---

### 9. Service Won't Start: Permission Denied

**Error Message**:
```
Error: Permission denied: /var/lib/speckit-agent/specs
```

**Solution**:

```bash
# Check file permissions
ls -la /var/lib/speckit-agent/

# Fix permissions (should be owned by speckit user)
sudo chown -R speckit:speckit /var/lib/speckit-agent
sudo chmod -R 755 /var/lib/speckit-agent

# Verify
sudo systemctl restart speckit-agent
sudo systemctl status speckit-agent
```

---

### 10. High Memory Usage / Memory Leak

**Symptom**: Memory usage grows over time, doesn't reclaim

**Diagnosis**:

```bash
# Check current memory usage
ps aux | grep spec-kit-agent

# Monitor over time
watch -n 1 'ps aux | grep spec-kit-agent | grep -v grep'

# Dump memory profile
spec-kit-agent profile memory --duration 60s
```

**Solution**:

```bash
# Option 1: Reduce cache TTL (use less memory)
# In config.yaml:
# performance:
#   cache_ttl_hours: 0.5  (was 1)

# Option 2: Restart service (clears memory)
sudo systemctl restart speckit-agent

# Option 3: Enable lazy loading (load specs on demand)
# In config.yaml:
# storage:
#   lazy_load: true

# Option 4: Reduce batch size (process fewer specs simultaneously)
# In config.yaml:
# performance:
#   batch_size: 5  (was 10)
```

---

### 11. Error Message Exposes Sensitive Data

**Error Message**:
```
ValidationError: Database connection failed
Context: {
  "db_url": "postgresql://user:password@db.example.com:5432/mydb",
  "api_key": "sk-1234567890abcdef",
  "error": "Connection timeout"
}
```

**Cause**: Error context includes sensitive fields

**Solution**:

```bash
# Option 1: Use --hide-sensitive flag
spec-kit-agent --hide-sensitive validate <feature>

# Option 2: Configure automatic sanitization
# In config.yaml:
# security:
#   sanitize_errors: true
#   sensitive_fields: [password, api_key, token, secret]

# Option 3: Report to ops (may be data leak vulnerability)
# For production systems, this should be fixed
```

---

### 12. Cannot Merge: "Merge Conflict in Dependencies"

**Error Message**:
```
Cannot propagate: Merge conflict in dependency graph
Spec A modified by both auth-system and payment-system
```

**Resolution**:

```bash
# Check what each spec changed
spec-kit-agent diff auth-system
spec-kit-agent diff payment-system

# Option 1: Sequence the changes (one after another)
spec-kit-agent approve-propagation auth-system
# Wait for completion

spec-kit-agent approve-propagation payment-system
# Then apply

# Option 2: Manual merge (if safe)
spec-kit-agent merge-dependencies auth-system payment-system --strategy manual

# Option 3: Split into separate features
# Rename one feature to avoid conflict
```

---

## Error Categories

### Validation Errors

| Error | Cause | Solution |
|-------|-------|----------|
| "Schema invalid" | Spec missing required field | Add field to spec |
| "Circular dependency" | Specs depend on each other | Split or consolidate |
| "Test coverage low" | <95% test coverage | Add tests or bypass |
| "Bypass limit reached" | 3+ bypasses for artifact | Fix issue or CTO override |

### Approval Errors

| Error | Cause | Solution |
|-------|-------|----------|
| "Timeout after 24h" | Approver didn't respond | Auto-escalates to manager |
| "Conflict detected" | Different approvers disagree | Escalate to manager |
| "Sequential blocked" | Step N pending approval | Approve or defer step N |

### Git/Storage Errors

| Error | Cause | Solution |
|-------|-------|----------|
| "Repo corrupted" | Git fsck failed | Restore from backup |
| "Merge conflict" | Simultaneous changes | Resolve manually |
| "Permission denied" | File ownership wrong | Fix permissions |
| "Disk full" | No space left | Cleanup old commits |

---

## Performance Issues

### Slow Validation

```bash
# Diagnosis
spec-kit-agent diagnose --performance

# Solutions
# 1. Use shallow instead of deep
spec-kit-agent validate <feature>  # shallow (default)

# 2. Reduce batch size
# config.yaml: performance: batch_size: 5

# 3. Increase cache TTL
# config.yaml: performance: cache_ttl_hours: 2

# 4. Enable lazy loading
# config.yaml: storage: lazy_load: true
```

### Slow Propagation

```bash
# Diagnosis
spec-kit-agent profile propagation --feature <feature>

# Solutions
# 1. Process fewer specs in parallel
# config.yaml: performance: batch_size: 2

# 2. Reduce dependency graph depth
# Split complex dependencies into separate features

# 3. Cache recent results
# config.yaml: performance: cache_ttl_hours: 2
```

---

## Debug Mode

Enable debug logging for detailed troubleshooting:

```bash
# Run with debug flag
spec-kit-agent --debug validate <feature>

# Or set in config
# system:
#   log_level: DEBUG

# View detailed logs
journalctl -u speckit-agent --all -n 200
```

Debug logs include:
- Function entry/exit
- State transitions
- Intermediate results
- Full error context

---

## Getting Help

1. **Check this guide** - Most common issues covered
2. **Run diagnostics** - `spec-kit-agent diagnose`
3. **Review logs** - `journalctl -u speckit-agent -f`
4. **Check PHR history** - Similar decisions in `history/prompts/`
5. **Contact ops** - Page on-call SRE for critical issues

---

**Last Updated**: 2026-01-14  
**Status**: Production Ready
