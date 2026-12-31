#!/usr/bin/env python3
"""Generate dark & light editorial SVG assets for Anuraj070's GitHub profile.

Uses only Python standard library so it runs zero-dependency locally and inside
GitHub Actions. Output SVGs avoid <script>, <foreignObject>, and external fonts
so GitHub's image proxy (camo) renders them crisply across all devices.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import pathlib
import subprocess
import urllib.error
import urllib.request
from typing import Any

USERNAME = "Anuraj070"
ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#09090B",
        "card": "#111113",
        "subtle": "#18181B",
        "border": "#27272A",
        "border_strong": "#3F3F46",
        "grid": "#18181B",
        "text": "#F4F4F5",
        "text_secondary": "#A1A1AA",
        "text_muted": "#71717A",
        "accent": "#7DD3FC",
        "accent_dim": "#38BDF8",
        "accent_soft": "#0C4A6E",
        "ok": "#34D399",
        "warn": "#FBBF24",
        "bar_bg": "#1F1F23",
    },
    "light": {
        "bg": "#FAFAFA",
        "card": "#FFFFFF",
        "subtle": "#F4F4F5",
        "border": "#E4E4E7",
        "border_strong": "#D4D4D8",
        "grid": "#EFEFF2",
        "text": "#09090B",
        "text_secondary": "#52525B",
        "text_muted": "#71717A",
        "accent": "#0284C7",
        "accent_dim": "#0369A1",
        "accent_soft": "#E0F2FE",
        "ok": "#059669",
        "warn": "#D97706",
        "bar_bg": "#E4E4E7",
    },
}

LANG_COLORS: dict[str, dict[str, str]] = {
    "dark": {
        "TypeScript": "#38BDF8",
        "Python": "#34D399",
        "JavaScript": "#FBBF24",
        "CSS": "#A78BFA",
        "C++": "#FB7185",
        "C": "#94A3B8",
        "Shell": "#4ADE80",
        "SQL": "#60A5FA",
    },
    "light": {
        "TypeScript": "#0284C7",
        "Python": "#059669",
        "JavaScript": "#D97706",
        "CSS": "#7C3AED",
        "C++": "#E11D48",
        "C": "#64748B",
        "Shell": "#16A34A",
        "SQL": "#2563EB",
    },
}

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, 'JetBrains Mono', Menlo, Monaco, Consolas, monospace"


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-generator",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        try:
            token = subprocess.check_output(
                ["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL
            ).strip()
        except Exception:
            token = ""
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _get_json(url: str, headers: dict[str, str]) -> Any:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _graphql(query: str, headers: dict[str, str]) -> Any:
    payload = json.dumps({"query": query}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_metrics() -> dict[str, Any]:
    headers = _github_headers()

    # Public original repos (excluding profile README repo from source language totals).
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = _get_json(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&page={page}&type=owner",
            headers,
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    own_public = [r for r in repos if not r.get("fork") and not r.get("private")]
    lang_totals: dict[str, int] = {}
    for r in own_public:
        name = r["name"]
        if name.lower() == USERNAME.lower():
            continue
        try:
            langs = _get_json(f"https://api.github.com/repos/{USERNAME}/{name}/languages", headers)
        except urllib.error.URLError:
            continue
        for lang, nbytes in langs.items():
            if lang == "HTML":
                # Skip HTML byte totals so multi-MB single-file WebGL bundles don't skew source mix.
                continue
            lang_totals[lang] = lang_totals.get(lang, 0) + int(nbytes)

    sorted_langs = sorted(lang_totals.items(), key=lambda kv: kv[1], reverse=True)

    # GraphQL contribution stats (requires Authorization header).
    total_contributions = 0
    total_commits = 0
    merged_prs = 0
    weekly_counts: list[tuple[str, int]] = []
    if "Authorization" in headers:
        query = f"""
        {{
          user(login: "{USERNAME}") {{
            contributionsCollection {{
              totalCommitContributions
              contributionCalendar {{
                totalContributions
                weeks {{
                  firstDay
                  contributionDays {{
                    contributionCount
                  }}
                }}
              }}
            }}
            pullRequests(states: MERGED) {{
              totalCount
            }}
          }}
        }}
        """
        try:
            gql = _graphql(query, headers)
            user_data = gql.get("data", {}).get("user", {})
            cc = user_data.get("contributionsCollection", {})
            total_commits = int(cc.get("totalCommitContributions", 0))
            cal = cc.get("contributionCalendar", {})
            total_contributions = int(cal.get("totalContributions", 0))
            merged_prs = int(user_data.get("pullRequests", {}).get("totalCount", 0))
            weeks = cal.get("weeks", [])
            for w in weeks[-20:]:
                first_day = w.get("firstDay", "")
                cnt = sum(int(d.get("contributionCount", 0)) for d in w.get("contributionDays", []))
                weekly_counts.append((first_day, cnt))
        except Exception as exc:
            print(f"Warning: GraphQL stats unavailable ({exc}); falling back to repo metrics.")

    return {
        "public_repos": len(own_public),
        "contributions": total_contributions,
        "commits": total_commits,
        "merged_prs": merged_prs,
        "weekly_counts": weekly_counts,
        "languages": sorted_langs,
        "updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def build_hero_svg(mode: str) -> str:
    t = THEMES[mode]
    glow_opacity = "0.18" if mode == "dark" else "0.22"
    ring_opacity = "0.22" if mode == "dark" else "0.26"
    grid_opacity = "0.85" if mode == "dark" else "0.9"
    pill_fill = "#18181B" if mode == "dark" else "#F4F4F5"
    pill_stroke = "#27272A" if mode == "dark" else "#D4D4D8"

    tags = ["PYTHON", "TYPESCRIPT", "FASTAPI", "FUSION 360 CAD", "THREE.JS / WEBGL", "VOICE AI"]
    tag_elems = []
    tx = 52
    for label in tags:
        tw = max(70, len(label) * 7.6 + 24)
        tag_elems.append(
            f'<rect x="{tx}" y="220" width="{tw:.0f}" height="26" rx="5" '
            f'fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="1"/>'
            f'<text x="{tx + tw / 2:.1f}" y="237" text-anchor="middle" '
            f'font-family="{FONT_MONO}" font-size="10.5" font-weight="500" '
            f'letter-spacing="0.8" fill="{t["text_secondary"]}">{html.escape(label)}</text>'
        )
        tx += int(tw) + 9

    # Precision orbital tick marks around right-side emblem center (978, 140)
    cx, cy = 978, 140
    ticks = []
    import math

    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        r_in = 84 if deg % 45 == 0 else 89
        r_out = 96
        x1 = cx + r_in * math.cos(rad)
        y1 = cy + r_in * math.sin(rad)
        x2 = cx + r_out * math.cos(rad)
        y2 = cy + r_out * math.sin(rad)
        sw = "1.4" if deg % 90 == 0 else "0.9"
        col = t["accent"] if deg % 90 == 0 else t["border_strong"]
        ticks.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{col}" stroke-width="{sw}" opacity="0.7"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="280" viewBox="0 0 1200 280" role="img" aria-label="Anuraj Prafulla Satav — Engineering, Intelligence and Systems">
  <defs>
    <pattern id="grid-{mode}" width="40" height="40" patternUnits="userSpaceOnUse">
      <path d="M 40 0 L 0 0 0 40" fill="none" stroke="{t['grid']}" stroke-width="1"/>
    </pattern>
    <radialGradient id="glow-{mode}" cx="82%" cy="48%" r="42%">
      <stop offset="0%" stop-color="{t['accent_dim']}" stop-opacity="{glow_opacity}"/>
      <stop offset="65%" stop-color="{t['accent_dim']}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{t['bg']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accent-line-{mode}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.9"/>
      <stop offset="35%" stop-color="{t['accent_dim']}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{t['border']}" stop-opacity="0.1"/>
    </linearGradient>
    <clipPath id="frame-clip-{mode}">
      <rect x="0.5" y="0.5" width="1199" height="279" rx="14"/>
    </clipPath>
  </defs>

  <g clip-path="url(#frame-clip-{mode})">
    <rect width="1200" height="280" fill="{t['bg']}"/>
    <rect width="1200" height="280" fill="url(#grid-{mode})" opacity="{grid_opacity}"/>
    <rect width="1200" height="280" fill="url(#glow-{mode})"/>
    <!-- Top accent hairline -->
    <rect x="0" y="0" width="1200" height="2.5" fill="url(#accent-line-{mode})"/>
  </g>

  <!-- Outer rounded border -->
  <rect x="0.5" y="0.5" width="1199" height="279" rx="14" fill="none" stroke="{t['border']}" stroke-width="1"/>

  <!-- Subtle drafting corner ticks -->
  <g stroke="{t['border_strong']}" stroke-width="1.2" opacity="0.75">
    <path d="M 18 28 L 18 18 L 28 18" fill="none"/>
    <path d="M 1182 28 L 1182 18 L 1172 18" fill="none"/>
    <path d="M 18 252 L 18 262 L 28 262" fill="none"/>
    <path d="M 1182 252 L 1182 262 L 1172 262" fill="none"/>
  </g>

  <!-- Top mono status bar -->
  <circle cx="58" cy="48" r="4" fill="{t['ok']}"/>
  <circle cx="58" cy="48" r="7.5" fill="{t['ok']}" opacity="0.22"/>
  <text x="74" y="52" font-family="{FONT_MONO}" font-size="11.5" font-weight="500" letter-spacing="1.4" fill="{t['text_secondary']}">ANURAJ070  //  BENGALURU, IN</text>
  <line x1="342" y1="42" x2="342" y2="54" stroke="{t['border_strong']}" stroke-width="1"/>
  <circle cx="359" cy="48" r="3" fill="{t['ok']}"/>
  <text x="369" y="52" font-family="{FONT_MONO}" font-size="11" letter-spacing="1.1" fill="{t['ok']}">OPEN TO COLLABORATION</text>

  <!-- Hero typography -->
  <text x="52" y="114" font-family="{FONT_SANS}" font-size="48" font-weight="700" letter-spacing="-1.4" fill="{t['text']}">Anuraj Prafulla Satav</text>
  <text x="52" y="150" font-family="{FONT_MONO}" font-size="15.5" font-weight="500" letter-spacing="-0.2" fill="{t['accent']}">B.Tech CSE (AI/ML)  ·  NST × S-VYASA University</text>
  <text x="52" y="185" font-family="{FONT_SANS}" font-size="16" font-weight="400" fill="{t['text_secondary']}">Building applied AI, software systems, quantitative research pipelines, and 3D physics CAD labs.</text>

  <!-- Domain pills -->
  {"".join(tag_elems)}

  <!-- Right-side geometric Systems × Kinematics × Graph emblem -->
  <g>
    <!-- Crosshair axes -->
    <line x1="858" y1="{cy}" x2="1098" y2="{cy}" stroke="{t['border_strong']}" stroke-width="1" stroke-dasharray="4 6" opacity="0.55"/>
    <line x1="{cx}" y1="30" x2="{cx}" y2="250" stroke="{t['border_strong']}" stroke-width="1" stroke-dasharray="4 6" opacity="0.55"/>

    <!-- Concentric rings -->
    <circle cx="{cx}" cy="{cy}" r="96" fill="none" stroke="{t['border_strong']}" stroke-width="1" opacity="0.65"/>
    <circle cx="{cx}" cy="{cy}" r="72" fill="none" stroke="{t['accent']}" stroke-width="1.2" opacity="{ring_opacity}"/>
    <circle cx="{cx}" cy="{cy}" r="44" fill="none" stroke="{t['border_strong']}" stroke-width="1" stroke-dasharray="3 4" opacity="0.8"/>

    <!-- Orbit ellipse (3D embedding / kinematic arc motif) -->
    <ellipse cx="{cx}" cy="{cy}" rx="86" ry="30" transform="rotate(-24 {cx} {cy})" fill="none" stroke="{t['accent']}" stroke-width="1.2" opacity="0.48"/>
    <ellipse cx="{cx}" cy="{cy}" rx="78" ry="26" transform="rotate(32 {cx} {cy})" fill="none" stroke="{t['ok']}" stroke-width="1" opacity="0.34"/>

    <!-- Precision ticks -->
    {"".join(ticks)}

    <!-- AST / Constellation graph edges -->
    <g stroke="{t['accent']}" stroke-width="1.2" opacity="0.55">
      <line x1="978" y1="140" x2="928" y2="96"/>
      <line x1="978" y1="140" x2="1044" y2="106"/>
      <line x1="978" y1="140" x2="1028" y2="190"/>
      <line x1="978" y1="140" x2="922" y2="176"/>
      <line x1="928" y1="96" x2="1044" y2="106" stroke-dasharray="2 3" opacity="0.65"/>
      <line x1="1044" y1="106" x2="1028" y2="190" stroke-dasharray="2 3" opacity="0.55"/>
    </g>

    <!-- Nodes -->
    <circle cx="{cx}" cy="{cy}" r="8.5" fill="{t['accent_soft']}" stroke="{t['accent']}" stroke-width="2"/>
    <circle cx="{cx}" cy="{cy}" r="3" fill="{t['accent']}"/>
    <circle cx="928" cy="96" r="5" fill="{t['card']}" stroke="{t['accent']}" stroke-width="1.8"/>
    <circle cx="1044" cy="106" r="5" fill="{t['card']}" stroke="{t['ok']}" stroke-width="1.8"/>
    <circle cx="1028" cy="190" r="4.5" fill="{t['card']}" stroke="{t['warn']}" stroke-width="1.8"/>
    <circle cx="922" cy="176" r="4" fill="{t['card']}" stroke="{t['text_secondary']}" stroke-width="1.5"/>

    <!-- Mono telemetry labels -->
    <text x="822" y="62" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1" fill="{t['text_muted']}">SYS // 01</text>
    <text x="1074" y="62" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1" fill="{t['text_muted']}">AI // 02</text>
    <text x="1072" y="226" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1" fill="{t['text_muted']}">QNT // 03</text>
    <text x="836" y="226" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1" fill="{t['text_muted']}">3-DOF</text>
  </g>
</svg>
"""


def build_focus_svg(mode: str) -> str:
    t = THEMES[mode]
    cards = [
        (
            "01 // SYSTEMS & CAD",
            "Physics Sims & Parametric B-Rep",
            "3-DOF kinematics, Autodesk Fusion 360,",
            "WebGL 2 & Three.js engineering labs.",
            t["accent"],
        ),
        (
            "02 // APPLIED & VOICE AI",
            "Multilingual Speech & Dev Tools",
            "Hindi / Kannada / English voice pipelines,",
            "AST risk scoring & browser LLM embeddings.",
            t["ok"],
        ),
        (
            "03 // QUANT & ALGORITHMS",
            "Signal Research & Problem Solving",
            "WorldQuant BRAIN Python pipelines, JSONL",
            "backtest logging, ICPC & Codeforces.",
            t["warn"],
        ),
    ]

    parts = []
    gap = 18
    cw = (1200 - gap * 2) // 3
    for i, (eyebrow, title, line1, line2, bar_color) in enumerate(cards):
        x = i * (cw + gap)
        parts.append(
            f'<g transform="translate({x}, 0)">'
            f'<rect x="0.5" y="0.5" width="{cw - 1}" height="145" rx="12" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="22" y="1" width="54" height="2.5" rx="1.2" fill="{bar_color}"/>'
            f'<text x="24" y="34" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="1.2" fill="{bar_color}">{html.escape(eyebrow)}</text>'
            f'<text x="24" y="66" font-family="{FONT_SANS}" font-size="18.5" font-weight="700" letter-spacing="-0.3" fill="{t["text"]}">{html.escape(title)}</text>'
            f'<text x="24" y="97" font-family="{FONT_SANS}" font-size="13.5" fill="{t["text_secondary"]}">{html.escape(line1)}</text>'
            f'<text x="24" y="117" font-family="{FONT_SANS}" font-size="13.5" fill="{t["text_secondary"]}">{html.escape(line2)}</text>'
            f'</g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="146" viewBox="0 0 1200 146" role="img" aria-label="Three engineering focus pillars">
  {"".join(parts)}
</svg>
"""


def _format_kb(nbytes: int) -> str:
    if nbytes >= 1_000_000:
        return f"{nbytes / 1_000_000:.2f} MB"
    if nbytes >= 1_000:
        return f"{nbytes / 1_000:.1f} KB"
    return f"{nbytes} B"


def build_metrics_svg(mode: str, metrics: dict[str, Any]) -> str:
    t = THEMES[mode]

    # Left panel KPIs
    kpis = [
        ("PUBLIC REPOS", str(metrics["public_repos"]), t["text"]),
        ("CONTRIBUTIONS", str(metrics["contributions"]), t["accent"]),
        ("COMMITS", str(metrics["commits"]), t["text"]),
        ("MERGED PRS", str(metrics["merged_prs"]), t["ok"]),
    ]
    kpi_elems = []
    kw = 129
    kgap = 12
    for i, (label, val, vcolor) in enumerate(kpis):
        kx = 28 + i * (kw + kgap)
        kpi_elems.append(
            f'<rect x="{kx}" y="54" width="{kw}" height="74" rx="8" fill="{t["subtle"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{kx + 14}" y="77" font-family="{FONT_MONO}" font-size="9.5" font-weight="500" letter-spacing="0.9" fill="{t["text_muted"]}">{label}</text>'
            f'<text x="{kx + 14}" y="112" font-family="{FONT_SANS}" font-size="28" font-weight="700" letter-spacing="-0.8" fill="{vcolor}">{val}</text>'
        )

    # Weekly activity mini bar chart (last 20 weeks)
    weeks = metrics.get("weekly_counts", [])
    max_w = max((c for _, c in weeks), default=1) or 1
    spark_elems = []
    if weeks:
        bar_area_x = 28
        bar_area_w = 552
        n = len(weeks)
        gap_b = 7.0
        bw = (bar_area_w - gap_b * (n - 1)) / n
        base_y = 191
        max_h = 34
        for idx, (day, cnt) in enumerate(weeks):
            bx = bar_area_x + idx * (bw + gap_b)
            if cnt > 0:
                bh = max(6.0, (cnt / max_w) * max_h)
                fill = t["accent"] if cnt == max_w else t["ok"] if cnt >= 4 else t["accent_dim"]
                op = "0.95" if cnt == max_w else "0.65"
            else:
                bh = 4.0
                fill = t["bar_bg"]
                op = "1"
            by = base_y - bh
            spark_elems.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2.5" fill="{fill}" opacity="{op}">'
                f'<title>{html.escape(day)}: {cnt} contributions</title></rect>'
            )
        first_label = weeks[0][0][:7]
        last_label = weeks[-1][0][:7]
        spark_label = f'<text x="28" y="149" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="0.9" fill="{t["text_muted"]}">WEEKLY CONTRIBUTIONS  ·  {first_label} → {last_label}</text>'
        peak_label = f'<text x="580" y="149" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}">PEAK {max_w}/WK</text>'
    else:
        spark_label = f'<text x="28" y="182" font-family="{FONT_MONO}" font-size="11" fill="{t["text_muted"]}">Contribution timeline updates via GitHub Actions.</text>'
        peak_label = ""

    # Right panel: source languages (excl. standalone HTML builds)
    langs: list[tuple[str, int]] = metrics.get("languages", [])[:6]
    total_bytes = sum(v for _, v in langs) or 1
    bar_x = 640
    bar_w = 532
    seg_elems = []
    cur_x = float(bar_x)
    palette = LANG_COLORS[mode]
    for lang, nbytes in langs:
        sw = (nbytes / total_bytes) * bar_w
        if sw <= 0:
            continue
        color = palette.get(lang, t["accent"])
        seg_elems.append(
            f'<rect x="{cur_x:.2f}" y="68" width="{sw + 0.5:.2f}" height="14" fill="{color}"/>'
        )
        cur_x += sw

    legend_elems = []
    for idx, (lang, nbytes) in enumerate(langs):
        col = idx % 2
        row = idx // 2
        lx = 640 + col * 276
        ly = 114 + row * 29
        pct = (nbytes / total_bytes) * 100
        color = palette.get(lang, t["accent"])
        legend_elems.append(
            f'<circle cx="{lx + 6}" cy="{ly - 4}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 18}" y="{ly}" font-family="{FONT_SANS}" font-size="13" font-weight="600" fill="{t["text"]}">{html.escape(lang)}</text>'
            f'<text x="{lx + 252}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{t["text_secondary"]}">{pct:4.1f}%  ·  {_format_kb(nbytes)}</text>'
        )

    updated = html.escape(metrics.get("updated_utc", ""))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="236" viewBox="0 0 1200 236" role="img" aria-label="Live GitHub activity and source language breakdown for Anuraj070">
  <defs>
    <clipPath id="lang-bar-clip-{mode}">
      <rect x="{bar_x}" y="68" width="{bar_w}" height="14" rx="7"/>
    </clipPath>
  </defs>

  <!-- Left panel: Activity & Output -->
  <rect x="0.5" y="0.5" width="608" height="235" rx="12" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="28" y="34" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1.2" fill="{t['accent']}">ACTIVITY &amp; OUTPUT</text>
  <text x="580" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{t['text_muted']}">UPDATED {updated} UTC</text>

  {"".join(kpi_elems)}
  {spark_label}
  {peak_label}
  {"".join(spark_elems)}
  <line x1="28" y1="201" x2="580" y2="201" stroke="{t['border']}" stroke-width="1"/>
  <text x="28" y="221" font-family="{FONT_MONO}" font-size="9.5" fill="{t['text_muted']}">Auto-synced via GitHub Actions · public profile data only</text>

  <!-- Right panel: Source Language Mix -->
  <rect x="618.5" y="0.5" width="581" height="235" rx="12" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="640" y="34" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="1.2" fill="{t['accent']}">SOURCE LANGUAGE MIX</text>
  <text x="1172" y="34" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{t['text_muted']}">{_format_kb(total_bytes)} TOTAL</text>

  <rect x="{bar_x}" y="68" width="{bar_w}" height="14" rx="7" fill="{t['bar_bg']}"/>
  <g clip-path="url(#lang-bar-clip-{mode})">
    {"".join(seg_elems)}
  </g>

  {"".join(legend_elems)}

  <line x1="640" y1="201" x2="1172" y2="201" stroke="{t['border']}" stroke-width="1"/>
  <text x="640" y="221" font-family="{FONT_MONO}" font-size="9.5" fill="{t['text_muted']}">Original public repos · excl. standalone HTML bundles</text>
</svg>
"""


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    metrics = fetch_metrics()
    print("Fetched metrics:", json.dumps(metrics, indent=2))

    for mode in ("dark", "light"):
        (ASSETS / f"hero-{mode}.svg").write_text(build_hero_svg(mode), encoding="utf-8")
        (ASSETS / f"focus-{mode}.svg").write_text(build_focus_svg(mode), encoding="utf-8")
        (ASSETS / f"metrics-{mode}.svg").write_text(build_metrics_svg(mode, metrics), encoding="utf-8")

    print(f"Generated 6 SVG assets in {ASSETS}")


if __name__ == "__main__":
    main()
