# Catálogo: one small image, Python standard library only (no pip install at all).
FROM python:3.13-alpine

LABEL org.opencontainers.image.title="Catálogo" \
      org.opencontainers.image.description="Read-only inventory of your home media server: movies, shows, games, books, music." \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    DATA_DIR=/data

WORKDIR /app
COPY catalogo ./catalogo
COPY web ./web

# runs as an unprivileged user; /data holds catalog.json, history.json and the poster cache
RUN adduser -D -H -u 1000 catalogo && mkdir -p /data && chown catalogo:catalogo /data
USER catalogo
VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=60s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT','8080'), timeout=4)" || exit 1

CMD ["python", "-m", "catalogo"]
