# Cloudflare

Use the `cf` CLI, or the Cloudflare MCP (`search` the API spec, then `execute`) when `cf` lacks a command.
Use Wrangler only inside a project that has a Wrangler configuration file.

## Zones

- `GET /zones` lists every zone the token can read: id, name, status (`active`, or `pending` until nameservers are
  set), account, and the token's permissions. Paged by `result_info`. An unknown zone id answers 403.
- Ask the user which zone a record goes in. All zones observed for one token were in one account.

## DNS record for a Coolify application

- `POST /zones/<zone id>/dns_records` with `{type: "A", name: "<subdomain>", content: "<Coolify server public IP>", ttl: 60}`.
- Leave `proxied` off (DNS only) so Coolify's Let's Encrypt HTTP challenge reaches the server, unless the user says
  otherwise.
- Get the server IP from Coolify (`get_server`); for the server running Coolify itself the listed IP may be
  `host.docker.internal`, so ask the user for the public IP in that case.
- Not yet observed: whether a zone without DNS edit permission refuses the creation. Treat any refusal as a failed
  step and stop.

## Workers

- One API call lists every Worker of the account with created/modified times; a missing Worker reads as not found.
- Address: `https://<worker>.<account workers.dev subdomain>.workers.dev`, answering only when workers.dev is enabled
  for that Worker (disabled -> 404; the list does not say which).
- The Workers deploy token (`CLOUDFLARE_API_TOKEN` secret) needs Workers Scripts edit on the account. Ask the user
  to create it in the dashboard and set it with `gh secret set` themselves; never paste token values into chat. The
  secret names match the environment variables Wrangler reads, so repositories that already deploy with
  `wrangler-action` usually have them.
- A Worker does not exist until the first workflow run deploys it.
- `cloudflare/wrangler-action@v4` with `command: deploy` and a `wrangler.jsonc` (assets directory, custom domain
  route): observed on 2026-12-03 (repl.net, self-hosted Linux ARM64 runner in Docker). It installed Wrangler 4.164.0,
  uploaded the changed assets, and deployed the Worker and its triggers. Not yet observed: the flag form
  (`--name`/`--assets`/`--compatibility-date`) without a configuration file; check that first run's log and tell the
  user the result.
