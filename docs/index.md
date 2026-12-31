# Ponvara

<!-- sources: src/ponvara/__main__.py, src/ponvara/config.py, src/ponvara/push_issues.py,
     charts/ponvara/values.yaml -->

Some security tools can't send their findings to [DefectDojo](glossary.md#defectdojo), so
those findings never reach the place you triage them, and nobody is asked to fix them.
Ponvara moves them: it copies findings from Dependency-Track and GitHub Advanced Security
into DefectDojo, then opens a GitHub issue for each new serious finding and assigns it to
whoever fixes it.

## Who it's for

You run DefectDojo as your list of security findings and you want every source in it, and
every High or Critical finding turned into an assigned issue in the repository it belongs
to. Ponvara runs on a schedule as Kubernetes CronJobs from a Helm chart. Nothing is
installed per repository.

It doesn't scan anything. It only moves findings other tools produced, and it leaves tools
that already import into DefectDojo on their own (Chargate, Draventis, Diatreme) alone.
People call this kind of tool a [finding bus](glossary.md#finding-bus).

## A 60-second example

Ponvara has three commands. Each one runs once and exits:

| Command | Reads from | Writes to |
| --- | --- | --- |
| `ponvara sync` | Dependency-Track | DefectDojo |
| `ponvara sync-github` | GitHub Advanced Security | DefectDojo |
| `ponvara push-issues` | DefectDojo | GitHub issues |

Run the Dependency-Track sync once from your machine against your own servers:

```bash
docker run --rm \
  -e DTRACK_API_URL=https://dtrack.example.com \
  -e DTRACK_API_KEY=<your-dependency-track-api-key> \
  -e DEFECTDOJO_URL=https://defectdojo.example.com \
  -e DEFECTDOJO_TOKEN=<your-defectdojo-api-token> \
  ghcr.io/magmamoose/ponvara:latest sync
```

You'll see one line per Dependency-Track project, then a summary:

```text
ponvara: found 2 active Dependency-Track project(s)
ponvara: [my-service (1.4.0)] imported into DefectDojo
ponvara: [my-library] imported into DefectDojo
ponvara: done: 2 synced, 0 skipped
```

In DefectDojo there's now a product for each project, holding its findings.

Turn on the issue push and each new High or Critical finding in a product named after a
GitHub repository (`owner/repo`) becomes an issue there, titled `fix(security): <finding
title>`, labelled `ponvara` and `security`, assigned to the logins you set. The log says:

```text
ponvara: [my-org/my-service] finding 4812 -> https://github.com/my-org/my-service/issues/57
ponvara: done: 1 issue(s) filed, 0 finding(s) linked to an open issue, 0 issue(s) closed with no active finding, 0 withdrawn finding(s) dismissed, 0 skipped, 1 product(s) mapped
```

## Where to go next

- [Quickstart](getting-started/quickstart.md): install the Helm chart and see a first sync
  in a few minutes.
- [Sync GitHub Advanced Security](guides/sync-github-advanced-security.md): pull code
  scanning, Dependabot and secret scanning alerts into DefectDojo.
- [File issues for findings](guides/file-issues-for-findings.md): turn findings into
  assigned GitHub issues, for a person or for the Nievah agent.
- [CLI](reference/cli.md), [Configuration](reference/configuration.md) and
  [Helm chart](reference/deployment.md): every command, variable and value.
- [Integrations](integrations/index.md): how Ponvara fits with Chargate, Diatreme,
  Draventis, Nievah and the rest of the Magma Moose tools.
- [Architecture](architecture/overview.md): the components, and why Ponvara talks to
  DefectDojo over its REST API.
