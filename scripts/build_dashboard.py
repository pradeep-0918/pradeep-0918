"""Generate trendy, designer-crafted Bento SVGs for pradeep-0918.

Palette: Warm-neutral Carbon (dark) / Editorial Paper (light) + single crisp
emerald signature accent (zero AI neon-rainbow glows).

Zero third-party dependencies (Python 3.10+ stdlib only).
Writes paired dark/light SVGs into ``assets/``:
  - masthead-{dark,light}.svg          (2-card hero bento + live build widget)
  - telemetry-{dark,light}.svg         (3-tile stats + 53w heatmap + languages)
  - pipeline-{dark,light}.svg          (shipped DuckDB lane + clickstream spec)
  - card-zippto-{dark,light}.svg       (clickable project bento card 1)
  - card-1m1b-{dark,light}.svg         (clickable project bento card 2)
  - card-vault-{dark,light}.svg        (clickable project bento card 3)
  - card-clickstream-{dark,light}.svg  (clickable project bento card 4)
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
        "card": "#161619",
        "card_alt": "#1c1c20",
        "card_inner": "#111114",
        "border": "#2a2a30",
        "border_soft": "#222227",
        "ink": "#f4f4f5",
        "ink_2": "#a1a1aa",
        "ink_3": "#71717a",
        "accent": "#4ade80",
        "accent_ink": "#22c55e",
        "accent_soft": "rgba(74,222,128,0.11)",
        "accent_border": "rgba(74,222,128,0.32)",
        "pill_bg": "#202025",
        "pill_border": "#303038",
        "heat": ["#202025", "#14532d", "#15803d", "#22c55e", "#4ade80"],
        "bar_muted": "#2d2d34",
        "langs": {
            "Jupyter Notebook": "#ea580c",
            "TypeScript": "#3b82f6",
            "JavaScript": "#eab308",
            "Python": "#4ade80",
            "Other": "#71717a",
        },
        "arrow": "#71717a",
        "top_highlight": "rgba(255,255,255,0.05)",
    },
    "light": {
        "card": "#f7f7f8",
        "card_alt": "#ffffff",
        "card_inner": "#ffffff",
        "border": "#e4e4e7",
        "border_soft": "#ececef",
        "ink": "#09090b",
        "ink_2": "#52525b",
        "ink_3": "#71717a",
        "accent": "#16a34a",
        "accent_ink": "#15803d",
        "accent_soft": "rgba(22,163,74,0.09)",
        "accent_border": "rgba(22,163,74,0.28)",
        "pill_bg": "#ffffff",
        "pill_border": "#e4e4e7",
        "heat": ["#ececef", "#bbf7d0", "#4ade80", "#16a34a", "#14532d"],
        "bar_muted": "#d4d4d8",
        "langs": {
            "Jupyter Notebook": "#ea580c",
            "TypeScript": "#2563eb",
            "JavaScript": "#ca8a04",
            "Python": "#16a34a",
            "Other": "#71717a",
        },
        "arrow": "#a1a1aa",
        "top_highlight": "rgba(255,255,255,0.8)",
    },
}

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"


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


def fmt_short_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
        return f"{d.strftime('%b')} {d.day}"
    except ValueError:
        return iso


def fmt_month_year(iso: str) -> str:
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


def svg_doc(w: int, h: int, title: str, desc: str, body: str, defs: str = "", css: str = "") -> str:
    d_blk = f"  <defs>\n{defs}\n  </defs>\n" if defs else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">\n'
        f'  <title id="t">{esc(title)}</title>\n'
        f'  <desc id="d">{esc(desc)}</desc>\n'
        f"{d_blk}"
        f"  <style>\n"
        f"    .sans {{ font-family: {SANS}; }}\n"
        f"    .mono {{ font-family: {MONO}; }}\n"
        f"{css}"
        f"  </style>\n"
        f"{body}\n</svg>\n"
    )


def build_masthead(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 920, 200
    monthly = m["monthly"]
    max_mc = max((x["count"] for x in monthly), default=1) or 1
    peak_ym = max(monthly, key=lambda x: x["count"])["ym"] if monthly else ""

    # Mini monthly sparkbar inside right "Featured build" card (x=638..896, base_y=142)
    bx0, bw_tot, base_y, max_bh = 638.0, 258.0, 142.0, 42.0
    slot = bw_tot / max(len(monthly), 1)
    bar_w = slot * 0.58
    bars = []
    for i, item in enumerate(monthly):
        cnt = item["count"]
        bh = max(3.0, (cnt / max_mc) * max_bh) if cnt > 0 else 2.0
        bx = bx0 + i * slot + (slot - bar_w) / 2
        by = base_y - bh
        is_peak = item["ym"] == peak_ym
        col = t["accent"] if is_peak else t["bar_muted"]
        bars.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="2.5" fill="{col}"/>')

    css = (
        "    @keyframes breathe { 0%,100% { opacity: 1; } 50% { opacity: 0.38; } }\n"
        "    .dot { animation: breathe 2.8s ease-in-out infinite; }\n"
    )

    body = f"""  <!-- Left Hero Bento Card (x=0..602) -->
  <rect x="0.5" y="0.5" width="601" height="199" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="18" y1="1.5" x2="584" y2="1.5" stroke="{t['top_highlight']}" stroke-width="1"/>

  <rect x="28" y="26" width="166" height="24" rx="12" fill="{t['accent_soft']}" stroke="{t['accent_border']}" stroke-width="1"/>
  <circle cx="42" cy="38" r="3.4" fill="{t['accent']}" class="dot"/>
  <text x="53" y="41.5" class="sans" font-size="10.8" font-weight="600" fill="{t['accent_ink']}">Open for 2027 roles</text>

  <text x="28" y="96" class="sans" font-size="40" font-weight="750" letter-spacing="-1.4" fill="{t['ink']}">Pradeep Loganathan</text>
  <text x="28" y="125" class="sans" font-size="15.5" font-weight="450" fill="{t['ink_2']}">Data engineering, SQL analytics &amp; applied ML.</text>

  <!-- Minimal bottom metadata pills -->
  <rect x="28" y="148" width="176" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="116" y="164.5" text-anchor="middle" class="sans" font-size="10.6" font-weight="500" fill="{t['ink_2']}">SRM TRP &#183; B.E. CSE &#8217;27</text>
  <rect x="212" y="148" width="96" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="260" y="164.5" text-anchor="middle" class="mono" font-size="10.4" font-weight="600" fill="{t['ink']}">CGPA {esc(m['profile']['degree_gpa'])}</text>
  <rect x="316" y="148" width="128" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="380" y="164.5" text-anchor="middle" class="sans" font-size="10.6" font-weight="500" fill="{t['ink_2']}">Ex-1M1B Intern</text>
  <rect x="452" y="148" width="96" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="500" y="164.5" text-anchor="middle" class="sans" font-size="10.6" font-weight="500" fill="{t['ink_2']}">Trichy, IN</text>

  <!-- Right Featured Build Bento Card (x=616..920) -->
  <rect x="616.5" y="0.5" width="303" height="199" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="634" y1="1.5" x2="902" y2="1.5" stroke="{t['top_highlight']}" stroke-width="1"/>

  <text x="638" y="34" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Latest shipped</text>
  <circle cx="894" cy="30" r="3" fill="{t['accent']}" class="dot"/>
  <text x="638" y="61" class="mono" font-size="17" font-weight="700" letter-spacing="-0.4" fill="{t['ink']}">zippto-night-owl</text>
  <text x="638" y="80" class="sans" font-size="11.2" fill="{t['ink_2']}">DuckDB audit &#183; Streamlit &#183; 16p PDF</text>

  {"".join(bars)}
  <line x1="638" y1="143" x2="896" y2="143" stroke="{t['border_soft']}" stroke-width="1"/>

  <text x="638" y="164" class="mono" font-size="10.2" font-weight="600" fill="{t['ink']}">48/48 tests</text>
  <text x="722" y="164" class="mono" font-size="10.2" fill="{t['ink_3']}">&#183;</text>
  <text x="733" y="164" class="mono" font-size="10.2" font-weight="600" fill="{t['accent_ink']}">67/67 SQL parity</text>
  <text x="638" y="180" class="sans" font-size="9.8" fill="{t['ink_3']}">12-month commit pulse &#183; Peak 57 (Aug)</text>"""

    return svg_doc(
        w, h,
        "Pradeep Loganathan",
        "Modern two-card Bento profile header featuring identity, availability, latest shipped project zippto-night-owl, and monthly commit pulse.",
        body, css=css,
    )


def build_telemetry(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 920, 166
    c = m["contributions"]
    r = m["repos"]
    weeks = m["weeks"]
    langs = m["languages"]

    # Tile A: Contributions (x=0..206)
    ratio = min(c["active_days"] / max(c["days_window"], 1), 1.0)
    prog_w = 158.0 * ratio
    tile_a = f"""  <rect x="0.5" y="0.5" width="205" height="165" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="24" y="30" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Contributions &#183; 12m</text>
  <text x="24" y="80" class="sans" font-size="42" font-weight="750" letter-spacing="-1.6" fill="{t['ink']}">{c['total']}</text>
  <text x="24" y="100" class="sans" font-size="11" fill="{t['ink_2']}">{c['commits']} commits &#183; {c['private']} private</text>
  <rect x="24" y="118" width="158" height="5" rx="2.5" fill="{t['bar_muted']}"/>
  <rect x="24" y="118" width="{prog_w:.1f}" height="5" rx="2.5" fill="{t['accent']}"/>
  <text x="24" y="142" class="mono" font-size="9.6" fill="{t['ink_3']}">{c['active_days']} active days &#183; best {c['longest_streak']}d</text>"""

    # Tile B: 53-week Heatmap (x=220..684, width=464)
    bx, bw = 220, 464
    gx, gy = bx + 20.0, 50.0
    cell, gap = 6.2, 1.85
    step = cell + gap
    num_w = min(len(weeks), 53)
    slice_w = weeks[len(weeks) - num_w:]
    hm = []
    last_mx = -99.0
    for wi, wk in enumerate(slice_w):
        if wk["contributionDays"] and any(d["date"][8:10] == "01" for d in wk["contributionDays"]):
            target = next(d["date"] for d in wk["contributionDays"] if d["date"][8:10] == "01")
            mx = gx + wi * step
            if mx - last_mx > 34 and mx < bx + bw - 30:
                hm.append(f'<text x="{mx:.1f}" y="{gy - 8}" class="sans" font-size="8.8" fill="{t["ink_3"]}">{esc(fmt_month(target[:7]))}</text>')
                last_mx = mx
    for wi, wk in enumerate(slice_w):
        for d in wk["contributionDays"]:
            x = gx + wi * step
            y = gy + d["weekday"] * step
            lvl = heat_level(d["contributionCount"])
            hm.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="1.6" fill="{t["heat"][lvl]}"/>')

    # Legend row under heatmap
    ly = 138
    leg_end = bx + bw - 20
    leg = [f'<text x="{leg_end - 80}" y="{ly + 6.8}" text-anchor="end" class="sans" font-size="8.8" fill="{t["ink_3"]}">Less</text>']
    for i, col in enumerate(t["heat"]):
        leg.append(f'<rect x="{leg_end - 74 + i * 9.5}" y="{ly}" width="7.2" height="7.2" rx="1.5" fill="{col}"/>')
    leg.append(f'<text x="{leg_end}" y="{ly + 6.8}" text-anchor="end" class="sans" font-size="8.8" fill="{t["ink_3"]}">More</text>')

    tile_b = f"""  <rect x="{bx + 0.5}" y="0.5" width="{bw - 1}" height="165" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{bx + 20}" y="30" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Activity matrix</text>
  <text x="{bx + bw - 20}" y="30" text-anchor="end" class="mono" font-size="9.5" fill="{t['ink_3']}">Peak {c['peak_count']} &#183; {esc(fmt_short_date(c['peak_date']))}</text>
  {"".join(hm)}
  <text x="{bx + 20}" y="{ly + 6.8}" class="sans" font-size="9" fill="{t['ink_3']}">{esc(fmt_month_year(m['date_range']['start']))} &#8211; {esc(fmt_month_year(m['date_range']['end']))}</text>
  {"".join(leg)}"""

    # Tile C: Public Repos & Codebase Mix (x=698..920, width=222)
    cx, cw = 698, 222
    bar_x, bar_y, bar_w = cx + 22.0, 92.0, cw - 44.0
    cur_x = bar_x
    segs = []
    for i, lg in enumerate(langs):
        sw = max((lg["pct"] / 100.0) * bar_w, 3.0 if lg["pct"] > 0 else 0)
        if i == len(langs) - 1:
            sw = max(bar_x + bar_w - cur_x, 0)
        segs.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{sw:.1f}" height="7" fill="{t["langs"].get(lg["name"], t["ink_3"])}"/>')
        cur_x += sw

    top4 = langs[:4]
    lg_rows = []
    for i, lg in enumerate(top4):
        col_i = i % 2
        row_i = i // 2
        tx = cx + 22 + col_i * 94
        ty = 122 + row_i * 19
        lbl = "Jupyter" if lg["name"] == "Jupyter Notebook" else ("TS" if lg["name"] == "TypeScript" else ("JS" if lg["name"] == "JavaScript" else lg["name"]))
        lg_rows.append(
            f'<circle cx="{tx + 3}" cy="{ty - 3}" r="3" fill="{t["langs"].get(lg["name"], t["ink_3"])}"/>'
            f'<text x="{tx + 11}" y="{ty}" class="sans" font-size="9.8" font-weight="500" fill="{t["ink_2"]}">{esc(lbl)}</text>'
            f'<text x="{tx + 82}" y="{ty}" text-anchor="end" class="mono" font-size="9.2" fill="{t["ink_3"]}">{lg["pct"]:.0f}%</text>'
        )

    tile_c = f"""  <rect x="{cx + 0.5}" y="0.5" width="{cw - 1}" height="165" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{cx + 22}" y="30" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Public repos</text>
  <text x="{cx + 22}" y="76" class="sans" font-size="38" font-weight="750" letter-spacing="-1.4" fill="{t['ink']}">{r['public_total']}</text>
  <text x="{cx + 80}" y="73" class="sans" font-size="10.8" fill="{t['ink_2']}">{r['original_public']} original</text>
  <clipPath id="cl-{theme_name}"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="7" rx="3.5"/></clipPath>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="7" rx="3.5" fill="{t['bar_muted']}"/>
  <g clip-path="url(#cl-{theme_name})">{"".join(segs)}</g>
  {"".join(lg_rows)}"""

    return svg_doc(
        w, h,
        "GitHub Telemetry Bento Row",
        f"{c['total']} contributions, 53-week activity matrix, and {r['public_total']} public repositories with byte-share language breakdown.",
        tile_a + "\n" + tile_b + "\n" + tile_c,
    )


def build_pipeline(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 920, 114
    p = f"pipe-{theme_name}"
    defs = (
        f'    <marker id="{p}-a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5.5" markerHeight="5.5" orient="auto">'
        f'<path d="M 0 1 L 7 4 L 0 7" fill="none" stroke="{t["arrow"]}" stroke-width="1.3" stroke-linecap="round"/></marker>'
    )
    nodes = [
        (24, 152, "Raw CSV / JSON"),
        (206, 148, "DuckDB SQL"),
        (384, 152, "ZSTD Parquet"),
        (566, 148, "Python + Tests"),
        (744, 152, "Streamlit + PDF"),
    ]
    n_svg = []
    for i, (nx, nw, lbl) in enumerate(nodes):
        if i < len(nodes) - 1:
            x1 = nx + nw
            x2 = nodes[i + 1][0] - 2
            n_svg.append(f'<line x1="{x1}" y1="48" x2="{x2}" y2="48" stroke="{t["arrow"]}" stroke-width="1.2" marker-end="url(#{p}-a)"/>')
        stroke = t["accent_border"] if i == len(nodes) - 1 else t["border"]
        fill = t["accent_soft"] if i == len(nodes) - 1 else t["pill_bg"]
        fg = t["accent_ink"] if i == len(nodes) - 1 else t["ink"]
        n_svg.append(
            f'<rect x="{nx}" y="30" width="{nw}" height="36" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
            f'<text x="{nx + nw/2}" y="52" text-anchor="middle" class="sans" font-size="11.5" font-weight="600" fill="{fg}">{lbl}</text>'
        )

    body = f"""  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="24" y="20" class="sans" font-size="10.2" font-weight="600" fill="{t['ink_3']}">How I ship analytics</text>
  <text x="{w - 24}" y="20" text-anchor="end" class="mono" font-size="9.5" fill="{t['accent_ink']}">zippto-night-owl</text>
  {"".join(n_svg)}
  <circle r="2.6" fill="{t['accent']}">
    <animateMotion dur="5.8s" repeatCount="indefinite" path="M 176 48 L 744 48"/>
    <animate attributeName="opacity" values="0;0.9;0.9;0" keyTimes="0;0.08;0.92;1" dur="5.8s" repeatCount="indefinite"/>
  </circle>
  <line x1="24" y1="80" x2="{w - 24}" y2="80" stroke="{t['border_soft']}" stroke-width="1"/>
  <circle cx="29" cy="96" r="3" fill="none" stroke="{t['ink_3']}" stroke-width="1.2"/>
  <text x="40" y="99.5" class="sans" font-size="10.4" fill="{t['ink_3']}"><tspan font-weight="600" fill="{t['ink_2']}">Design spec (README only):</tspan>  Clickstream events  &#8594;  Apache Kafka  &#8594;  Spark Streaming  &#8594;  PostgreSQL</text>"""

    return svg_doc(
        w, h,
        "Data Pipeline Flow",
        "Shipped DuckDB to Streamlit/PDF workflow alongside the Kafka/Spark/PostgreSQL clickstream design spec.",
        body, defs=defs,
    )


def build_project_card(
    theme_name: str,
    slug: str,
    tag: str,
    title: str,
    line1: str,
    line2: str,
    chips: list[str],
    meta: str,
    glyph: str,
    accent_tag: bool = False,
    dashed: bool = False,
) -> str:
    t = THEMES[theme_name]
    w, h = 452, 146
    stroke_attr = ' stroke-dasharray="5 3"' if dashed else ""
    pill_fill = t["accent_soft"] if accent_tag else t["pill_bg"]
    pill_stroke = t["accent_border"] if accent_tag else t["pill_border"]
    pill_fg = t["accent_ink"] if accent_tag else t["ink_2"]
    tag_w = len(tag) * 6.0 + 18

    cx = 22.0
    chip_svg = []
    for ch in chips:
        cw = len(ch) * 5.8 + 16
        chip_svg.append(
            f'<rect x="{cx:.1f}" y="108" width="{cw:.1f}" height="21" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx + cw/2:.1f}" y="121.8" text-anchor="middle" class="mono" font-size="9" font-weight="500" fill="{t["ink_2"]}">{esc(ch)}</text>'
        )
        cx += cw + 6

    body = f"""  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"{stroke_attr}/>
  <rect x="22" y="18" width="{tag_w:.1f}" height="20" rx="10" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="0.9"/>
  <text x="{22 + tag_w/2:.1f}" y="31.2" text-anchor="middle" class="sans" font-size="9.4" font-weight="600" fill="{pill_fg}">{esc(tag)}</text>
  {glyph}
  <text x="22" y="61" class="sans" font-size="16.5" font-weight="700" letter-spacing="-0.3" fill="{t['ink']}">{esc(title)}</text>
  <text x="22" y="79" class="sans" font-size="11.2" fill="{t['ink_2']}">{esc(line1)}</text>
  <text x="22" y="94" class="sans" font-size="11.2" fill="{t['ink_2']}">{esc(line2)}</text>
  {"".join(chip_svg)}
  <text x="{w - 22}" y="122" text-anchor="end" class="sans" font-size="9.6" font-weight="500" fill="{t['ink_3']}">{esc(meta)} &#8599;</text>"""

    return svg_doc(
        w, h,
        f"{title} — {tag}",
        f"{line1} {line2}",
        body,
    )


def project_builders() -> dict[str, Any]:
    def g_zippto(th: str) -> str:
        t = THEMES[th]
        return (
            f'<polyline points="392,35 402,30 411,36 420,23 429,27" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="429" cy="27" r="2.6" fill="{t["accent"]}"/>'
        )

    def g_1m1b(th: str) -> str:
        t = THEMES[th]
        return (
            f'<path d="M418 17 l9 3.6 v7.2 c0 5.4 -4 9 -9 10.8 c-5 -1.8 -9 -5.4 -9 -10.8 v-7.2 z" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'<polyline points="414,28 417,31 422.5,25" fill="none" stroke="{t["accent"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def g_vault(th: str) -> str:
        t = THEMES[th]
        return (
            f'<rect x="410" y="18" width="18" height="21" rx="3.2" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5"/>'
            f'<line x1="414" y1="24.5" x2="424" y2="24.5" stroke="{t["ink_2"]}" stroke-width="1.3"/>'
            f'<line x1="414" y1="29" x2="424" y2="29" stroke="{t["ink_2"]}" stroke-width="1.3"/>'
            f'<line x1="414" y1="33.5" x2="420" y2="33.5" stroke="{t["ink_3"]}" stroke-width="1.3"/>'
        )

    def g_stream(th: str) -> str:
        t = THEMES[th]
        return (
            f'<circle cx="394" cy="28" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.4"/>'
            f'<line x1="397" y1="28" x2="408" y2="28" stroke="{t["ink_3"]}" stroke-width="1.3" stroke-dasharray="2 2"/>'
            f'<circle cx="411" cy="28" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.4"/>'
            f'<line x1="414" y1="28" x2="425" y2="28" stroke="{t["ink_3"]}" stroke-width="1.3" stroke-dasharray="2 2"/>'
            f'<circle cx="428" cy="28" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.4"/>'
        )

    return {
        "card-zippto": lambda th: build_project_card(
            th, "zippto", "Flagship", "zippto-night-owl",
            "Quick-commerce unit economics & experiment audit with 48/48 tests,",
            "67/67 SQL-Pandas parity, 16-page PDF & guarded Text-to-SQL app.",
            ["DuckDB", "Python", "Streamlit", "Parquet"], "Open repo", g_zippto(th), accent_tag=True,
        ),
        "card-1m1b": lambda th: build_project_card(
            th, "1m1b", "Internship · Full-stack", "1M1B Carbon & AI Verification",
            "Carbon-credit tracking & SME environmental impact app built with",
            "client/server/shared TypeScript architecture for 1M1B Foundation.",
            ["TypeScript", "JavaScript", "ML"], "Open repo", g_1m1b(th),
        ),
        "card-vault": lambda th: build_project_card(
            th, "vault", "Knowledge base", "DE Obsidian Vault",
            "Structured notes covering SQL, Spark, Kafka, Computer Networks,",
            "DSA, and on-campus placement prep from my Data Engineering track.",
            ["SQL", "Spark", "Kafka", "Markdown"], "Browse notes", g_vault(th),
        ),
        "card-clickstream": lambda th: build_project_card(
            th, "clickstream", "Design spec only", "Clickstream Pipeline Spec",
            "Architecture doc for real-time clickstream window analytics and",
            "anomaly detection into PostgreSQL (no code pushed yet).",
            ["Kafka", "Spark Streaming", "PostgreSQL"], "Read spec", g_stream(th), dashed=True,
        ),
    }


def generate_all(metrics: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    builders: dict[str, Any] = {
        "masthead": lambda th: build_masthead(th, metrics),
        "telemetry": lambda th: build_telemetry(th, metrics),
        "pipeline": build_pipeline,
    }
    builders.update(project_builders())

    keep = {f"{name}-{th}.svg" for name in builders for th in ("dark", "light")}
    for old in ASSETS_DIR.glob("*.svg"):
        if old.name not in keep:
            old.unlink()

    written: list[Path] = []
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
