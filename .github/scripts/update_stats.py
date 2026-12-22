"""Updates assets/stats.svg with live GitHub metrics in Watcher Terminal style.

Zero external dependencies (stdlib only). Uses:
- https://github.com/users/<user>/contributions for total 12m contributions
  (includes private contributions if enabled on the user's profile).
- GitHub REST API for public repositories, stars, and language breakdown.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "DaDoro")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "stats.svg"


def http_get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    headers = {
        "User-Agent": "dadoro-profile-stats",
        "Accept": accept,
    }
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def fetch_contributions(username: str) -> int:
    html = http_get(f"https://github.com/users/{username}/contributions", accept="text/html").decode("utf-8", errors="ignore")
    m = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html)
    if not m:
        raise RuntimeError("Could not parse contribution total from GitHub profile HTML")
    return int(m.group(1).replace(",", ""))


def fetch_repo_stats(username: str) -> tuple[int, int, int, int, list[tuple[str, float]]]:
    raw = http_get(f"https://api.github.com/users/{username}/repos?per_page=100&type=owner")
    repos = json.loads(raw.decode("utf-8"))
    total_repos = len(repos)
    forks = sum(1 for r in repos if r.get("fork"))
    sources = total_repos - forks
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos)

    lang_bytes: dict[str, int] = {}
    for r in repos:
        if r.get("fork"):
            continue
        lang_url = r.get("languages_url")
        if not lang_url:
            continue
        data = json.loads(http_get(lang_url).decode("utf-8"))
        for lang, size in data.items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + int(size)

    total_bytes = sum(lang_bytes.values()) or 1
    ordered = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top = ordered[:3]
    other_bytes = sum(v for _, v in ordered[3:])

    langs: list[tuple[str, float]] = [(name, round(size / total_bytes * 100.0, 1)) for name, size in top]
    if other_bytes > 0:
        other_pct = round(max(0.0, 100.0 - sum(p for _, p in langs)), 1)
        langs.append(("Other", other_pct))
    return total_repos, sources, forks, stars, langs


def corner_brackets(width: int, height: int, pad: int = 18, arm: int = 12, color: str = "#3f3f46") -> str:
    x1, y1, x2, y2 = pad, pad, width - pad, height - pad
    d = (
        f"M{x1},{y1 + arm} V{y1} H{x1 + arm} "
        f"M{x2 - arm},{y1} H{x2} V{y1 + arm} "
        f"M{x1},{y2 - arm} V{y2} H{x1 + arm} "
        f"M{x2 - arm},{y2} H{x2} V{y2 - arm}"
    )
    return f'<path d="{d}" stroke="{color}" stroke-width="1.2" fill="none"/>'


def xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_svg(
    contributions: int,
    total_repos: int,
    sources: int,
    forks: int,
    stars: int,
    langs: list[tuple[str, float]],
) -> str:
    w, h = 880, 152
    lang_rows = []
    y0 = 70
    for i, (name, pct) in enumerate(langs):
        y = y0 + i * 19
        total_blocks = 20
        filled = max(1, round(pct / 100.0 * total_blocks))
        seg_rects = []
        for s in range(total_blocks):
            sx = 594 + s * 9.5
            fill_col = "#e5e5e5" if s < filled else "#1c1c1c"
            seg_rects.append(f'<rect x="{sx:.1f}" y="{y - 8.5:.1f}" width="6.5" height="9.5" fill="{fill_col}"/>')
        safe_name = xml_escape(f"{name:<11}")
        lang_rows.append(
            f'<text x="448" y="{y}" class="mono" font-size="11" fill="#a3a3a3">{safe_name}</text>'
            f'<text x="536" y="{y}" class="mono" font-size="11" fill="#52525b">{pct:>4.1f}%</text>'
            + "".join(seg_rects)
        )

    repo_meta = f"[{sources} src · {forks} fork]" if forks else f"[{sources} public]"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">\n'
        f"  <style>\n"
        f"    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}\n"
        f"  </style>\n"
        f'  <rect width="{w}" height="{h}" fill="#000000"/>\n'
        f"  {corner_brackets(w, h, pad=18, arm=12, color='#3f3f46')}\n\n"
        f'  <text x="40" y="42" class="mono" font-size="10.5" fill="#71717a">&gt; telemetry // 12m</text>\n'
        f'  <text x="840" y="42" class="mono" font-size="10.5" fill="#3f3f46" text-anchor="end">[status: live]</text>\n\n'
        f'  <g class="mono" font-size="11.5">\n'
        f'    <text x="40" y="74" fill="#52525b">contributions</text>\n'
        f'    <text x="172" y="74" fill="#ffffff" font-weight="600">{contributions:,}</text>\n'
        f'    <text x="230" y="74" fill="#3f3f46">[pub + priv]</text>\n\n'
        f'    <text x="40" y="99" fill="#52525b">repositories</text>\n'
        f'    <text x="172" y="99" fill="#e5e5e5" font-weight="600">{total_repos}</text>\n'
        f'    <text x="230" y="99" fill="#3f3f46">{repo_meta}</text>\n\n'
        f'    <text x="40" y="124" fill="#52525b">stars</text>\n'
        f'    <text x="172" y="124" fill="#e5e5e5" font-weight="600">{stars}</text>\n'
        f'    <text x="230" y="124" fill="#3f3f46">[total]</text>\n'
        f"  </g>\n\n"
        f'  <line x1="412" y1="54" x2="412" y2="128" stroke="#1f1f1f" stroke-width="1" stroke-dasharray="2 3"/>\n\n'
        f'  {"".join(lang_rows)}\n'
        f"</svg>\n"
    )


def main() -> None:
    contributions = fetch_contributions(USERNAME)
    total_repos, sources, forks, stars, langs = fetch_repo_stats(USERNAME)
    svg = render_svg(contributions, total_repos, sources, forks, stars, langs)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Updated {OUT_PATH}: {contributions} contribs, {total_repos} repos, {stars} stars, langs={langs}")


if __name__ == "__main__":
    main()
