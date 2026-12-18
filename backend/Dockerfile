FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app

RUN addgroup --system ews && adduser --system --ingroup ews ews
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY backend /app
RUN mkdir -p /data/lms_storage && chown -R ews:ews /app /data
USER ews
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
