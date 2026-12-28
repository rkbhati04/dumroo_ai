FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RELAY_DATA_DIR=/data
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 10001 --create-home relay \
    && install -d -m 0700 -o relay -g relay /data
COPY backend/ backend/
COPY frontend/ frontend/
USER relay
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.hosted:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
