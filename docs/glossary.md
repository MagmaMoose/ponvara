# Glossary

<!-- sources: src/ponvara/defectdojo.py, src/ponvara/sync_github.py, src/ponvara/push_issues.py,
     charts/ponvara/templates/externalsecret.yaml -->

The terms these pages use, in the sense Ponvara uses them.

## DefectDojo

An open-source vulnerability management server. It collects findings from many scanners,
removes duplicates and tracks a fix-by date for each one. Ponvara writes to it and reads from
it over its REST API v2 (`/api/v2/`). See
[DefectDojo on GitHub](https://github.com/DefectDojo/django-DefectDojo).

## Dependency-Track

An open-source server that stores software bills of materials (SBOMs) and reports the known
vulnerabilities in the components they list. It has no way to send findings to DefectDojo
itself, which is the job Ponvara was first written for.

## Engagement

A DefectDojo container inside a [product](#product) that holds [tests](#test). Ponvara puts
every Dependency-Track import in the engagement `Dependency Track` and every GitHub import in
`GHAS`, unless you change `DD_ENGAGEMENT` or `DD_GITHUB_ENGAGEMENT`.

## ExternalSecret

A Kubernetes resource from [External Secrets Operator](https://external-secrets.io/) that
copies values from a secret store (here OCI Vault) into a Kubernetes Secret. The Helm chart
creates one so the CronJobs get their tokens without the tokens living in Git.

## Finding

One security problem a scanner reported: a vulnerable package, a code-scanning alert, an
exposed secret. In DefectDojo a finding has a severity, a hash used to spot duplicates
(`hash_code`) and, when the product has an SLA configuration, a fix-by date.

## Finding bus

A service that moves findings between systems and doesn't produce any itself. Ponvara is one:
it reads from sources that can't reach DefectDojo, and it turns DefectDojo findings into
GitHub issues.

## FPF

Finding Packaging Format, Dependency-Track's JSON export of a project's findings. Ponvara
downloads it and imports it into DefectDojo as the scan type
`Dependency Track Finding Packaging Format (FPF) Export`.

## GHAS

GitHub Advanced Security: GitHub's code scanning, Dependabot alerts and secret scanning.
`ponvara sync-github` reads all three.

## Generic Findings Import

A DefectDojo scan type that accepts a plain JSON list of findings. Ponvara converts Dependabot
and secret scanning alerts into it, because DefectDojo has no parser for GitHub's alert JSON.

## Issue marker

An HTML comment Ponvara writes at the end of every issue it files, such as
`<!-- ponvara:finding=<key> -->`. It's invisible on GitHub and lets the next run see that a
finding already has an issue. The full list is in
[Issue format](reference/issue-format.md).

## Product

DefectDojo's top-level grouping, usually one application or repository. Ponvara names the
product after the Dependency-Track project or the GitHub `owner/repo`, and creates it when it
doesn't exist yet.

## Product type

The DefectDojo grouping above a [product](#product). Ponvara uses `Dependency-Track` and
`GitHub Advanced Security` by default.

## Reimport

DefectDojo's `POST /api/v2/reimport-scan/` call. It updates the matching test instead of
creating a new one, so running it every hour doesn't pile up duplicates. Ponvara calls it with
`auto_create_context=true` (create the product, engagement and test when missing) and
`close_old_findings=true` (close findings the new report no longer contains).

## SARIF

Static Analysis Results Interchange Format, a JSON format for code-scanning results. DefectDojo
reads it with its `SARIF` scan type, so Ponvara passes GitHub's code-scanning SARIF through
unchanged.

## SLA

The date by which DefectDojo expects a finding fixed (`sla_expiration_date`), computed from the
product's SLA configuration. Ponvara copies it onto the issue it files.

## Test

A DefectDojo record of one scan inside an [engagement](#engagement). The GitHub sync keeps its
three feeds apart by test title: `GHAS code scanning`, `GHAS Dependabot` and
`GHAS secret scanning`.
