# Actual Test Results and Known Limitations
**Self-Healing Infrastructure — ElevateLabs DevOps Internship 2026**
**Test Date:** Saturday, 28 November 2026

---

## Automated Unit Test Results

```
platform linux -- Python 3.8.10, pytest-8.3.5, pluggy-1.5.0
asyncio: mode=strict

collected 31 items

tests/test_recovery.py::TestRecoveryEngineUnit::test_engine_initializes_empty                   PASSED
tests/test_recovery.py::TestRecoveryEngineUnit::test_cooldown_default_is_300                    PASSED
tests/test_recovery.py::TestRecoveryEngineUnit::test_max_history_bounded                        PASSED
tests/test_recovery.py::TestRecoveryEngineUnit::test_ansible_command_uses_list_not_shell         PASSED
tests/test_recovery.py::TestIntegration::test_webhook_health_endpoint                           PASSED
tests/test_recovery.py::TestIntegration::test_webhook_rejects_missing_auth                      PASSED
tests/test_recovery.py::TestIntegration::test_webhook_rejects_wrong_auth                        PASSED
tests/test_recovery.py::TestIntegration::test_recovery_history_accessible                       PASSED
tests/test_security.py::TestWebhookSecurity::test_valid_bearer_token_accepted                   PASSED
tests/test_security.py::TestWebhookSecurity::test_invalid_token_rejected                        PASSED
tests/test_security.py::TestWebhookSecurity::test_missing_auth_header_rejected                  PASSED
tests/test_security.py::TestWebhookSecurity::test_empty_bearer_rejected                         PASSED
tests/test_security.py::TestWebhookSecurity::test_raw_token_without_bearer_prefix_accepted      PASSED
tests/test_security.py::TestWebhookSecurity::test_partial_match_rejected                        PASSED
tests/test_security.py::TestWebhookSecurity::test_case_sensitive_comparison                     PASSED
tests/test_security.py::TestConfigSecurity::test_recoverable_alerts_allowlist_has_nginx         PASSED
tests/test_security.py::TestConfigSecurity::test_recoverable_alerts_uses_fixed_playbooks        PASSED
tests/test_security.py::TestConfigSecurity::test_webhook_secret_not_logged                      PASSED
tests/test_webhook.py::TestAlertModels::test_alert_model_valid                                  PASSED
tests/test_webhook.py::TestAlertModels::test_alertmanager_payload_model                         PASSED
tests/test_webhook.py::TestAlertModels::test_payload_with_empty_alerts                          PASSED
tests/test_webhook.py::TestAlertModels::test_resolved_payload                                   PASSED
tests/test_webhook.py::TestRecoveryEngine::test_resolved_alert_skipped                          PASSED
tests/test_webhook.py::TestRecoveryEngine::test_unknown_alert_skipped                           PASSED
tests/test_webhook.py::TestRecoveryEngine::test_nginx_down_triggers_ansible                     PASSED
tests/test_webhook.py::TestRecoveryEngine::test_ansible_failure_recorded                        PASSED
tests/test_webhook.py::TestRecoveryEngine::test_cooldown_prevents_duplicate                     PASSED
tests/test_webhook.py::TestRecoveryEngine::test_recovery_history_recorded                       PASSED
tests/test_webhook.py::TestRecoveryEngine::test_stats_counters                                  PASSED
tests/test_webhook.py::TestRecoveryEngine::test_ansible_timeout_handled                         PASSED
tests/test_webhook.py::TestRecoveryEngine::test_ansible_not_found_handled                       PASSED

============================== 31 passed in 1.96s ==============================
```

**Result: 31/31 PASSED**

---

## End-to-End Recovery Test Results

**Test executed:** 28 November 2026, 14:25:40 IST

### Timeline

| Elapsed | Event |
|---:|---|
| t=0s | `docker stop nginx` executed. NGINX confirmed down. |
| t+5s | NGINXDown: inactive |
| t+29s | NGINXDown: pending (probe_success==0 sustained) |
| t+59s | NGINXDown: **firing** — alert forwarded to Alertmanager |
| t+64s approx | Alertmanager group_wait (5s) elapsed — POST /webhook sent |
| t+64s | Recovery webhook received: `status=firing, alertname=NGINXDown` |
| t+64s | Ansible playbook `restart_nginx.yml` launched |
| t+86s | Ansible playbook completed: **21.76 seconds** |
| t+91s approx | Prometheus detects probe_success==1, alert resolves |
| t+96s approx | Alertmanager sends resolved webhook — webhook logs "no action taken" |

### Ansible Playbook Output (from recovery history)

```
NGINX Recovery SUCCESSFUL. Container running: True. HTTP health status: 200.

TASK [Fail task if container is not running after restart] ***
skipping: [localhost] => changed=false
  false_condition: running_status.stdout | trim != 'true'
  skip_reason: Conditional result was False

PLAY RECAP *****
localhost    : ok=8    changed=1    unreachable=0    failed=0    skipped=2    rescued=0    ignored=0
```

### Recovery History (from /recovery/history API)

```json
{
  "stats": {"total": 2, "success": 1, "failure": 0, "skipped": 1},
  "history": [
    {
      "id": "7d25bc60",
      "alert_name": "NGINXDown",
      "alert_status": "resolved",
      "result": "skipped",
      "details": "Alert resolved; no recovery action needed."
    },
    {
      "id": "9b015163",
      "alert_name": "NGINXDown",
      "alert_status": "firing",
      "action": "restart_nginx.yml",
      "result": "success",
      "duration_seconds": 21.76169571599999
    }
  ]
}
```

### Webhook Authentication Tests

| Test | Expected | Result |
|---|---|---|
| POST /webhook with no Authorization header | HTTP 403 | ✅ HTTP 403 |
| POST /webhook with wrong bearer token | HTTP 403 | ✅ HTTP 403 |
| POST /webhook with valid bearer token | HTTP 200 | ✅ HTTP 200 |
| POST /webhook with HighCPUUsage (not in allowlist) | skipped | ✅ skipped |

### Prometheus Config Validation

```
Checking /etc/prometheus/prometheus.yml
  SUCCESS: 1 rule files found
 SUCCESS: /etc/prometheus/prometheus.yml is valid prometheus config file syntax

Checking /etc/prometheus/alert_rules.yml
  SUCCESS: 5 rules found
```

### Service Health Check Results

| Service | URL | Result |
|---|---|---|
| NGINX | http://localhost:8088/health | `healthy` (HTTP 200) |
| Prometheus | http://localhost:9091/-/healthy | `Prometheus Server is Healthy.` |
| Alertmanager | http://localhost:9093/-/healthy | `OK` |
| Grafana | http://localhost:3001/api/health | `{"database":"ok","version":"10.2.3"}` |
| Recovery Webhook | http://localhost:5001/health | `{"status":"healthy","version":"1.0.0"}` |

---

## Known Limitations

### 1. Alertmanager does not interpolate environment variables
Alertmanager YAML does not support `${ENV_VAR}` substitution. The bearer token in
`alertmanager.yml` is a literal value. If `WEBHOOK_SECRET` in `.env` is changed, the
Alertmanager config must be manually updated to match, then services restarted.

**Workaround:** Keep the default value for the demo, or update both files together.

### 2. Docker socket mount
The recovery-webhook container mounts `/var/run/docker.sock` read-write. This gives it
full Docker control over the host — it can start, stop, or delete any container.

**Workaround:** In production, use Tecnativa/docker-socket-proxy to restrict access to
only the `POST /containers/{name}/restart` endpoint.

### 3. Recovery history is in-memory only
Recovery history is stored in a Python list inside the webhook container. It resets on
container restart and is capped at 100 entries.

**Workaround:** Implement SQLite persistence (noted in Future Improvements in README).

### 4. Alert-to-recovery latency is 45–90 seconds minimum
The latency floor is `NGINXDown for 30s` + `group_wait 5s` + Ansible execution (~21s) +
Prometheus probe cycle. This is acceptable for a container restart scenario but not for
sub-second SLAs.

**Workaround:** Reduce `for: 30s` to `for: 10s` and `group_wait` to `0s` for faster
response (at the cost of potential false positives on transient failures).

### 5. Only NGINX recovery is automated
The `RECOVERABLE_ALERTS` allowlist contains only `NGINXDown`. Other alert names are
logged and skipped.

**Workaround:** Add additional entries to the allowlist in `config.py` and write
corresponding Ansible playbooks.

### 6. Node Exporter may show unexpected mount points in WSL2
The `--collector.filesystem.ignored-mount-points` regex in docker-compose.yml covers the
most common WSL2 mounts, but unusual WSL2 configurations may still produce extra disk
usage metrics.

### 7. Grafana `admin123` default password
The default password in `.env.example` and `.env` is `admin123`. It must be changed for
any deployment beyond localhost.

**Workaround:** Set `GRAFANA_ADMIN_PASSWORD` in `.env` before first run.
