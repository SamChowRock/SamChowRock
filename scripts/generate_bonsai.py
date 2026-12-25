#!/usr/bin/env python3
"""
Procedural Code Bonsai generator for GitHub Profile README.
Fetches live GitHub contribution history (or reads a local JSON fixture)
and renders museum-grade Dark & Light SVG botanical prints.
Zero external dependencies (Python 3 stdlib only).
"""

import hashlib
import json
import math
import os
import random
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

USERNAME = os.environ.get("GITHUB_USERNAME", "SamChowRock")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

THEMES = {
    "dark": {
        "bg": "#0D1117",
        "border": "#21262D",
        "divider": "#21262D",
        "moon": "#1B2330",
        "moon_ring": "#2A3444",
        "ground": "#21262D",
        "pot_body": "#1C2128",
        "pot_rim": "#2D333B",
        "pot_shadow": "#07090D",
        "soil": "#262C36",
        "bark_main": "#8B7D70",
        "bark_dark": "#5E5349",
        "bark_hi": "#B0A192",
        "foliage": ["#225447", "#2F7360", "#3F947B", "#5DB399", "#82CBB3"],
        "blossom": "#E86A33",
        "blossom_soft": "#F39C72",
        "text_title": "#F0F6FC",
        "text_sub": "#8B949E",
        "text_key": "#6E7681",
        "text_val": "#E6EDF3",
        "spark_dim": "#21262D",
        "spark_mid": "#2F7360",
        "spark_hi": "#5DB399",
        "spark_peak": "#E86A33",
        "seal_bg": "none",
        "seal_fg": "#E86A33",
    },
    "light": {
        "bg": "#FAF9F6",
        "border": "#E4E2DC",
        "divider": "#E4E2DC",
        "moon": "#EFECE4",
        "moon_ring": "#E2DED4",
        "ground": "#E2DFD8",
        "pot_body": "#2B2D30",
        "pot_rim": "#3C3F44",
        "pot_shadow": "#DCD9D0",
        "soil": "#494640",
        "bark_main": "#4A3F35",
        "bark_dark": "#2F2721",
        "bark_hi": "#6E5F52",
        "foliage": ["#1F4D3F", "#2C6B57", "#3D8970", "#5CA58C", "#83BFA9"],
        "blossom": "#D95D2B",
        "blossom_soft": "#E88B63",
        "text_title": "#1F2328",
        "text_sub": "#656D76",
        "text_key": "#8C959F",
        "text_val": "#24292F",
        "spark_dim": "#E6E4DE",
        "spark_mid": "#5CA58C",
        "spark_hi": "#2C6B57",
        "spark_peak": "#D95D2B",
        "seal_bg": "none",
        "seal_fg": "#D95D2B",
    },
}


def fetch_contributions(username: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                weekday
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "code-bonsai-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_stats(cal: dict) -> dict:
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = cal["totalContributions"]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    peak_day = max((d["contributionCount"] for d in days), default=0)

    # Longest streak & current streak
    longest = 0
    cur = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            if cur > longest:
                longest = cur
        else:
            cur = 0

    # Current streak (allow today to still be 0 if not yet committed today)
    current_streak = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["contributionCount"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current_streak += 1
        idx -= 1

    weekly_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    peak_days = [d for d in days if d["contributionCount"] >= max(8, peak_day * 0.45)]

    return {
        "total": total,
        "active_days": active_days,
        "peak_day": peak_day,
        "longest_streak": longest,
        "current_streak": current_streak,
        "weekly_totals": weekly_totals[-52:],
        "peak_count": len(peak_days),
        "days": days,
    }


def draw_tapered_curve(p0, c1, c2, p3, w0, w1, color, steps=16):
    """Build a smooth filled tapered Bézier stroke polygon."""
    left_pts = []
    right_pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        # Cubic Bezier point
        x = (mt**3) * p0[0] + 3 * (mt**2) * t * c1[0] + 3 * mt * (t**2) * c2[0] + (t**3) * p3[0]
        y = (mt**3) * p0[1] + 3 * (mt**2) * t * c1[1] + 3 * mt * (t**2) * c2[1] + (t**3) * p3[1]
        # Derivative for normal
        dx = 3 * (mt**2) * (c1[0] - p0[0]) + 6 * mt * t * (c2[0] - c1[0]) + 3 * (t**2) * (p3[0] - c2[0])
        dy = 3 * (mt**2) * (c1[1] - p0[1]) + 6 * mt * t * (c2[1] - c1[1]) + 3 * (t**2) * (p3[1] - c2[1])
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length
        w = (w0 * (1.0 - t) + w1 * t) * 0.5
        left_pts.append((x + nx * w, y + ny * w))
        right_pts.append((x - nx * w, y - ny * w))

    pts = left_pts + list(reversed(right_pts))
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f} " + " ".join(f"L {x:.1f} {y:.1f}" for x, y in pts[1:]) + " Z"
    return f'<path d="{d}" fill="{color}" />'


def bezier_point(p0, c1, c2, p3, t):
    mt = 1.0 - t
    x = (mt**3) * p0[0] + 3 * (mt**2) * t * c1[0] + 3 * mt * (t**2) * c2[0] + (t**3) * p3[0]
    y = (mt**3) * p0[1] + 3 * (mt**2) * t * c1[1] + 3 * mt * (t**2) * c2[1] + (t**3) * p3[1]
    return (x, y)


def render_svg(stats: dict, theme_name: str, updated_str: str) -> str:
    t = THEMES[theme_name]
    # Deterministic seed derived from total contributions + active days so the tree evolves with real commits
    seed_src = f"{USERNAME}:{stats['total']}:{stats['active_days']}:{stats['peak_day']}"
    seed = int(hashlib.sha256(seed_src.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)

    # Growth factors derived from real commit data
    maturity = min(1.0, max(0.35, stats["total"] / 750.0))
    lushness = min(1.0, max(0.4, stats["active_days"] / 120.0))

    # Layout geometry (840 x 312)
    W, H = 840, 312
    base_x, base_y = 264.0, 232.0

    # Organic Moyogi (informal upright) S-curve trunk
    lean = rng.uniform(-10.0, 10.0)
    trunk_p0 = (base_x, base_y)
    trunk_c1 = (base_x - 38 + lean * 0.4, base_y - 44)
    trunk_c2 = (base_x + 42 + lean * 0.6, base_y - 96)
    trunk_p3 = (base_x - 8 + lean, base_y - 134 - 16 * maturity)

    trunk_w0 = 15.0 + 4.0 * maturity
    trunk_w1 = 4.2

    elements = []

    # Subtle moon/sun disc behind upper canopy
    moon_x = 398
    moon_y = 90
    elements.append(f'<circle cx="{moon_x}" cy="{moon_y}" r="40" fill="{t["moon"]}" />')
    elements.append(f'<circle cx="{moon_x}" cy="{moon_y}" r="40" fill="none" stroke="{t["moon_ring"]}" stroke-width="0.8" />')

    # Delicate horizon line & soft ground shadow
    elements.append(f'<line x1="48" y1="268" x2="492" y2="268" stroke="{t["ground"]}" stroke-width="1" />')
    elements.append(f'<ellipse cx="{base_x}" cy="268" rx="94" ry="5.5" fill="{t["pot_shadow"]}" opacity="0.65" />')

    # Minimalist sculptural ceramic bonsai tray
    elements.append(
        f'<polygon points="184,234 344,234 330,264 198,264" fill="{t["pot_body"]}" />'
    )
    elements.append(
        f'<rect x="178" y="229" width="172" height="7" rx="2.5" fill="{t["pot_rim"]}" />'
    )
    # Pot feet
    elements.append(f'<rect x="205" y="264" width="14" height="4" rx="1" fill="{t["pot_body"]}" />')
    elements.append(f'<rect x="309" y="264" width="14" height="4" rx="1" fill="{t["pot_body"]}" />')
    # Subtle soil mound
    elements.append(f'<ellipse cx="{base_x}" cy="230" rx="68" ry="5" fill="{t["soil"]}" />')

    # Surface roots (nebari)
    for rx_off, rw in [(-24, 5.2), (-11, 4.2), (14, 4.6), (27, 3.8)]:
        elements.append(
            draw_tapered_curve(
                (base_x + rx_off * 0.25, base_y - 6),
                (base_x + rx_off * 0.65, base_y + 1),
                (base_x + rx_off * 0.9, base_y + 1),
                (base_x + rx_off, base_y + 2),
                rw,
                1.2,
                t["bark_dark"],
                steps=8,
            )
        )

    # Trunk shadow & main trunk
    elements.append(
        draw_tapered_curve(
            (trunk_p0[0] + 2.2, trunk_p0[1]),
            (trunk_c1[0] + 2.2, trunk_c1[1]),
            (trunk_c2[0] + 2.2, trunk_c2[1]),
            (trunk_p3[0] + 1.5, trunk_p3[1]),
            trunk_w0,
            trunk_w1,
            t["bark_dark"],
            steps=20,
        )
    )
    elements.append(
        draw_tapered_curve(trunk_p0, trunk_c1, trunk_c2, trunk_p3, trunk_w0 * 0.92, trunk_w1, t["bark_main"], steps=20)
    )

    # Generate major branches anchored along the trunk (classic bonsai pad hierarchy)
    branch_specs = [
        # (t_on_trunk, dx, dy, width_ratio, pad_rx, pad_ry, sway_class)
        (0.38, -98, -26, 0.50, 56, 20, "sway-a"),
        (0.56, 94, -32, 0.45, 54, 19, "sway-b"),
        (0.72, -78, -36, 0.36, 48, 18, "sway-c"),
        (0.84, 70, -28, 0.30, 44, 16, "sway-a"),
        (0.98, -8, -32, 0.28, 60, 21, "sway-b"),
    ]

    pad_centers = []
    for idx_b, (bt, dx, dy, wr, prx, pry, sway_cls) in enumerate(branch_specs):
        start = bezier_point(trunk_p0, trunk_c1, trunk_c2, trunk_p3, bt)
        jx = rng.uniform(-6, 6)
        jy = rng.uniform(-4, 4)
        end = (start[0] + dx + jx, start[1] + dy + jy)
        c1 = (start[0] + dx * 0.38, start[1] + dy * 0.12 - 6)
        c2 = (start[0] + dx * 0.72, start[1] + dy * 0.85 + 6)
        bw0 = trunk_w0 * wr
        bw1 = max(1.6, bw0 * 0.24)
        elements.append(draw_tapered_curve(start, c1, c2, end, bw0, bw1, t["bark_main"], steps=12))

        # Secondary sub-twig for organic depth
        twig_start = bezier_point(start, c1, c2, end, 0.58)
        twig_dir = -1 if dx < 0 else 1
        twig_end = (twig_start[0] + twig_dir * rng.uniform(18, 30), twig_start[1] - rng.uniform(14, 24))
        twig_c1 = (twig_start[0] + twig_dir * 8, twig_start[1] - 4)
        twig_c2 = (twig_end[0] - twig_dir * 4, twig_end[1] + 5)
        elements.append(draw_tapered_curve(twig_start, twig_c1, twig_c2, twig_end, bw0 * 0.38, 1.1, t["bark_dark"], steps=8))

        pad_centers.append((end[0], end[1] - 4, prx * (0.85 + 0.2 * lushness), pry * (0.85 + 0.2 * lushness), sway_cls, idx_b))
        pad_centers.append((twig_end[0], twig_end[1] - 2, prx * 0.52, pry * 0.56, sway_cls, idx_b))

    # Foliage clouds (layered organic ellipses with gentle CSS sway)
    blossom_budget = min(14, max(4, stats["peak_count"]))
    blossom_placed = 0

    for cx, cy, rx, ry, sway_cls, idx_b in pad_centers:
        group = [f'<g class="{sway_cls}" style="transform-origin: {cx:.1f}px {cy + ry:.1f}px;">']
        # Base shadow cloud
        group.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy + 4:.1f}" rx="{rx * 0.96:.1f}" ry="{ry * 0.78:.1f}" fill="{t["foliage"][0]}" opacity="0.88" />'
        )
        # Layered organic leaf puffs
        puff_count = int(10 + 6 * lushness)
        for p in range(puff_count):
            ang = rng.uniform(0, math.tau)
            dist = math.sqrt(rng.random())
            px = cx + math.cos(ang) * rx * 0.78 * dist
            py = cy + math.sin(ang) * ry * 0.72 * dist - (1.0 - dist) * 3.0
            pr = rng.uniform(rx * 0.16, rx * 0.34)
            pry_local = pr * rng.uniform(0.55, 0.75)
            # Higher puffs get lighter sunlit tones
            shade_idx = min(len(t["foliage"]) - 1, max(0, int((1.0 - (py - (cy - ry)) / (2 * ry)) * len(t["foliage"]))))
            col = t["foliage"][shade_idx]
            op = rng.uniform(0.72, 0.95)
            group.append(
                f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="{pr:.1f}" ry="{pry_local:.1f}" fill="{col}" opacity="{op:.2f}" />'
            )

        # Vermilion-amber blossom accents representing peak commit days
        if blossom_placed < blossom_budget and rng.random() < 0.75:
            n_blossoms = rng.randint(1, 2)
            for _ in range(n_blossoms):
                if blossom_placed >= blossom_budget:
                    break
                bx = cx + rng.uniform(-rx * 0.62, rx * 0.62)
                by = cy + rng.uniform(-ry * 0.55, ry * 0.25)
                br = rng.uniform(2.0, 3.2)
                bcol = t["blossom"] if blossom_placed % 2 == 0 else t["blossom_soft"]
                group.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{br:.1f}" fill="{bcol}" opacity="0.92" />')
                blossom_placed += 1

        group.append("</g>")
        elements.append("\n".join(group))

    # 3 subtle drifting petals
    for i, (dx0, dy0, dur, delay) in enumerate([(210, 128, 12.5, 0.0), (318, 110, 15.0, 3.8), (272, 92, 13.5, 7.2)]):
        elements.append(
            f'<circle cx="{dx0}" cy="{dy0}" r="1.9" fill="{t["blossom"]}" class="petal" '
            f'style="animation-duration: {dur}s; animation-delay: -{delay}s;" />'
        )

    # Minimal 52-week commit cadence sparkline below horizon
    weekly = stats["weekly_totals"]
    max_w = max(weekly) if weekly else 1
    spark_x0 = 64.0
    spark_w = 412.0
    step_x = spark_w / max(1, len(weekly) - 1)
    for i, val in enumerate(weekly):
        x = spark_x0 + i * step_x
        ratio = val / max_w if max_w > 0 else 0
        bar_h = 2.0 + ratio * 14.0
        if val == 0:
            col = t["spark_dim"]
        elif ratio >= 0.75:
            col = t["spark_peak"]
        elif ratio >= 0.35:
            col = t["spark_hi"]
        else:
            col = t["spark_mid"]
        elements.append(
            f'<line x1="{x:.1f}" y1="292" x2="{x:.1f}" y2="{292 - bar_h:.1f}" '
            f'stroke="{col}" stroke-width="2.2" stroke-linecap="round" />'
        )

    # Vertical gallery divider
    elements.append(f'<line x1="536" y1="36" x2="536" y2="276" stroke="{t["divider"]}" stroke-width="1" />')

    # Right colophon / specimen placard
    year_str = updated_str[:4]
    colophon = f"""
    <text x="568" y="64" class="eyebrow">SPECIMEN · {year_str}</text>
    <text x="568" y="96" class="title">Code Bonsai</text>
    <text x="568" y="116" class="subtitle">Grown from live GitHub commits</text>

    <line x1="568" y1="136" x2="800" y2="136" stroke="{t["divider"]}" stroke-width="1" />

    <text x="568" y="164" class="k">COMMITS (1Y)</text>
    <text x="800" y="164" text-anchor="end" class="v">{stats["total"]:,}</text>

    <text x="568" y="190" class="k">ACTIVE DAYS</text>
    <text x="800" y="190" text-anchor="end" class="v">{stats["active_days"]} d</text>

    <text x="568" y="216" class="k">BEST STREAK</text>
    <text x="800" y="216" text-anchor="end" class="v">{stats["longest_streak"]} d</text>

    <text x="568" y="242" class="k">PEAK DAY</text>
    <text x="800" y="242" text-anchor="end" class="v">{stats["peak_day"]}</text>

    <text x="568" y="276" class="foot">UPDATED {updated_str} · UTC+8</text>

    <!-- Minimalist vermilion hanko seal (舟) -->
    <g transform="translate(774, 255)">
      <rect x="0" y="0" width="26" height="26" rx="3.5" fill="{t["seal_bg"]}" stroke="{t["seal_fg"]}" stroke-width="1.35" />
      <text x="13" y="18.2" text-anchor="middle" class="seal">舟</text>
    </g>
    """

    body = "\n  ".join(elements)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Code Bonsai — {stats['total']} commits over the last year">
  <style>
    .eyebrow {{
      font-family: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 10px;
      letter-spacing: 0.16em;
      fill: {t["text_key"]};
    }}
    .title {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Segoe UI", Helvetica, Arial, sans-serif;
      font-size: 23px;
      font-weight: 600;
      letter-spacing: -0.025em;
      fill: {t["text_title"]};
    }}
    .subtitle {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", Helvetica, Arial, sans-serif;
      font-size: 12.5px;
      fill: {t["text_sub"]};
    }}
    .k {{
      font-family: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 10.5px;
      letter-spacing: 0.1em;
      fill: {t["text_key"]};
    }}
    .v {{
      font-family: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12.5px;
      font-weight: 600;
      fill: {t["text_val"]};
    }}
    .foot {{
      font-family: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 9.5px;
      letter-spacing: 0.08em;
      fill: {t["text_key"]};
    }}
    .seal {{
      font-family: "Songti SC", "STSong", "Noto Serif SC", "PingFang SC", Georgia, serif;
      font-size: 15px;
      font-weight: 600;
      fill: {t["seal_fg"]};
    }}
    .sway-a {{
      animation: swayA 7.5s ease-in-out infinite;
    }}
    .sway-b {{
      animation: swayB 9.2s ease-in-out infinite;
    }}
    .sway-c {{
      animation: swayA 8.4s ease-in-out -2.6s infinite;
    }}
    .petal {{
      opacity: 0;
      animation: drift 13s linear infinite;
    }}
    @keyframes swayA {{
      0%, 100% {{ transform: rotate(0deg); }}
      50% {{ transform: rotate(0.95deg); }}
    }}
    @keyframes swayB {{
      0%, 100% {{ transform: rotate(0deg); }}
      50% {{ transform: rotate(-0.85deg); }}
    }}
    @keyframes drift {{
      0% {{ transform: translate(0px, 0px); opacity: 0; }}
      12% {{ opacity: 0.85; }}
      82% {{ opacity: 0.6; }}
      100% {{ transform: translate(-26px, 118px); opacity: 0; }}
    }}
  </style>

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1" />

  {body}
  {colophon}
</svg>
"""


def main():
    fixture_path = sys.argv[1] if len(sys.argv) > 1 else None
    if fixture_path and os.path.exists(fixture_path):
        with open(fixture_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    else:
        if not GITHUB_TOKEN:
            raise RuntimeError("GITHUB_TOKEN environment variable is required when no fixture JSON is provided.")
        raw = fetch_contributions(USERNAME, GITHUB_TOKEN)

    cal = raw["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    stats = compute_stats(cal)

    tz_bj = timezone(timedelta(hours=8))
    updated_str = datetime.now(tz_bj).strftime("%Y-%m-%d")

    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
    os.makedirs(out_dir, exist_ok=True)

    for theme in ("dark", "light"):
        svg = render_svg(stats, theme, updated_str)
        out_path = os.path.join(out_dir, f"bonsai-{theme}.svg")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"Generated {out_path} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
