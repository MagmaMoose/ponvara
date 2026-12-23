# Sync GitHub Advanced Security

<!-- sources: src/ponvara/sync_github.py, src/ponvara/github.py, src/ponvara/__main__.py,
     charts/ponvara/templates/cronjob-github.yaml, charts/ponvara/values.yaml -->

Turn on `ponvara sync-github` so GitHub's code scanning, Dependabot and secret scanning alerts
land in DefectDojo next to everything else. It's off by default. At the end you'll have a
second CronJob that runs every 6 hours and one DefectDojo product per repository, named
`owner/repo`.

## Before you start

- Ponvara installed with the Helm chart ([Quickstart](../getting-started/quickstart.md)).
- The GitHub features you want read turned on in each repository. A feature that's off is
  skipped, not reported as an error.
- A GitHub token that can read code scanning alerts, Dependabot alerts and secret scanning
  alerts on those repositories, and list the organization's repositories if you use `org`.
  Store it in OCI Vault under `ponvara-github-token` (or the key you set in
  `externalSecrets.githubTokenRef`). Or use the GitHub App instead of a token: set
  `githubApp.appId`, store its key under `ponvara-github-app-private-key`, and install it on
  every owner you sync, with read access to code scanning, Dependabot and secret scanning alerts
  (see [Sign in as the GitHub App](../reference/deployment.md#sign-in-as-the-github-app)).
- For GitHub Enterprise Server, your API address, for example
  `https://github.example.com/api/v3`.

## Steps

1. Pick the repositories. Either list them, or name an organization and Ponvara reads every
   repository in it that isn't archived. A list wins when you set both.

   ```yaml
   github:
     enabled: true
     org: my-org
     # or: repos: "my-org/my-service,my-org/my-library"
     # apiUrl: https://github.example.com/api/v3   # GitHub Enterprise Server only
   ```

2. Upgrade the release with that file (`github-values.yaml` here):

   ```bash
   helm upgrade ponvara charts/ponvara --namespace security --reuse-values \
     -f github-values.yaml
   ```

3. Start a run now:

   ```bash
   kubectl create job --from=cronjob/ponvara-github ponvara-github-first -n security
   kubectl logs -n security job/ponvara-github-first --follow
   ```

## Verify

```text
ponvara: syncing 2 repo(s) from GitHub Advanced Security
ponvara: [my-org/my-service] code-scanning imported into DefectDojo
ponvara: [my-org/my-service] dependabot imported into DefectDojo
ponvara: [my-org/my-service] secret-scanning imported into DefectDojo
ponvara: done: 3 imported, 0 skipped, 3 empty
```

`empty` counts feeds that were turned off, that the token couldn't read (GitHub answered `403`
or `404`), or, for code scanning, that had no analysis yet. In DefectDojo, product
`my-org/my-service` now has an engagement `GHAS` with up to three tests: `GHAS code scanning`,
`GHAS Dependabot` and `GHAS secret scanning`.

## What each feed reads

| Feed | GitHub call | Becomes |
| --- | --- | --- |
| code scanning | the default branch's analyses (`GET .../code-scanning/analyses?ref=refs/heads/<default>&sort=created&direction=desc`), the newest one per tool and category, each as `application/sarif+json` | one `SARIF` import, their runs merged into one log |
| Dependabot | open alerts (`state=open`) | a Generic Findings Import: advisory summary as title, CVE, package, vulnerable range, manifest path, `Upgrade to <version> or later.` as mitigation, GHSA id as the unique id |
| secret scanning | open alerts (`state=open`) | a Generic Findings Import: `Exposed secret: <type>`, always severity `High` |

!!! note "Default branch only"
    The code-scanning feed reads the default branch's analyses only. A pull request's analysis
    covers only what that pull request changed, so importing it would replace the default
    branch's findings and close them. Each tool and category (CodeQL per language, Chargate's
    SARIF upload) keeps its own newest analysis, so one never hides another. If one of those
    analyses can't be read, the feed imports nothing that run rather than close that category's
    findings. A category that stopped uploading keeps its last analysis, as GitHub's own alert
    list does.

## Undo

```bash
helm upgrade ponvara charts/ponvara --namespace security --reuse-values \
  --set github.enabled=false
```

Findings already in DefectDojo stay there.

## If something goes wrong

| Log line | Cause | Fix |
| --- | --- | --- |
| `GITHUB_TOKEN (or GITHUB_APP_ID) is empty; aborting` | the token didn't reach the pod | provision the OCI Vault key; check `kubectl get externalsecret -n security` |
| `GITHUB_APP_PRIVATE_KEY cannot sign a JWT; aborting: <error>` | the App's key is malformed | store the full PEM key; literal `\n` escapes are fine |
| `failed to resolve the GitHub repo list; aborting: the GitHub App is not installed on <org>` | `github.org` names an owner without the App | install the App there |
| `set GITHUB_REPOS (owner/repo,...) or GITHUB_ORG; aborting` | neither `github.repos` nor `github.org` is set | set one |
| `failed to resolve the GitHub repo list; aborting: ...` | the organization couldn't be listed | check `github.org`, `github.apiUrl` and the token's access |
| `[<repo>] not an owner/repo; skipping` | an entry in `github.repos` without a `/` | write it as `owner/repo` |
| `[<repo>] <feed> failed; skipping: ...` | GitHub or DefectDojo returned an error other than `403`/`404`, or the App isn't installed on that owner | read the error; the other feeds still ran |

More in [Troubleshooting](../operations/troubleshooting.md). The settings are in
[Configuration](../reference/configuration.md#github-advanced-security-sync).
