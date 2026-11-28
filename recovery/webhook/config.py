import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "change-me-in-production")
    COOLDOWN_SECONDS: int = int(os.getenv("COOLDOWN_SECONDS", "300"))
    MAX_RECOVERY_HISTORY: int = int(os.getenv("MAX_RECOVERY_HISTORY", "100"))
    ANSIBLE_PLAYBOOK_DIR: str = os.getenv("ANSIBLE_PLAYBOOK_DIR", "/ansible/playbooks")
    ANSIBLE_INVENTORY: str = os.getenv("ANSIBLE_INVENTORY", "/ansible/inventory.ini")
    ANSIBLE_CFG: str = os.getenv("ANSIBLE_CFG", "/ansible/ansible.cfg")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    PORT: int = int(os.getenv("WEBHOOK_PORT", "5001"))

    # Allowlist: only these alert names may trigger automated recovery
    RECOVERABLE_ALERTS: dict = {
        "NGINXDown": {
            "playbook": "restart_nginx.yml",
            "description": "Restart NGINX container",
        }
    }

settings = Settings()
