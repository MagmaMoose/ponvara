# Architecture

<!-- sources: src/ponvara/__main__.py, src/ponvara/sync.py, src/ponvara/sync_github.py,
     src/ponvara/push_issues.py, src/ponvara/defectdojo.py, src/ponvara/github.py,
     src/ponvara/dependencytrack.py, src/ponvara/github_issues.py, charts/ponvara/templates -->

Ponvara is three one-shot commands in one container image. Each runs as its own Kubernetes
CronJob, does its work once and exits. They share no state: DefectDojo and GitHub hold all of
it.

```mermaid
flowchart LR
    DT[(Dependency-Track)] -->|"FPF export, HTTPS, X-Api-Key"| S1[ponvara sync]
    GH[(GitHub Advanced Security)] -->|"SARIF and alert JSON, HTTPS, Bearer token"| S2[ponvara sync-github]
    S1 -->|"reimport-scan, FPF scan type"| DD[(DefectDojo)]
    S2 -->|"reimport-scan, SARIF and Generic Findings Import"| DD
    DD -->|"GET findings, worst first"| P[ponvara push-issues]
    P -->|"POST issue, ponvara label and markers"| GI[(GitHub issues)]
    P -->|"POST note with the issue link"| DD
```

## Components

### `ponvara sync`

Lists every active Dependency-Track project (`GET /api/v1/project?excludeInactive=true`, 100
per page), downloads each project's [FPF](../glossary.md#fpf) export
(`GET /api/v1/finding/project/{uuid}/export`) and reimports it into DefectDojo. Code:
`src/ponvara/sync.py`, `src/ponvara/dependencytrack.py`.

### `ponvara sync-github`

For each repository in `GITHUB_REPOS`, or every non-archived repository in `GITHUB_ORG`, reads
three feeds and reimports each one on its own:

- code scanning: the default branch's newest analysis per tool and category, fetched as SARIF and merged;
- Dependabot: open alerts, converted to [Generic Findings Import](../glossary.md#generic-findings-import);
- secret scanning: open alerts, converted the same way, always at severity `High`.

Code: `src/ponvara/sync_github.py`, `src/ponvara/github.py`.

### `ponvara push-issues`

Reads open findings from DefectDojo, files one GitHub issue per new finding at a severity floor
in the repository its product maps to, assigns it, and adds a note to the finding. Code:
`src/ponvara/push_issues.py`, `src/ponvara/github_issues.py`. The issue body is specified in
[Issue format](../reference/issue-format.md).

### Clients

`defectdojo.py`, `dependencytrack.py`, `github.py` and `github_issues.py` are thin `httpx`
clients with no business logic. The readers (`dependencytrack.py`, `github.py`) and the writer
to GitHub (`github_issues.py`) never import each other. Every request sends
`User-Agent: ponvara/<version> (+https://github.com/MagmaMoose/ponvara)`. The two GitHub clients
take either a fixed token or `github_app.py`, which signs in as the GitHub App and mints an
installation token per repository owner (see [GitHub App](../reference/configuration.md#github-app)).

## Where findings land in DefectDojo

| Source | Scan type | Product type | Product | Engagement | Test title |
| --- | --- | --- | --- | --- | --- |
| Dependency-Track | `Dependency Track Finding Packaging Format (FPF) Export` | `DD_PRODUCT_TYPE` | the Dependency-Track project name | `DD_ENGAGEMENT` | DefectDojo's default |
| Code scanning | `SARIF` | `DD_GITHUB_PRODUCT_TYPE` | `owner/repo` | `DD_GITHUB_ENGAGEMENT` | `GHAS code scanning` |
| Dependabot | `Generic Findings Import` | `DD_GITHUB_PRODUCT_TYPE` | `owner/repo` | `DD_GITHUB_ENGAGEMENT` | `GHAS Dependabot` |
| Secret scanning | `Generic Findings Import` | `DD_GITHUB_PRODUCT_TYPE` | `owner/repo` | `DD_GITHUB_ENGAGEMENT` | `GHAS secret scanning` |

Every reimport sends `auto_create_context=true`, `active=true`, `close_old_findings=true` and
`minimum_severity=Info`. The Dependency-Track project version isn't part of the product name,
so every version of a project reimports into the same product and engagement.

GitHub severities map to DefectDojo's like this: `critical` to Critical, `high` and `error` to
High, `medium` and `moderate` to Medium, `low` and `warning` to Low, `info` and `note` to Info,
and anything else to Medium.

## Boundaries and failure modes

| Boundary | Protocol | Failure | What Ponvara does |
| --- | --- | --- | --- |
| Dependency-Track project list | HTTPS, `X-Api-Key` | any HTTP error | logs `failed to list Dependency-Track projects; aborting`, exits `1` |
| One Dependency-Track project | HTTPS | export or reimport fails | logs `[<project>] sync failed; skipping`, carries on |
| GitHub organization repo list | HTTPS, `Bearer` | any HTTP error | logs `failed to resolve the GitHub repo list; aborting`, exits `1` |
| One GitHub feed | HTTPS | `403` or `404` | counts the feed as empty (feature off, or token lacks the scope) |
| One GitHub feed | HTTPS | any other error | logs `[<repo>] <feed> failed; skipping`, carries on |
| DefectDojo product list (issue push) | HTTPS, `Token` | any HTTP error | logs `failed to list DefectDojo products; aborting`, exits `1` |
| One product's findings or issues | HTTPS | read fails | logs `[<product>] read failed; skipping`, carries on |
| Creating one issue | HTTPS | GitHub refuses | logs `issue not filed`, carries on |
| Note on the finding | HTTPS | DefectDojo refuses | logs `note not added`; the issue stands |

Every request uses `HTTP_TIMEOUT` (300 seconds by default) and verifies TLS unless
`VERIFY_SSL=false`. Ponvara doesn't retry a failed request; the next scheduled run tries again,
and the CronJob retries a failed pod once (`backoffLimit: 1`).

## Why the REST API, not the Django ORM

Ponvara replaces an in-cluster job that ran inside the DefectDojo Django image and used
DefectDojo's private data model for two things. Both are now REST calls:

| What the old job did through the ORM | What Ponvara does instead |
| --- | --- |
| Minted a superuser API token with `Token.objects.get_or_create` | Reads one provisioned API token for a dedicated service user from `DEFECTDOJO_TOKEN`. No ORM, no password. |
| Queried `Finding.objects` and wrote `GITHUB_Issue` rows to avoid filing an issue twice | Reads `GET /api/v2/findings/`, and keeps the record of a filed issue on the issue itself (a marker) plus a note on the finding (`POST /api/v2/findings/{id}/notes/`). |

The result is a `python:3.12-slim` image that doesn't depend on DefectDojo's version, so a
DefectDojo upgrade no longer forces a matching Ponvara release.

The issue push keeps its state on the issue rather than in a DefectDojo finding tag because
`reimport-scan` can recreate a finding, and the open question in the design was whether a tag
survives that. A marker on the issue doesn't depend on it.

## Background

Ponvara started as `dt-defectdojo-sync`, a CronJob whose script was embedded in a ConfigMap in
a private infrastructure repository. It was moved into its own repository with tests, a
container image and a Helm chart, and generalised so that a new source is a new client module
rather than a new CronJob. The original design, with the problems it set out to fix, is in the
[design document](../DESIGN.md). What's built and what's planned is on the
[roadmap](../explanation/roadmap.md).
