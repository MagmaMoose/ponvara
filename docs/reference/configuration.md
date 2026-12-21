# Configuration

<!-- sources: src/ponvara/config.py, src/ponvara/github_app.py, src/ponvara/__main__.py,
     charts/ponvara/values.yaml -->

Ponvara reads configuration from environment variables. In Kubernetes, the chart sets them from its
values, and the secrets come from an ExternalSecret that pulls from OCI Vault.

Every variable is read once, when a command starts. Names are case-insensitive. Each section
below lists the variables one command reads; `DEFECTDOJO_URL`, `DEFECTDOJO_TOKEN`,
`HTTP_TIMEOUT` and `VERIFY_SSL` apply to all three.

## DefectDojo

| Variable | Type | Default | Required | Secret | Description |
| --- | --- | --- | --- | --- | --- |
| `DEFECTDOJO_URL` | string | `http://defectdojo-django.security.svc.cluster.local` | no | no | DefectDojo base URL. The default is the in-cluster service. |
| `DEFECTDOJO_TOKEN` | string | (empty) | **yes**, every command | yes | API v2 token of a dedicated DefectDojo user, sent as `Authorization: Token <token>`. Provisioned in advance; Ponvara never mints one. |

## Dependency-Track sync

Read by `ponvara sync`.

| Variable | Type | Default | Required | Secret | Description |
| --- | --- | --- | --- | --- | --- |
| `DTRACK_API_URL` | string | `http://dependency-track-api-server.security.svc.cluster.local:8080` | no | no | Dependency-Track API base URL. The default is the in-cluster service. |
| `DTRACK_API_KEY` | string | (empty) | **yes** | yes | Dependency-Track API key, sent as `X-Api-Key`. Needs to list projects and export findings. |
| `DD_PRODUCT_TYPE` | string | `Dependency-Track` | no | no | DefectDojo product type for Dependency-Track findings. |
| `DD_ENGAGEMENT` | string | `Dependency Track` | no | no | DefectDojo engagement for Dependency-Track findings. |

## GitHub Advanced Security sync

Read by `ponvara sync-github`. The guide is
[Sync GitHub Advanced Security](../guides/sync-github-advanced-security.md).

| Variable | Type | Default | Required | Secret | Description |
| --- | --- | --- | --- | --- | --- |
| `GITHUB_API_URL` | string | `https://api.github.com` | no | no | GitHub API base URL. Set it for GitHub Enterprise Server, for example `https://github.example.com/api/v3`. Also used by `push-issues`. |
| `GITHUB_TOKEN` | string | (empty) | **yes**, unless `GITHUB_APP_ID` | yes | Token that reads code scanning, Dependabot and secret scanning alerts, sent as `Authorization: Bearer <token>`. `push-issues` falls back to it when `ISSUES_GITHUB_TOKEN` is empty. Not read when `GITHUB_APP_ID` is set. |
| `GITHUB_REPOS` | string | (empty) | one of these two | no | Repositories as `owner/repo`, separated by commas or spaces, for example `my-org/my-service,my-org/my-library`. Wins over `GITHUB_ORG`. |
| `GITHUB_ORG` | string | (empty) | one of these two | no | Organization whose non-archived repositories are all synced. Used only when `GITHUB_REPOS` is empty. |
| `DD_GITHUB_PRODUCT_TYPE` | string | `GitHub Advanced Security` | no | no | DefectDojo product type for GitHub findings. |
| `DD_GITHUB_ENGAGEMENT` | string | `GHAS` | no | no | DefectDojo engagement for GitHub findings. |

## Issue push

Read by `ponvara push-issues`. The guide is
[File issues for findings](../guides/file-issues-for-findings.md), and the issue it writes is in
[Issue format](issue-format.md).

| Variable | Type | Default | Required | Secret | Description |
| --- | --- | --- | --- | --- | --- |
| `ISSUES_GITHUB_TOKEN` | string | (empty) | **yes**, or `GITHUB_TOKEN`, unless `GITHUB_APP_ID` | yes | Token with Issues read and write on every repository it files into. Falls back to `GITHUB_TOKEN`. Not read when `GITHUB_APP_ID` is set. |
| `ISSUES_MIN_SEVERITY` | string | `High` | no | no | Lowest severity filed: `Critical`, `High`, `Medium`, `Low` or `Info`, in any case. Any other value stops the run with exit code `1`. |
| `ISSUES_VERIFIED_ONLY` | boolean | `false` | no | no | File only findings a person verified in DefectDojo. |
| `ISSUES_ASSIGNEES` | string | (empty) | no | no | Logins to assign each issue to, separated by commas or spaces, for example `my-fixer-login`. A leading `@` is removed. GitHub drops a login it can't assign. |
| `ISSUES_LABELS` | string | `security` | no | no | Extra labels, comma separated. `ponvara` is always added first; the dedupe and the cap read it. |
| `ISSUES_PRODUCT_MAP` | string | (empty) | no | no | `Product name = owner/repo` entries, one per line or separated by `;`, for products not named `owner/repo`. An entry whose target isn't a valid `owner/repo` is ignored, and the first entry for a name wins. |
| `ISSUES_REPOS` | string | (empty) | no | no | Allowlist of `owner/repo`, comma or space separated, case ignored. When set, `push-issues` files only in these repositories. Empty means any. |
| `ISSUES_MAX_PER_RUN` | int | `20` | no | no | Most new issues one run files. Below 1 stops the run with exit code `1`. |
| `ISSUES_MAX_OPEN_PER_REPO` | int | `5` | no | no | Most open Ponvara issues on one repository; new findings wait until one closes. Below 1 stops the run with exit code `1`. |
| `ISSUES_MAX_NEW_PER_REPO_PER_DAY` | int | `5` | no | no | Most issues Ponvara opens on one repository in a rolling 24 hours, counted from the issues' creation times, so a large backlog is spread over days even when issues close quickly. Below 1 stops the run with exit code `1`. |
| `DD_SITE_URL` | string | `https://defectdojo.magmamoose.com` | no | no | DefectDojo web address for the finding link in each issue (`<DD_SITE_URL>/finding/<id>`). Set it to your own DefectDojo; empty writes the bare finding id. |

## GitHub App

Read by `ponvara sync-github` and `ponvara push-issues`. Set `GITHUB_APP_ID` and both commands
sign in as a GitHub App instead of with a token, and `GITHUB_TOKEN` and `ISSUES_GITHUB_TOKEN` are
not read.

| Variable | Type | Default | Required | Secret | Description |
| --- | --- | --- | --- | --- | --- |
| `GITHUB_APP_ID` | string | (empty) | no | no | The App's id. Empty means token auth. |
| `GITHUB_APP_PRIVATE_KEY` | string | (empty) | **yes**, with `GITHUB_APP_ID` | yes | The App's PEM private key. Literal `\n` escapes are turned into line breaks. |

How it works: Ponvara signs a JWT (RS256, valid 9 minutes, issued 60 seconds in the past) with
the key, finds the App's installation on each repository owner (`GET /orgs/<owner>/installation`,
then `GET /users/<owner>/installation`), and exchanges it for an installation token
(`POST /app/installations/<id>/access_tokens`). Tokens are cached per owner and renewed five
minutes before they expire. So the App must be installed on every owner Ponvara reads from or
files into, with these permissions:

| Permission | Needed by |
| --- | --- |
| Metadata: read | both |
| Code scanning alerts, Dependabot alerts, Secret scanning alerts: read | `sync-github` |
| Issues: read and write | `push-issues` |

Before it touches any repository, Ponvara checks that the key can sign a JWT. If not, it logs
`GITHUB_APP_PRIVATE_KEY cannot sign a JWT; aborting` and exits `1`. An owner without the App
fails that owner's reads like any other error: the feed or product is logged and skipped. When
`GITHUB_ORG` itself has no installation, the run stops with
`failed to resolve the GitHub repo list; aborting`.

## HTTP

| Variable | Type | Default | Required | Secret | Description |
| --- | --- | --- | --- | --- | --- |
| `HTTP_TIMEOUT` | float | `300.0` | no | no | Timeout in seconds for every HTTP request. |
| `VERIFY_SSL` | boolean | `true` | no | no | Verify TLS certificates. Set `false` only for a server with a self-signed certificate. |

## Loading precedence

Ponvara reads a `.env` file in the working directory when there is one, and environment
variables override it. Names are case-insensitive, and variables it doesn't know are ignored.

## Helm defaults

The Ponvara Helm chart sets defaults for the CronJob. See the
[values.yaml](https://github.com/MagmaMoose/ponvara/blob/main/charts/ponvara/values.yaml) in the
repository for the complete configuration, including:

- CronJob schedule (hourly for Dependency-Track, every 6 hours for GitHub, hourly at :30 for the
  issue push, which is off unless `issues.enabled`)
- Requests of 50m CPU and 128Mi memory, and a 256Mi memory limit
- Security context (non-root, no privilege escalation, read-only filesystem)
- ExternalSecret references to OCI Vault

Every value is listed in the [Helm chart reference](deployment.md). The chart doesn't expose
`HTTP_TIMEOUT` or `VERIFY_SSL`, so the CronJobs use their defaults.

## Secrets handling

In the Helm chart every secret (`DTRACK_API_KEY`, `DEFECTDOJO_TOKEN`, `GITHUB_TOKEN`,
`ISSUES_GITHUB_TOKEN`, `GITHUB_APP_PRIVATE_KEY`) comes from OCI Vault through External Secrets
Operator. The DefectDojo token **must be provisioned in advance** for a DefectDojo service
user: Ponvara does not mint tokens.

## Example: Docker

```bash
docker run -e DTRACK_API_URL=https://dtrack.example.com \
  -e DTRACK_API_KEY=<your-key> \
  -e DEFECTDOJO_URL=https://defectdojo.example.com \
  -e DEFECTDOJO_TOKEN=<your-token> \
  ghcr.io/magmamoose/ponvara:latest
```

The image's default command is `sync`; pass `sync-github` or `push-issues` to run another
command.

## Example: Kubernetes (via Helm)

The Helm chart configures ExternalSecrets to pull secrets from OCI Vault:

```bash
helm install ponvara charts/ponvara \
  --set image.tag=vX.Y.Z \
  --set defectDojo.url=https://defectdojo.example.com \
  --set dependencyTrack.url=https://dtrack.example.com
```

The chart's ExternalSecret reads `dependency-track-api-key` and `ponvara-dd-token` from OCI Vault,
plus `ponvara-github-token` when `github.enabled` is true and `ponvara-issues-github-token` when
`issues.enabled` is true. With `githubApp.appId` set, it reads
`ponvara-github-app-private-key` instead of either GitHub token.
