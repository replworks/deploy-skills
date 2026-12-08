# Reference Dockerfile for a Django image that runs as a web application (gunicorn) and a worker application in
# Coolify. Compare the project's Dockerfile with it; the project keeps its own dependency tool (pip, uv, Poetry).
# Replace <project> with the Django project package (the one holding wsgi.py).
FROM python:3.14-slim AS build

# mysqlclient compiles against the MySQL client headers. Drop this line when the project uses PostgreSQL (psycopg) or
# a pure-Python driver.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN python -m venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# .dockerignore must exclude .env, .venv, and local databases, or they are copied into the image.
COPY . .
# Static files are collected at build time and served by WhiteNoise; collectstatic must not need the database or
# secrets (give SECRET_KEY a build-only default in settings, never a build argument).
RUN python manage.py collectstatic --noinput

FROM python:3.14-slim

# libmariadb3: the runtime library mysqlclient links against. curl: Coolify's health check runs inside the container
# with curl or wget, and the slim image has neither.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libmariadb3 curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN useradd --create-home --uid 10001 app
COPY --from=build --chown=app:app /app /app
COPY --chmod=755 docker/entrypoint.sh /usr/local/bin/app-entrypoint

USER app

EXPOSE 8000

ENTRYPOINT ["app-entrypoint"]
# --graceful-timeout stays below Coolify's stop grace period (set 45 s for this value), so in-flight requests finish
# before the container is killed. --access-logfile - and the default error log go to stdout / stderr.
CMD ["gunicorn", "<project>.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2", "--graceful-timeout", "30", "--access-logfile", "-"]
