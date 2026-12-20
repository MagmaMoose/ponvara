# Caldrith

<!-- sources: .github/workflows/security.yml, .github/workflows/quality.yml,
     .github/workflows/release.yml, .github/workflows/docs.yml, mkdocs.base.yml,
     .markdownlint.jsonc, .docs-site/wrangler.toml -->

[Caldrith](https://github.com/MagmaMoose/caldrith) is a GitHub App that applies repository
settings and files declared in the org's admin repository (`MagmaMoose/admin`,
`.github/settings.yml`). It has no runtime link to Ponvara: it never sees a finding. What it
does is provision the files that build, check, release and publish this repository.

Counterpart page: [Ponvara, from Caldrith's side](https://docs.magmamoose.com/caldrith/integrations/ponvara/).

## What Caldrith provisions here

Each of these files says at the top that it's provisioned by Caldrith from `MagmaMoose/admin`:

| File | What it runs | Check or output |
| --- | --- | --- |
| `.github/workflows/security.yml` | [Chargate](chargate.md) on pull requests, and an SBOM-only Chargate job on pushes to `main` | `chargate` |
| `.github/workflows/quality.yml` | [Brimyr](brimyr.md) patch coverage on pull requests | `brimyr` |
| `.github/workflows/release.yml` | [Diatreme](diatreme.md): image build on pull requests, release and image scan on `main` | `diatreme` |
| `.github/workflows/docs.yml` | [Tremvok](tremvok.md) `target: cloudflare-docs`: builds, lints and publishes this site | `Build and publish` |
| `mkdocs.base.yml` | the shared MkDocs theme, Markdown extensions and `site_url` | inherited by `mkdocs.yml` |
| `.markdownlint.jsonc` | the shared Markdown lint rules | used by the docs workflow |
| `.docs-site/wrangler.toml`, `.docs-site/index.js` | the docs site's Cloudflare Worker, reached only through the docs router | used by the docs workflow |

Changes arrive as commits titled `chore: provision required workflows (caldrith)` from
`caldrith[bot]`, either through Caldrith's managed pull request or straight to `main`, depending
on the admin repository's `files_strategy`.

## What this means for you

- **Don't edit these files here.** A local edit is put back on the next reconcile. Change the
  source in `MagmaMoose/admin` instead.
- **Don't add `plugins:` or `markdown_extensions:` to `mkdocs.yml`.** MkDocs replaces lists when
  it merges, so a repository's own list drops every shared entry. `mkdocs.yml` here sets only the
  site name, description, repository links and nav.
- Ponvara's own code (`src/`, `charts/`, `Dockerfile`) and `.github/dependabot.yml` aren't
  provisioned; you change them with a normal pull request.

## When one side is missing or fails

- **No Caldrith:** the files stay as they are; nothing updates them. Ponvara runs the same.
- **A provisioned workflow breaks:** the check it owns goes red on every pull request until the
  source in `MagmaMoose/admin` is fixed. Fixing it here is reverted.
