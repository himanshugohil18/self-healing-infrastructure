import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List

from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

from config import settings
from models import AlertmanagerPayload, RecoveryRecord
from security import require_webhook_auth
from recovery import recovery_engine

# --- Logging setup ---
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("recovery-webhook")

# --- Prometheus metrics ---
WEBHOOK_REQUESTS_TOTAL = Counter(
    "webhook_requests_total",
    "Total webhook requests received",
    ["status"]
)
RECOVERY_ACTIONS_TOTAL = Counter(
    "recovery_actions_total",
    "Total recovery actions taken",
    ["alert_name", "result"]
)
RECOVERY_DURATION = Histogram(
    "recovery_duration_seconds",
    "Ansible playbook execution duration",
    ["alert_name"]
)
SERVICE_UP = Gauge(
    "recovery_webhook_up",
    "Recovery webhook service health"
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    SERVICE_UP.set(1)
    logger.info("Recovery webhook started on port %d", settings.PORT)
    logger.info("Recoverable alerts: %s", list(settings.RECOVERABLE_ALERTS.keys()))
    logger.info("Cooldown period: %ds", settings.COOLDOWN_SECONDS)
    yield
    SERVICE_UP.set(0)
    logger.info("Recovery webhook stopped")

app = FastAPI(
    title="Self-Healing Recovery Webhook",
    description="Receives Alertmanager webhooks and triggers Ansible recovery playbooks",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "recovery-webhook",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "version": "1.0.0",
    }

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.post("/webhook", dependencies=[Depends(require_webhook_auth)])
async def receive_webhook(request: Request, payload: AlertmanagerPayload):
    WEBHOOK_REQUESTS_TOTAL.labels(status="received").inc()
    logger.info(
        "Webhook received: status=%s alerts=%d",
        payload.status,
        len(payload.alerts),
    )

    results = []
    for alert in payload.alerts:
        alert_name = alert.labels.alertname
        logger.info(
            "Processing alert: name=%s status=%s fingerprint=%s",
            alert_name,
            alert.status,
            alert.fingerprint or "none",
        )

        record = recovery_engine.handle_alert(alert)
        RECOVERY_ACTIONS_TOTAL.labels(
            alert_name=alert_name,
            result=record.result,
        ).inc()

        if record.duration_seconds is not None:
            RECOVERY_DURATION.labels(alert_name=alert_name).observe(record.duration_seconds)

        results.append({
            "id": record.id,
            "alert": alert_name,
            "status": alert.status,
            "result": record.result,
            "details": record.details,
        })

    WEBHOOK_REQUESTS_TOTAL.labels(status="processed").inc()
    return JSONResponse(status_code=200, content={"processed": len(results), "results": results})

@app.get("/recovery/history")
async def recovery_history():
    history = recovery_engine.get_history()
    stats = recovery_engine.get_stats()
    return {
        "stats": stats,
        "history": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() + "Z",
                "alert_name": r.alert_name,
                "alert_status": r.alert_status,
                "action": r.action,
                "result": r.result,
                "details": r.details,
                "duration_seconds": r.duration_seconds,
            }
            for r in history
        ],
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=settings.PORT, reload=False)
