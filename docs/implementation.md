# Implementation Notes — Self-Healing Infrastructure

This document records the specific design decisions made during implementation, the reasoning
behind each choice, and the trade-offs accepted. It is intended for anyone reading the code
for the first time or evaluating the approach.

---

## Why FastAPI

The recovery webhook service (`recovery/webhook/app.py`) is built with FastAPI rather than
Flask or a plain HTTP server for three reasons:

**Async request handling.** FastAPI runs on ASGI (via Uvicorn). Alertmanager expects the
webhook to respond quickly — if the HTTP response takes too long, Alertmanager may retry.
Because the Ansible playbook can run for 30–120 seconds, the webhook accepts the request
immediately and runs recovery synchronously within the request handler. ASGI means other
requests (health checks, metrics scrapes) are still handled during Ansible execution without
needing to manage threads manually.

**Automatic OpenAPI docs.** FastAPI generates interactive docs at `/docs` and `/redoc` from
the Pydantic model definitions. During development this made it easy to test the webhook
endpoint without writing curl commands by hand.

**Pydantic v2 validation.** The Alertmanager payload is complex and version-dependent.
Pydantic models (`AlertmanagerPayload`, `Alert`, `AlertLabel`) validate the incoming JSON
at the boundary of the service. Using `model_config = {"extra": "allow"}` on `AlertLabel`
and `AlertAnnotation` means extra fields from future Alertmanager versions do not break
deserialization, while required fields (like `alertname`) are still enforced.

---

## Why Blackbox Exporter for NGINX Probing

There are two common ways to get HTTP availability metrics for NGINX into Prometheus:

| Approach | How it works | Why not used here |
|---|---|---|
| `nginx_exporter` / `nginx-prometheus-exporter` | Scrapes NGINX's `stub_status` endpoint. Reports active connections, accepts, requests, etc. | Stub status tells you NGINX is *running*, not that it is *serving HTTP correctly*. If NGINX starts but its config is broken, stub status may still return data. |
| **Blackbox Exporter (chosen)** | Makes a real HTTP GET to the target URL and returns `probe_success=1` if the response matches the expected module (here: `http_2xx`). | Directly answers the question "is this URL returning HTTP 200?" — which is what the alert should care about. |

The Prometheus scrape job for NGINX uses a `relabel_configs` chain to redirect the scrape:

```yaml
- job_name: nginx
  metrics_path: /probe
  params:
    module: [http_2xx]
  static_configs:
    - targets:
        - http://nginx:80/health      # the URL to probe
  relabel_configs:
    - source_labels: [__address__]
      target_label: __param_target   # pass the target URL as a query param
    - source_labels: [__param_target]
      target_label: instance         # label the metric with the URL being probed
    - target_label: __address__
      replacement: blackbox-exporter:9115   # redirect the actual scrape to Blackbox
```

This pattern is standard Prometheus practice. The result is a `probe_success` metric
labelled with `instance="http://nginx:80/health"` and `job="nginx"`. The alert rule is:

```
probe_success{job="nginx"} == 0
```

This fires if Blackbox Exporter cannot reach `nginx:80/health` and get a 2xx response.

---

## Cooldown Implementation

The cooldown prevents an alert storm (Alertmanager resending the same alert every 5 minutes
while NGINX is in a crash loop) from triggering unlimited Ansible runs.

Implementation in `RecoveryEngine` (`recovery/webhook/recovery.py`):

```python
self._last_recovery: Dict[str, datetime] = {}   # alert_name → last recovery time

def _is_in_cooldown(self, alert_name: str) -> bool:
    last = self._last_recovery.get(alert_name)
    if last is None:
        return False
    elapsed = (datetime.utcnow() - last).total_seconds()
    return elapsed < settings.COOLDOWN_SECONDS   # default 300s
```

The cooldown timestamp is only updated on a **successful** recovery. A failed Ansible run
does not reset the cooldown — the next alert will immediately retry. This is intentional:
if Ansible is broken (e.g. wrong playbook path), you do not want a 5-minute wait before
the next attempt.

The cooldown is per `alert_name`, not per `instance` or `fingerprint`. All `NGINXDown`
alerts share one cooldown bucket, which is correct here because there is only one NGINX
instance. For multi-instance environments this would need to be keyed on `(alert_name, instance)`.

The cooldown period is configurable via the `COOLDOWN_SECONDS` environment variable (default 300).

---

## Ansible Execution via subprocess List

Ansible is invoked without `shell=True`:

```python
cmd = [
    "ansible-playbook",
    "-i", inventory_path,
    playbook_path,
    "-v",
]

proc = subprocess.run(
    cmd,
    capture_output=True,
    text=True,
    timeout=120,
    env=env,
)
```

Using a list instead of a shell string means the OS `execvp` call receives each argument
as a separate token. No shell interprets the values, so none of the variables (`inventory_path`,
`playbook_path`) can inject shell metacharacters even if an attacker could control the alert
name. Using `shell=True` with interpolated strings is a common injection vector; this
implementation avoids it entirely.

The `timeout=120` seconds limit prevents a hung Ansible run from blocking the webhook
indefinitely. Alertmanager will resend the alert, and the next run will also time out,
so this effectively acts as a circuit breaker.

`env=env` passes a copy of the current environment with two overrides:

```python
env["ANSIBLE_CONFIG"] = ansible_cfg     # point to the in-container ansible.cfg
env["ANSIBLE_FORCE_COLOR"] = "0"        # keep logs clean (no ANSI escape codes)
```

---

## In-Memory Recovery History

`RecoveryEngine` stores the last N recovery records in a plain Python list:

```python
self._history: List[RecoveryRecord] = []
```

Bounded by `MAX_RECOVERY_HISTORY` (default 100):

```python
if len(self._history) > settings.MAX_RECOVERY_HISTORY:
    self._history = self._history[-settings.MAX_RECOVERY_HISTORY:]
```

Each `RecoveryRecord` is a Pydantic model with fields: `id` (8-char UUID prefix), `timestamp`,
`alert_name`, `alert_status`, `fingerprint`, `action` (playbook filename), `result`
(`success` / `failure` / `skipped` / `cooldown`), `details`, and `duration_seconds`.

The history is exposed at `GET /recovery/history` and includes aggregate stats:

```json
{
  "stats": {"total": 5, "success": 3, "failure": 1, "skipped": 1},
  "history": [ ... ]   // newest first
}
```

**Trade-off accepted:** history is lost on container restart. For a demo this is fine.
In production, options are:
- Persist records to SQLite or PostgreSQL
- Emit structured log lines and ship to a log aggregator
- Write records to a volume-mounted JSON file

The `RecoveryEngine` is instantiated as a module-level singleton in `recovery.py`:

```python
recovery_engine = RecoveryEngine()
```

FastAPI imports this at startup, so the same instance is shared across all requests
within one process. This is safe because Uvicorn runs in a single process (no workers
configured), so there is no shared-memory race condition. If you scale to multiple
workers, the history would need to move to a shared backend.

---

## Prometheus Metrics Exposed by the Webhook Service

The webhook exposes a standard `/metrics` endpoint using the official `prometheus_client`
Python library. Prometheus scrapes this at `recovery-webhook:5001/metrics` every 15 seconds
(configured in `prometheus.yml` as job `recovery-webhook`).

| Metric | Type | Labels | What it measures |
|---|---|---|---|
| `webhook_requests_total` | Counter | `status` (`received`, `processed`) | Total POST requests to `/webhook` |
| `recovery_actions_total` | Counter | `alert_name`, `result` | Total recovery outcomes by alert and result type |
| `recovery_duration_seconds` | Histogram | `alert_name` | Distribution of Ansible playbook run times |
| `recovery_webhook_up` | Gauge | — | Set to 1 on startup, 0 on shutdown |

These metrics allow you to build Grafana panels showing:
- Recovery success/failure rate over time
- Alert storm frequency (spikes in `webhook_requests_total`)
- Ansible execution time trends
- Whether the webhook process itself is running (`recovery_webhook_up`)

---

## Alert Routing Logic in Alertmanager

The `alertmanager.yml` defines a route tree with a default catch-all and one specific route:

```yaml
route:
  group_by: ['alertname', 'severity']
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 5m
  receiver: 'default-receiver'       # catch-all: does nothing
  routes:
    - match:
        alertname: NGINXDown
      receiver: 'nginx-recovery-webhook'
      group_wait: 5s                  # fire faster than the default 10s
      group_interval: 30s
      repeat_interval: 5m             # resend every 5 min if still firing
```

**`group_wait: 5s`** — when Alertmanager first receives `NGINXDown`, it waits 5 seconds
before sending the notification. This short window collapses duplicate alerts that arrive
together (e.g. if Prometheus sends the same alert twice within a scrape cycle).

**`repeat_interval: 5m`** — if NGINX is still down after 5 minutes, Alertmanager resends
the webhook. Combined with the 5-minute cooldown in the recovery service, this means
the system will attempt recovery again after the cooldown expires.

**`send_resolved: true`** on the webhook receiver means Alertmanager also sends a payload
with `status: resolved` when NGINX comes back up. The recovery engine receives this and
records a `skipped` entry — no action needed because the service is already healthy.

**Inhibit rule:** The config includes an inhibit rule that suppresses `warning`-severity
alerts when a `critical` alert is active for the same `alertname` and `instance`. In
practice this means if `NGINXDown` (critical) is firing, any warning-level alert for
the same NGINX instance is silenced — preventing noise.

**`default-receiver`** is configured as an empty receiver (`name: 'default-receiver'` with
no `webhook_configs`). All alerts that do not match a specific route (like `HighCPUUsage`,
`HighMemoryUsage`, `HighDiskUsage`, `TargetUnavailable`) go here and are silently dropped.
In a real deployment these would route to a notification channel (PagerDuty, Slack, email).

---

## Grafana Provisioning vs Manual Setup

Grafana is configured entirely through file-based provisioning rather than the UI. This
means the dashboard and datasource are version-controlled and the Grafana instance arrives
fully configured on first boot.

**Datasource provisioning** (`monitoring/grafana/provisioning/datasources/`):
Defines the Prometheus datasource pointing at `http://prometheus:9090`. Grafana reads
this on startup and creates the datasource automatically. No manual "Add datasource" step needed.

**Dashboard provisioning** (`monitoring/grafana/provisioning/dashboards/`):
Tells Grafana to scan `/var/lib/grafana/dashboards` for JSON files and load them as
read-only provisioned dashboards. The actual dashboard JSON lives at:

```
monitoring/grafana/dashboards/self-healing-dashboard.json
```

This file is bind-mounted into the container at `/var/lib/grafana/dashboards/`.

**Why read-only provisioned dashboards?** Changes made to a provisioned dashboard in the
UI are discarded on restart. This is intentional — the JSON file in Git is the source of
truth. To update the dashboard, edit the JSON file and restart Grafana (or trigger a reload
via `GET /api/admin/provisioning/dashboards/reload`).

**Trade-off vs manual setup:** Manual setup through the Grafana UI is faster for
one-off experimentation but does not survive a `make clean` (which removes the
`grafana_data` volume). Provisioning survives because the files are in the repository.

---

## NGINX Health Endpoint Design

The NGINX `/health` endpoint returns `200 OK` with body `healthy\n` via a plain `return`
directive — no upstream, no file read:

```nginx
location /health {
    access_log off;
    add_header Content-Type text/plain;
    return 200 'healthy\n';
}
```

`access_log off` prevents health check requests from flooding the access log.
The Blackbox Exporter `http_2xx` module is satisfied by any 2xx response, so the body
content is irrelevant to Prometheus but is useful for manual `curl` checks.

The Docker healthcheck in `docker-compose.yml` also hits this endpoint:

```yaml
healthcheck:
  test: ["CMD", "wget", "-qO-", "http://localhost:80/health"]
  interval: 10s
  timeout: 5s
  retries: 3
  start_period: 10s
```

This means Docker marks the container as `healthy` or `unhealthy` independently of
Prometheus. The `restart: unless-stopped` policy on the NGINX container means Docker
will not restart it on its own — only the Ansible playbook does that in this design.
This keeps the self-healing loop clearly owned by the monitoring stack rather than
implicitly by Docker's restart policy.

---

## Ansible Inventory and Connection

The Ansible inventory uses a `local` group with `ansible_connection=local`:

```ini
[local]
localhost ansible_connection=local

[local:vars]
ansible_python_interpreter=/usr/bin/python3
nginx_container_name=nginx
compose_project=self-healing-infrastructure
```

`ansible_connection=local` means Ansible runs commands directly in the same process
environment (no SSH). Since the playbook runs Docker commands and the Docker socket
is bind-mounted into the webhook container, Ansible can call `docker restart nginx`
directly. There is no SSH key management required.

`ansible_python_interpreter=/usr/bin/python3` avoids Ansible auto-detection,
which can be slow and may select the wrong interpreter in a container environment.
