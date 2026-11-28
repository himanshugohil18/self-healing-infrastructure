"""
Tests for the recovery webhook service.
Run from project root: python3 -m pytest tests/ -v
"""
import sys
import os
import json
from unittest.mock import patch, MagicMock
from datetime import datetime

# Add recovery/webhook to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'recovery', 'webhook'))

import pytest

# ==========================================
# Fixtures
# ==========================================

@pytest.fixture
def sample_nginx_down_payload():
    return {
        "version": "4",
        "groupKey": "{}/{}:{alertname=\"NGINXDown\"}",
        "truncatedAlerts": 0,
        "status": "firing",
        "receiver": "nginx-recovery-webhook",
        "groupLabels": {"alertname": "NGINXDown"},
        "commonLabels": {"alertname": "NGINXDown", "severity": "critical"},
        "commonAnnotations": {"summary": "NGINX is down"},
        "externalURL": "http://alertmanager:9093",
        "alerts": [
            {
                "status": "firing",
                "labels": {
                    "alertname": "NGINXDown",
                    "severity": "critical",
                    "instance": "http://nginx:80/health"
                },
                "annotations": {
                    "summary": "NGINX is down",
                    "description": "NGINX has been unavailable"
                },
                "startsAt": "2024-01-01T12:00:00Z",
                "endsAt": "0001-01-01T00:00:00Z",
                "generatorURL": "http://prometheus:9090",
                "fingerprint": "abc123"
            }
        ]
    }

@pytest.fixture
def sample_resolved_payload():
    return {
        "version": "4",
        "status": "resolved",
        "receiver": "nginx-recovery-webhook",
        "groupLabels": {"alertname": "NGINXDown"},
        "commonLabels": {"alertname": "NGINXDown"},
        "alerts": [
            {
                "status": "resolved",
                "labels": {"alertname": "NGINXDown", "severity": "critical"},
                "annotations": {"summary": "NGINX is back up"},
                "fingerprint": "abc123"
            }
        ]
    }

@pytest.fixture
def unknown_alert_payload():
    return {
        "version": "4",
        "status": "firing",
        "alerts": [
            {
                "status": "firing",
                "labels": {"alertname": "HighCPUUsage", "severity": "warning"},
                "annotations": {"summary": "CPU is high"},
                "fingerprint": "cpu999"
            }
        ]
    }

# ==========================================
# Model Tests
# ==========================================

class TestAlertModels:
    def test_alert_model_valid(self):
        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown", severity="critical")
        )
        assert alert.status == "firing"
        assert alert.labels.alertname == "NGINXDown"

    def test_alertmanager_payload_model(self, sample_nginx_down_payload):
        from models import AlertmanagerPayload
        payload = AlertmanagerPayload(**sample_nginx_down_payload)
        assert payload.status == "firing"
        assert len(payload.alerts) == 1
        assert payload.alerts[0].labels.alertname == "NGINXDown"

    def test_payload_with_empty_alerts(self):
        from models import AlertmanagerPayload
        payload = AlertmanagerPayload(status="firing", alerts=[])
        assert len(payload.alerts) == 0

    def test_resolved_payload(self, sample_resolved_payload):
        from models import AlertmanagerPayload
        payload = AlertmanagerPayload(**sample_resolved_payload)
        assert payload.status == "resolved"
        assert payload.alerts[0].status == "resolved"

# ==========================================
# Recovery Engine Tests
# ==========================================

class TestRecoveryEngine:
    def setup_method(self):
        """Create a fresh recovery engine for each test."""
        from recovery import RecoveryEngine
        self.engine = RecoveryEngine()

    def test_resolved_alert_skipped(self):
        from models import Alert, AlertLabel
        alert = Alert(
            status="resolved",
            labels=AlertLabel(alertname="NGINXDown")
        )
        record = self.engine.handle_alert(alert)
        assert record.result == "skipped"
        assert record.alert_status == "resolved"

    def test_unknown_alert_skipped(self):
        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="UnknownAlert")
        )
        record = self.engine.handle_alert(alert)
        assert record.result == "skipped"
        assert "allowlist" in record.details.lower()

    @patch('recovery.subprocess.run')
    def test_nginx_down_triggers_ansible(self, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "PLAY RECAP ... ok=5"
        mock_proc.stderr = ""
        mock_run.return_value = mock_proc

        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown", severity="critical"),
            fingerprint="test-fp-001"
        )
        record = self.engine.handle_alert(alert)
        assert record.result == "success"
        assert record.alert_name == "NGINXDown"
        mock_run.assert_called_once()
        # Verify no shell=True
        _, kwargs = mock_run.call_args
        assert kwargs.get('shell') is not True

    @patch('recovery.subprocess.run')
    def test_ansible_failure_recorded(self, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 2
        mock_proc.stdout = ""
        mock_proc.stderr = "ERROR: container not found"
        mock_run.return_value = mock_proc

        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown")
        )
        record = self.engine.handle_alert(alert)
        assert record.result == "failure"

    @patch('recovery.subprocess.run')
    def test_cooldown_prevents_duplicate(self, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "ok"
        mock_proc.stderr = ""
        mock_run.return_value = mock_proc

        from models import Alert, AlertLabel
        
        # First call succeeds
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown"),
            fingerprint="fp-001"
        )
        record1 = self.engine.handle_alert(alert)
        assert record1.result == "success"

        # Second call within cooldown should be blocked
        alert2 = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown"),
            fingerprint="fp-002"
        )
        record2 = self.engine.handle_alert(alert2)
        assert record2.result == "cooldown"

        # Ansible should only have been called once
        assert mock_run.call_count == 1

    @patch('recovery.subprocess.run')
    def test_recovery_history_recorded(self, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "ok"
        mock_proc.stderr = ""
        mock_run.return_value = mock_proc

        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown")
        )
        self.engine.handle_alert(alert)
        history = self.engine.get_history()
        assert len(history) == 1
        assert history[0].alert_name == "NGINXDown"

    def test_stats_counters(self):
        """Test that stats correctly count results."""
        from models import Alert, AlertLabel
        
        # Resolved alert -> skipped
        self.engine.handle_alert(Alert(
            status="resolved",
            labels=AlertLabel(alertname="NGINXDown")
        ))
        # Unknown alert -> skipped
        self.engine.handle_alert(Alert(
            status="firing",
            labels=AlertLabel(alertname="UnknownAlert")
        ))
        
        stats = self.engine.get_stats()
        assert stats["total"] == 2
        assert stats["skipped"] == 2
        assert stats["success"] == 0

    @patch('recovery.subprocess.run')
    def test_ansible_timeout_handled(self, mock_run):
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="ansible-playbook", timeout=120)
        
        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown")
        )
        record = self.engine.handle_alert(alert)
        assert record.result == "failure"
        assert "timed out" in record.details.lower()

    @patch('recovery.subprocess.run')
    def test_ansible_not_found_handled(self, mock_run):
        mock_run.side_effect = FileNotFoundError("ansible-playbook not found")
        
        from models import Alert, AlertLabel
        alert = Alert(
            status="firing",
            labels=AlertLabel(alertname="NGINXDown")
        )
        record = self.engine.handle_alert(alert)
        assert record.result == "failure"
        assert "not found" in record.details.lower()
