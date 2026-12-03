FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOMEAPPS_CONFIG=/data/config.json \
    APP=hub \
    PORT=8080

RUN apk add --no-cache tzdata \
    && adduser -D -H -u 1000 app \
    && mkdir -p /data && chown app:app /data

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ ./app/

USER app
EXPOSE 8080 8095

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ['PORT'], timeout=4)" || exit 1

# APP=hub serves the public pages; APP=admin serves the configuration page.
CMD ["sh", "-c", "exec gunicorn --chdir /srv/app --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --access-logfile - --no-control-socket ${APP}:app"]
