<div align="center">

# Profile Language Metrics

Generate a GitHub profile-ready SVG showing aggregate source lines by language.

[![GitHub Action](https://img.shields.io/badge/GitHub%20Action-v1-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/RyanVerWey/profile-language-metrics)
[![License: MIT](https://img.shields.io/badge/License-MIT-00B324?style=for-the-badge)](LICENSE)
[![Made by Ryan VerWey](https://img.shields.io/badge/Made%20by-Ryan%20VerWey-111827?style=for-the-badge&logo=github&logoColor=white)](https://github.com/RyanVerWey)

</div>

`profile-language-metrics` is a reusable GitHub Action for profile READMEs. It scans a user's active repositories, estimates non-empty source lines by language, writes a polished SVG, and lets the profile README embed that image directly.

It follows the same general profile-automation pattern as contribution graph generators: run on a schedule, commit the generated SVG, and render it in Markdown.

## Features

- Renders a clean SVG designed for GitHub profile READMEs.
- Displays every detected language that has source lines.
- Shows a total source-line count and active repository count.
- Supports public repositories out of the box.
- Supports private repositories with a PAT while exposing only aggregate metrics.
- Excludes forks, archived repos, disabled repos, profile repos, dependency folders, build outputs, lockfiles, minified files, and binaries.
- Uses dependency-free Python and Git, so no package install step is required.

## Quick Start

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

Run the workflow once manually from the Actions tab to create the SVG immediately.

## Private Repositories

Private repository data can be included, but only as aggregate totals. The generated SVG does not write private repository names, URLs, or per-repo breakdowns.

To include private repositories:

1. Create a fine-grained personal access token with read access to the repositories you want counted.
2. Give it read-only contents access.
3. Save it in the profile repository as a secret named `PROFILE_METRICS_TOKEN`.
4. Use `include_private: "true"` and pass the secret as `token`.

```yaml
      - name: Generate language metrics
        uses: RyanVerWey/profile-language-metrics@v1
        with:
          github_user_name: ${{ github.repository_owner }}
          output_path: assets/language-metrics.svg
          include_private: "true"
          token: ${{ secrets.PROFILE_METRICS_TOKEN }}
```

For profile repos where the secret may not exist, guard the step through a job-level env flag:

```yaml
    env:
      HAS_PROFILE_METRICS_TOKEN: ${{ secrets.PROFILE_METRICS_TOKEN != '' }}

    steps:
      - name: Generate language metrics
        if: env.HAS_PROFILE_METRICS_TOKEN == 'true'
        uses: RyanVerWey/profile-language-metrics@v1
        with:
          github_user_name: ${{ github.repository_owner }}
          output_path: assets/language-metrics.svg
          include_private: "true"
          token: ${{ secrets.PROFILE_METRICS_TOKEN }}
```

## Inputs

| Input | Default | Description |
| --- | --- | --- |
| `github_user_name` | Repository owner | GitHub username to scan. |
| `output_path` | `assets/language-metrics.svg` | Path where the SVG should be written. |
| `token` | Empty | Optional GitHub token. Required when `include_private` is `true`. |
| `include_private` | `false` | Include private repositories as aggregate-only metrics. |
| `exclude_repos` | Empty | Comma-separated repository names to exclude. |
| `title` | `LANGUAGE MIX` | Small label shown above the total line count. |
| `show_private_note` | `true` | Show the private aggregate note when private repos are included. |

## Outputs

| Output | Description |
| --- | --- |
| `svg_path` | Path to the generated SVG. |
| `markdown` | Markdown snippet for embedding the SVG. |

## How Counting Works

The action shallow-clones eligible repositories and counts non-empty lines in recognized source files. It maps languages by file extension and renders only languages that appear in the scan.

This is an estimate, not a compiler-grade metric. It is intended for profile visualization, not billing, compliance, or engineering analytics.

## Privacy Model

- Public-only mode uses public repository metadata and public clones.
- Private mode requires a token supplied by the caller.
- Private repository names are never rendered in the SVG.
- Clone command output is suppressed to avoid leaking private repository paths in logs.
- Git LFS smudge is disabled to avoid downloading large private assets.

## Attribution

Created and maintained by [Ryan VerWey](https://github.com/RyanVerWey), owner of [Echo Effect LLC](https://www.echoeffect.net/).

This project is original work. The scheduled-SVG profile workflow pattern is inspired by the broader GitHub profile README ecosystem, including projects like [`Platane/snk`](https://github.com/Platane/snk). No code from `Platane/snk` is used.

## License

Released under the [MIT License](LICENSE). See [NOTICE.md](NOTICE.md) for attribution details.
