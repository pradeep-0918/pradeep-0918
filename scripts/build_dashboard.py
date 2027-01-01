"""v8 'Obsidian Signal' / 'Swiss Porcelain' GitHub Profile Dashboard generator.

Zero third-party dependencies (Python 3.10+ stdlib only).
Performance-engineered for instant GitHub rendering:
  - SVG <pattern> dot-grid backdrops & empty heatmap cells (minimal DOM nodes)
  - 14-vertex <mpath> serpentine Snake (~7 KB, silky 60fps SMIL animation)
  - Layered surface hierarchy, specular top highlights, disciplined multi-hue accents
  - Bespoke micro-visualizations inside every project card + live 7-day Momentum dots
  - Radial progress ring for GATE DA 2027 countdown + spline area chart in masthead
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
        "card": "#111114",
        "card_alt": "#17171c",
        "card_deep": "#0d0d10",
        "border": "#26262e",
        "border_hi": "#34343f",
        "border_soft": "#1f1f27",
        "grid_dot": "#272730",
        "ink": "#fafafa",
        "ink_2": "#a1a1aa",
        "ink_3": "#71717a",
        "accent": "#34d399",
        "accent_ink": "#4ade80",
        "accent_mid": "#10b981",
        "accent_soft": "rgba(52,211,153,0.11)",
        "accent_border": "rgba(52,211,153,0.34)",
        "sky": "#60a5fa",
        "sky_soft": "rgba(96,165,250,0.12)",
        "sky_border": "rgba(96,165,250,0.32)",
        "amber": "#fbbf24",
        "amber_soft": "rgba(251,191,36,0.12)",
        "amber_border": "rgba(251,191,36,0.34)",
        "danger": "#f87171",
        "danger_soft": "rgba(248,113,113,0.14)",
        "glow_a": "#34d399",
        "glow_b": "#60a5fa",
        "glow_op": "0.14",
        "glow_op_b": "0.09",
        "eye": "#09090b",
        "pill_bg": "#1a1a21",
        "pill_border": "#2b2b35",
        "empty_cell": "#1b1b22",
        "heat": ["#1b1b22", "#064e3b", "#059669", "#10b981", "#34d399"],
        "bar_muted": "#25252e",
        "langs": {
            "Jupyter Notebook": "#fb923c",
            "TypeScript": "#60a5fa",
            "JavaScript": "#fbbf24",
            "Python": "#34d399",
            "Java": "#f97316",
            "HTML": "#fb7185",
            "CSS": "#c084fc",
            "Other": "#71717a",
        },
        "top_hi": "rgba(255,255,255,0.11)",
        "top_hi_end": "rgba(255,255,255,0)",
        "btn_fg": "#052e16",
        "dot_r": "#f87171",
        "dot_y": "#fbbf24",
        "dot_g": "#34d399",
    },
    "light": {
        "card": "#ffffff",
        "card_alt": "#f6f6f8",
        "card_deep": "#f1f1f4",
        "border": "#e2e2e8",
        "border_hi": "#d2d2dc",
        "border_soft": "#ededf2",
        "grid_dot": "#dcdce4",
        "ink": "#09090b",
        "ink_2": "#52525b",
        "ink_3": "#71717a",
        "accent": "#059669",
        "accent_ink": "#047857",
        "accent_mid": "#10b981",
        "accent_soft": "rgba(5,150,105,0.08)",
        "accent_border": "rgba(5,150,105,0.28)",
        "sky": "#2563eb",
        "sky_soft": "rgba(37,99,235,0.08)",
        "sky_border": "rgba(37,99,235,0.25)",
        "amber": "#d97706",
        "amber_soft": "rgba(217,119,6,0.09)",
        "amber_border": "rgba(217,119,6,0.28)",
        "danger": "#dc2626",
        "danger_soft": "rgba(220,38,38,0.09)",
        "glow_a": "#10b981",
        "glow_b": "#3b82f6",
        "glow_op": "0.09",
        "glow_op_b": "0.06",
        "eye": "#ffffff",
        "pill_bg": "#f6f6f8",
        "pill_border": "#e2e2e8",
        "empty_cell": "#eaeaf0",
        "heat": ["#eaeaf0", "#a7f3d0", "#34d399", "#059669", "#065f46"],
        "bar_muted": "#d8d8e0",
        "langs": {
            "Jupyter Notebook": "#ea580c",
            "TypeScript": "#2563eb",
            "JavaScript": "#ca8a04",
            "Python": "#059669",
            "Java": "#c2410c",
            "HTML": "#e11d48",
            "CSS": "#7e22ce",
            "Other": "#71717a",
        },
        "top_hi": "rgba(255,255,255,0.95)",
        "top_hi_end": "rgba(255,255,255,0)",
        "btn_fg": "#ffffff",
        "dot_r": "#f87171",
        "dot_y": "#f59e0b",
        "dot_g": "#10b981",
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
            "User-Agent": f"{login}-auto-profile-v8",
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


def specular_line(x1: float, x2: float, y: float, grad_id: str) -> str:
    return f'<line x1="{x1:.0f}" y1="{y:.1f}" x2="{x2:.0f}" y2="{y:.1f}" stroke="url(#{grad_id})" stroke-width="1"/>'


def top_hi_grad(grad_id: str, t: dict[str, Any]) -> str:
    return (
        f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{t["top_hi_end"]}"/>'
        f'<stop offset="28%" stop-color="{t["top_hi"]}"/>'
        f'<stop offset="72%" stop-color="{t["top_hi"]}"/>'
        f'<stop offset="100%" stop-color="{t["top_hi_end"]}"/>'
        f'</linearGradient>'
    )


def smooth_area_path(pts: list[tuple[float, float]], base_y: float) -> tuple[str, str]:
    if not pts:
        return "", ""
    if len(pts) == 1:
        x, y = pts[0]
        return f"M{x:.1f},{y:.1f}", f"M{x:.1f},{base_y:.1f} L{x:.1f},{y:.1f} L{x:.1f},{base_y:.1f} Z"
    line = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        cx = (x0 + x1) / 2
        line.append(f"C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
    ld = " ".join(line)
    ad = f"{ld} L{pts[-1][0]:.1f},{base_y:.1f} L{pts[0][0]:.1f},{base_y:.1f} Z"
    return ld, ad


def pick_latest_repo(metrics: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    ignore = set(cfg.get("ignore_repos", []))
    for r in metrics["repos"].get("recent", []):
        if r["name"] not in ignore and not r.get("archived"):
            return r
    return {
        "name": "gate-da-2027-studio",
        "language": "Python",
        "description": "GATE DA 2027 Studio PWA",
        "pushed_at": metrics["updated_date"],
        "stars": 1,
    }


def build_section_header(theme_name: str, num: str, label: str, meta: str, accent_key: str = "accent") -> str:
    """Crisp Swiss-editorial numbered section divider replacing bulky Markdown h3 headings."""
    t = THEMES[theme_name]
    w, h = 920, 28
    acc = t[accent_key]
    acc_soft = t["accent_soft"] if accent_key == "accent" else (t["sky_soft"] if accent_key == "sky" else t["amber_soft"])
    acc_bdr = t["accent_border"] if accent_key == "accent" else (t["sky_border"] if accent_key == "sky" else t["amber_border"])
    acc_ink = t["accent_ink"] if accent_key == "accent" else acc
    lbl_w = len(label) * 7.4 + 44
    meta_w = len(meta) * 5.7 + 16
    line_x1 = lbl_w + 6
    line_x2 = w - meta_w - 8
    body = (
        f'<rect x="0.5" y="4.5" width="24" height="19" rx="5.5" fill="{acc_soft}" stroke="{acc_bdr}" stroke-width="0.9"/>'
        f'<text x="12.5" y="17.2" text-anchor="middle" class="m" font-size="8.6" font-weight="700" fill="{acc_ink}">{esc(num)}</text>'
        f'<text x="34" y="17.5" class="m" font-size="10.2" font-weight="700" letter-spacing="1.2" fill="{t["ink"]}">{esc(label)}</text>'
        f'<line x1="{line_x1:.0f}" y1="14" x2="{max(line_x1+20, line_x2):.0f}" y2="14" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="{w-2}" y="17.2" text-anchor="end" class="m" font-size="8.8" fill="{t["ink_3"]}">{esc(meta)}</text>'
    )
    return svg_doc(w, h, label, f"Section {num}: {label}", body)


def build_masthead(theme_name: str, m: dict[str, Any], cfg: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    prof = cfg["profile"]
    w, h = 920, 224
    monthly = m["monthly"]
    max_mc = max((x["count"] for x in monthly), default=1) or 1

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
        f'<rect x="854" y="16" width="42" height="17" rx="8.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="875" y="27.5" text-anchor="middle" class="m" font-size="8" font-weight="700" fill="{t["accent_ink"]}">NEW</text>'
        if is_new else
        f'<circle cx="890" cy="24.5" r="3" fill="{t["accent"]}" class="d"/>'
    )

    # Smooth area spline chart (right panel)
    sx0, sw_tot, top_y, base_y = 638.0, 258.0, 102.0, 152.0
    pts = []
    n_m = max(len(monthly) - 1, 1)
    for i, x in enumerate(monthly):
        px = sx0 + (i / n_m) * sw_tot
        py = base_y - (x["count"] / max_mc) * (base_y - top_y)
        pts.append((px, py))
    line_d, area_d = smooth_area_path(pts, base_y)
    last_px, last_py = pts[-1] if pts else (sx0 + sw_tot, base_y)
    peak_idx = max(range(len(monthly)), key=lambda i: monthly[i]["count"]) if monthly else 0
    pk_px, pk_py = pts[peak_idx] if pts else (sx0, base_y)
    peak_lbl = f"{fmt_month(monthly[peak_idx]['ym'])} · {monthly[peak_idx]['count']}" if monthly else ""

    k = theme_name[0]
    defs = (
        f'{top_hi_grad(f"mh{k}", t)}'
        f'<clipPath id="mc{k}"><rect x="0.5" y="0.5" width="601" height="223" rx="16"/></clipPath>'
        f'<clipPath id="rc{k}"><rect x="616.5" y="0.5" width="303" height="223" rx="16"/></clipPath>'
        f'<radialGradient id="ga{k}" cx="0.82" cy="0.16" r="0.65">'
        f'<stop offset="0%" stop-color="{t["glow_a"]}" stop-opacity="{t["glow_op"]}"/>'
        f'<stop offset="100%" stop-color="{t["glow_a"]}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="gb{k}" cx="0.12" cy="0.95" r="0.55">'
        f'<stop offset="0%" stop-color="{t["glow_b"]}" stop-opacity="{t["glow_op_b"]}"/>'
        f'<stop offset="100%" stop-color="{t["glow_b"]}" stop-opacity="0"/></radialGradient>'
        f'<pattern id="dt{k}" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<circle cx="1.5" cy="1.5" r="0.85" fill="{t["grid_dot"]}"/></pattern>'
        f'<radialGradient id="dm{k}" cx="0.78" cy="0.28" r="0.62">'
        f'<stop offset="0%" stop-color="#fff" stop-opacity="0.9"/>'
        f'<stop offset="100%" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        f'<mask id="mk{k}"><rect x="0" y="0" width="602" height="224" fill="url(#dm{k})"/></mask>'
        f'<linearGradient id="sa{k}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{t["accent"]}" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="{t["accent"]}" stop-opacity="0.01"/></linearGradient>'
        f'<linearGradient id="pl{k}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{t["accent_soft"]}"/>'
        f'<stop offset="100%" stop-color="{t["sky_soft"]}"/></linearGradient>'
    )
    css = "@keyframes b{0%,100%{opacity:1}50%{opacity:.35}}.d{animation:b 2.6s ease-in-out infinite}"
    r_cnt = m["repos"]
    body = (
        # Left flagship hero card
        f'<rect x=".5" y=".5" width="601" height="223" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<g clip-path="url(#mc{k})">'
        f'<rect x="0" y="0" width="602" height="224" fill="url(#ga{k})"/>'
        f'<rect x="0" y="0" width="602" height="224" fill="url(#gb{k})"/>'
        f'<rect x="0" y="0" width="602" height="224" fill="url(#dt{k})" mask="url(#mk{k})"/>'
        # Chrome top bar
        f'<rect x="0" y="0" width="602" height="36" fill="{t["card_deep"]}" opacity="0.62"/>'
        f'<line x1="0" y1="36.5" x2="602" y2="36.5" stroke="{t["border_soft"]}"/>'
        f'<circle cx="22" cy="18.5" r="3.4" fill="{t["dot_r"]}" opacity="0.8"/>'
        f'<circle cx="34" cy="18.5" r="3.4" fill="{t["dot_y"]}" opacity="0.8"/>'
        f'<circle cx="46" cy="18.5" r="3.4" fill="{t["dot_g"]}" opacity="0.8"/>'
        f'<text x="64" y="21.8" class="m" font-size="9.4" fill="{t["ink_3"]}">pradeep-0918 / <tspan fill="{t["ink_2"]}" font-weight="600">README.md</tspan></text>'
        f'<rect x="438" y="9.5" width="142" height="18" rx="9" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="0.9"/>'
        f'<circle cx="450" cy="18.5" r="2.8" fill="{t["accent"]}" class="d"/>'
        f'<text x="459" y="21.8" class="m" font-size="8.2" font-weight="700" fill="{t["accent_ink"]}">{esc(prof["status"].upper())}</text>'
        f'</g>'
        f'{specular_line(24, 578, 1.0, f"mh{k}")}'
        # Monogram + Hero Title
        f'<rect x="28" y="56" width="38" height="38" rx="11" fill="url(#pl{k})" stroke="{t["accent_border"]}" stroke-width="1"/>'
        f'<text x="47" y="80" text-anchor="middle" class="m" font-size="14" font-weight="700" fill="{t["ink"]}">PL</text>'
        f'<circle cx="62" cy="60" r="3.8" fill="{t["accent"]}" stroke="{t["card"]}" stroke-width="1.5"/>'
        f'<text x="78" y="71" class="m" font-size="9.4" font-weight="600" letter-spacing="1" fill="{t["accent_ink"]}">DATA ENGINEER &amp; APPLIED ML</text>'
        f'<text x="78" y="87" class="m" font-size="9" fill="{t["ink_3"]}">github.com/pradeep-0918 · synced {esc(m["updated_date"])}</text>'
        f'<text x="28" y="136" class="s" font-size="42" font-weight="800" letter-spacing="-1.6" fill="{t["ink"]}">{esc(prof["name"])}</text>'
        f'<text x="28" y="162" class="s" font-size="15.2" fill="{t["ink_2"]}">{esc(prof["subtitle"])}</text>'
        # Credential pill row
        f'<rect x="28" y="180" width="172" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="114" y="196.5" text-anchor="middle" class="s" font-size="10.2" font-weight="500" fill="{t["ink_2"]}">{esc(prof["college"])}</text>'
        f'<rect x="208" y="180" width="96" height="26" rx="8" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}"/>'
        f'<text x="256" y="196.5" text-anchor="middle" class="m" font-size="10.2" font-weight="700" fill="{t["accent_ink"]}">{esc(prof["cgpa"])}</text>'
        f'<rect x="312" y="180" width="124" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="374" y="196.5" text-anchor="middle" class="s" font-size="10.2" font-weight="500" fill="{t["ink_2"]}">{esc(prof["internship"])}</text>'
        f'<rect x="444" y="180" width="96" height="26" rx="8" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="492" y="196.5" text-anchor="middle" class="s" font-size="10.2" font-weight="500" fill="{t["ink_2"]}">{esc(prof["location"])}</text>'
        # Right card: Ship Velocity + Latest Push
        f'<rect x="616.5" y=".5" width="303" height="223" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<g clip-path="url(#rc{k})">'
        f'<rect x="616" y="0" width="304" height="224" fill="url(#ga{k})" opacity="0.6"/>'
        f'</g>'
        f'{specular_line(640, 896, 1.0, f"mh{k}")}'
        f'<text x="638" y="28" class="m" font-size="9.2" font-weight="700" letter-spacing="0.6" fill="{t["ink_3"]}">LATEST PUSH</text>{new_badge}'
        f'<line x1="638" y1="36.5" x2="896" y2="36.5" stroke="{t["border_soft"]}"/>'
        f'<text x="638" y="63" class="m" font-size="17" font-weight="700" letter-spacing="-.5" fill="{t["ink"]}">{esc(l_name)}</text>'
        f'<circle cx="642.5" cy="79" r="3.5" fill="{l_col}"/>'
        f'<text x="652" y="82.5" class="s" font-size="10.8" fill="{t["ink_2"]}">{esc(l_lang)} · {esc(fmt_short_date(latest.get("pushed_at", "")))}</text>'
        f'<text x="896" y="82.5" text-anchor="end" class="m" font-size="8.6" fill="{t["ink_3"]}">peak {esc(peak_lbl)}</text>'
        # Smooth area spline
        f'<line x1="{sx0}" y1="{base_y}" x2="{sx0+sw_tot}" y2="{base_y}" stroke="{t["border_soft"]}" stroke-width="1"/>'
        f'<path d="{area_d}" fill="url(#sa{k})"/>'
        f'<path d="{line_d}" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{pk_px:.1f}" cy="{pk_py:.1f}" r="3.2" fill="{t["amber"]}" stroke="{t["card"]}" stroke-width="1.4"/>'
        f'<circle cx="{last_px:.1f}" cy="{last_py:.1f}" r="5.5" fill="{t["accent"]}" opacity="0.24"/>'
        f'<circle cx="{last_px:.1f}" cy="{last_py:.1f}" r="2.8" fill="{t["accent"]}" stroke="{t["card"]}" stroke-width="1.2"/>'
        # Footer stats
        f'<line x1="638" y1="164" x2="896" y2="164" stroke="{t["border_soft"]}"/>'
        f'<text x="638" y="184" class="m" font-size="10" font-weight="700" fill="{t["accent_ink"]}">{esc(l_footer)}</text>'
        f'<text x="896" y="184" text-anchor="end" class="m" font-size="9" fill="{t["sky"]}">+{r_cnt["created_this_year"]}/yr</text>'
        f'<text x="638" y="201" class="s" font-size="9.6" fill="{t["ink_3"]}">{esc(l_desc)}</text>'
    )
    return svg_doc(w, h, prof["name"], "Obsidian Signal / Swiss Porcelain hero with live ship velocity spline.", body, defs=defs, css=css)


def build_sql_card(theme_name: str, m: dict[str, Any], cfg: dict[str, Any]) -> str:
    """IDE-grade DuckDB SQL console with line numbers, column types & tabular dividers."""
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 920, 146
    c = m["contributions"]
    r = m["repos"]
    wd_vals = c.get("weekday_mon_sun") or [0] * 7
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    peak_i = wd_vals.index(max(wd_vals)) if sum(wd_vals) else 0
    latest = pick_latest_repo(m, cfg)
    top_str = latest["name"][:18] + ("…" if len(latest["name"]) > 18 else "")
    if latest.get("stars", 0):
        top_str += f" ★{latest['stars']}"
    followers = (m.get("account") or {}).get("followers", 0)
    at_peak = c["current_streak"] >= c["longest_streak"] and c["current_streak"] > 0

    cols = [
        (16, 152, "ROLE", "VARCHAR", "Data Eng · ML", t["ink"]),
        (152, 286, "REPOS", "INT", f"{r['public_total']} ({r['original_public']} orig)", t["ink"]),
        (286, 442, "CONTRIBS_12M", "INT", f"{c['total']} (+{c['private']} priv)", t["accent_ink"]),
        (442, 594, "STREAK", "DAYS", f"{c['current_streak']}d · best {c['longest_streak']}d", t["amber"] if at_peak else t["ink"]),
        (594, 738, "FOLLOWERS", "INT", f"{followers} · {wd_names[peak_i]} peak", t["sky"]),
        (738, 904, "LATEST_REPO", "TEXT", top_str, t["accent_ink"]),
    ]
    tbl_cells = []
    for i, (x0, x1, lbl, ctype, val, col) in enumerate(cols):
        if i > 0:
            tbl_cells.append(f'<line x1="{x0}" y1="78" x2="{x0}" y2="132" stroke="{t["border_soft"]}"/>')
        tbl_cells.append(
            f'<text x="{x0+12}" y="94" class="m" font-size="8.2" font-weight="700" fill="{t["ink_2"]}">{lbl}</text>'
            f'<text x="{x1-10}" y="94" text-anchor="end" class="m" font-size="7" fill="{t["ink_3"]}">{ctype}</text>'
            f'<text x="{x0+12}" y="119" class="m" font-size="10.2" font-weight="700" fill="{col}">{esc(val)}</text>'
        )

    defs = top_hi_grad(f"sq{k}", t)
    css = "@keyframes k{0%,49%{opacity:1}50%,100%{opacity:0}}.k{animation:k 1.1s step-end infinite}"
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(24, w-24, 1.0, f"sq{k}")}'
        # Header tab bar
        f'<path d="M1,15 Q1,1 15,1 L905,1 Q919,1 919,15 L919,32 L1,32 Z" fill="{t["card_deep"]}" opacity="0.72"/>'
        f'<line x1="1" y1="32.5" x2="919" y2="32.5" stroke="{t["border_soft"]}"/>'
        f'<circle cx="22" cy="16.5" r="3" fill="{t["sky"]}"/>'
        f'<text x="33" y="19.8" class="m" font-size="9.4" font-weight="700" fill="{t["ink"]}">duckdb · profile.sql</text>'
        f'<rect x="172" y="8.5" width="60" height="16" rx="4.5" fill="{t["sky_soft"]}" stroke="{t["sky_border"]}" stroke-width="0.8"/>'
        f'<text x="202" y="19.3" text-anchor="middle" class="m" font-size="7.6" font-weight="700" fill="{t["sky"]}">LIVE SQL</text>'
        f'<text x="898" y="19.8" text-anchor="end" class="m" font-size="8.8" fill="{t["ink_3"]}">1 row · {esc(m["updated_date"])} · live</text>'
        # Code block with line numbers
        f'<rect x="16" y="40" width="28" height="32" rx="6" fill="{t["card_deep"]}"/>'
        f'<text x="30" y="53" text-anchor="middle" class="m" font-size="8.8" fill="{t["ink_3"]}">01</text>'
        f'<text x="30" y="67" text-anchor="middle" class="m" font-size="8.8" fill="{t["ink_3"]}">02</text>'
        f'<text x="54" y="53" class="m" font-size="10.2" fill="{t["ink_2"]}"><tspan fill="{t["sky"]}" font-weight="700">SELECT</tspan> role, repos, contribs_12m, streak, followers, latest_repo</text>'
        f'<text x="54" y="67" class="m" font-size="10.2" fill="{t["ink_2"]}"><tspan fill="{t["sky"]}" font-weight="700">FROM</tspan> github.pradeep_0918 <tspan fill="{t["sky"]}" font-weight="700">WHERE</tspan> status = <tspan fill="{t["amber"]}">\'open_2027\'</tspan>;<tspan class="k" fill="{t["accent"]}"> ▌</tspan></text>'
        # Tabular result grid
        f'<rect x="16" y="78" width="888" height="54" rx="9" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<line x1="16" y1="101" x2="904" y2="101" stroke="{t["border_soft"]}"/>'
        f'{"".join(tbl_cells)}'
    )
    return svg_doc(w, h, "Live DuckDB Profile Query", f"{r['public_total']} repos, {c['total']} contributions, {followers} followers, latest {latest['name']}.", body, defs=defs, css=css)


def build_now(theme_name: str, m: dict[str, Any], now: dict[str, Any]) -> str:
    """3-tile live Bento: Now status + GATE DA 2027 radial countdown ring + 7-day Momentum strip."""
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 920, 134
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

    pct_int = round(pct * 100)
    if days_left > 0:
        cd_num, cd_sub = str(days_left), "days left"
        cd_foot = f"Feb 7, 2027 · {pct_int}% elapsed"
    elif days_left == 0:
        cd_num, cd_sub = "DAY", "Exam day!"
        cd_foot = "All the best · 2027"
    else:
        cd_num, cd_sub = "2027", "Class of '27"
        cd_foot = "GATE DA 2027 complete"

    # Radial countdown ring math
    rcx, rcy, rad = 576.0, 74.0, 30.0
    circ = 2 * math.pi * rad
    dash_on = circ * pct

    # Last 7 days dot matrix for Momentum
    all_days = [d for wk in m.get("weeks", []) for d in wk.get("contributionDays", [])][-7:]
    while len(all_days) < 7:
        all_days.insert(0, {"contributionCount": 0, "date": "", "weekday": 0})
    day_abbr = ["S", "M", "T", "W", "T", "F", "S"]
    m_dots = []
    for i, d in enumerate(all_days):
        dx = 762 + i * 20
        cnt = d.get("contributionCount", 0)
        lvl = heat_level(cnt)
        fill = t["heat"][lvl]
        bdr = t["accent_border"] if lvl >= 3 else t["border_soft"]
        wd = day_abbr[d.get("weekday", 0) % 7]
        m_dots.append(
            f'<rect x="{dx}" y="78" width="16" height="14" rx="4" fill="{fill}" stroke="{bdr}" stroke-width="0.8"/>'
            f'<text x="{dx+8}" y="88" text-anchor="middle" class="m" font-size="6.8" font-weight="700" fill="{t["eye"] if lvl >= 3 else t["ink_3"]}">{wd}</text>'
        )

    at_peak = c["current_streak"] >= c["longest_streak"] and c["current_streak"] > 0
    bld = (now.get("building", "")[:63] + "…") if len(now.get("building", "")) > 64 else now.get("building", "")
    std = (now.get("studying", "")[:63] + "…") if len(now.get("studying", "")) > 64 else now.get("studying", "")
    opn = (now.get("open_for", "")[:63] + "…") if len(now.get("open_for", "")) > 64 else now.get("open_for", "")

    defs = (
        f'{top_hi_grad(f"nw{k}", t)}'
        f'<linearGradient id="rg{k}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{t["amber"]}"/>'
        f'<stop offset="100%" stop-color="{t["accent"]}"/></linearGradient>'
    )
    css = "@keyframes np{0%,100%{opacity:1}50%{opacity:.35}}.np{animation:np 2.6s ease-in-out infinite}"
    streak_badge_lbl = "★ NEW BEST" if at_peak else f"BEST {c['longest_streak']}d"
    body = (
        # Left card: Now (0..514)
        f'<rect x=".5" y=".5" width="513" height="133" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(22, 492, 1.0, f"nw{k}")}'
        f'<text x="22" y="25" class="s" font-size="11" font-weight="700" fill="{t["ink"]}">Now</text>'
        f'<text x="53" y="25" class="m" font-size="8.8" fill="{t["ink_3"]}">· data/now.json</text>'
        f'<circle cx="490" cy="21" r="3" fill="{t["accent"]}" class="np"/>'
        f'<line x1="22" y1="35" x2="492" y2="35" stroke="{t["border_soft"]}"/>'
        # Row 1: Building
        f'<circle cx="27" cy="56" r="3.2" fill="{t["accent"]}"/>'
        f'<text x="38" y="59" class="m" font-size="8.2" font-weight="700" fill="{t["ink_3"]}">BUILDING</text>'
        f'<text x="106" y="59" class="s" font-size="10.6" font-weight="600" fill="{t["ink"]}">{esc(bld)}</text>'
        f'<line x1="22" y1="70" x2="492" y2="70" stroke="{t["border_soft"]}"/>'
        # Row 2: Studying
        f'<circle cx="27" cy="84" r="3.2" fill="{t["sky"]}"/>'
        f'<text x="38" y="87" class="m" font-size="8.2" font-weight="700" fill="{t["ink_3"]}">STUDYING</text>'
        f'<text x="106" y="87" class="s" font-size="10.6" font-weight="500" fill="{t["ink_2"]}">{esc(std)}</text>'
        f'<line x1="22" y1="98" x2="492" y2="98" stroke="{t["border_soft"]}"/>'
        # Row 3: Open for
        f'<circle cx="27" cy="112" r="3.2" fill="{t["amber"]}"/>'
        f'<text x="38" y="115" class="m" font-size="8.2" font-weight="700" fill="{t["ink_3"]}">OPEN FOR</text>'
        f'<text x="106" y="115" class="s" font-size="10.6" font-weight="650" fill="{t["accent_ink"]}">{esc(opn)}</text>'
        # Center card: GATE DA 2027 Countdown Ring (528..728)
        f'<rect x="528.5" y=".5" width="199" height="133" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(548, 708, 1.0, f"nw{k}")}'
        f'<text x="546" y="25" class="s" font-size="11" font-weight="700" fill="{t["ink"]}">{esc(now.get("goal_label","GATE DA 2027"))}</text>'
        f'<line x1="546" y1="35" x2="709" y2="35" stroke="{t["border_soft"]}"/>'
        f'<circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="{t["bar_muted"]}" stroke-width="6.5"/>'
        f'<circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="url(#rg{k})" stroke-width="6.5" stroke-linecap="round" stroke-dasharray="{dash_on:.1f} {circ:.1f}" transform="rotate(-90 {rcx} {rcy})"/>'
        f'<text x="{rcx}" y="{rcy+4}" text-anchor="middle" class="m" font-size="17" font-weight="700" fill="{t["ink"]}">{esc(cd_num)}</text>'
        f'<text x="{rcx}" y="{rcy+15}" text-anchor="middle" class="m" font-size="6.8" fill="{t["ink_3"]}">DAYS</text>'
        f'<text x="618" y="64" class="s" font-size="11.5" font-weight="700" fill="{t["ink"]}">{esc(cd_num)} {esc(cd_sub)}</text>'
        f'<text x="618" y="80" class="s" font-size="9" fill="{t["ink_3"]}">Countdown live</text>'
        f'<rect x="618" y="87" width="54" height="16" rx="5" fill="{t["amber_soft"]}" stroke="{t["amber_border"]}" stroke-width="0.8"/>'
        f'<text x="645" y="98" text-anchor="middle" class="m" font-size="8" font-weight="700" fill="{t["amber"]}">{pct_int}% prep</text>'
        f'<text x="546" y="121" class="m" font-size="8.6" fill="{t["ink_3"]}">{esc(cd_foot)}</text>'
        # Right card: Momentum (742..920)
        f'<rect x="742.5" y=".5" width="177" height="133" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(762, 898, 1.0, f"nw{k}")}'
        f'<text x="762" y="25" class="s" font-size="11" font-weight="700" fill="{t["ink"]}">Momentum</text>'
        f'<line x1="762" y1="35" x2="899" y2="35" stroke="{t["border_soft"]}"/>'
        f'<text x="762" y="67" class="m" font-size="28" font-weight="700" letter-spacing="-1" fill="{t["amber"] if at_peak else t["ink"]}">{c["current_streak"]}d</text>'
        f'<rect x="816" y="48" width="82" height="18" rx="9" fill="{t["amber_soft"] if at_peak else t["pill_bg"]}" stroke="{t["amber_border"] if at_peak else t["pill_border"]}" stroke-width="0.8"/>'
        f'<text x="857" y="60" text-anchor="middle" class="m" font-size="7.8" font-weight="700" fill="{t["amber"] if at_peak else t["ink_2"]}">{esc(streak_badge_lbl)}</text>'
        f'{"".join(m_dots)}'
        f'<line x1="762" y1="103" x2="899" y2="103" stroke="{t["border_soft"]}"/>'
        f'<text x="762" y="121" class="m" font-size="8.8" fill="{t["ink_2"]}"><tspan fill="{t["sky"]}" font-weight="700">{followers}</tspan> followers · <tspan fill="{t["accent_ink"]}" font-weight="700">+{r["created_this_year"]}</tspan>/yr</text>'
    )
    return svg_doc(w, h, "Live Now Status and GATE DA 2027 Countdown", f"Building {bld}. {cd_num} {cd_sub}. Current streak {c['current_streak']}d, {followers} followers.", body, defs=defs, css=css)


def build_dashboard(theme_name: str, m: dict[str, Any]) -> str:
    """Merged Telemetry + Peak-halo Activity Matrix + Weekly Rhythm (with avg line) + Gradient Health Ring."""
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 920, 310
    c, r = m["contributions"], m["repos"]
    weeks, langs = m["weeks"][-53:], m["languages"]
    num_w = len(weeks)

    cell, gap = 6.2, 1.85
    step = cell + gap
    bx, bw, gx, gy = 220, 464, 240.0, 52.0
    gw = num_w * step - gap
    gh = 7 * step - gap

    defs = (
        f'{top_hi_grad(f"db{k}", t)}'
        f'<pattern id="g{k}" x="{gx:.1f}" y="{gy:.1f}" width="{step:.2f}" height="{step:.2f}" patternUnits="userSpaceOnUse">'
        f'<rect width="{cell}" height="{cell}" rx="1.6" fill="{t["empty_cell"]}"/></pattern>'
        f'<clipPath id="l{k}"><rect x="720" y="96" width="178" height="7" rx="3.5"/></clipPath>'
        f'<clipPath id="cb{k}"><rect x="24" y="98" width="158" height="6" rx="3"/></clipPath>'
        f'<linearGradient id="hg{k}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{t["accent"]}"/>'
        f'<stop offset="100%" stop-color="{t["sky"]}"/></linearGradient>'
        f'<linearGradient id="wb{k}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{t["accent"]}"/>'
        f'<stop offset="100%" stop-color="{t["accent_mid"]}"/></linearGradient>'
    )
    active_rects = []
    peak_halo = ""
    last_mx = -99.0
    month_lbls = []
    for wi, wk in enumerate(weeks):
        if wk["contributionDays"] and any(d["date"][8:10] == "01" for d in wk["contributionDays"]):
            target = next(d["date"] for d in wk["contributionDays"] if d["date"][8:10] == "01")
            mx = gx + wi * step
            if mx - last_mx > 34 and mx < bx + bw - 30:
                month_lbls.append(f'<text x="{mx:.0f}" y="{gy-8:.0f}" class="s" font-size="8.6" fill="{t["ink_3"]}">{fmt_month(target[:7])}</text>')
                last_mx = mx
        for d in wk["contributionDays"]:
            if d["contributionCount"] > 0:
                x = gx + wi * step
                y = gy + d["weekday"] * step
                is_pk = d["date"] == c.get("peak_date") and c.get("peak_count", 0) > 0
                active_rects.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="1.6" fill="{t["amber"] if is_pk else t["heat"][heat_level(d["contributionCount"])]}"/>')
                if is_pk:
                    peak_halo = f'<rect x="{x-2:.1f}" y="{y-2:.1f}" width="{cell+4:.1f}" height="{cell+4:.1f}" rx="3" fill="none" stroke="{t["amber"]}" stroke-width="1.2" opacity="0.85"/>'

    # Contribution breakdown bar (public commits / private / issues+PRs)
    tot_c = max(c["total"], 1)
    cw_pub = (c["commits"] / tot_c) * 158.0
    cw_priv = (c["private"] / tot_c) * 158.0
    cw_other = max(0.0, 158.0 - cw_pub - cw_priv)
    c_bar = (
        f'<rect x="24" y="98" width="158" height="6" rx="3" fill="{t["bar_muted"]}"/>'
        f'<g clip-path="url(#cb{k})">'
        f'<rect x="24" y="98" width="{cw_pub:.1f}" height="6" fill="{t["accent"]}"/>'
        f'<rect x="{24+cw_pub:.1f}" y="98" width="{cw_priv:.1f}" height="6" fill="{t["sky"]}"/>'
        f'<rect x="{24+cw_pub+cw_priv:.1f}" y="98" width="{cw_other:.1f}" height="6" fill="{t["amber"]}"/></g>'
    )
    leg_end = bx + bw - 20
    leg = f'<text x="{leg_end-82}" y="141.5" text-anchor="end" class="s" font-size="8.4" fill="{t["ink_3"]}">Less</text>'
    leg += "".join(f'<rect x="{leg_end-76+i*9.4}" y="135" width="7" height="7" rx="1.5" fill="{col}"/>' for i, col in enumerate(t["heat"]))
    leg += f'<text x="{leg_end}" y="141.5" text-anchor="end" class="s" font-size="8.4" fill="{t["ink_3"]}">More</text>'

    # Languages bar
    bar_x, bar_y, bar_w = 720.0, 96.0, 178.0
    cur_x = bar_x
    segs = []
    for i, lg in enumerate(langs):
        sw = max((lg["pct"] / 100.0) * bar_w, 3.0 if lg["pct"] > 0 else 0)
        if i == len(langs) - 1:
            sw = max(bar_x + bar_w - cur_x, 0)
        segs.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{sw:.1f}" height="7" fill="{t["langs"].get(lg["name"], t["ink_3"])}"/>')
        cur_x += sw
    lg_rows = "".join(
        f'<circle cx="{723+(i%2)*94}" cy="{121+(i//2)*18}" r="3" fill="{t["langs"].get(lg["name"], t["ink_3"])}"/>'
        f'<text x="{731+(i%2)*94}" y="{124+(i//2)*18}" class="s" font-size="9.5" font-weight="500" fill="{t["ink_2"]}">{"Jupyter" if lg["name"]=="Jupyter Notebook" else ("TS" if lg["name"]=="TypeScript" else ("JS" if lg["name"]=="JavaScript" else lg["name"]))}</text>'
        f'<text x="{802+(i%2)*94}" y="{124+(i//2)*18}" text-anchor="end" class="m" font-size="9" fill="{t["ink_3"]}">{lg["pct"]:.0f}%</text>'
        for i, lg in enumerate(langs[:4])
    )

    # Bottom row (y=174..309): Weekly rhythm with dashed avg line + Gradient Health ring
    wd_vals = c.get("weekday_mon_sun") or [0] * 7
    wd_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    max_wd = max(wd_vals) or 1
    avg_wd = sum(wd_vals) / 7.0
    peak_i = wd_vals.index(max_wd)
    peak_pct = round(max_wd / (sum(wd_vals) or 1) * 100)
    avg_y = 276 - (avg_wd / max_wd) * 48.0
    wd_svg = []
    for i, (lbl, val) in enumerate(zip(wd_labels, wd_vals)):
        bh = max(4.0, (val / max_wd) * 48.0) if val else 2.0
        x = 28 + i * 56.5 + 10.2
        y = 276 - bh
        is_p = i == peak_i
        bar_fill = f"url(#wb{k})" if is_p else t["bar_muted"]
        wd_svg.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="36" height="{bh:.1f}" rx="5" fill="{bar_fill}"/>'
            f'<text x="{x+18:.1f}" y="{y-4:.1f}" text-anchor="middle" class="m" font-size="8.6" font-weight="700" fill="{t["accent_ink"] if is_p else t["ink_3"]}">{val}</text>'
            f'<text x="{x+18:.1f}" y="291" text-anchor="middle" class="s" font-size="9.4" font-weight="{"700" if is_p else "500"}" fill="{t["ink"] if is_p else t["ink_3"]}">{lbl}</text>'
        )

    hl = m.get("health") or {"total": 39, "with_readme": 36, "with_desc": 30, "with_topics": 26, "with_license": 26, "score_pct": 76}
    tot_h = max(hl["total"], 1)
    rad, rcx, rcy = 36.0, 534.0, 250.0
    circ = 2 * math.pi * rad
    dash_on = circ * (hl["score_pct"] / 100.0)
    hbars = "".join(
        f'<text x="604" y="{223+i*20}" class="s" font-size="10" font-weight="500" fill="{t["ink_2"]}">{lbl}</text>'
        f'<rect x="686" y="{216+i*20}" width="146" height="6" rx="3" fill="{t["bar_muted"]}"/>'
        f'<rect x="686" y="{216+i*20}" width="{146*cnt/tot_h:.1f}" height="6" rx="3" fill="{t["accent"] if cnt/tot_h >= 0.85 else t["sky"] if cnt/tot_h >= 0.72 else t["amber"]}"/>'
        f'<text x="896" y="{223+i*20}" text-anchor="end" class="m" font-size="9.1" fill="{t["ink_3"]}">{cnt}/{tot_h}</text>'
        for i, (lbl, cnt) in enumerate([("README", hl["with_readme"]), ("Description", hl["with_desc"]), ("Topics", hl["with_topics"]), ("MIT License", hl["with_license"])])
    )
    forks_orig = max(r["public_total"] - r["original_public"], 0)
    body = (
        # Contributions card
        f'<rect x=".5" y=".5" width="205" height="159" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(22, 184, 1.0, f"db{k}")}'
        f'<text x="24" y="28" class="m" font-size="9.2" font-weight="700" letter-spacing="0.4" fill="{t["ink_3"]}">CONTRIBUTIONS · 12M</text>'
        f'<text x="24" y="75" class="s" font-size="40" font-weight="800" letter-spacing="-1.6" fill="{t["ink"]}">{c["total"]}</text>'
        f'<text x="24" y="90" class="m" font-size="8.2" fill="{t["ink_3"]}"><tspan fill="{t["accent_ink"]}">■</tspan> {c["commits"]} pub · <tspan fill="{t["sky"]}">■</tspan> {c["private"]} priv</text>'
        f'{c_bar}'
        f'<line x1="24" y1="120" x2="182" y2="120" stroke="{t["border_soft"]}"/>'
        f'<text x="24" y="140" class="m" font-size="9" fill="{t["ink_2"]}"><tspan fill="{t["ink"]}" font-weight="700">{c["active_days"]}</tspan> active · best {c["longest_streak"]}d</text>'
        # Activity matrix card
        f'<rect x="220.5" y=".5" width="463" height="159" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(242, 662, 1.0, f"db{k}")}'
        f'<text x="240" y="28" class="m" font-size="9.2" font-weight="700" letter-spacing="0.4" fill="{t["ink_3"]}">ACTIVITY MATRIX</text>'
        f'<rect x="556" y="16" width="108" height="17" rx="8.5" fill="{t["amber_soft"]}" stroke="{t["amber_border"]}" stroke-width="0.8"/>'
        f'<text x="610" y="27.3" text-anchor="middle" class="m" font-size="8.2" font-weight="700" fill="{t["amber"]}">Peak {c["peak_count"]} · {fmt_short_date(c["peak_date"])}</text>'
        f'{"".join(month_lbls)}'
        f'<rect x="{gx:.1f}" y="{gy:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="url(#g{k})"/>'
        f'{"".join(active_rects)}{peak_halo}'
        f'<text x="240" y="141.5" class="s" font-size="8.6" fill="{t["ink_3"]}">{fmt_month_year(m["date_range"]["start"])} – {fmt_month_year(m["date_range"]["end"])}</text>{leg}'
        # Public repos card
        f'<rect x="698.5" y=".5" width="221" height="159" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(720, 898, 1.0, f"db{k}")}'
        f'<text x="720" y="28" class="m" font-size="9.2" font-weight="700" letter-spacing="0.4" fill="{t["ink_3"]}">PUBLIC REPOS</text>'
        f'<text x="720" y="75" class="s" font-size="38" font-weight="800" letter-spacing="-1.4" fill="{t["ink"]}">{r["public_total"]}</text>'
        f'<text x="780" y="64" class="s" font-size="10.2" font-weight="600" fill="{t["ink_2"]}">{r["original_public"]} original</text>'
        f'<text x="780" y="79" class="m" font-size="8.6" fill="{t["ink_3"]}">{forks_orig} forks · ★ {r["stars"]}</text>'
        f'<rect x="720" y="96" width="178" height="7" rx="3.5" fill="{t["bar_muted"]}"/>'
        f'<g clip-path="url(#l{k})">{"".join(segs)}</g>{lg_rows}'
        # Weekly rhythm card
        f'<rect x=".5" y="174.5" width="451" height="135" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(22, 430, 175.0, f"db{k}")}'
        f'<text x="24" y="198" class="s" font-size="11" font-weight="700" fill="{t["ink"]}">Weekly rhythm</text>'
        f'<text x="428" y="198" text-anchor="end" class="m" font-size="8.8" fill="{t["accent_ink"]}">Peak: {wd_labels[peak_i]} ({peak_pct}%) · avg {avg_wd:.0f}</text>'
        f'<line x1="24" y1="{avg_y:.1f}" x2="428" y2="{avg_y:.1f}" stroke="{t["sky"]}" stroke-width="0.9" stroke-dasharray="3 4" opacity="0.32"/>'
        f'<line x1="24" y1="276" x2="428" y2="276" stroke="{t["border_soft"]}"/>{"".join(wd_svg)}'
        # Portfolio health card
        f'<rect x="468.5" y="174.5" width="451" height="135" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(490, 898, 175.0, f"db{k}")}'
        f'<text x="492" y="198" class="s" font-size="11" font-weight="700" fill="{t["ink"]}">Portfolio health</text>'
        f'<text x="896" y="198" text-anchor="end" class="m" font-size="8.8" fill="{t["ink_3"]}">{tot_h} original repos</text>'
        f'<circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="{t["bar_muted"]}" stroke-width="7.5"/>'
        f'<circle cx="{rcx}" cy="{rcy}" r="{rad}" fill="none" stroke="url(#hg{k})" stroke-width="7.5" stroke-linecap="round" stroke-dasharray="{dash_on:.1f} {circ:.1f}" transform="rotate(-90 {rcx} {rcy})"/>'
        f'<text x="{rcx}" y="{rcy+5}" text-anchor="middle" class="s" font-size="20" font-weight="800" fill="{t["ink"]}">{hl["score_pct"]}%</text>'
        f'<text x="{rcx}" y="{rcy+17}" text-anchor="middle" class="m" font-size="7.2" fill="{t["ink_3"]}">SCORE</text>{hbars}'
    )
    return svg_doc(w, h, "GitHub Telemetry and Health Dashboard", f"{c['total']} contributions, {r['public_total']} repos, health {hl['score_pct']}%.", body, defs=defs)


def build_snake(theme_name: str, m: dict[str, Any]) -> str:
    """Ultra-light Contribution Snake with dual-hue tail, amber target pip & arcade CTA button."""
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 920, 158
    weeks = m["weeks"][-53:]
    cols = len(weeks)
    cell, gap = 12.6, 3.6
    step = cell + gap
    gw = cols * step - gap
    gh = 7 * step - gap
    gx = (w - gw) / 2
    gy = 44.0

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

    pid = f"s{k}"
    defs = (
        f'{top_hi_grad(f"sk{k}", t)}'
        f'<pattern id="sp{k}" x="{gx:.1f}" y="{gy:.1f}" width="{step:.2f}" height="{step:.2f}" patternUnits="userSpaceOnUse">'
        f'<rect width="{cell}" height="{cell}" rx="3" fill="{t["empty_cell"]}"/></pattern>'
        f'<path id="{pid}" d="{path_d}"/>'
    )
    active_rects = []
    active_count = 0
    apple_pos = None
    for wi, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            if d["contributionCount"] > 0:
                active_count += 1
                x = gx + wi * step
                y = gy + d["weekday"] * step
                active_rects.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{cell}" height="{cell}" rx="3" fill="{t["heat"][heat_level(d["contributionCount"])]}"/>')
                if d["date"] == m["contributions"].get("peak_date"):
                    apple_pos = (x + cell / 2, y + cell / 2)

    apple_svg = ""
    if apple_pos:
        ax, ay = apple_pos
        apple_svg = (
            f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="8.5" fill="{t["amber"]}" opacity="0.22" class="ap"/>'
            f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="4.2" fill="{t["amber"]}"/>'
        )

    dur = 24.0
    ph = 0.36
    segs = "".join(
        f'<circle r="{rad}" fill="{col}" opacity="{op}"><animateMotion dur="{dur}s" begin="-{(ph-lag)*dur:.2f}s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion></circle>'
        for lag, rad, op, col in [
            (0.024, 3.0, 0.25, t["sky"]),
            (0.019, 3.6, 0.42, t["sky"]),
            (0.014, 4.3, 0.58, t["accent_mid"]),
            (0.009, 5.0, 0.76, t["accent_mid"]),
            (0.005, 5.6, 0.90, t["accent"]),
        ]
    )
    head = (
        f'<g><circle r="10" fill="{t["accent"]}" opacity=".2"/><circle r="6.6" fill="{t["accent"]}"/>'
        f'<circle cx="-2.1" cy="-1.8" r="1.05" fill="{t["eye"]}"/><circle cx="2.1" cy="-1.8" r="1.05" fill="{t["eye"]}"/>'
        f'<animateMotion dur="{dur}s" begin="-{ph*dur:.2f}s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion></g>'
    )
    css = "@keyframes ap{0%,100%{opacity:0.18}50%{opacity:0.48}}.ap{animation:ap 2s ease-in-out infinite}"
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(24, w-24, 1.0, f"sk{k}")}'
        f'<text x="24" y="25" class="s" font-size="11.2" font-weight="700" fill="{t["ink"]}">Contribution snake</text>'
        f'<text x="148" y="25" class="m" font-size="9" fill="{t["ink_3"]}">· {active_count} active tiles across 53 weeks</text>'
        f'<rect x="760" y="11" width="136" height="21" rx="10.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="828" y="24.5" text-anchor="middle" class="m" font-size="8.6" font-weight="700" fill="{t["accent_ink"]}">Play Commit Snake ↗</text>'
        f'<line x1="24" y1="36" x2="896" y2="36" stroke="{t["border_soft"]}"/>'
        f'<rect x="{gx:.1f}" y="{gy:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="url(#sp{k})"/>'
        f'{"".join(active_rects)}{apple_svg}{segs}{head}'
    )
    return svg_doc(w, h, "Contribution Snake", f"Animated snake across {active_count} active tiles. Click to play Commit Snake.", body, defs=defs, css=css)


def card_microviz(kind: str, t: dict[str, Any], theme_name: str) -> str:
    """Domain-specific inset micro-visualization inside each Selected Work card."""
    x0, y0, vw, vh = 316, 16, 114, 46
    frame = f'<rect x="{x0}" y="{y0}" width="{vw}" height="{vh}" rx="8" fill="{t["card_deep"]}" stroke="{t["border_soft"]}"/>'
    if kind == "spark":
        # GATE DA 2027 Studio: SM-2 retention decay curve + metric pill
        return (
            frame
            + f'<line x1="{x0+10}" y1="{y0+30}" x2="{x0+vw-10}" y2="{y0+30}" stroke="{t["border_soft"]}"/>'
            + f'<path d="M{x0+12},{y0+13} Q{x0+34},{y0+26} {x0+49},{y0+23} L{x0+51},{y0+12} Q{x0+74},{y0+22} {x0+89},{y0+19} L{x0+91},{y0+10} L{x0+104},{y0+14}" fill="none" stroke="{t["accent"]}" stroke-width="1.8" stroke-linecap="round"/>'
            + f'<circle cx="{x0+51}" cy="{y0+12}" r="2.2" fill="{t["amber"]}"/>'
            + f'<circle cx="{x0+91}" cy="{y0+10}" r="2.2" fill="{t["accent"]}"/>'
            + f'<text x="{x0+10}" y="{y0+40.5}" class="m" font-size="6.6" font-weight="700" fill="{t["ink_3"]}">SM-2 · 21K+ Qs</text>'
        )
    if kind == "chart":
        # zippto-night-owl: Unit-economics mini bar series
        bars = [(10, 15, t["bar_muted"]), (25, 21, t["sky"]), (40, 13, t["danger"]), (55, 25, t["accent_mid"]), (70, 29, t["accent"])]
        bs = "".join(f'<rect x="{x0+bx}" y="{y0+36-bh}" width="10" height="{bh}" rx="2.5" fill="{col}"/>' for bx, bh, col in bars)
        return frame + bs + f'<text x="{x0+97}" y="{y0+21}" text-anchor="middle" class="m" font-size="7.4" font-weight="700" fill="{t["accent_ink"]}">✓</text><text x="{x0+97}" y="{y0+31}" text-anchor="middle" class="m" font-size="6.4" font-weight="700" fill="{t["ink_2"]}">48</text>'
    if kind == "shield":
        # GreenCredits (1M1B): Verified carbon-credit chain nodes
        return (
            frame
            + f'<line x1="{x0+24}" y1="{y0+23}" x2="{x0+90}" y2="{y0+23}" stroke="{t["border_hi"]}" stroke-width="1.4" stroke-dasharray="3 2"/>'
            + f'<rect x="{x0+14}" y="{y0+14}" width="18" height="18" rx="5" fill="{t["card_alt"]}" stroke="{t["sky"]}" stroke-width="1.2"/>'
            + f'<text x="{x0+23}" y="{y0+25.5}" text-anchor="middle" class="m" font-size="6.5" font-weight="700" fill="{t["sky"]}">ML</text>'
            + f'<rect x="{x0+48}" y="{y0+14}" width="18" height="18" rx="5" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.2"/>'
            + f'<polyline points="{x0+53},{y0+23} {x0+56},{y0+26} {x0+61},{y0+20}" fill="none" stroke="{t["accent"]}" stroke-width="1.6" stroke-linecap="round"/>'
            + f'<rect x="{x0+82}" y="{y0+14}" width="18" height="18" rx="5" fill="{t["card_alt"]}" stroke="{t["amber"]}" stroke-width="1.2"/>'
            + f'<text x="{x0+91}" y="{y0+25.5}" text-anchor="middle" class="m" font-size="6" font-weight="700" fill="{t["amber"]}">CO₂</text>'
        )
    # Network Mastery Lab: Live animated topology packet pulse
    pid = f"pk{theme_name[0]}"
    return (
        frame
        + f'<defs><path id="{pid}" d="M{x0+22},{y0+30} L{x0+57},{y0+13} L{x0+92},{y0+30} Z"/></defs>'
        + f'<path d="M{x0+22},{y0+30} L{x0+57},{y0+13} L{x0+92},{y0+30} Z" fill="none" stroke="{t["border_hi"]}" stroke-width="1.3"/>'
        + f'<circle cx="{x0+22}" cy="{y0+30}" r="4.2" fill="{t["card_alt"]}" stroke="{t["sky"]}" stroke-width="1.4"/>'
        + f'<circle cx="{x0+57}" cy="{y0+13}" r="4.2" fill="{t["card_alt"]}" stroke="{t["accent"]}" stroke-width="1.4"/>'
        + f'<circle cx="{x0+92}" cy="{y0+30}" r="4.2" fill="{t["card_alt"]}" stroke="{t["amber"]}" stroke-width="1.4"/>'
        + f'<circle r="2.6" fill="{t["accent"]}"><animateMotion dur="3.6s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion></circle>'
    )


def build_card(theme_name: str, spec: dict[str, Any], repo_meta: dict[str, Any] | None) -> str:
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 452, 162
    slug = spec["slug"]
    is_acc = bool(spec.get("accent"))
    pill_fill = t["accent_soft"] if is_acc else t["pill_bg"]
    pill_stroke = t["accent_border"] if is_acc else t["pill_border"]
    pill_fg = t["accent_ink"] if is_acc else t["ink_2"]
    tag = spec["tag"]
    tag_w = len(tag) * 6.0 + 18
    cx = 22.0
    chips = []
    for ch in spec["chips"]:
        cw = len(ch) * 5.8 + 16
        chips.append(
            f'<rect x="{cx:.1f}" y="122" width="{cw:.1f}" height="21" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
            f'<text x="{cx+cw/2:.1f}" y="135.8" text-anchor="middle" class="m" font-size="8.8" font-weight="600" fill="{t["ink_2"]}">{esc(ch)}</text>'
        )
        cx += cw + 6

    meta_parts = []
    if repo_meta:
        if repo_meta.get("stars", 0) > 0:
            meta_parts.append(f"★ {repo_meta['stars']}")
        if repo_meta.get("pushed_at"):
            meta_parts.append(fmt_short_date(repo_meta["pushed_at"]))
    meta_parts.append(spec["meta"])

    defs = top_hi_grad(f"c{slug}{k}", t)
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(22, w-22, 1.0, f"c{slug}{k}")}'
        f'<rect x="22" y="18" width="{tag_w:.1f}" height="20" rx="10" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width=".9"/>'
        f'<text x="{22+tag_w/2:.1f}" y="31.2" text-anchor="middle" class="m" font-size="8.6" font-weight="700" fill="{pill_fg}">{esc(tag)}</text>'
        f'{card_microviz(spec.get("glyph", "nodes"), t, theme_name)}'
        f'<text x="22" y="66" class="s" font-size="17" font-weight="750" letter-spacing="-.35" fill="{t["ink"]}">{esc(spec["title"])}</text>'
        f'<text x="22" y="86" class="s" font-size="11.1" fill="{t["ink_2"]}">{esc(spec["line1"])}</text>'
        f'<text x="22" y="102" class="s" font-size="11.1" fill="{t["ink_2"]}">{esc(spec["line2"])}</text>'
        f'<line x1="22" y1="113" x2="{w-22}" y2="113" stroke="{t["border_soft"]}"/>'
        f'{"".join(chips)}'
        f'<text x="{w-22}" y="135.8" text-anchor="end" class="m" font-size="8.8" font-weight="600" fill="{t["accent_ink"] if is_acc else t["ink_3"]}">{esc(" · ".join(meta_parts))} ↗</text>'
    )
    return svg_doc(w, h, spec["title"], f"{spec['line1']} {spec['line2']}", body, defs=defs)


def build_arcade_banner(theme_name: str) -> str:
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 452, 236
    defs = (
        f'{top_hi_grad(f"ab{k}", t)}'
        f'<pattern id="ad{k}" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<circle cx="1.5" cy="1.5" r="0.8" fill="{t["grid_dot"]}"/></pattern>'
        f'<clipPath id="ar{k}"><rect x="22" y="44" width="408" height="130" rx="10"/></clipPath>'
    )
    css = (
        "@keyframes f{0%{transform:translateY(-20px);opacity:0}12%,84%{opacity:1}100%{transform:translateY(114px);opacity:0}}"
        "@keyframes p{0%,100%{transform:translateX(0)}35%{transform:translateX(132px)}70%{transform:translateX(48px)}}"
        ".a{animation:f 3.1s linear infinite}.b{animation:f 3.7s linear 1s infinite}.c{animation:f 3.4s linear 1.9s infinite}.p{animation:p 4.6s ease-in-out infinite}"
    )
    body = (
        f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(22, w-22, 1.0, f"ab{k}")}'
        f'<text x="22" y="28" class="s" font-size="11.8" font-weight="700" fill="{t["ink"]}">Pipeline Rush</text>'
        f'<rect x="332" y="14" width="98" height="20" rx="10" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="381" y="27.2" text-anchor="middle" class="m" font-size="8.6" font-weight="700" fill="{t["accent_ink"]}">60fps · Live</text>'
        f'<rect x="22" y="44" width="408" height="130" rx="10" fill="{t["card_deep"]}" stroke="{t["border"]}"/>'
        f'<g clip-path="url(#ar{k})">'
        f'<rect x="22" y="44" width="408" height="130" fill="url(#ad{k})" opacity="0.65"/>'
        f'<path d="M124 44v130M226 44v130M328 44v130" stroke="{t["border_soft"]}" stroke-dasharray="3 4"/>'
        f'<g class="a"><rect x="139" y="46" width="66" height="22" rx="6" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.1"/><text x="172" y="60.5" text-anchor="middle" class="m" font-size="9" font-weight="700" fill="{t["accent_ink"]}">PARQUET</text></g>'
        f'<g class="b"><rect x="250" y="46" width="54" height="22" rx="6" fill="{t["danger_soft"]}" stroke="{t["danger"]}" stroke-width="1.1"/><text x="277" y="60.5" text-anchor="middle" class="m" font-size="9" font-weight="700" fill="{t["danger"]}">NULL</text></g>'
        f'<g class="c"><rect x="348" y="46" width="56" height="22" rx="6" fill="{t["sky_soft"]}" stroke="{t["sky"]}" stroke-width="1.1"/><text x="376" y="60.5" text-anchor="middle" class="m" font-size="9" font-weight="700" fill="{t["sky"]}">SQL ✓</text></g>'
        f'<g class="p"><rect x="108" y="150" width="88" height="11" rx="5.5" fill="{t["accent"]}" opacity="0.24"/><rect x="114" y="150" width="76" height="10" rx="5" fill="{t["accent"]}"/><rect x="138" y="144" width="28" height="6" rx="3" fill="{t["ink"]}" opacity=".88"/></g></g>'
        f'<text x="22" y="199" class="s" font-size="11.2" font-weight="700" fill="{t["ink"]}">Catch clean Parquet &amp; SQL · Dodge NULL</text>'
        f'<text x="22" y="216" class="s" font-size="9.6" fill="{t["ink_3"]}">+ Commit Snake &amp; Tic-Tac-Toe inside Arcade</text>'
        f'<rect x="330" y="189" width="100" height="29" rx="9" fill="{t["accent"]}"/>'
        f'<text x="380" y="207.2" text-anchor="middle" class="s" font-size="10.8" font-weight="700" fill="{t["btn_fg"]}">Play now ↗</text>'
    )
    return svg_doc(w, h, "Pipeline Rush Arcade", "Click to play Pipeline Rush, Commit Snake, or Tic-Tac-Toe.", body, defs=defs, css=css)


def build_journey(theme_name: str) -> str:
    """Upgraded Bento: Education timeline + 1M1B/Honors + Pill-chip Stack & Practice."""
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 920, 232

    coursework = [("DBMS", 42), ("OS", 32), ("DSA", 38), ("Algorithms", 60), ("CN", 32)]
    cx = 40.0
    cw_chips = []
    for lbl, cw in coursework:
        cw_chips.append(
            f'<rect x="{cx:.0f}" y="122" width="{cw}" height="19" rx="5.5" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
            f'<text x="{cx+cw/2:.0f}" y="134.5" text-anchor="middle" class="m" font-size="8" font-weight="600" fill="{t["ink_2"]}">{lbl}</text>'
        )
        cx += cw + 5

    defs = (
        f'{top_hi_grad(f"jn{k}", t)}'
        f'<linearGradient id="tl{k}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{t["accent"]}"/>'
        f'<stop offset="100%" stop-color="{t["border_hi"]}"/></linearGradient>'
    )

    edu = (
        f'<rect x=".5" y=".5" width="307" height="231" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(22, 286, 1.0, f"jn{k}")}'
        f'<text x="22" y="28" class="s" font-size="11.2" font-weight="700" fill="{t["ink"]}">Education</text>'
        f'<text x="286" y="28" text-anchor="end" class="m" font-size="8.4" fill="{t["ink_3"]}">ACADEMICS</text>'
        f'<line x1="22" y1="39" x2="286" y2="39" stroke="{t["border_soft"]}"/>'
        f'<line x1="27" y1="64" x2="27" y2="168" stroke="url(#tl{k})" stroke-width="2"/>'
        f'<circle cx="27" cy="64" r="6.5" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.5"/>'
        f'<circle cx="27" cy="64" r="2.7" fill="{t["accent"]}"/>'
        f'<text x="40" y="63" class="s" font-size="12.2" font-weight="750" fill="{t["ink"]}">B.E. Computer Science &amp; Eng.</text>'
        f'<text x="40" y="79" class="s" font-size="10.2" fill="{t["ink_2"]}">SRM TRP Engineering College, Trichy</text>'
        f'<rect x="40" y="92" width="92" height="21" rx="6" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<text x="86" y="105.5" text-anchor="middle" class="m" font-size="9.4" font-weight="700" fill="{t["accent_ink"]}">CGPA 8.38/10</text>'
        f'<rect x="138" y="92" width="76" height="21" rx="6" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        f'<text x="176" y="105.5" text-anchor="middle" class="m" font-size="9.1" fill="{t["ink_2"]}">2023 – 2027</text>'
        f'{"".join(cw_chips)}'
        f'<circle cx="27" cy="172" r="4.8" fill="{t["card_alt"]}" stroke="{t["sky"]}" stroke-width="1.6"/>'
        f'<text x="40" y="172" class="s" font-size="11.6" font-weight="700" fill="{t["ink"]}">Higher Secondary (HSC)</text>'
        f'<text x="40" y="188" class="s" font-size="10" fill="{t["ink_2"]}">Maharishi Vidya Mandir HSS, Hosur</text>'
        f'<text x="40" y="205" class="m" font-size="9.2" font-weight="600" fill="{t["ink_3"]}">2023 · <tspan fill="{t["sky"]}">82.3%</tspan></text>'
    )

    exp = (
        f'<rect x="322.5" y=".5" width="303" height="231" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(344, 604, 1.0, f"jn{k}")}'
        f'<text x="344" y="28" class="s" font-size="11.2" font-weight="700" fill="{t["ink"]}">Experience &amp; Honors</text>'
        f'<text x="604" y="28" text-anchor="end" class="m" font-size="8.4" fill="{t["ink_3"]}">CAREER</text>'
        f'<line x1="344" y1="39" x2="604" y2="39" stroke="{t["border_soft"]}"/>'
        # Highlighted internship block
        f'<rect x="344" y="50" width="260" height="66" rx="10" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<rect x="344" y="50" width="3.5" height="66" rx="1.75" fill="{t["accent"]}"/>'
        f'<text x="358" y="70" class="s" font-size="11.8" font-weight="750" fill="{t["ink"]}">Data Engineer &amp; ML Intern</text>'
        f'<text x="358" y="86" class="s" font-size="9.8" fill="{t["ink_2"]}">1M1B Foundation · <tspan class="m" fill="{t["accent_ink"]}">Sep–Dec 2025</tspan></text>'
        f'<text x="358" y="103" class="s" font-size="9.1" fill="{t["ink_3"]}">Carbon-credit pipelines &amp; ML impact scoring</text>'
        # Honors rows
        f'<rect x="344" y="126" width="260" height="26" rx="7.5" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<circle cx="357" cy="139" r="3" fill="{t["sky"]}"/>'
        f'<text x="366" y="142.5" class="s" font-size="9.8" font-weight="650" fill="{t["ink"]}">Ceronix\'25 <tspan font-weight="400" fill="{t["ink_3"]}">· National 30-Hr Finalist</tspan></text>'
        f'<rect x="344" y="158" width="260" height="26" rx="7.5" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<circle cx="357" cy="171" r="3" fill="{t["amber"]}"/>'
        f'<text x="366" y="174.5" class="s" font-size="9.8" font-weight="650" fill="{t["ink"]}">Sindhanni AI <tspan font-weight="400" fill="{t["ink_3"]}">· Hackathon Finalist</tspan></text>'
        f'<rect x="344" y="190" width="260" height="26" rx="7.5" fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width=".9"/>'
        f'<circle cx="357" cy="203" r="3" fill="{t["accent"]}"/>'
        f'<text x="366" y="206.5" class="s" font-size="9.8" font-weight="700" fill="{t["accent_ink"]}">1M1B Volunteer <tspan font-weight="400" fill="{t["ink_2"]}">· Selected of 800+</tspan></text>'
    )

    stack_rows = [
        ("LANGS", t["accent"], [("Python", 40), ("SQL", 28), ("Java", 32), ("TS", 24), ("Scala", 34)]),
        ("DATA", t["sky"], [("DuckDB", 44), ("Spark", 38), ("Kafka", 38), ("Airflow", 44)]),
        ("STORE", t["amber"], [("Postgres", 48), ("MySQL", 38), ("Mongo", 40), ("Parquet", 44)]),
        ("ML/OPS", t["accent_ink"], [("PyTorch", 46), ("Scikit", 38), ("Docker", 42), ("GCP", 32)]),
    ]
    sr_svg = []
    for ri, (label, dot_c, chips) in enumerate(stack_rows):
        ry = 51 + ri * 26
        sr_svg.append(
            f'<circle cx="658" cy="{ry+9}" r="2.6" fill="{dot_c}"/>'
            f'<text x="665" y="{ry+12}" class="m" font-size="7.2" font-weight="700" fill="{t["ink_3"]}">{label}</text>'
        )
        sx = 702.0
        for cname, cw in chips:
            sr_svg.append(
                f'<rect x="{sx:.0f}" y="{ry}" width="{cw}" height="18" rx="5" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="0.8"/>'
                f'<text x="{sx+cw/2:.0f}" y="{ry+12}" text-anchor="middle" class="m" font-size="7.4" font-weight="600" fill="{t["ink_2"]}">{cname}</text>'
            )
            sx += cw + 4

    stk = (
        f'<rect x="640.5" y=".5" width="279" height="231" rx="15" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'{specular_line(662, 898, 1.0, f"jn{k}")}'
        f'<text x="662" y="28" class="s" font-size="11.2" font-weight="700" fill="{t["ink"]}">Stack &amp; Practice</text>'
        f'<text x="898" y="28" text-anchor="end" class="m" font-size="8.4" fill="{t["ink_3"]}">SKILLS</text>'
        f'<line x1="662" y1="39" x2="898" y2="39" stroke="{t["border_soft"]}"/>'
        f'{"".join(sr_svg)}'
        # Elevated stat tiles
        f'<rect x="662" y="160" width="112" height="55" rx="10" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<rect x="674" y="160" width="88" height="2.4" rx="1.2" fill="{t["accent"]}"/>'
        f'<text x="718" y="187" text-anchor="middle" class="s" font-size="21" font-weight="800" fill="{t["accent_ink"]}">200+</text>'
        f'<text x="718" y="203" text-anchor="middle" class="m" font-size="8.2" fill="{t["ink_3"]}">DSA problems</text>'
        f'<rect x="784" y="160" width="114" height="55" rx="10" fill="{t["card_alt"]}" stroke="{t["border_soft"]}"/>'
        f'<rect x="796" y="160" width="90" height="2.4" rx="1.2" fill="{t["sky"]}"/>'
        f'<text x="841" y="187" text-anchor="middle" class="s" font-size="21" font-weight="800" fill="{t["sky"]}">50+</text>'
        f'<text x="841" y="203" text-anchor="middle" class="m" font-size="8.2" fill="{t["ink_3"]}">SQL problems</text>'
    )
    return svg_doc(w, h, "Education, Experience and Stack", "B.E. CSE CGPA 8.38, HSC 82.3%, 1M1B Foundation internship, hackathons, pill-chip tech stack, 200+ DSA and 50+ SQL.", edu + exp + stk, defs=defs)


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
        "sec-telemetry": lambda th: build_section_header(th, "01", "TELEMETRY & LIVE FOCUS", "auto-synced · every 3h", "sky"),
        "sec-work": lambda th: build_section_header(th, "02", "SELECTED WORK", "4 shipped · live apps", "accent"),
        "sec-arcade": lambda th: build_section_header(th, "03", "INTERACTIVE ARCADE", "instant browser + GitHub Issues", "amber"),
        "sec-journey": lambda th: build_section_header(th, "04", "JOURNEY & STACK", "SRM TRP '27 · CGPA 8.38", "accent"),
        "sec-recent": lambda th: build_section_header(th, "05", "RECENTLY UPDATED", "live GitHub Actions feed", "sky"),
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
    print(f"Generated {len(written)} v8 SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
