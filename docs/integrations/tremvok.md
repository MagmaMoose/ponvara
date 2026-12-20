# Tremvok

<!-- sources: .github/workflows/docs.yml, .docs-site/wrangler.toml, mkdocs.yml, capability.json -->

[Tremvok](https://github.com/MagmaMoose/tremvok) deploys and publishes. Ponvara uses one part of
it: the `cloudflare-docs` target, which builds this documentation site, checks it, and publishes
it with the capability declaration. Tremvok doesn't deploy Ponvara itself; the Helm chart is
installed separately (see the [Helm chart](../reference/deployment.md) reference).

Counterpart page: [Ponvara, from Tremvok's side](https://docs.magmamoose.com/tremvok/integrations/ponvara/).

## What crosses the boundary

`.github/workflows/docs.yml` calls the Tremvok action, pinned by commit:

```yaml
- uses: MagmaMoose/tremvok@67ac30cf940e2351c1e52b29f5b53625f7a4a0f0 # v2.20.3
  with:
    target: cloudflare-docs
    checkout: 'false'
    mode: auto
    cloudflare-config: .docs-site/wrangler.toml
    cloudflare-docs-host: docs.magmamoose.com
    cloudflare-docs-index-bucket: magmamoose-docs-index
    cloudflare-docs-require-access: 'False'
    pr-comment: 'false'
    cloudflare-api-token: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    cloudflare-account-id: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
```

| Ponvara provides | Tremvok does with it |
| --- | --- |
| `docs/`, `mkdocs.yml`, `mkdocs.base.yml` | builds the site with `mkdocs build --strict` (the `docs` dependency group in `pyproject.toml`) |
| `.markdownlint.jsonc`, `README.md` | runs markdownlint over `docs/` and the README, and its own repository-shape checks |
| `.docs-site/wrangler.toml` | deploys the site to the Worker `docs-ponvara`, served at `https://docs.magmamoose.com/ponvara/` through the docs router |
| the built pages | writes `index/ponvara.json` to the `magmamoose-docs-index` bucket, the corpus the Magma Moose docs MCP searches |
| `capability.json` | validates it against the capability schema, then writes `capability/ponvara.json` to the same bucket for the MCP's `find_capability` |

With `mode: auto`, a pull request only builds and checks: nothing is published. A push to `main`
publishes. The workflow runs only when docs files, the README, the lint or site config, or the
workflow itself change.

## When one side is missing or fails

- **The build or lint fails:** the `Build and publish` check is red and nothing is published. The
  live site keeps the previous version.
- **`capability.json` doesn't match the schema:** the run fails, including on a pull request. An
  absent file isn't an error; the MCP then just has no capabilities for Ponvara.
- **No Tremvok:** the site isn't built or published. Ponvara itself runs the same.

The workflow file is provisioned by [Caldrith](caldrith.md), so change it in `MagmaMoose/admin`,
not here.
