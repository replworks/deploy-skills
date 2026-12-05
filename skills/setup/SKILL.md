---
name: setup
description: Set up deployment for an already-implemented GitHub repository - Coolify image applications built by a GitHub Actions workflow and pushed to GHCR (Laravel, Next.js, Node, Astro, Custom), or an Astro site on Cloudflare Workers. Use when the user wants to deploy a new project, register a repository in Coolify, or add a deploy workflow. Creates and prepares; never deploys.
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
- [github.md](../../references/github.md) - repository, secrets, `RE_DEPLOY_AUTO`, dispatch
- [cloudflare.md](../../references/cloudflare.md) - zones, DNS records, Workers
- Workflows: [coolify-release.yml](../../templates/coolify-release.yml), [cloudflare-workers.yml](../../templates/cloudflare-workers.yml)

## 1. Gather (read only)

1. Repository `owner/repo`. Read it with `gh`: default branch, Dockerfile(s), `package.json` / `composer.json`.
   Suggest a template from what you find; the user decides.
2. Target and template (see templates.md). Confirm ports and health paths against the Dockerfile.
3. Coolify target:
   - Coolify project: an existing one (list projects) or a new one (name, defaults to the repository name).
   - Server (ask when more than one usable server) and destination (Docker network; must match any database the
     app uses).
   - Per application: name, domain (optional), port, health path, environment variables. Custom: per application,
     repository build (repo + Dockerfile path) or external image (image + tag).
   - Runner labels for the workflow (ask; see templates.md for what is verified).
   - Options, each opt-in: Cloudflare DNS record (zone + subdomain), database (new Coolify database server, existing
     one, or prepared external host), cache store.
   - Which Coolify token goes into the `COOLIFY_TOKEN` secret.
4. Workers target: Worker name, runner labels, Cloudflare account id; the user creates the `CF_API_TOKEN`.
5. Auto deploy on or off (default off).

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
7. **Enable rolling update** per application.
8. **Set template extras** (Laravel: post-deployment command, then `storage` volume).
9. **Commit deploy workflow** `.github/workflows/re-deploy-release.yml` per repository with built applications,
   filled per templates.md. Show the filled `__BUILD__` / `__APPLICATIONS__` / `__RUNS_ON__` before committing.
10. **Set GitHub secrets** `COOLIFY_URL`, `COOLIFY_TOKEN` on each such repository.
11. **Set `RE_DEPLOY_AUTO`** to `true` or `false`.

External-image applications get no workflow; offer to deploy them with the `release` skill.

## 3. Execute - Cloudflare Workers target

1. **Commit deploy workflow** `.github/workflows/deploy.yml` from cloudflare-workers.yml with `__RUNS_ON__` filled.
2. **Set GitHub secrets** `CF_API_TOKEN` (user runs it), `CF_ACCOUNT_ID`, `CF_WORKERS_PROJECT`.
3. **Set `RE_DEPLOY_AUTO`**.

## 4. Report

List what was created with identifiers (project / application UUIDs, domains, record, workflow path, secrets set,
auto deploy state) and the next action: "deploy with the `release` skill (manual dispatch of a tag or the default
branch), or publish a GitHub release if auto deploy is on."
