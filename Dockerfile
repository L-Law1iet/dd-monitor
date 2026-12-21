FROM python:3.14-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 DD_HOST=0.0.0.0 DD_PORT=8070
# Dependencies first, so code changes reuse this layer
COPY requirements.txt ./
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt
COPY *.py config.default.toml ./
COPY static ./static
USER 1000:1000
EXPOSE 8070
HEALTHCHECK --interval=60s --timeout=5s --start-period=5s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8070/healthz', timeout=4)"]
# server.py starts Uvicorn itself (one worker, limits from the settings); see the end of server.py
CMD ["python", "server.py"]
