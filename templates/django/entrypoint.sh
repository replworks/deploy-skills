#!/bin/sh
# Reference entrypoint for a Django image that runs as two Coolify applications. Copy to docker/entrypoint.sh in the
# project. Each application sets APP_PROCESS in its Coolify environment variables:
#   web    (default): migrate, then exec the image's CMD (gunicorn)
#   worker:           exec the task worker; never migrates
# During a rolling update the old web container is still serving, and the old or new worker may run against the new
# schema, so every migration must work with both the old and the new code (add first, remove in a later release).
# If a migration fails, the web container exits, never becomes healthy, and Coolify keeps the old one serving.
set -e

case "${APP_PROCESS:-web}" in
  web)
    python manage.py migrate --noinput
    # exec: gunicorn becomes PID 1 and receives Coolify's SIGTERM directly.
    exec "$@"
    ;;
  worker)
    # The project's worker command, e.g. django-tasks: python manage.py db_worker
    # Celery: celery -A <project> worker --loglevel=info ; RQ: python manage.py rqworker default
    exec python manage.py db_worker
    ;;
  *)
    echo "Unknown APP_PROCESS: ${APP_PROCESS} (expected web or worker)" >&2
    exit 64
    ;;
esac
