---
name: infra
description: Manage shared Coolify infrastructure used by deployments - create database servers and cache/session stores, create an application database and user, register an existing Linux server in Coolify, and register Cloudflare DNS records. Use when the user asks to add a database, Redis/Valkey, a server, or DNS outside a repository setup.
---

# Shared infrastructure

Same principles as the `setup` skill: one named step per platform write, a shown plan and an explicit yes before
writing, stop on failure, never print secrets.

References: [coolify.md](../../references/coolify.md), [cloudflare.md](../../references/cloudflare.md).

## Database server or cache store in Coolify

Ask: type, name, Coolify project (e.g. a shared-infra project), server, destination (network). Create it; MySQL with
`image: mysql:8.4`. Report its UUID (= internal host on that network) and port. Credentials are readable only with a
`read:sensitive` token; tell the user where to find them instead of printing them.

## Application database and user

On a Coolify MySQL server: over SSH on the server, `docker exec <db-uuid> mysql ...` creating the database, the user,
and grants for that database only. If you have no SSH access, give the user the exact command to run with a
placeholder for the root password. Hand the resulting values to the application's env (`DB_*`), not to chat.

## Register an existing server

Three steps, each its own: store the private key, create the server (host, SSH port, SSH user, key), request
validation with prerequisite and Docker installation. Validation runs in the background (seconds to minutes); read
the server back until it reports a Docker version and an empty validation log. Do not trust the usable flag alone.
This plugin never creates or destroys hosts.

## DNS record

A record in a zone the user picks, pointing at the Coolify server's public IP, TTL 60, not proxied (see
cloudflare.md). Check for an existing record with the same name first and ask before replacing it.
