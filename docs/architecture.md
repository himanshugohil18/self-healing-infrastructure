# Architecture — Self-Healing Infrastructure

## System Overview

This project implements a closed-loop self-healing system for a containerised NGINX application.
When NGINX goes down, the system detects the failure, fires an alert, and automatically runs an
Ansible playbook to restart the container — all without human intervention.

The end-to-end flow takes roughly 45–90 seconds from failure to recovery:

1. NGINX stops responding
2. Prometheus detects the probe failure and fires the `NGINXDown` alert after 30 seconds
3. Alertmanager routes the alert to the recovery webhook
4. The webhook validates the request, checks the cooldown, and runs `restart_nginx.yml`
5. Ansible restarts the Docker container and waits for the health check to pass
6. Recovery is recorded in memory and exposed via the `/recovery/history` API

---

## Component Responsibilities

| Component | Image / Source | Role |
|---|---|---|
| **nginx** | `./app/nginx` (custom build) | The monitored application. Serves a web UI on port 80 with a `/health` endpoint. |
| **prometheus** | `prom/prometheus:v2.48.1` | Scrapes metrics from all targets every 15 seconds. Evaluates alert rules. Routes firing alerts to Alertmanager. |
| **alertmanager** | `prom/alertmanager:v0.26.0` | Receives alerts from Prometheus. Groups, deduplicates, and routes them to the appropriate receiver. Sends `NGINXDown` alerts to the recovery webhook. |
| **recovery-webhook** | `./recovery/webhook` (custom build) | FastAPI service that receives Alertmanager webhooks, validates auth, enforces a cooldown, and executes Ansible playbooks. Exposes its own Prometheus metrics. |
| **blackbox-exporter** | `prom/blackbox-exporter:v0.24.0` | Performs active HTTP probes against NGINX's `/health` endpoint. Returns `probe_success` metric that drives the `NGINXDown` alert rule. |
| **node-exporter** | `prom/node-exporter:v1.7.0` | Collects host-level metrics (CPU, memory, disk, network). Used by the `HighCPUUsage`, `HighMemoryUsage`, and `HighDiskUsage` alert rules. |
| **grafana** | `grafana/grafana:10.2.3` | Visualises metrics from Prometheus. Ships with a pre-provisioned "Self-Healing Infrastructure" dashboard. |

---

## Network Topology

Two Docker bridge networks are defined. This separates application traffic from monitoring traffic,
limiting the blast radius if any monitoring component is compromised.

```
┌─────────────────────────────────────────────────────────┐
│  monitoring  (bridge network)                           │
│                                                         │
│  prometheus ──► alertmanager ──► recovery-webhook       │
│       │                                                 │
│       ├──► blackbox-exporter                            │
│       ├──► node-exporter                                │
│       ├──► recovery-webhook (/metrics)                  │
│       └──► grafana                                      │
└────────────────────┬────────────────────────────────────┘
                     │  nginx is on BOTH networks
┌────────────────────▼────────────────────────────────────┐
│  app  (bridge network)                                  │
│                                                         │
│  nginx                                                  │
└─────────────────────────────────────────────────────────┘
```

**Why NGINX is on both networks:** Blackbox Exporter needs to reach `nginx:80` to perform HTTP
probes. Because Blackbox Exporter is on the `monitoring` network, NGINX must also be on `monitoring`
so the two containers can communicate by DNS name. The `app` network exists as a placeholder for
additional app-tier services that should not have direct access to monitoring components.

**Node Exporter** does not need to be on any application network — it accesses host metrics via
bind-mounted `/proc`, `/sys`, and `/` paths, not via the network.

---

## Data Flow

### 1. Metrics Collection

```
Every 15 seconds:
  Prometheus ──GET /probe?target=http://nginx:80/health&module=http_2xx──► Blackbox Exporter
                                                     │
                                                     └──► HTTP GET http://nginx:80/health
                                                               │
                                                      nginx responds 200 OK
                                                               │
                                            probe_success{instance="http://nginx:80/health"} = 1

  Prometheus ──GET /metrics──► node-exporter:9100  (CPU, memory, disk)
  Prometheus ──GET /metrics──► recovery-webhook:5001  (webhook counters, recovery histograms)
  Prometheus ──GET /-/metrics──► prometheus:9090  (self-metrics)
```

### 2. Alert Evaluation

```
Every 15 seconds:
  Prometheus evaluates: probe_success{job="nginx"} == 0
  
  If condition is true for 30 continuous seconds:
    alert NGINXDown transitions:  pending ──► firing
    
  Prometheus sends alert to Alertmanager at alertmanager:9093
```

### 3. Webhook Routing (Alertmanager)

```
Alertmanager receives NGINXDown (firing):
  Route match: alertname == NGINXDown
    → receiver: nginx-recovery-webhook
    → group_wait: 5s   (wait 5s before first send)
    → group_interval: 30s
    → repeat_interval: 5m  (resend every 5 min if still firing)

  POST http://recovery-webhook:5001/webhook
    Authorization: Bearer <WEBHOOK_SECRET>
    Body: Alertmanager v4 JSON payload
```

### 4. Recovery Execution

```
recovery-webhook receives POST /webhook:
  1. Validate Authorization header (constant-time HMAC comparison)
  2. Parse AlertmanagerPayload (Pydantic v2)
  3. For each alert in payload.alerts:
     a. Skip if status == "resolved"
     b. Skip if alertname not in RECOVERABLE_ALERTS allowlist
     c. Skip if cooldown active (< 300s since last recovery for this alert)
     d. Run: ansible-playbook -i /ansible/inventory.ini
                              /ansible/playbooks/restart_nginx.yml -v
  4. Record outcome in in-memory history (capped at 100 entries)
  5. Increment Prometheus counters (recovery_actions_total, webhook_requests_total)
  6. Return JSON result to Alertmanager

ansible-playbook restart_nginx.yml:
  1. Verify Docker daemon is accessible (docker info)
  2. Check nginx container exists
  3. Run: docker restart nginx
  4. Wait 10 seconds
  5. Poll docker ps until container status == running (5 retries × 5s)
  6. Poll GET http://localhost:8080/health until 200 OK (5 retries × 5s)
  7. Report outcome
```

---

## Mermaid Diagram — Component Interactions

```mermaid
graph TD
    subgraph Host
        DOCKER[Docker Socket<br/>/var/run/docker.sock]
        HOST_FS[Host Filesystem<br/>/proc /sys /]
    end

    subgraph "monitoring network"
        PROM[Prometheus<br/>:9090]
        AM[Alertmanager<br/>:9093]
        WEBHOOK[Recovery Webhook<br/>:5001]
        BBE[Blackbox Exporter<br/>:9115]
        NE[Node Exporter<br/>:9100]
        GRAFANA[Grafana<br/>:3000]
    end

    subgraph "app network + monitoring network"
        NGINX[NGINX<br/>:80 → host:8080]
    end

    %% Scraping
    PROM -->|"GET /probe?target=nginx:80/health"| BBE
    BBE -->|"HTTP GET /health"| NGINX
    PROM -->|"GET /metrics"| NE
    PROM -->|"GET /metrics"| WEBHOOK
    PROM -->|self-scrape| PROM

    %% Alerting
    PROM -->|"POST /api/v2/alerts (NGINXDown)"| AM
    AM -->|"POST /webhook + Bearer token"| WEBHOOK

    %% Recovery
    WEBHOOK -->|"ansible-playbook restart_nginx.yml"| DOCKER
    DOCKER -->|"docker restart nginx"| NGINX

    %% Visualisation
    PROM -->|"PromQL queries"| GRAFANA

    %% Host access
    HOST_FS -.->|bind mount| NE
    DOCKER -.->|bind mount| WEBHOOK

    %% User access (host ports)
    USER([Browser / User]) -->|":8080"| NGINX
    USER -->|":9090"| PROM
    USER -->|":9093"| AM
    USER -->|":3000"| GRAFANA
    USER -->|":5001"| WEBHOOK
```

---

## Port Reference

| Port (host) | Container | Protocol | Purpose |
|---:|---|---|---|
| 8080 | nginx | HTTP | Serves the web application and `/health` endpoint |
| 9090 | prometheus | HTTP | Prometheus UI, API, and metrics ingestion |
| 9093 | alertmanager | HTTP | Alertmanager UI and API |
| 3000 | grafana | HTTP | Grafana dashboards |
| 5001 | recovery-webhook | HTTP | Webhook receiver (`POST /webhook`), health (`GET /health`), metrics (`GET /metrics`), history (`GET /recovery/history`) |
| 9115 | blackbox-exporter | HTTP | Probe execution endpoint — internal only, not exposed to host |
| 9100 | node-exporter | HTTP | Node metrics — internal only, not exposed to host |

Blackbox Exporter (9115) and Node Exporter (9100) are intentionally not bound to host ports.
They are only reachable by Prometheus within the `monitoring` network.

---

## Volume and Persistence Design

```
Named Docker volumes (managed by Docker, survive container recreation):

  prometheus_data   → /prometheus inside the prometheus container
                      Stores TSDB blocks. Retention configured to 7 days.
                      If lost, metric history is gone but the system continues to function.

  grafana_data      → /var/lib/grafana inside the grafana container
                      Stores Grafana's internal database (users, annotations, ad-hoc dashboards).
                      The provisioned dashboard (self-healing-dashboard.json) lives in a bind mount
                      so it is always up to date from Git.

  alertmanager_data → /alertmanager inside the alertmanager container
                      Stores alert silences and notification log. If lost, in-flight silence
                      entries are lost but active alerts resume normally on next evaluation.

Bind mounts (source-of-truth from the repository):

  ./monitoring/prometheus/prometheus.yml          → /etc/prometheus/prometheus.yml   (ro)
  ./monitoring/prometheus/alert_rules.yml         → /etc/prometheus/alert_rules.yml  (ro)
  ./monitoring/alertmanager/alertmanager.yml      → /etc/alertmanager/alertmanager.yml (ro)
  ./monitoring/grafana/provisioning               → /etc/grafana/provisioning        (ro)
  ./monitoring/grafana/dashboards                 → /var/lib/grafana/dashboards       (ro)
  ./recovery/ansible                              → /ansible                          (ro)
  /var/run/docker.sock                            → /var/run/docker.sock
  ./logs                                          → /app/logs

The Docker socket bind mount gives the recovery-webhook container the ability to run
docker commands on the host Docker daemon — this is what allows Ansible inside the
container to restart the nginx container.

The ./logs bind mount makes recovery-webhook logs available directly on the host at
./logs/ without needing docker logs.
```

**Recovery history is not persisted.** The in-memory `RecoveryEngine._history` list is reset
when the webhook container restarts. This is acceptable for a lab/demo environment. For
production use, persist this to a database or emit structured log events.

---

## Security Model

### Authentication

The recovery webhook is protected by a shared secret sent as a Bearer token in the
`Authorization` header. Alertmanager is configured with the same secret. The webhook uses
`hmac.compare_digest` for constant-time comparison to prevent timing attacks.

```
Alertmanager → POST /webhook
               Authorization: Bearer <WEBHOOK_SECRET>
```

The secret is configured via the `WEBHOOK_SECRET` environment variable. The default value
(`change-me-in-production`) must be replaced before any real deployment.

### Alert Allowlist

The `RECOVERABLE_ALERTS` dict in `config.py` is the only gate that determines which alerts
may trigger automated remediation. Any alert not in the allowlist is recorded as `skipped`.
Currently only `NGINXDown` is in the allowlist.

### Cooldown

A per-alert cooldown of 300 seconds (5 minutes) prevents alert storms from triggering
repeated restart loops. If NGINX fails repeatedly within the cooldown window, the subsequent
alerts are recorded as `cooldown` and no Ansible run is triggered.

### No shell=True

Ansible is executed via `subprocess.run(cmd, ...)` where `cmd` is a Python list. This
prevents shell injection attacks — none of the arguments are interpolated through a shell.

### Docker Socket Exposure

Mounting `/var/run/docker.sock` into the webhook container is a privileged operation —
any process inside the container can control the host Docker daemon. This is a deliberate
trade-off for the lab scenario. In production, consider:
- Using the Docker API over TLS with a client certificate
- Running Ansible on a separate privileged host that the webhook calls remotely
- Using Kubernetes (if containerised on k8s) so that Ansible restarts a Pod via the API

### NGINX Security Headers

The NGINX configuration adds `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`,
and `X-XSS-Protection: 1; mode=block` on all responses. The `/nginx_status` stub endpoint is
restricted to localhost and RFC-1918 Docker ranges.

### Grafana

Sign-ups are disabled (`GF_USERS_ALLOW_SIGN_UP=false`) and analytics reporting is off
(`GF_ANALYTICS_REPORTING_ENABLED=false`). Admin credentials are set via environment
variables and should be changed from the defaults in `.env`.

### Resource Limits

Every container has explicit `mem_limit` and `cpus` constraints in `docker-compose.yml`
to prevent any single runaway component from starving the host.

| Container | Memory Limit | CPU Limit |
|---|---:|---:|
| nginx | 128 MB | 0.25 |
| prometheus | 512 MB | 0.50 |
| alertmanager | 128 MB | 0.25 |
| grafana | 256 MB | 0.50 |
| recovery-webhook | 256 MB | 0.50 |
| node-exporter | 128 MB | 0.10 |
| blackbox-exporter | 64 MB | 0.10 |
