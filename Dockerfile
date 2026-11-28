FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=run.py

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p instance app/static/uploads/avatars app/static/upload/assignments

EXPOSE 8000

ENV MALLOC_ARENA_MAX=2 \
    PYTHONMALLOC=malloc

CMD ["sh", "-c", "flask db upgrade; exec gunicorn --workers 1 --threads 1 --timeout 120 --max-requests 300 --max-requests-jitter 50 -b 0.0.0.0:${PORT:-8000} run:app"]