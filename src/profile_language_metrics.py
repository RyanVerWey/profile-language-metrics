#!/usr/bin/env python3
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from base64 import b64encode
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path


DEFAULT_OUTPUT = "assets/language-metrics.svg"

LANGUAGES = {
    ".astro": ("Astro", "#BC52EE"),
    ".bash": ("Shell", "#89E051"),
    ".bat": ("Batchfile", "#C1F12E"),
    ".c": ("C", "#A8B9CC"),
    ".cc": ("C++", "#00599C"),
    ".clj": ("Clojure", "#DB5855"),
    ".cljs": ("Clojure", "#DB5855"),
    ".coffee": ("CoffeeScript", "#244776"),
    ".cpp": ("C++", "#00599C"),
    ".cs": ("C#", "#239120"),
    ".css": ("CSS", "#1572B6"),
    ".cxx": ("C++", "#00599C"),
    ".dart": ("Dart", "#0175C2"),
    ".ex": ("Elixir", "#6E4A7E"),
    ".exs": ("Elixir", "#6E4A7E"),
    ".fs": ("F#", "#B845FC"),
    ".fsx": ("F#", "#B845FC"),
    ".go": ("Go", "#00ADD8"),
    ".graphql": ("GraphQL", "#E10098"),
    ".groovy": ("Groovy", "#4298B8"),
    ".h": ("C/C++ Header", "#A8B9CC"),
    ".hpp": ("C++ Header", "#00599C"),
    ".html": ("HTML", "#E34F26"),
    ".java": ("Java", "#B07219"),
    ".jl": ("Julia", "#A270BA"),
    ".js": ("JavaScript", "#F7DF1E"),
    ".jsx": ("JavaScript", "#F7DF1E"),
    ".kt": ("Kotlin", "#A97BFF"),
    ".kts": ("Kotlin", "#A97BFF"),
    ".less": ("Less", "#1D365D"),
    ".lua": ("Lua", "#000080"),
    ".m": ("Objective-C", "#438EFF"),
    ".mm": ("Objective-C++", "#6866FB"),
    ".mdx": ("MDX", "#F9AC00"),
    ".mjs": ("JavaScript", "#F7DF1E"),
    ".php": ("PHP", "#777BB4"),
    ".pl": ("Perl", "#0298C3"),
    ".pm": ("Perl", "#0298C3"),
    ".ps1": ("PowerShell", "#012456"),
    ".py": ("Python", "#3776AB"),
    ".r": ("R", "#276DC3"),
    ".rb": ("Ruby", "#CC342D"),
    ".rs": ("Rust", "#DEA584"),
    ".sass": ("Sass", "#CF649A"),
    ".scala": ("Scala", "#DC322F"),
    ".scss": ("Sass", "#CF649A"),
    ".sh": ("Shell", "#89E051"),
    ".sol": ("Solidity", "#363636"),
    ".sql": ("SQL", "#336791"),
    ".svelte": ("Svelte", "#FF3E00"),
    ".swift": ("Swift", "#FA7343"),
    ".toml": ("TOML", "#9C4221"),
    ".ts": ("TypeScript", "#3178C6"),
    ".tsx": ("TypeScript", "#3178C6"),
    ".vue": ("Vue", "#41B883"),
    ".yaml": ("YAML", "#CB171E"),
    ".yml": ("YAML", "#CB171E"),
    ".zig": ("Zig", "#F7A41D"),
}

IGNORED_DIRS = {
    ".astro",
    ".git",
    ".github",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".turbo",
    ".vercel",
    "__pycache__",
    "bin",
    "bower_components",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "obj",
    "out",
    "target",
    "vendor",
}

IGNORED_FILES = {
    "bun.lockb",
    "composer.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
}


def env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def github_token():
    return (
        os.environ.get("LANGUAGE_METRICS_TOKEN")
        or os.environ.get("PROFILE_METRICS_TOKEN")
        or os.environ.get("GH_TOKEN")
    )


def owner_name():
    explicit = os.environ.get("LANGUAGE_METRICS_OWNER", "").strip()
    if explicit:
        return explicit
    return os.environ.get("GITHUB_REPOSITORY_OWNER", "").strip()


def output_path():
    return Path(os.environ.get("LANGUAGE_METRICS_OUTPUT") or DEFAULT_OUTPUT)


def excluded_repo_names(owner):
    names = {owner, f"{owner}.github.io"}
    raw = os.environ.get("LANGUAGE_METRICS_EXCLUDED_REPOS", "")
    for item in raw.split(","):
        item = item.strip()
        if item:
            names.add(item)
    return names


def github_api(path):
    token = github_token()
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "profile-language-metrics")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_repositories(owner, include_private):
    if include_private and not github_token():
        raise SystemExit("include_private=true requires a token with access to the private repositories.")

    repos = []
    page = 1
    while True:
        if include_private:
            path = f"/user/repos?visibility=all&affiliation=owner&per_page=100&page={page}&sort=updated"
        else:
            encoded_owner = urllib.parse.quote(owner, safe="")
            path = f"/users/{encoded_owner}/repos?per_page=100&page={page}&type=owner&sort=updated"
        batch = github_api(path)
        if not batch:
            break
        repos.extend(batch)
        page += 1

    excluded = excluded_repo_names(owner)
    return [
        repo
        for repo in repos
        if repo.get("owner", {}).get("login", "").lower() == owner.lower()
        and not repo.get("fork")
        and not repo.get("archived")
        and not repo.get("disabled")
        and repo.get("name") not in excluded
    ]


def is_binary(path):
    try:
        with open(path, "rb") as handle:
            return b"\0" in handle.read(2048)
    except OSError:
        return True


def should_skip_file(path):
    name = path.name.lower()
    if name in IGNORED_FILES:
        return True
    if name.endswith(".min.js") or name.endswith(".min.css"):
        return True
    return False


def count_source_lines(path):
    if should_skip_file(path) or is_binary(path):
        return 0
    count = 0
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                if line.strip():
                    count += 1
    except OSError:
        return 0
    return count


def language_for(path):
    suffix = path.suffix.lower()
    return LANGUAGES.get(suffix)


def clone_repository(repo, workspace):
    repo_path = workspace / repo["name"]
    command = ["git"]
    token = github_token()
    if token:
        basic_token = b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        command.extend(["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {basic_token}"])
    command.extend(["clone", "--depth", "1", "--quiet", repo["clone_url"], str(repo_path)])
    clone_env = os.environ.copy()
    clone_env["GIT_LFS_SKIP_SMUDGE"] = "1"
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=clone_env)
    return repo_path


def collect_lines(repo, workspace):
    repo_path = clone_repository(repo, workspace)
    totals = Counter()
    for path in repo_path.rglob("*"):
        if not path.is_file():
            continue
        relative_parts = set(path.relative_to(repo_path).parts)
        if relative_parts & IGNORED_DIRS:
            continue
        language = language_for(path)
        if not language:
            continue
        totals[language[0]] += count_source_lines(path)
    return totals


def format_number(value):
    return f"{value:,}"


def language_colors():
    colors = {}
    for _, (name, color) in LANGUAGES.items():
        colors.setdefault(name, color)
    return colors


def render_svg(totals, public_repo_count, private_repo_count, out_path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total_lines = sum(totals.values())
    rows_data = [(language, lines) for language, lines in totals.most_common() if lines > 0]
    colors = language_colors()

    width = 980
    row_height = 44
    top_padding = 170
    bottom_padding = 28
    height = top_padding + len(rows_data) * row_height + bottom_padding
    chart_x = 44
    chart_y = 118
    chart_w = width - 88
    chart_h = 26

    segments = []
    cursor = chart_x
    for index, (language, lines) in enumerate(rows_data):
        ratio = lines / total_lines if total_lines else 0
        seg_w = max(2, chart_w * ratio)
        if index == len(rows_data) - 1:
            seg_w = chart_x + chart_w - cursor
        segments.append(
            f'<rect x="{cursor:.2f}" y="{chart_y}" width="{seg_w:.2f}" height="{chart_h}" '
            f'rx="6" fill="{colors.get(language, "#94A3B8")}"/>'
        )
        cursor += seg_w

    rows = []
    start_y = 184
    largest = rows_data[0][1] if rows_data else 0
    for index, (language, lines) in enumerate(rows_data):
        y = start_y + index * row_height
        bar_w = max(2, 410 * (lines / largest)) if largest else 0
        color = colors.get(language, "#94A3B8")
        rows.append(
            f'<circle cx="58" cy="{y - 6}" r="7" fill="{color}"/>'
            f'<text x="78" y="{y}" class="label">{escape(language)}</text>'
            f'<text x="332" y="{y}" class="value">{format_number(lines)} lines</text>'
            f'<rect x="510" y="{y - 18}" width="410" height="16" rx="8" fill="#1E293B"/>'
            f'<rect x="510" y="{y - 18}" width="{bar_w:.2f}" height="16" rx="8" fill="{color}"/>'
        )

    title = escape(os.environ.get("LANGUAGE_METRICS_TITLE") or "LANGUAGE MIX")
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    repo_summary = (
        f"{public_repo_count} public + {private_repo_count} private active repos"
        if private_repo_count
        else f"{public_repo_count} public active repos"
    )
    private_note = ""
    if private_repo_count and env_bool("LANGUAGE_METRICS_SHOW_PRIVATE_NOTE", True):
        private_note = (
            f'<text x="{width - 44}" y="94" class="meta" text-anchor="end">'
            f'private repos shown as aggregate only - updated {updated}</text>'
        )
    else:
        private_note = f'<text x="{width - 44}" y="94" class="meta" text-anchor="end">updated {updated}</text>'

    svg = f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc">
  <title id="title">GitHub profile language metrics</title>
  <desc id="desc">Non-empty source lines by programming language across active repositories. Private repositories are included only as aggregate counts when enabled.</desc>
  <defs>
    <linearGradient id="panel" x1="0" y1="0" x2="{width}" y2="{height}" gradientUnits="userSpaceOnUse">
      <stop stop-color="#07130D"/>
      <stop offset="0.55" stop-color="#0F172A"/>
      <stop offset="1" stop-color="#06120A"/>
    </linearGradient>
    <style>
      .eyebrow {{ fill: #94A3B8; font: 600 14px 'Segoe UI', Arial, sans-serif; letter-spacing: 1.6px; }}
      .title {{ fill: #F8FAFC; font: 800 34px 'Segoe UI', Arial, sans-serif; }}
      .meta {{ fill: #CBD5E1; font: 500 15px 'Segoe UI', Arial, sans-serif; }}
      .label {{ fill: #F8FAFC; font: 700 18px 'Segoe UI', Arial, sans-serif; }}
      .value {{ fill: #CBD5E1; font: 600 16px 'Segoe UI', Arial, sans-serif; }}
    </style>
  </defs>
  <rect width="{width}" height="{height}" rx="24" fill="url(#panel)"/>
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="23" stroke="#334155"/>
  <text x="44" y="48" class="eyebrow">{title}</text>
  <text x="44" y="88" class="title">{format_number(total_lines)}</text>
  <text x="{width - 44}" y="72" class="meta" text-anchor="end">{repo_summary}</text>
  {private_note}
  <rect x="{chart_x}" y="{chart_y}" width="{chart_w}" height="{chart_h}" rx="8" fill="#1E293B"/>
  {''.join(segments)}
  {''.join(rows)}
</svg>
"""
    out_path.write_text(svg, encoding="utf-8")


def main():
    owner = owner_name()
    if not owner:
        raise SystemExit("Set github_user_name or run inside GitHub Actions with GITHUB_REPOSITORY_OWNER.")

    include_private = env_bool("LANGUAGE_METRICS_INCLUDE_PRIVATE", False)
    repos = fetch_repositories(owner, include_private)
    public_repo_count = sum(1 for repo in repos if not repo.get("private"))
    private_repo_count = sum(1 for repo in repos if repo.get("private"))

    totals = Counter()
    with tempfile.TemporaryDirectory(prefix="profile-language-metrics-") as temp:
        workspace = Path(temp)
        for repo in repos:
            try:
                totals.update(collect_lines(repo, workspace))
            except subprocess.CalledProcessError:
                visibility = "private" if repo.get("private") else "public"
                print(f"Skipping one {visibility} repository: clone failed")

    render_svg(totals, public_repo_count, private_repo_count, output_path())
    print(f"Wrote {output_path()}")


if __name__ == "__main__":
    main()
