# Demo Guide — Self-Healing Infrastructure

This guide walks through the live demonstration from start to finish.
It covers what to open, what to run, what to show, and what to say at each step.

---

## Pre-Demo Checklist

Run these checks **before** the demo starts. If anything fails, see the troubleshooting guide.

```bash
# 1. Start the full stack (if not already running)
make up

# 2. Wait ~30 seconds for services to initialise, then verify
make status
```

Expected `make status` output — all checks must show `[OK]`:

```
  [OK]   NGINX Health: http://localhost:8080/health
  [OK]   Prometheus: http://localhost:9090/-/healthy
  [OK]   Alertmanager: http://localhost:9093/-/healthy
  [OK]   Grafana: http://localhost:3000/api/health
  [OK]   Webhook Health: http://localhost:5001/health
```

**Browser tabs to open in advance:**

| Tab | URL | What you will show |
|---|---|---|
| Tab 1 | http://localhost:8080 | NGINX web application running |
| Tab 2 | http://localhost:9090/targets | Prometheus scrape targets all UP |
| Tab 3 | http://localhost:9090/alerts | Alert states (pending → firing) |
| Tab 4 | http://localhost:9093/#/alerts | Alertmanager active alerts |
| Tab 5 | http://localhost:3000 | Grafana dashboard |
| Tab 6 | http://localhost:5001/recovery/history | Recovery history API |
| Terminal | — | Run commands and watch logs |

**Log in to Grafana before the demo:**
- URL: http://localhost:3000
- Username: `admin`
- Password: `admin123` (or whatever is in your `.env`)
- Navigate to: Dashboards → Self-Healing Infrastructure

**Confirm the Grafana dashboard loads with live data** — all panels should show metrics,
not "No data". If panels are empty, wait 30 more seconds for the first scrape to complete.

**Run a quick end-to-end test before the audience arrives:**

```bash
# Optional: do a dry run of the full scenario first
make simulate-failure
# Wait ~90 seconds
# Confirm NGINX came back
curl http://localhost:8080/health
# Then reset for the real demo:
make clean && make up
```

---

## Live Demo Script

### Step 1 — Show NGINX Running

**Tab:** http://localhost:8080

**What to show:** The NGINX web application is live. The page has a custom UI for the demo.

**Say:**
> "Here is our application — a containerised NGINX server. It is running in Docker and
> is the target of our self-healing system. Any service failure here is what we want to
> automatically detect and recover from."

**Terminal:**
```bash
curl http://localhost:8080/health
# Output: healthy
```

> "The `/health` endpoint returns `healthy`. This is what Prometheus's probe monitors."

**Expected time:** 1 minute

---

### Step 2 — Show Prometheus Targets

**Tab:** http://localhost:9090/targets

**What to show:** All scrape targets in the UP state.

| Job | Target | Expected state |
|---|---|---|
| nginx | http://nginx:80/health | UP |
| blackbox | blackbox-exporter:9115 | UP |
| node | node-exporter:9100 | UP |
| recovery-webhook | recovery-webhook:5001 | UP |
| prometheus | localhost:9090 | UP |

**Say:**
> "Prometheus is scraping five targets. The important one is the `nginx` job — this is not
> scraping NGINX directly. It's asking Blackbox Exporter to make a real HTTP request to
> NGINX's health endpoint and report whether it got a 200 OK back. That's
> `probe_success = 1` right now."

**Show the query:**

Go to `http://localhost:9090/graph`, type `probe_success{job="nginx"}` and press Execute.

> "The metric `probe_success` is currently `1`. Our alert rule fires when this drops to `0`
> for more than 30 continuous seconds."

**Expected time:** 2 minutes

---

### Step 3 — Show Grafana Dashboard

**Tab:** http://localhost:3000 → Self-Healing Infrastructure dashboard

**What to show and say for each panel:**

**NGINX Availability panel:**
> "This panel shows `probe_success` over time. It's been 1 (healthy) the whole time.
> Watch this panel after we trigger the failure — you will see it drop to 0."

**Recovery Actions panel:**
> "This shows the `recovery_actions_total` counter from the webhook service. Right now it
> is 0. Each successful Ansible recovery increments this by 1."

**Webhook Health (recovery_webhook_up):**
> "This gauge is set to 1 on startup and 0 on shutdown by the webhook service itself.
> It tells us the recovery automation is online."

**Node metrics (CPU/Memory):**
> "These come from Node Exporter — CPU and memory usage of the host. We have alert rules
> for these too, but they're informational only — they don't trigger automated recovery."

**Expected time:** 3 minutes

---

### Step 4 — Run simulate-failure

**Terminal:**
```bash
make simulate-failure
```

**What happens:**
1. The script confirms NGINX is currently healthy
2. It runs `docker stop nginx`
3. It prints monitoring URLs to watch

**Say:**
> "I'm now simulating a production failure — stopping the NGINX container as if it crashed
> or was killed by OOM. The key thing to watch: I am not going to do *anything* to bring
> it back. The system will detect and recover on its own."

**What to show immediately after:**

Switch to Tab 1 (http://localhost:8080):
```bash
curl http://localhost:8080/health
# Connection refused — NGINX is down
```

> "NGINX is confirmed down. The clock starts now."

**Expected time for this step:** 1 minute

---

### Step 5 — Show Prometheus Alert Firing

**Tab:** http://localhost:9090/alerts

**Timeline:**
- **~15 seconds** after `docker stop nginx`: Prometheus detects `probe_success == 0`, alert enters `Pending` state
- **~30 seconds** after `docker stop nginx`: 30-second `for` duration satisfied, alert transitions to `Firing`

**Say while waiting:**
> "Prometheus evaluates our alert rule every 15 seconds. The rule requires `probe_success == 0`
> for a continuous 30 seconds before it fires — this `for` duration prevents false positives
> from transient blips."

Watch the page refresh. First you will see:

```
NGINXDown  PENDING  ...
```

Then after 30 seconds:

```
NGINXDown  FIRING  ...
```

**Say:**
> "There it is — `NGINXDown` is now `Firing`. Prometheus has sent this alert to Alertmanager."

**Expected time for this step:** 45 seconds (from stopping NGINX to Firing)

---

### Step 6 — Show Alertmanager Alert

**Tab:** http://localhost:9093/#/alerts

**What to show:** The `NGINXDown` alert appears in the Alertmanager UI.

**Say:**
> "Alertmanager received the alert from Prometheus. It has a routing rule that matches
> `alertname == NGINXDown` and sends it specifically to the recovery webhook receiver,
> not the default no-op receiver. After a 5-second group-wait, it dispatched the webhook."

Point out the labels in the Alertmanager UI:
- `alertname: NGINXDown`
- `severity: critical`
- `recovery: "true"` (the custom label we added to this alert rule)

**Expected time for this step:** 30 seconds

---

### Step 7 — Show Recovery Webhook Logs

**Terminal:**
```bash
make logs-webhook
```

**What to look for in the logs:**

```
Webhook received: status=firing alerts=1
Processing alert: name=NGINXDown status=firing fingerprint=...
Triggering recovery for 'NGINXDown' via playbook 'restart_nginx.yml'
Running ansible-playbook: ansible-playbook -i /ansible/inventory.ini ...
Ansible playbook succeeded in 32.4s
```

**Say:**
> "The webhook received the POST from Alertmanager. It validated the auth token, checked
> that `NGINXDown` is in the allowlist of recoverable alerts, confirmed we are not in
> a cooldown window, and started the Ansible playbook."

**Also show the recovery history API in the browser:**

**Tab:** http://localhost:5001/recovery/history

The JSON response shows the in-progress or completed recovery attempt.

**Expected time for this step:** 1 minute

---

### Step 8 — Show Ansible Running

The Ansible output is captured by the webhook and appears in the logs you are already watching.

**What to show in the logs:**

```
PLAY [Restart NGINX Container] *****

TASK [Check Docker is accessible] *****
ok: [localhost]

TASK [Restart NGINX container] *****
changed: [localhost]

TASK [Wait for container startup] *****
Pausing for 10 seconds

TASK [Verify container is running] *****
ok: [localhost]

TASK [Check NGINX HTTP health] *****
ok: [localhost]

TASK [Report recovery outcome] *****
ok: [localhost] => {
    "msg": "NGINX recovery complete. Container running: True. HTTP status: 200"
}

PLAY RECAP *****
localhost    : ok=6  changed=1  failed=0  ...
```

**Say:**
> "Ansible ran the `restart_nginx.yml` playbook locally inside the webhook container.
> It used the Docker socket to run `docker restart nginx`. After restarting, it polled
> the Docker API to confirm the container is running, then polled the HTTP health
> endpoint to confirm NGINX is serving requests. All checks passed."

**Expected time for this step:** 30–60 seconds (Ansible runs in this window)

---

### Step 9 — Show NGINX Back Up

**Tab 1:** http://localhost:8080

Refresh the page — the application is back.

```bash
curl http://localhost:8080/health
# Output: healthy
```

**Tab 2:** http://localhost:9090/targets

The `nginx` job shows UP again.

**Tab 3:** http://localhost:9090/alerts

After NGINX recovers, `probe_success` returns to 1. The `NGINXDown` alert enters `resolved`
state. Alertmanager sends a resolved notification to the webhook (which records it as `skipped`).

**Grafana:** The NGINX availability panel shows the dip and recovery as a visible gap.

**Say:**
> "NGINX is back. The total time from failure to recovery was approximately 90 seconds —
> 30 seconds for Prometheus to confirm the failure, 5 seconds for Alertmanager group-wait,
> and about 50 seconds for Ansible to restart and verify NGINX."

**Expected time for this step:** 30 seconds

---

### Step 10 — Show Recovery History

**Tab:** http://localhost:5001/recovery/history

```bash
curl http://localhost:5001/recovery/history | python3 -m json.tool
```

**What to highlight in the JSON:**

```json
{
  "stats": {
    "total": 2,
    "success": 1,
    "failure": 0,
    "skipped": 1
  },
  "history": [
    {
      "id": "a1b2c3d4",
      "timestamp": "2026-11-28T07:00:00Z",
      "alert_name": "NGINXDown",
      "alert_status": "resolved",
      "action": "restart_nginx.yml",
      "result": "skipped",
      "details": "Alert resolved; no recovery action needed."
    },
    {
      "id": "e5f6a7b8",
      "timestamp": "2026-11-27T07:00:00Z",
      "alert_name": "NGINXDown",
      "alert_status": "firing",
      "action": "restart_nginx.yml",
      "result": "success",
      "details": "Playbook completed successfully...",
      "duration_seconds": 32.4
    }
  ]
}
```

**Say:**
> "The recovery history API shows every action the system took. We have one successful
> recovery — the Ansible playbook ran for 32 seconds — and one skipped entry for the
> resolved notification. The stats give us an at-a-glance success rate. This is also
> where the cooldown is tracked: the next `NGINXDown` alert within 5 minutes would be
> blocked until the cooldown expires."

**Expected time for this step:** 2 minutes

---

## Full Demo Timeline Summary

| Step | Action | Duration |
|---|---|---|
| Pre-demo setup | `make up` + verify status | 2–3 min |
| Step 1 | Show NGINX running | 1 min |
| Step 2 | Show Prometheus targets | 2 min |
| Step 3 | Show Grafana dashboard | 3 min |
| Step 4 | Run `make simulate-failure` | 1 min |
| Step 5 | Watch Prometheus alert fire | 45 sec |
| Step 6 | Show Alertmanager | 30 sec |
| Step 7 | Show webhook logs | 1 min |
| Step 8 | Show Ansible output | 30–60 sec |
| Step 9 | Show NGINX recovered | 30 sec |
| Step 10 | Show recovery history | 2 min |
| **Total** | | **~15 minutes** |

---

## Interview Talking Points

Use these when answering questions about the design.

### "Why not just use Docker's restart policy?"

> Docker's `restart: always` would restart the container automatically, but it has no
> awareness of *why* it failed, no alert system, no audit trail, no cooldown, and no
> integration with a monitoring stack. This system shows the full observability loop:
> detect → alert → route → recover → verify → record. That's what production
> self-healing looks like.

### "What would you change to make this production-ready?"

> Several things. First, replace the shared secret with mutual TLS between Alertmanager
> and the webhook. Second, persist recovery history to a database instead of in-memory.
> Third, remove the Docker socket mount — instead have a privileged "executor" service
> that the webhook calls via an internal API. Fourth, add a dead man's switch: if the
> webhook itself goes down, something should alert. Fifth, add notification routing in
> Alertmanager for the alerts that currently go to the no-op default receiver.

### "How does the cooldown prevent a restart loop?"

> If NGINX keeps crashing immediately after restart, the alert re-fires within seconds.
> Without a cooldown, Ansible would run continuously, potentially making things worse.
> The 5-minute cooldown means only one automated recovery attempt happens per alert
> per 5 minutes. Combined with Alertmanager's `repeat_interval: 5m`, the system will
> try once, wait, then try again — giving operators time to notice a persistent failure.

### "Why Blackbox Exporter instead of nginx_exporter?"

> `nginx_exporter` scrapes NGINX's stub_status endpoint and reports connection counts.
> It tells you NGINX is responding to management requests, but not necessarily that
> it is serving your application correctly. Blackbox Exporter makes a real HTTP GET
> to the application endpoint and checks for a 2xx response — the same test a user
> would run. It directly answers the question we care about.

### "Why FastAPI for the webhook?"

> Three reasons: Pydantic gives me request validation at the boundary so I don't have
> to write manual checks; async ASGI means health check requests don't block while
> Ansible is running; and the auto-generated OpenAPI docs at `/docs` made development
> faster. Flask would also work but would require more boilerplate for the same result.

### "What happens if the webhook service itself goes down?"

> Alertmanager retries failed webhook deliveries. If the webhook container is down,
> alerts queue in Alertmanager until it comes back. The recovery webhook has
> `restart: unless-stopped` in Docker Compose, so Docker will restart it automatically
> if it crashes. The `recovery_webhook_up` gauge (set to 0 on shutdown) lets Prometheus
> alert on webhook downtime — though that alert currently goes to the no-op receiver,
> which is a gap to fix for production.

### "How does Ansible get to the Docker daemon?"

> The webhook container has `/var/run/docker.sock` bind-mounted from the host. This is
> the Unix socket that the Docker daemon listens on. Any process with access to the socket
> can control Docker. Inside the container, the Ansible playbook runs `docker restart nginx`
> as a local shell command, which goes through the socket to the host daemon. It's
> privileged — a compromised webhook container could control all Docker containers on
> the host — which is why in production you would isolate this with a dedicated executor
> service and mTLS.

### "Could you scale this to multiple services?"

> Yes. To add a new recoverable service: write an Ansible playbook for it, add an entry
> to the `RECOVERABLE_ALERTS` dict in `config.py`, write a Prometheus alert rule that
> fires when it fails, and add a matching route in Alertmanager. The webhook and engine
> are fully generic — they key on `alertname` and look up the corresponding playbook.
> Multiple services with separate cooldown buckets all share one webhook instance.
