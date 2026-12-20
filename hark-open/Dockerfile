# Hark Open backend image (G22). Non-root, no secrets baked in (env comes from .env at run time).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HARK_HOST=0.0.0.0 HARK_PORT=8787
WORKDIR /app
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin hark
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent ./agent
COPY catalog ./catalog
COPY plugins ./plugins
COPY deploy ./deploy
COPY main.py hark.py ./
RUN mkdir -p /app/data /app/workspace && chown -R hark:hark /app/data /app/workspace
USER hark
EXPOSE 8787
# GET / is the only unauthenticated route; any 2xx means the server is up.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8787/', timeout=4).status < 300 else 1)"
CMD ["python", "hark.py", "--serve"]
