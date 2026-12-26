# syntax=docker/dockerfile:1
FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_ROOT_USER_ACTION=ignore PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN useradd --uid 1000 --create-home profiler && mkdir -p /workspace && chown 1000:1000 /workspace
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Sample generation and tests. Not part of the running app.
FROM base AS dev
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY --chown=1000:1000 . .
USER 1000
CMD ["pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS app
COPY profiler ./profiler
COPY samples/THE-ACME-CORP-LTD ./samples/THE-ACME-CORP-LTD
USER 1000
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --start-period=25s --retries=6 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/healthz', timeout=3)"
CMD ["python", "-m", "profiler.ui"]
