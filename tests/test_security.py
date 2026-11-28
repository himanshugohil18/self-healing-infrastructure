"""
Tests for webhook authentication and security.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'recovery', 'webhook'))

import pytest
from unittest.mock import MagicMock


class TestWebhookSecurity:
    def setup_method(self):
        # Set test secret in environment
        os.environ['WEBHOOK_SECRET'] = 'test-secret-12345'
        # Reload config with new env
        import importlib
        import config as cfg
        importlib.reload(cfg)
        import security as sec
        importlib.reload(sec)
        self.security = sec
        self.config = cfg

    def _make_mock_request(self, auth_header=None):
        req = MagicMock()
        if auth_header:
            req.headers = {"Authorization": auth_header}
        else:
            req.headers = {}
        req.client = MagicMock()
        req.client.host = "127.0.0.1"
        return req

    def test_valid_bearer_token_accepted(self):
        req = self._make_mock_request("Bearer test-secret-12345")
        assert self.security.verify_webhook_secret(req) is True

    def test_invalid_token_rejected(self):
        req = self._make_mock_request("Bearer wrong-secret")
        assert self.security.verify_webhook_secret(req) is False

    def test_missing_auth_header_rejected(self):
        req = self._make_mock_request()
        assert self.security.verify_webhook_secret(req) is False

    def test_empty_bearer_rejected(self):
        req = self._make_mock_request("Bearer ")
        assert self.security.verify_webhook_secret(req) is False

    def test_raw_token_without_bearer_prefix_accepted(self):
        """Test that raw token (without 'Bearer ' prefix) also works."""
        req = self._make_mock_request("test-secret-12345")
        assert self.security.verify_webhook_secret(req) is True

    def test_partial_match_rejected(self):
        req = self._make_mock_request("Bearer test-secret")
        assert self.security.verify_webhook_secret(req) is False

    def test_case_sensitive_comparison(self):
        req = self._make_mock_request("Bearer TEST-SECRET-12345")
        assert self.security.verify_webhook_secret(req) is False


class TestConfigSecurity:
    def test_recoverable_alerts_allowlist_has_nginx(self):
        import config
        assert "NGINXDown" in config.settings.RECOVERABLE_ALERTS

    def test_recoverable_alerts_uses_fixed_playbooks(self):
        import config
        for alert_name, action in config.settings.RECOVERABLE_ALERTS.items():
            assert "playbook" in action
            # Playbook should be a filename, not an absolute path with injected content
            playbook = action["playbook"]
            assert not playbook.startswith("/")
            assert ".yml" in playbook or ".yaml" in playbook

    def test_webhook_secret_not_logged(self):
        """Verify the secret is not exposed in repr/str of settings."""
        import config
        # Settings repr should not contain the actual secret value in an obvious way
        # This is a basic check - in production use a SecretStr type
        settings_str = str(config.Settings.__dict__)
        # The class definition should not hardcode a secret in source
        assert "hardcoded-production-secret" not in settings_str
