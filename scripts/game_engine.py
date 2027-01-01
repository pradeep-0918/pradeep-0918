"""Injection-safe Tic-Tac-Toe game engine + Carbon/Paper SVG board renderer.

Triggered either manually (to initialize/render) or by
``.github/workflows/play-game.yml`` on GitHub Issues titled:
  - ``tictactoe:move:0`` .. ``tictactoe:move:8``
  - ``tictactoe:reset``

Security: strictly parses ``GAME_ACTION`` and ``GAME_PLAYER`` from environment
variables with anchored regexes; never executes arbitrary strings.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "game_state.json"
ASSETS_DIR = ROOT / "assets"

WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
)

THEMES = {
    "dark": {
        "card": "#111114",
        "cell": "#17171c",
        "cell_win": "rgba(52,211,153,0.16)",
        "border": "#26262e",
        "cell_border": "#2b2b35",
        "ink": "#fafafa",
        "ink_2": "#a1a1aa",
        "ink_3": "#71717a",
        "accent": "#34d399",
        "accent_soft": "rgba(52,211,153,0.12)",
        "accent_border": "rgba(52,211,153,0.34)",
        "bot": "#60a5fa",
        "idx": "#484858",
        "top_hi": "rgba(255,255,255,0.11)",
        "top_hi_end": "rgba(255,255,255,0)",
    },
    "light": {
        "card": "#ffffff",
        "cell": "#f6f6f8",
        "cell_win": "rgba(5,150,105,0.12)",
        "border": "#e2e2e8",
        "cell_border": "#d6d6e0",
        "ink": "#09090b",
        "ink_2": "#52525b",
        "ink_3": "#71717a",
        "accent": "#059669",
        "accent_soft": "rgba(5,150,105,0.08)",
        "accent_border": "rgba(5,150,105,0.28)",
        "bot": "#2563eb",
        "idx": "#a1a1aa",
        "top_hi": "rgba(255,255,255,0.95)",
        "top_hi_end": "rgba(255,255,255,0)",
    },
}

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def sanitize_player(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", name.strip())[:24]
    return cleaned or "visitor"


def default_state() -> dict[str, Any]:
    # Friendly opening state with a live move already started so the board looks alive
    return {
        "board": ["", "", "", "", "X", "", "", "", "O"],
        "status": "playing",  # playing | x_win | o_win | draw
        "win_line": [],
        "last_player": "pradeep-0918",
        "recent_players": ["pradeep-0918"],
        "stats": {"human_wins": 0, "bot_wins": 0, "draws": 0, "moves": 2},
        "message": "Your turn (X) — click an open cell!",
    }


def load_state() -> dict[str, Any]:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return default_state()


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def check_winner(board: list[str]) -> tuple[str | None, list[int]]:
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a], [a, b, c]
    if all(board):
        return "draw", []
    return None, []


def minimax(board: list[str], maximizing: bool) -> int:
    winner, _ = check_winner(board)
    if winner == "O":
        return 1
    if winner == "X":
        return -1
    if winner == "draw":
        return 0
    if maximizing:
        best = -2
        for i in range(9):
            if not board[i]:
                board[i] = "O"
                best = max(best, minimax(board, False))
                board[i] = ""
        return best
    best = 2
    for i in range(9):
        if not board[i]:
            board[i] = "X"
            best = min(best, minimax(board, True))
            board[i] = ""
    return best


def pick_bot_move(board: list[str], moves_count: int) -> int:
    """Smart yet beatable bot: always takes winning move / blocks, else prefers center/corners."""
    empties = [i for i, v in enumerate(board) if not v]
    if not empties:
        return -1
    # Win immediately if possible
    for i in empties:
        board[i] = "O"
        w, _ = check_winner(board)
        board[i] = ""
        if w == "O":
            return i
    # Block immediate player win
    for i in empties:
        board[i] = "X"
        w, _ = check_winner(board)
        board[i] = ""
        if w == "X":
            return i
    # Occasional suboptimal choice on even turns so visitors can genuinely win!
    if moves_count % 4 == 1:
        for pref in (4, 0, 2, 6, 8, 1, 3, 5, 7):
            if pref in empties:
                return pref
    best_score, best_idx = -2, empties[0]
    for i in empties:
        board[i] = "O"
        sc = minimax(board, False)
        board[i] = ""
        if sc > best_score:
            best_score, best_idx = sc, i
    return best_idx


def apply_action(state: dict[str, Any], action: str, player: str) -> str:
    player = sanitize_player(player)
    action = action.strip().lower()

    if action == "tictactoe:reset":
        state["board"] = [""] * 9
        state["status"] = "playing"
        state["win_line"] = []
        state["last_player"] = player
        state["message"] = f"Board reset by @{player} — your turn (X)!"
        return state["message"]

    m = re.fullmatch(r"tictactoe:move:([0-8])", action)
    if not m:
        return "Ignored unrecognized command. Use tictactoe:move:0..8 or tictactoe:reset."

    idx = int(m.group(1))
    if state["status"] != "playing":
        return "Round finished — click New Game (tictactoe:reset) to start another!"

    board: list[str] = list(state["board"])
    if board[idx]:
        return f"Cell {idx + 1} is already occupied — pick an open square."

    board[idx] = "X"
    state["stats"]["moves"] = state["stats"].get("moves", 0) + 1
    state["last_player"] = player
    rp = [p for p in state.get("recent_players", []) if p != player]
    state["recent_players"] = [player] + rp[:4]

    winner, line = check_winner(board)
    if winner == "X":
        state["board"] = board
        state["status"] = "x_win"
        state["win_line"] = line
        state["stats"]["human_wins"] += 1
        state["message"] = f"@{player} (X) wins! Click New Game."
        return state["message"]
    if winner == "draw":
        state["board"] = board
        state["status"] = "draw"
        state["win_line"] = []
        state["stats"]["draws"] += 1
        state["message"] = f"Draw after @{player}'s move!"
        return state["message"]

    bot_idx = pick_bot_move(board, state["stats"]["moves"])
    if bot_idx >= 0:
        board[bot_idx] = "O"
        state["stats"]["moves"] += 1

    winner, line = check_winner(board)
    state["board"] = board
    if winner == "O":
        state["status"] = "o_win"
        state["win_line"] = line
        state["stats"]["bot_wins"] += 1
        state["message"] = f"Bot (O) wins at #{bot_idx + 1}! Rematch?"
    elif winner == "draw":
        state["status"] = "draw"
        state["win_line"] = []
        state["stats"]["draws"] += 1
        state["message"] = f"It's a draw! Bot took #{bot_idx + 1}."
    else:
        state["status"] = "playing"
        state["win_line"] = []
        state["message"] = f"@{player} took #{idx + 1}, Bot took #{bot_idx + 1}. Your turn!"
    return state["message"]


def render_board(theme_name: str, state: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    k = theme_name[0]
    w, h = 452, 236
    board = state["board"]
    win_set = set(state.get("win_line", []))
    st = state["stats"]

    # 3x3 board on left (x=22..202, y=44..218)
    cell_sz, gap = 54, 6
    bx0, by0 = 22, 44
    cells = []
    for i in range(9):
        row, col = divmod(i, 3)
        cx = bx0 + col * (cell_sz + gap)
        cy = by0 + row * (cell_sz + gap)
        is_win = i in win_set
        fill = t["cell_win"] if is_win else t["cell"]
        stroke = t["accent"] if is_win else t["cell_border"]
        cells.append(f'<rect x="{cx}" y="{cy}" width="{cell_sz}" height="{cell_sz}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
        val = board[i]
        if val == "X":
            pad = 16
            cells.append(
                f'<line x1="{cx+pad}" y1="{cy+pad}" x2="{cx+cell_sz-pad}" y2="{cy+cell_sz-pad}" stroke="{t["accent"]}" stroke-width="3.4" stroke-linecap="round"/>'
                f'<line x1="{cx+cell_sz-pad}" y1="{cy+pad}" x2="{cx+pad}" y2="{cy+cell_sz-pad}" stroke="{t["accent"]}" stroke-width="3.4" stroke-linecap="round"/>'
            )
        elif val == "O":
            cells.append(
                f'<circle cx="{cx+cell_sz/2}" cy="{cy+cell_sz/2}" r="12" fill="none" stroke="{t["bot"]}" stroke-width="3.2"/>'
            )
        else:
            cells.append(
                f'<text x="{cx+cell_sz/2}" y="{cy+cell_sz/2+4}" text-anchor="middle" class="mono" font-size="13" fill="{t["idx"]}">{i+1}</text>'
            )

    # Right status panel (x=218..430)
    status_label = (
        "Game live" if state["status"] == "playing" else
        "You won" if state["status"] == "x_win" else
        "Bot won" if state["status"] == "o_win" else "Draw"
    )
    raw_msg = state["message"]
    if len(raw_msg) > 40:
        cut = raw_msg[:40].rsplit(" ", 1)[0]
        msg = cut.rstrip(".,;-") + "…"
    else:
        msg = raw_msg
    last_p = esc(state.get("last_player", "pradeep-0918"))

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">
  <title id="t">Community Tic-Tac-Toe Board</title>
  <desc id="d">{esc(state['message'])}</desc>
  <defs>
    <linearGradient id="gb{k}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['top_hi_end']}"/>
      <stop offset="30%" stop-color="{t['top_hi']}"/>
      <stop offset="70%" stop-color="{t['top_hi']}"/>
      <stop offset="100%" stop-color="{t['top_hi_end']}"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
    @keyframes p {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.4; }} }}
    .pd {{ animation: p 2.4s ease-in-out infinite; }}
  </style>
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="15" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="22" y1="1" x2="{w-22}" y2="1" stroke="url(#gb{k})" stroke-width="1"/>
  <text x="22" y="28" class="sans" font-size="11.8" font-weight="700" fill="{t['ink']}">Community Tic-Tac-Toe</text>
  <rect x="352" y="14" width="78" height="20" rx="10" fill="{t['accent_soft']}" stroke="{t['accent_border']}" stroke-width="0.9"/>
  <circle cx="364" cy="24" r="2.6" fill="{t['accent']}" class="pd"/>
  <text x="373" y="27.2" class="mono" font-size="8.6" font-weight="700" fill="{t['accent']}">{status_label}</text>

  {"".join(cells)}

  <text x="218" y="61" class="mono" font-size="8.6" font-weight="700" fill="{t['ink_3']}">LAST MOVE</text>
  <text x="218" y="79" class="mono" font-size="12.5" font-weight="700" fill="{t['ink']}">@{last_p}</text>
  <text x="218" y="98" class="sans" font-size="9.4" fill="{t['ink_2']}">{esc(msg)}</text>

  <line x1="218" y1="115" x2="430" y2="115" stroke="{t['border']}" stroke-width="1"/>
  <text x="218" y="133" class="mono" font-size="8.4" font-weight="700" fill="{t['ink_3']}">SCOREBOARD</text>

  <rect x="218" y="142" width="66" height="46" rx="9" fill="{t['cell']}" stroke="{t['cell_border']}" stroke-width="1"/>
  <rect x="228" y="142" width="46" height="2.4" rx="1.2" fill="{t['accent']}"/>
  <text x="251" y="164" text-anchor="middle" class="sans" font-size="17" font-weight="800" fill="{t['accent']}">{st['human_wins']}</text>
  <text x="251" y="179" text-anchor="middle" class="mono" font-size="8" fill="{t['ink_3']}">Visitors</text>

  <rect x="291" y="142" width="66" height="46" rx="9" fill="{t['cell']}" stroke="{t['cell_border']}" stroke-width="1"/>
  <rect x="301" y="142" width="46" height="2.4" rx="1.2" fill="{t['ink_3']}"/>
  <text x="324" y="164" text-anchor="middle" class="sans" font-size="17" font-weight="800" fill="{t['ink_2']}">{st['draws']}</text>
  <text x="324" y="179" text-anchor="middle" class="mono" font-size="8" fill="{t['ink_3']}">Draws</text>

  <rect x="364" y="142" width="66" height="46" rx="9" fill="{t['cell']}" stroke="{t['cell_border']}" stroke-width="1"/>
  <rect x="374" y="142" width="46" height="2.4" rx="1.2" fill="{t['bot']}"/>
  <text x="397" y="164" text-anchor="middle" class="sans" font-size="17" font-weight="800" fill="{t['bot']}">{st['bot_wins']}</text>
  <text x="397" y="179" text-anchor="middle" class="mono" font-size="8" fill="{t['ink_3']}">Bot</text>

  <text x="218" y="209" class="sans" font-size="9.4" fill="{t['ink_3']}">Click board to play now &#183; or <tspan class="mono" fill="{t['ink_2']}">1&#8211;9</tspan> below</text>
  <text x="218" y="221" class="mono" font-size="8.4" fill="{t['ink_3']}">Instant browser mode + GitHub Issues</text>
</svg>
"""
    return svg


def generate_board_svgs(state: dict[str, Any]) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for th in ("dark", "light"):
        (ASSETS_DIR / f"game-board-{th}.svg").write_text(render_board(th, state), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply-env", action="store_true", help="Apply GAME_ACTION from env vars")
    parser.add_argument("--init", action="store_true", help="Write default state if missing")
    args = parser.parse_args()

    if args.init and not STATE_FILE.exists():
        state = default_state()
        save_state(state)
    else:
        state = load_state()

    if args.apply_env:
        action = os.environ.get("GAME_ACTION", "")
        player = os.environ.get("GAME_PLAYER", "visitor")
        reply = apply_action(state, action, player)
        save_state(state)
        result_file = os.environ.get("GAME_REPLY_FILE")
        if result_file:
            Path(result_file).write_text(reply, encoding="utf-8")
        print(reply)

    generate_board_svgs(state)
    print(f"Rendered game-board SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
