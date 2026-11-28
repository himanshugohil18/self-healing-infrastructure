import subprocess
import logging
import os
import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from config import settings
from models import RecoveryRecord, Alert

logger = logging.getLogger(__name__)

class RecoveryEngine:
    def __init__(self):
        self._history: List[RecoveryRecord] = []
        self._last_recovery: Dict[str, datetime] = {}  # alert_name -> last recovery time

    def _is_in_cooldown(self, alert_name: str) -> bool:
        last = self._last_recovery.get(alert_name)
        if last is None:
            return False
        elapsed = (datetime.utcnow() - last).total_seconds()
        return elapsed < settings.COOLDOWN_SECONDS

    def _record(self, record: RecoveryRecord):
        self._history.append(record)
        # Keep history bounded
        if len(self._history) > settings.MAX_RECOVERY_HISTORY:
            self._history = self._history[-settings.MAX_RECOVERY_HISTORY:]

    def get_history(self) -> List[RecoveryRecord]:
        return list(reversed(self._history))

    def get_stats(self) -> dict:
        total = len(self._history)
        success = sum(1 for r in self._history if r.result == "success")
        failure = sum(1 for r in self._history if r.result == "failure")
        skipped = sum(1 for r in self._history if r.result in ("skipped", "cooldown"))
        return {
            "total": total,
            "success": success,
            "failure": failure,
            "skipped": skipped,
        }

    def handle_alert(self, alert: Alert) -> RecoveryRecord:
        alert_name = alert.labels.alertname
        fingerprint = alert.fingerprint or ""
        record_id = str(uuid.uuid4())[:8]
        started_at = datetime.utcnow()

        # Only handle firing alerts for recovery
        if alert.status == "resolved":
            record = RecoveryRecord(
                id=record_id,
                timestamp=started_at,
                alert_name=alert_name,
                alert_status="resolved",
                fingerprint=fingerprint,
                action="none",
                result="skipped",
                details="Alert resolved; no recovery action needed.",
            )
            self._record(record)
            logger.info("Alert resolved: %s — no action taken", alert_name)
            return record

        # Allowlist check
        if alert_name not in settings.RECOVERABLE_ALERTS:
            record = RecoveryRecord(
                id=record_id,
                timestamp=started_at,
                alert_name=alert_name,
                alert_status=alert.status,
                fingerprint=fingerprint,
                action="none",
                result="skipped",
                details=f"Alert '{alert_name}' not in recovery allowlist.",
            )
            self._record(record)
            logger.info("Alert '%s' not in allowlist — skipping", alert_name)
            return record

        # Cooldown check
        if self._is_in_cooldown(alert_name):
            last = self._last_recovery[alert_name]
            elapsed = (datetime.utcnow() - last).total_seconds()
            remaining = settings.COOLDOWN_SECONDS - int(elapsed)
            record = RecoveryRecord(
                id=record_id,
                timestamp=started_at,
                alert_name=alert_name,
                alert_status=alert.status,
                fingerprint=fingerprint,
                action=settings.RECOVERABLE_ALERTS[alert_name]["playbook"],
                result="cooldown",
                details=f"Cooldown active. {remaining}s remaining before next recovery.",
            )
            self._record(record)
            logger.info("Cooldown active for '%s' — %ds remaining", alert_name, remaining)
            return record

        # Execute recovery
        action_config = settings.RECOVERABLE_ALERTS[alert_name]
        playbook = action_config["playbook"]
        playbook_path = os.path.join(settings.ANSIBLE_PLAYBOOK_DIR, playbook)
        inventory_path = settings.ANSIBLE_INVENTORY
        ansible_cfg = settings.ANSIBLE_CFG

        logger.info("Triggering recovery for '%s' via playbook '%s'", alert_name, playbook)

        result, details, duration = self._run_ansible(playbook_path, inventory_path, ansible_cfg)

        if result == "success":
            self._last_recovery[alert_name] = datetime.utcnow()

        record = RecoveryRecord(
            id=record_id,
            timestamp=started_at,
            alert_name=alert_name,
            alert_status=alert.status,
            fingerprint=fingerprint,
            action=playbook,
            result=result,
            details=details,
            duration_seconds=duration,
        )
        self._record(record)
        return record

    def _run_ansible(self, playbook_path: str, inventory_path: str, ansible_cfg: str):
        import time
        start = time.monotonic()
        
        env = os.environ.copy()
        env["ANSIBLE_CONFIG"] = ansible_cfg
        env["ANSIBLE_FORCE_COLOR"] = "0"

        cmd = [
            "ansible-playbook",
            "-i", inventory_path,
            playbook_path,
            "-v",
        ]

        logger.info("Running ansible-playbook: %s", " ".join(cmd))

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                env=env,
            )
            duration = time.monotonic() - start
            
            if proc.returncode == 0:
                logger.info("Ansible playbook succeeded in %.1fs", duration)
                return "success", f"Playbook completed successfully.\n{proc.stdout[-500:] if proc.stdout else ''}", duration
            else:
                logger.error("Ansible playbook failed (rc=%d): %s", proc.returncode, proc.stderr[-300:])
                return "failure", f"Playbook failed (rc={proc.returncode}).\n{proc.stderr[-500:] if proc.stderr else ''}", duration
        except subprocess.TimeoutExpired:
            duration = time.monotonic() - start
            logger.error("Ansible playbook timed out after 120s")
            return "failure", "Ansible playbook execution timed out after 120s.", duration
        except FileNotFoundError:
            duration = time.monotonic() - start
            logger.error("ansible-playbook binary not found")
            return "failure", "ansible-playbook not found. Is Ansible installed?", duration
        except Exception as e:
            duration = time.monotonic() - start
            logger.error("Unexpected error running Ansible: %s", type(e).__name__)
            return "failure", f"Unexpected error: {type(e).__name__}", duration


# Module-level singleton
recovery_engine = RecoveryEngine()
