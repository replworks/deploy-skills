# GitHub

Use the `gh` CLI (authenticated as the user). Observed with a personal access token (classic) with `repo` and
`workflow` scopes.

## Repository

- Read: `gh repo view <owner/repo> --json name,defaultBranchRef,visibility,isArchived`.
- Files on the default branch: `gh api repos/<repo>/contents/<path> -H "Accept: application/vnd.github.raw"`.
- Check for `Dockerfile` (or the paths the user names) before choosing a Coolify template.
- Transient 502s happen; retry once.

## Committing the workflow

Commit through a normal clone or `gh api -X PUT repos/<repo>/contents/<path>` (include the current file `sha` when
replacing). Commit message: `ci: add the re-deploy deploy workflow`. Ask before pushing to the default branch if the
repository protects it; open a PR instead when required.

## Secrets

Set each secret from an environment variable or stdin so the value never appears in chat or command history:

```bash
gh secret set COOLIFY_URL --repo <repo> --body "$COOLIFY_BASE_URL"
printenv COOLIFY_DEPLOY_TOKEN | gh secret set COOLIFY_TOKEN --repo <repo>
```

- Coolify target: `COOLIFY_URL`, `COOLIFY_TOKEN` (a Coolify API token that may write applications, register
  server registries, and deploy). Ask the user which token to use; a dedicated deploy token is preferable to their
  personal one. If the value is not in the environment, ask the user to run the `gh secret set` command themselves.
- Workers target: `CF_API_TOKEN`, `CF_ACCOUNT_ID`, `CF_WORKERS_PROJECT` (the Worker name).
- Not yet observed: Actions secrets set with a classic token (setting secrets via `gh` was used by re-deploy through
  the API; treat a failure as a real error, not a retry).

## Auto deploy variable

`RE_DEPLOY_AUTO` (repository Actions variable). `true` -> publishing a release runs the deploy; anything else -> the
release's run is listed with conclusion `skipped`. Off unless the user turns it on.

```bash
gh variable set RE_DEPLOY_AUTO --repo <repo> --body false
gh variable get RE_DEPLOY_AUTO --repo <repo>
```

## Dispatching and watching

```bash
gh workflow run <workflow file> --repo <repo> --ref <tag-or-default-branch>
gh run list --repo <repo> --workflow <workflow file> --limit 5 --json databaseId,event,headBranch,status,conclusion,url
gh run watch <run id> --repo <repo> --exit-status
```

- A ref whose commit lacks the workflow's `workflow_dispatch` trigger, or a ref that does not exist, answers 422.
- Runs are listed with event, ref, commit, status, conclusion, start time, and URL.

## Not yet observed (say so if it comes up)

- The deploy workflow on Linux self-hosted or GitHub-hosted runners.
- Tokens limited to selected repositories, organization-owned tokens, organizations enforcing SAML SSO.
- The runner must reach the Coolify URL; nothing checks this before a deployment.
