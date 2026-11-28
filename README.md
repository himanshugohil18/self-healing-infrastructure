# Self-Healing Infrastructure

> Automated infrastructure monitoring and recovery using Prometheus, Alertmanager, Grafana, Ansible, Python, and Docker.

[![Docker](https://img.shields.io/badge/Docker-28.1.1-blue)](https://www.docker.com/)
[![Prometheus](https://img.shields.io/badge/Prometheus-v2.48.1-orange)](https://prometheus.io/)
[![Grafana](https://img.shields.io/badge/Grafana-10.2.3-yellow)](https://grafana.com/)
[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://python.org/)
[![Ansible](https://img.shields.io/badge/Ansible-8.7.0-red)](https://ansible.com/)

---

## Project Overview

This project implements a fully automated self-healing infrastructure where system failures are detected, triaged, and remediated without manual intervention. When NGINX goes down, the monitoring stack detects it, generates an alert, routes it to a Python webhook service, which triggers an Ansible playbook to restart the container — all within minutes.

---

## Problem Statement

In production environments, application downtime requires fast manual response. On-call engineers must detect failures, diagnose them, and execute recovery steps — often at inconvenient hours. For predictable, well-understood failure modes (such as a crashed container), this manual process introduces unnecessary delay and human error.

This project solves that by encoding the recovery logic once, then letting the monitoring stack execute it automatically whenever a known failure pattern is detected.

---

## Objectives

- Monitor a containerized NGINX application continuously
- Generate structured alerts when NGINX becomes unavailable
- Route critical alerts to an automated recovery service
- Execute Ansible playbooks to restart failed containers
- Verify recovery success through Prometheus health checks
- Visualize infrastructure health and recovery activity in Grafana
- Demonstrate the full workflow end-to-end

---

## Architecture

```mermaid
graph TD
    A[NGINX Container\nport 8088] -->|HTTP /health| B[Blackbox Exporter\nHTTP prober]
    B -->|probe_success metric| C[Prometheus\nport 9090]
    D[Node Exporter\nhost metrics] --> C
    E[Recovery Webhook\nport 5001 /metrics] --> C
    C -->|NGINXDown alert| F[Alertmanager\nport 9093]
    F -->|POST /webhook| E
    E -->|ansible-playbook| G[Ansible Playbook\nrestart_nginx.yml]
    G -->|docker restart nginx| A
    C -->|metrics| H[Grafana\nport 3000]
    F -->|alert state| H
```

### Component Interaction

| Component | Role | Host Port |
|---|---|---|
| NGINX | Demo application | 8088 |
| Prometheus | Metrics collection & alert evaluation | 9091 |
| Blackbox Exporter | HTTP health probing | 9115 (internal only) |
| Alertmanager | Alert routing & deduplication | 9093 |
| Grafana | Visualization & dashboards | 3001 |
| Node Exporter | Host system metrics | 9100 (internal only) |
| Recovery Webhook | Python webhook + recovery logic | 5001 |
| Ansible | Infrastructure automation | — |

### Self-Healing Workflow

```mermaid
sequenceDiagram
    participant P as Prometheus
    participant AM as Alertmanager
    participant W as Recovery Webhook
    participant AN as Ansible
    participant N as NGINX

    N->>N: Container crashes
    P->>P: probe_success == 0 for 30s
    P->>P: NGINXDown alert fires
    P->>AM: Forward NGINXDown
    AM->>AM: Group wait 5s
    AM->>W: POST /webhook (Bearer token)
    W->>W: Validate auth + allowlist
    W->>W: Check cooldown
    W->>AN: ansible-playbook restart_nginx.yml
    AN->>N: docker restart nginx
    N->>N: Container starts
    AN->>N: HTTP health check
    P->>P: probe_success == 1
    P->>AM: Alert resolved
    AM->>W: POST /webhook (resolved)
    W->>W: Log resolved, no action
```

---

## Technologies Used

| Technology | Version | Purpose |
|---|---|---|
| Docker | 28.1.1 | Container runtime |
| Docker Compose | v2.35.1 | Multi-service orchestration |
| NGINX | 1.25.3-alpine | Demo web application |
| Prometheus | v2.48.1 | Metrics & alerting |
| Alertmanager | v0.26.0 | Alert routing |
| Grafana | 10.2.3 | Visualization |
| Node Exporter | v1.7.0 | Host metrics |
| Blackbox Exporter | v0.24.0 | HTTP probing |
| Python | 3.11.7 | Recovery webhook |
| FastAPI | 0.104.1 | Webhook API framework |
| Ansible | 8.7.0 | Recovery automation |
| Ubuntu/WSL2 | — | Host environment |

---

## Repository Structure

```
self-healing-infrastructure/
├── app/
│   └── nginx/
│       ├── Dockerfile
│       ├── nginx.conf
│       └── index.html
├── monitoring/
│   ├── prometheus/
│   │   ├── prometheus.yml
│   │   └── alert_rules.yml
│   ├── alertmanager/
│   │   └── alertmanager.yml
│   └── grafana/
│       ├── provisioning/
│       │   ├── datasources/prometheus.yml
│       │   └── dashboards/dashboards.yml
│       └── dashboards/
│           └── self-healing-dashboard.json
├── recovery/
│   ├── webhook/
│   │   ├── app.py
│   │   ├── config.py
│   │   ├── security.py
│   │   ├── recovery.py
│   │   ├── models.py
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   └── ansible/
│       ├── ansible.cfg
│       ├── inventory.ini
│       └── playbooks/
│           └── restart_nginx.yml
├── scripts/
│   ├── start.sh
│   ├── stop.sh
│   ├── status.sh
│   ├── test-failure.sh
│   └── restore.sh
├── tests/
│   ├── test_webhook.py
│   ├── test_security.py
│   └── test_recovery.py
├── docs/
│   ├── architecture.md
│   ├── implementation.md
│   ├── troubleshooting.md
│   └── demo-guide.md
├── reports/
│   └── internship-report.md
├── logs/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── Makefile
└── README.md
```

---

## Prerequisites

- Docker 20.10+ and Docker Compose v2+
- Python 3.8+ (for running tests)
- `curl` and `wget` (for health checks in scripts)
- 4 GB RAM available for Docker
- Ports 3000, 5001, 8080, 9090, 9093 free

---

## Installation

### 1. Clone or navigate to the project

```bash
cd /home/himanshu/ElevateLabs-Internship/self-healing-infrastructure
```

### 2. Create your environment file

```bash
cp .env.example .env
```

Edit `.env` and set a strong `WEBHOOK_SECRET`:

```bash
WEBHOOK_SECRET=your-secure-random-secret
GRAFANA_ADMIN_PASSWORD=your-grafana-password
```

### 3. Update Alertmanager with your webhook secret

The Alertmanager is pre-configured to send webhooks without authentication tokens at the transport layer (since Alertmanager does not natively interpolate environment variables in YAML). The Python webhook validates the `Authorization: Bearer` header. For the demo, both sides use `change-me-in-production` as the default.

To use a custom secret:
1. Set `WEBHOOK_SECRET` in `.env`
2. Update `monitoring/alertmanager/alertmanager.yml` — add HTTP config to the webhook receiver:
   ```yaml
   webhook_configs:
     - url: 'http://recovery-webhook:5001/webhook'
       http_config:
         authorization:
           credentials: 'your-secret-here'
   ```

### 4. Start the infrastructure

```bash
make up
# or
bash scripts/start.sh
```

---

## Environment Configuration

| Variable | Default | Description |
|---|---|---|
| `WEBHOOK_SECRET` | `change-me-in-production` | Shared secret for webhook auth |
| `GRAFANA_ADMIN_USER` | `admin` | Grafana admin username |
| `GRAFANA_ADMIN_PASSWORD` | `admin123` | Grafana admin password |
| `COOLDOWN_SECONDS` | `300` | Seconds between recovery attempts |
| `LOG_LEVEL` | `INFO` | Webhook log verbosity |

---

## Starting the Project

```bash
# Start all services
make up

# Check service health
make status

# View logs
make logs
```

---

## Accessing the Services

| Service | URL | Credentials |
|---|---|---|
| NGINX App | http://localhost:8088 | — |
| Prometheus | http://localhost:9091 | — |
| Alertmanager | http://localhost:9093 | — |
| Grafana | http://localhost:3001 | admin / admin123 |
| Recovery Webhook | http://localhost:5001/health | — |
| Recovery History | http://localhost:5001/recovery/history | — |

### Grafana Setup

1. Open http://localhost:3001
2. Login with `admin` / `admin123` (or your `.env` values)
3. Navigate to **Dashboards → Self-Healing → Self-Healing Infrastructure**
4. The dashboard auto-refreshes every 30 seconds

### Prometheus

- Targets: http://localhost:9091/targets
- Alert rules: http://localhost:9091/alerts
- Query NGINX status: `probe_success{job="nginx"}`

---

## Failure Simulation

### Automated test

```bash
make simulate-failure
```

This stops the NGINX container. Within 45 seconds:
1. Prometheus detects `probe_success{job="nginx"} == 0`
2. `NGINXDown` alert fires
3. Alertmanager routes it to the recovery webhook
4. Python webhook validates and triggers Ansible
5. Ansible restarts NGINX
6. Prometheus detects recovery

### Manual steps

```bash
# Stop NGINX
docker stop nginx

# Watch Prometheus alerts (in browser)
open http://localhost:9091/alerts

# Watch Alertmanager (in browser)
open http://localhost:9093

# Check recovery history
curl http://localhost:5001/recovery/history | python3 -m json.tool

# Manually restore if needed
make restore
```

### Additional test scenarios

```bash
# Test webhook with invalid auth (expect HTTP 403)
make test-webhook-auth

# Test webhook with valid auth and NGINXDown payload
make test-webhook-valid

# View webhook logs
make logs-webhook
```

---

## Automated Recovery Workflow

The complete flow from failure to recovery:

1. **NGINX fails** — container stops or becomes unresponsive
2. **Blackbox Exporter** probes `http://nginx:80/health` and returns `probe_success=0`
3. **Prometheus** evaluates `probe_success{job="nginx"} == 0` for 30 seconds → fires `NGINXDown`
4. **Alertmanager** receives the alert, waits 5 seconds (group wait), then sends a POST to `http://recovery-webhook:5001/webhook`
5. **Recovery Webhook** (Python/FastAPI):
   - Validates the `Authorization: Bearer` header
   - Checks the alert name against the allowlist (`NGINXDown` → `restart_nginx.yml`)
   - Checks cooldown (300 seconds between attempts)
   - Runs `ansible-playbook -i inventory.ini playbooks/restart_nginx.yml`
6. **Ansible playbook** runs `docker restart nginx`, waits 10 seconds, verifies the container is running, checks HTTP health
7. **Prometheus** detects `probe_success=1` → alert resolves
8. **Alertmanager** sends a resolved webhook → webhook logs it, takes no action
9. **Grafana** dashboard shows the recovery in Recovery Actions panel

---

## Testing

### Unit tests

```bash
# Install test dependencies
pip3 install pytest fastapi httpx pydantic python-dotenv prometheus-client

# Run tests
make test
# or
cd tests && python3 -m pytest -v --tb=short
```

### Validate configuration

```bash
make validate
```

This runs:
- `docker compose config` syntax check
- `promtool check config` on prometheus.yml
- Python syntax checks on webhook modules

---

## Troubleshooting

### Services not starting

```bash
# Check logs
docker compose logs prometheus
docker compose logs recovery-webhook

# Rebuild images
docker compose build --no-cache
```

### NGINX not accessible

```bash
# Check container status
docker ps | grep nginx
# Check NGINX logs
docker logs nginx
# Manual health check
curl http://localhost:8088/health
```

### Webhook not receiving alerts

1. Check Alertmanager is running: http://localhost:9093
2. Check webhook logs: `docker logs recovery-webhook`
3. Verify `WEBHOOK_SECRET` matches between `.env` and alertmanager.yml
4. Test manually: `make test-webhook-valid`

### Ansible not running

```bash
# Check if ansible-playbook is in the container
docker exec recovery-webhook ansible-playbook --version
# Check Docker socket access
docker exec recovery-webhook docker info
```

---

## Security Considerations

- Webhook requests are authenticated with a bearer token (HMAC constant-time comparison)
- All secrets are in `.env`, never committed to Git
- Recovery actions use a fixed allowlist — no arbitrary playbook execution
- Ansible uses subprocess list form (no `shell=True`)
- The Docker socket is mounted read-write in the recovery container (necessary for `docker restart`)
- Node Exporter mounts `/proc`, `/sys`, `/` as read-only
- No services run as root except where required by the base image
- Grafana uses a configurable admin password, not the default `admin`

---

## Limitations

- Alertmanager does not natively support environment variable interpolation in YAML, so the webhook bearer token is configured as a literal value
- The Docker socket mount (`/var/run/docker.sock`) in the recovery container gives it broad Docker control — in production, use Docker API over TLS with a restricted socket proxy
- Alert-to-recovery latency is typically 45–90 seconds (30s alert duration + 5s group wait + Ansible execution)
- Recovery history is stored in-memory and lost on restart
- Currently only NGINX recovery is automated; other services require adding entries to the `RECOVERABLE_ALERTS` allowlist
- Node Exporter disk metrics may show unexpected mount points in WSL2 environments

---

## Future Improvements

- Persistent recovery history (SQLite or PostgreSQL)
- Slack/email notifications for recovery events
- Recovery history Grafana panel from webhook API (requires Infinity plugin)
- Support for more recovery actions (database restart, service scaling)
- mTLS between Alertmanager and the webhook service
- Docker socket proxy (Tecnativa/docker-socket-proxy) to reduce blast radius
- Kubernetes deployment with Helm chart
- Automated test pipeline with GitHub Actions

---

## Author

**Himanshu Gohil** — ElevateLabs DevOps Internship 2026

GitHub: https://github.com/himanshugohil18
