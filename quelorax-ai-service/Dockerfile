FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ai_server.py booking_nlp.py ./
COPY ai_models ./ai_models

EXPOSE 8084
CMD ["sh", "-c", "uvicorn ai_server:app --host 0.0.0.0 --port ${PORT:-8084}"]
