# Ansible Recovery Automation

This directory contains Ansible configuration for automated NGINX recovery.

## Structure

- `ansible.cfg` - Ansible configuration
- `inventory.ini` - Target host inventory (local Docker)
- `playbooks/restart_nginx.yml` - NGINX recovery playbook

## Manual Execution

Run the recovery playbook manually:

```bash
ansible-playbook -i inventory.ini playbooks/restart_nginx.yml
```

## Requirements

- Ansible 2.15+
- Python 3.8+
- Docker accessible from the execution environment
- `community.docker` collection (optional, using shell commands as fallback)

## Installation

```bash
pip install ansible==8.7.0
```

## Notes

The playbook executes against `localhost` using `ansible_connection=local`, meaning it runs commands directly on the Docker host rather than via SSH.
