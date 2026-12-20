# Diatreme

<!-- sources: src/ponvara/sync.py, src/ponvara/push_issues.py, .github/workflows/release.yml,
     docker-bake.hcl, Dockerfile -->

[Diatreme](https://github.com/MagmaMoose/diatreme) versions and releases repositories and builds
their container images. It meets Ponvara twice: its image scans reach DefectDojo through
Ponvara's Dependency-Track sync, and it builds and releases Ponvara's own image.

Counterpart page: [Ponvara, from Diatreme's side](https://docs.magmamoose.com/diatreme/integrations/ponvara/).

## Image findings: Diatreme to Dependency-Track to Ponvara

With `image-scan: 'true'` in `mode: release`, Diatreme scans the released image and sends two
things:

| Diatreme writes | Where | Name |
| --- | --- | --- |
| the image's CycloneDX SBOM | Dependency-Track | project `dependency-track-project-name`, default `<image path> (image)` such as `magmamoose/ponvara (image)`; version the release tag; tags `repo:<name>` and `sbom:image` |
| the image's Trivy findings | DefectDojo, directly | product `defectdojo-product-name`, engagement `defectdojo-engagement-name` (default `Diatreme image scan`) |

`ponvara sync` then reimports the Dependency-Track project into a DefectDojo product with the
same name, `magmamoose/ponvara (image)`, under `DD_PRODUCT_TYPE` and `DD_ENGAGEMENT`. Ponvara
reads only the project's name and UUID. It doesn't read the `repo:<name>` tag, so it can't tell
which repository an image project belongs to.

Neither product name is `owner/repo`, so `ponvara push-issues` files nothing for them until you
map them:

```text
ISSUES_PRODUCT_MAP="magmamoose/ponvara (image) = MagmaMoose/ponvara; ponvara = MagmaMoose/ponvara"
```

The second entry covers the Trivy import when the release workflow passes the bare repository
name as `defectdojo-product-name`, as the org's release workflow does.

## Ponvara's own image

This repository's `release.yml` (provisioned by [Caldrith](caldrith.md)) runs Diatreme:

| Event | Diatreme step | Result |
| --- | --- | --- |
| pull request | `mode: ci`, `image_name: ponvara` | builds the image from `docker-bake.hcl` and pushes `pr-<N>` to GHCR; reports the `diatreme` check |
| push to `main` | `mode: release`, `versioning-tool: gitversion`, `image-scan: 'true'` | tags a release (`vX.Y.Z`), publishes `ghcr.io/magmamoose/ponvara` for `linux/amd64` and `linux/arm64`, and ships the image's SBOM and Trivy findings as above |

So Ponvara's own image findings come back through Ponvara: its SBOM lands in Dependency-Track as
`magmamoose/ponvara (image)`, and the next `ponvara sync` reimports it.

The release workflow ignores pushes that only change Markdown, `docs/**` or `mkdocs.yml`, so a
docs change doesn't cut a release. The Helm chart isn't published by this workflow: install it
from a checkout and set `image.tag` to a release tag.

## When one side is missing or fails

- **No Diatreme image scan:** no image SBOM reaches Dependency-Track, so Ponvara has nothing to
  sync for the image. Chargate's source SBOM still covers declared dependencies, but not the
  base image's packages.
- **No Ponvara:** the image SBOM sits in Dependency-Track and never reaches DefectDojo. The Trivy
  import still does, since Diatreme sends it directly.
- **Diatreme's Dependency-Track upload fails:** Ponvara keeps reimporting whatever
  Dependency-Track already holds for the project.
- **Several versions:** each release tag is a separate Dependency-Track project version, and
  Ponvara reimports every active one into the same DefectDojo product and engagement.
