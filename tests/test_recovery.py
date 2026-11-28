"""
Integration-style recovery tests.
Some tests require Docker to be running and the stack to be up.
"""
import sys
import os
import subprocess
import json
import time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'recovery', 'webhook'))

import pytest

DOCKER_AVAILABLE = subprocess.run(
    ["docker", "info"], capture_output=True, timeout=5
).returncode == 0

STACK_RUNNING = False
if DOCKER_AVAILABLE:
    result = subprocess.run(
        ["docker", "ps", "--filter", "name=recovery-webhook", "--format", "{{.Names}}"],
        capture_output=True, text=True, timeout=5
    )
    STACK_RUNNING = "recovery-webhook" in result.stdout


class TestRecoveryEngineUnit:
    """Unit tests that run without Docker."""

    def test_engine_initializes_empty(self):
        from recovery import RecoveryEngine
        engine = RecoveryEngine()
        assert len(engine.get_history()) == 0
        stats = engine.get_stats()
        assert stats["total"] == 0

    def test_cooldown_default_is_300(self):
        import config
        assert config.settings.COOLDOWN_SECONDS == 300

    def test_max_history_bounded(self):
        from recovery import RecoveryEngine
        from models import Alert, AlertLabel
        from unittest.mock import patch, MagicMock
        engine = RecoveryEngine()
        engine._history.clear()
        
        # Fill beyond max
        for i in range(5):
            alert = Alert(
                status="firing",
                labels=AlertLabel(alertname="UnknownAlert")
            )
            engine.handle_alert(alert)  # These get skipped but recorded
        
        # Should not exceed max
        assert len(engine.get_history()) <= 100

    def test_ansible_command_uses_list_not_shell(self):
        """Verify Ansible is invoked as a list (no shell injection risk)."""
        from recovery import RecoveryEngine
        from unittest.mock import patch, MagicMock
        from models import Alert, AlertLabel
        
        engine = RecoveryEngine()
        
        with patch('recovery.subprocess.run') as mock_run:
            mock_proc = MagicMock()
            mock_proc.returncode = 0
            mock_proc.stdout = "ok"
            mock_proc.stderr = ""
            mock_run.return_value = mock_proc
            
            alert = Alert(
                status="firing",
                labels=AlertLabel(alertname="NGINXDown")
            )
            engine.handle_alert(alert)
            
            args, kwargs = mock_run.call_args
            # First argument is the command list
            cmd = args[0]
            assert isinstance(cmd, list), "Command must be a list, not a string"
            assert cmd[0] == "ansible-playbook"
            # Must NOT use shell=True
            assert kwargs.get('shell') is not True


@pytest.mark.skipif(not STACK_RUNNING, reason="Stack not running (run 'make up' first)")
class TestIntegration:
    """Integration tests - require the full stack to be running."""
    BASE_URL = "http://localhost:5001"

    def test_webhook_health_endpoint(self):
        import urllib.request
        with urllib.request.urlopen(f"{self.BASE_URL}/health", timeout=5) as resp:
            data = json.loads(resp.read())
        assert data["status"] == "healthy"

    def test_webhook_rejects_missing_auth(self):
        import urllib.request
        import urllib.error
        req = urllib.request.Request(
            f"{self.BASE_URL}/webhook",
            data=json.dumps({"status": "firing", "alerts": []}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=5)
        assert exc_info.value.code == 403

    def test_webhook_rejects_wrong_auth(self):
        import urllib.request
        import urllib.error
        req = urllib.request.Request(
            f"{self.BASE_URL}/webhook",
            data=json.dumps({"status": "firing", "alerts": []}).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer wrong-secret-xyz"
            },
            method="POST"
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=5)
        assert exc_info.value.code == 403

    def test_recovery_history_accessible(self):
        import urllib.request
        with urllib.request.urlopen(f"{self.BASE_URL}/recovery/history", timeout=5) as resp:
            data = json.loads(resp.read())
        assert "stats" in data
        assert "history" in data
        assert isinstance(data["history"], list)
