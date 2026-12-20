# Draventis

<!-- sources: src/ponvara/push_issues.py, src/ponvara/defectdojo.py -->

[Draventis](https://github.com/MagmaMoose/draventis) runs scheduled dynamic scans (DAST) of
deployed sites with ZAP and Nuclei. Both have native DefectDojo parsers, so Draventis imports its
reports into DefectDojo itself and doesn't go through Ponvara. The link is one way and indirect:
Ponvara's issue push can turn Draventis findings into GitHub issues.

Counterpart page: [Ponvara, from Draventis's side](https://docs.magmamoose.com/draventis/integrations/ponvara/).

## What crosses the boundary

The middle hop is DefectDojo. Draventis writes, Ponvara reads:

| Draventis writes (per target) | Value |
| --- | --- |
| endpoint | `POST /api/v2/reimport-scan/` |
| product | the target's `product`, else its `name` |
| engagement | `engagement_prefix` plus the target's name, default `DAST - <name>` |
| finding tags | `defectdojo.tags`, default `dast` |

`ponvara push-issues` then reads every product. A Draventis product becomes issues only when its
name resolves to a repository: either it's `owner/repo`, or `ISSUES_PRODUCT_MAP` maps it to one.
A target named `my-site` with no `product` resolves to nothing and is left alone.

## Wire them together

Give the Draventis target the repository that serves the site as its product:

```yaml
# Draventis targets file
targets:
  - name: my-site
    url: https://my-site.example.com
    product: my-org/my-site
    policy: baseline
    schedule: nightly
```

Or keep the product name and map it on Ponvara's side:

```yaml
# Ponvara Helm values
issues:
  enabled: true
  productMap: "my-site = my-org/my-site"
```

Every finding Draventis imports then follows the usual rules: at `issues.minSeverity` or worse,
active, not a false positive or risk accepted, within the caps. See
[File issues for findings](../guides/file-issues-for-findings.md).

## When one side is missing or fails

- **No Ponvara:** Draventis findings still land in DefectDojo. No issue is filed.
- **No Draventis:** Ponvara files issues from the other products as usual.
- **A Draventis import fails:** DefectDojo keeps the previous report's findings, and Ponvara
  works from those.
- **One product for several sources:** if a Draventis target's `product` is the same
  `owner/repo` that `ponvara sync-github` uses, both sources share the product, and the issue
  push files for findings from either one.
