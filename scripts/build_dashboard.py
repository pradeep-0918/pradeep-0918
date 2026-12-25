"""Auto-syncing Carbon/Paper Bento README generator (v5) for pradeep-0918.

Zero third-party dependencies (Python 3.10+ stdlib only).
Updates:
  - data/metrics.json (telemetry, weekday rhythm, portfolio health, recent repos)
  - 22 paired dark/light SVGs in assets/:
      masthead, telemetry, insights, snake, pipeline,
      card-zippto, card-1m1b, card-vault, card-clickstream,
      arcade-banner (plus game-board written by game_engine.py)
  - <!-- AUTO:* --> markers in README.md (RECENT, GAME_PAD, FOOTER)
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "data" / "config.json"
DATA_FILE = ROOT / "data" / "metrics.json"
GAME_STATE_FILE = ROOT / "data" / "game_state.json"
README_FILE = ROOT / "README.md"
ASSETS_DIR = ROOT / "assets"

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "card": "#161619",
        "card_alt": "#1c1c21",
        "border": "#2a2a30",
        "border_soft": "#222227",
        "ink": "#f4f4f5",
        "ink_2": "#a1a1aa",
        "ink_3": "#71717a",
        "accent": "#4ade80",
        "accent_ink": "#4ade80",
        "accent_mid": "#22c55e",
        "accent_soft": "rgba(74,222,128,0.11)",
        "accent_border": "rgba(74,222,128,0.32)",
        "danger": "#f87171",
        "danger_soft": "rgba(248,113,113,0.14)",
        "eye": "#09090b",
        "pill_bg": "#202025",
        "pill_border": "#303038",
        "heat": ["#202025", "#14532d", "#15803d", "#22c55e", "#4ade80"],
        "bar_muted": "#2d2d34",
        "langs": {
            "Jupyter Notebook": "#ea580c",
            "TypeScript": "#3b82f6",
            "JavaScript": "#eab308",
            "Python": "#4ade80",
            "Java": "#f97316",
            "HTML": "#e34c26",
            "CSS": "#a855f7",
            "Other": "#71717a",
        },
        "arrow": "#71717a",
        "top_hi": "rgba(255,255,255,0.06)",
    },
    "light": {
        "card": "#f7f7f8",
        "card_alt": "#ffffff",
        "border": "#e4e4e7",
        "border_soft": "#ececef",
        "ink": "#09090b",
        "ink_2": "#52525b",
        "ink_3": "#71717a",
        "accent": "#16a34a",
        "accent_ink": "#15803d",
        "accent_mid": "#22c55e",
        "accent_soft": "rgba(22,163,74,0.09)",
        "accent_border": "rgba(22,163,74,0.28)",
        "danger": "#dc2626",
        "danger_soft": "rgba(220,38,38,0.10)",
        "eye": "#ffffff",
        "pill_bg": "#ffffff",
        "pill_border": "#e4e4e7",
        "heat": ["#e8e8ec", "#bbf7d0", "#4ade80", "#16a34a", "#14532d"],
        "bar_muted": "#d4d4d8",
        "langs": {
            "Jupyter Notebook": "#ea580c",
            "TypeScript": "#2563eb",
            "JavaScript": "#ca8a04",
            "Python": "#16a34a",
            "Java": "#c2410c",
            "HTML": "#c2410c",
            "CSS": "#7e22ce",
            "Other": "#71717a",
        },
        "arrow": "#a1a1aa",
        "top_hi": "rgba(255,255,255,0.85)",
    },
}

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))


def fetch_live_metrics(login: str) -> dict[str, Any]:
    token = os.environ.get("METRICS_TOKEN") or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN / METRICS_TOKEN is required for --refresh")

    query = """
    query($login: String!) {
      user(login: $login) {
        name
        login
        bio
        createdAt
        followers { totalCount }
        pinnedItems(first: 6, types: REPOSITORY) {
          nodes { ... on Repository { name } }
        }
        allPublic: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            description
            url
            homepageUrl
            isArchived
            stargazerCount
            forkCount
            pushedAt
            licenseInfo { spdxId }
            primaryLanguage { name color }
            repositoryTopics(first: 5) { nodes { topic { name } } }
            readme: object(expression: "HEAD:README.md") { ... on Blob { byteSize } }
            languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name color } }
            }
          }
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
            "User-Agent": f"{login}-auto-profile-v5",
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

    # GraphQL weekday: 0=Sun..6=Sat -> convert to Mon..Sun
    wd_sun0 = [0] * 7
    for d in days:
        wd_sun0[d["weekday"]] += d["contributionCount"]
    weekday_mon_sun = [wd_sun0[1], wd_sun0[2], wd_sun0[3], wd_sun0[4], wd_sun0[5], wd_sun0[6], wd_sun0[0]]

    monthly_map: dict[str, int] = {}
    for d in days:
        ym = d["date"][:7]
        monthly_map[ym] = monthly_map.get(ym, 0) + d["contributionCount"]
    month_keys = sorted(monthly_map.keys())[-12:]
    monthly = [{"ym": ym, "count": monthly_map[ym]} for ym in month_keys]

    nodes = u["repositories"]["nodes"]
    lang_bytes: dict[str, int] = {}
    repo_list = []
    with_readme = with_desc = with_topics = with_license = 0
    for r in nodes:
        has_rd = bool(r.get("readme"))
        has_ds = bool((r.get("description") or "").strip())
        has_tp = bool((r.get("repositoryTopics") or {}).get("nodes"))
        has_lc = bool(r.get("licenseInfo"))
        with_readme += int(has_rd)
        with_desc += int(has_ds)
        with_topics += int(has_tp)
        with_license += int(has_lc)

        pl = r.get("primaryLanguage")
        repo_list.append({
            "name": r["name"],
            "description": (r.get("description") or "").strip(),
            "url": r.get("url") or f"https://github.com/{login}/{r['name']}",
            "language": pl["name"] if pl else "",
            "stars": r.get("stargazerCount", 0),
            "forks": r.get("forkCount", 0),
            "pushed_at": (r.get("pushedAt") or "")[:10],
            "archived": bool(r.get("isArchived", False)),
        })
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + edge["size"]

    total_orig = len(nodes) or 1
    health_score = round((with_readme + with_desc + with_topics + with_license) / (total_orig * 4) * 100)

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

    pinned = [n["name"] for n in (u.get("pinnedItems") or {}).get("nodes", []) if n]
    all_public_total = u["allPublic"]["totalCount"] if isinstance(u.get("allPublic"), dict) else len(nodes)

    return {
        "login": login,
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "account": {
            "created_at": (u.get("createdAt") or "2025-02-21")[:10],
            "followers": (u.get("followers") or {}).get("totalCount", 0),
        },
        "date_range": {
            "start": days[0]["date"] if days else "",
            "end": days[-1]["date"] if days else "",
        },
        "repos": {
            "public_total": all_public_total,
            "original_public": u["repositories"]["totalCount"],
            "created_this_year": cc["totalRepositoryContributions"],
            "stars": sum(r["stargazerCount"] for r in nodes),
            "forks": sum(r["forkCount"] for r in nodes),
            "pinned": pinned,
            "recent": repo_list[:25],
        },
        "health": {
            "total": len(nodes),
            "with_readme": with_readme,
            "with_desc": with_desc,
            "with_topics": with_topics,
            "with_license": with_license,
            "score_pct": health_score,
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
            "weekday_mon_sun": weekday_mon_sun,
        },
        "monthly": monthly,
        "languages": languages,
        "weeks": weeks,
    }


def metrics_fingerprint(m: dict[str, Any]) -> str:
    clone = dict(m)
    clone.pop("updated_date", None)
    return json.dumps(clone, sort_keys=True)


def days_since(iso: str, ref_iso: str) -> int:
    try:
        return (dt.date.fromisoformat(ref_iso[:10]) - dt.date.fromisoformat(iso[:10])).days
    except ValueError:
        return 999


def fmt_short_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso[:10])
        return f"{d.strftime('%b')} {d.day}"
    except ValueError:
        return iso


def fmt_month_year(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso[:10]).strftime("%b %Y")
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


def pick_latest_repo(metrics: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    ignore = set(cfg.get("ignore_repos", []))
    for r in metrics["repos"].get("recent", []):
        if r["name"] not in ignore and not r.get("archived"):
            return r
    return {"name": "zippto-night-owl", "language": "Python", "description": "DuckDB audit · Streamlit · 16p PDF", "pushed_at": metrics["updated_date"], "stars": 0}


def build_masthead(theme_name: str, m: dict[str, Any], cfg: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    prof = cfg["profile"]
    w, h = 920, 206
    monthly = m["monthly"]
    max_mc = max((x["count"] for x in monthly), default=1) or 1
    peak_ym = max(monthly, key=lambda x: x["count"])["ym"] if monthly else ""

    latest = pick_latest_repo(m, cfg)
    l_name = latest["name"]
    if len(l_name) > 22:
        l_name = l_name[:21] + "…"
    l_lang = latest.get("language") or "Docs"
    l_col = t["langs"].get(l_lang, t["accent"])
    l_desc = latest.get("description") or (
        "DuckDB audit · Streamlit · 16p PDF" if latest["name"] == "zippto-night-owl" else f"Updated {fmt_short_date(latest.get('pushed_at', ''))}"
    )
    if len(l_desc) > 38:
        l_desc = l_desc[:37].rstrip() + "…"
    l_footer = (
        "48/48 tests · 67/67 SQL parity" if latest["name"] == "zippto-night-owl"
        else f"Updated {fmt_short_date(latest.get('pushed_at', ''))} · {latest.get('stars', 0)} stars"
    )
    is_new = days_since(latest.get("pushed_at", ""), m["updated_date"]) <= 3
    new_badge = (
        f'<rect x="854" y="21" width="42" height="17" rx="8.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="0.9"/>'
        f'<text x="875" y="32.5" text-anchor="middle" class="mono" font-size="8.2" font-weight="700" fill="{t["accent_ink"]}">NEW</text>'
        if is_new else
        f'<circle cx="894" cy="30" r="3" fill="{t["accent"]}" class="dot"/>'
    )

    bx0, bw_tot, base_y, max_bh = 638.0, 258.0, 145.0, 42.0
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
        "    @keyframes breathe { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }\n"
        "    .dot { animation: breathe 2.6s ease-in-out infinite; }\n"
    )

    body = f"""  <rect x="0.5" y="0.5" width="601" height="205" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="18" y1="1.5" x2="584" y2="1.5" stroke="{t['top_hi']}" stroke-width="1"/>

  <rect x="28" y="25" width="32" height="32" rx="9" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="44" y="45.5" text-anchor="middle" class="mono" font-size="12.5" font-weight="700" fill="{t['ink']}">PL</text>

  <rect x="70" y="29" width="160" height="24" rx="12" fill="{t['accent_soft']}" stroke="{t['accent_border']}" stroke-width="1"/>
  <circle cx="84" cy="41" r="3.2" fill="{t['accent']}" class="dot"/>
  <text x="94" y="44.5" class="sans" font-size="10.6" font-weight="600" fill="{t['accent_ink']}">{esc(prof['status'])}</text>

  <text x="28" y="102" class="sans" font-size="40" font-weight="750" letter-spacing="-1.4" fill="{t['ink']}">{esc(prof['name'])}</text>
  <text x="28" y="130" class="sans" font-size="15" font-weight="450" fill="{t['ink_2']}">{esc(prof['subtitle'])}</text>

  <rect x="28" y="153" width="176" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="116" y="169.5" text-anchor="middle" class="sans" font-size="10.5" font-weight="500" fill="{t['ink_2']}">{esc(prof['college'])}</text>
  <rect x="212" y="153" width="96" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="260" y="169.5" text-anchor="middle" class="mono" font-size="10.3" font-weight="600" fill="{t['ink']}">{esc(prof['cgpa'])}</text>
  <rect x="316" y="153" width="126" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="379" y="169.5" text-anchor="middle" class="sans" font-size="10.5" font-weight="500" fill="{t['ink_2']}">{esc(prof['internship'])}</text>
  <rect x="450" y="153" width="96" height="26" rx="8" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
  <text x="498" y="169.5" text-anchor="middle" class="sans" font-size="10.5" font-weight="500" fill="{t['ink_2']}">{esc(prof['location'])}</text>

  <rect x="616.5" y="0.5" width="303" height="205" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="634" y1="1.5" x2="902" y2="1.5" stroke="{t['top_hi']}" stroke-width="1"/>

  <text x="638" y="34" class="sans" font-size="10.8" font-weight="600" fill="{t['ink_3']}">Latest push &#183; auto-synced</text>
  {new_badge}

  <text x="638" y="61" class="mono" font-size="16.5" font-weight="700" letter-spacing="-0.4" fill="{t['ink']}">{esc(l_name)}</text>
  <circle cx="642" cy="79" r="3.4" fill="{l_col}"/>
  <text x="651" y="82.5" class="sans" font-size="11" fill="{t['ink_2']}">{esc(l_lang)} &#183; {esc(fmt_short_date(latest.get('pushed_at', '')))}</text>

  {"".join(bars)}
  <line x1="638" y1="146" x2="896" y2="146" stroke="{t['border_soft']}" stroke-width="1"/>

  <text x="638" y="167" class="mono" font-size="10" font-weight="600" fill="{t['accent_ink']}">{esc(l_footer)}</text>
  <text x="638" y="183" class="sans" font-size="9.6" fill="{t['ink_3']}">{esc(l_desc)}</text>"""

    return svg_doc(w, h, prof["name"], "Auto-syncing two-card Bento hero with latest pushed repository widget.", body, css=css)


def build_telemetry(theme_name: str, m: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 920, 166
    c = m["contributions"]
    r = m["repos"]
    weeks = m["weeks"]
    langs = m["languages"]

    ratio = min(c["active_days"] / max(c["days_window"], 1), 1.0)
    prog_w = 158.0 * ratio
    tile_a = f"""  <rect x="0.5" y="0.5" width="205" height="165" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="24" y="30" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Contributions &#183; 12m</text>
  <text x="24" y="80" class="sans" font-size="42" font-weight="750" letter-spacing="-1.6" fill="{t['ink']}">{c['total']}</text>
  <text x="24" y="100" class="sans" font-size="11" fill="{t['ink_2']}">{c['commits']} commits &#183; {c['private']} private</text>
  <rect x="24" y="118" width="158" height="5" rx="2.5" fill="{t['bar_muted']}"/>
  <rect x="24" y="118" width="{prog_w:.1f}" height="5" rx="2.5" fill="{t['accent']}"/>
  <text x="24" y="142" class="mono" font-size="9.5" fill="{t['ink_3']}">{c['active_days']} active days &#183; best {c['longest_streak']}d</text>"""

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
            hm.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="1.6" fill="{t["heat"][heat_level(d["contributionCount"])]}"/>')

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
  <text x="{cx + 80}" y="66" class="sans" font-size="10.4" fill="{t['ink_2']}">{r['original_public']} original</text>
  <text x="{cx + 80}" y="80" class="mono" font-size="9.2" fill="{t['ink_3']}">{r['stars']} stars &#183; +{r['created_this_year']}/yr</text>
  <clipPath id="cl-{theme_name}"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="7" rx="3.5"/></clipPath>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="7" rx="3.5" fill="{t['bar_muted']}"/>
  <g clip-path="url(#cl-{theme_name})">{"".join(segs)}</g>
  {"".join(lg_rows)}"""

    return svg_doc(w, h, "GitHub Telemetry Bento Row", "Live contributions, 53w activity matrix, and public repository mix.", tile_a + "\n" + tile_b + "\n" + tile_c)


def build_insights(theme_name: str, m: dict[str, Any]) -> str:
    """Two-tile Bento row: Weekly Coding Rhythm (Mon-Sun) + Live Portfolio Health Ring."""
    t = THEMES[theme_name]
    w, h = 920, 148
    wd_vals = m["contributions"].get("weekday_mon_sun") or [0] * 7
    wd_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    max_wd = max(wd_vals) or 1
    peak_i = wd_vals.index(max_wd)
    tot_wd = sum(wd_vals) or 1
    peak_pct = round(max_wd / tot_wd * 100)

    # Left card: Weekly rhythm (x=0..452)
    bx0, slot, bw, base_y, max_bh = 28.0, 56.5, 36.0, 114.0, 56.0
    wd_svg = []
    for i, (lbl, val) in enumerate(zip(wd_labels, wd_vals)):
        bh = max(4.0, (val / max_wd) * max_bh) if val > 0 else 2.0
        x = bx0 + i * slot + (slot - bw) / 2
        y = base_y - bh
        is_p = i == peak_i
        col = t["accent"] if is_p else t["bar_muted"]
        wd_svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="5" fill="{col}"/>')
        if is_p or val > 0:
            fg = t["accent_ink"] if is_p else t["ink_3"]
            wd_svg.append(f'<text x="{x + bw/2:.1f}" y="{y - 5:.1f}" text-anchor="middle" class="mono" font-size="8.8" font-weight="600" fill="{fg}">{val}</text>')
        lfg = t["ink"] if is_p else t["ink_3"]
        wd_svg.append(f'<text x="{x + bw/2:.1f}" y="{base_y + 16}" text-anchor="middle" class="sans" font-size="9.6" font-weight="{"700" if is_p else "500"}" fill="{lfg}">{lbl}</text>')

    left = f"""  <rect x="0.5" y="0.5" width="451" height="147" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="24" y="28" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Weekly rhythm</text>
  <text x="428" y="28" text-anchor="end" class="mono" font-size="9.5" fill="{t['accent_ink']}">Most active: {wd_labels[peak_i]} ({peak_pct}%)</text>
  <line x1="24" y1="{base_y}" x2="428" y2="{base_y}" stroke="{t['border_soft']}" stroke-width="1"/>
  {"".join(wd_svg)}"""

    # Right card: Live Portfolio Health Ring (x=468..920)
    hl = m.get("health") or {"total": 38, "with_readme": 36, "with_desc": 29, "with_topics": 25, "with_license": 25, "score_pct": 76}
    tot_h = max(hl["total"], 1)
    pct = hl["score_pct"]
    rad = 36.0
    circ = 2 * math.pi * rad
    dash_on = circ * (pct / 100.0)
    rcx, rcy = 532.0, 86.0

    rows = [
        ("README", hl["with_readme"]),
        ("Description", hl["with_desc"]),
        ("Topics", hl["with_topics"]),
        ("MIT License", hl["with_license"]),
    ]
    bar_svg = []
    for i, (lbl, cnt) in enumerate(rows):
        ry = 53 + i * 22
        rw = 148.0
        fw = rw * (cnt / tot_h)
        bar_svg.append(
            f'<text x="602" y="{ry + 4}" class="sans" font-size="10.2" font-weight="500" fill="{t["ink_2"]}">{lbl}</text>'
            f'<rect x="684" y="{ry - 3}" width="{rw:.0f}" height="6" rx="3" fill="{t["bar_muted"]}"/>'
            f'<rect x="684" y="{ry - 3}" width="{fw:.1f}" height="6" rx="3" fill="{t["accent"]}"/>'
            f'<text x="896" y="{ry + 4}" text-anchor="end" class="mono" font-size="9.5" fill="{t["ink_3"]}">{cnt}/{tot_h}</text>'
        )

    right = f"""  <rect x="468.5" y="0.5" width="451" height="147" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="492" y="28" class="sans" font-size="11" font-weight="600" fill="{t['ink_3']}">Portfolio health</text>
  <text x="896" y="28" text-anchor="end" class="mono" font-size="9.5" fill="{t['ink_3']}">{tot_h} original repos</text>

  <circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="{t['bar_muted']}" stroke-width="8"/>
  <circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="{t['accent']}" stroke-width="8"
          stroke-linecap="round" stroke-dasharray="{dash_on:.1f} {circ:.1f}"
          transform="rotate(-90 {rcx} {rcy})"/>
  <text x="{rcx}" y="{rcy + 5}" text-anchor="middle" class="sans" font-size="20" font-weight="750" fill="{t['ink']}">{pct}%</text>
  <text x="{rcx}" y="{rcy + 18}" text-anchor="middle" class="mono" font-size="7.8" fill="{t['ink_3']}">SCORE</text>
  {"".join(bar_svg)}"""

    return svg_doc(
        w, h,
        "Weekly Rhythm and Portfolio Health",
        f"Most active weekday is {wd_labels[peak_i]} ({peak_pct}% of contributions). Portfolio documentation and hygiene score is {pct}%.",
        left + "\n" + right,
    )


def build_snake(theme_name: str, m: dict[str, Any]) -> str:
    """Custom animated Contribution Snake with eyes & halo, clickable to docs/snake.html."""
    t = THEMES[theme_name]
    w, h = 920, 152
    weeks = m["weeks"][-53:]
    cols = len(weeks)
    cell, gap = 12.6, 3.6
    step = cell + gap
    grid_w = cols * step - gap
    gx = (w - grid_w) / 2
    gy = 38.0

    rects = []
    active_count = 0
    for wi, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            cnt = d["contributionCount"]
            if cnt > 0:
                active_count += 1
            x = gx + wi * step
            y = gy + d["weekday"] * step
            rects.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3" fill="{t["heat"][heat_level(cnt)]}"/>')

    pts: list[tuple[float, float]] = []
    for row in range(7):
        col_range = range(cols) if row % 2 == 0 else range(cols - 1, -1, -1)
        for col in col_range:
            pts.append((gx + col * step + cell / 2, gy + row * step + cell / 2))
    path_d = "M " + " L ".join(f"{px:.1f} {py:.1f}" for px, py in pts)

    dur = 26.0
    start_phase = 0.36
    snake_segs = []
    seg_specs = [
        (0.0034, 5.7, 0.90, t["accent"]),
        (0.0068, 5.1, 0.78, t["accent_mid"]),
        (0.0102, 4.6, 0.65, t["accent_mid"]),
        (0.0136, 4.1, 0.50, t["accent_mid"]),
        (0.0170, 3.6, 0.36, t["heat"][2]),
        (0.0204, 3.1, 0.24, t["heat"][2]),
    ]
    for lag, rad, op, col in reversed(seg_specs):
        begin = f"-{(start_phase - lag) * dur:.3f}s"
        snake_segs.append(
            f'<circle r="{rad}" fill="{col}" opacity="{op}">'
            f'<animateMotion dur="{dur}s" begin="{begin}" repeatCount="indefinite" path="{path_d}"/>'
            f'</circle>'
        )
    # Expressive snake head with soft halo + two tiny eyes
    head_begin = f"-{start_phase * dur:.3f}s"
    head = (
        f'<g>'
        f'<circle r="9.5" fill="{t["accent"]}" opacity="0.18"/>'
        f'<circle r="6.6" fill="{t["accent"]}"/>'
        f'<circle cx="-2.1" cy="-1.9" r="1.0" fill="{t["eye"]}"/>'
        f'<circle cx="2.1" cy="-1.9" r="1.0" fill="{t["eye"]}"/>'
        f'<animateMotion dur="{dur}s" begin="{head_begin}" repeatCount="indefinite" path="{path_d}"/>'
        f'</g>'
    )

    body = f"""  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="24" y="24" class="sans" font-size="11" font-weight="600" fill="{t['ink']}">Contribution snake</text>
  <text x="142" y="24" class="mono" font-size="9.5" fill="{t['ink_3']}">&#183; click to play Commit Snake &#8599;</text>
  <rect x="{w - 134}" y="10" width="110" height="19" rx="9.5" fill="{t['accent_soft']}" stroke="{t['accent_border']}" stroke-width="0.9"/>
  <text x="{w - 79}" y="22.8" text-anchor="middle" class="mono" font-size="9.2" font-weight="600" fill="{t['accent_ink']}">{active_count} active tiles</text>
  {"".join(rects)}
  {"".join(snake_segs)}
  {head}"""

    return svg_doc(w, h, "Contribution Snake Animation", f"Animated emerald snake traversing {active_count} active tiles. Click to play Commit Snake.", body)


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
            x1, x2 = nx + nw, nodes[i + 1][0] - 2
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

    return svg_doc(w, h, "Data Pipeline Flow", "Shipped DuckDB pipeline and Clickstream design spec.", body, defs=defs)


def glyph_svg(kind: str, t: dict[str, Any]) -> str:
    if kind == "chart":
        return (
            f'<polyline points="392,35 402,30 411,36 420,23 429,27" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="429" cy="27" r="2.6" fill="{t["accent"]}"/>'
        )
    if kind == "shield":
        return (
            f'<path d="M418 17 l9 3.6 v7.2 c0 5.4 -4 9 -9 10.8 c-5 -1.8 -9 -5.4 -9 -10.8 v-7.2 z" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'<polyline points="414,28 417,31 422.5,25" fill="none" stroke="{t["accent"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    if kind == "doc":
        return (
            f'<rect x="410" y="18" width="18" height="21" rx="3.2" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5"/>'
            f'<line x1="414" y1="24.5" x2="424" y2="24.5" stroke="{t["ink_2"]}" stroke-width="1.3"/>'
            f'<line x1="414" y1="29" x2="424" y2="29" stroke="{t["ink_2"]}" stroke-width="1.3"/>'
            f'<line x1="414" y1="33.5" x2="420" y2="33.5" stroke="{t["ink_3"]}" stroke-width="1.3"/>'
        )
    return (
        f'<circle cx="394" cy="28" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.4"/>'
        f'<line x1="397" y1="28" x2="408" y2="28" stroke="{t["ink_3"]}" stroke-width="1.3" stroke-dasharray="2 2"/>'
        f'<circle cx="411" cy="28" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.4"/>'
        f'<line x1="414" y1="28" x2="425" y2="28" stroke="{t["ink_3"]}" stroke-width="1.3" stroke-dasharray="2 2"/>'
        f'<circle cx="428" cy="28" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.4"/>'
    )


def build_card(theme_name: str, spec: dict[str, Any], repo_meta: dict[str, Any] | None) -> str:
    t = THEMES[theme_name]
    w, h = 452, 146
    dashed = spec.get("dashed", False)
    stroke_attr = ' stroke-dasharray="5 3"' if dashed else ""
    pill_fill = t["accent_soft"] if spec.get("accent") else t["pill_bg"]
    pill_stroke = t["accent_border"] if spec.get("accent") else t["pill_border"]
    pill_fg = t["accent_ink"] if spec.get("accent") else t["ink_2"]
    tag = spec["tag"]
    tag_w = len(tag) * 6.0 + 18

    cx = 22.0
    chip_svg = []
    for ch in spec["chips"]:
        cw = len(ch) * 5.8 + 16
        chip_svg.append(
            f'<rect x="{cx:.1f}" y="108" width="{cw:.1f}" height="21" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{cx + cw/2:.1f}" y="121.8" text-anchor="middle" class="mono" font-size="9" font-weight="500" fill="{t["ink_2"]}">{esc(ch)}</text>'
        )
        cx += cw + 6

    meta_parts = []
    if repo_meta:
        if repo_meta.get("stars", 0) > 0:
            meta_parts.append(f"★ {repo_meta['stars']}")
        if repo_meta.get("pushed_at"):
            meta_parts.append(fmt_short_date(repo_meta["pushed_at"]))
    meta_parts.append(spec["meta"])
    meta_text = " · ".join(meta_parts)

    body = f"""  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"{stroke_attr}/>
  <rect x="22" y="18" width="{tag_w:.1f}" height="20" rx="10" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="0.9"/>
  <text x="{22 + tag_w/2:.1f}" y="31.2" text-anchor="middle" class="sans" font-size="9.4" font-weight="600" fill="{pill_fg}">{esc(tag)}</text>
  {glyph_svg(spec.get("glyph", "doc"), t)}
  <text x="22" y="61" class="sans" font-size="16.5" font-weight="700" letter-spacing="-0.3" fill="{t['ink']}">{esc(spec['title'])}</text>
  <text x="22" y="79" class="sans" font-size="11.2" fill="{t['ink_2']}">{esc(spec['line1'])}</text>
  <text x="22" y="94" class="sans" font-size="11.2" fill="{t['ink_2']}">{esc(spec['line2'])}</text>
  {"".join(chip_svg)}
  <text x="{w - 22}" y="122" text-anchor="end" class="sans" font-size="9.2" font-weight="500" fill="{t['ink_3']}">{esc(meta_text)} &#8599;</text>"""

    return svg_doc(w, h, spec["title"], f"{spec['line1']} {spec['line2']}", body)


def build_arcade_banner(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 452, 232
    css = (
        "    @keyframes fall1 { 0% { transform: translateY(-20px); opacity: 0; } 12% { opacity: 1; } 85% { opacity: 1; } 100% { transform: translateY(112px); opacity: 0; } }\n"
        "    @keyframes fall2 { 0% { transform: translateY(-30px); opacity: 0; } 15% { opacity: 1; } 82% { opacity: 1; } 100% { transform: translateY(112px); opacity: 0; } }\n"
        "    @keyframes pod { 0%,100% { transform: translateX(0px); } 35% { transform: translateX(132px); } 70% { transform: translateX(48px); } }\n"
        "    .f1 { animation: fall1 3.2s linear infinite; }\n"
        "    .f2 { animation: fall2 3.8s linear 1.1s infinite; }\n"
        "    .f3 { animation: fall1 3.5s linear 2.0s infinite; }\n"
        "    .pod { animation: pod 4.8s ease-in-out infinite; }\n"
    )
    btn_fg = "#09090b" if theme_name == "dark" else "#ffffff"
    body = f"""  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="22" y="27" class="sans" font-size="11.5" font-weight="650" fill="{t['ink']}">Pipeline Rush</text>
  <rect x="334" y="13" width="96" height="19" rx="9.5" fill="{t['accent_soft']}" stroke="{t['accent_border']}" stroke-width="0.9"/>
  <text x="382" y="26" text-anchor="middle" class="mono" font-size="9.2" font-weight="600" fill="{t['accent_ink']}">60fps &#183; Play</text>

  <clipPath id="ar-{theme_name}"><rect x="22" y="42" width="408" height="130" rx="10"/></clipPath>
  <rect x="22" y="42" width="408" height="130" rx="10" fill="{t['card_alt']}" stroke="{t['border_soft']}" stroke-width="1"/>
  <g clip-path="url(#ar-{theme_name})">
    <line x1="124" y1="42" x2="124" y2="172" stroke="{t['border_soft']}" stroke-width="1" stroke-dasharray="3 4"/>
    <line x1="226" y1="42" x2="226" y2="172" stroke="{t['border_soft']}" stroke-width="1" stroke-dasharray="3 4"/>
    <line x1="328" y1="42" x2="328" y2="172" stroke="{t['border_soft']}" stroke-width="1" stroke-dasharray="3 4"/>
    <g class="f1">
      <rect x="139" y="44" width="66" height="22" rx="6" fill="{t['accent_soft']}" stroke="{t['accent']}" stroke-width="1.1"/>
      <text x="172" y="58.5" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{t['accent_ink']}">PARQUET</text>
    </g>
    <g class="f2">
      <rect x="250" y="44" width="54" height="22" rx="6" fill="{t['danger_soft']}" stroke="{t['danger']}" stroke-width="1.1"/>
      <text x="277" y="58.5" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{t['danger']}">NULL</text>
    </g>
    <g class="f3">
      <rect x="348" y="44" width="56" height="22" rx="6" fill="{t['accent_soft']}" stroke="{t['accent']}" stroke-width="1.1"/>
      <text x="376" y="58.5" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{t['accent_ink']}">SQL &#10003;</text>
    </g>
    <g class="pod">
      <rect x="114" y="148" width="76" height="12" rx="6" fill="{t['accent']}"/>
      <rect x="138" y="142" width="28" height="6" rx="3" fill="{t['ink']}" opacity="0.85"/>
    </g>
  </g>

  <text x="22" y="196" class="sans" font-size="11.2" font-weight="600" fill="{t['ink']}">Catch clean Parquet/SQL &#183; Dodge NULL &amp; DUP</text>
  <text x="22" y="213" class="sans" font-size="9.8" fill="{t['ink_3']}">+ Commit Snake &amp; Tic-Tac-Toe inside Arcade</text>
  <rect x="332" y="187" width="98" height="28" rx="8" fill="{t['accent']}" />
  <text x="381" y="205" text-anchor="middle" class="sans" font-size="10.8" font-weight="700" fill="{btn_fg}">Play now &#8599;</text>"""

    return svg_doc(w, h, "Play Pipeline Rush Mini-Game", "Animated preview card for Pipeline Rush browser arcade game.", body, css=css)


def replace_marker(text: str, name: str, content: str) -> str:
    pattern = re.compile(rf"(<!-- AUTO:{name}:START -->)(.*?)(<!-- AUTO:{name}:END -->)", re.S)
    if not pattern.search(text):
        return text
    return pattern.sub(rf"\1\n\n{content}\n\n\3", text)


def update_readme_markers(m: dict[str, Any], cfg: dict[str, Any]) -> None:
    if not README_FILE.exists():
        return
    txt = README_FILE.read_text(encoding="utf-8")
    ignore = set(cfg.get("ignore_repos", []))

    recent_rows = [r for r in m["repos"].get("recent", []) if r["name"] not in ignore and not r.get("archived")][:8]
    if recent_rows:
        md_lines = [
            "| Repository | Language | Updated |",
            "|---|---|---|",
        ]
        for r in recent_rows:
            lang = r["language"] or "Docs / SQL"
            desc = r.get("description") or ""
            if len(desc) > 64:
                desc = desc[:62].rstrip() + "…"
            note = f" — {desc}" if desc else ""
            fresh = " `NEW`" if days_since(r.get("pushed_at", ""), m["updated_date"]) <= 7 else ""
            stars = f" · ★ {r['stars']}" if r.get("stars", 0) > 0 else ""
            md_lines.append(f"| [`{r['name']}`]({r['url']}){fresh}{note} | {lang}{stars} | {fmt_short_date(r['pushed_at'])} |")
        txt = replace_marker(txt, "RECENT", "\n".join(md_lines))

    if GAME_STATE_FILE.exists():
        gs = json.loads(GAME_STATE_FILE.read_text(encoding="utf-8"))
        board = gs["board"]
        repo_slug = f"{cfg['login']}/{cfg['login']}"
        rows = ["| | | |", "|:---:|:---:|:---:|"]
        for r_idx in range(3):
            cols = []
            for c_idx in range(3):
                idx = r_idx * 3 + c_idx
                val = board[idx]
                if val in ("X", "O"):
                    cols.append(f"**{val}**")
                else:
                    url = f"https://github.com/{repo_slug}/issues/new?title=tictactoe%3Amove%3A{idx}&body=Click+%22Submit+new+issue%22+to+play+cell+{idx+1}!"
                    cols.append(f"[Play {idx+1}]({url})")
            rows.append("| " + " | ".join(cols) + " |")
        reset_url = f"https://github.com/{repo_slug}/issues/new?title=tictactoe%3Areset&body=Click+%22Submit+new+issue%22+to+start+a+new+game!"
        pad = "\n".join(rows) + f"\n\n[New game]({reset_url}) · Last: `@{gs.get('last_player', 'pradeep-0918')}`"
        txt = replace_marker(txt, "GAME_PAD", pad)

    hl_pct = (m.get("health") or {}).get("score_pct", 0)
    footer = (
        f"<sub>Trichy, India · {m['repos']['public_total']} public repos · "
        f"{m['contributions']['total']} contribs (12m) · Health {hl_pct}% · "
        f"Synced {m['updated_date']} · "
        f"<a href=\"https://github.com/{cfg['login']}/{cfg['login']}/actions/workflows/update-dashboard.yml\">Sync now &#8599;</a></sub>"
    )
    txt = replace_marker(txt, "FOOTER", footer)
    README_FILE.write_text(txt, encoding="utf-8")


def generate_all(m: dict[str, Any], cfg: dict[str, Any]) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    recent_by_name = {r["name"]: r for r in m["repos"].get("recent", [])}

    builders: dict[str, Any] = {
        "masthead": lambda th: build_masthead(th, m, cfg),
        "telemetry": lambda th: build_telemetry(th, m),
        "insights": lambda th: build_insights(th, m),
        "snake": lambda th: build_snake(th, m),
        "pipeline": build_pipeline,
        "arcade-banner": build_arcade_banner,
    }
    card_names = ["card-zippto", "card-1m1b", "card-vault", "card-clickstream"]
    for cname, spec in zip(card_names, cfg["featured_repos"]):
        builders[cname] = (lambda s, rm: lambda th: build_card(th, s, rm))(spec, recent_by_name.get(spec["name"]))

    keep = {f"{name}-{th}.svg" for name in builders for th in ("dark", "light")}
    keep.update({"game-board-dark.svg", "game-board-light.svg"})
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
    parser.add_argument("--from-graphql", type=Path, help="Normalize a saved GraphQL JSON file into data/metrics.json")
    parser.add_argument("--update-readme", action="store_true", help="Update AUTO markers inside README.md")
    parser.add_argument("--skip-if-unchanged", action="store_true", help="Skip rewriting metrics/SVGs if only date changed")
    args = parser.parse_args()

    cfg = load_config()
    if args.refresh:
        metrics = fetch_live_metrics(cfg["login"])
        if args.skip_if_unchanged and DATA_FILE.exists():
            old = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if metrics_fingerprint(old) == metrics_fingerprint(metrics):
                print("No metric or repo changes detected; skipping commit.")
                return
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    elif args.from_graphql:
        raw = json.loads(args.from_graphql.read_text(encoding="utf-8-sig"))
        metrics = normalize_graphql(raw, cfg["login"])
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    else:
        metrics = json.loads(DATA_FILE.read_text(encoding="utf-8"))

    written = generate_all(metrics, cfg)
    if args.update_readme:
        update_readme_markers(metrics, cfg)
    print(f"Generated {len(written)} SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
