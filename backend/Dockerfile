# syntax=docker/dockerfile:1
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt requirements-ocr.txt ./
RUN pip install -r requirements.txt && pip install --no-deps -r requirements-ocr.txt
RUN useradd --create-home --uid 10001 openhealth
COPY app ./app
# Models and patient data live outside the image: mount them.
ENV OPENHEALTH_REGISTRY_DIR=/registry OPENHEALTH_DATA_DIR=/data OPENHEALTH_LOG_DIR=/app/logs OPENHEALTH_LOG_JSON=true
RUN mkdir -p /registry /data /app/logs && chown -R openhealth /data /app/logs
USER openhealth
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
