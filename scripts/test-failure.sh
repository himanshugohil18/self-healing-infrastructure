#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "========================================"
echo "  Self-Healing Infrastructure"
echo "  Failure Simulation Test"
echo "========================================"
echo ""

# Step 1: Verify everything is running
echo "[STEP 1] Verifying NGINX is running..."
if curl -sf --max-time 3 http://localhost:8088/health > /dev/null 2>&1; then
    echo "  [OK] NGINX is responding"
else
    echo "  [ERROR] NGINX is not responding. Run 'make up' first."
    exit 1
fi

# Step 2: Stop NGINX
echo ""
echo "[STEP 2] Stopping NGINX container to simulate failure..."
docker stop nginx
echo "  [OK] NGINX container stopped"

# Step 3: Confirm down
echo ""
echo "[STEP 3] Confirming NGINX is down..."
if curl -sf --max-time 3 http://localhost:8088/health > /dev/null 2>&1; then
    echo "  [WARN] NGINX still responding (may take a moment)"
else
    echo "  [OK] NGINX is confirmed down"
fi

# Step 4: Show Prometheus alert info
echo ""
echo "[STEP 4] Waiting for Prometheus to detect the failure..."
echo "  Prometheus evaluates rules every 15s, NGINXDown fires after 30s"
echo "  Please wait ~45 seconds for the alert to fire..."
echo ""
echo "  Monitor progress at:"
echo "    Prometheus alerts: http://localhost:9091/alerts"
echo "    Alertmanager:      http://localhost:9093/#/alerts"
echo "    Recovery webhook:  http://localhost:5001/recovery/history"
echo ""
echo "  After the alert fires, Alertmanager will send a webhook to the"
echo "  recovery service, which will trigger Ansible to restart NGINX."
echo ""
echo "  Run 'make restore' at any time to manually restore NGINX."
echo "  Run 'make status' to check current state."
echo ""
echo "[INFO] Simulation initiated. Watch http://localhost:9091/alerts for NGINXDown."
