---
name: setup
description: Set up deployment for an already-implemented GitHub repository - Coolify image applications built by a GitHub Actions workflow and pushed to GHCR (Laravel, Django, Next.js, Node, Astro, Worker, Custom), or an Astro site on Cloudflare Workers. Use when the user wants to deploy a new project, register a repository in Coolify, or add a deploy workflow. Creates and prepares; never deploys.
---

# Set up deployment for a repository

Creation and deployment are separate. This skill creates platform resources and prepares the repository. It deploys
nothing and publishes no release. The first deployment is the `release` skill.

## Principles

- **Show each platform step as it is.** Every write to Coolify, GitHub, or Cloudflare is its own step, named after
  what it creates, shown to the user before it runs. Never create a resource as a side effect of another, and never
  merge or hide steps for convenience.
- Before the first write, show the full plan (every resource with its values) and get one explicit yes. Then run
  the steps in order, reporting each result.
- On a failed step, stop. Report the step, the error, and what was already created. Roll nothing back unless the
  user asks.
- Never print tokens or passwords. Secrets go from environment variables or stdin straight into `gh secret set`.
- Unverified platform behavior (marked "Not yet observed" in the references) is told to the user before relying on it.

## References (read the ones the chosen target needs)

- [templates.md](../../references/templates.md) - template defaults, image names, filling the workflow
- [coolify.md](../../references/coolify.md) - Coolify API fields, limits, GHCR, databases
- [github.md](../../references/github.md) - repository, secrets, `AUTO_DEPLOY`, dispatch
- [cloudflare.md](../../references/cloudflare.md) - zones, DNS records, Workers
- Workflows: [coolify-release.yml](../../templates/coolify-release.yml), [cloudflare-workers.yml](../../templates/cloudflare-workers.yml)

## 1. Gather (read only)

1. Repository `owner/repo`. Read it with `gh`: default branch, visibility, Dockerfile(s) with their `WORKDIR`,
   `EXPOSE`, `ARG`, entrypoint and start command, `package.json` / `composer.json`. Suggest a template from what you
   find; the user decides.
2. Target and template (see templates.md). Confirm ports, health paths, storage paths, and whether the image already
   migrates on start against the Dockerfile.
3. The repository's own rules: read `AGENTS.md`, `CLAUDE.md`, and any docs they point to for deployment, CI, or
   workflow requirements (e.g. "CI must run before a release build", a required workflow name, a database version).
   Follow them; where they conflict with this skill, show the conflict and let the user decide. Change the
   repository through its own process (branch, PR, review) and update its docs in the same change.
4. Existing deployments: look for `.github/workflows/release.yml`, `.github/workflows/deploy.yml`, or other
   workflows that build images, call Coolify, or run Wrangler; Coolify applications already using the repository's
   image or domain (`search_resources`); a Wrangler configuration file; and secrets or variables already set
   (`gh secret list`, `gh variable list`). If any exist, follow "Existing deployments" below instead of creating new
   resources.
5. Coolify target:
   - Coolify project: an existing one (list projects) or a new one (name, defaults to the repository name).
   - Server (ask when more than one usable server) and destination (Docker network; must match any database the
     app uses).
   - Per application: name, domain (optional), port, health path, environment variables. Custom: per application,
     repository build (repo + Dockerfile path) or external image (image + tag). Django: `web`, and whether a
     `worker` application runs the same image (and its command).
   - Runner labels for the workflow (ask; see templates.md for what is verified).
   - Options, each opt-in: Cloudflare DNS record (zone + subdomain), database (new Coolify database server, existing
     one, or prepared external host), cache store.
   - Which Coolify token goes into the `COOLIFY_TOKEN` secret.
6. Workers target: runner labels, Cloudflare account id, and whether the repository has a Wrangler configuration
   file (`wrangler.json`, `wrangler.jsonc`, `wrangler.toml`). With one, the Worker's name, assets, compatibility date,
   and routes come from that file; without one, ask for the Worker name. The user creates the
   `CLOUDFLARE_API_TOKEN`.
7. Auto deploy on or off. Default off for a new deployment; for an existing one, default to what it does now (a
   workflow that deploys every published release means on).

## 2. Plan

Show a table of every step below that applies, with exact values (names, ports, domains, image names, secret names
without values). Ask once: proceed?

## 3. Execute - Coolify target

Each numbered item is one step. Skip the ones that do not apply.

1. **Create Coolify project** (only if new). Ensure `production` exists.
2. **Create database server / cache store** in Coolify (only if chosen; MySQL with `image: mysql:8.4`).
3. **Create application database and user** (only if chosen; see coolify.md). Keep the generated credentials for
   the env step without echoing them.
4. **Create Cloudflare DNS record** `<subdomain>.<zone>` A -> server public IP (only if chosen).
5. **Register Coolify application** `<name>` per application, as an image application, `instant_deploy: false`.
   Built images use tag `latest` until the first deployment.
6. **Set environment variables** per application (including DB / Redis values from steps 2-3).
7. **Enable rolling update** per application, except Worker and Django's `worker` (they turn it off; see
   templates.md "Worker").
8. **Set template extras** per templates.md (Worker: health check off, container naming "Consistent name",
   stop grace period, storage volume or host directory; Laravel: health check `/up` on 8080, `storage` volume at
   `/app/storage/app`, runtime settings that must not use files (see templates.md "Storage"), stop grace period
   above the largest `stopwaitsecs`; Django: `web` health check `/up` on 8000 (a path that answers 200 over plain
   HTTP to `localhost`, exempt from the SSL redirect), stop grace period above gunicorn's `--graceful-timeout`,
   runtime settings behind the proxy (see templates.md "Django"); Django `worker`: `APP_PROCESS=worker` and the
   Worker settings; check the rolling update prerequisites in coolify.md). Changes to the project's Dockerfile,
   entrypoint, settings, or supervisord config from the template's checklist go into the same PR as the workflow.
9. **Commit deploy workflow** `.github/workflows/release.yml` per repository with built applications,
   filled per templates.md: one build pair per built image, every application running it in `__APPLICATIONS__`.
   Show the filled `__BUILD__` / `__APPLICATIONS__` / `__RUNS_ON__` before committing.
10. **Set GitHub secrets** `COOLIFY_URL`, `COOLIFY_TOKEN` on each such repository.
11. **Set `AUTO_DEPLOY`** to `true` or `false`.

External-image applications get no workflow; offer to deploy them with the `release` skill.

## 3. Execute - Cloudflare Workers target

1. **Commit deploy workflow** `.github/workflows/deploy.yml` from cloudflare-workers.yml with `__RUNS_ON__` and
   `__DEPLOY_COMMAND__` filled per templates.md. Show the filled values before committing.
2. **Set GitHub secrets** `CLOUDFLARE_API_TOKEN` (user runs it), `CLOUDFLARE_ACCOUNT_ID`.
3. **Set `AUTO_DEPLOY`**.

## Existing deployments

When the repository is already set up for deployment (by hand or by an earlier tool), adopt what exists instead of
creating duplicates. The plan shows, per item, "keep", "change (from -> to)", or "remove".

- **Coolify application:** reuse it; never register a second application for the same image or domain. Read its
  settings, deployment history, storages, and env keys, and compare with the template: image name, port, health
  check (enabled, path), rolling update, post-deployment command, storages (mount paths), application name. Each difference is its
  own "change" step. Report its current status (never deployed, running, failing) before changing anything.
  A port change also needs the stored proxy labels changed and may cause an outage on the next deployment; see
  "Changing the port of a running application" in coolify.md and show both in the plan.
- **Workflow:** replace the existing deploy workflow (`.github/workflows/release.yml` for Coolify,
  `.github/workflows/deploy.yml` for Workers) with the filled template, keeping what the repository's rules require
  (e.g. the CI job, build arguments). Show the diff of the old and new workflow; name every behavior the old one had
  that the new one drops (e.g. a required `tag` input on manual runs, a release that always deploys). Any other
  workflow that also builds or deploys on a release must be removed or changed in the same PR, or one release deploys
  twice.
- **Worker (Workers target):** keep the existing Worker and its Wrangler configuration file; the new workflow deploys
  with `command: deploy` so that file stays the only source of the Worker's settings. Read the Worker's recent deploy
  runs and report their result before changing anything.
- **Secrets and variables:** set the target's secrets and `AUTO_DEPLOY` (see "Auto deploy" in step 1: an existing
  deployment keeps its current behavior). Reuse a secret that already has the right name instead of asking for its
  value again. Remove secrets the old workflow used only after the new workflow is merged, as their own step.
- **Older tags:** a manual run executes the workflow file at the ref it runs on. Tags made before the new workflow
  still carry the old one; tell the user how they are redeployed (see the release skill).
- **Environment variables:** list missing keys the image needs (read its `ENV`, `.env.example`, and the project's
  docs). Values the repository's rules reserve for the human (secrets, credentials) are set by the user; give the key
  list, not values.

## 4. Report

List what was created with identifiers (project / application UUIDs, domains, record, workflow path, secrets set,
auto deploy state) and the next action: "deploy with the `release` skill (manual dispatch of a tag or the default
branch), or publish a GitHub release if auto deploy is on."
