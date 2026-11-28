#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "========================================"
echo "  Stopping Self-Healing Infrastructure"
echo "========================================"

docker compose down

echo "[INFO] All services stopped."
echo "[INFO] Data volumes preserved. Use 'docker compose down -v' to remove volumes."
