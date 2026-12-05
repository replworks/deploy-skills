# deploy-skills

Claude Code plugin `deploy`: sets up and deploys already-implemented GitHub repositories to Coolify (images built by
GitHub Actions and pushed to GHCR) or to Cloudflare Workers (Astro). It replaces the re-deploy web service; Coolify
itself provides projects, deployment history, and teams.

## Skills

| Skill            | Does                                                                                   |
| ---------------- | -------------------------------------------------------------------------------------- |
| `deploy:setup`   | Registers Coolify applications or prepares a Worker, commits the deploy workflow, sets secrets and auto deploy. Never deploys. |
| `deploy:release` | Dispatches deployments for a tag or branch, deploys external images, rolls back, toggles auto deploy, shows history. |
| `deploy:infra`   | Database servers, cache stores, application databases, server registration, DNS records. |

Templates: Laravel, Next.js, Node, Astro (Coolify), Custom, Astro (Cloudflare Workers).

## Requirements

- Environment (for the bundled Coolify MCP server), e.g. in `~/.claude/settings.json` `env`:
  - `COOLIFY_BASE_URL` - instance root, no `/mcp`
  - `COOLIFY_ACCESS_TOKEN` - Coolify API token (Keys & Tokens -> API Tokens)
- `gh` CLI signed in (classic token with `repo` and `workflow` scopes was the observed setup).
- `cf` CLI or the Cloudflare plugin for DNS and Workers.

## Install

```bash
claude plugin marketplace add /Users/cable8mm/Herd/deploy-skills
claude plugin install deploy@deploy-skills
```

This plugin bundles the Coolify MCP server; disable a separate `coolify` plugin to avoid two connections.

## Compatibility with re-deploy

Workflow paths (`.github/workflows/re-deploy-release.yml`, `.github/workflows/deploy.yml`), secret names, and the
`RE_DEPLOY_AUTO` variable are unchanged, so repositories set up by re-deploy work as they are.
