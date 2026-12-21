# Helm chart

<!-- sources: charts/ponvara/values.yaml, charts/ponvara/templates/, charts/ponvara/Chart.yaml -->

Ponvara deploys as Kubernetes CronJobs from the chart in `charts/ponvara`. The chart isn't
published to a Helm repository, so you install it from a checkout of this repository. The steps
are in [Installation](../getting-started/installation.md).

## What the chart creates

| Resource | Name | Created when | Runs |
| --- | --- | --- | --- |
| CronJob | `ponvara` | `dependencyTrack.enabled` (default `true`) | `ponvara sync`, at `schedule` |
| CronJob | `ponvara-github` | `github.enabled` (default `false`) | `ponvara sync-github`, at `github.schedule` |
| CronJob | `ponvara-issues` | `issues.enabled` (default `false`) | `ponvara push-issues`, at `issues.schedule` |
| ExternalSecret | `ponvara` | `externalSecrets.enabled` (default `true`) | fills Secret `ponvara` from OCI Vault |

The names above assume the release is called `ponvara`. They come from the chart name, or
`fullnameOverride` when set, not from the release name.

Every CronJob uses `concurrencyPolicy`, `startingDeadlineSeconds: 300`, keeps 3 successful and 3
failed Jobs, uses `backoffLimit` and `activeDeadlineSeconds`, runs with
`restartPolicy: Never` and `automountServiceAccountToken: false`, and reads its tokens from
Secret `ponvara`.

## Values

| Value | Default | Description |
| --- | --- | --- |
| `nameOverride` | `""` | Overrides the `app.kubernetes.io/name` label. |
| `fullnameOverride` | `""` | Overrides the resource name prefix (default `ponvara`). |
| `image.repository` | `ghcr.io/magmamoose/ponvara` | Container image. |
| `image.tag` | `""` | Image tag. Empty means the chart's `appVersion` (`0.1.0`), which isn't a published tag, so set this to a release tag such as `v0.0.49`. |
| `image.pullPolicy` | `IfNotPresent` | Image pull policy. |
| `schedule` | `"0 * * * *"` | Cron schedule of the Dependency-Track sync (hourly). |
| `concurrencyPolicy` | `Forbid` | Shared by all CronJobs: a run never overlaps the previous one. |
| `backoffLimit` | `1` | Shared: a failed pod is retried once. |
| `activeDeadlineSeconds` | `1800` | Shared: a Job running longer than 30 minutes is stopped. |
| `dependencyTrack.enabled` | `true` | `false` leaves out the Dependency-Track sync CronJob, for a cluster where another job already feeds DefectDojo from Dependency-Track. |
| `dependencyTrack.url` | `http://dependency-track-api-server.security.svc.cluster.local:8080` | Sets `DTRACK_API_URL`. |
| `defectDojo.url` | `http://defectdojo-django.security.svc.cluster.local` | Sets `DEFECTDOJO_URL` for every CronJob. |
| `defectDojo.productType` | `Dependency-Track` | Sets `DD_PRODUCT_TYPE`. |
| `defectDojo.engagement` | `Dependency Track` | Sets `DD_ENGAGEMENT`. |
| `github.enabled` | `false` | Adds the GitHub Advanced Security sync CronJob and its token. |
| `github.schedule` | `"0 */6 * * *"` | Every 6 hours. |
| `github.apiUrl` | `https://api.github.com` | Sets `GITHUB_API_URL` for the GitHub sync. |
| `github.repos` | `""` | Sets `GITHUB_REPOS`. |
| `github.org` | `""` | Sets `GITHUB_ORG`. |
| `github.productType` | `GitHub Advanced Security` | Sets `DD_GITHUB_PRODUCT_TYPE`. |
| `github.engagement` | `GHAS` | Sets `DD_GITHUB_ENGAGEMENT`. |
| `githubApp.appId` | `""` | Sets `GITHUB_APP_ID` on both GitHub CronJobs, which then sign in as the GitHub App with `GITHUB_APP_PRIVATE_KEY` instead of `GITHUB_TOKEN` or `ISSUES_GITHUB_TOKEN`. See [GitHub App](configuration.md#github-app). |
| `issues.enabled` | `false` | Adds the issue push CronJob and its token. |
| `issues.schedule` | `"30 * * * *"` | Hourly at `:30`, after the syncs. |
| `issues.apiUrl` | `https://api.github.com` | Sets `GITHUB_API_URL` for the issue push. |
| `issues.minSeverity` | `High` | Sets `ISSUES_MIN_SEVERITY`. |
| `issues.verifiedOnly` | `false` | Sets `ISSUES_VERIFIED_ONLY`. |
| `issues.assignees` | `""` | Sets `ISSUES_ASSIGNEES`. |
| `issues.labels` | `security` | Sets `ISSUES_LABELS`. |
| `issues.productMap` | `""` | Sets `ISSUES_PRODUCT_MAP`. |
| `issues.repos` | `""` | Sets `ISSUES_REPOS`. |
| `issues.maxPerRun` | `20` | Sets `ISSUES_MAX_PER_RUN`. |
| `issues.maxOpenPerRepo` | `5` | Sets `ISSUES_MAX_OPEN_PER_REPO`. |
| `issues.maxNewPerRepoPerDay` | `5` | Sets `ISSUES_MAX_NEW_PER_REPO_PER_DAY`. |
| `issues.siteUrl` | `https://defectdojo.magmamoose.com` | Sets `DD_SITE_URL`. Point it at your own DefectDojo. |
| `externalSecrets.enabled` | `true` | Creates the ExternalSecret. With `false`, create Secret `ponvara` yourself. |
| `externalSecrets.store` | `oci-vault` | Secret store name. |
| `externalSecrets.storeKind` | `ClusterSecretStore` | Secret store kind. |
| `externalSecrets.refreshInterval` | `"1h"` | How often the Secret is refreshed from the store. |
| `externalSecrets.dtrackApiKeyRef` | `dependency-track-api-key` | Store key for `DTRACK_API_KEY`. Always requested. |
| `externalSecrets.defectDojoTokenRef` | `ponvara-dd-token` | Store key for `DEFECTDOJO_TOKEN`. Always requested. |
| `externalSecrets.githubTokenRef` | `ponvara-github-token` | Store key for `GITHUB_TOKEN`, requested only with `github.enabled` and no `githubApp.appId`. |
| `externalSecrets.issuesGithubTokenRef` | `ponvara-issues-github-token` | Store key for `ISSUES_GITHUB_TOKEN`, requested only with `issues.enabled` and no `githubApp.appId`. |
| `externalSecrets.githubAppPrivateKeyRef` | `ponvara-github-app-private-key` | Store key for `GITHUB_APP_PRIVATE_KEY`, requested only with `githubApp.appId` and `github.enabled` or `issues.enabled`. The two token keys are then not requested. |
| `nodeSelector` | `node-role.kubernetes.io/worker: ""` | Where the pods run. |
| `resources` | requests `cpu: 50m`, `memory: 128Mi`; limits `memory: 256Mi` | No CPU limit, on purpose. |
| `podSecurityContext` | `runAsNonRoot: true`, `runAsUser: 10001`, `seccompProfile: RuntimeDefault` | Pod security context. |
| `securityContext` | `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, drop `ALL` capabilities | Container security context. |

The chart doesn't set `HTTP_TIMEOUT` or `VERIFY_SSL`; the CronJobs use the defaults in
[Configuration](configuration.md#http).

If you create Secret `ponvara` yourself, give it the keys `DTRACK_API_KEY`, `DEFECTDOJO_TOKEN`,
and either `GITHUB_APP_PRIVATE_KEY` (with `githubApp.appId`) or `GITHUB_TOKEN` and
`ISSUES_GITHUB_TOKEN` for the CronJobs you turn on.

## Sign in as the GitHub App

Both GitHub CronJobs use a token by default. To use the GitHub App instead, store the App's PEM
private key in OCI Vault under `ponvara-github-app-private-key` and set its id:

```bash
helm upgrade ponvara charts/ponvara --namespace security --reuse-values \
  --set githubApp.appId=<your-app-id>
```

Install the App on every repository owner Ponvara reads from or files into. Its permissions and
failure messages are in [Configuration](configuration.md#github-app). To go back to tokens, set
`githubApp.appId=""`.

## Schedules

The Dependency-Track sync runs hourly because reimport removes duplicates, so a frequent run is
safe, and the job it replaced ran hourly too. The GitHub sync runs every 6 hours, since GitHub's
alerts change less often and it keeps the load on the API quota down. The issue push runs at
`:30` so a finding imported on the hour is filed within the same hour; its caps
(`issues.maxPerRun`, `issues.maxOpenPerRepo`) bound each run.

## Run a job now

Start a Job from a CronJob. It uses the CronJob's image, environment and Secret:

```bash
kubectl create job --from=cronjob/ponvara ponvara-manual -n security
kubectl logs -n security job/ponvara-manual --follow
```

Use `cronjob/ponvara-github` or `cronjob/ponvara-issues` for the other two.

## When a run fails

A failed pod is retried once (`backoffLimit: 1`). If the retry fails, the Job fails and the next
scheduled run starts as normal. Read the log, then look the message up in
[Troubleshooting](../operations/troubleshooting.md):

```bash
kubectl logs -n security -l app.kubernetes.io/name=ponvara --tail=200
```

There are no metrics, health endpoints or alerts. You watch Ponvara through its Job status, its
logs and the products in DefectDojo.

## Upgrade

Update your checkout and upgrade the release with the new image tag:

```bash
git pull
helm upgrade ponvara charts/ponvara --namespace security --reuse-values \
  --set image.tag=vX.Y.Z
```

The next scheduled run uses the new image. Nothing is lost between runs, because the CronJobs
keep no state.

To roll back, upgrade again with the previous tag, or use `helm rollback ponvara -n security`.

## Uninstall

```bash
helm uninstall ponvara --namespace security
```

This removes the CronJobs and the ExternalSecret. Findings in DefectDojo and issues on GitHub
stay.
