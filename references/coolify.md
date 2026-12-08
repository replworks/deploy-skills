# Coolify

Observed on Coolify 4.7.10. Prefer the bundled Coolify MCP tools (`mcp__plugin_deploy_coolify__*`); call
`coolify_help` once to see the tools the token may use and their parameters. Fall back to the REST API with
`curl -H "Authorization: Bearer $COOLIFY_ACCESS_TOKEN" "$COOLIFY_BASE_URL/api/v1/..."` only when no tool covers a call.
Never print the token.

## Limits and reads

- 200 requests per minute per Coolify user, shared by every client of that user's tokens; beyond that HTTP 429.
  Read lists once (one call lists every application with status, environment, server) instead of per-item reads.
- Server listing order changes over time; the server running Coolify itself is marked as the Coolify host. Ask the
  user which server when there is more than one usable one.
- A server is usable only when Coolify reports a Docker version and an empty validation log; the usable flag alone
  is not reliable.
- A server connected as a non-root user: each deployment runs `chown -h <user>:<user>` on
  `/data/coolify/applications/<uuid>`, so the server needs a group with the same name as that user. Observed on
  2026-12-07 on a Synology NAS, where users belong to `users`: the first deployment failed with
  `chown: invalid group: '<user>:<user>'` and passed after the group was created
  (`sudo /usr/syno/sbin/synogroup --add <user> <user>`; elsewhere `groupadd` + `usermod -aG`). Check it before the
  first deployment (`id <user>` over SSH) and let the user create the group.

## Projects and environments

- Create a project with a name and description. Projects are not tied to a server.
- A new project has one `production` environment. New deployments go to `production`; create it if missing (a name
  already used in that project is refused).

## Image applications (the only kind this plugin creates from a repository)

`POST /applications/dockerimage` (or the MCP `create_application` equivalent):

| Field                          | Value                                                     |
| ------------------------------ | --------------------------------------------------------- |
| `project_uuid`, `environment_uuid`, `environment_name` | target project / `production`     |
| `server_uuid`                  | chosen server                                             |
| `destination_uuid`             | required once the server has more than one destination    |
| `name`                         | application name                                          |
| `docker_registry_image_name`   | GHCR image (see templates.md) or external image           |
| `docker_registry_image_tag`    | `latest` for a built image not yet deployed; given tag for external images |
| `ports_exposes`                | port, as a string                                         |
| `health_check_enabled`         | `true` (Worker, Django `worker`: `false`)                 |
| `health_check_path`            | template's path                                           |
| `instant_deploy`               | `false` (creation never deploys)                          |
| `domains`                      | optional, `https://<fqdn>` (comma-separated for several)  |
| `autogenerate_domain`          | `false` for an application without a domain (Worker, Django `worker`) |

Then, per application, each as its own step:

1. Environment variables: `POST /applications/{uuid}/envs` with `{key, value, is_literal: true}` per variable.
2. Rolling update: `PATCH /applications/{uuid}` with `{rolling_update_drain_seconds: 5}`. Every template uses it
   except Worker and Django's `worker`, which turn it off (templates.md "Worker").
3. Template extras (Laravel): `PATCH /applications/{uuid}` with `{post_deployment_command: ...}`, then
   `POST /applications/{uuid}/storages` with `{type: "persistent", name, mount_path}`.

Storages (observed on 2026-12-07):

- A Coolify volume: `{type: "persistent", name, mount_path}`. It does not take a host path (`host_path: This field
  is not allowed`).
- A host directory: `{type: "file", is_directory: true, fs_path: <absolute path on the server>, mount_path}`. The
  directory's existing content is kept and visible in the container.

Environment variables are read when the container is created: after adding, changing, or removing one, `restart`
(MCP `control`) recreates the container with the new values; no new deployment is needed (observed on 2026-12-07).
Coolify also keeps a preview copy of each variable (`is_preview: true`); delete both when removing one.

Domains: an `https://` domain makes Coolify's Traefik proxy issue and renew a Let's Encrypt certificate (documented;
issuance needs the DNS record to point at the server and port 80/443 reachable). Without a domain Coolify generates an
`sslip.io` address.

## Rolling updates

Documented (https://coolify.io/docs/applications/deployments/rolling-updates), not yet observed end to end:

- Supported for Dockerfile and Docker Image applications, not Docker Compose.
- Coolify starts the new container, waits for its health check (Coolify's, or the image's `HEALTHCHECK` when
  Coolify's is off), waits the drain time (default 5 s, 0-300), then stops the old one with a stop grace period
  (default 30 s, 1-3600). Without any health check a started container counts as ready.
- These turn it off (old container stopped first): a port published on the host, container naming "Consistent name",
  a custom container name, `--ip`/`--ip6`, preview deployments. Check each before promising no downtime.
- Coolify says rolling updates do not guarantee zero downtime; shutdown handling and old/new compatibility are the
  application's job (see templates.md for Laravel).
- If an API field for the stop grace period or container naming is not found (`coolify_help`, `get_application`),
  ask the user to set it in the application's Advanced > Operations.

## Changing the port of a running application

Observed on 2026-12-06 (Coolify 4.7.10), during an outage:

- `PATCH /applications/{uuid}` with a new `ports_exposes` / `health_check_port` does not regenerate the stored
  `custom_labels`. `traefik.http.services.*.loadbalancer.server.port` keeps the old port, and the next deployment
  answers 502. Fix: base64-decode `custom_labels` (`get_application`), change every old port, `PATCH` them back
  base64-encoded, then redeploy. Check the labels after any port change, before deploying.
- When the proxy labels change, Coolify removes the old container "without waiting" instead of a rolling update. If
  the old image ignores its stop signal (e.g. a `php:*-apache` base inherits `STOPSIGNAL SIGWINCH`, which supervisord
  as PID 1 ignores), the old container stays up for the whole stop grace period, and the site answered 503 meanwhile
  (the cause of the 503 is inferred, not proven). Before a port change, read the old image's stop signal
  (`docker inspect --format '{{.Config.StopSignal}}'`) and plan a short outage window: a temporarily short grace
  period, or the user stopping the old container by hand.

## Deploying

- `POST /deploy?uuid=<app>&force=false` (`GET` answers 405). Returns `deployments[0].deployment_uuid`.
- `GET /deployments/<deployment uuid>` -> `status`: `queued`, `in_progress`, `finished`, `failed`, `cancelled-by-user`.
- `GET /deployments/applications/{uuid}` lists an application's deployments with total count, each with status, start
  and finish times, image tag, and full log inline; page with `take`/`skip`. Prefer the MCP `list_deployments` /
  `get_deployment(include_log_summary=true)` which never return full logs.
- To change a deployed version: `PATCH /applications/{uuid}` `{docker_registry_image_tag: <tag>, git_commit_sha: <tag>}`
  then deploy.
- `git_commit_sha` (default `HEAD`) is copied into each new deployment as its commit, shown in the Deployments list's
  "Commit" column. For an image application Coolify's rollback deploys that commit as the image tag, so it must equal
  the image tag (source, v4.7.10: `queue_application_deployment`, `ApplicationDeploymentJob::resolveDockerImageTag`;
  allowed characters `^[a-zA-Z0-9][a-zA-Z0-9._\-/]*$`). Not yet observed in a deployment.

## Private GHCR images

- `POST /servers/{uuid}/registries {registry: "ghcr.io", username, password}` runs `docker login` on the server.
- The deploy workflow logs the server in with the job's `GITHUB_TOKEN`; that login stops working when the job ends.
  So **every deployment that changes a built image's tag must run inside the deploy workflow**, not from here.
  Redeploying a tag already present on the server works without a login (Coolify uses the local image).
- A deployment whose image cannot be pulled fails and the running container stays.

## Databases and cache stores

- Types: PostgreSQL, MySQL, MariaDB, MongoDB, ClickHouse, Redis / Valkey, KeyDB. Do not offer Dragonfly (needs
  256 MiB per CPU and Coolify sets no thread count; it fails to start on small servers).
- MySQL: pass `image: "mysql:8.4"`. Coolify 4.7.10's default is MySQL 9, which rejects `md5()` in generated columns
  (Laravel Pulse migration fails).
- Internal host = the database UUID on its destination's Docker network; not public by default.
- Passwords and URLs are returned only to tokens with `read:sensitive` or `root`. Redis / Valkey: the password is
  only inside `internal_db_url` (`redis://default:<password>@<uuid>:6379/0`).
- Destinations (Docker networks) isolate: the application must be on the same destination as its database, or the
  host does not resolve.
- An application database + user inside a Coolify MySQL server is created over SSH on the server:
  `docker exec <db-uuid> mysql -uroot -p... -e "CREATE DATABASE ...; CREATE USER ...; GRANT ..."`. Ask the user to
  run it or for SSH access; generate the password, put it into the application's env, never echo it in chat.
- Laravel env names: `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`; cache: `REDIS_HOST`,
  `REDIS_PORT`, `REDIS_PASSWORD`.
