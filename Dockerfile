# One image for every AgentBorder service (gateway, demo suppliers, demo buyer).
# API keys are passed at runtime (compose env_file / Secret Manager), never baked in.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY agentborder ./agentborder
# Durable state (SQLite memory, A2A task store, buyer checkpoints, signing keys) lives on a volume.
RUN mkdir -p /app/data && useradd -m -u 10001 border && chown -R border /app
USER border
VOLUME ["/app/data"]
EXPOSE 8600 9400
CMD ["python", "-m", "agentborder.gateway"]
