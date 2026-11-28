FROM python:3.11.7-slim

WORKDIR /app

# Install Ansible and dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    openssh-client \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Ansible
RUN pip install --no-cache-dir ansible==8.7.0 ansible-core==2.15.9

# Copy application code
COPY . .

EXPOSE 5001

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5001/health')" || exit 1

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5001"]
