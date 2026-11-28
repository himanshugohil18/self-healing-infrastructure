#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "========================================"
echo "  Self-Healing Infrastructure"
echo "  Starting all services..."
echo "========================================"

# Check .env exists
if [[ ! -f .env ]]; then
    echo "[INFO] .env not found, copying from .env.example"
    cp .env.example .env
    echo "[WARN] Please review .env and update WEBHOOK_SECRET before production use"
fi

# Build images
echo "[INFO] Building Docker images..."
docker compose build --no-cache 2>&1 | tail -5

# Start services
echo "[INFO] Starting services..."
docker compose up -d

# Wait for services
echo "[INFO] Waiting for services to become healthy..."
SERVICES=(nginx prometheus alertmanager grafana recovery-webhook)
for service in "${SERVICES[@]}"; do
    echo -n "  Waiting for $service... "
    for i in {1..30}; do
        STATUS=$(docker compose ps --format json "$service" 2>/dev/null | python3 -c "import sys,json; d=json.loads(sys.stdin.read()); print(d.get('Health','') or d.get('State',''))" 2>/dev/null || echo "unknown")
        if [[ "$STATUS" == "healthy" || "$STATUS" == "running" ]]; then
            echo "OK"
            break
        fi
        if [[ $i -eq 30 ]]; then
            echo "TIMEOUT"
        fi
        sleep 2
    done
done

echo ""
echo "========================================"
echo "  Services Started Successfully!"
echo "========================================"
echo ""
echo "  NGINX:          http://localhost:8088"
echo "  Prometheus:     http://localhost:9091"
echo "  Alertmanager:   http://localhost:9093"
echo "  Grafana:        http://localhost:3001"
echo "  Webhook:        http://localhost:5001"
echo ""
echo "  Grafana credentials: admin / admin123"
echo "  (or as configured in .env)"
echo ""
echo "  Run 'make status' to check service health"
echo "  Run 'make simulate-failure' to test recovery"
echo "========================================"
