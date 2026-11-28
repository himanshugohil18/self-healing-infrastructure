#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "========================================"
echo "  Manually Restoring NGINX"
echo "========================================"

echo "[INFO] Starting NGINX container..."
docker start nginx 2>/dev/null || docker compose up -d nginx

echo "[INFO] Waiting for NGINX to become healthy..."
for i in {1..12}; do
    if curl -sf --max-time 3 http://localhost:8088/health > /dev/null 2>&1; then
        echo "  [OK] NGINX is healthy at http://localhost:8088"
        exit 0
    fi
    echo "  Attempt $i/12... waiting 5s"
    sleep 5
done

echo "  [WARN] NGINX did not become healthy after 60s"
docker compose logs --tail=20 nginx
