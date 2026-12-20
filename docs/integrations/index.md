# Integrations

<!-- sources: src/ponvara/sync.py, src/ponvara/sync_github.py, src/ponvara/push_issues.py,
     .github/workflows/security.yml, .github/workflows/release.yml,
     .github/workflows/quality.yml, .github/workflows/docs.yml -->

Ponvara is one of eight Magma Moose tools. The others scan, gate, release, deploy and fix;
Ponvara moves the findings between them. It never calls another Magma Moose tool directly.
Every link below goes through a shared system: Dependency-Track, DefectDojo, GitHub code
scanning or a GitHub issue. The suite's hub is [docs.magmamoose.com](https://docs.magmamoose.com/).

```mermaid
flowchart LR
    subgraph findings[How findings flow]
        CH[Chargate] -->|"source SBOM, project owner/repo"| DT[(Dependency-Track)]
        CH -->|"SARIF, product = repo name, engagement ci"| DD[(DefectDojo)]
        CH -->|"SARIF upload to code scanning"| GH[(GitHub code scanning)]
        DI[Diatreme] -->|"image SBOM, project 'owner/image (image)'"| DT
        DI -->|"Trivy findings, engagement 'Diatreme image scan'"| DD
        DR[Draventis] -->|"ZAP and Nuclei reports, engagement 'DAST - target'"| DD
        DT -->|"FPF export, ponvara sync"| P[Ponvara]
        GH -->|"SARIF and alerts, ponvara sync-github"| P
        P -->|"reimport-scan"| DD
        DD -->|"open findings, ponvara push-issues"| P
        P -->|"issue: label ponvara, ponvara:sla marker, assigned"| NI[Nievah]
    end
    subgraph repo[How this repository is built]
        CA[Caldrith] -.->|"provisions workflows and docs config"| PR[ponvara repo]
        BR[Brimyr] -.->|"check brimyr on pull requests"| PR
        CH -.->|"check chargate on pull requests"| PR
        DI -.->|"builds and releases ghcr.io/magmamoose/ponvara"| PR
        TR[Tremvok] -.->|"builds and publishes these docs"| PR
    end
```

Solid arrows are findings at run time. Dotted arrows are how this repository is built, checked
and published.

## One page per tool

| Tool | What it does | How it meets Ponvara |
| --- | --- | --- |
| [Chargate](chargate.md) | security gate on pull requests | its source SBOM reaches DefectDojo through Ponvara's Dependency-Track sync; its SARIF can reach it through `sync-github`; its findings can become Ponvara issues |
| [Diatreme](diatreme.md) | releases and image builds | its image SBOM reaches DefectDojo through Ponvara; it builds and releases Ponvara's own image |
| [Draventis](draventis.md) | scheduled DAST | imports into DefectDojo itself; Ponvara files issues for its findings |
| [Nievah](nievah.md) | agent that fixes issues | takes the issues Ponvara files and holds the fix to the finding's SLA |
| [Caldrith](caldrith.md) | configuration as code for repositories | provisions Ponvara's workflows, docs config and lint config |
| [Tremvok](tremvok.md) | deploys and docs publishing | builds, checks and publishes this site and `capability.json` |
| [Brimyr](brimyr.md) | patch coverage gate | gates Ponvara's own pull requests; nothing it reports reaches Ponvara |

## Which findings Ponvara files issues for

`ponvara push-issues` files only for DefectDojo products whose name is `owner/repo`, or that
`ISSUES_PRODUCT_MAP` maps to one. Here's what each source produces by default:

| Source | DefectDojo product | Files automatically? |
| --- | --- | --- |
| Ponvara `sync-github` | `owner/repo` | yes |
| Ponvara `sync`, Chargate's source SBOM | `owner/repo` (Chargate names the project `github.repository`) | yes |
| Ponvara `sync`, Diatreme's image SBOM | `owner/image (image)` | no, map it |
| Chargate's SARIF import | the bare repository name, such as `ponvara` | no, map it |
| Diatreme's Trivy import | whatever the calling workflow passes; the org's release workflow passes the bare repository name | no, map it |
| Draventis | the target's `product`, else its `name` | only if you set `product: owner/repo` |

One map can cover them all for a repository:

```text
ponvara = MagmaMoose/ponvara; magmamoose/ponvara (image) = MagmaMoose/ponvara
```

## Outside the suite

Ponvara also depends on two servers that aren't Magma Moose tools: DefectDojo, where every
finding lands, and Dependency-Track, which holds the SBOMs. Both are self-hosted. See the
[Glossary](../glossary.md) for what each one is and [Architecture](../architecture/overview.md)
for how Ponvara talks to them.
