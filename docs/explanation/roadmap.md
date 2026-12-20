# Roadmap

<!-- sources: README.md, charts/ponvara -->

Ponvara's status is claimed here and nowhere else. If a maturity claim appears in
another file in this repository, that file is wrong.

## Where it is now

Phase 2: Dependency-Track and GitHub Advanced Security syncs to DefectDojo over the REST
API, plus the GitHub-issue push. Shipping as a Helm chart with three CronJobs
(Dependency-Track sync, GitHub Advanced Security sync, issue push; the last two off by
default) plus ExternalSecrets.

## Implemented

**Core sync engine:**

- Dependency-Track → DefectDojo via REST API (no Django ORM coupling)
- GitHub Advanced Security → DefectDojo (code scanning, Dependabot, secret scanning)
- Full test suite with mocked HTTP clients
- Configuration via environment variables (pydantic-settings)
- Helm chart with CronJob templates for both Dependency-Track and GitHub Advanced Security syncs

**GitHub-issue push (Phase 2):**

- `ponvara push-issues`: one issue per new finding at a severity floor, assigned to the fixer
- Stateless dedupe through a marker on the issue (open and closed issues count), plus a note on
  the finding
- Per-repository and per-run caps, a product-to-repository map, the SLA date on the issue
- GitHub App authentication (`GITHUB_APP_ID`), an installation token per repository owner

**Not built yet:**

- Close an issue when its finding goes inactive before the fix lands; note the fix pull request on
  the finding
- More than one GitHub host per run
- Phase 3: Long-lived FastAPI + APScheduler service with `/metrics`, `/sync/{source}` endpoints
- Phase 4: SonarQube connector and generalized source plugin architecture

## Phased migration

Low-risk and reversible; each phase leaves the previous one running until it's green.
Full detail (risk + reversibility columns) in [`../DESIGN.md`](../DESIGN.md).

| Phase | Change | Status |
| --- | --- | --- |
| **0. Lift-and-shift** | New repo; move `sync.py` verbatim; add tests around the pure bits (target parsing, severity floor, issue body). Still the DefectDojo-image CronJob, still deployed from infra. | ✅ DONE |
| **1. Slim the image + GHAS** | Provision a `ponvara` DefectDojo API token (OCI Vault); replace the ORM token-mint with it; switch to `python:3.12-slim`. Add GitHub Advanced Security sync (code scanning, Dependabot, secret scanning). | ✅ DONE |
| **2. GitHub-issue push** | `ponvara push-issues`: one issue per new finding at a severity floor, assigned to the fixer, deduplicated by a marker on the issue. | ✅ DONE |
| **3. Long-lived service** | Convert to the FastAPI + APScheduler Deployment; add `/metrics`, `/sync/{source}`, ServiceMonitor; Helm chart; Flux app dir. Retire the infra CronJobs/ConfigMaps. | 📋 Not started |
| **4. Generalize** | Fold SonarQube in as a connector; document how a new source plugs in. Point future non-native sources here; leave native-parser tools pushing straight to DefectDojo. | 📋 Not started |

You can stop after Phase 1 or 2 and already have a tested, reviewable, slim,
version-decoupled job: most of the value is there. Phases 3-4 deliver the long-lived
backend and the reuse.

## Open decisions

Unresolved questions for future phases. Each should become an ADR with
`Status: Proposed` once it has a shape.

Tracked in [`../DESIGN.md § Open decisions`](../DESIGN.md#6-open-decisions):

1. **Dedup for GitHub push** (Phase 2): resolved. The finding's hash rides a marker on the
   issue itself, so dedup does not depend on `reimport-scan` keeping tags.
2. **Deployment vs CronJob-from-own-image** (Phase 3): "long-lived backend" points to
   **Deployment**; the chart supports both.
3. **Dedup state** (Phase 2): resolved as stateless. The issue marker is the record, and a
   DefectDojo note links the finding to its issue.
4. **Scope beyond Phase 1**: confirmed, Phase 2 adds GitHub-issue push, Phase 3 adds
   long-lived service, Phase 4 adds SonarQube connector and generalization.
