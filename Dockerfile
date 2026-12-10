# One image for the API service and the refresh job (Cloud Run).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PORT=8080 INDEX_LOAD_ONLY=1
WORKDIR /app

COPY backend/requirements-runtime.txt backend/requirements-lock.txt backend/
# Pinned so document text (and so the index) is the same on every build.
RUN pip install -r backend/requirements-lock.txt

COPY backend/*.py backend/
COPY sources/manifest.yaml sources/manifest.lock.json sources/
# Fallback data; the service replaces it with the published version at startup.
COPY data/structured data/structured
COPY data/index/openrouter-baai_bge-m3 data/index/openrouter-baai_bge-m3

RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app
WORKDIR /app/backend

# The refresh job overrides this with: python refresh.py
CMD ["sh", "-c", "python cloud_data.py fetch && exec uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers 1 --timeout-keep-alive 75"]
