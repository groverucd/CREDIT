FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY web ./web
COPY models ./models
COPY migrations ./migrations

RUN useradd --create-home app && chown app /app
USER app

ENV PORT=8000
EXPOSE 8000

# The host's proxy passes the visitor's address along, which rate limiting needs.
CMD ["sh", "-c", "exec uvicorn src.api.server:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
