FROM python:3.12-slim
WORKDIR /app
COPY br_agent/requirements.txt br_agent/requirements.txt
RUN pip install --no-cache-dir -r br_agent/requirements.txt
COPY br_agent br_agent
ENV DATA_DIR=/data PYTHONUNBUFFERED=1
VOLUME ["/data", "/certs"]
CMD ["python", "-m", "br_agent.bot"]
