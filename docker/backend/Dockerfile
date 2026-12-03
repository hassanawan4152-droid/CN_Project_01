FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

RUN useradd --system appuser
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "flask --app app init-db && exec gunicorn -w 2 -b 0.0.0.0:8000 --access-logfile - app:app"]
