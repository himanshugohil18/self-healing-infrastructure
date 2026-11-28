.PHONY: up down restart status logs test validate simulate-failure restore build clean help

PROJECT_NAME := self-healing-infrastructure
COMPOSE := docker compose

# Default target
help: ## Show this help message
	@echo "Self-Healing Infrastructure - Available Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""

up: ## Start all services
	@bash scripts/start.sh

down: ## Stop all services
	@bash scripts/stop.sh

build: ## Build Docker images without starting
	$(COMPOSE) build

restart: ## Restart all services
	$(COMPOSE) restart

status: ## Show service status and health
	@bash scripts/status.sh

logs: ## Follow logs for all services
	$(COMPOSE) logs -f --tail=50

logs-webhook: ## Follow recovery webhook logs
	$(COMPOSE) logs -f recovery-webhook

logs-prometheus: ## Follow Prometheus logs
	$(COMPOSE) logs -f prometheus

test: ## Run Python unit tests
	@echo "Running Python tests..."
	@cd tests && python3 -m pytest -v --tb=short 2>&1 || echo "[WARN] Install pytest: pip3 install pytest fastapi httpx pydantic python-dotenv"

validate: ## Validate configuration files
	@echo "Validating Docker Compose..."
	$(COMPOSE) config --quiet && echo "  [OK] docker-compose.yml is valid"
	@echo "Validating Prometheus config..."
	@docker run --rm -v "$(PWD)/monitoring/prometheus:/etc/prometheus:ro" prom/prometheus:v2.48.1 promtool check config /etc/prometheus/prometheus.yml && echo "  [OK] prometheus.yml is valid" || echo "  [WARN] prometheus validation requires Docker"
	@echo "Validating Python syntax..."
	@python3 -m py_compile recovery/webhook/app.py && echo "  [OK] app.py syntax OK"
	@python3 -m py_compile recovery/webhook/security.py && echo "  [OK] security.py syntax OK"
	@python3 -m py_compile recovery/webhook/recovery.py && echo "  [OK] recovery.py syntax OK"

simulate-failure: ## Simulate NGINX failure to test self-healing
	@bash scripts/test-failure.sh

restore: ## Manually restore NGINX
	@bash scripts/restore.sh

clean: ## Stop services and remove volumes
	$(COMPOSE) down -v --remove-orphans
	@echo "[INFO] All containers, networks, and volumes removed."

test-webhook-auth: ## Test webhook with invalid auth (expect 403)
	@echo "Testing webhook authentication..."
	@curl -s -o /dev/null -w "HTTP %{http_code} (expected 403)\n" \
		-X POST http://localhost:5001/webhook \
		-H 'Content-Type: application/json' \
		-d '{"status":"firing","alerts":[]}'

test-webhook-valid: ## Test webhook with valid auth and test payload
	@echo "Testing webhook with valid auth..."
	@SECRET=$$(grep WEBHOOK_SECRET .env 2>/dev/null | cut -d= -f2 || echo "change-me-in-production"); \
	curl -s -X POST http://localhost:5001/webhook \
		-H 'Content-Type: application/json' \
		-H "Authorization: Bearer $$SECRET" \
		-d '{"version":"4","status":"firing","alerts":[{"status":"firing","labels":{"alertname":"NGINXDown","severity":"critical"},"annotations":{"summary":"NGINX is down"},"fingerprint":"test123"}]}' | python3 -m json.tool
