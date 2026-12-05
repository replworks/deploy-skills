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

Set before the first deployment:

- Post-deployment command (runs in the new container after each rolling update):
  `php artisan migrate --force --no-interaction; [ -L public/storage ] || php artisan storage:link --no-interaction`
- Persistent storage: name `storage`, mount path `/var/www/html/storage`. On first deploy the new empty named volume
  receives the image's `storage` content.
- `/up` is Laravel's built-in health route (Laravel 11+). If the project removed it, ask for another path.

## Astro (Coolify)

The repository's Dockerfile builds the site and serves `dist/` (e.g. nginx, Caddy, or `serve`). Port is whatever that
server listens on; 80 is only the default for nginx/Caddy images.

## Image names (GHCR)

- One built application in the repository: `ghcr.io/<owner>/<repo>` (lowercase).
- More than one: `ghcr.io/<owner>/<repo>-<application-slug>`.

## Filling `coolify-release.yml`

- `__RUNS_ON__`: `[label, label, ...]`. The runner must reach the Coolify URL and have `docker`, `jq`, `curl`.
  Ask the user; do not guess. Observed working: self-hosted macOS ARM64. Not yet observed: Linux self-hosted and
  GitHub-hosted runners (tell the user it is unverified if they choose one).
- `__SERVER_UUID__`: the Coolify server the applications were registered on.
- `__BUILD__`: for each built application, two lines indented by exactly 10 spaces:

  ```text
            docker build -t "<image>:$TAG" -f '<dockerfile path>' --label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY" .
            docker push "<image>:$TAG"
  ```

- `__APPLICATIONS__`: the Coolify application UUIDs, space-separated, same order.

Allowed characters (these values are written into the workflow, so reject anything else):

- runner label: `[A-Za-z0-9._-]+`
- Dockerfile path: relative, no `..`, `[A-Za-z0-9._/-]+`
- UUIDs: `[A-Za-z0-9]+`
- tags: `[A-Za-z0-9][A-Za-z0-9._-]{0,127}`

The workflow file path stays `.github/workflows/re-deploy-release.yml` (Coolify) and `.github/workflows/deploy.yml`
(Workers), and the auto deploy variable stays `RE_DEPLOY_AUTO`, so repositories set up earlier by re-deploy keep
working unchanged.
