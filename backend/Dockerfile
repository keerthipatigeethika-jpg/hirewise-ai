# HireWise AI Backend - Google Cloud Run Container
FROM python:3.12-slim

# Keep Python logs instant and skip .pyc clutter
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Install Python dependencies first for better Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source code
COPY app ./app

# Create directory for temporary local uploads (use Cloud Storage in production)
RUN mkdir -p /app/uploads

# Run FastAPI using Uvicorn on the port provided by Cloud Run ($PORT)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
