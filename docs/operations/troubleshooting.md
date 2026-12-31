# Troubleshooting

<!-- sources: src/ponvara/__main__.py, src/ponvara/sync.py, src/ponvara/sync_github.py,
     src/ponvara/push_issues.py, charts/ponvara/templates -->

Every message Ponvara logs starts with `ponvara:`. Read a run's log with:

```bash
kubectl logs -n security -l app.kubernetes.io/name=ponvara --tail=200
```

A message that ends in `aborting` stops the run with exit code `1`. A message that ends in
`skipping` drops one project, repository, feed, product or finding and the run carries on.

## The pod never starts

**Symptom:** the Job's pod sits in `CreateContainerConfigError`.

**Cause:** the Secret the CronJob reads doesn't exist, because the ExternalSecret couldn't read
a key from OCI Vault.

**Fix:** check the ExternalSecret and the pod's events, then provision the missing key
(`dependency-track-api-key`, `ponvara-dd-token`, and `ponvara-github-token` or
`ponvara-issues-github-token` when those CronJobs are on, or `ponvara-github-app-private-key`
instead of both with `githubApp.appId`):

```bash
kubectl get externalsecret -n security
kubectl describe pod -n security -l app.kubernetes.io/name=ponvara
```

The ExternalSecret always asks for `dependency-track-api-key`, even with
`dependencyTrack.enabled: false`. Provision it anyway, or point
`externalSecrets.dtrackApiKeyRef` at a key that exists.

## Setup errors (exit code 1)

| Message | Command | Cause and fix |
| --- | --- | --- |
| `DTRACK_API_KEY is empty; aborting` | `sync` | The Dependency-Track key is missing. Set `DTRACK_API_KEY`. |
| `DEFECTDOJO_TOKEN is empty; aborting` | all three | The DefectDojo token is missing. Set `DEFECTDOJO_TOKEN`. |
| `GITHUB_TOKEN (or GITHUB_APP_ID) is empty; aborting` | `sync-github` | Set `GITHUB_TOKEN`, or `GITHUB_APP_ID` for the App. |
| `GITHUB_APP_ID is set but GITHUB_APP_PRIVATE_KEY is empty; aborting` | `sync-github`, `push-issues` | Set `GITHUB_APP_PRIVATE_KEY`. |
| `GITHUB_APP_PRIVATE_KEY cannot sign a JWT; aborting: <error type>` | `sync-github`, `push-issues` | The key isn't a valid PEM private key. Store the whole key. |
| `set GITHUB_REPOS (owner/repo,...) or GITHUB_ORG; aborting` | `sync-github` | Set one of them. |
| `ISSUES_GITHUB_TOKEN (or GITHUB_TOKEN, or GITHUB_APP_ID) is empty; aborting` | `push-issues` | Set `ISSUES_GITHUB_TOKEN`, or `GITHUB_APP_ID` for the App. |
| `ISSUES_MIN_SEVERITY '<value>' is not one of critical, high, medium, low, info; aborting` | `push-issues` | Use one of those values, in any case. |
| `ISSUES_MAX_PER_RUN, ISSUES_MAX_OPEN_PER_REPO and ISSUES_MAX_NEW_PER_REPO_PER_DAY must be at least 1` | `push-issues` | Set all three to 1 or more. |
| `failed to list Dependency-Track projects; aborting: <error>` | `sync` | Dependency-Track unreachable, wrong `DTRACK_API_URL`, or the key was refused. |
| `failed to resolve the GitHub repo list; aborting: <error>` | `sync-github` | Wrong `GITHUB_ORG` or `GITHUB_API_URL`, the token can't list the organization, or `the GitHub App is not installed on <org>`. |
| `failed to list DefectDojo products; aborting: <error>` | `push-issues` | DefectDojo unreachable, wrong `DEFECTDOJO_URL`, or the token was refused. |

A usage error (no command, or an unknown one) exits with code `2` and prints argparse's usage
line.

## A run succeeds but findings are missing

- **Dependency-Track:** only active projects are read. A project shows up in the log as
  `[<name> (<version>)] imported into DefectDojo`; one that failed shows
  `[<name>] sync failed; skipping: <error>`. Every version of a project reimports into the same
  DefectDojo product and engagement.
- **GitHub:** a feed counted as `empty` was off, unreadable with this token (`403`/`404`), or
  had no analysis. Dependabot and secret scanning send open alerts only. Code scanning sends the
  default branch's newest analysis per tool and category, never a pull request's.
- **Issues:** check the summary line. `0 product(s) mapped` means no product resolved to a
  repository; see [File issues for findings](../guides/file-issues-for-findings.md#verify).
  Findings below `ISSUES_MIN_SEVERITY`, already filed, or past a cap aren't filed; `daily cap
  of N new issue(s) reached` names a repository held by `ISSUES_MAX_NEW_PER_REPO_PER_DAY`. A
  finding of a security issue that already has an open issue is counted as `linked to an open
  issue`, not filed. An open issue whose findings DefectDojo all holds inactive is closed and
  counted as `closed with no active finding`; `not read; its issue stays open` means a read
  failed, and the next run tries again. Nor is a
  finding on a GitHub advisory that GitHub withdrew: it's marked a false positive instead and
  counted as `withdrawn finding(s) dismissed`. Its issue closes unless it tracks another active
  finding; `stays open; finding <id> dropped` names one that does.
- **Caps:** `run cap of N new issue(s) reached; the rest wait for the next run` means
  `ISSUES_MAX_PER_RUN` was hit in this run. A product with 500 or more open findings logs
  `WARNING 500+ open findings; only the 500 most severe were read this run`, so its least severe
  findings are not read until others are resolved.

## Checking DefectDojo is reachable from the cluster

```bash
kubectl run curl-test -n security --rm -it --restart=Never --image=curlimages/curl -- \
  curl -sI http://defectdojo-django.security.svc.cluster.local/
```

Any HTTP status line means the service answers. A timeout or `Could not resolve host` means
`DEFECTDOJO_URL` (Helm value `defectDojo.url`) points somewhere the pod can't reach.

## A token changed

Update the key in OCI Vault. The ExternalSecret refreshes it within
`externalSecrets.refreshInterval` (default `1h`). A URL is a Helm value, so change it with
`helm upgrade ... --reuse-values --set <value>=<url>`; see the [Helm chart](../reference/deployment.md).
