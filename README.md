# Profile Language Metrics

Generate a GitHub profile-ready SVG showing source-line totals by language across a user's active repositories.

It works like the contribution snake pattern: run a scheduled GitHub Action, commit the generated SVG, then embed that SVG in your profile `README.md`.

## What It Shows

- Total non-empty source lines as a large headline number.
- One row for every detected language that has source lines.
- Active public repository count.
- Optional private repository count, shown only as an aggregate.
- Private repository names and links are never written to the SVG.

## Public Repositories Only

Create `.github/workflows/language-metrics.yml` in your profile repository:

```yaml
name: Generate language metrics

on:
  workflow_dispatch:
  schedule:
    - cron: "37 8 * * 1"

permissions:
  contents: write

jobs:
  generate:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout profile repo
        uses: actions/checkout@v7

      - name: Generate language metrics
        uses: RyanVerWey/profile-language-metrics@v1
        with:
          github_user_name: ${{ github.repository_owner }}
          output_path: assets/language-metrics.svg

      - name: Commit updated metrics
        run: |
          if git diff --quiet -- assets/language-metrics.svg; then
            echo "No language metric changes."
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add assets/language-metrics.svg
          git commit -m "Update language metrics"
          git push
```

Then embed the generated SVG in your profile `README.md`:

```md
<img src="./assets/language-metrics.svg" alt="Language metrics" width="100%" />
```

## Include Private Repositories

To include private repositories, create a fine-grained personal access token with read access to the repositories you want counted, then save it as a repository secret named `PROFILE_METRICS_TOKEN`.

Use this action step:

```yaml
      - name: Generate language metrics
        uses: RyanVerWey/profile-language-metrics@v1
        with:
          github_user_name: ${{ github.repository_owner }}
          output_path: assets/language-metrics.svg
          include_private: "true"
          token: ${{ secrets.PROFILE_METRICS_TOKEN }}
```

Private repositories are only represented in aggregate counts and language totals. The generated SVG does not include private repository names, URLs, or per-repo breakdowns.

## Inputs

| Input | Default | Description |
| --- | --- | --- |
| `github_user_name` | repository owner | GitHub username to scan. |
| `output_path` | `assets/language-metrics.svg` | Where to write the generated SVG. |
| `token` | empty | Optional GitHub token. Required for private repositories. |
| `include_private` | `false` | Include private repos as aggregate-only metrics. |
| `exclude_repos` | empty | Comma-separated repository names to exclude. |
| `title` | `LANGUAGE MIX` | Small label above the total line count. |
| `show_private_note` | `true` | Show the private aggregate note when private repos are included. |

## Notes

- Repositories are skipped when they are forks, archived, disabled, or explicitly excluded.
- The user's profile repo and `<username>.github.io` are excluded by default.
- The generator skips common build, dependency, lockfile, binary, and minified files.
- It counts non-empty lines by source file extension, so it is an estimate rather than a compiler-grade metric.
