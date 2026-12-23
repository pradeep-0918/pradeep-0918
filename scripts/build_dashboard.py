"""Generate paired dark/light Bento SVG dashboard cards for pradeep-0918.

Zero third-party dependencies (Python 3.10+ stdlib only).
Reads real GitHub telemetry from ``data/metrics.json`` (or refreshes it via
GitHub GraphQL API when ``GITHUB_TOKEN`` / ``--refresh`` is provided) and
writes 12 self-contained SVGs into ``assets/``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "metrics.json"
ASSETS_DIR = ROOT / "assets"

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "card_bg": "#0f1623",
        "card_bg_2": "#131c2e",
        "tile_bg": "#141e30",
        "tile_hover": "#19253b",
        "border": "#243249",
        "border_soft": "#1b2638",
        "text": "#f8fafc",
        "text_sub": "#cbd5e1",
        "muted": "#8fa3bf",
        "faint": "#60738f",
        "cyan": "#22d3ee",
        "cyan_soft": "rgba(34,211,238,0.14)",
        "cyan_stroke": "rgba(34,211,238,0.40)",
        "emerald": "#10b981",
        "emerald_soft": "rgba(16,185,129,0.14)",
        "emerald_stroke": "rgba(16,185,129,0.40)",
        "indigo": "#818cf8",
        "indigo_soft": "rgba(129,140,248,0.15)",
        "indigo_stroke": "rgba(129,140,248,0.40)",
        "amber": "#f59e0b",
        "amber_soft": "rgba(245,158,11,0.14)",
        "amber_stroke": "rgba(245,158,11,0.40)",
        "rose": "#fb7185",
        "rose_soft": "rgba(251,113,133,0.14)",
        "grid_dot": "#1e2c43",
        "heat": ["#172235", "#0c4a6e", "#0284c7", "#06b6d4", "#67e8f9"],
        "track": "#1a263a",
        "glow_opacity": "0.22",
        "shadow_color": "#000000",
        "lang_colors": {
            "Jupyter Notebook": "#f59e0b",
            "TypeScript": "#3b82f6",
            "JavaScript": "#eab308",
            "Python": "#22d3ee",
            "Other": "#818cf8",
        },
        "spark_stroke": "#22d3ee",
        "spark_top": "rgba(34,211,238,0.28)",
        "spark_bot": "rgba(34,211,238,0.0)",
    },
    "light": {
        "card_bg": "#f8fafc",
        "card_bg_2": "#f1f5f9",
        "tile_bg": "#ffffff",
        "tile_hover": "#f8fafc",
        "border": "#dce4ef",
        "border_soft": "#e8edf5",
        "text": "#0f172a",
        "text_sub": "#334155",
        "muted": "#52637a",
        "faint": "#75869d",
        "cyan": "#0891b2",
        "cyan_soft": "rgba(8,145,178,0.10)",
        "cyan_stroke": "rgba(8,145,178,0.32)",
        "emerald": "#059669",
        "emerald_soft": "rgba(5,150,105,0.10)",
        "emerald_stroke": "rgba(5,150,105,0.32)",
        "indigo": "#4f46e5",
        "indigo_soft": "rgba(79,70,229,0.09)",
        "indigo_stroke": "rgba(79,70,229,0.30)",
        "amber": "#b45309",
        "amber_soft": "rgba(217,119,6,0.10)",
        "amber_stroke": "rgba(217,119,6,0.32)",
        "rose": "#e11d48",
        "rose_soft": "rgba(225,29,72,0.09)",
        "grid_dot": "#d9e2ef",
        "heat": ["#e8eef5", "#bae6fd", "#38bdf8", "#0284c7", "#0369a1"],
        "track": "#e2e8f0",
        "glow_opacity": "0.14",
        "shadow_color": "#0f172a",
        "lang_colors": {
            "Jupyter Notebook": "#d97706",
            "TypeScript": "#2563eb",
            "JavaScript": "#ca8a04",
            "Python": "#0891b2",
            "Other": "#4f46e5",
        },
        "spark_stroke": "#0891b2",
        "spark_top": "rgba(8,145,178,0.20)",
        "spark_bot": "rgba(8,145,178,0.0)",
    },
}

SANS = "ui-sans-serif, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SFMono-Regular', 'Cascadia Code', Consolas, monospace"


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def fetch_live_metrics(login: str = "pradeep-0918") -> dict[str, Any]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN or GH_TOKEN is required for --refresh")

    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            stargazerCount
            forkCount
            languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name color } }
            }
          }
        }
        allPublic: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) {
          totalCount
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays { contributionCount date weekday }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{login}-profile-dashboard",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    if "errors" in raw:
        raise RuntimeError(f"GraphQL error: {raw['errors']}")
    return normalize_graphql(raw, login)


def normalize_graphql(raw: dict[str, Any], login: str = "pradeep-0918") -> dict[str, Any]:
    u = raw["data"]["user"]
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    peak = max(days, key=lambda d: d["contributionCount"]) if days else {"contributionCount": 0, "date": ""}
    longest = cur = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0
    trail = 0
    rev = list(reversed(days))
    start_idx = 1 if rev and rev[0]["contributionCount"] == 0 else 0
    for d in rev[start_idx:]:
        if d["contributionCount"] > 0:
            trail += 1
        else:
            break

    # Monthly rollup over the trailing 12 full/current months
    monthly_map: dict[str, int] = {}
    for d in days:
        ym = d["date"][:7]
        monthly_map[ym] = monthly_map.get(ym, 0) + d["contributionCount"]
    month_keys = sorted(monthly_map.keys())[-12:]
    monthly = [{"ym": ym, "count": monthly_map[ym]} for ym in month_keys]

    nodes = u["repositories"]["nodes"]
    lang_bytes: dict[str, int] = {}
    for r in nodes:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + edge["size"]
    total_bytes = sum(lang_bytes.values()) or 1
    top_names = ["Jupyter Notebook", "TypeScript", "JavaScript", "Python"]
    languages = []
    other_bytes = 0
    for name, size in sorted(lang_bytes.items(), key=lambda kv: -kv[1]):
        if name in top_names:
            languages.append({"name": name, "bytes": size, "pct": round(size / total_bytes * 100, 1)})
        else:
            other_bytes += size
    if other_bytes > 0:
        languages.append({"name": "Other", "bytes": other_bytes, "pct": round(other_bytes / total_bytes * 100, 1)})

    all_public_total = (
        u["allPublic"]["totalCount"]
        if isinstance(u.get("allPublic"), dict)
        else 45
    )

    return {
        "login": login,
        "updated_date": days[-1]["date"] if days else dt.date.today().isoformat(),
        "date_range": {
            "start": days[0]["date"] if days else "",
            "end": days[-1]["date"] if days else "",
        },
        "repos": {
            "public_total": all_public_total,
            "original_public": u["repositories"]["totalCount"],
            "created_this_year": cc["totalRepositoryContributions"],
            "stars": sum(r["stargazerCount"] for r in nodes),
        },
        "contributions": {
            "total": cal["totalContributions"],
            "commits": cc["totalCommitContributions"],
            "prs": cc["totalPullRequestContributions"],
            "issues": cc["totalIssueContributions"],
            "private": cc["restrictedContributionsCount"],
            "active_days": active_days,
            "days_window": len(days),
            "longest_streak": longest,
            "current_streak": trail,
            "peak_count": peak["contributionCount"],
            "peak_date": peak["date"],
        },
        "monthly": monthly,
        "languages": languages,
        "weeks": weeks,
        "profile": {
            "name": "Pradeep Loganathan",
            "degree_gpa": "8.21",
            "grad_year": "2027",
            "college": "SRM TRP Engineering College, Trichy",
            "hsc_pct": "82.3%",
            "dsa_label": "200+ DSA",
            "sql_label": "50+ SQL",
        },
    }


def fmt_short_date(iso: str) -> str:
    if not iso:
        return ""
    try:
        d = dt.date.fromisoformat(iso)
        return d.strftime("%b %d")
    except ValueError:
        return iso


def fmt_month_year(iso: str) -> str:
    if not iso:
        return ""
    try:
        return dt.date.fromisoformat(iso).strftime("%b %Y")
    except ValueError:
        return iso


def fmt_month(ym: str) -> str:
    try:
        return dt.date.fromisoformat(ym + "-01").strftime("%b")
    except ValueError:
        return ym


def heat_level(count: int) -> int:
    if count <= 0:
        return 0
    if count <= 1:
        return 1
    if count <= 3:
        return 2
    if count <= 6:
        return 3
    return 4


def svg_wrap(w: int, h: int, title: str, desc: str, defs: str, style: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">\n'
        f"  <title id=\"t\">{esc(title)}</title>\n"
        f"  <desc id=\"d\">{esc(desc)}</desc>\n"
        f"  <defs>\n{defs}\n  </defs>\n"
        f"  <style>\n{style}\n  </style>\n"
        f"{body}\n</svg>\n"
    )


def card_base_defs(prefix: str, t: dict[str, Any]) -> str:
    return f"""    <linearGradient id="{prefix}-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['card_bg']}"/>
      <stop offset="100%" stop-color="{t['card_bg_2']}"/>
    </linearGradient>
    <pattern id="{prefix}-dots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="{t['grid_dot']}" opacity="0.55"/>
    </pattern>
    <radialGradient id="{prefix}-glow-c" cx="85%" cy="18%" r="48%">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['cyan']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-glow-i" cx="12%" cy="92%" r="46%">
      <stop offset="0%" stop-color="{t['indigo']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['indigo']}" stop-opacity="0"/>
    </radialGradient>"""


def build_hero(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    p = f"hero-{theme_name}"
    w, h = 1000, 248

    defs = card_base_defs(p, t) + f"""
    <linearGradient id="{p}-accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['cyan']}"/>
      <stop offset="55%" stop-color="{t['indigo']}"/>
      <stop offset="100%" stop-color="{t['emerald']}"/>
    </linearGradient>
    <linearGradient id="{p}-edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="{t['indigo']}" stop-opacity="0.7"/>
    </linearGradient>
    <clipPath id="{p}-clip">
      <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18"/>
    </clipPath>
    <path id="{p}-flow1" d="M 622 86 C 655 86, 655 62, 692 62"/>
    <path id="{p}-flow2" d="M 622 104 C 655 104, 655 130, 692 130"/>
    <path id="{p}-flow3" d="M 796 62 C 828 62, 828 96, 856 96"/>
    <path id="{p}-flow4" d="M 796 130 C 828 130, 828 96, 856 96"/>"""

    style = f"""    .sans {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
    @keyframes pulse {{ 0%,100% {{ opacity: 1; transform: scale(1); }} 50% {{ opacity: 0.45; transform: scale(0.85); }} }}
    @keyframes ring {{ 0% {{ r: 4.5; opacity: 0.85; }} 100% {{ r: 11; opacity: 0; }} }}
    @keyframes dash {{ to {{ stroke-dashoffset: -28; }} }}
    .live-dot {{ animation: pulse 2.2s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
    .live-ring {{ animation: ring 2.2s ease-out infinite; }}
    .pipe-dash {{ stroke-dasharray: 5 9; animation: dash 1.8s linear infinite; }}
    .pipe-dash-slow {{ stroke-dasharray: 4 10; animation: dash 2.4s linear infinite; }}"""

    # Mini animated pipeline topology panel (right side: x=546..972, y=24..194)
    panel = f"""
  <g transform="translate(0,0)">
    <rect x="540" y="24" width="436" height="170" rx="14" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="558" y="45" class="mono" font-size="9.5" font-weight="600" letter-spacing="1.2" fill="{t['faint']}">PIPELINE.TOPOLOGY</text>
    <circle cx="944" cy="41" r="3" fill="{t['emerald']}" class="live-dot"/>
    <text x="952" y="44.5" class="mono" font-size="9" font-weight="600" fill="{t['emerald']}">LIVE</text>
    <line x1="540" y1="53" x2="976" y2="53" stroke="{t['border_soft']}" stroke-width="1"/>

    <!-- Curved connector tracks -->
    <use href="#{p}-flow1" fill="none" stroke="{t['border']}" stroke-width="2"/>
    <use href="#{p}-flow2" fill="none" stroke="{t['border']}" stroke-width="2"/>
    <use href="#{p}-flow3" fill="none" stroke="{t['border']}" stroke-width="2"/>
    <use href="#{p}-flow4" fill="none" stroke="{t['border']}" stroke-width="2"/>

    <!-- Animated dashes -->
    <use href="#{p}-flow1" fill="none" stroke="{t['cyan']}" stroke-width="1.8" class="pipe-dash" opacity="0.85"/>
    <use href="#{p}-flow2" fill="none" stroke="{t['indigo']}" stroke-width="1.8" class="pipe-dash-slow" opacity="0.85"/>
    <use href="#{p}-flow3" fill="none" stroke="{t['emerald']}" stroke-width="1.8" class="pipe-dash" opacity="0.85"/>
    <use href="#{p}-flow4" fill="none" stroke="{t['emerald']}" stroke-width="1.8" class="pipe-dash-slow" opacity="0.85"/>

    <!-- Flowing glowing packets -->
    <circle r="3.4" fill="{t['cyan']}">
      <animateMotion dur="2.1s" repeatCount="indefinite"><mpath href="#{p}-flow1"/></animateMotion>
    </circle>
    <circle r="3.2" fill="{t['indigo']}">
      <animateMotion dur="2.6s" begin="0.7s" repeatCount="indefinite"><mpath href="#{p}-flow2"/></animateMotion>
    </circle>
    <circle r="3.4" fill="{t['emerald']}">
      <animateMotion dur="2.0s" begin="0.4s" repeatCount="indefinite"><mpath href="#{p}-flow3"/></animateMotion>
    </circle>
    <circle r="3.2" fill="{t['amber']}">
      <animateMotion dur="2.4s" begin="1.1s" repeatCount="indefinite"><mpath href="#{p}-flow4"/></animateMotion>
    </circle>

    <!-- Node 1: Events -->
    <rect x="556" y="75" width="66" height="42" rx="9" fill="{t['card_bg']}" stroke="{t['cyan_stroke']}" stroke-width="1.2"/>
    <text x="589" y="94" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{t['cyan']}">RAW</text>
    <text x="589" y="107" text-anchor="middle" class="sans" font-size="8.5" fill="{t['muted']}">Events/CSV</text>

    <!-- Node 2a: Stream -->
    <rect x="692" y="42" width="104" height="40" rx="9" fill="{t['card_bg']}" stroke="{t['cyan_stroke']}" stroke-width="1.2"/>
    <text x="744" y="60" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{t['text']}">KAFKA &#183; SPARK</text>
    <text x="744" y="73" text-anchor="middle" class="sans" font-size="8.5" fill="{t['muted']}">Stream Spec</text>

    <!-- Node 2b: Batch/SQL -->
    <rect x="692" y="110" width="104" height="40" rx="9" fill="{t['card_bg']}" stroke="{t['indigo_stroke']}" stroke-width="1.2"/>
    <text x="744" y="128" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{t['text']}">DUCKDB &#183; SQL</text>
    <text x="744" y="141" text-anchor="middle" class="sans" font-size="8.5" fill="{t['muted']}">Audit &amp; Parity</text>

    <!-- Node 3: Serve -->
    <rect x="856" y="75" width="104" height="42" rx="9" fill="{t['emerald_soft']}" stroke="{t['emerald_stroke']}" stroke-width="1.2"/>
    <text x="908" y="94" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{t['emerald']}">BI &#183; ML &#183; PDF</text>
    <text x="908" y="107" text-anchor="middle" class="sans" font-size="8.5" fill="{t['text_sub']}">Decisions</text>

    <!-- Mini bottom status line inside topology card -->
    <rect x="556" y="164" width="404" height="20" rx="6" fill="{t['card_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="568" y="177.5" class="mono" font-size="9" fill="{t['muted']}">$ zippto_audit  <tspan fill="{t['emerald']}">&#10003; 48/48 tests</tspan>  &#183;  <tspan fill="{t['cyan']}">67/67 SQL=Pandas</tspan>  &#183;  <tspan fill="{t['indigo']}">0.0 diff</tspan></text>
  </g>"""

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-dots)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-glow-c)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-glow-i)"/>
    <rect x="0" y="0" width="{w}" height="3.5" fill="url(#{p}-accent)"/>

    <!-- Left: Identity Block -->
    <g>
      <rect x="30" y="28" width="250" height="24" rx="12" fill="{t['emerald_soft']}" stroke="{t['emerald_stroke']}" stroke-width="1"/>
      <circle cx="44" cy="40" r="4.5" fill="none" stroke="{t['emerald']}" stroke-width="1.2" class="live-ring"/>
      <circle cx="44" cy="40" r="3.4" fill="{t['emerald']}" class="live-dot"/>
      <text x="56" y="43.5" class="mono" font-size="10" font-weight="700" letter-spacing="0.6" fill="{t['emerald']}">OPEN TO 2027 DATA ENG ROLES</text>

      <text x="30" y="96" class="sans" font-size="40" font-weight="800" letter-spacing="-1.1" fill="{t['text']}">Pradeep Loganathan</text>
      <text x="30" y="124" class="sans" font-size="15.5" font-weight="500" fill="{t['text_sub']}">Final-Year B.E. CSE &#183; <tspan fill="{t['cyan']}" font-weight="700">Data Engineering</tspan>, Analytics &amp; ML</text>
      <text x="30" y="150" class="sans" font-size="12.5" fill="{t['muted']}">Building reliable pipelines, verifying every metric with SQL &amp; Python,</text>
      <text x="30" y="168" class="sans" font-size="12.5" fill="{t['muted']}">and turning raw operational data into clear executive decisions.</text>

      <!-- Info chips -->
      <rect x="30" y="182" width="178" height="22" rx="6" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
      <text x="119" y="196.5" text-anchor="middle" class="mono" font-size="9.5" fill="{t['text_sub']}">SRM TRP &#183; Trichy &#183; GPA {esc(m['profile']['degree_gpa'])}</text>
      <rect x="216" y="182" width="104" height="22" rx="6" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
      <text x="268" y="196.5" text-anchor="middle" class="mono" font-size="9.5" fill="{t['text_sub']}">Class of {esc(m['profile']['grad_year'])}</text>
      <rect x="328" y="182" width="112" height="22" rx="6" fill="{t['cyan_soft']}" stroke="{t['cyan_stroke']}" stroke-width="1"/>
      <text x="384" y="196.5" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{t['cyan']}">@pradeep-0918</text>
    </g>

    {panel}

    <!-- Bottom micro telemetry ticker bar -->
    <line x1="24" y1="216" x2="976" y2="216" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="30" y="235" class="mono" font-size="10" fill="{t['faint']}">STACK  <tspan fill="{t['muted']}">python  &#183;  sql  &#183;  duckdb  &#183;  postgresql  &#183;  kafka  &#183;  spark  &#183;  airflow  &#183;  parquet  &#183;  streamlit  &#183;  gcp  &#183;  docker</tspan></text>
    <text x="970" y="235" text-anchor="end" class="mono" font-size="9.5" fill="{t['faint']}">SYNC {esc(m['updated_date'])}</text>
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="18" fill="none" stroke="{t['border']}" stroke-width="1.2"/>"""

    return svg_wrap(
        w, h,
        "Pradeep Loganathan — Data Engineering & Analytics",
        "Animated Bento hero card with live pipeline topology for pradeep-0918.",
        defs, style, body,
    )


def build_telemetry(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    p = f"tel-{theme_name}"
    w, h = 1000, 292
    c = m["contributions"]
    r = m["repos"]
    weeks = m["weeks"]
    monthly = m["monthly"]
    langs = m["languages"]

    defs = card_base_defs(p, t) + f"""
    <linearGradient id="{p}-spark" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t['cyan']}" stop-opacity="0.01"/>
    </linearGradient>
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18"/></clipPath>"""

    style = f"""    .sans {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
    @keyframes blink {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    .cell-live {{ animation: blink 2.4s ease-in-out infinite; }}"""

    # Left Panel: 2x2 KPI bento tiles (x=24..284, y=50..268)
    kpis = [
        (24, 54, "CONTRIBUTIONS", str(c["total"]), f"{c['commits']} commits · {c['private']} private", t["cyan"]),
        (158, 54, "PUBLIC REPOS", str(r["public_total"]), f"{r['original_public']} orig · {r['created_this_year']} new (1y)", t["indigo"]),
        (24, 152, "ACTIVE DAYS", str(c["active_days"]), f"Best streak: {c['longest_streak']}d · Now: {c['current_streak']}d", t["emerald"]),
        (158, 152, "B.E. CSE GPA", m["profile"]["degree_gpa"], f"SRM TRP · {m['profile']['grad_year']}", t["amber"]),
    ]
    kpi_svg = []
    for x, y, lbl, val, sub, accent in kpis:
        kpi_svg.append(
            f'<rect x="{x}" y="{y}" width="124" height="86" rx="12" fill="{t["tile_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="{x+14}" y="{y+14}" width="18" height="3" rx="1.5" fill="{accent}"/>'
            f'<text x="{x+14}" y="{y+32}" class="mono" font-size="8.6" font-weight="600" letter-spacing="0.6" fill="{t["faint"]}">{esc(lbl)}</text>'
            f'<text x="{x+14}" y="{y+61}" class="sans" font-size="28" font-weight="800" letter-spacing="-0.8" fill="{t["text"]}">{esc(val)}</text>'
            f'<text x="{x+14}" y="{y+76}" class="sans" font-size="9" fill="{t["muted"]}">{esc(sub)}</text>'
        )

    # Center Panel: Real 53-week Contribution Heatmap + Monthly Sparkline (x=302..704, y=54..240)
    hx, hy = 302, 54
    hw, hh = 404, 184
    cell = 5.4
    gap = 1.65
    step = cell + gap
    grid_x = hx + 16
    grid_y = hy + 38
    hm_cells = []
    num_weeks = min(len(weeks), 53)
    start_w = len(weeks) - num_weeks
    last_active_pos = None
    for wi, wk in enumerate(weeks[start_w:]):
        for day in wk["contributionDays"]:
            wd = day["weekday"]
            cnt = day["contributionCount"]
            lvl = heat_level(cnt)
            cx = grid_x + wi * step
            cy = grid_y + wd * step
            cls = ' class="cell-live"' if (day["date"] == c["peak_date"] and cnt > 0) else ""
            if wi == num_weeks - 1 and cnt > 0:
                last_active_pos = (cx, cy)
            hm_cells.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="1.3" '
                f'fill="{t["heat"][lvl]}"{cls}/>'
            )
    if last_active_pos:
        lx, ly = last_active_pos
        hm_cells.append(
            f'<rect x="{lx-1:.1f}" y="{ly-1:.1f}" width="{cell+2:.1f}" height="{cell+2:.1f}" rx="1.8" '
            f'fill="none" stroke="{t["emerald"]}" stroke-width="1" class="cell-live"/>'
        )

    # Monthly labels & sparkline inside center panel
    sx, sy, sw, sh = hx + 16, hy + 114, hw - 32, 46
    max_mc = max((item["count"] for item in monthly), default=1) or 1
    pts = []
    n_m = max(len(monthly), 1)
    for i, item in enumerate(monthly):
        px = sx + (i / max(n_m - 1, 1)) * sw
        py = sy + sh - (item["count"] / max_mc) * (sh - 16)
        pts.append((px, py, item))
    line_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py, _ in pts)
    area_d = line_d + f" L {pts[-1][0]:.1f} {sy+sh:.1f} L {pts[0][0]:.1f} {sy+sh:.1f} Z"
    peak_m = max(monthly, key=lambda item: item["count"]) if monthly else {"ym": "", "count": 0}
    month_lbls = []
    for i, (px, py, item) in enumerate(pts):
        if i in (0, 2, 4, 6, 8, 10, len(pts) - 1):
            anchor = "start" if i == 0 else ("end" if i == len(pts) - 1 else "middle")
            month_lbls.append(
                f'<text x="{px:.1f}" y="{sy+sh+12:.1f}" text-anchor="{anchor}" class="mono" font-size="7.8" fill="{t["faint"]}">{esc(fmt_month(item["ym"]))}</text>'
            )
    peak_dot = ""
    for px, py, item in pts:
        if item["ym"] == peak_m["ym"]:
            peak_dot = (
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{t["cyan"]}"/>'
                f'<text x="{px:.1f}" y="{py-8:.1f}" text-anchor="middle" class="mono" font-size="8.2" font-weight="700" fill="{t["cyan"]}">{item["count"]}</text>'
            )
            break

    # Right Panel: Language Mix (x=724..976, y=54..238)
    lx, ly, lw, lh = 724, 54, 252, 184
    bar_x, bar_y, bar_w, bar_h = lx + 16, ly + 42, lw - 32, 10
    cur_x = bar_x
    stacked = []
    for i, lg in enumerate(langs):
        seg_w = max((lg["pct"] / 100.0) * bar_w, 3 if lg["pct"] > 0 else 0)
        if i == len(langs) - 1:
            seg_w = max(bar_x + bar_w - cur_x, 0)
        col = t["lang_colors"].get(lg["name"], t["indigo"])
        stacked.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>')
        cur_x += seg_w

    lang_rows = []
    row_y = ly + 70
    for lg in langs:
        col = t["lang_colors"].get(lg["name"], t["indigo"])
        disp = "Jupyter (.ipynb)" if lg["name"] == "Jupyter Notebook" else lg["name"]
        pct_str = f"{lg['pct']:.1f}%"
        lang_rows.append(
            f'<circle cx="{lx+20}" cy="{row_y-3}" r="3.6" fill="{col}"/>'
            f'<text x="{lx+31}" y="{row_y}" class="sans" font-size="11" font-weight="600" fill="{t["text_sub"]}">{esc(disp)}</text>'
            f'<text x="{lx+lw-16}" y="{row_y}" text-anchor="end" class="mono" font-size="10.5" font-weight="600" fill="{t["muted"]}">{esc(pct_str)}</text>'
        )
        row_y += 19

    # Legend squares for heatmap (generous spacing between Less, squares, More)
    legend_sq = "".join(
        f'<rect x="{hx + hw - 93 + i*10}" y="{hy+14}" width="7" height="7" rx="1.5" fill="{col}"/>'
        for i, col in enumerate(t["heat"])
    )

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-glow-c)" opacity="0.7"/>

    <!-- Section Header -->
    <text x="26" y="32" class="mono" font-size="10.5" font-weight="700" letter-spacing="1.4" fill="{t['cyan']}">01 &#183; TELEMETRY</text>
    <text x="150" y="32" class="sans" font-size="12.5" font-weight="600" fill="{t['muted']}">Live GitHub Activity Snapshot</text>
    <text x="974" y="32" text-anchor="end" class="mono" font-size="9.5" fill="{t['faint']}">{esc(fmt_month_year(m['date_range']['start']))} &#8211; {esc(fmt_month_year(m['date_range']['end']))} &#183; auto-synced weekly</text>

    <!-- Left 2x2 KPI tiles -->
    {"".join(kpi_svg)}

    <!-- Center Heatmap + Monthly Velocity -->
    <rect x="{hx}" y="{hy}" width="{hw}" height="{hh}" rx="12" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="{hx+16}" y="{hy+21}" class="mono" font-size="9" font-weight="700" letter-spacing="0.8" fill="{t['faint']}">CONTRIBUTION MATRIX (53W)</text>
    <text x="{hx+hw-99}" y="{hy+21}" text-anchor="end" class="mono" font-size="8.0" fill="{t['faint']}">Less</text>
    {legend_sq}
    <text x="{hx+hw-16}" y="{hy+21}" text-anchor="end" class="mono" font-size="8.0" fill="{t['faint']}">More</text>
    {"".join(hm_cells)}
    <text x="{hx+16}" y="{hy+106}" class="mono" font-size="8.5" font-weight="700" letter-spacing="0.7" fill="{t['faint']}">MONTHLY VELOCITY &#183; PEAK {esc(peak_m['count'])} IN {esc(fmt_month(peak_m['ym']).upper())}</text>
    <line x1="{sx}" y1="{sy+sh}" x2="{sx+sw}" y2="{sy+sh}" stroke="{t['border_soft']}" stroke-width="1"/>
    <path d="{area_d}" fill="url(#{p}-spark)"/>
    <path d="{line_d}" fill="none" stroke="{t['spark_stroke']}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    {peak_dot}
    {"".join(month_lbls)}

    <!-- Right Language Mix -->
    <rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="12" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="{lx+16}" y="{ly+21}" class="mono" font-size="9" font-weight="700" letter-spacing="0.8" fill="{t['faint']}">CODEBASE MIX</text>
    <text x="{lx+lw-16}" y="{ly+21}" text-anchor="end" class="mono" font-size="8.5" fill="{t['muted']}">{r['original_public']} repos</text>
    <g>
      <clipPath id="{p}-barclip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/></clipPath>
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{t['track']}"/>
      <g clip-path="url(#{p}-barclip)">{"".join(stacked)}</g>
    </g>
    {"".join(lang_rows)}
    <line x1="{lx+16}" y1="{ly+lh-25}" x2="{lx+lw-16}" y2="{ly+lh-25}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="{lx+16}" y="{ly+lh-10}" class="sans" font-size="8.8" fill="{t['faint']}">Byte share &#183; core pipelines use Python, SQL &amp; Parquet</text>

    <!-- Bottom footer micro-strip -->
    <text x="26" y="272" class="mono" font-size="9.5" fill="{t['faint']}">PEAK DAY: <tspan fill="{t['text_sub']}">{esc(c['peak_count'])} contribs ({esc(c['peak_date'])})</tspan>   &#183;   WINDOW: <tspan fill="{t['text_sub']}">{c['days_window']} days</tspan>   &#183;   SOURCE: <tspan fill="{t['text_sub']}">GitHub GraphQL API (no third-party proxy)</tspan></text>
    <text x="974" y="272" text-anchor="end" class="mono" font-size="9.5" fill="{t['emerald']}">&#9679; VERIFIED</text>
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="18" fill="none" stroke="{t['border']}" stroke-width="1.2"/>"""

    return svg_wrap(
        w, h,
        "GitHub Telemetry Bento Dashboard",
        f"{c['total']} contributions, {r['public_total']} public repos, 53-week heatmap and language mix for pradeep-0918.",
        defs, style, body,
    )


def build_projects(theme_name: str) -> str:
    t = THEMES[theme_name]
    p = f"proj-{theme_name}"
    w, h = 1000, 326

    defs = card_base_defs(p, t) + f"""
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18"/></clipPath>"""

    style = f"""    .sans {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
    @keyframes dotp {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.4; }} }}
    .pdot {{ animation: dotp 2.5s ease-in-out infinite; }}"""

    cards = [
        {
            "x": 24, "y": 54, "badge": "FLAGSHIP · DEC 2026", "accent": t["cyan"], "soft": t["cyan_soft"], "stroke": t["cyan_stroke"],
            "title": "zippto-night-owl",
            "line1": "Unit economics & free-delivery experiment audit for quick commerce.",
            "line2": "Includes 16-page CFO PDF, Streamlit app & guarded Text-to-SQL chat.",
            "tags": ["DuckDB", "Python", "Streamlit", "Parquet"],
            "stat": "48/48 tests · 0.0 SQL diff",
            "glyph": f'<polyline points="426,76 436,72 446,79 456,66 466,70 474,62" fill="none" stroke="{t["cyan"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="474" cy="62" r="2.6" fill="{t["cyan"]}"/>',
        },
        {
            "x": 510, "y": 54, "badge": "ARCHITECTURE SPEC · SEP 2026", "accent": t["indigo"], "soft": t["indigo_soft"], "stroke": t["indigo_stroke"],
            "title": "Real-Time Clickstream Pipeline",
            "line1": "Design doc for ingesting clickstream events with window analytics",
            "line2": "& anomaly detection into PostgreSQL for live dashboard monitoring.",
            "tags": ["Kafka", "Spark Streaming", "PostgreSQL"],
            "stat": "System spec · README published",
            "glyph": f'<circle cx="916" cy="70" r="3" fill="{t["indigo"]}"/><line x1="919" y1="70" x2="934" y2="70" stroke="{t["indigo"]}" stroke-width="1.4" stroke-dasharray="2 2"/><circle cx="937" cy="70" r="3" fill="{t["cyan"]}"/><line x1="940" y1="70" x2="955" y2="70" stroke="{t["indigo"]}" stroke-width="1.4" stroke-dasharray="2 2"/><circle cx="958" cy="70" r="3" fill="{t["emerald"]}"/>',
        },
        {
            "x": 24, "y": 182, "badge": "FULL-STACK · 2025 INTERNSHIP", "accent": t["emerald"], "soft": t["emerald_soft"], "stroke": t["emerald_stroke"],
            "title": "1M1B Carbon & AI Verification",
            "line1": "Full-stack carbon-credit tracking & SME environmental impact app",
            "line2": "built with client/server/shared architecture during 1M1B internship.",
            "tags": ["TypeScript", "ML", "Blockchain"],
            "stat": "1M1B · client + server",
            "glyph": f'<path d="M454 190 l10 4 v8 c0 6 -4.5 10 -10 12 c-5.5 -2 -10 -6 -10 -12 v-8 z" fill="none" stroke="{t["emerald"]}" stroke-width="1.6" stroke-linejoin="round"/><polyline points="450,202 453,205 459,198" fill="none" stroke="{t["emerald"]}" stroke-width="1.6" stroke-linecap="round"/>',
        },
        {
            "x": 510, "y": 182, "badge": "KNOWLEDGE & WEB · 2026", "accent": t["amber"], "soft": t["amber_soft"], "stroke": t["amber_stroke"],
            "title": "DE Obsidian Vault & CN-Website",
            "line1": "Curated Data Engineering notes (SQL, Spark, Kafka, DSA, CN) paired",
            "line2": "with an interactive TypeScript/Vite Computer Networks learning app.",
            "tags": ["Obsidian", "SQL", "TypeScript", "Vite"],
            "stat": "Open study hub + web guide",
            "glyph": f'<rect x="930" y="191" width="18" height="22" rx="3" fill="none" stroke="{t["amber"]}" stroke-width="1.5"/><line x1="934" y1="198" x2="944" y2="198" stroke="{t["amber"]}" stroke-width="1.4"/><line x1="934" y1="203" x2="944" y2="203" stroke="{t["amber"]}" stroke-width="1.4"/><line x1="934" y1="208" x2="940" y2="208" stroke="{t["amber"]}" stroke-width="1.4"/>',
        },
    ]

    cards_svg = []
    cw, ch = 466, 114
    for c in cards:
        x, y = c["x"], c["y"]
        # Badge width approximation
        bw = len(c["badge"]) * 6.3 + 26
        chips = []
        tx = x + 16
        for tg in c["tags"]:
            tw = len(tg) * 5.9 + 16
            chips.append(
                f'<rect x="{tx:.1f}" y="{y+82}" width="{tw:.1f}" height="19" rx="5" fill="{t["card_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
                f'<text x="{tx+tw/2:.1f}" y="{y+94.8}" text-anchor="middle" class="mono" font-size="8.6" font-weight="600" fill="{t["text_sub"]}">{esc(tg)}</text>'
            )
            tx += tw + 6

        cards_svg.append(
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="13" fill="{t["tile_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="{x}" y="{y+14}" width="3" height="24" rx="1.5" fill="{c["accent"]}"/>'
            f'<rect x="{x+16}" y="{y+12}" width="{bw:.1f}" height="18" rx="9" fill="{c["soft"]}" stroke="{c["stroke"]}" stroke-width="0.9"/>'
            f'<circle cx="{x+26}" cy="{y+21}" r="2.6" fill="{c["accent"]}" class="pdot"/>'
            f'<text x="{x+34}" y="{y+24}" class="mono" font-size="8.3" font-weight="700" letter-spacing="0.4" fill="{c["accent"]}">{esc(c["badge"])}</text>'
            f'{c["glyph"]}'
            f'<text x="{x+16}" y="{y+48}" class="sans" font-size="16" font-weight="800" letter-spacing="-0.3" fill="{t["text"]}">{esc(c["title"])}</text>'
            f'<text x="{x+16}" y="{y+63}" class="sans" font-size="10.8" fill="{t["muted"]}">{esc(c["line1"])}</text>'
            f'<text x="{x+16}" y="{y+75}" class="sans" font-size="10.8" fill="{t["muted"]}">{esc(c["line2"])}</text>'
            f'{"".join(chips)}'
            f'<text x="{x+cw-16}" y="{y+95}" text-anchor="end" class="mono" font-size="8.5" fill="{t["faint"]}">{esc(c["stat"])}</text>'
        )

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-glow-i)" opacity="0.6"/>
    <text x="26" y="32" class="mono" font-size="10.5" font-weight="700" letter-spacing="1.4" fill="{t['indigo']}">02 &#183; CASE STUDIES</text>
    <text x="166" y="32" class="sans" font-size="12.5" font-weight="600" fill="{t['muted']}">Selected Engineering Work</text>
    <text x="974" y="32" text-anchor="end" class="mono" font-size="9.5" fill="{t['faint']}">Direct clickable links below &#8595;</text>
    {"".join(cards_svg)}
    <text x="26" y="311" class="mono" font-size="9" fill="{t['faint']}">ALSO SHIPPED:  <tspan fill="{t['text_sub']}">restaurant-intelligence-system</tspan>  &#183;  <tspan fill="{t['text_sub']}">WordCountProgram (Hadoop)</tspan>  &#183;  <tspan fill="{t['text_sub']}">DSA (Java)</tspan>  &#183;  <tspan fill="{t['text_sub']}">Cryptography mini-project (TS + PL/pgSQL)</tspan></text>
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="18" fill="none" stroke="{t['border']}" stroke-width="1.2"/>"""

    return svg_wrap(
        w, h,
        "Featured Engineering Projects",
        "2x2 Bento showcase of flagship repositories: zippto-night-owl, Real-Time Clickstream Pipeline spec, 1M1B Carbon Verification, and DE Obsidian Vault + CN-Website.",
        defs, style, body,
    )


def build_stack(theme_name: str) -> str:
    t = THEMES[theme_name]
    p = f"stk-{theme_name}"
    w, h = 1000, 260

    defs = card_base_defs(p, t) + f"""
    <linearGradient id="{p}-flowgrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['cyan']}"/>
      <stop offset="50%" stop-color="{t['indigo']}"/>
      <stop offset="100%" stop-color="{t['emerald']}"/>
    </linearGradient>
    <path id="{p}-barpath" d="M 46 219 L 954 219"/>
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18"/></clipPath>"""

    style = f"""    .sans {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
    @keyframes flowd {{ to {{ stroke-dashoffset: -36; }} }}
    .flowline {{ stroke-dasharray: 6 12; animation: flowd 2.2s linear infinite; }}"""

    cols = [
        ("INGEST & STREAM", t["cyan"], t["cyan_soft"], ["Apache Kafka", "Apache Hadoop", "Apache Airflow", "Hive · HBase", "ETL / ELT", "RT Streaming"]),
        ("PROCESS & QUERY", t["indigo"], t["indigo_soft"], ["Python", "SQL", "DuckDB", "Apache Spark", "Pandas · NumPy", "Java · Scala · C"]),
        ("STORE & SERVE", t["emerald"], t["emerald_soft"], ["PostgreSQL", "MySQL", "MongoDB", "Parquet (ZSTD)", "Streamlit", "TS · Vite"]),
        ("ML, CLOUD & OPS", t["amber"], t["amber_soft"], ["Scikit-Learn", "PyTorch", "TensorFlow", "Google Cloud", "Docker · Linux", "Git · Figma"]),
    ]

    col_svg = []
    cw = 228
    gap = 13
    for i, (title, accent, soft, items) in enumerate(cols):
        x = 24 + i * (cw + gap)
        y = 52
        ch = 140
        rows = []
        for j, item in enumerate(items):
            rx = x + 11 + (j % 2) * 105
            ry = y + 40 + (j // 2) * 30
            tw = 101
            rows.append(
                f'<rect x="{rx}" y="{ry}" width="{tw}" height="23" rx="6" fill="{t["card_bg"]}" stroke="{t["border_soft"]}" stroke-width="1"/>'
                f'<text x="{rx+tw/2}" y="{ry+14.8}" text-anchor="middle" class="sans" font-size="9.1" font-weight="600" fill="{t["text_sub"]}">{esc(item)}</text>'
            )
        col_svg.append(
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="12" fill="{t["tile_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="{x+14}" y="{y+14}" width="8" height="8" rx="2.5" fill="{accent}"/>'
            f'<text x="{x+28}" y="{y+21.5}" class="mono" font-size="9.2" font-weight="700" letter-spacing="0.7" fill="{t["text"]}">{esc(title)}</text>'
            f'<line x1="{x+14}" y1="{y+30}" x2="{x+cw-14}" y2="{y+30}" stroke="{t["border_soft"]}" stroke-width="1"/>'
            f'{"".join(rows)}'
        )

    stages = [
        (76, "INGEST", t["cyan"]),
        (288, "CLEAN & AUDIT", t["cyan"]),
        (500, "BATCH / STREAM", t["indigo"]),
        (712, "ML & MODEL", t["indigo"]),
        (924, "SERVE & DECIDE", t["emerald"]),
    ]
    stage_svg = [
        f'<line x1="76" y1="219" x2="924" y2="219" stroke="{t["border"]}" stroke-width="2.5"/>',
        f'<line x1="76" y1="219" x2="924" y2="219" stroke="url(#{p}-flowgrad)" stroke-width="2.5" class="flowline"/>',
        f'<circle r="3.6" fill="{t["cyan"]}"><animateMotion dur="4.2s" repeatCount="indefinite"><mpath href="#{p}-barpath"/></animateMotion></circle>',
        f'<circle r="3.2" fill="{t["emerald"]}"><animateMotion dur="4.2s" begin="2.1s" repeatCount="indefinite"><mpath href="#{p}-barpath"/></animateMotion></circle>',
    ]
    for sx, lbl, col in stages:
        stage_svg.append(
            f'<circle cx="{sx}" cy="219" r="5.5" fill="{t["card_bg"]}" stroke="{col}" stroke-width="2.2"/>'
            f'<text x="{sx}" y="238" text-anchor="middle" class="mono" font-size="8.6" font-weight="700" letter-spacing="0.6" fill="{t["muted"]}">{esc(lbl)}</text>'
        )

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-glow-c)" opacity="0.5"/>
    <text x="26" y="32" class="mono" font-size="10.5" font-weight="700" letter-spacing="1.4" fill="{t['emerald']}">03 &#183; ARCHITECTURE</text>
    <text x="172" y="32" class="sans" font-size="12.5" font-weight="600" fill="{t['muted']}">Technical Stack &amp; Data Pipeline Flow</text>
    <text x="974" y="32" text-anchor="end" class="mono" font-size="9.5" fill="{t['faint']}">End-to-end engineering lifecycle</text>
    {"".join(col_svg)}
    {"".join(stage_svg)}
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="18" fill="none" stroke="{t['border']}" stroke-width="1.2"/>"""

    return svg_wrap(
        w, h,
        "Tech Stack & Data Pipeline Flow",
        "4-column Bento matrix covering Ingest & Stream, Process & Query, Store & Serve, and ML/Cloud/Ops with an animated pipeline lifecycle bar.",
        defs, style, body,
    )


def build_profile(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    p = f"prof-{theme_name}"
    w, h = 1000, 240

    defs = card_base_defs(p, t) + f"""
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18"/></clipPath>"""
    style = f"""    .sans {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}"""

    # Column 1: Experience (x=24..446)
    exp = f"""
    <rect x="24" y="52" width="424" height="164" rx="13" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="42" y="74" class="mono" font-size="9" font-weight="700" letter-spacing="0.9" fill="{t['cyan']}">EXPERIENCE</text>
    <rect x="318" y="61" width="112" height="18" rx="9" fill="{t['cyan_soft']}" stroke="{t['cyan_stroke']}" stroke-width="0.9"/>
    <text x="374" y="73" text-anchor="middle" class="mono" font-size="8.2" font-weight="700" fill="{t['cyan']}">SEP &#8211; DEC 2025</text>

    <text x="42" y="100" class="sans" font-size="15.5" font-weight="800" fill="{t['text']}">Data Engineer &amp; ML Intern</text>
    <text x="42" y="117" class="sans" font-size="11.5" font-weight="600" fill="{t['text_sub']}">1M1B Foundation &#183; Remote</text>
    <line x1="42" y1="127" x2="430" y2="127" stroke="{t['border_soft']}" stroke-width="1"/>

    <circle cx="47" cy="144" r="2.6" fill="{t['cyan']}"/>
    <text x="58" y="147.5" class="sans" font-size="11" fill="{t['muted']}">Built scalable data workflows for carbon-credit tracking.</text>
    <circle cx="47" cy="164" r="2.6" fill="{t['cyan']}"/>
    <text x="58" y="167.5" class="sans" font-size="11" fill="{t['muted']}">Integrated Python ML models with a blockchain platform.</text>
    <circle cx="47" cy="184" r="2.6" fill="{t['cyan']}"/>
    <text x="58" y="187.5" class="sans" font-size="11" fill="{t['muted']}">Designed ingestion pipelines for real-time green-credit reporting.</text>
    <circle cx="47" cy="204" r="2.6" fill="{t['cyan']}"/>
    <text x="58" y="207.5" class="sans" font-size="11" fill="{t['muted']}">Developed SME environmental impact scoring analytics.</text>"""

    # Column 2: Hackathons & Milestones (x=462..736)
    ach = f"""
    <rect x="462" y="52" width="276" height="164" rx="13" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="480" y="74" class="mono" font-size="9" font-weight="700" letter-spacing="0.9" fill="{t['amber']}">HACKATHONS &amp; HONORS</text>

    <rect x="480" y="88" width="240" height="36" rx="8" fill="{t['card_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="492" y="103" class="sans" font-size="11" font-weight="700" fill="{t['text']}">Ceronix'25 &#183; National 30-Hr Finalist</text>
    <text x="492" y="117" class="sans" font-size="9.5" fill="{t['muted']}">SRM Easwari Engineering College &#183; 2025</text>

    <rect x="480" y="130" width="240" height="36" rx="8" fill="{t['card_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="492" y="145" class="sans" font-size="11" font-weight="700" fill="{t['text']}">Sindhanni AI Hackathon &#183; Finalist</text>
    <text x="492" y="159" class="sans" font-size="9.5" fill="{t['muted']}">SRM TRP Engineering College &#183; 2025</text>

    <rect x="480" y="172" width="240" height="34" rx="8" fill="{t['emerald_soft']}" stroke="{t['emerald_stroke']}" stroke-width="0.9"/>
    <text x="492" y="187" class="sans" font-size="10.8" font-weight="700" fill="{t['emerald']}">1M1B Green Volunteer</text>
    <text x="492" y="200" class="sans" font-size="9.4" fill="{t['text_sub']}">Selected from 800+ applicants</text>"""

    # Column 3: Education & Problem Solving (x=752..976)
    edu = f"""
    <rect x="752" y="52" width="224" height="164" rx="13" fill="{t['tile_bg']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="770" y="74" class="mono" font-size="9" font-weight="700" letter-spacing="0.9" fill="{t['indigo']}">EDUCATION &amp; DSA</text>

    <circle cx="775" cy="96" r="4" fill="{t['indigo']}"/>
    <line x1="775" y1="100" x2="775" y2="140" stroke="{t['border']}" stroke-width="1.5"/>
    <text x="787" y="99" class="sans" font-size="11.5" font-weight="800" fill="{t['text']}">B.E. CSE &#183; 2023&#8211;2027</text>
    <text x="787" y="113" class="sans" font-size="9.6" fill="{t['muted']}">SRM TRP, Trichy</text>
    <text x="787" y="126" class="mono" font-size="9.5" font-weight="700" fill="{t['emerald']}">GPA {esc(m['profile']['degree_gpa'])} / 10</text>

    <circle cx="775" cy="145" r="3.5" fill="{t['faint']}"/>
    <text x="787" y="148" class="sans" font-size="10.8" font-weight="700" fill="{t['text_sub']}">HSC &#183; 2023 &#183; {esc(m['profile']['hsc_pct'])}</text>
    <text x="787" y="161" class="sans" font-size="9.3" fill="{t['muted']}">MVM HSS, Hosur</text>

    <line x1="770" y1="173" x2="958" y2="173" stroke="{t['border_soft']}" stroke-width="1"/>
    <rect x="770" y="182" width="94" height="24" rx="6" fill="{t['indigo_soft']}" stroke="{t['indigo_stroke']}" stroke-width="0.9"/>
    <text x="817" y="197.5" text-anchor="middle" class="mono" font-size="9.4" font-weight="700" fill="{t['indigo']}">{esc(m['profile']['dsa_label'])}</text>
    <rect x="872" y="182" width="86" height="24" rx="6" fill="{t['amber_soft']}" stroke="{t['amber_stroke']}" stroke-width="0.9"/>
    <text x="915" y="197.5" text-anchor="middle" class="mono" font-size="9.4" font-weight="700" fill="{t['amber']}">{esc(m['profile']['sql_label'])}</text>"""

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-glow-i)" opacity="0.45"/>
    <text x="26" y="32" class="mono" font-size="10.5" font-weight="700" letter-spacing="1.4" fill="{t['amber']}">04 &#183; BACKGROUND</text>
    <text x="166" y="32" class="sans" font-size="12.5" font-weight="600" fill="{t['muted']}">Experience, Hackathons &amp; Academics</text>
    <text x="974" y="32" text-anchor="end" class="mono" font-size="9.5" fill="{t['faint']}">LeetCode &#183; GFG &#183; HackerRank</text>
    {exp}
    {ach}
    {edu}
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="18" fill="none" stroke="{t['border']}" stroke-width="1.2"/>"""

    return svg_wrap(
        w, h,
        "Experience, Achievements and Education",
        "Bento profile card detailing 1M1B Foundation internship, national hackathon finals, B.E. CSE degree, and DSA/SQL practice.",
        defs, style, body,
    )


def build_footer(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    p = f"ftr-{theme_name}"
    w, h = 1000, 68

    defs = f"""    <linearGradient id="{p}-bg" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['card_bg']}"/>
      <stop offset="50%" stop-color="{t['tile_bg']}"/>
      <stop offset="100%" stop-color="{t['card_bg']}"/>
    </linearGradient>
    <linearGradient id="{p}-bar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="0"/>
      <stop offset="30%" stop-color="{t['cyan']}"/>
      <stop offset="70%" stop-color="{t['indigo']}"/>
      <stop offset="100%" stop-color="{t['emerald']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14"/></clipPath>"""
    style = f"""    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes scan {{ 0% {{ transform: translateX(-320px); }} 100% {{ transform: translateX(320px); }} }}
    @keyframes cur {{ 0%,49% {{ opacity: 1; }} 50%,100% {{ opacity: 0; }} }}
    .scanline {{ animation: scan 4.8s ease-in-out infinite alternate; }}
    .cursor {{ animation: cur 1.1s step-end infinite; }}"""

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{p}-bg)"/>
    <line x1="0" y1="2" x2="{w}" y2="2" stroke="{t['border']}" stroke-width="2"/>
    <rect x="300" y="0" width="400" height="3.2" rx="1.6" fill="url(#{p}-bar)" class="scanline"/>
    <text x="30" y="40" class="sans" font-size="13.5" font-weight="700" fill="{t['text']}">Building with data. <tspan fill="{t['cyan']}">Verifying with math.</tspan> Learning in public.<tspan class="cursor" fill="{t['emerald']}"> _</tspan></text>
    <text x="970" y="40" text-anchor="end" class="mono" font-size="10.5" fill="{t['muted']}">github.com/pradeep-0918 &#183; synced {esc(m['updated_date'])}</text>
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="none" stroke="{t['border']}" stroke-width="1.2"/>"""

    return svg_wrap(
        w, h,
        "Pradeep Loganathan Footer",
        "Animated horizon footer for github.com/pradeep-0918.",
        defs, style, body,
    )


def generate_all(metrics: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    builders = {
        "hero": lambda th: build_hero(th, metrics),
        "telemetry": lambda th: build_telemetry(th, metrics),
        "projects": build_projects,
        "stack": build_stack,
        "profile": lambda th: build_profile(th, metrics),
        "footer": lambda th: build_footer(th, metrics),
    }
    for name, fn in builders.items():
        for th in ("dark", "light"):
            out = ASSETS_DIR / f"{name}-{th}.svg"
            out.write_text(fn(th), encoding="utf-8")
            written.append(out)
    return written


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="Fetch fresh telemetry from GitHub GraphQL API")
    parser.add_argument("--from-graphql", type=Path, help="Normalize a saved GraphQL JSON response into data/metrics.json")
    args = parser.parse_args()

    if args.refresh:
        metrics = fetch_live_metrics()
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    elif args.from_graphql:
        raw = json.loads(args.from_graphql.read_text(encoding="utf-8-sig"))
        metrics = normalize_graphql(raw)
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    else:
        metrics = json.loads(DATA_FILE.read_text(encoding="utf-8"))

    written = generate_all(metrics)
    print(f"Generated {len(written)} SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
