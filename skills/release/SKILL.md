---
name: release
description: Release and deploy an application or Worker that was set up with the setup skill - create and publish a GitHub release with generated notes, dispatch its deploy workflow for a release tag or the default branch, deploy an external-image Coolify application, roll back to an earlier tag, toggle auto deploy, and show deployment history. Use when the user asks to make, create, cut, or publish a release, or to deploy, redeploy, roll back, or check a deployment.
---

# Deploy and track releases

Every deployment is its own action, started here or by a published GitHub release while auto deploy is on. One
application or Worker is deployed any number of times.

References: [coolify.md](../../references/coolify.md), [github.md](../../references/github.md),
[cloudflare.md](../../references/cloudflare.md).

## Identify the target

- From a repository: look for `.github/workflows/release.yml` (Coolify) or `.github/workflows/deploy.yml`
  (Workers). The Coolify workflow lists its application UUIDs in the `for application in ...` line.
- From a Coolify application or project name: find it with `search_resources`, then read its image
  (`ghcr.io/<owner>/<repo>[-<slug>]` means built from that repository). Several applications can run one
  image (Django `web` and `worker`); the workflow deploys all of them, so deploy the repository, not one application.

## Create and publish a release

Only when the user asks for a release. Never pick the tag yourself.

1. Read the previous release and the default branch: `gh release list --repo <repo> --limit 5` and
   `gh repo view <repo> --json defaultBranchRef`. Suggest the next tag from the previous one (e.g. `v1.11.8` ->
   `v1.11.9`, `v1.12.0`, or `v2.0.0`) and ask the user for the tag.
2. Preview the body without creating anything (same API as the "Generate release notes" button):
   `gh api repos/<repo>/releases/generate-notes -f tag_name=<tag> -f target_commitish=<default branch>
   -f previous_tag_name=<previous tag> --jq .body`.
3. Show: repository, tag, target (default branch), title (= the tag), previous tag, and the body. Read
   `AUTO_DEPLOY` (see Auto deploy) and say what publishing will do: with `true`, it starts the deploy workflow at once;
   otherwise the release's run is `skipped` and deploying is a separate dispatch (next section). Get one yes.
4. `gh release create <tag> --repo <repo> --target <default branch> --title <tag> --generate-notes
   --notes-start-tag <previous tag>`. A tag that does not exist yet is created at the target's latest commit; an
   existing tag is used as it is and `--target` is ignored.
5. Report the release URL. With `AUTO_DEPLOY=true`, find the release's run (`gh run list ... --event release`) and
   watch and report it as in step 3-4 of the next section. With anything else, offer the dispatch at the new tag.

The release is published, so workflows on `release: published` run as for a release made in the GitHub UI (e.g. an
`update-changelog` workflow that writes the body into CHANGELOG.md). Do not pass `--draft` or `--prerelease`
unless asked: the deploy workflow templates do not filter prereleases, so a published prerelease deploys too while
auto deploy is on.

## Deploy a built application or a Worker

1. Choose the ref: a release tag (`gh release list`) or the default branch's latest commit. The version becomes the
   tag, or `sha-<first 12 chars>` for a branch.
2. Show: repository, workflow, ref, applications it will deploy. Get a yes.
3. `gh workflow run <workflow> --repo <repo> --ref <ref>`; find the new run and `gh run watch <id> --exit-status`
   in the background.
4. Report the run URL and result. For Coolify, also read each application's latest deployment
   (`list_deployments`, `get_deployment(include_log_summary=true)`) and report status and image tag.

Never change a built application's tag directly in Coolify to a tag that is not already on the server: the GHCR
login only exists inside the workflow job (see coolify.md). Rolling back = dispatching the workflow at the older tag.

A dispatch runs the workflow file as it is at that ref. Before dispatching an older tag, read the workflow at that
tag (`gh api repos/<repo>/contents/<workflow path>?ref=<tag> -H "Accept: application/vnd.github.raw"`):

- No `workflow_dispatch` trigger, or no workflow file: the dispatch answers 422. Tell the user; that tag cannot be
  redeployed this way.
- Required `workflow_dispatch` inputs (e.g. an older hand-written workflow with a `tag` input): pass them with
  `-f <name>=<value>`, show them in the step-2 summary, and say the run uses the old workflow, not the template.

## Deploy an external-image application

Change the tag only if asked (`PATCH` `docker_registry_image_tag` and `git_commit_sha`, both set to the tag; see
coolify.md), then deploy (`deploy` tool or
`POST /deploy?uuid=...&force=false`) and poll the deployment until `finished`, `failed`, or `cancelled-by-user`.

## Auto deploy

Read: `gh variable get AUTO_DEPLOY --repo <repo>`. Change only on request: `gh variable set ... --body true|false`.
Say what it means: with `true`, publishing a release deploys it; otherwise the release's run shows as `skipped`.

## History

- Workflow runs: `gh run list --workflow <workflow> --repo <repo>` (event, ref, conclusion, URL).
- Coolify: `list_deployments` for the application (status, times, image tag). Do not dump full logs; summarize
  failures from `get_deployment(include_log_summary=true)`.
- A failed Coolify deployment leaves the previous container running; say so when reporting a failure.
