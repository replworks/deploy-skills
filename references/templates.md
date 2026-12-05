# Templates

A template is a deployment scenario for one framework: its applications, each application's port and health check
path, and the deploy workflow committed to the repository. **The project supplies its own Dockerfile.** A template
never replaces it. Where a template has reference files (Laravel), compare the project's files with them and propose
each change in the project's PR for the user to approve. If a Coolify-target repository has no Dockerfile, offer the
reference files as a starting point or stop.

Ports below are defaults. Always confirm against the project's Dockerfile (`EXPOSE`, the server command) and show the
value to the user before registering.

| Template        | Target            | Applications (name, port, health path) | Extra Coolify settings              | Workflow                  |
| --------------- | ----------------- | -------------------------------------- | ----------------------------------- | ------------------------- |
| Laravel         | Coolify           | `app`, 8080, `/up`                     | storage volume, stop grace period   | `coolify-release.yml`     |
| Next.js         | Coolify           | `web`, 3000, `/`                       | -                                   | `coolify-release.yml`     |
| Node            | Coolify           | `app`, 3000, `/`                       | -                                   | `coolify-release.yml`     |
| Astro (Coolify) | Coolify           | `site`, 80, `/`                        | -                                   | `coolify-release.yml`     |
| Custom          | Coolify           | user-defined, one or more              | per application                     | `coolify-release.yml` (*) |
| Astro (Workers) | Cloudflare Worker | Worker named by the user               | -                                   | `cloudflare-workers.yml`  |

(*) Only applications built from a repository go into a deploy workflow. An application from an external image
(image name + tag, e.g. `redis:7`) gets no workflow; it is deployed directly in Coolify.

## Laravel (FrankenPHP)

The baseline is a FrankenPHP image that runs the web server, the queue worker, and the scheduler under supervisord,
as `www-data`, from `/app`, serving HTTP on 8080. Reference files: `templates/laravel-frankenphp/`
(`Dockerfile.runtime`, `Caddyfile`, `supervisord.conf`, `entrypoint.sh`).

Observed on 2026-12-05 with Docker 29 on arm64 (an etern build with the reference files, MySQL 8.0, two containers
sharing the storage volume; not through Coolify): `/up` 200; supervisord ran web, `queue:work`, `schedule:work`;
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
| `php artisan storage:link` at build, and in the entrypoint when missing      | `public/storage` must point at the storage volume |
| supervisord programs: web (`frankenphp run`), `queue:work`, `schedule:work`  | scheduler and worker run with the site           |
| each program `stopsignal=TERM` with a `stopwaitsecs`                         | in-flight requests and jobs finish on stop       |
| `pcntl` extension                                                           | `queue:work` handles TERM between jobs           |
| entrypoint: `migrate --force`, then `optimize`, then `exec "$@"`             | runs before the container can become healthy     |
| dotfiles under `public/` answer 404 (reference `Caddyfile`)                  | the image's default Caddyfile serves them        |
| cache store with locks (`database` or `redis`)                              | `onOneServer()` during the rolling overlap       |

### Coolify settings

- Port `8080`; health check enabled, path `/up`, port 8080. Without a Coolify health check Coolify treats a started
  container as ready, before migrations and caches are done.
- Persistent storage: name `storage`, mount path `/app/storage`. Uploads on the `public` disk live there, behind the
  `public/storage` link. The volume is filled from the image only when it is first created; later images do not
  change it.
- Stop Grace Period: larger than the largest `stopwaitsecs` (reference: 60 -> set 75). Default is 30 seconds.
- No post-deployment command: the entrypoint already migrates.
- Rolling update prerequisites: see coolify.md.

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

## Astro (Coolify)

The repository's Dockerfile builds the site and serves `dist/` (e.g. nginx, Caddy, or `serve`). Port is whatever that
server listens on; 80 is only the default for nginx/Caddy images.

## Image names (GHCR)

- One built application in the repository: `ghcr.io/<owner>/<repo>` (lowercase).
- More than one: `ghcr.io/<owner>/<repo>-<application-slug>`.

## Filling `coolify-release.yml`

Commit the filled file at `.github/workflows/release.yml`. If the repository already has a workflow at that path,
see "Existing deployments" in the setup skill before replacing it.

- `__RUNS_ON__`: `[label, label, ...]`. The runner must reach the Coolify URL and have `docker`, `jq`, `curl`.
  Ask the user; do not guess. Observed working: self-hosted macOS ARM64. Not yet observed: Linux self-hosted and
  GitHub-hosted runners (tell the user it is unverified if they choose one). A self-hosted runner in an organization
  runner group serves a public repository only if the group allows public repositories.
- `__SERVER_UUID__`: the Coolify server the applications were registered on.
- `__BUILD__`: for each built application, two lines indented by exactly 10 spaces:

  ```text
            docker build -t "<image>:$TAG" -f '<dockerfile path>' --label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY" .
            docker push "<image>:$TAG"
  ```

  Add `--platform linux/<arch>` when the runner's architecture differs from the Coolify server's, and
  `--build-arg NAME="value"` for build arguments the Dockerfile declares (read its `ARG` lines; e.g.
  `--build-arg BUILD_IMAGE="<image>:$TAG"`). Never pass secrets as build arguments.
- `__APPLICATIONS__`: the Coolify application UUIDs, space-separated, same order.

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
