# Quickstart

<!-- sources: src/ponvara/__main__.py, charts/ponvara, src/ponvara/sync.py -->

Get a Dependency-Track to DefectDojo sync running in about 5 minutes. You'll install the Helm
chart, start one run by hand, and see each Dependency-Track project appear as a
[product](../glossary.md#product) in DefectDojo.

## What you'll need

- A running Dependency-Track instance with at least one project
- A running DefectDojo instance with an API token for a service user
- A Kubernetes cluster with the Helm chart installed (or Python 3.11+ for running locally)

## Step 1: Provision the DefectDojo token

If you don't already have one:

1. Create a dedicated DefectDojo user for Ponvara, allowed to create products and engagements and to
   import scans.
2. Copy that user's API v2 key.
3. Store it in OCI Vault under the key `ponvara-dd-token`.

## Step 2: Install via Helm

The chart is not published to a Helm repository, so install it from a checkout:

```bash
git clone https://github.com/MagmaMoose/ponvara
cd ponvara

helm install ponvara charts/ponvara \
  --namespace security \
  --create-namespace \
  --set image.tag=vX.Y.Z \
  --set defectDojo.url=https://defectdojo.example.com \
  --set dependencyTrack.url=https://dtrack.example.com
```

Set `image.tag` to a published release tag; the chart's default (its `appVersion`) is not one. The
chart assumes your OCI Vault keys are provisioned. If they're not, the ExternalSecret cannot create
the Secret and the job's pods fail to start.

## Step 3: Verify

Start a run now instead of waiting for the hourly schedule, then read its log:

```bash
kubectl create job --from=cronjob/ponvara ponvara-first-run -n security
kubectl logs -n security job/ponvara-first-run --follow
```

You should see lines like:

```text
ponvara: found 2 active Dependency-Track project(s)
ponvara: [my-service (1.4.0)] imported into DefectDojo
ponvara: [my-library] imported into DefectDojo
ponvara: done: 2 synced, 0 skipped
```

Then check DefectDojo: a new product should have appeared for each Dependency-Track project, with
findings reimported.

## What happens next

- The Dependency-Track sync runs **hourly**. Each run reimports the latest findings from Dependency-Track.
- Findings are deduplicated by DefectDojo's `reimport-scan` endpoint, so re-runs don't create duplicates.

## If it doesn't work

- **The pod never starts:** an OCI Vault key is missing, so the Secret doesn't exist. Check
  `kubectl get externalsecret -n security`.
- **The log says `... is empty; aborting`:** a token didn't reach the pod.
- **No findings in DefectDojo:** check that Dependency-Track has active projects with findings,
  and that `defectDojo.url` is reachable from the cluster.

Each case, with the exact messages, is in [Troubleshooting](../operations/troubleshooting.md).

## Next

- Pull GitHub's alerts in too: [Sync GitHub Advanced Security](../guides/sync-github-advanced-security.md).
- Turn findings into assigned issues: [File issues for findings](../guides/file-issues-for-findings.md).
- Sign in to GitHub as an App instead of with tokens:
  [Sign in as the GitHub App](../reference/deployment.md#sign-in-as-the-github-app).
- Every setting: [Configuration](../reference/configuration.md) and
  [Helm chart](../reference/deployment.md).
