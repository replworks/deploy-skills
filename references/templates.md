# Templates

A template is a deployment scenario for one framework: its applications, each application's port and health check
path, and the deploy workflow committed to the repository. **The project supplies its own Dockerfile.** A template
never supplies, commits, or changes a Dockerfile. If a Coolify-target repository has no Dockerfile, stop and tell the
user.

Ports below are defaults. Always confirm against the project's Dockerfile (`EXPOSE`, the server command) and show the
value to the user before registering.

| Template        | Target            | Applications (name, port, health path) | Extra Coolify settings              | Workflow                  |
| --------------- | ----------------- | -------------------------------------- | ----------------------------------- | ------------------------- |
| Laravel         | Coolify           | `app`, 80, `/up`                       | post-deployment command, storage    | `coolify-release.yml`     |
| Next.js         | Coolify           | `web`, 3000, `/`                       | -                                   | `coolify-release.yml`     |
| Node            | Coolify           | `app`, 3000, `/`                       | -                                   | `coolify-release.yml`     |
| Astro (Coolify) | Coolify           | `site`, 80, `/`                        | -                                   | `coolify-release.yml`     |
| Custom          | Coolify           | user-defined, one or more              | per application                     | `coolify-release.yml` (*) |
| Astro (Workers) | Cloudflare Worker | Worker named by the user               | -                                   | `cloudflare-workers.yml`  |

(*) Only applications built from a repository go into a deploy workflow. An application from an external image
(image name + tag, e.g. `redis:7`) gets no workflow; it is deployed directly in Coolify.

## Laravel extras

Read the Dockerfile and its entrypoint first; the values below are defaults for an image whose app lives in
`/var/www/html` and which does not migrate on its own.

- Post-deployment command (runs in the new container after each rolling update):
  `php artisan migrate --force --no-interaction; [ -L public/storage ] || php artisan storage:link --no-interaction`.
  **Skip it** when the image's entrypoint or start command already runs `migrate`; running it twice is wasted work and
  can race the entrypoint.
- Persistent storage: name `storage`, mount path `<app directory>/storage`, where the app directory is the image's
  `WORKDIR` (or the `cd` in its entrypoint): `/var/www/html` for php-fpm/nginx images, often `/app` for FrankenPHP.
  On first deploy the new empty named volume receives the image's `storage` content. Ask whether the app needs it at
  all (logs to stderr and database sessions/cache need no volume; local uploads do).
- `/up` is Laravel's built-in health route (Laravel 11+). If the project removed it, ask for another path.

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
