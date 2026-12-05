# GitHub

Use the `gh` CLI (authenticated as the user). Observed with a personal access token (classic) with `repo` and
`workflow` scopes.

## Repository

- Read: `gh repo view <owner/repo> --json name,defaultBranchRef,visibility,isArchived`.
- Files on the default branch: `gh api repos/<repo>/contents/<path> -H "Accept: application/vnd.github.raw"`.
- Check for `Dockerfile` (or the paths the user names) before choosing a Coolify template.
- Transient 502s happen; retry once.

## Committing the workflow

Follow the repository's own process (its `AGENTS.md` / `CLAUDE.md`: branch, PR, review, commit identities) when it
has one. Otherwise commit through a normal clone or `gh api -X PUT repos/<repo>/contents/<path>` (include the current
file `sha` when replacing), and ask before pushing to the default branch if the repository protects it; open a PR
instead when required. Commit message: `ci: add the release workflow` (Coolify) or `ci: add the deploy workflow`
(Workers); `ci: replace ...` when adopting an existing one.

## Secrets

Set each secret from an environment variable or stdin so the value never appears in chat or command history:

```bash
gh secret set COOLIFY_URL --repo <repo> --body "$COOLIFY_BASE_URL"
printenv COOLIFY_DEPLOY_TOKEN | gh secret set COOLIFY_TOKEN --repo <repo>
```

- Coolify target: `COOLIFY_URL`, `COOLIFY_TOKEN` (a Coolify API token that may write applications, register
  server registries, and deploy). Ask the user which token to use; a dedicated deploy token is preferable to their
  personal one. If the value is not in the environment, ask the user to run the `gh secret set` command themselves.
- Workers target: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`. The Worker name is not a secret: it is in the
  Wrangler configuration file or in the workflow's deploy command.
- Not yet observed: Actions secrets set with `gh secret set` under a classic token. Treat a failure as a real error,
  not a retry.

## Auto deploy variable

`AUTO_DEPLOY` (repository Actions variable). `true` -> publishing a release runs the deploy; anything else -> the
release's run is listed with conclusion `skipped`. Off unless the user turns it on.

```bash
gh variable set AUTO_DEPLOY --repo <repo> --body false
gh variable get AUTO_DEPLOY --repo <repo>
```

## Creating a release

```bash
gh release list --repo <repo> --limit 5
gh api repos/<repo>/releases/generate-notes -f tag_name=<tag> -f target_commitish=<default branch> \
  -f previous_tag_name=<previous tag> --jq .body
gh release create <tag> --repo <repo> --target <default branch> --title <tag> --generate-notes \
  --notes-start-tag <previous tag>
```

- `generate-notes` creates nothing; it returns the body the GitHub UI's "Generate release notes" button writes.
- `--notes-start-tag` makes the created body use the same previous tag as the preview.
- `gh release create` creates a missing tag at `--target`'s latest commit, and publishes the release unless
  `--draft` is given. Published releases trigger `release: published` workflows (deploy, CHANGELOG).

## Dispatching and watching

```bash
gh workflow run <workflow file> --repo <repo> --ref <tag-or-default-branch>
gh run list --repo <repo> --workflow <workflow file> --limit 5 --json databaseId,event,headBranch,status,conclusion,url
gh run watch <run id> --repo <repo> --exit-status
```

- A ref whose commit lacks the workflow's `workflow_dispatch` trigger, or a ref that does not exist, answers 422.
- Runs are listed with event, ref, commit, status, conclusion, start time, and URL.

## Not yet observed (say so if it comes up)

- `gh release create --generate-notes` run by this skill. Observed only: the `generate-notes` API (with
  `previous_tag_name`) returned the same body as the GitHub UI in one repository. Not yet observed: the created
  release's body matching that preview, and a CHANGELOG workflow on `release: published` running for it.

- The Coolify deploy workflow on Linux self-hosted runners, and either workflow on GitHub-hosted runners. (The
  Workers workflow ran on a self-hosted Linux ARM64 runner; see cloudflare.md.)
- Tokens limited to selected repositories, organization-owned tokens, organizations enforcing SAML SSO.
- The runner must reach the Coolify URL; nothing checks this before a deployment.
