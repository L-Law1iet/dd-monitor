FROM python:3.14-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DD_HOST=0.0.0.0 DD_PORT=8070
COPY *.py config.default.toml ./
COPY static ./static
USER 1000:1000
EXPOSE 8070
HEALTHCHECK --interval=60s --timeout=5s --start-period=5s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8070/healthz', timeout=4)"]
CMD ["python", "server.py"]
