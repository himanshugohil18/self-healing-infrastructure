# Self-Healing Infrastructure with Prometheus, Alertmanager, Grafana, Ansible, Python, and Docker

**Author:** Himanshu Gohil  
**Organization:** ElevateLabs  
**Internship Domain:** DevOps Engineering  
**Date:** November 2026  

---

## 1. Introduction

Modern infrastructure demands high availability and rapid incident response. As systems scale, manual intervention during failures becomes a bottleneck — slow, error-prone, and unsustainable at scale. Site Reliability Engineering (SRE) addresses this through automation: encoding known recovery procedures so they execute without human action.

This project was undertaken as part of the ElevateLabs DevOps Internship to demonstrate practical SRE automation skills by building a complete self-healing infrastructure system from scratch. The implementation monitors a containerized NGINX web application, detects failures through Prometheus alerting, routes alerts through Alertmanager to a custom Python recovery service, and executes Ansible automation to restore service availability — all running locally in Docker Compose.

---

## 2. Abstract

This project implements an automated infrastructure monitoring and recovery system using industry-standard open-source tools. NGINX serves as the monitored application, running as a Docker container. Prometheus continuously probes NGINX availability through the Blackbox Exporter and collects host system metrics via Node Exporter. When NGINX becomes unavailable for 30 seconds, Prometheus fires an `NGINXDown` alert, which Alertmanager routes to a Python webhook service built with FastAPI.

The webhook service authenticates the request, validates the alert name against an allowlist, enforces a cooldown period to prevent duplicate recovery attempts, then executes an Ansible playbook via subprocess. The playbook restarts the NGINX Docker container and verifies HTTP health before completing. Recovery metrics are exposed to Prometheus and visualized in Grafana. The end-to-end workflow demonstrates detection-to-recovery automation within 60–90 seconds of a container failure.

---

## 3. Tools Used

| Tool | Version | Purpose |
|---|---|---|
| Docker | 28.1.1 | Container runtime for all services |
| Docker Compose | v2.35.1 | Multi-service orchestration |
| NGINX | 1.25.3-alpine | Demo web application and health endpoint |
| Prometheus | v2.48.1 | Metrics collection and alert rule evaluation |
| Blackbox Exporter | v0.24.0 | HTTP availability probing for NGINX |
| Node Exporter | v1.7.0 | Host CPU, memory, disk metrics |
| Alertmanager | v0.26.0 | Alert grouping, routing, and webhook delivery |
| Grafana | 10.2.3 | Infrastructure health visualization and dashboards |
| Python | 3.11.7 | Recovery webhook service implementation |
| FastAPI | 0.104.1 | REST API framework for the webhook service |
| Pydantic | 2.5.0 | Alertmanager payload validation |
| Ansible | 8.7.0 | NGINX container restart automation |
| pytest | — | Automated unit and integration testing |
| Ubuntu / WSL2 | — | Host operating environment |

---

## 4. Steps Involved in Building the Project

### Step 1: Architecture Design
Designed the end-to-end workflow connecting Prometheus, Alertmanager, Python, and Ansible. Identified Blackbox Exporter as the correct tool for external HTTP probing (more accurate than NGINX status metrics for availability alerting). Defined security boundaries: bearer token auth, subprocess list form, fixed playbook allowlist.

### Step 2: NGINX Application
Built a custom NGINX Docker image (`nginx:1.25.3-alpine`) with a dedicated `/health` endpoint returning HTTP 200, gzip compression, security headers, and a status page. The health endpoint allows Blackbox Exporter to probe availability accurately.

### Step 3: Prometheus Configuration
Configured Prometheus with five scrape jobs: itself, NGINX (via Blackbox Exporter), Blackbox Exporter, Node Exporter, and the recovery webhook. Wrote alert rules for `NGINXDown` (30s duration, critical), `HighCPUUsage` (90%, 2m), `HighMemoryUsage` (90%, 2m), and `TargetUnavailable` (1m).

### Step 4: Alertmanager Routing
Configured Alertmanager to route `NGINXDown` alerts to the recovery webhook with a 5-second group wait and 5-minute repeat interval. All other alerts go to a default receiver. Inhibit rules suppress redundant warning alerts when a critical is active.

### Step 5: Python Recovery Webhook
Built a FastAPI service with five components: `config.py` (settings via environment variables), `models.py` (Pydantic validation), `security.py` (bearer token authentication with HMAC constant-time comparison), `recovery.py` (recovery engine with cooldown and history), and `app.py` (FastAPI app with Prometheus metrics). The service exposes `/health`, `/metrics`, `/webhook`, and `/recovery/history`.

### Step 6: Ansible Automation
Created an Ansible playbook (`restart_nginx.yml`) that runs on `localhost` with `ansible_connection=local`. The playbook checks Docker access, restarts the named container, waits for startup, verifies the container is running, and validates HTTP health with retries.

### Step 7: Grafana Dashboard
Provisioned Grafana with a Prometheus datasource and a 12-panel dashboard covering NGINX availability, CPU/memory/disk gauges, response time timeseries, Prometheus target health, and recovery action counts. All panels use real metrics — no synthetic data.

### Step 8: Docker Compose Integration
Orchestrated all seven services (NGINX, Prometheus, Alertmanager, Grafana, Node Exporter, Blackbox Exporter, Recovery Webhook) in a single `docker-compose.yml` with dedicated networks, named volumes, health checks, restart policies, and resource limits.

### Step 9: Testing
Wrote three pytest test files: `test_webhook.py` (model validation, Ansible triggering, failure handling), `test_security.py` (bearer token verification, allowlist checks), `test_recovery.py` (cooldown logic, subprocess list verification, integration tests). Security-critical behaviors — no `shell=True`, no arbitrary playbook paths — are explicitly tested.

### Step 10: Documentation and Scripts
Created operational shell scripts (`start.sh`, `stop.sh`, `status.sh`, `test-failure.sh`, `restore.sh`) and a Makefile with 15 targets. Wrote architecture, implementation, troubleshooting, and demo-guide documentation.

---

## 5. Conclusion

This project successfully demonstrates the core SRE principle of reducing toil through automation. The implemented system detects NGINX failures within 45 seconds and executes recovery automatically, without human intervention. The architecture follows production practices: authenticated webhooks, allowlist-driven recovery, cooldown protection, structured logging, and infrastructure-as-code.

Building this project provided hands-on experience with the complete observability and automation stack used by DevOps and SRE teams: Prometheus for metrics and alerting, Alertmanager for intelligent alert routing, Grafana for visualization, Python for custom automation services, and Ansible for infrastructure management. The project is extensible — additional services can be monitored and their recovery procedures automated by adding entries to the alert allowlist and corresponding Ansible playbooks.

The internship deepened practical understanding of how monitoring, alerting, automation, and containerization work together to build reliable, self-maintaining infrastructure.

---

*Repository: ElevateLabs-Internship/self-healing-infrastructure*  
*Internship Program: ElevateLabs DevOps Engineering, 2026*
