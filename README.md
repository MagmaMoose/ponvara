# Ponvara

[![Quality](https://github.com/MagmaMoose/ponvara/actions/workflows/quality.yml/badge.svg)](https://github.com/MagmaMoose/ponvara/actions/workflows/quality.yml)
[![Docs](https://img.shields.io/badge/docs-ponvara-3f51b5)](https://docs.magmamoose.com/ponvara/)
[![License](https://img.shields.io/github/license/MagmaMoose/ponvara)](LICENSE)

> **A finding bus: pull findings from sources that cannot reach DefectDojo, and reimport
> them.**

## What it is

Ponvara pulls security findings from sources that cannot push to
[DefectDojo](https://github.com/DefectDojo/django-DefectDojo) themselves and reimports
them, then files a GitHub issue for each new finding and assigns it to whoever fixes it.

It promotes an existing, working-but-fragile in-cluster CronJob into a tested, versioned
service, and generalises it so a new source is a new connector module rather than a new
CronJob.

Two surfaces: connectors that read from sources, and sinks that write to DefectDojo and
GitHub. They meet at a scheduler; neither imports the other.

## Run it

```sh
helm install ponvara charts/ponvara \
  --namespace security --create-namespace \
  --set image.tag=vX.Y.Z \
  --set defectDojo.url=https://defectdojo.example.com \
  --set dependencyTrack.url=https://dtrack.example.com
```

An hourly CronJob plus an ExternalSecret. The Dependency-Track key and a provisioned
DefectDojo API token come from OCI Vault through External Secrets Operator. Render it
first with `helm template ponvara charts/ponvara`.

## Documentation

| | |
| --- | --- |
| [Overview](https://docs.magmamoose.com/ponvara/) | What it does, a first run, and where to go next |
| [Integrations](https://docs.magmamoose.com/ponvara/integrations/) | How it fits with Chargate, Diatreme, Draventis, Nievah and the other Magma Moose tools |
| [Design](https://docs.magmamoose.com/ponvara/DESIGN/) | The full design document |
| [Roadmap](https://docs.magmamoose.com/ponvara/explanation/roadmap/) | What is built, what is next, and what is still undecided |

## Status

Phase 2: Dependency-Track and GitHub Advanced Security syncs to DefectDojo over the
REST API, and the GitHub-issue push (`ponvara push-issues`, off by default). The long-lived
FastAPI service is Phase 3 work. Maturity is claimed on the roadmap and nowhere else.

## Where it sits

**Ponvara** routes findings between systems ·
[draventis](https://github.com/MagmaMoose/draventis) scans what is deployed ·
[Chargate](https://github.com/MagmaMoose/chargate) gates security at the pull request ·
[Nievah](https://docs.magmamoose.com/nievah/) fixes the issues Ponvara files

## Security · Contributing · License

[Report a vulnerability](https://github.com/MagmaMoose/ponvara/security/advisories/new) ·
[Contributing](https://github.com/MagmaMoose/.github/blob/main/CONTRIBUTING.md) ·
Apache-2.0, see [LICENSE](LICENSE).
