from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class AlertLabel(BaseModel):
    model_config = {"extra": "allow"}
    alertname: str
    severity: Optional[str] = None
    instance: Optional[str] = None

class AlertAnnotation(BaseModel):
    model_config = {"extra": "allow"}
    summary: Optional[str] = None
    description: Optional[str] = None

class Alert(BaseModel):
    status: str
    labels: AlertLabel
    annotations: Optional[AlertAnnotation] = None
    startsAt: Optional[str] = None
    endsAt: Optional[str] = None
    generatorURL: Optional[str] = None
    fingerprint: Optional[str] = None

class AlertmanagerPayload(BaseModel):
    version: Optional[str] = None
    groupKey: Optional[str] = None
    truncatedAlerts: Optional[int] = None
    status: str
    receiver: Optional[str] = None
    groupLabels: Optional[Dict[str, Any]] = None
    commonLabels: Optional[Dict[str, Any]] = None
    commonAnnotations: Optional[Dict[str, Any]] = None
    externalURL: Optional[str] = None
    alerts: List[Alert] = Field(default_factory=list)

class RecoveryRecord(BaseModel):
    id: str
    timestamp: datetime
    alert_name: str
    alert_status: str
    fingerprint: Optional[str] = None
    action: str
    result: str  # "success", "failure", "skipped", "cooldown"
    details: Optional[str] = None
    duration_seconds: Optional[float] = None
