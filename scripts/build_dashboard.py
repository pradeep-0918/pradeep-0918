"""Generate quiet, GitHub-native editorial SVGs for pradeep-0918.

Zero third-party dependencies (Python 3.10+ stdlib only).
Reads verified GitHub telemetry from ``data/metrics.json`` (or refreshes via
GitHub GraphQL API when ``--refresh`` and ``GITHUB_TOKEN`` are provided) and
writes paired dark/light SVGs into ``assets/``:

  - assets/header-{dark,light}.svg       (masthead + 365-day commit rhythm strip)
  - assets/activity-{dark,light}.svg     (stats, 53w heatmap, monthly bars, languages)
  - assets/architecture-{dark,light}.svg (shipped vs. spec pipeline schematic)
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
        "surface": "#0d1117",
        "surface_2": "#161b22",
        "surface_3": "#1c2128",
        "border": "#30363d",
        "border_soft": "#21262d",
        "ink": "#e6edf3",
        "ink_2": "#8d96a0",
        "ink_3": "#6e7681",
        "accent": "#58a6ff",
        "shipped": "#3fb950",
        "heat": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
        "bar_muted": "#30363d",
        "bar_peak": "#3fb950",
        "langs": {
            "Jupyter Notebook": "#DA5B0B",
            "TypeScript": "#3178c6",
            "JavaScript": "#f1e05a",
            "Python": "#3572A5",
            "Other": "#8b949e",
        },
        "spark_bar": "#3fb950",
        "spark_zero": "#21262d",
        "arrow": "#6e7681",
    },
    "light": {
        "surface": "#ffffff",
        "surface_2": "#f6f8fa",
        "surface_3": "#f0f3f6",
        "border": "#d0d7de",
        "border_soft": "#e1e6ec",
        "ink": "#1f2328",
        "ink_2": "#59636e",
        "ink_3": "#6e7781",
        "accent": "#0969da",
        "shipped": "#1a7f37",
        "heat": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "bar_muted": "#d8dee4",
        "bar_peak": "#1a7f37",
        "langs": {
            "Jupyter Notebook": "#DA5B0B",
            "TypeScript": "#3178c6",
            "JavaScript": "#d4a72c",
            "Python": "#3572A5",
            "Other": "#8c959f",
        },
        "spark_bar": "#1a7f37",
        "spark_zero": "#d8dee4",
        "arrow": "#8c959f",
    },
}

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def fetch_live_metrics(login: str = "pradeep-0918") -> dict[str, Any]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN or GH_TOKEN is required for --refresh")

    query = """
    query($login: String!) {
      user(login: $login) {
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
            "User-Agent": f"{login}-profile-readme",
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

    all_public_total = u["allPublic"]["totalCount"] if isinstance(u.get("allPublic"), dict) else 45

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


def fmt_month_year(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso).strftime("%b %Y")
    except ValueError:
        return iso


def fmt_short_date(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso).strftime("%b %-d")
    except ValueError:
        try:
            d = dt.date.fromisoformat(iso)
            return f"{d.strftime('%b')} {d.day}"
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


def svg_doc(w: int, h: int, title: str, desc: str, body: str, extra_defs: str = "", extra_css: str = "") -> str:
    defs_block = f"  <defs>\n{extra_defs}\n  </defs>\n" if extra_defs else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">\n'
        f'  <title id="t">{esc(title)}</title>\n'
        f'  <desc id="d">{esc(desc)}</desc>\n'
        f"{defs_block}"
        f"  <style>\n"
        f"    .sans {{ font-family: {SANS}; }}\n"
        f"    .mono {{ font-family: {MONO}; }}\n"
        f"{extra_css}"
        f"  </style>\n"
        f"{body}\n</svg>\n"
    )


def build_header(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 920, 140
    days = [d for wk in m["weeks"] for d in wk["contributionDays"]]
    days = days[-365:] if len(days) > 365 else days
    max_d = max((d["contributionCount"] for d in days), default=1) or 1

    # Tufte annual barcode / commit rhythm strip (right side: x=612..920, baseline y=88)
    rx0, rw, base_y, max_h = 612.0, 308.0, 88.0, 44.0
    n = max(len(days), 1)
    ticks = [
        f'<line x1="{rx0}" y1="{base_y}" x2="{rx0 + rw}" y2="{base_y}" stroke="{t["border_soft"]}" stroke-width="1"/>'
    ]
    for i, d in enumerate(days):
        cnt = d["contributionCount"]
        if cnt <= 0:
            continue
        x = rx0 + (i / max(n - 1, 1)) * rw
        bar_h = max(4.0, (cnt / max_d) * max_h)
        op = "0.52" if cnt == 1 else ("0.72" if cnt <= 3 else ("0.88" if cnt <= 6 else "1.0"))
        ticks.append(
            f'<line x1="{x:.2f}" y1="{base_y:.1f}" x2="{x:.2f}" y2="{base_y - bar_h:.1f}" '
            f'stroke="{t["spark_bar"]}" stroke-width="1.35" stroke-linecap="round" opacity="{op}"/>'
        )

    c = m["contributions"]
    # Month tick labels under barcode
    month_marks = []
    seen_m: set[str] = set()
    for i, d in enumerate(days):
        ym = d["date"][:7]
        if ym not in seen_m and d["date"][8:10] in ("01", "02", "03"):
            seen_m.add(ym)
            mx = rx0 + (i / max(n - 1, 1)) * rw
            m_idx = int(d["date"][5:7])
            if m_idx in (1, 4, 7, 10):
                month_marks.append(
                    f'<text x="{mx:.1f}" y="{base_y + 14}" text-anchor="middle" class="mono" font-size="9.2" fill="{t["ink_3"]}">{esc(fmt_month(ym))}</text>'
                )

    body = f"""  <!-- Editorial masthead — transparent canvas, single hairline rule -->
  <text x="0" y="48" class="sans" font-size="36" font-weight="700" letter-spacing="-1.0" fill="{t['ink']}">Pradeep Loganathan</text>
  <text x="0" y="79" class="sans" font-size="14.5" font-weight="400" fill="{t['ink_2']}">Final-year B.E. CSE student working on data pipelines, SQL analytics, and applied ML.</text>
  <text x="0" y="106" class="sans" font-size="12.2" fill="{t['ink_3']}">SRM TRP Engineering College, Trichy  &#183;  2023&#8211;2027 (CGPA 8.21)  &#183;  1M1B Foundation intern (2025)</text>

  <!-- Right: quiet Tufte commit-rhythm barcode -->
  <text x="{rx0:.0f}" y="38" class="sans" font-size="10.8" font-weight="600" fill="{t['ink_2']}">Daily commit rhythm</text>
  <text x="{rx0 + rw:.0f}" y="38" text-anchor="end" class="mono" font-size="10.2" fill="{t['ink_3']}">{c['total']} in 12m</text>
  {"".join(ticks)}
  {"".join(month_marks)}

  <!-- Single crisp bottom divider rule -->
  <line x1="0" y1="{h - 1}" x2="{w}" y2="{h - 1}" stroke="{t['border_soft']}" stroke-width="1"/>"""

    return svg_doc(
        w, h,
        "Pradeep Loganathan",
        "Minimal editorial GitHub profile header with 365-day daily commit rhythm chart.",
        body,
    )


def build_activity(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 920, 256
    c = m["contributions"]
    r = m["repos"]
    weeks = m["weeks"]
    monthly = m["monthly"]
    langs = m["languages"]

    # Left typographic metrics column (x=0..204)
    left = f"""  <text x="0" y="22" class="sans" font-size="12" font-weight="600" fill="{t['ink']}">Activity</text>
  <text x="204" y="22" text-anchor="end" class="mono" font-size="9.8" fill="{t['ink_3']}">{esc(fmt_month_year(m['date_range']['start']))} &#8211; {esc(fmt_month_year(m['date_range']['end']))}</text>
  <line x1="0" y1="32" x2="204" y2="32" stroke="{t['border_soft']}" stroke-width="1"/>

  <text x="0" y="70" class="sans" font-size="28" font-weight="600" letter-spacing="-0.8" fill="{t['ink']}">{c['total']}</text>
  <text x="56" y="70" class="sans" font-size="11.5" font-weight="500" fill="{t['ink_2']}">contributions</text>
  <text x="0" y="88" class="sans" font-size="10.2" fill="{t['ink_3']}">{c['commits']} commits &#183; {c['private']} private</text>
  <line x1="0" y1="104" x2="204" y2="104" stroke="{t['border_soft']}" stroke-width="1"/>

  <text x="0" y="140" class="sans" font-size="26" font-weight="600" letter-spacing="-0.7" fill="{t['ink']}">{r['public_total']}</text>
  <text x="42" y="140" class="sans" font-size="11.5" font-weight="500" fill="{t['ink_2']}">public repositories</text>
  <text x="0" y="158" class="sans" font-size="10.2" fill="{t['ink_3']}">{r['original_public']} original &#183; {r['created_this_year']} created this year</text>
  <line x1="0" y1="174" x2="204" y2="174" stroke="{t['border_soft']}" stroke-width="1"/>

  <text x="0" y="210" class="sans" font-size="26" font-weight="600" letter-spacing="-0.7" fill="{t['ink']}">{c['active_days']}</text>
  <text x="42" y="210" class="sans" font-size="11.5" font-weight="500" fill="{t['ink_2']}">active days</text>
  <text x="0" y="228" class="sans" font-size="10.2" fill="{t['ink_3']}">Longest {c['longest_streak']}d &#183; Peak {c['peak_count']} ({esc(fmt_short_date(c['peak_date']))})</text>"""

    # Vertical hairline separating left metrics from right charts
    divider = f'<line x1="230" y1="6" x2="230" y2="{h - 14}" stroke="{t["border_soft"]}" stroke-width="1"/>'

    # Right top: 53-week GitHub-native heatmap (right edge flush at x=920)
    gx, gy = 286.3, 28.0
    cell, gap = 9.7, 2.3
    step = cell + gap
    num_w = min(len(weeks), 53)
    slice_w = weeks[len(weeks) - num_w:]

    hm = []
    # Weekday labels (Mon, Wed, Fri)
    for wd, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        hm.append(
            f'<text x="{gx - 8}" y="{gy + wd * step + 8:.1f}" text-anchor="end" class="sans" font-size="9.2" fill="{t["ink_3"]}">{lbl}</text>'
        )

    # Month labels aligned to the actual week containing day 1
    last_mx = -99.0
    for wi, wk in enumerate(slice_w):
        first_day = wk["contributionDays"][0]["date"] if wk["contributionDays"] else ""
        if first_day and any(d["date"][8:10] == "01" for d in wk["contributionDays"]):
            target = next(d["date"] for d in wk["contributionDays"] if d["date"][8:10] == "01")
            mx = gx + wi * step
            if mx - last_mx > 30 and mx < 900:
                hm.append(
                    f'<text x="{mx:.1f}" y="{gy - 8}" class="sans" font-size="9.5" fill="{t["ink_3"]}">{esc(fmt_month(target[:7]))}</text>'
                )
                last_mx = mx

    for wi, wk in enumerate(slice_w):
        for d in wk["contributionDays"]:
            wd = d["weekday"]
            lvl = heat_level(d["contributionCount"])
            x = gx + wi * step
            y = gy + wd * step
            hm.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2" fill="{t["heat"][lvl]}"/>'
            )

    # Subtle inline legend under bottom-right of heatmap
    leg_y = gy + 7 * step + 4
    leg_x = gx + num_w * step - gap
    legend = [
        f'<text x="{leg_x - 95}" y="{leg_y + 7.5}" text-anchor="end" class="sans" font-size="9.2" fill="{t["ink_3"]}">Less</text>'
    ]
    for i, col in enumerate(t["heat"]):
        legend.append(f'<rect x="{leg_x - 89 + i * 11}" y="{leg_y}" width="8.5" height="8.5" rx="1.8" fill="{col}"/>')
    legend.append(f'<text x="{leg_x}" y="{leg_y + 7.5}" text-anchor="end" class="sans" font-size="9.2" fill="{t["ink_3"]}">More</text>')

    # Right bottom left: Monthly contribution bar chart (x=256..608, y=160..226)
    bx0, bw_tot, base_y, max_bh = 256.0, 344.0, 222.0, 48.0
    max_mc = max((item["count"] for item in monthly), default=1) or 1
    peak_ym = max(monthly, key=lambda item: item["count"])["ym"] if monthly else ""
    bar_slot = bw_tot / max(len(monthly), 1)
    bar_w = bar_slot * 0.62
    bars = [
        f'<text x="{bx0}" y="156" class="sans" font-size="10.8" font-weight="600" fill="{t["ink_2"]}">Monthly contributions</text>',
        f'<line x1="{bx0}" y1="{base_y}" x2="{bx0 + bw_tot}" y2="{base_y}" stroke="{t["border_soft"]}" stroke-width="1"/>',
    ]
    for i, item in enumerate(monthly):
        cnt = item["count"]
        bh = max(2.0, (cnt / max_mc) * max_bh) if cnt > 0 else 1.0
        bx = bx0 + i * bar_slot + (bar_slot - bar_w) / 2
        by = base_y - bh
        is_peak = item["ym"] == peak_ym
        col = t["bar_peak"] if is_peak else t["bar_muted"]
        bars.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="2" fill="{col}"/>')
        if is_peak:
            bars.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 4:.1f}" text-anchor="middle" class="mono" font-size="9.2" font-weight="600" fill="{t["shipped"]}">{cnt}</text>'
            )
        bars.append(
            f'<text x="{bx + bar_w / 2:.1f}" y="{base_y + 13}" text-anchor="middle" class="sans" font-size="8.6" fill="{t["ink_3"]}">{esc(fmt_month(item["ym"])[0])}</text>'
        )

    # Right bottom right: Language share strip (flush right edge at x=920)
    lx0, lw = 638.0, 282.0
    ly_bar = 169.0
    cur_x = lx0
    segs = []
    for i, lg in enumerate(langs):
        sw = max((lg["pct"] / 100.0) * lw, 3.0 if lg["pct"] > 0 else 0)
        if i == len(langs) - 1:
            sw = max(lx0 + lw - cur_x, 0)
        col = t["langs"].get(lg["name"], t["ink_3"])
        segs.append(f'<rect x="{cur_x:.1f}" y="{ly_bar}" width="{sw:.1f}" height="7" fill="{col}"/>')
        cur_x += sw

    lang_legend = []
    for i, lg in enumerate(langs):
        col = t["langs"].get(lg["name"], t["ink_3"])
        col_i = i % 2
        row_i = i // 2
        tx = lx0 + col_i * 144
        ty = 197 + row_i * 17
        label = "Jupyter" if lg["name"] == "Jupyter Notebook" else lg["name"]
        lang_legend.append(
            f'<circle cx="{tx + 3.5}" cy="{ty - 3}" r="3.2" fill="{col}"/>'
            f'<text x="{tx + 12}" y="{ty}" class="sans" font-size="10.2" font-weight="500" fill="{t["ink"]}">{esc(label)}</text>'
            f'<text x="{tx + 134}" y="{ty}" text-anchor="end" class="mono" font-size="9.6" fill="{t["ink_3"]}">{lg["pct"]:.1f}%</text>'
        )

    lang_panel = (
        f'<text x="{lx0}" y="156" class="sans" font-size="10.8" font-weight="600" fill="{t["ink_2"]}">Languages</text>'
        f'<text x="{lx0 + lw}" y="156" text-anchor="end" class="sans" font-size="9.6" fill="{t["ink_3"]}">by bytes &#183; {r["original_public"]} repos</text>'
        f'<clipPath id="lbar-{theme_name}"><rect x="{lx0}" y="{ly_bar}" width="{lw}" height="7" rx="3.5"/></clipPath>'
        f'<rect x="{lx0}" y="{ly_bar}" width="{lw}" height="7" rx="3.5" fill="{t["surface_2"]}"/>'
        f'<g clip-path="url(#lbar-{theme_name})">{"".join(segs)}</g>'
        f'{"".join(lang_legend)}'
    )

    body = f"""  {left}
  {divider}
  {"".join(hm)}
  {"".join(legend)}
  {"".join(bars)}
  {lang_panel}
  <line x1="0" y1="{h - 1}" x2="{w}" y2="{h - 1}" stroke="{t['border_soft']}" stroke-width="1"/>"""

    return svg_doc(
        w, h,
        "GitHub Activity Overview",
        f"{c['total']} contributions across {c['active_days']} active days, {r['public_total']} public repositories, monthly bars, and language distribution.",
        body,
    )


def build_architecture(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 920, 198
    p = f"arch-{theme_name}"

    defs = f"""    <marker id="{p}-arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
      <path d="M 0 1 L 7 4 L 0 7" fill="none" stroke="{t['arrow']}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
    </marker>
    <path id="{p}-lane" d="M 152 60 L 892 60"/>"""

    # Top Lane: Shipped pipeline (zippto-night-owl)
    shipped_nodes = [
        (0, "Raw CSV / JSON", "316k+ orders"),
        (190, "DuckDB SQL", "clean &amp; UTC fix"),
        (380, "ZSTD Parquet", "~16 MB tracked"),
        (570, "Python stats", "48 tests · 0 diff"),
        (760, "Streamlit + PDF", "16-page readout"),
    ]
    top_svg = [
        f'<circle cx="5" cy="18" r="3.4" fill="{t["shipped"]}"/>',
        f'<text x="16" y="21.5" class="sans" font-size="11.5" font-weight="600" fill="{t["ink"]}">Shipped</text>',
        f'<text x="68" y="21.5" class="mono" font-size="10.4" fill="{t["ink_2"]}">zippto-night-owl</text>',
        f'<text x="{w}" y="21.5" text-anchor="end" class="sans" font-size="10.2" fill="{t["ink_3"]}">DuckDB &#183; Python &#183; Streamlit</text>',
    ]
    nw, nh, ny = 160, 50, 35
    for idx, (nx, title, sub) in enumerate(shipped_nodes):
        if idx < len(shipped_nodes) - 1:
            x1 = nx + nw
            x2 = shipped_nodes[idx + 1][0] - 2
            top_svg.append(
                f'<line x1="{x1}" y1="{ny + nh/2}" x2="{x2}" y2="{ny + nh/2}" stroke="{t["arrow"]}" stroke-width="1.2" marker-end="url(#{p}-arr)"/>'
            )
        stroke = t["shipped"] if idx == len(shipped_nodes) - 1 else t["border"]
        top_svg.append(
            f'<rect x="{nx}" y="{ny}" width="{nw}" height="{nh}" rx="6" fill="{t["surface_2"]}" stroke="{stroke}" stroke-width="1"/>'
            f'<text x="{nx + 14}" y="{ny + 22}" class="sans" font-size="12" font-weight="600" fill="{t["ink"]}">{title}</text>'
            f'<text x="{nx + 14}" y="{ny + 38}" class="mono" font-size="9.6" fill="{t["ink_2"]}">{sub}</text>'
        )

    # Single quiet traveling pulse dot on shipped pipeline (calm 6.5s cycle)
    top_svg.append(
        f'<circle r="2.6" fill="{t["shipped"]}" opacity="0.85">'
        f'<animateMotion dur="6.5s" repeatCount="indefinite" path="M 160 60 L 760 60"/>'
        f'<animate attributeName="opacity" values="0;0.85;0.85;0" keyTimes="0;0.08;0.92;1" dur="6.5s" repeatCount="indefinite"/>'
        f'</circle>'
    )

    # Subtle divider between shipped and spec
    mid = f'<line x1="0" y1="103" x2="{w}" y2="103" stroke="{t["border_soft"]}" stroke-width="1" stroke-dasharray="3 4"/>'

    # Bottom Lane: Design spec (Real-Time Clickstream Pipeline)
    spec_nodes = [
        (0, "Clickstream events", "page views, carts"),
        (242, "Apache Kafka", "event ingestion"),
        (484, "Spark Streaming", "windows &amp; anomalies"),
        (726, "PostgreSQL", "serving &amp; metrics"),
    ]
    sw, sy = 194, 136
    bot_svg = [
        f'<circle cx="5" cy="120" r="3.4" fill="none" stroke="{t["ink_3"]}" stroke-width="1.3"/>',
        f'<text x="16" y="123.5" class="sans" font-size="11.5" font-weight="600" fill="{t["ink_2"]}">Architecture spec</text>',
        f'<text x="122" y="123.5" class="mono" font-size="10.4" fill="{t["ink_3"]}">Real_Time_Clickstream_Analytics_Pipeline-</text>',
        f'<text x="{w}" y="123.5" text-anchor="end" class="sans" font-size="10.2" fill="{t["ink_3"]}">Design doc only &#183; code not pushed</text>',
    ]
    for idx, (nx, title, sub) in enumerate(spec_nodes):
        if idx < len(spec_nodes) - 1:
            x1 = nx + sw
            x2 = spec_nodes[idx + 1][0] - 2
            bot_svg.append(
                f'<line x1="{x1}" y1="{sy + nh/2}" x2="{x2}" y2="{sy + nh/2}" stroke="{t["arrow"]}" stroke-width="1.1" stroke-dasharray="4 3" marker-end="url(#{p}-arr)"/>'
            )
        bot_svg.append(
            f'<rect x="{nx}" y="{sy}" width="{sw}" height="{nh}" rx="6" fill="none" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="4 3"/>'
            f'<text x="{nx + 14}" y="{sy + 22}" class="sans" font-size="12" font-weight="600" fill="{t["ink_2"]}">{title}</text>'
            f'<text x="{nx + 14}" y="{sy + 38}" class="mono" font-size="9.6" fill="{t["ink_3"]}">{sub}</text>'
        )

    body = f"""  {"".join(top_svg)}
  {mid}
  {"".join(bot_svg)}"""

    return svg_doc(
        w, h,
        "Pipeline Architecture — Shipped vs Design Spec",
        "Flat technical schematic comparing the shipped DuckDB/Python/Streamlit workflow in zippto-night-owl against the Kafka/Spark/PostgreSQL clickstream design spec.",
        body,
        extra_defs=defs,
    )


def generate_all(metrics: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any legacy v1 SVGs so assets/ stays clean
    keep = {
        f"{name}-{th}.svg"
        for name in ("header", "activity", "architecture")
        for th in ("dark", "light")
    }
    for old in ASSETS_DIR.glob("*.svg"):
        if old.name not in keep:
            old.unlink()

    written: list[Path] = []
    builders = {
        "header": lambda th: build_header(th, metrics),
        "activity": lambda th: build_activity(th, metrics),
        "architecture": build_architecture,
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
