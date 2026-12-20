# Prerequisites

<!-- sources: src/ponvara/config.py, pyproject.toml, charts/ponvara -->

## Runtime

- **Python 3.11 or later** (for running from source; the container image uses Python 3.12-slim)
- **Kubernetes 1.21+** (for the Helm chart; its CronJobs use `batch/v1`)

## Services

- **Dependency-Track** (for `ponvara sync`)
- **DefectDojo** (the sink for every command)
- **GitHub** (cloud or self-hosted) for `ponvara sync-github` and `ponvara push-issues`

## Credentials and provisioning

Before running Ponvara, provision the required credentials:

### Dependency-Track

- A Dependency-Track API key with read access to all projects you want to sync.

### DefectDojo

- A **provisioned DefectDojo API v2 key** for a dedicated user (create the user in DefectDojo and
  copy its API v2 key; Ponvara does not mint tokens).
- That user must be allowed to create products and engagements and to import scans. Ponvara calls
  `reimport-scan` with `auto_create_context`.
- For `ponvara push-issues`, the same user also lists products, reads findings and adds notes to
  findings.

### GitHub (optional, only for `ponvara sync-github`)

- A GitHub personal access token (or fine-grained token) with read access to code scanning alerts,
  Dependabot alerts, and secret scanning alerts for the repositories you want to sync, and to list
  the organization's repositories if you use `GITHUB_ORG`.
- For GitHub Enterprise Server, also set `GITHUB_API_URL` to your server's API address.

### GitHub (optional, only for `ponvara push-issues`)

- A token with Issues read and write on every repository the push may file into. It can be the
  same token as above; the chart reads it from its own OCI Vault key.

## In Kubernetes

When deploying via Helm chart:

- **ExternalSecrets Operator** must be installed and configured with a ClusterSecretStore pointing
  to OCI Vault (or another secret store).
- Vault keys must be provisioned before the chart is deployed:
  - `dependency-track-api-key`: the Dependency-Track API key
  - `ponvara-dd-token`: the DefectDojo service-user API token
  - `ponvara-github-token`: the GitHub token (only required if `github.enabled=true`)
  - `ponvara-issues-github-token`: the issue push token (only required if `issues.enabled=true`)
- `dependency-track-api-key` is requested even with `dependencyTrack.enabled: false`.

## Network

- Ponvara must reach Dependency-Track, DefectDojo, and (optionally) GitHub APIs.
- In-cluster defaults use Kubernetes service DNS; adjust if services are in different namespaces.

Next: [Installation](installation.md). Terms such as product and engagement are in the
[Glossary](../glossary.md).
