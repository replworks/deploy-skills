# deploy-skills

[![ci](https://github.com/replworks/deploy-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/replworks/deploy-skills/actions/workflows/ci.yml)
[![release](https://github.com/replworks/deploy-skills/actions/workflows/release.yml/badge.svg)](https://github.com/replworks/deploy-skills/actions/workflows/release.yml)
[![GitHub release](https://img.shields.io/github/v/release/replworks/deploy-skills)](https://github.com/replworks/deploy-skills/releases/latest)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757)](https://code.claude.com/docs/en/plugins)

Claude Code plugin `deploy`: sets up and deploys already-implemented GitHub repositories to Coolify (images built by
GitHub Actions and pushed to GHCR) or to Cloudflare Workers (Astro). Coolify itself provides projects, deployment
history, and teams; this plugin standardizes the setup around them.

## Skills

| Skill            | Does                                                                                   |
| ---------------- | -------------------------------------------------------------------------------------- |
| `deploy:setup`   | Registers Coolify applications or prepares a Worker, commits the deploy workflow, sets secrets and auto deploy. Never deploys. |
| `deploy:release` | Dispatches deployments for a tag or branch, deploys external images, rolls back, toggles auto deploy, shows history. |
| `deploy:infra`   | Database servers, cache stores, application databases, server registration, DNS records. |

Templates: Laravel, Django (web + optional worker from one image), Next.js, Node, Astro (Coolify), Worker (no HTTP), Custom, Astro (Cloudflare Workers).

## Requirements

- Environment (for the bundled Coolify MCP server), e.g. in `~/.claude/settings.json` `env`:
  - `COOLIFY_BASE_URL` - instance root, no `/mcp`
  - `COOLIFY_ACCESS_TOKEN` - Coolify API token (Keys & Tokens -> API Tokens)
- `gh` CLI signed in (classic token with `repo` and `workflow` scopes was the observed setup).
- `cf` CLI or the Cloudflare plugin for DNS and Workers.

## Install

```bash
claude plugin marketplace add replworks/deploy-skills
```

```bash
claude plugin install deploy@deploy-skills
```

Update to the latest release:

```bash
claude plugin marketplace update deploy-skills
```

This plugin bundles the Coolify MCP server; disable a separate `coolify` plugin to avoid two connections.

## Releasing

Users install `main`; Claude Code picks up a change when the plugin's version changes. Merge to `main` only what is
ready to ship. The release tag sets the version; do not edit `version` in `.claude-plugin/plugin.json` by hand.

1. Merge the changes to `main`.
2. Publish a GitHub release tagged `v<major>.<minor>.<patch>` (e.g. `v0.2.1`), newer than the current version.
3. The `release` workflow checks the tag, adds the release notes to `CHANGELOG.md`, then writes the version into
   `plugin.json` on `main`. An invalid or older tag fails the run and changes nothing.

The `ci` workflow validates the manifests and the deploy workflow templates on every PR.

## What a set-up repository gets

| Target  | Workflow                        | Secrets                                            | Variable      |
| ------- | ------------------------------- | -------------------------------------------------- | ------------- |
| Coolify | `.github/workflows/release.yml` | `COOLIFY_URL`, `COOLIFY_TOKEN`                     | `AUTO_DEPLOY` |
| Workers | `.github/workflows/deploy.yml`  | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`    | `AUTO_DEPLOY` |
