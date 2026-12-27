FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Run application as a dedicated non-root user
RUN groupadd --system sonicdna \
    && useradd --system --gid sonicdna --home-dir /home/sonicdna --create-home sonicdna

WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY --chown=sonicdna:sonicdna backend/ /app/backend/
COPY --chown=sonicdna:sonicdna frontend/ /app/frontend/
COPY --chown=sonicdna:sonicdna images/ /app/images/

RUN chown sonicdna:sonicdna /app /app/backend

USER sonicdna

EXPOSE 8000

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--timeout-graceful-shutdown", "15"]
