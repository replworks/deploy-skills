#!/bin/sh
# Reference entrypoint for a Laravel image on FrankenPHP. Copy to docker/entrypoint.sh in the project.
# Runs in each new container before it serves. During a rolling update the old container is still serving, so every
# migration must work with both the old and the new code (add first, remove in a later release).
# If anything fails, the container exits, never becomes healthy, and Coolify keeps the old container.
set -e

cd /app

# The storage volume is mounted at /app/storage/app; recreate the public link if the image lacks it.
[ -L public/storage ] || php artisan storage:link --no-interaction

php artisan migrate --force --no-interaction
# Coolify's environment is only known at runtime, so caches are built here.
php artisan optimize

exec "$@"
