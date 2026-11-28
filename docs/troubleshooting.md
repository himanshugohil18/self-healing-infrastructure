# Troubleshooting Guide — Self-Healing Infrastructure

This guide covers the most common failure modes, what causes them, and how to fix them.
Start every investigation with `make status` to get a quick overview of container health.

```bash
make status
```

---

## Quick Diagnostic Reference

```bash
# Overall status
make status

# All container logs (last 50 lines, follow)
make logs

# Specific service logs
make logs-webhook
make logs-prometheus
docker compose logs -f grafana
docker compose logs -f nginx
docker compose logs -f alertmanager

# Container health states
docker compose ps

# Check if a URL is responding
curl -sf http://localhost:8080/health && echo OK
curl -sf http://localhost:9090/-/healthy && echo OK
curl -sf http://localhost:9093/-/healthy && echo OK
curl -sf http://localhost:3000/api/health && echo OK
curl -sf http://localhost:5001/health && echo OK
```

---

## Issue A: Services Fail to Start

### Symptom
`make up` exits with errors, or containers show `Exited` immediately in `docker compose ps`.

### Cause 1: Port already in use

```
Error response from daemon: Ports are not available: listen tcp 0.0.0.0:9090: bind: address already in use
```

**Fix:** Find and stop the process using the port.

```bash
# Find the PID using the port
sudo lsof -i :9090
sudo ss -tlnp | grep 9090

# Kill it, or stop whatever service owns it
sudo kill -9 <PID>

# Common culprits:
# Port 9090 — another Prometheus instance
# Port 3000 — Grafana already running, or Node.js dev server
# Port 5001 — another Flask/FastAPI app
```

If you cannot stop the service on that port, change the host-side port in `docker-compose.yml`:

```yaml
ports:
  - "9091:9090"   # maps host 9091 to container 9090
```

### Cause 2: Docker image build failure

```
ERROR [recovery-webhook 4/5] RUN pip install --no-cache-dir -r requirements.txt
```

**Fix:** Build in isolation to see the full error.

```bash
docker compose build recovery-webhook

# If pip fails due to network issues:
docker compose build --no-cache recovery-webhook

# Check Docker has internet access:
docker run --rm alpine wget -qO- https://pypi.org/pypi/fastapi/json | head -5
```

### Cause 3: Docker daemon not running

```
Cannot connect to the Docker daemon at unix:///var/run/docker.sock
```

**Fix:**

```bash
sudo systemctl start docker
sudo systemctl status docker

# Verify your user is in the docker group
groups $USER
# If not: sudo usermod -aG docker $USER  (then log out and back in)
```

### Cause 4: `.env` file missing

The recovery-webhook reads `WEBHOOK_SECRET` from the environment. If `.env` is absent,
it falls back to `change-me-in-production`, which must match Alertmanager's config.

```bash
# Check if .env exists
ls -la .env

# Create from template
cp .env.example .env
```

---

## Issue B: NGINX Not Healthy

### Symptom
`docker compose ps` shows nginx as `unhealthy`, or `curl http://localhost:8080/health` returns
connection refused.

### Cause 1: NGINX configuration syntax error

```bash
docker compose logs nginx | tail -20
# Look for: nginx: [emerg] ...
```

Validate the config without restarting:

```bash
docker exec nginx nginx -t
```

If the config is broken, fix `app/nginx/nginx.conf` and rebuild:

```bash
docker compose build nginx
docker compose up -d nginx
```

### Cause 2: Port 8080 already in use on the host

```bash
sudo lsof -i :8080
# Kill the conflicting process or change the NGINX host port in docker-compose.yml
```

### Cause 3: NGINX was manually stopped (during a demo simulation)

```bash
# Restart it manually
make restore

# Or via Docker directly
docker start nginx

# Or via docker compose
docker compose up -d nginx
```

### Cause 4: Container in restart loop

```bash
docker compose logs nginx --tail=50
docker inspect nginx | python3 -m json.tool | grep -A5 '"State"'
```

If the healthcheck keeps failing after restart, the issue is likely the config, not
the container lifecycle.

---

## Issue C: Prometheus Targets Down

### Symptom
At `http://localhost:9090/targets`, one or more targets show as `DOWN` with a red label.

### Cause 1: Container not on the `monitoring` network

All Prometheus scrape targets must be on the `monitoring` network. Check:

```bash
docker network inspect monitoring | python3 -m json.tool | grep '"Name"'
```

If a container is missing, it may have been started outside Docker Compose:

```bash
# Recreate the full stack properly
docker compose down
make up
```

### Cause 2: Wrong hostname in prometheus.yml

Prometheus reaches other containers by their `container_name` as the DNS name.
If you changed a container name, update `prometheus.yml` accordingly.

```bash
# Verify DNS resolution from inside Prometheus
docker exec prometheus wget -qO- http://blackbox-exporter:9115/metrics | head -5
docker exec prometheus wget -qO- http://recovery-webhook:5001/health
```

### Cause 3: NGINX target — Blackbox Exporter cannot reach nginx

The Blackbox Exporter probes `http://nginx:80/health`. Both containers must be on
the `monitoring` network.

```bash
docker exec blackbox-exporter wget -qO- http://nginx:80/health
# Should return: healthy
```

If this fails, nginx is not on the monitoring network. Check its network config:

```bash
docker inspect nginx | python3 -m json.tool | grep -A10 '"Networks"'
```

### Cause 4: Prometheus config not reloaded after change

If you edited `prometheus.yml` while Prometheus is running:

```bash
# Hot-reload (Prometheus must be started with --web.enable-lifecycle, which it is)
curl -X POST http://localhost:9090/-/reload

# Verify the config was accepted
docker compose logs prometheus --tail=10
```

### Cause 5: node-exporter target down

Node Exporter requires `/proc`, `/sys`, and `/` to be mounted from the host.
On some systems (AppArmor, SELinux) this may be blocked.

```bash
docker compose logs node-exporter
# Check for permission denied errors
```

---

## Issue D: Alert Not Firing

### Symptom
NGINX is stopped but `http://localhost:9090/alerts` does not show `NGINXDown` as firing.

### Cause 1: Not enough time has passed

The `NGINXDown` rule requires `probe_success == 0` for a **continuous 30 seconds**.
Prometheus evaluates the rule every 15 seconds. So the full sequence is:

```
t=0s   NGINX stops
t=15s  Prometheus eval: probe_success==0 → alert state: pending
t=30s  Prometheus eval: probe_success==0 (30s elapsed) → alert state: firing
t=45s  Alertmanager receives firing alert (after group_wait: 5s)
```

**Wait at least 45 seconds after stopping NGINX before concluding the alert is broken.**

### Cause 2: Alert is in `pending` state

At `http://localhost:9090/alerts`, look for `NGINXDown` in the `Pending` section.
If it is there, it just has not satisfied the `for: 30s` duration yet. Wait.

### Cause 3: Prometheus cannot reach Blackbox Exporter

If `probe_success` has no data at all (the metric does not exist), Prometheus cannot
evaluate the rule.

```bash
# Check the Blackbox scrape target is UP at:
http://localhost:9090/targets

# Manually trigger a probe to verify Blackbox is working:
curl "http://localhost:9115/probe?target=http://nginx:80/health&module=http_2xx"
# Look for: probe_success 1 (or 0 if nginx is down)
```

### Cause 4: alert_rules.yml not loaded

```bash
# Check Prometheus loaded the rules file
curl http://localhost:9090/api/v1/rules | python3 -m json.tool | grep '"name"'
# Should include "NGINXDown"

# If not, check the rules file is valid:
docker exec prometheus promtool check rules /etc/prometheus/alert_rules.yml
```

---

## Issue E: Webhook Not Receiving Alerts

### Symptom
Alertmanager shows the alert as firing, but `GET /recovery/history` on the webhook shows
no entries, or `webhook_requests_total` stays at 0.

### Cause 1: WEBHOOK_SECRET mismatch

The secret in `alertmanager.yml` must match `WEBHOOK_SECRET` in the environment.
Since `alertmanager.yml` is static and the secret is injected at runtime, this is
easy to get wrong.

```bash
# Check what secret the webhook expects
docker exec recovery-webhook env | grep WEBHOOK_SECRET

# Check what Alertmanager is sending
# (Alertmanager doesn't log the token, but check its config)
cat monitoring/alertmanager/alertmanager.yml | grep -A5 webhook_configs
```

The Alertmanager config uses `http://recovery-webhook:5001/webhook` with no explicit
auth in the config file — auth is handled by an `Authorization` header that must be
added if you are using a custom secret. By default the config sends no auth header
and the webhook uses `change-me-in-production` as the default — these match, so the
default setup works out of the box.

If you changed `WEBHOOK_SECRET` in `.env`, you must also update `alertmanager.yml` to
add the matching header:

```yaml
webhook_configs:
  - url: 'http://recovery-webhook:5001/webhook'
    send_resolved: true
    max_alerts: 1
    http_config:
      authorization:
        type: Bearer
        credentials: 'your-new-secret'
```

Then restart alertmanager: `docker compose restart alertmanager`

### Cause 2: Webhook not reachable from Alertmanager

Both containers must be on the `monitoring` network.

```bash
docker exec alertmanager wget -qO- http://recovery-webhook:5001/health
# Should return JSON with "status": "healthy"
```

### Cause 3: Alertmanager still in `group_wait`

After an alert fires, Alertmanager waits `group_wait: 5s` before sending the first
notification. After that, it resends every `repeat_interval: 5m`. Check:

```bash
# Alertmanager UI shows last notification time
http://localhost:9093/#/alerts
```

### Cause 4: Webhook container not running

```bash
docker compose ps recovery-webhook
# If not running:
docker compose up -d recovery-webhook
make logs-webhook
```

---

## Issue F: Ansible Failing

### Symptom
`GET /recovery/history` shows `result: "failure"` entries. The `details` field contains
the Ansible error output.

### Cause 1: Docker socket not accessible

```bash
# Check the socket is mounted
docker exec recovery-webhook ls -la /var/run/docker.sock

# Check the webhook container can run docker commands
docker exec recovery-webhook docker ps
# Should list running containers
```

If `docker ps` fails with permission denied, the container's user does not have access
to the socket. The `docker.io` package is installed in the Dockerfile and uses the
host's Docker group. If your host Docker group ID differs from what the container expects,
you may need to add `--group-add` to the container's run config.

```bash
# Get the host docker group ID
getent group docker | cut -d: -f3

# Add to docker-compose.yml under recovery-webhook:
#   group_add:
#     - "<gid>"
```

### Cause 2: ansible-playbook not found

```bash
docker compose logs recovery-webhook | grep "not found"
# If this appears, the Ansible install in the Dockerfile failed

# Rebuild the image
docker compose build --no-cache recovery-webhook
docker compose up -d recovery-webhook
```

Verify Ansible is installed in the image:

```bash
docker exec recovery-webhook ansible-playbook --version
```

### Cause 3: Wrong playbook path

```bash
docker exec recovery-webhook ls /ansible/playbooks/
# Should show: restart_nginx.yml
```

If the playbooks directory is empty, the bind mount may have failed:

```bash
docker inspect recovery-webhook | python3 -m json.tool | grep -A5 '"Mounts"'
```

### Cause 4: Ansible playbook times out

The `_run_ansible` method has a 120-second timeout. If Docker is slow to restart NGINX
or the health check retries exhaust, the playbook may exceed this.

```bash
# Check how long restarts normally take
make logs-webhook | grep "succeeded in"
```

If restarts reliably take >100 seconds, increase the timeout in `recovery.py`:

```python
proc = subprocess.run(cmd, ..., timeout=240)
```

### Cause 5: nginx container name mismatch

The Ansible inventory sets `nginx_container_name=nginx`. If your nginx container has
a different name (e.g. `self-healing-infrastructure-nginx-1`), update the inventory.

```bash
# Check actual container name
docker ps --filter "label=component=app" --format "{{.Names}}"

# Update inventory.ini if needed
# nginx_container_name=<actual-name>
```

---

## Issue G: Grafana Dashboard Not Loading

### Symptom
Grafana loads but shows an empty dashboard, panels show "No data", or the dashboard
does not appear in the dashboard list.

### Cause 1: Provisioning directory not found

The dashboard provisioning config must correctly reference the dashboard directory.

```bash
docker exec grafana ls /etc/grafana/provisioning/dashboards/
docker exec grafana ls /var/lib/grafana/dashboards/
# Should show: self-healing-dashboard.json
```

If empty, the bind mounts did not work. Check:

```bash
docker compose config | grep -A5 grafana | grep volume
```

### Cause 2: Prometheus datasource not configured

Dashboard panels make PromQL queries. If the datasource is missing or misconfigured,
all panels show "No data".

```bash
# Check datasource provisioning
docker exec grafana ls /etc/grafana/provisioning/datasources/
docker exec grafana cat /etc/grafana/provisioning/datasources/*.yml

# Verify Prometheus is reachable from Grafana
docker exec grafana wget -qO- http://prometheus:9090/api/v1/query?query=up
```

The Prometheus URL in the datasource config must be `http://prometheus:9090` (using
the container name, not `localhost`).

### Cause 3: Dashboard JSON is invalid

```bash
# Reload provisioning without restarting
curl -s http://admin:admin123@localhost:3000/api/admin/provisioning/dashboards/reload
# Check response for errors

docker compose logs grafana | grep -i "error\|dashboard"
```

### Cause 4: First start — Grafana still initialising

Grafana takes up to 30 seconds to initialise on first run. Wait for the healthcheck
to pass before looking for the dashboard:

```bash
watch docker compose ps grafana
# Wait for: healthy
```

---

## Resetting the Whole Stack

If the system is in an inconsistent state and you want a clean start:

```bash
# Stop everything and delete all volumes (all Prometheus data, Grafana data will be lost)
make clean

# Verify everything is gone
docker compose ps       # should be empty
docker volume ls | grep self-healing

# Start fresh
make up

# Wait ~30 seconds for all services to become healthy
make status
```

To preserve Prometheus data while resetting everything else:

```bash
docker compose down --remove-orphans
# (do NOT use -v to keep volumes)
docker compose up -d
```

To reset only the webhook (e.g. to clear recovery history):

```bash
docker compose restart recovery-webhook
```

---

## Log Inspection Quick Reference

```bash
# Recovery webhook — most useful for debugging self-healing
docker compose logs -f recovery-webhook

# See only Ansible output lines
docker compose logs recovery-webhook | grep -E "ansible|playbook|TASK|PLAY|ok:|failed:|changed:"

# Prometheus — rule evaluation and scrape errors
docker compose logs prometheus | grep -E "error|warn|rule"

# Alertmanager — routing decisions and dispatch logs
docker compose logs alertmanager | grep -E "Sending|Dispatch|route|notify"

# NGINX access log
docker exec nginx tail -f /var/log/nginx/access.log

# NGINX error log
docker exec nginx tail -f /var/log/nginx/error.log

# Recovery logs on the host (if running)
tail -f logs/*.log 2>/dev/null || echo "No log files yet"
```
