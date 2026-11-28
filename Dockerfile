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

CMD ["sh", "-c", "flask db upgrade && gunicorn --workers 1 --threads 2 --timeout 120 -b 0.0.0.0:${PORT:-8000} run:app"]