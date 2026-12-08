# Templates

A template is a deployment scenario for one framework: its applications, each application's port and health check
path, and the deploy workflow committed to the repository. **The project supplies its own Dockerfile.** A template
never replaces it. Where a template has reference files (Laravel, Django), compare the project's files with them and propose
each change in the project's PR for the user to approve. If a Coolify-target repository has no Dockerfile, offer the
reference files as a starting point or stop.

Ports below are defaults. Always confirm against the project's Dockerfile (`EXPOSE`, the server command) and show the
value to the user before registering.

| Template        | Target            | Applications (name, port, health path) | Extra Coolify settings              | Workflow                  |
| --------------- | ----------------- | -------------------------------------- | ----------------------------------- | ------------------------- |
| Laravel         | Coolify           | `app`, 8080, `/up`                     | storage volume, stop grace period   | `coolify-release.yml`     |
| Django          | Coolify           | `web`, 8000, `/up`; optional `worker` (same image, no port) | stop grace period; worker as in Worker | `coolify-release.yml` |
| Next.js         | Coolify           | `web`, 3000, `/`                       | -                                   | `coolify-release.yml`     |
| Node            | Coolify           | `app`, 3000, `/`                       | -                                   | `coolify-release.yml`     |
| Astro (Coolify) | Coolify           | `site`, 80, `/`                        | -                                   | `coolify-release.yml`     |
| Custom          | Coolify           | user-defined, one or more              | per application                     | `coolify-release.yml` (*) |
| Worker          | Coolify           | `worker`, no port, no HTTP health path | no rolling update, storage, stop grace period | `coolify-release.yml` |
| Astro (Workers) | Cloudflare Worker | Worker named by the user               | -                                   | `cloudflare-workers.yml`  |

(*) Only applications built from a repository go into a deploy workflow. An application from an external image
(image name + tag, e.g. `redis:7`) gets no workflow; it is deployed directly in Coolify.

## Laravel (FrankenPHP)

The baseline is a FrankenPHP image that runs the web server, the queue worker, and the scheduler under supervisord,
as `www-data`, from `/app`, serving HTTP on 8080. Reference files: `templates/laravel-frankenphp/`
(`Dockerfile.runtime`, `Caddyfile`, `supervisord.conf`, `entrypoint.sh`).

Observed on 2026-12-05 with Docker 29 on arm64 (an etern build with the reference files, MySQL 8.0, two containers
sharing a volume at `/app/storage`; not through Coolify): `/up` 200; supervisord ran web, `queue:work`, `schedule:work`;
`public/storage -> /app/storage/app/public` served an upload from the volume, also from the second container;
`/.htaccess` 404; with both containers running, each minute's `onOneServer()` task ran once and the other container
logged "Skipping ... already ran on another server"; `docker stop` of one container took 3 s with exit code 0 (web,
scheduler, and worker stopped cleanly) while the other answered every request. Not yet observed: a Coolify rolling
update with these settings, and a job longer than `stopwaitsecs`.

### Image checklist

Compare the project's Dockerfile, entrypoint, and supervisord config with the reference. Each missing item is a
proposed change to the project's own files, made in the project's PR and approved by the user. Never change them
silently, and never deploy an image that fails a required item.

| Requirement                                                                 | Why                                              |
| --------------------------------------------------------------------------- | ------------------------------------------------ |
| `WORKDIR /app`, `USER www-data`, `SERVER_NAME=:8080`, `EXPOSE 8080`          | port and paths below                             |
| `php artisan storage:link` at build, and in the entrypoint when missing      | `public/storage` -> `/app/storage/app/public`, in the volume |
| supervisord programs: web (`frankenphp run`), `queue:work`, `schedule:work`  | scheduler and worker run with the site           |
| each program `stopsignal=TERM` with a `stopwaitsecs`                         | in-flight requests and jobs finish on stop       |
| `pcntl` extension                                                           | `queue:work` handles TERM between jobs           |
| entrypoint: `migrate --force`, then `optimize`, then `exec "$@"`             | runs before the container can become healthy     |
| dotfiles under `public/` answer 404 (reference `Caddyfile`)                  | the image's default Caddyfile serves them        |
| cache store with locks (`database` or `redis`)                              | `onOneServer()` during the rolling overlap       |

### Coolify settings

- Port `8080`; health check enabled, path `/up`, port 8080. Without a Coolify health check Coolify treats a started
  container as ready, before migrations and caches are done.
- Persistent storage: name `storage`, mount path `/app/storage/app` (see "Storage" below).
- Stop Grace Period: larger than the largest `stopwaitsecs` (reference: 60 -> set 75). Default is 30 seconds.
- No post-deployment command: the entrypoint already migrates.
- Rolling update prerequisites: see coolify.md.

### Storage

Laravel's `storage/app` holds files the application creates (the `public` and `local` disks); `storage/framework`
and `storage/logs` hold files the framework recreates. Only `storage/app` is kept:

- Mount `/app/storage/app`. Public uploads (`storage/app/public`, behind the `public/storage` link) and private files
  (`storage/app/private`) survive deployments, and both containers share them during a rolling update. The volume is
  filled from the image (with its owner, `www-data`) only when it is first created; later images do not change it.
  `Storage` creates missing directories on write; code that writes with `storage_path()` directly calls
  `File::ensureDirectoryExists()` first.
- Not `/app/storage`: compiled Blade views are named by a hash of the template's path relative to the app, so the
  old and new images use the same file names. In a shared `storage/framework/views`, the containers overwrite each
  other's views during the overlap, and an old view can stay in use after the deployment (Laravel source:
  `Illuminate\View\Compilers\Compiler::getCompiledPath`, `isExpired`).
- Files outside `storage/app` (`framework/`, `logs/`) start fresh in each container.

Observed on 2026-12-05 (Docker 29, a named volume at `/app/storage/app`, two image versions, as `www-data`): the volume
took the image's owner `www-data`; a write through `public/storage` and a file in `private/` survived into a container
of the next image; a directory added under `storage/app` in the next image did not appear in the volume; a directory
created at runtime did; `storage/framework` came from the next image.

So these runtime settings must not use files. Check each in the plan, from the project's `.env.example` and
`config/*.php` defaults; the values in Coolify are only visible to the user, so ask them to confirm. A value in Coolify
overrides the image's `ENV`.

| Setting                  | With `file`                                                | Propose                                   |
| ------------------------ | ---------------------------------------------------------- | ----------------------------------------- |
| `SESSION_DRIVER`         | every deployment signs everyone out                        | `database` (`sessions` table) or `redis`  |
| `CACHE_STORE`            | cache and `onOneServer()` locks are per container          | `database` (`cache`, `cache_locks`) or `redis` |
| `APP_MAINTENANCE_DRIVER` | `artisan down` affects one container and ends on deployment | `cache`, with `APP_MAINTENANCE_STORE` = the cache store |
| `LOG_CHANNEL`            | logs stay in the container and are lost                    | `stderr` (shown in Coolify's logs)        |

Laravel 11+ defaults sessions, cache, and queue to `database`; a new project usually needs only the last two. Each
change is its own step in the plan.

If the user keeps file sessions or a file cache, add a volume per directory instead, on one server only:
`/app/storage/framework/sessions` and `/app/storage/framework/cache`, with `APP_MAINTENANCE_DRIVER=cache` and
`APP_MAINTENANCE_STORE=file` (the `down` file itself cannot be a volume). File cache entries are removed only when
read after expiry; tell the user the volume grows. Never mount `storage/framework/views` or `bootstrap/cache`.

For more than one server, or no local disk at all, the direction is object storage (S3 or R2) for uploads.

### Application rules for a rolling update without downtime

Tell the user these once; they are code rules the plugin cannot enforce.

- Migrations run while the old container still serves: they must work with the old code too (add a column now, drop
  the old one in a later release).
- During the overlap both containers run the scheduler: give every scheduled task `->onOneServer()` (and
  `->withoutOverlapping()` for long ones). A closure task needs `->name('...')` before `->onOneServer()`, or every
  artisan command, including the image build's `package:discover`, fails.
- Jobs must be safe to retry: a job still running when the grace period ends is killed and retried.
- `/up` only proves the app boots. If the site needs the database to answer, say so; a stricter health route is the
  project's choice.

## Django

One image, built once per release, runs as up to two Coolify applications:

- `web`: gunicorn on 8000 (the default port; confirm against the Dockerfile), with a domain. Only this application
  runs `migrate`.
- `worker` (optional, when the project runs background tasks): the task worker, e.g. django-tasks
  `python manage.py db_worker`, Celery, or RQ, from the **same image** and the same tag. It never migrates and serves
  no HTTP.

Reference files: `templates/django/` (`Dockerfile`, `entrypoint.sh`). The entrypoint chooses the process from the
`APP_PROCESS` environment variable (`web` by default, `worker`), set per application in Coolify. Coolify environment
variables are an observed mechanism (coolify.md); overriding an image application's start command in Coolify (Custom
Docker Options `--entrypoint`) is not yet observed. If a project already switches by start command (e.g. its
Dockerfile says "worker: Coolify start command"), propose the `APP_PROCESS` switch in its PR, or verify the override
on the first deployment before relying on it.

Not yet observed: any Django deployment through Coolify, and the reference files have not been built. The first real
deployment is planned for a Django 6.1 project with django-tasks (`DatabaseBackend` + `db_worker`) on MySQL 8.4,
built on self-hosted Linux ARM64 runners for an arm64 Coolify server; record what it shows here.

### One image, two applications

- Image name: one built image, so `ghcr.io/<owner>/<repo>` (see "Image names"). Both applications are registered
  with that image name and tag `latest`.
- Workflow: `__BUILD__` holds **one** build + push pair (the image); `__APPLICATIONS__` lists **both** UUIDs, `web`
  first. The workflow sets each listed application to the new tag and deploys it, so one build feeds both.
- The workflow starts both deployments one after the other without waiting, so the new worker can start before the
  new web container has migrated (and the old worker keeps running against the new schema until it is stopped).
  Worker code must work with the schema before and after the release's migrations, the same rule as a rolling
  update. Not yet observed: the order in which Coolify runs the two deployments.

### Image checklist

Compare the project's Dockerfile and entrypoint with the reference. Each missing item is a proposed change to the
project's own files, made in the project's PR and approved by the user.

| Requirement                                                                 | Why                                              |
| --------------------------------------------------------------------------- | ------------------------------------------------ |
| `collectstatic --noinput` at build; WhiteNoise (or similar) serves them      | no separate static server; build needs no secrets or database |
| gunicorn exec'd as PID 1 (exec-form `CMD`, or `exec` in the entrypoint)      | a shell as PID 1 does not pass SIGTERM on        |
| gunicorn `--graceful-timeout` below the stop grace period                    | in-flight requests finish before the kill        |
| the worker finishes or hands back its task on SIGTERM                        | Coolify stops the old worker before the new one starts; check the worker library's behavior |
| web: `migrate --noinput` before gunicorn; worker: no migrate                 | one migrator; a failed migration keeps the old web container serving |
| logs to stdout / stderr (`--access-logfile -`, `LOGGING` to console)          | shown in Coolify's logs                          |
| non-root `USER`                                                             | the process cannot change the image              |
| `curl` (or `wget`) in the runtime image                                      | Coolify's health check runs inside the container with one of them; `python:*-slim` has neither |
| `mysqlclient`: `default-libmysqlclient-dev`, `pkg-config` (+ a compiler) at build; `libmariadb3` at runtime | the driver compiles at build and links at runtime |
| `.dockerignore` excludes `.env`, `.venv`, local databases                    | secrets and local state stay out of the image    |

### Health check

Django has no built-in health route; the project adds one, e.g. `/up` returning 200 without touching the database
(a stricter check that needs the database is the project's choice). Coolify's check is a plain HTTP request to
`localhost:<port><path>` inside the container, so:

- `SECURE_SSL_REDIRECT = True` answers it with 301 (no `X-Forwarded-Proto`, so the request is not secure). Exempt the
  path: `SECURE_REDIRECT_EXEMPT = [r"^up$"]` (regexes against the path without its leading slash), or a middleware
  answering it before `SecurityMiddleware`.
- `Host: localhost` must be in `ALLOWED_HOSTS`, or Django answers 400.
- Check both from the image before registering: `docker run` it, then
  `docker exec <container> curl -fsS http://localhost:8000/up`.

Not yet observed: Coolify's exact health check command for a Django image (documented as curl or wget inside the
container).

### Coolify settings

`web`:

- Port `8000`; health check enabled, path `/up`, port 8000. With it, a deployment whose container does not become
  healthy (failed migration, bad settings) fails and the previous version keeps serving.
- Domain `https://<fqdn>`.
- Rolling update on (coolify.md).
- Stop grace period above gunicorn's `--graceful-timeout` (reference: 30 -> set 45). Default is 30 seconds.
- No post-deployment command: the entrypoint migrates.

`worker` (the Worker template's settings, see "Worker"):

- `APP_PROCESS=worker` (or the start command override, once verified).
- No domain (`autogenerate_domain: false`); `ports_exposes` = the image's `EXPOSE` (8000), nothing listens on it.
- Health check off (`health_check_enabled: false`).
- No rolling update: container naming "Consistent name", so two workers never run the same tasks at once.
- Stop grace period longer than the longest task needs to finish after SIGTERM.
- No storage unless the worker writes files that must survive deployments.

Both applications get the same runtime environment variables (database, secret key, third-party credentials); the
worker needs everything the tasks use.

### Runtime settings behind Coolify's proxy

Check each in the plan, from the project's `settings.py` and how it reads the environment; the values in Coolify are
only visible to the user, so ask them to confirm.

| Setting                    | Value                                                      | Why                                         |
| -------------------------- | ---------------------------------------------------------- | ------------------------------------------- |
| `SECURE_PROXY_SSL_HEADER`  | `("HTTP_X_FORWARDED_PROTO", "https")`                      | Traefik terminates TLS; without it every request looks like HTTP and `SECURE_SSL_REDIRECT` loops |
| `ALLOWED_HOSTS`            | the domain and `localhost`                                 | `localhost` for the health check            |
| `CSRF_TRUSTED_ORIGINS`     | `https://<fqdn>`                                           | form posts over the proxy are refused otherwise |
| `DEBUG`                    | off                                                        | never in production                         |
| `SECRET_KEY`               | from an environment variable, set in Coolify               | never in the image or the repository        |
| `DATABASE_URL`             | `mysql://<user>:<password>@<db-uuid>:3306/<db>` (dj-database-url) | one variable for the Coolify database; or the project's own `DB_*` names |
| `SESSION_ENGINE`           | `db` or `cache` with a shared cache                        | `file` sessions sign everyone out on each deployment |
| `CACHES`                   | database or Redis                                          | `LocMemCache` / `FileBasedCache` are per container |

`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, and HSTS are the project's choice; with
`SECURE_SSL_REDIRECT` on, the health path needs the exemption above. Media uploads (`MEDIA_ROOT`) need a persistent
volume on `web` (and on `worker` if it writes them), or object storage.

### Application rules for a rolling update without downtime

Tell the user these once; they are code rules the plugin cannot enforce.

- Migrations run while the old `web` container still serves, and while the old or new worker runs: they must work
  with the old code too (add a column now, drop the old one in a later release).
- Tasks must be safe to retry: a task still running when the worker's grace period ends is killed.
- `/up` only proves the app boots, unless the project makes it check the database.

## Worker

A long-running process that serves no HTTP: a collector, a queue consumer, a bot over an outbound connection (e.g.
Slack Socket Mode). It runs as exactly one container. Use it when the Dockerfile exposes no port, or its command is
not a web server.

### Image checklist

Compare the project's Dockerfile with these. Each missing item is a proposed change in the project's PR, approved by
the user.

| Requirement                                                              | Why                                                  |
| ------------------------------------------------------------------------ | ---------------------------------------------------- |
| exec-form `ENTRYPOINT` / `CMD` (JSON array), the process itself as PID 1  | a shell form runs `sh` as PID 1, which does not pass SIGTERM on |
| the process finishes or saves its work on SIGTERM, within the grace period | Coolify stops the old container before the new one starts |
| logs to stdout / stderr                                                  | shown in Coolify's logs; files in the container are lost |
| writes data only under the mounted path                                  | everything else is lost on each deployment           |
| a `HEALTHCHECK` (optional)                                                | without one, a started container counts as running   |

### Coolify settings

- No domain: create with `autogenerate_domain: false`, and no `domains`.
- Port: the create call requires `ports_exposes`. Pass the image's `EXPOSE` if it has one, otherwise `80`; nothing
  listens on it and no domain routes to it. Observed on 2026-12-07: a process that listens on no port deploys and
  runs; the port is not published on the host.
- Health check: `health_check_enabled: false`. Coolify's check is an HTTP request. The image's `HEALTHCHECK`, if any,
  is used instead.
- No rolling update. Two containers of a worker overlap during a rolling update: both run the same jobs, both write
  the same storage, and both hold the same outbound connection (two Slack Socket Mode connections both receive each
  command). Turn it off with container naming "Consistent name" (coolify.md "Rolling updates"), so Coolify stops the
  old container before starting the new one. Each deployment then has a short gap with no worker running; tell the
  user. The API sets it: `PATCH /applications/{uuid}` `{is_consistent_container_name_enabled: true}`. Observed on
  2026-12-07: during a redeployment, sampled every second, at most one container ran (1 -> 0 -> 1).
- Stop grace period: longer than the process needs to finish after SIGTERM (default 30 seconds). A process still
  running at the end is killed.
- Storage, chosen by the user:
  - a persistent volume (`type: persistent`, name + mount path), kept by Coolify; or
  - a host directory (`type: file`, `is_directory: true`, `fs_path` = absolute path on the server such as a NAS
    share, and a mount path), when the data must be reachable outside Coolify. The directory must exist and be
    writable by the image's user. Observed on 2026-12-07 on a Synology NAS: existing data was kept and the worker
    kept writing to it. A `persistent` storage does not take a host path (coolify.md "Storages").
- Server user: a server connected as a non-root user needs a group of the same name (coolify.md "Limits and reads").
- No post-deployment command.

## Astro (Coolify)

The repository's Dockerfile builds the site and serves `dist/` (e.g. nginx, Caddy, or `serve`). Port is whatever that
server listens on; 80 is only the default for nginx/Caddy images.

## Image names (GHCR)

Count built images (Dockerfiles built), not applications: several applications can run one image (Django `web` and
`worker`).

- One built image in the repository: `ghcr.io/<owner>/<repo>` (lowercase).
- More than one: `ghcr.io/<owner>/<repo>-<slug>`, the slug naming the image (e.g. the application it is for).

## Filling `coolify-release.yml`

Commit the filled file at `.github/workflows/release.yml`. If the repository already has a workflow at that path,
see "Existing deployments" in the setup skill before replacing it.

- `__RUNS_ON__`: `[label, label, ...]`. The runner must reach the Coolify URL and have `docker`, `jq`, `curl`.
  Ask the user; do not guess. Observed working: self-hosted macOS ARM64. Not yet observed: Linux self-hosted and
  GitHub-hosted runners (tell the user it is unverified if they choose one). A self-hosted runner in an organization
  runner group serves a public repository only if the group allows public repositories. The runner needs the
  buildx plugin: the workflow builds with a job-only `DOCKER_CONFIG` and links the runner's
  `~/.docker/cli-plugins` into it, then checks `docker buildx version`. Observed on 2026-12-05 (filmo, self-hosted
  macOS ARM64, Docker Desktop): without that link `docker buildx` is unknown, `docker build` falls back to the
  legacy builder, and a Dockerfile with `COPY --chmod` fails; with it, buildx v0.39.0 builds and the deployment
  finished.
- `__SERVER_UUID__`: the Coolify server the applications were registered on.
- `__BUILD__`: for each built image (once, however many applications run it), two lines indented by exactly 10
  spaces:

  ```text
            docker build -t "<image>:$TAG" -f '<dockerfile path>' --label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY" .
            docker push "<image>:$TAG"
  ```

  Add `--platform linux/<arch>` when the runner's architecture differs from the Coolify server's, and
  `--build-arg NAME="value"` for build arguments the Dockerfile declares (read its `ARG` lines; e.g.
  `--build-arg BUILD_IMAGE="<image>:$TAG"`). Never pass secrets as build arguments.
- `__APPLICATIONS__`: the UUIDs of every Coolify application that runs a built image, space-separated. Each gets the
  run's tag and a deployment. An image shared by two applications (Django `web` + `worker`) has one build pair and
  both UUIDs here, the application that migrates first. The number of UUIDs need not equal the number of build
  pairs; each UUID appears once.

## Filling `cloudflare-workers.yml`

Commit the filled file at `.github/workflows/deploy.yml`. If the repository already has a workflow at that path,
see "Existing deployments" in the setup skill before replacing it.

- `__RUNS_ON__`: runner labels, as for `coolify-release.yml` (ask; do not guess). Observed working: self-hosted Linux
  ARM64 in Docker (`[self-hosted, docker, ARM64]`).
- `__DEPLOY_COMMAND__`:
  - The repository has a Wrangler configuration file (`wrangler.json`, `wrangler.jsonc`, `wrangler.toml`): `deploy`.
    The file is the only source of the Worker's name, assets directory, compatibility date, and routes; flags would
    override some of its values and not others. Check that its assets directory is the build output (`./dist` for
    Astro).
  - No configuration file: `deploy --name <worker> --assets ./dist --compatibility-date <YYYY-MM-DD>`, with the
    Worker name the user chose and the setup date. Suggest adding a Wrangler configuration file instead when the user
    needs routes or a custom domain.
- The build step runs `npm ci` when `package-lock.json` exists, `pnpm install --frozen-lockfile` for
  `pnpm-lock.yaml`, otherwise `npm install`; then the `build` script. Confirm the repository's `build` script
  produces the assets directory.

### Optional: run CI before building

If the repository has a reusable CI workflow (`on: workflow_call`), or its rules require CI on the release ref, add a
`ci` job and make `release` depend on it. Pass the ref the CI workflow expects (read its `inputs`):

```yaml
jobs:
  ci:
    uses: ./.github/workflows/ci.yml
    with:
      ref: ${{ github.event.release.tag_name || github.ref_name }}
  release:
    needs: ci
    # ... unchanged
```

Allowed characters (these values are written into the workflow, so reject anything else):

- runner label: `[A-Za-z0-9._-]+`
- Dockerfile path: relative, no `..`, `[A-Za-z0-9._/-]+`
- UUIDs: `[A-Za-z0-9]+`
- tags: `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`
- build argument names: `[A-Za-z_][A-Za-z0-9_]*`
- Worker name: `[a-z0-9][a-z0-9-]{0,62}`
- compatibility date: `[0-9]{4}-[0-9]{2}-[0-9]{2}`
