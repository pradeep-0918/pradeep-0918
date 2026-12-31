"""Ultra-fast Carbon/Paper Bento + DuckDB SQL Console generator (v6).

Zero third-party dependencies (Python 3.10+ stdlib only).
Performance-engineered for instant GitHub rendering:
  - Uses SVG <pattern> for empty heatmap cells (cuts ~315 DOM nodes per SVG)
  - Uses minimal 14-vertex serpentine path + single <mpath> reference for Snake
    (shrinks snake SVG from ~63 KB -> ~4 KB; 15x smaller, silky 60fps!)
  - Merges Telemetry + Weekly Rhythm + Portfolio Health into ONE dashboard SVG
  - Replaces plain bottom Markdown bullets with a visual Journey & Education SVG
  - Excludes pradeep-0918 self-pushes from metrics_fingerprint (zero self-loops)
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
NOW_FILE = ROOT / "data" / "now.json"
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
        "kw": "#60a5fa",
        "str": "#fbbf24",
        "danger": "#f87171",
        "danger_soft": "rgba(248,113,113,0.14)",
        "eye": "#09090b",
        "pill_bg": "#202025",
        "pill_border": "#303038",
        "empty_cell": "#202025",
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
        "kw": "#2563eb",
        "str": "#b45309",
        "danger": "#dc2626",
        "danger_soft": "rgba(220,38,38,0.10)",
        "eye": "#ffffff",
        "pill_bg": "#ffffff",
        "pill_border": "#e4e4e7",
        "empty_cell": "#e8e8ec",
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

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Inter',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"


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
            "User-Agent": f"{login}-auto-profile-v6",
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
        with_readme += int(bool(r.get("readme")))
        with_desc += int(bool((r.get("description") or "").strip()))
        with_topics += int(bool((r.get("repositoryTopics") or {}).get("nodes")))
        with_license += int(bool(r.get("licenseInfo")))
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


def load_now() -> dict[str, Any]:
    if NOW_FILE.exists():
        return json.loads(NOW_FILE.read_text(encoding="utf-8"))
    return {
        "building": "Data engineering pipelines & interactive tools",
        "studying": "Probability, Linear Algebra & SQL",
        "open_for": "2027 Data Engineering & Analytics roles",
        "goal_label": "GATE DA 2027",
        "goal_date": "2027-02-07",
        "goal_start": "2026-09-01",
    }


def metrics_fingerprint(m: dict[str, Any], self_repo: str = "pradeep-0918", now: dict[str, Any] | None = None) -> str:
    """Stable hash of meaningful metrics — ignores updated_date, date_range window roll,
    and self-repo pushed_at so github-actions[bot] never triggers infinite sync loops."""
    c = m.get("contributions", {})
    r = m.get("repos", {})
    non_self = [
        (x["name"], x.get("pushed_at", ""), x.get("stars", 0), x.get("forks", 0), x.get("language", ""), x.get("description", ""))
        for x in r.get("recent", [])
        if x.get("name") != self_repo
    ][:12]
    payload = {
        "followers": (m.get("account") or {}).get("followers", 0),
        "total": c.get("total", 0),
        "commits": c.get("commits", 0),
        "issues": c.get("issues", 0),
        "private": c.get("private", 0),
        "active_days": c.get("active_days", 0),
        "streak": (c.get("longest_streak", 0), c.get("current_streak", 0)),
        "peak": (c.get("peak_count", 0), c.get("peak_date", "")),
        "wd": c.get("weekday_mon_sun", []),
        "repos_cnt": (r.get("public_total", 0), r.get("original_public", 0), r.get("stars", 0), r.get("forks", 0)),
        "health": m.get("health", {}),
        "langs": [(x["name"], x["pct"]) for x in m.get("languages", [])],
        "non_self": non_self,
        "now": now or {},
    }
    return json.dumps(payload, sort_keys=True)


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
    d_blk = f"<defs>{defs}</defs>" if defs else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">'
        f'<title>{esc(title)}</title><desc>{esc(desc)}</desc>'
        f'{d_blk}<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{css}</style>'
        f'{body}</svg>\n'
    )


def pick_latest_repo(metrics: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    ignore = set(cfg.get("ignore_repos", []))
    for r in metrics["repos"].get("recent", []):
        if r["name"] not in ignore and not r.get("archived"):
            return r
    return {"name": "gate-da-2027-studio", "language": "Python", "description": "GATE DA 2027 Studio PWA", "pushed_at": metrics["updated_date"], "stars": 1}


def build_masthead(theme_name: str, m: dict[str, Any], cfg: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    prof = cfg["profile"]
    w, h = 920, 200
    monthly = m["monthly"]
    max_mc = max((x["count"] for x in monthly), default=1) or 1
    peak_ym = max(monthly, key=lambda x: x["count"])["ym"] if monthly else ""

    latest = pick_latest_repo(m, cfg)
    l_name = latest["name"]
    if len(l_name) > 22:
        l_name = l_name[:21] + "…"
    l_lang = latest.get("language") or "Docs"
    l_col = t["langs"].get(l_lang, t["accent"])
    l_desc = latest.get("description") or f"Public {l_lang} repository"
    if len(l_desc) > 38:
        l_desc = l_desc[:37].rstrip() + "…"
    l_footer = f"Updated {fmt_short_date(latest.get('pushed_at', ''))} · ★ {latest.get('stars', 0)}"
    is_new = days_since(latest.get("pushed_at", ""), m["updated_date"]) <= 3
    new_badge = (
        f'<rect x="854" y="20" width="42" height="17" rx="8.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="875" y="31.5" text-anchor="middle" class="m" font-size="8.2" font-weight="700" fill="{t["accent_ink"]}">NEW</text>'
        if is_new else f'<circle cx="894" cy="28" r="3" fill="{t["accent"]}" class="d"/>'
    )

    bx0, bw_tot, base_y, max_bh = 638.0, 258.0, 140.0, 40.0
    slot = bw_tot / max(len(monthly), 1)
    bar_w = slot * 0.58
    bars = "".join(
        f'<rect x="{bx0+i*slot+(slot-bar_w)/2:.1f}" y="{base_y-(max(3,(x["count"]/max_mc)*max_bh) if x["count"] else 2):.1f}" width="{bar_w:.1f}" height="{(max(3,(x["count"]/max_mc)*max_bh) if x["count"] else 2):.1f}" rx="2.5" fill="{t["accent"] if x["ym"]==peak_ym else t["bar_muted"]}"/>'
        for i, x in enumerate(monthly)
    )
    css = "@keyframes b{0%,100%{opacity:1}50%{opacity:.35}}.d{animation:b 2.8s ease-in-out infinite}"
    body = (
        f'<rect x=".5" y=".5" width="601" height="199" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<line x1="18" y1="1.5" x2="584" y2="1.5" stroke="{t["top_hi"]}"/>'
        f'<rect x="28" y="24" width="32" height="32" rx="9" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="44" y="44.5" text-anchor="middle" class="m" font-size="12.5" font-weight="700" fill="{t["ink"]}">PL</text>'
        f'<rect x="70" y="28" width="160" height="24" rx="12" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}"/>'
        f'<circle cx="84" cy="40" r="3.2" fill="{t["accent"]}" class="d"/>'
        f'<text x="94" y="43.5" class="s" font-size="10.6" font-weight="600" fill="{t["accent_ink"]}">{esc(prof["status"])}</text>'
        f'<text x="28" y="99" class="s" font-size="40" font-weight="750" letter-spacing="-1.4" fill="{t["ink"]}">{esc(prof["name"])}</text>'
        f'<text x="28" y="126" class="s" font-size="15" fill="{t["ink_2"]}">{esc(prof["subtitle"])}</text>'
        f'<rect x="28" y="148" width="176" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="116" y="164.5" text-anchor="middle" class="s" font-size="10.5" font-weight="500" fill="{t["ink_2"]}">{esc(prof["college"])}</text>'
        f'<rect x="212" y="148" width="96" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="260" y="164.5" text-anchor="middle" class="m" font-size="10.3" font-weight="600" fill="{t["ink"]}">{esc(prof["cgpa"])}</text>'
        f'<rect x="316" y="148" width="126" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="379" y="164.5" text-anchor="middle" class="s" font-size="10.5" font-weight="500" fill="{t["ink_2"]}">{esc(prof["internship"])}</text>'
        f'<rect x="450" y="148" width="96" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="498" y="164.5" text-anchor="middle" class="s" font-size="10.5" font-weight="500" fill="{t["ink_2"]}">{esc(prof["location"])}</text>'
        f'<rect x="616.5" y=".5" width="303" height="199" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<line x1="634" y1="1.5" x2="902" y2="1.5" stroke="{t["top_hi"]}"/>'
        f'<text x="638" y="33" class="s" font-size="10.8" font-weight="600" fill="{t["ink_3"]}">Latest push · auto-synced</text>{new_badge}'
        f'<text x="638" y="59" class="m" font-size="16" font-weight="700" letter-spacing="-.4" fill="{t["ink"]}">{esc(l_name)}</text>'
        f'<circle cx="642" cy="76" r="3.4" fill="{l_col}"/>'
        f'<text x="651" y="79.5" class="s" font-size="11" fill="{t["ink_2"]}">{esc(l_lang)} · {esc(fmt_short_date(latest.get("pushed_at", "")))}</text>'
        f'{bars}<line x1="638" y1="141" x2="896" y2="141" stroke="{t["border_soft"]}"/>'
        f'<text x="638" y="161" class="m" font-size="10" font-weight="600" fill="{t["accent_ink"]}">{esc(l_footer)}</text>'
        f'<text x="638" y="177" class="s" font-size="9.6" fill="{t["ink_3"]}">{esc(l_desc)}</text>'
    )
    return svg_doc(w, h, prof["name"], "Auto-syncing Carbon/Paper Bento hero.", body, css=css)


def build_sql_card(theme_name: str, m: dict[str, Any], cfg: dict[str, Any]) -> str:
    """Signature unique Data Engineer visual: live DuckDB SQL profile console."""
    t = THEMES[theme_name]
    w, h = 920, 122
    c = m["contributions"]
    r = m["repos"]
    hl = m.get("health", {})
    wd_vals = c.get("weekday_mon_sun") or [0] * 7
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    peak_i = wd_vals.index(max(wd_vals)) if sum(wd_vals) else 0
    peak_pct = round(wd_vals[peak_i] / (sum(wd_vals) or 1) * 100)
    latest = pick_latest_repo(m, cfg)
    top_str = latest["name"][:20] + ("…" if len(latest["name"]) > 20 else "")
    if latest.get("stars", 0):
        top_str += f" ★{latest['stars']}"

    followers = (m.get("account") or {}).get("followers", 0)
    cols = [
        (24, "ROLE", "Data Eng · ML", t["ink"]),
        (160, "REPOS", f"{r['public_total']} ({r['original_public']} orig)", t["ink"]),
        (296, "CONTRIBS_12M", f"{c['total']} (+{c['private']} priv)", t["accent_ink"]),
        (444, "STREAK", f"{c['current_streak']}d now · {c['longest_streak']}d best", t["ink"]),
        (606, "FOLLOWERS", f"{followers} · {wd_names[peak_i]} peak", t["ink"]),
        (742, "LATEST_REPO", top_str, t["accent_ink"]),
    ]
    tbl_hdr = "".join(f'<text x="{x}" y="77" class="m" font-size="8.6" font-weight="700" fill="{t["ink_3"]}">{lbl}</text>' for x, lbl, _, _ in cols)
    tbl_val = "".join(f'<text x="{x}" y="97" class="m" font-size="10.2" font-weight="600" fill="{col}">{esc(val)}</text>' for x, _, val, col in cols)
    css = "@keyframes k{0%,49%{opacity:1}50%,100%{opacity:0}}.k{animation:k 1.2s step-end infinite}"
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<circle cx="22" cy="19" r="3.4" fill="{t["accent"]}"/><text x="33" y="22.5" class="m" font-size="9.6" font-weight="600" fill="{t["ink_3"]}">duckdb · profile.sql</text>'
        f'<text x="896" y="22.5" text-anchor="end" class="m" font-size="9" fill="{t["ink_3"]}">1 row · {esc(m["updated_date"])} · live</text>'
        f'<line x1="16" y1="30" x2="904" y2="30" stroke="{t["border_soft"]}"/>'
        f'<text x="24" y="49" class="m" font-size="10.4" fill="{t["ink_2"]}"><tspan fill="{t["kw"]}" font-weight="700">SELECT</tspan> role, repos, contribs_12m, streak, followers, latest_repo <tspan fill="{t["kw"]}" font-weight="700">FROM</tspan> github.pradeep_0918 <tspan fill="{t["kw"]}" font-weight="700">WHERE</tspan> status=<tspan fill="{t["str"]}">\'open_2027\'</tspan>;<tspan class="k" fill="{t["accent"]}"> ▌</tspan></text>'
        f'<rect x="16" y="61" width="888" height="47" rx="8" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'{tbl_hdr}<line x1="24" y1="83" x2="896" y2="83" stroke="{t["border_soft"]}"/>{tbl_val}'
    )
    return svg_doc(w, h, "Live DuckDB Profile Query", f"{r['public_total']} repos, {c['total']} contributions, {followers} followers, latest {latest['name']}.", body, css=css)


def build_now(theme_name: str, m: dict[str, Any], now: dict[str, Any]) -> str:
    """3-tile live Bento: Now status (data/now.json) + GATE DA 2027 countdown + Streak/Reach."""
    t = THEMES[theme_name]
    w, h = 920, 118
    c = m["contributions"]
    r = m["repos"]
    followers = (m.get("account") or {}).get("followers", 0)
    today_iso = dt.date.today().isoformat()
    try:
        g_target = dt.date.fromisoformat(now.get("goal_date", "2027-02-07"))
        g_start = dt.date.fromisoformat(now.get("goal_start", "2026-09-01"))
        g_today = dt.date.fromisoformat(today_iso)
        days_left = (g_target - g_today).days
        span = max((g_target - g_start).days, 1)
        pct = max(0.0, min(1.0, (g_today - g_start).days / span))
    except ValueError:
        days_left, pct = 0, 1.0

    if days_left > 0:
        cd_num, cd_sub = str(days_left), "days left · Feb 2027"
    elif days_left == 0:
        cd_num, cd_sub = "TODAY", "All the best!"
    else:
        cd_num, cd_sub = "2027", "Class of 2027"

    at_peak = c["current_streak"] >= c["longest_streak"] and c["current_streak"] > 0
    streak_note = "New best streak!" if at_peak else f"Best: {c['longest_streak']}d"
    bld = (now.get("building", "")[:63] + "…") if len(now.get("building", "")) > 64 else now.get("building", "")
    std = (now.get("studying", "")[:63] + "…") if len(now.get("studying", "")) > 64 else now.get("studying", "")
    opn = (now.get("open_for", "")[:63] + "…") if len(now.get("open_for", "")) > 64 else now.get("open_for", "")
    css = "@keyframes np{0%,100%{opacity:1}50%{opacity:.35}}.np{animation:np 2.6s ease-in-out infinite}"

    body = (
        # Left card: Now (x=0..514)
        f'<rect x=".5" y=".5" width="513" height="117" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="22" y="25" class="s" font-size="10.6" font-weight="650" fill="{t["ink"]}">Now</text>'
        f'<text x="52" y="25" class="m" font-size="9" fill="{t["ink_3"]}">· data/now.json</text>'
        f'<circle cx="490" cy="21" r="3" fill="{t["accent"]}" class="np"/>'
        f'<line x1="22" y1="34" x2="492" y2="34" stroke="{t["border_soft"]}"/>'
        f'<text x="22" y="55" class="m" font-size="8.4" font-weight="700" fill="{t["ink_3"]}">BUILDING</text>'
        f'<text x="92" y="55" class="s" font-size="10.4" font-weight="500" fill="{t["ink"]}">{esc(bld)}</text>'
        f'<text x="22" y="76" class="m" font-size="8.4" font-weight="700" fill="{t["ink_3"]}">STUDYING</text>'
        f'<text x="92" y="76" class="s" font-size="10.4" font-weight="500" fill="{t["ink_2"]}">{esc(std)}</text>'
        f'<text x="22" y="97" class="m" font-size="8.4" font-weight="700" fill="{t["ink_3"]}">OPEN FOR</text>'
        f'<text x="92" y="97" class="s" font-size="10.4" font-weight="600" fill="{t["accent_ink"]}">{esc(opn)}</text>'
        # Center card: Countdown (x=528..728)
        f'<rect x="528.5" y=".5" width="199" height="117" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="548" y="25" class="s" font-size="10.6" font-weight="650" fill="{t["ink"]}">{esc(now.get("goal_label","GATE DA 2027"))}</text>'
        f'<text x="548" y="67" class="m" font-size="30" font-weight="700" letter-spacing="-1" fill="{t["ink"]}">{esc(cd_num)}</text>'
        f'<text x="548" y="83" class="s" font-size="9.6" fill="{t["ink_3"]}">{esc(cd_sub)}</text>'
        f'<rect x="548" y="94" width="159" height="5" rx="2.5" fill="{t["bar_muted"]}"/>'
        f'<rect x="548" y="94" width="{159*pct:.1f}" height="5" rx="2.5" fill="{t["accent"]}"/>'
        # Right card: Streak & Reach (x=742..920)
        f'<rect x="742.5" y=".5" width="177" height="117" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="762" y="25" class="s" font-size="10.6" font-weight="650" fill="{t["ink"]}">Momentum</text>'
        f'<text x="762" y="66" class="m" font-size="30" font-weight="700" letter-spacing="-1" fill="{t["accent_ink"] if at_peak else t["ink"]}">{c["current_streak"]}d</text>'
        f'<text x="816" y="63" class="s" font-size="10" fill="{t["ink_2"]}">streak</text>'
        f'<text x="762" y="82" class="s" font-size="9.5" fill="{t["accent_ink"] if at_peak else t["ink_3"]}">{esc(streak_note)}</text>'
        f'<line x1="762" y1="91" x2="898" y2="91" stroke="{t["border_soft"]}"/>'
        f'<text x="762" y="106" class="m" font-size="9.2" fill="{t["ink_2"]}"><tspan fill="{t["ink"]}" font-weight="700">{followers}</tspan> followers · <tspan fill="{t["ink"]}" font-weight="700">+{r["created_this_year"]}</tspan> repos/yr</text>'
    )
    return svg_doc(w, h, "Live Now Status and GATE DA 2027 Countdown", f"Building {bld}. {cd_num} {cd_sub}. Current streak {c['current_streak']}d, {followers} followers.", body, css=css)


def build_dashboard(theme_name: str, m: dict[str, Any]) -> str:
    """Merged ultra-fast Telemetry + Weekly Rhythm + Health Ring (1 SVG instead of 2, <pattern> grid!)."""
    t = THEMES[theme_name]
    w, h = 920, 300
    c, r = m["contributions"], m["repos"]
    weeks, langs = m["weeks"][-53:], m["languages"]
    num_w = len(weeks)

    # Pattern grid for empty cells (1 pattern replaces ~315 <rect> elements!)
    cell, gap = 6.2, 1.85
    step = cell + gap
    bx, bw, gx, gy = 220, 464, 240.0, 48.0
    gw = num_w * step - gap
    gh = 7 * step - gap
    pat_id = f"g{theme_name[0]}"
    defs = (
        f'<pattern id="{pat_id}" x="{gx:.1f}" y="{gy:.1f}" width="{step:.2f}" height="{step:.2f}" patternUnits="userSpaceOnUse">'
        f'<rect width="{cell}" height="{cell}" rx="1.6" fill="{t["empty_cell"]}"/></pattern>'
        f'<clipPath id="l{theme_name[0]}"><rect x="720" y="90" width="178" height="7" rx="3.5"/></clipPath>'
    )
    active_rects = []
    last_mx = -99.0
    month_lbls = []
    for wi, wk in enumerate(weeks):
        if wk["contributionDays"] and any(d["date"][8:10] == "01" for d in wk["contributionDays"]):
            target = next(d["date"] for d in wk["contributionDays"] if d["date"][8:10] == "01")
            mx = gx + wi * step
            if mx - last_mx > 34 and mx < bx + bw - 30:
                month_lbls.append(f'<text x="{mx:.0f}" y="{gy-7:.0f}" class="s" font-size="8.6" fill="{t["ink_3"]}">{fmt_month(target[:7])}</text>')
                last_mx = mx
        for d in wk["contributionDays"]:
            if d["contributionCount"] > 0:
                x = gx + wi * step
                y = gy + d["weekday"] * step
                active_rects.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="1.6" fill="{t["heat"][heat_level(d["contributionCount"])]}"/>')

    prog_w = 158.0 * min(c["active_days"] / max(c["days_window"], 1), 1.0)
    leg_end = bx + bw - 20
    leg = f'<text x="{leg_end-78}" y="136.5" text-anchor="end" class="s" font-size="8.6" fill="{t["ink_3"]}">Less</text>'
    leg += "".join(f'<rect x="{leg_end-72+i*9.2}" y="130" width="7" height="7" rx="1.5" fill="{col}"/>' for i, col in enumerate(t["heat"]))
    leg += f'<text x="{leg_end}" y="136.5" text-anchor="end" class="s" font-size="8.6" fill="{t["ink_3"]}">More</text>'

    # Language stacked bar
    bar_x, bar_y, bar_w = 720.0, 90.0, 178.0
    cur_x = bar_x
    segs = []
    for i, lg in enumerate(langs):
        sw = max((lg["pct"] / 100.0) * bar_w, 3.0 if lg["pct"] > 0 else 0)
        if i == len(langs) - 1:
            sw = max(bar_x + bar_w - cur_x, 0)
        segs.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{sw:.1f}" height="7" fill="{t["langs"].get(lg["name"], t["ink_3"])}"/>')
        cur_x += sw
    lg_rows = "".join(
        f'<circle cx="{723+(i%2)*94}" cy="{117+(i//2)*18}" r="3" fill="{t["langs"].get(lg["name"], t["ink_3"])}"/>'
        f'<text x="{731+(i%2)*94}" y="{120+(i//2)*18}" class="s" font-size="9.6" font-weight="500" fill="{t["ink_2"]}">{"Jupyter" if lg["name"]=="Jupyter Notebook" else ("TS" if lg["name"]=="TypeScript" else ("JS" if lg["name"]=="JavaScript" else lg["name"]))}</text>'
        f'<text x="{802+(i%2)*94}" y="{120+(i//2)*18}" text-anchor="end" class="m" font-size="9" fill="{t["ink_3"]}">{lg["pct"]:.0f}%</text>'
        for i, lg in enumerate(langs[:4])
    )

    # Bottom row (y=168..299): Weekly rhythm + Portfolio health ring
    wd_vals = c.get("weekday_mon_sun") or [0] * 7
    wd_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    max_wd = max(wd_vals) or 1
    peak_i = wd_vals.index(max_wd)
    peak_pct = round(max_wd / (sum(wd_vals) or 1) * 100)
    wd_svg = []
    for i, (lbl, val) in enumerate(zip(wd_labels, wd_vals)):
        bh = max(4.0, (val / max_wd) * 48.0) if val else 2.0
        x = 28 + i * 56.5 + 10.2
        y = 268 - bh
        is_p = i == peak_i
        wd_svg.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="36" height="{bh:.1f}" rx="5" fill="{t["accent"] if is_p else t["bar_muted"]}"/>'
            f'<text x="{x+18:.1f}" y="{y-4:.1f}" text-anchor="middle" class="m" font-size="8.6" font-weight="600" fill="{t["accent_ink"] if is_p else t["ink_3"]}">{val}</text>'
            f'<text x="{x+18:.1f}" y="283" text-anchor="middle" class="s" font-size="9.4" font-weight="{"700" if is_p else "500"}" fill="{t["ink"] if is_p else t["ink_3"]}">{lbl}</text>'
        )

    hl = m.get("health") or {"total": 38, "with_readme": 36, "with_desc": 30, "with_topics": 26, "with_license": 26, "score_pct": 78}
    tot_h = max(hl["total"], 1)
    rad, rcx, rcy = 34.0, 532.0, 242.0
    circ = 2 * math.pi * rad
    dash_on = circ * (hl["score_pct"] / 100.0)
    hbars = "".join(
        f'<text x="602" y="{217+i*19}" class="s" font-size="10" font-weight="500" fill="{t["ink_2"]}">{lbl}</text>'
        f'<rect x="684" y="{210+i*19}" width="150" height="6" rx="3" fill="{t["bar_muted"]}"/>'
        f'<rect x="684" y="{210+i*19}" width="{150*cnt/tot_h:.1f}" height="6" rx="3" fill="{t["accent"]}"/>'
        f'<text x="896" y="{217+i*19}" text-anchor="end" class="m" font-size="9.3" fill="{t["ink_3"]}">{cnt}/{tot_h}</text>'
        for i, (lbl, cnt) in enumerate([("README", hl["with_readme"]), ("Description", hl["with_desc"]), ("Topics", hl["with_topics"]), ("MIT License", hl["with_license"])])
    )

    body = (
        f'<rect x=".5" y=".5" width="205" height="155" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="24" y="28" class="s" font-size="10.8" font-weight="600" fill="{t["ink_3"]}">Contributions · 12m</text>'
        f'<text x="24" y="75" class="s" font-size="40" font-weight="750" letter-spacing="-1.6" fill="{t["ink"]}">{c["total"]}</text>'
        f'<text x="24" y="95" class="s" font-size="10.8" fill="{t["ink_2"]}">{c["commits"]} commits · {c["private"]} private</text>'
        f'<rect x="24" y="112" width="158" height="5" rx="2.5" fill="{t["bar_muted"]}"/>'
        f'<rect x="24" y="112" width="{prog_w:.1f}" height="5" rx="2.5" fill="{t["accent"]}"/>'
        f'<text x="24" y="136" class="m" font-size="9.2" fill="{t["ink_3"]}">{c["active_days"]} active days · best {c["longest_streak"]}d</text>'
        f'<rect x="220.5" y=".5" width="463" height="155" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="240" y="28" class="s" font-size="10.8" font-weight="600" fill="{t["ink_3"]}">Activity matrix</text>'
        f'<text x="664" y="28" text-anchor="end" class="m" font-size="9.2" fill="{t["ink_3"]}">Peak {c["peak_count"]} · {fmt_short_date(c["peak_date"])}</text>'
        f'{"".join(month_lbls)}'
        f'<rect x="{gx:.1f}" y="{gy:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="url(#{pat_id})"/>'
        f'{"".join(active_rects)}'
        f'<text x="240" y="136.5" class="s" font-size="8.8" fill="{t["ink_3"]}">{fmt_month_year(m["date_range"]["start"])} – {fmt_month_year(m["date_range"]["end"])}</text>{leg}'
        f'<rect x="698.5" y=".5" width="221" height="155" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="720" y="28" class="s" font-size="10.8" font-weight="600" fill="{t["ink_3"]}">Public repos</text>'
        f'<text x="720" y="73" class="s" font-size="38" font-weight="750" letter-spacing="-1.4" fill="{t["ink"]}">{r["public_total"]}</text>'
        f'<text x="778" y="63" class="s" font-size="10.2" fill="{t["ink_2"]}">{r["original_public"]} original</text>'
        f'<text x="778" y="77" class="m" font-size="9" fill="{t["ink_3"]}">{r["stars"]} {"star" if r["stars"]==1 else "stars"} · +{r["created_this_year"]}/yr</text>'
        f'<rect x="720" y="90" width="178" height="7" rx="3.5" fill="{t["bar_muted"]}"/>'
        f'<g clip-path="url(#l{theme_name[0]})">{"".join(segs)}</g>{lg_rows}'
        f'<rect x=".5" y="168.5" width="451" height="131" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="24" y="192" class="s" font-size="10.8" font-weight="600" fill="{t["ink_3"]}">Weekly rhythm</text>'
        f'<text x="428" y="192" text-anchor="end" class="m" font-size="9.3" fill="{t["accent_ink"]}">Most active: {wd_labels[peak_i]} ({peak_pct}%)</text>'
        f'<line x1="24" y1="268" x2="428" y2="268" stroke="{t["border_soft"]}"/>{"".join(wd_svg)}'
        f'<rect x="468.5" y="168.5" width="451" height="131" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="492" y="192" class="s" font-size="10.8" font-weight="600" fill="{t["ink_3"]}">Portfolio health</text>'
        f'<text x="896" y="192" text-anchor="end" class="m" font-size="9.3" fill="{t["ink_3"]}">{tot_h} original repos</text>'
        f'<circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="{t["bar_muted"]}" stroke-width="7.5"/>'
        f'<circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="{t["accent"]}" stroke-width="7.5" stroke-linecap="round" stroke-dasharray="{dash_on:.1f} {circ:.1f}" transform="rotate(-90 {rcx} {rcy})"/>'
        f'<text x="{rcx}" y="{rcy+5}" text-anchor="middle" class="s" font-size="19" font-weight="750" fill="{t["ink"]}">{hl["score_pct"]}%</text>'
        f'<text x="{rcx}" y="{rcy+17}" text-anchor="middle" class="m" font-size="7.4" fill="{t["ink_3"]}">SCORE</text>{hbars}'
    )
    return svg_doc(w, h, "GitHub Telemetry and Health Dashboard", f"{c['total']} contributions, {r['public_total']} repos, health {hl['score_pct']}%.", body, defs=defs)


def build_snake(theme_name: str, m: dict[str, Any]) -> str:
    """Ultra-light ~4 KB animated Contribution Snake (<pattern> + 14-vertex <mpath>)."""
    t = THEMES[theme_name]
    w, h = 920, 148
    weeks = m["weeks"][-53:]
    cols = len(weeks)
    cell, gap = 12.6, 3.6
    step = cell + gap
    gw = cols * step - gap
    gh = 7 * step - gap
    gx = (w - gw) / 2
    gy = 36.0

    # Minimal 14-vertex serpentine path (2 points per row instead of 371 points!)
    x0 = gx + cell / 2
    x1 = gx + (cols - 1) * step + cell / 2
    pts = []
    for row in range(7):
        py = gy + row * step + cell / 2
        if row % 2 == 0:
            pts.append(f"{x0:.0f} {py:.0f}")
            pts.append(f"{x1:.0f} {py:.0f}")
        else:
            pts.append(f"{x1:.0f} {py:.0f}")
            pts.append(f"{x0:.0f} {py:.0f}")
    path_d = "M " + " L ".join(pts)

    pid = f"s{theme_name[0]}"
    defs = (
        f'<pattern id="sp{theme_name[0]}" x="{gx:.1f}" y="{gy:.1f}" width="{step:.2f}" height="{step:.2f}" patternUnits="userSpaceOnUse">'
        f'<rect width="{cell}" height="{cell}" rx="3" fill="{t["empty_cell"]}"/></pattern>'
        f'<path id="{pid}" d="{path_d}"/>'
    )
    active_rects = []
    active_count = 0
    for wi, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            if d["contributionCount"] > 0:
                active_count += 1
                x = gx + wi * step
                y = gy + d["weekday"] * step
                active_rects.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{cell}" height="{cell}" rx="3" fill="{t["heat"][heat_level(d["contributionCount"])]}"/>')

    dur = 24.0
    ph = 0.36
    segs = "".join(
        f'<circle r="{rad}" fill="{col}" opacity="{op}"><animateMotion dur="{dur}s" begin="-{(ph-lag)*dur:.2f}s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion></circle>'
        for lag, rad, op, col in [
            (0.021, 3.0, 0.24, t["heat"][2]),
            (0.017, 3.6, 0.38, t["heat"][2]),
            (0.013, 4.2, 0.54, t["accent_mid"]),
            (0.009, 4.8, 0.70, t["accent_mid"]),
            (0.005, 5.4, 0.86, t["accent"]),
        ]
    )
    head = (
        f'<g><circle r="9.2" fill="{t["accent"]}" opacity=".18"/><circle r="6.4" fill="{t["accent"]}"/>'
        f'<circle cx="-2" cy="-1.8" r="1" fill="{t["eye"]}"/><circle cx="2" cy="-1.8" r="1" fill="{t["eye"]}"/>'
        f'<animateMotion dur="{dur}s" begin="-{ph*dur:.2f}s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion></g>'
    )
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="24" y="23" class="s" font-size="11" font-weight="600" fill="{t["ink"]}">Contribution snake</text>'
        f'<text x="142" y="23" class="m" font-size="9.4" fill="{t["ink_3"]}">· click to play Commit Snake ↗</text>'
        f'<rect x="786" y="9" width="110" height="19" rx="9.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="841" y="21.8" text-anchor="middle" class="m" font-size="9.2" font-weight="600" fill="{t["accent_ink"]}">{active_count} active tiles</text>'
        f'<rect x="{gx:.1f}" y="{gy:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="url(#sp{theme_name[0]})"/>'
        f'{"".join(active_rects)}{segs}{head}'
    )
    return svg_doc(w, h, "Contribution Snake", f"Animated snake across {active_count} active tiles. Click to play Commit Snake.", body, defs=defs)


def glyph_svg(kind: str, t: dict[str, Any]) -> str:
    if kind == "spark":
        return f'<path d="M418 17l2.5 7 7 2.5-7 2.5-2.5 7-2.5-7-7-2.5 7-2.5z" fill="{t["accent"]}" opacity=".9"/>'
    if kind == "chart":
        return f'<polyline points="392,35 402,30 411,36 420,23 429,27" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="429" cy="27" r="2.6" fill="{t["accent"]}"/>'
    if kind == "shield":
        return f'<path d="M418 17l9 3.6v7.2c0 5.4-4 9-9 10.8-5-1.8-9-5.4-9-10.8v-7.2z" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5" stroke-linejoin="round"/><polyline points="414,28 417,31 422.5,25" fill="none" stroke="{t["accent"]}" stroke-width="1.6" stroke-linecap="round"/>'
    return f'<circle cx="404" cy="22" r="2.8" fill="none" stroke="{t["accent"]}" stroke-width="1.5"/><circle cx="426" cy="22" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5"/><circle cx="415" cy="34" r="2.8" fill="none" stroke="{t["ink_2"]}" stroke-width="1.5"/><path d="M407 22h16M406 24.5l7 7.5M424 24.5l-7 7.5" stroke="{t["ink_3"]}" stroke-width="1.2"/>'


def build_card(theme_name: str, spec: dict[str, Any], repo_meta: dict[str, Any] | None) -> str:
    t = THEMES[theme_name]
    w, h = 452, 144
    pill_fill = t["accent_soft"] if spec.get("accent") else t["pill_bg"]
    pill_stroke = t["accent_border"] if spec.get("accent") else t["pill_border"]
    pill_fg = t["accent_ink"] if spec.get("accent") else t["ink_2"]
    tag = spec["tag"]
    tag_w = len(tag) * 6.0 + 18
    cx = 22.0
    chips = []
    for ch in spec["chips"]:
        cw = len(ch) * 5.8 + 16
        chips.append(f'<rect x="{cx:.1f}" y="106" width="{cw:.1f}" height="21" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/><text x="{cx+cw/2:.1f}" y="119.8" text-anchor="middle" class="m" font-size="9" font-weight="500" fill="{t["ink_2"]}">{esc(ch)}</text>')
        cx += cw + 6

    meta_parts = []
    if repo_meta:
        if repo_meta.get("stars", 0) > 0:
            meta_parts.append(f"★ {repo_meta['stars']}")
        if repo_meta.get("pushed_at"):
            meta_parts.append(fmt_short_date(repo_meta["pushed_at"]))
    meta_parts.append(spec["meta"])

    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="22" y="17" width="{tag_w:.1f}" height="20" rx="10" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width=".9"/>'
        f'<text x="{22+tag_w/2:.1f}" y="30.2" text-anchor="middle" class="s" font-size="9.4" font-weight="600" fill="{pill_fg}">{esc(tag)}</text>'
        f'{glyph_svg(spec.get("glyph", "nodes"), t)}'
        f'<text x="22" y="60" class="s" font-size="16.5" font-weight="700" letter-spacing="-.3" fill="{t["ink"]}">{esc(spec["title"])}</text>'
        f'<text x="22" y="78" class="s" font-size="11.1" fill="{t["ink_2"]}">{esc(spec["line1"])}</text>'
        f'<text x="22" y="93" class="s" font-size="11.1" fill="{t["ink_2"]}">{esc(spec["line2"])}</text>'
        f'{"".join(chips)}'
        f'<text x="{w-22}" y="120" text-anchor="end" class="s" font-size="9.2" font-weight="500" fill="{t["ink_3"]}">{esc(" · ".join(meta_parts))} ↗</text>'
    )
    return svg_doc(w, h, spec["title"], f"{spec['line1']} {spec['line2']}", body)


def build_arcade_banner(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 452, 232
    btn_fg = "#09090b" if theme_name == "dark" else "#ffffff"
    css = (
        "@keyframes f{0%{transform:translateY(-18px);opacity:0}12%,84%{opacity:1}100%{transform:translateY(112px);opacity:0}}"
        "@keyframes p{0%,100%{transform:translateX(0)}35%{transform:translateX(132px)}70%{transform:translateX(48px)}}"
        ".a{animation:f 3.2s linear infinite}.b{animation:f 3.8s linear 1.1s infinite}.c{animation:f 3.5s linear 2s infinite}.p{animation:p 4.8s ease-in-out infinite}"
    )
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="22" y="27" class="s" font-size="11.5" font-weight="650" fill="{t["ink"]}">Pipeline Rush</text>'
        f'<rect x="334" y="13" width="96" height="19" rx="9.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="382" y="26" text-anchor="middle" class="m" font-size="9.2" font-weight="600" fill="{t["accent_ink"]}">60fps · Play</text>'
        f'<clipPath id="ar{theme_name[0]}"><rect x="22" y="42" width="408" height="130" rx="10"/></clipPath>'
        f'<rect x="22" y="42" width="408" height="130" rx="10" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<g clip-path="url(#ar{theme_name[0]})">'
        f'<path d="M124 42v130M226 42v130M328 42v130" stroke="{t["border_soft"]}" stroke-dasharray="3 4"/>'
        f'<g class="a"><rect x="139" y="44" width="66" height="22" rx="6" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.1"/><text x="172" y="58.5" text-anchor="middle" class="m" font-size="9.2" font-weight="700" fill="{t["accent_ink"]}">PARQUET</text></g>'
        f'<g class="b"><rect x="250" y="44" width="54" height="22" rx="6" fill="{t["danger_soft"]}" stroke="{t["danger"]}" stroke-width="1.1"/><text x="277" y="58.5" text-anchor="middle" class="m" font-size="9.2" font-weight="700" fill="{t["danger"]}">NULL</text></g>'
        f'<g class="c"><rect x="348" y="44" width="56" height="22" rx="6" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.1"/><text x="376" y="58.5" text-anchor="middle" class="m" font-size="9.2" font-weight="700" fill="{t["accent_ink"]}">SQL ✓</text></g>'
        f'<g class="p"><rect x="114" y="148" width="76" height="12" rx="6" fill="{t["accent"]}"/><rect x="138" y="142" width="28" height="6" rx="3" fill="{t["ink"]}" opacity=".85"/></g></g>'
        f'<text x="22" y="196" class="s" font-size="11.2" font-weight="600" fill="{t["ink"]}">Catch clean Parquet/SQL · Dodge NULL &amp; DUP</text>'
        f'<text x="22" y="213" class="s" font-size="9.8" fill="{t["ink_3"]}">+ Commit Snake &amp; Tic-Tac-Toe inside Arcade</text>'
        f'<rect x="332" y="187" width="98" height="28" rx="8" fill="{t["accent"]}"/>'
        f'<text x="381" y="205" text-anchor="middle" class="s" font-size="10.8" font-weight="700" fill="{btn_fg}">Play now ↗</text>'
    )
    return svg_doc(w, h, "Pipeline Rush Arcade", "Click to play Pipeline Rush, Commit Snake, or Tic-Tac-Toe.", body, css=css)


def build_journey(theme_name: str) -> str:
    """Visual Bento card replacing plain Education, Experience, Recognition & Stack bullets."""
    t = THEMES[theme_name]
    w, h = 920, 218

    # Column 1: Education Timeline (x=0..308)
    coursework = [("DBMS", 42), ("OS", 32), ("DSA", 38), ("Algorithms", 60), ("CN", 32)]
    cx = 40.0
    cw_chips = []
    for lbl, cw in coursework:
        cw_chips.append(
            f'<rect x="{cx:.0f}" y="118" width="{cw}" height="19" rx="5" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
            f'<text x="{cx+cw/2:.0f}" y="130.5" text-anchor="middle" class="m" font-size="8.2" font-weight="600" fill="{t["ink_2"]}">{lbl}</text>'
        )
        cx += cw + 5

    edu = (
        f'<rect x=".5" y=".5" width="307" height="217" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="22" y="28" class="s" font-size="11" font-weight="650" fill="{t["ink"]}">Education</text>'
        f'<text x="286" y="28" text-anchor="end" class="m" font-size="8.8" fill="{t["ink_3"]}">ACADEMICS</text>'
        f'<line x1="22" y1="38" x2="286" y2="38" stroke="{t["border_soft"]}"/>'
        # Timeline rail
        f'<line x1="27" y1="62" x2="27" y2="160" stroke="{t["border"]}" stroke-width="1.6"/>'
        f'<circle cx="27" cy="62" r="6" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.5"/>'
        f'<circle cx="27" cy="62" r="2.6" fill="{t["accent"]}"/>'
        f'<text x="40" y="61" class="s" font-size="12" font-weight="700" fill="{t["ink"]}">B.E. Computer Science &amp; Eng.</text>'
        f'<text x="40" y="77" class="s" font-size="10.2" fill="{t["ink_2"]}">SRM TRP Engineering College, Trichy</text>'
        f'<rect x="40" y="88" width="90" height="20" rx="6" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="85" y="101.2" text-anchor="middle" class="m" font-size="9.4" font-weight="700" fill="{t["accent_ink"]}">CGPA 8.38/10</text>'
        f'<rect x="136" y="88" width="76" height="20" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="174" y="101.2" text-anchor="middle" class="m" font-size="9.2" fill="{t["ink_2"]}">2023 – 2027</text>'
        f'{"".join(cw_chips)}'
        f'<circle cx="27" cy="164" r="4.5" fill="{t["card_alt"]}" stroke="{t["ink_3"]}" stroke-width="1.5"/>'
        f'<text x="40" y="164" class="s" font-size="11.6" font-weight="700" fill="{t["ink"]}">Higher Secondary (HSC)</text>'
        f'<text x="40" y="180" class="s" font-size="10" fill="{t["ink_2"]}">Maharishi Vidya Mandir HSS, Hosur</text>'
        f'<text x="40" y="196" class="m" font-size="9.4" font-weight="600" fill="{t["ink_3"]}">2023 · <tspan fill="{t["ink"]}">82.3%</tspan></text>'
    )

    # Column 2: Experience & Recognition (x=322..626)
    exp = (
        f'<rect x="322.5" y=".5" width="303" height="217" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="344" y="28" class="s" font-size="11" font-weight="650" fill="{t["ink"]}">Experience &amp; Honors</text>'
        f'<text x="604" y="28" text-anchor="end" class="m" font-size="8.8" fill="{t["ink_3"]}">CAREER</text>'
        f'<line x1="344" y1="38" x2="604" y2="38" stroke="{t["border_soft"]}"/>'
        f'<text x="344" y="59" class="s" font-size="12" font-weight="700" fill="{t["ink"]}">Data Engineer &amp; ML Intern</text>'
        f'<text x="344" y="75" class="s" font-size="10.2" fill="{t["ink_2"]}">1M1B Foundation · Remote · <tspan class="m" fill="{t["accent_ink"]}">Sep–Dec 2025</tspan></text>'
        f'<text x="344" y="92" class="s" font-size="9.7" fill="{t["ink_3"]}">Carbon-credit pipelines, ML + blockchain app</text>'
        f'<text x="344" y="105" class="s" font-size="9.7" fill="{t["ink_3"]}">&amp; SME environmental impact scoring.</text>'
        f'<rect x="344" y="118" width="260" height="25" rx="7" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<circle cx="357" cy="130.5" r="3" fill="{t["accent"]}"/>'
        f'<text x="366" y="134" class="s" font-size="9.8" font-weight="600" fill="{t["ink"]}">Ceronix\'25 <tspan font-weight="400" fill="{t["ink_3"]}">· National 30-Hr Finalist</tspan></text>'
        f'<rect x="344" y="149" width="260" height="25" rx="7" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<circle cx="357" cy="161.5" r="3" fill="{t["accent"]}"/>'
        f'<text x="366" y="165" class="s" font-size="9.8" font-weight="600" fill="{t["ink"]}">Sindhanni AI <tspan font-weight="400" fill="{t["ink_3"]}">· Hackathon Finalist</tspan></text>'
        f'<rect x="344" y="180" width="260" height="25" rx="7" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<circle cx="357" cy="192.5" r="3" fill="{t["accent"]}"/>'
        f'<text x="366" y="196" class="s" font-size="9.8" font-weight="600" fill="{t["accent_ink"]}">1M1B Volunteer <tspan font-weight="400" fill="{t["ink_2"]}">· Selected of 800+</tspan></text>'
    )

    # Column 3: Tech Stack & Practice (x=640..920)
    stack_rows = [
        ("LANGS", "Python · SQL · Java · TS · Scala · C"),
        ("DATA", "DuckDB · Spark · Kafka · Airflow · Hive"),
        ("STORE", "PostgreSQL · MySQL · MongoDB · Parquet"),
        ("ML/OPS", "PyTorch · Scikit · Streamlit · GCP · Docker"),
    ]
    sr_svg = "".join(
        f'<text x="662" y="{60+i*25}" class="m" font-size="8.2" font-weight="700" fill="{t["ink_3"]}">{k}</text>'
        f'<text x="706" y="{60+i*25}" class="s" font-size="9.5" font-weight="500" fill="{t["ink_2"]}">{v}</text>'
        + (f'<line x1="662" y1="{69+i*25}" x2="898" y2="{69+i*25}" stroke="{t["border_soft"]}"/>' if i < 3 else "")
        for i, (k, v) in enumerate(stack_rows)
    )
    stk = (
        f'<rect x="640.5" y=".5" width="279" height="217" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<text x="662" y="28" class="s" font-size="11" font-weight="650" fill="{t["ink"]}">Stack &amp; Practice</text>'
        f'<text x="898" y="28" text-anchor="end" class="m" font-size="8.8" fill="{t["ink_3"]}">SKILLS</text>'
        f'<line x1="662" y1="38" x2="898" y2="38" stroke="{t["border_soft"]}"/>'
        f'{sr_svg}'
        f'<rect x="662" y="152" width="112" height="51" rx="10" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<text x="718" y="177" text-anchor="middle" class="s" font-size="20" font-weight="750" fill="{t["accent_ink"]}">200+</text>'
        f'<text x="718" y="193" text-anchor="middle" class="m" font-size="8.4" fill="{t["ink_3"]}">DSA problems</text>'
        f'<rect x="784" y="152" width="114" height="51" rx="10" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<text x="841" y="177" text-anchor="middle" class="s" font-size="20" font-weight="750" fill="{t["ink"]}">50+</text>'
        f'<text x="841" y="193" text-anchor="middle" class="m" font-size="8.4" fill="{t["ink_3"]}">SQL problems</text>'
    )
    return svg_doc(w, h, "Education, Experience and Stack", "B.E. CSE CGPA 8.38, HSC 82.3%, 1M1B Foundation internship, hackathons, tech stack, 200+ DSA and 50+ SQL.", edu + exp + stk)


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
        md_lines = ["| Repository | Language | Updated |", "|---|---|---|"]
        for r in recent_rows:
            lang = r["language"] or "Docs / SQL"
            desc = (r.get("description") or "").replace("|", "/")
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
        slug = f"{cfg['login']}/{cfg['login']}"
        rows = ["| | | |", "|:---:|:---:|:---:|"]
        for r_idx in range(3):
            cols = []
            for c_idx in range(3):
                idx = r_idx * 3 + c_idx
                val = board[idx]
                if val in ("X", "O"):
                    cols.append(f"**{val}**")
                else:
                    url = f"https://github.com/{slug}/issues/new?title=tictactoe%3Amove%3A{idx}&body=Click+%22Submit+new+issue%22+to+play+cell+{idx+1}!"
                    cols.append(f"[Play {idx+1}]({url})")
            rows.append("| " + " | ".join(cols) + " |")
        reset_url = f"https://github.com/{slug}/issues/new?title=tictactoe%3Areset&body=Click+%22Submit+new+issue%22+to+start+a+new+game!"
        pad = "\n".join(rows) + f"\n\n[New game]({reset_url}) · Last: `@{gs.get('last_player', 'pradeep-0918')}`"
        txt = replace_marker(txt, "GAME_PAD", pad)

    hl_pct = (m.get("health") or {}).get("score_pct", 0)
    footer = (
        f"<sub>Trichy, India · {m['repos']['public_total']} public repos · "
        f"{m['contributions']['total']} contribs (12m) · Health {hl_pct}% · "
        f"Synced {m['updated_date']} · "
        f"<a href=\"https://github.com/{cfg['login']}/{cfg['login']}/actions/workflows/update-dashboard.yml\">Sync now ↗</a></sub>"
    )
    txt = replace_marker(txt, "FOOTER", footer)
    README_FILE.write_text(txt, encoding="utf-8")


def generate_all(m: dict[str, Any], cfg: dict[str, Any], now: dict[str, Any] | None = None) -> list[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    recent_by_name = {r["name"]: r for r in m["repos"].get("recent", [])}
    now_data = now if now is not None else load_now()

    builders: dict[str, Any] = {
        "masthead": lambda th: build_masthead(th, m, cfg),
        "sql-card": lambda th: build_sql_card(th, m, cfg),
        "now": lambda th: build_now(th, m, now_data),
        "dashboard": lambda th: build_dashboard(th, m),
        "snake": lambda th: build_snake(th, m),
        "arcade-banner": build_arcade_banner,
        "journey": build_journey,
    }
    for spec in cfg["featured_repos"]:
        cname = f"card-{spec['slug']}"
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
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--from-graphql", type=Path)
    parser.add_argument("--update-readme", action="store_true")
    parser.add_argument("--skip-if-unchanged", action="store_true")
    args = parser.parse_args()

    cfg = load_config()
    now_data = load_now()
    if args.refresh:
        metrics = fetch_live_metrics(cfg["login"])
        if args.skip_if_unchanged and DATA_FILE.exists():
            old = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            same_data = metrics_fingerprint(old, cfg["login"], now_data) == metrics_fingerprint(metrics, cfg["login"], now_data)
            same_day = old.get("updated_date") == metrics.get("updated_date")
            if same_data and same_day:
                print("No real metric or day changes detected; skipping commit.")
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

    written = generate_all(metrics, cfg, now_data)
    if args.update_readme:
        update_readme_markers(metrics, cfg)
    print(f"Generated {len(written)} ultra-light SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
