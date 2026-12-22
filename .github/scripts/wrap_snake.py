"""Wraps Platane/snk's generated SVG inside DaDoro's Watcher Terminal frame.

Preserves all real animated CSS keyframes while giving the snake grid:
- Solid #000000 card background matching assets/header.svg & assets/stats.svg
- Corner L-brackets
- Monospace header (> signal_grid // activity) and live 12m commit count
- Crisp square cells and square snake segments (rx="0")
- Hidden default bottom progress bar
- Clean monochrome legend (less ... more)
"""

from __future__ import annotations

import os
import re
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "DaDoro")
PALETTE = ("#111111", "#262626", "#525252", "#a3a3a3", "#ffffff")


def fetch_contributions_label(username: str) -> str:
    try:
        req = urllib.request.Request(
            f"https://github.com/users/{username}/contributions",
            headers={"User-Agent": "dadoro-profile-snake", "Accept": "text/html"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        m = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html)
        if m:
            return f"[{m.group(1)} commits]"
    except Exception:
        pass
    return "[live]"


def corner_brackets(width: int, height: int, pad: int = 18, arm: int = 12, color: str = "#3f3f46") -> str:
    x1, y1, x2, y2 = pad, pad, width - pad, height - pad
    d = (
        f"M{x1},{y1 + arm} V{y1} H{x1 + arm} "
        f"M{x2 - arm},{y1} H{x2} V{y1 + arm} "
        f"M{x1},{y2 - arm} V{y2} H{x1 + arm} "
        f"M{x2 - arm},{y2} H{x2} V{y2 - arm}"
    )
    return f'<path d="{d}" stroke="{color}" stroke-width="1.2" fill="none"/>'


def wrap_svg(raw_svg: str, right_label: str) -> str:
    # Extract inner content between root <svg ...> and closing </svg>
    m = re.search(r"<svg[^>]*>(.*)</svg>", raw_svg, flags=re.DOTALL)
    if not m:
        raise ValueError("Input is not a valid SVG document")
    inner = m.group(1)

    # Remove the default horizontal progress bar rects (class="u ...")
    inner = re.sub(r'<rect\s+class="u\s+[^"]*"[^>]*/>', "", inner)

    # Make contribution cells & snake segments razor-sharp squares matching Watcher style
    inner = re.sub(r'rx="[^"]*"', 'rx="0"', inner)
    inner = re.sub(r'ry="[^"]*"', 'ry="0"', inner)

    # Remove dark faint stroke on empty cells so they blend cleanly on #000000
    inner = inner.replace("--cb:#1b1f230a;", "--cb:transparent;")
    inner = inner.replace("stroke-width:1px;stroke:var(--cb);", "stroke-width:0;")

    w, h = 880, 214
    # Grid occupies roughly x: 2..846, y: 2..110; snake enters from y ~ -16
    legend_y = 182
    legend_x = w - 40 - 5 * 11 - 36
    legend_parts = [
        f'<text x="{legend_x - 8}" y="{legend_y + 7}" class="mono" font-size="9.5" fill="#52525b" text-anchor="end">less</text>'
    ]
    for i, col in enumerate(PALETTE):
        legend_parts.append(f'<rect x="{legend_x + i * 11}" y="{legend_y}" width="7.5" height="7.5" fill="{col}"/>')
    legend_parts.append(f'<text x="{legend_x + 5 * 11 + 4}" y="{legend_y + 7}" class="mono" font-size="9.5" fill="#52525b">more</text>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">\n'
        f"  <style>\n"
        f"    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}\n"
        f"  </style>\n"
        f'  <rect width="{w}" height="{h}" fill="#000000"/>\n'
        f"  {corner_brackets(w, h, pad=18, arm=12, color='#3f3f46')}\n"
        f'  <text x="40" y="42" class="mono" font-size="10.5" fill="#71717a">&gt; signal_grid // activity</text>\n'
        f'  <text x="{w - 40}" y="42" class="mono" font-size="10.5" fill="#3f3f46" text-anchor="end">{right_label}</text>\n'
        f'  <svg x="40" y="52" width="800" height="122" viewBox="-1 -16 850 132" overflow="hidden">\n'
        f"    {inner}\n"
        f"  </svg>\n"
        f"  {''.join(legend_parts)}\n"
        f"</svg>\n"
    )


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: wrap_snake.py <path-to-snake-svg>")
    svg_path = Path(sys.argv[1])
    raw = svg_path.read_text(encoding="utf-8")
    label = fetch_contributions_label(USERNAME)
    wrapped = wrap_svg(raw, label)
    svg_path.write_text(wrapped, encoding="utf-8")
    print(f"Wrapped {svg_path} with Watcher frame ({label})")


if __name__ == "__main__":
    main()
