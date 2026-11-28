#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "========================================"
echo "  Self-Healing Infrastructure Status"
echo "========================================"
echo ""
echo "--- Container Status ---"
docker compose ps
echo ""
echo "--- Health Checks ---"

check_url() {
    local name=$1
    local url=$2
    if curl -sf --max-time 3 "$url" > /dev/null 2>&1; then
        echo "  [OK]   $name: $url"
    else
        echo "  [FAIL] $name: $url"
    fi
}

check_url "NGINX Health" "http://localhost:8088/health"
check_url "Prometheus" "http://localhost:9091/-/healthy"
check_url "Alertmanager" "http://localhost:9093/-/healthy"
check_url "Grafana" "http://localhost:3001/api/health"
check_url "Webhook Health" "http://localhost:5001/health"

echo ""
echo "--- Recovery History ---"
curl -sf http://localhost:5001/recovery/history 2>/dev/null | python3 -m json.tool 2>/dev/null | head -30 || echo "  (webhook not reachable)"

echo ""
echo "--- URLs ---"
echo "  NGINX:        http://localhost:8088"
echo "  Prometheus:   http://localhost:9091"
echo "  Alertmanager: http://localhost:9093"
echo "  Grafana:      http://localhost:3001"
echo "  Webhook:      http://localhost:5001"
