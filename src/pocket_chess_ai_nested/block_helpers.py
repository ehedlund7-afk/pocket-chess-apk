import json
import sqlite3
from typing import Any

DB_PATH = "blocks.db"


def get_state_raw(key: str, default: str = "") -> str:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
        return row[0] if (row and row[0] != "") else default


def set_state_raw(key: str, value: str) -> str:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.execute("INSERT OR REPLACE INTO app_state (key, value) VALUES (?, ?)", (key, str(value)))
    return str(value)


def del_state_keys(*keys: str) -> None:
    if not keys:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        placeholders = ",".join("?" for _ in keys)
        conn.execute(f"DELETE FROM app_state WHERE key IN ({placeholders})", keys)


def get_state_json(key: str, default: Any = None) -> Any:
    raw = get_state_raw(key, "")
    if not raw:
        return [] if default is None else default
    try:
        return json.loads(raw)
    except Exception:
        return [] if default is None else default


def set_state_json(key: str, obj: Any) -> Any:
    set_state_raw(key, json.dumps(obj))
    return obj


BASE_THEME_CSS = (
    ":root{--bg-base:#0d1117;--bg-surface:#161b22;--bg-elevated:#1c2128;--bg-input:#21262d;"
    "--border-subtle:rgba(240,246,252,0.12);--text-primary:#e6edf3;--text-muted:#8b949e;"
    "--accent-blue:#2f81f7;--accent-green:#238636;--accent-purple:#8957e5;--accent-red:#da3633;}"
    "[data-theme='oled']{--bg-base:#000000;--bg-surface:#0a0a0a;--bg-elevated:#141414;--bg-input:#1c1c1c;}"
    "[data-theme='light']{--bg-base:#f6f8fa;--bg-surface:#ffffff;--bg-elevated:#f0f3f6;--bg-input:#eaeef2;"
    "--border-subtle:rgba(31,35,40,0.15);--text-primary:#1f2328;--text-muted:#656d76;--accent-blue:#0969da;}"
    "body{background:var(--bg-base);color:var(--text-primary);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;}"
)
THEME_SYNC_JS = (
    "window.addEventListener('message',e=>{if(e.data&&e.data.type==='ide_theme')"
    "document.documentElement.setAttribute('data-theme',e.data.theme||'dark');});"
)

def write_html_doc(output_path: str, title: str, css: str, body: str, script: str = "") -> str:
    js_tag = f"<script>{THEME_SYNC_JS}{script}</script>"
    doc = (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{title}</title><style>{BASE_THEME_CSS}{css}</style></head>'
        f'<body>{body}{js_tag}</body></html>'
    )
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(doc)
    return output_path


CHESS_DIRS = {
    "N": ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)),
    "B": ((-1, -1), (-1, 1), (1, -1), (1, 1)),
    "R": ((-1, 0), (1, 0), (0, -1), (0, 1)),
    "Q": ((-1, -1), (-1, 1), (1, -1), (1, 1), (-1, 0), (1, 0), (0, -1), (0, 1)),
    "K": ((-1, -1), (-1, 1), (1, -1), (1, 1), (-1, 0), (1, 0), (0, -1), (0, 1)),
}


def parse_fen(fen: str):
    parts = (str(fen).strip().split() + ["w", "-", "-", "0", "1"])[:6]
    b_str, turn, castle, ep_sq = parts[0], parts[1], ("" if parts[2] == "-" else parts[2]), parts[3]
    ep_rc = None
    if len(ep_sq) == 2 and ep_sq[0] in "abcdefgh" and ep_sq[1] in "36":
        ep_rc = (8 - int(ep_sq[1]), ord(ep_sq[0]) - 97)
    board = [
        ["." if ch.isdigit() else ch for ch in r for _ in range(int(ch) if ch.isdigit() else 1)]
        for r in b_str.split("/")
    ]
    return board, turn, castle, ep_rc


def board_to_fen_rows(board) -> str:
    rows = []
    for row in board:
        s, empty = "", 0
        for cell in row:
            if cell == ".":
                empty += 1
            else:
                if empty:
                    s += str(empty)
                    empty = 0
                s += cell
        if empty:
            s += str(empty)
        rows.append(s)
    return "/".join(rows)


def pseudo_moves(b, wt: bool, cr: str = "", ep=None):
    mvs = []
    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == "." or (p.isupper() != wt):
                continue
            pt = p.upper()
            if pt == "P":
                st, sr = (-1, 6) if wt else (1, 1)
                if 0 <= r + st < 8 and b[r + st][c] == ".":
                    mvs.append((r, c, r + st, c))
                    if r == sr and b[r + 2 * st][c] == ".":
                        mvs.append((r, c, r + 2 * st, c))
                for dc in (-1, 1):
                    nr, nc = r + st, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        if (b[nr][nc] != "." and (b[nr][nc].isupper() != wt)) or ep == (nr, nc):
                            mvs.append((r, c, nr, nc))
            else:
                for dr, dc in CHESS_DIRS[pt]:
                    nr, nc = r + dr, c + dc
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        t = b[nr][nc]
                        if t == ".":
                            mvs.append((r, c, nr, nc))
                        elif t.isupper() != wt:
                            mvs.append((r, c, nr, nc))
                            break
                        else:
                            break
                        if pt not in ("B", "R", "Q"):
                            break
                        nr += dr
                        nc += dc
    if wt and "K" in cr and b[7][4] == "K" and b[7][7] == "R" and b[7][5] == "." and b[7][6] == ".":
        mvs.append((7, 4, 7, 6))
    if wt and "Q" in cr and b[7][4] == "K" and b[7][0] == "R" and b[7][1] == "." and b[7][2] == "." and b[7][3] == ".":
        mvs.append((7, 4, 7, 2))
    if (not wt) and "k" in cr and b[0][4] == "k" and b[0][7] == "r" and b[0][5] == "." and b[0][6] == ".":
        mvs.append((0, 4, 0, 6))
    if (not wt) and "q" in cr and b[0][4] == "k" and b[0][0] == "r" and b[0][1] == "." and b[0][2] == "." and b[0][3] == ".":
        mvs.append((0, 4, 0, 2))
    return mvs


def step_board(b, m, ep=None):
    r1, c1, r2, c2 = m
    nb = [row[:] for row in b]
    p = nb[r1][c1]
    if p.upper() == "P" and ep == (r2, c2) and nb[r2][c2] == ".":
        nb[r1][c2] = "."
    nb[r2][c2] = "Q" if (p == "P" and r2 == 0) else ("q" if (p == "p" and r2 == 7) else p)
    nb[r1][c1] = "."
    if p.upper() == "K" and abs(c2 - c1) == 2:
        if c2 == 6:
            nb[r1][5], nb[r1][7] = nb[r1][7], "."
        elif c2 == 2:
            nb[r1][3], nb[r1][0] = nb[r1][0], "."
    return nb


def in_check(b, wk: bool) -> bool:
    kc_ch = "K" if wk else "k"
    kr = kc = -1
    for r in range(8):
        row = b[r]
        for c in range(8):
            if row[c] == kc_ch:
                kr, kc = r, c
                break
        if kr != -1:
            break
    if kr == -1:
        return True
    # Pawn attacks
    pr = kr - 1 if wk else kr + 1
    opp_p = "p" if wk else "P"
    if 0 <= pr < 8:
        if (kc > 0 and b[pr][kc - 1] == opp_p) or (kc < 7 and b[pr][kc + 1] == opp_p):
            return True
    # Knight attacks
    opp_n = "n" if wk else "N"
    for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
        nr, nc = kr + dr, kc + dc
        if 0 <= nr < 8 and 0 <= nc < 8 and b[nr][nc] == opp_n:
            return True
    # King attacks
    opp_k = "k" if wk else "K"
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if (dr or dc) and 0 <= kr + dr < 8 and 0 <= kc + dc < 8 and b[kr + dr][kc + dc] == opp_k:
                return True
    # Rook / Queen orthogonal rays
    opp_rq = ("r", "q") if wk else ("R", "Q")
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = kr + dr, kc + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            t = b[nr][nc]
            if t != ".":
                if t in opp_rq:
                    return True
                break
            nr += dr
            nc += dc
    # Bishop / Queen diagonal rays
    opp_bq = ("b", "q") if wk else ("B", "Q")
    for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        nr, nc = kr + dr, kc + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            t = b[nr][nc]
            if t != ".":
                if t in opp_bq:
                    return True
                break
            nr += dr
            nc += dc
    return False


def legal_moves(b, wt: bool, cr: str = "", ep=None):
    out = []
    for m in pseudo_moves(b, wt, cr, ep):
        r1, c1, _, c2 = m
        if b[r1][c1].upper() == "K" and abs(c2 - c1) == 2:
            if in_check(b, wt) or in_check(step_board(b, (r1, c1, r1, (c1 + c2) // 2)), wt):
                continue
        if not in_check(step_board(b, m, ep), wt):
            out.append(m)
    return out

def make_next_fen(b, nb, tgt, cr: str, wt: bool) -> str:
    r1, c1, r2, c2 = tgt
    p = b[r1][c1]
    next_ep = f"{chr(97 + c1)}{8 - ((r1 + r2) // 2)}" if (p.upper() == "P" and abs(r2 - r1) == 2) else "-"
    for rm in ((("K", "Q") if (r1, c1) == (7, 4) else ()) + (("K",) if (r1, c1) == (7, 7) or (r2, c2) == (7, 7) else ()) + (("Q",) if (r1, c1) == (7, 0) or (r2, c2) == (7, 0) else ()) + (("k", "q") if (r1, c1) == (0, 4) else ()) + (("k",) if (r1, c1) == (0, 7) or (r2, c2) == (0, 7) else ()) + (("q",) if (r1, c1) == (0, 0) or (r2, c2) == (0, 0) else ())):
        cr = cr.replace(rm, "")
    return f"{board_to_fen_rows(nb)} {'b' if wt else 'w'} {cr or '-'} {next_ep} 0 1"

PIECE_VALS = {"P": 100, "N": 320, "B": 335, "R": 500, "Q": 900, "K": 0, "p": -100, "n": -320, "b": -335, "r": -500, "q": -900, "k": 0}
ABS_VALS = {"P": 100, "N": 320, "B": 335, "R": 500, "Q": 900, "K": 10000, ".": 0}


def eval_solid_structure(b) -> int:
    sc = 0
    w_pawns = [0] * 8
    b_pawns = [0] * 8
    w_pawn_ranks = [[] for _ in range(8)]
    b_pawn_ranks = [[] for _ in range(8)]
    wk_pos, bk_pos = None, None
    w_undeveloped, b_undeveloped = 0, 0
    w_queen_out, b_queen_out = False, False
    w_rooks, b_rooks = [], []

    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == ".":
                continue
            if p == "P":
                w_pawns[c] += 1
                w_pawn_ranks[c].append(r)
            elif p == "p":
                b_pawns[c] += 1
                b_pawn_ranks[c].append(r)
            elif p == "K":
                wk_pos = (r, c)
            elif p == "k":
                bk_pos = (r, c)
            elif p == "R":
                w_rooks.append((r, c))
            elif p == "r":
                b_rooks.append((r, c))
            elif p == "Q" and r <= 4:
                w_queen_out = True
            elif p == "q" and r >= 3:
                b_queen_out = True
            elif r == 7 and p in ("N", "B") and c in (1, 2, 5, 6):
                w_undeveloped += 1
            elif r == 0 and p in ("n", "b") and c in (1, 2, 5, 6):
                b_undeveloped += 1

    # 1. Anti-early-queen chaos penalty
    if w_queen_out and w_undeveloped >= 3:
        sc -= 18
    if b_queen_out and b_undeveloped >= 3:
        sc += 18

    # 2. Doubled, Isolated & Passed Pawns
    for c in range(8):
        if w_pawns[c] > 1:
            sc -= 16 * (w_pawns[c] - 1)
        if b_pawns[c] > 1:
            sc += 16 * (b_pawns[c] - 1)

        w_adj = (w_pawns[c - 1] if c > 0 else 0) + (w_pawns[c + 1] if c < 7 else 0)
        b_adj = (b_pawns[c - 1] if c > 0 else 0) + (b_pawns[c + 1] if c < 7 else 0)
        if w_pawns[c] > 0 and w_adj == 0:
            sc -= 14 * w_pawns[c]
        if b_pawns[c] > 0 and b_adj == 0:
            sc += 14 * b_pawns[c]

        for r in w_pawn_ranks[c]:
            blocked = False
            for ac in (c - 1, c, c + 1):
                if 0 <= ac < 8 and any(br < r for br in b_pawn_ranks[ac]):
                    blocked = True
                    break
            if not blocked:
                sc += 15 + (6 - r) * 8

        for r in b_pawn_ranks[c]:
            blocked = False
            for ac in (c - 1, c, c + 1):
                if 0 <= ac < 8 and any(wr > r for wr in w_pawn_ranks[ac]):
                    blocked = True
                    break
            if not blocked:
                sc -= 15 + (r - 1) * 8

        # 2b. Backward Pawns on Semi-Open Files & Uncontested Central Outposts (Holes)
        for r in w_pawn_ranks[c]:
            has_support = any(
                0 <= ac < 8 and any(wr >= r for wr in w_pawn_ranks[ac])
                for ac in (c - 1, c + 1)
            )
            stop_r = r - 1
            if not has_support and stop_r >= 0:
                stop_attacked = any(
                    0 <= ac < 8 and stop_r - 1 >= 0 and b[stop_r - 1][ac] == "p"
                    for ac in (c - 1, c + 1)
                )
                if stop_attacked:
                    sc -= (18 if b_pawns[c] == 0 else 10)
                    if 2 <= c <= 5 and 3 <= stop_r <= 4:
                        if b[stop_r][c] == "n": sc -= 24
                        elif b[stop_r][c] == "b": sc -= 14

        for r in b_pawn_ranks[c]:
            has_support = any(
                0 <= ac < 8 and any(br <= r for br in b_pawn_ranks[ac])
                for ac in (c - 1, c + 1)
            )
            stop_r = r + 1
            if not has_support and stop_r < 8:
                stop_attacked = any(
                    0 <= ac < 8 and stop_r + 1 < 8 and b[stop_r + 1][ac] == "P"
                    for ac in (c - 1, c + 1)
                )
                if stop_attacked:
                    sc += (18 if w_pawns[c] == 0 else 10)
                    if 2 <= c <= 5 and 3 <= stop_r <= 4:
                        if b[stop_r][c] == "N": sc += 26
                        elif b[stop_r][c] == "B": sc += 16

    # 3. King Pawn Shield & Central King Safety
    if wk_pos:
        kr, kc = wk_pos
        if kr == 7 and kc >= 6:
            for sc_c in (5, 6, 7):
                if b[6][sc_c] == "P": sc += 12
                elif b[5][sc_c] == "P": sc += 6
                else: sc -= 12
        elif kr == 7 and kc <= 2:
            for sc_c in (0, 1, 2):
                if b[6][sc_c] == "P": sc += 12
                elif b[5][sc_c] == "P": sc += 6
                else: sc -= 12
        elif kr == 7 and kc in (3, 4) and w_undeveloped <= 1:
            sc -= 22

    if bk_pos:
        kr, kc = bk_pos
        if kr == 0 and kc >= 6:
            for sc_c in (5, 6, 7):
                if b[1][sc_c] == "p": sc -= 12
                elif b[2][sc_c] == "p": sc -= 6
                else: sc += 12
        elif kr == 0 and kc <= 2:
            for sc_c in (0, 1, 2):
                if b[1][sc_c] == "p": sc -= 12
                elif b[2][sc_c] == "p": sc -= 6
                else: sc += 12
        elif kr == 0 and kc in (3, 4) and b_undeveloped <= 1:
            sc += 22

    # 4. Rooks on Open / Semi-Open Files & Connected Rooks
    for rr, rc in w_rooks:
        if w_pawns[rc] == 0:
            sc += 14 if b_pawns[rc] == 0 else 8
        if rr == 0 or rr == 1:
            sc += 14
    for rr, rc in b_rooks:
        if b_pawns[rc] == 0:
            sc -= 14 if w_pawns[rc] == 0 else 8
        if rr == 7 or rr == 6:
            sc -= 14
    if len(w_rooks) == 2 and w_rooks[0][0] == w_rooks[1][0]:
        c1, c2 = sorted([w_rooks[0][1], w_rooks[1][1]])
        if all(b[w_rooks[0][0]][cc] == "." for cc in range(c1 + 1, c2)):
            sc += 10
    if len(b_rooks) == 2 and b_rooks[0][0] == b_rooks[1][0]:
        c1, c2 = sorted([b_rooks[0][1], b_rooks[1][1]])
        if all(b[b_rooks[0][0]][cc] == "." for cc in range(c1 + 1, c2)):
            sc -= 10


    # 5. Pawn fork & double-attack recognition (prevents walking into pawn forks & finds winning pushes)
    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == "P" and r > 0:
                targets = []
                for dc in (-1, 1):
                    nc = c + dc
                    if 0 <= nc < 8 and b[r - 1][nc] in ("n", "b", "r", "q"):
                        targets.append(b[r - 1][nc])
                if len(targets) >= 2:
                    defended = (r < 7 and ((c > 0 and b[r + 1][c - 1] == "P") or (c < 7 and b[r + 1][c + 1] == "P")))
                    sc += 145 if defended else 95
                elif len(targets) == 1:
                    sc += 22
            elif p == "p" and r < 7:
                targets = []
                for dc in (-1, 1):
                    nc = c + dc
                    if 0 <= nc < 8 and b[r + 1][nc] in ("N", "B", "R", "Q"):
                        targets.append(b[r + 1][nc])
                if len(targets) >= 2:
                    defended = (r > 0 and ((c > 0 and b[r - 1][c - 1] == "p") or (c < 7 and b[r - 1][c + 1] == "p")))
                    sc -= 145 if defended else 95
                elif len(targets) == 1:
                    sc -= 22


    # 6. Knight forks, double attacks & discovered-attack alignment
    _VAL = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 10}
    _N_DIRS = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
    _B_DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
    _R_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))

    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == ".":
                continue
            is_w = p.isupper()
            pt = p.upper()
            if pt == "N":
                hi_targets = 0
                for dr, dc in _N_DIRS:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        tp = b[nr][nc]
                        if tp != "." and tp.isupper() != is_w and _VAL[tp.upper()] >= 5:
                            hi_targets += 1
                if hi_targets >= 2:
                    sc += 110 if is_w else -110
            elif pt in ("B", "R", "Q"):
                dirs = _B_DIRS if pt == "B" else (_R_DIRS if pt == "R" else _B_DIRS + _R_DIRS)
                hi_targets = 0
                for dr, dc in dirs:
                    nr, nc = r + dr, c + dc
                    blockers = 0
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        tp = b[nr][nc]
                        if tp != ".":
                            if blockers == 0:
                                if tp.isupper() != is_w:
                                    if _VAL[tp.upper()] > _VAL[pt] or tp.upper() == "K":
                                        hi_targets += 1
                                    break
                                else:
                                    blockers = 1
                            else:
                                # Discovered-attack X-ray: friendly blocker between slider and enemy K/Q
                                if tp.isupper() != is_w and tp.upper() in ("K", "Q"):
                                    sc += 28 if is_w else -28
                                break
                        nr += dr
                        nc += dc
                if hi_targets >= 2:
                    sc += 95 if is_w else -95


    # 7. Incoming Mate-Threat (King-Zone Convergence + Back-Rank Trap), Absolute Pins & Trapped Pieces
    w_k_attacks = [[0] * 8 for _ in range(8)]
    b_k_attacks = [[0] * 8 for _ in range(8)]
    w_q_zone = set()
    b_q_zone = set()

    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == ".":
                continue
            is_w = p.isupper()
            pt = p.upper()
            atk_grid = w_k_attacks if is_w else b_k_attacks
            q_set = w_q_zone if is_w else b_q_zone

            if pt == "P":
                nr = r - 1 if is_w else r + 1
                if 0 <= nr < 8:
                    for dc in (-1, 1):
                        if 0 <= c + dc < 8:
                            atk_grid[nr][c + dc] += 1
            elif pt == "N":
                for dr, dc in _N_DIRS:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        atk_grid[nr][nc] += 1
            elif pt in ("B", "R", "Q"):
                dirs = _B_DIRS if pt == "B" else (_R_DIRS if pt == "R" else _B_DIRS + _R_DIRS)
                for dr, dc in dirs:
                    nr, nc = r + dr, c + dc
                    pinned_rc = None
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        tp = b[nr][nc]
                        if pinned_rc is None:
                            atk_grid[nr][nc] += 1
                            if pt == "Q":
                                q_set.add((nr, nc))
                            if tp != ".":
                                if tp.isupper() != is_w and tp.upper() != "K":
                                    pinned_rc = (nr, nc, tp.upper())
                                else:
                                    break
                        else:
                            # Absolute pin against enemy King
                            if tp != "." and tp.isupper() != is_w and tp.upper() == "K":
                                pen_val = 55 if pinned_rc[2] == "Q" else (40 if pinned_rc[2] == "R" else 28)
                                sc += pen_val if is_w else -pen_val
                            break
                        nr += dr
                        nc += dc

    # Evaluate King-zone mate threats & back-rank vulnerability
    for side_w, kpos, opp_atk, opp_q in ((True, wk_pos, b_k_attacks, b_q_zone), (False, bk_pos, w_k_attacks, w_q_zone)):
        if not kpos:
            continue
        kr, kc = kpos
        zone_hits = 0
        q_converge = 0
        luft_squares = 0
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = kr + dr, kc + dc
                if 0 <= nr < 8 and 0 <= nc < 8:
                    tp = b[nr][nc]
                    if tp == "." or (tp.isupper() != side_w):
                        if opp_atk[nr][nc] == 0:
                            luft_squares += 1
                    if opp_atk[nr][nc] > 0:
                        zone_hits += opp_atk[nr][nc]
                        if (nr, nc) in opp_q and opp_atk[nr][nc] >= 2:
                            q_converge += 1
        danger = 0
        if q_converge >= 1:
            danger += 135 * q_converge
        elif zone_hits >= 3:
            danger += 22 * (zone_hits - 2)
        if luft_squares == 0 and ((side_w and kr == 7) or ((not side_w) and kr == 0)):
            danger += 35
        sc += -danger if side_w else danger

    # Trapped edge Bishops (e.g. Bxh2 / Bxa7 trapped by g3 / b6)
    if b[6][7] == "b" and b[5][6] == "P": sc += 140
    if b[6][0] == "b" and b[5][1] == "P": sc += 140
    if b[1][7] == "B" and b[2][6] == "p": sc -= 140
    if b[1][0] == "B" and b[2][1] == "p": sc -= 140

    return sc

def eval_tactical_board(b) -> int:
    sc = 0
    wp_files, bp_files = [0] * 8, [0] * 8
    wp_list, bp_list = [], []
    wb = bb = wn = bn = non_pawns = 0
    w_rooks, b_rooks = [], []
    w_dev_minors = b_dev_minors = 0
    wk_pos, bk_pos = (7, 4), (0, 4)

    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == ".":
                continue
            sc += PIECE_VALS.get(p, 0)
            if p.upper() in ("N", "B", "R", "Q"):
                non_pawns += 1
            if p == "P":
                wp_files[c] += 1; wp_list.append((r, c))
                if 2 <= c <= 5 and r <= 4: sc += (5 - r) * 10
                if (r, c) == (5, 4) and b[6][3] != "P" and b[4][2] != "P": sc += 7
                if (r, c) == (4, 2) and b[4][3] == "P": sc += 10
                if r == 6 and c in (3, 4) and b[5][c] != ".": sc -= 22
            elif p == "p":
                bp_files[c] += 1; bp_list.append((r, c))
                if 2 <= c <= 5 and r >= 3: sc -= (r - 2) * 10
                if (r, c) == (2, 4) and b[1][3] != "p" and b[3][2] != "p": sc -= 7
                if (r, c) == (3, 2) and b[3][3] == "p": sc -= 10
                if r == 1 and c in (3, 4) and b[2][c] != ".": sc += 22
            elif p == "N":
                wn += 1
                if r == 7 and c in (1, 6): sc -= 20
                else:
                    w_dev_minors += 1
                    if c in (0, 7): sc -= 18
                    elif 2 <= r <= 5 and 2 <= c <= 5: sc += 24
                    if (r, c) == (5, 2) and b[6][2] == "P" and b[6][3] != "P": sc -= 28
                    if (r, c) == (6, 3) and b[6][3] != "P" and b[4][2] != "P": sc += 9
                for dr, dc in CHESS_DIRS["N"]:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        t = b[nr][nc]
                        if t == "." or t.islower(): sc += 3
                        if t in ("r", "q", "k"): sc += 24
            elif p == "n":
                bn += 1
                if r == 0 and c in (1, 6): sc += 20
                else:
                    b_dev_minors += 1
                    if c in (0, 7): sc += 18
                    elif 2 <= r <= 5 and 2 <= c <= 5: sc -= 24
                    if (r, c) == (2, 2) and b[1][2] == "p" and b[1][3] != "p": sc += 28
                    if (r, c) == (1, 3) and b[1][3] != "p" and b[3][2] != "p": sc -= 9
                for dr, dc in CHESS_DIRS["N"]:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        t = b[nr][nc]
                        if t == "." or t.isupper(): sc -= 3
                        if t in ("R", "Q", "K"): sc -= 24
            elif p == "B":
                wb += 1
                if r == 7 and c in (2, 5): sc -= 20
                else:
                    w_dev_minors += 1
                    if 2 <= r <= 5 and 1 <= c <= 6: sc += 14
                if (r, c) == (6, 6) and b[6][5] == "P" and b[4][4] == "P":
                    sc -= 22 if b[5][3] == "P" else 14
                elif (r, c) == (6, 1) and b[6][2] == "P" and b[4][3] == "P":
                    sc -= 22 if b[5][4] == "P" else 14
                for dr, dc in CHESS_DIRS["B"]:
                    nr, nc = r + dr, c + dc
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        t = b[nr][nc]
                        if t == ".": sc += 3
                        else:
                            if t.islower(): sc += 5
                            break
                        nr += dr; nc += dc
            elif p == "b":
                bb += 1
                if r == 0 and c in (2, 5): sc += 20
                else:
                    b_dev_minors += 1
                    if 2 <= r <= 5 and 1 <= c <= 6: sc -= 14
                if (r, c) == (1, 6) and b[1][5] == "p" and b[3][4] == "p":
                    sc += 22 if b[2][3] == "p" else 14
                elif (r, c) == (1, 1) and b[1][2] == "p" and b[3][3] == "p":
                    sc += 22 if b[2][4] == "p" else 14
                for dr, dc in CHESS_DIRS["B"]:
                    nr, nc = r + dr, c + dc
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        t = b[nr][nc]
                        if t == ".": sc -= 3
                        else:
                            if t.isupper(): sc -= 5
                            break
                        nr += dr; nc += dc
            elif p == "R":
                w_rooks.append((r, c))
                if r == 1:
                    sc += 38 + sum(8 for cc in range(8) if b[1][cc] == "p")
            elif p == "r":
                b_rooks.append((r, c))
                if r == 6:
                    sc -= 38 + sum(8 for cc in range(8) if b[6][cc] == "P")
            elif p == "Q" and r < 6 and w_dev_minors < 2:
                sc -= 35
            elif p == "q" and r > 1 and b_dev_minors < 2:
                sc += 35
            elif p == "K": wk_pos = (r, c)
            elif p == "k": bk_pos = (r, c)

    mg = min(1.0, non_pawns / 12.0)
    eg = 1.0 - mg
    wkr, wkc = wk_pos
    bkr, bkc = bk_pos
    if wkr == 7 and wkc in (6, 7, 2):
        sc += int(38 * mg)
        shield_c = 6 if wkc == 7 else wkc
        for dc in (-1, 0, 1):
            if 0 <= shield_c + dc < 8 and b[6][shield_c + dc] != "P": sc -= int(32 * mg)
    elif (wkr, wkc) != (7, 4): sc -= int(50 * mg)
    if bkr == 0 and bkc in (6, 7, 2):
        sc -= int(38 * mg)
        shield_c = 6 if bkc == 7 else bkc
        for dc in (-1, 0, 1):
            if 0 <= shield_c + dc < 8 and b[1][shield_c + dc] != "p": sc += int(32 * mg)
    elif (bkr, bkc) != (0, 4): sc += int(50 * mg)

    atk_w = atk_b = 0
    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p in ("Q", "R", "B", "N") and abs(r - bkr) <= 2 and abs(c - bkc) <= 2:
                atk_w += (45 if p == "Q" else 25)
            elif p in ("q", "r", "b", "n") and abs(r - wkr) <= 2 and abs(c - wkc) <= 2:
                atk_b += (45 if p == "q" else 25)
    sc += int((atk_w - atk_b) * mg)

    if wb >= 2: sc += 32
    if bb >= 2: sc -= 32

    # General color-complex "bad bishop" evaluation (pawns on same color as bishop)
    w_bishops = [(r, c) for r in range(8) for c in range(8) if b[r][c] == "B"]
    b_bishops = [(r, c) for r in range(8) for c in range(8) if b[r][c] == "b"]

    for br, bc in w_bishops:
        b_col = (br + bc) & 1
        same_col_pawns = 0
        central_same_col = 0
        blocked_same_col = 0
        for pr, pc in wp_list:
            if ((pr + pc) & 1) == b_col:
                same_col_pawns += 1
                if 2 <= pc <= 5:
                    central_same_col += 1
                    if pr > 0 and b[pr - 1][pc] != ".":
                        blocked_same_col += 1
        if same_col_pawns >= 4 or (central_same_col >= 2 and blocked_same_col >= 1):
            pen = max(0, same_col_pawns - 3) * 5 + blocked_same_col * 6
            sc -= min(28, pen)

    for br, bc in b_bishops:
        b_col = (br + bc) & 1
        same_col_pawns = 0
        central_same_col = 0
        blocked_same_col = 0
        for pr, pc in bp_list:
            if ((pr + pc) & 1) == b_col:
                same_col_pawns += 1
                if 2 <= pc <= 5:
                    central_same_col += 1
                    if pr < 7 and b[pr + 1][pc] != ".":
                        blocked_same_col += 1
        if same_col_pawns >= 4 or (central_same_col >= 2 and blocked_same_col >= 1):
            pen = max(0, same_col_pawns - 3) * 5 + blocked_same_col * 6
            sc += min(28, pen)
    for c in range(8):
        if wp_files[c] > 1: sc -= 16 * (wp_files[c] - 1)
        if bp_files[c] > 1: sc += 16 * (bp_files[c] - 1)

    if len(w_rooks) == 2 and (w_rooks[0][0] == w_rooks[1][0] or w_rooks[0][1] == w_rooks[1][1]):
        r1, c1 = w_rooks[0]; r2, c2 = w_rooks[1]
        if r1 == r2 and all(b[r1][cc] == "." for cc in range(min(c1, c2) + 1, max(c1, c2))):
            sc += 22
        elif c1 == c2 and all(b[rr][c1] == "." for rr in range(min(r1, r2) + 1, max(r1, r2))):
            sc += 24
    if len(b_rooks) == 2 and (b_rooks[0][0] == b_rooks[1][0] or b_rooks[0][1] == b_rooks[1][1]):
        r1, c1 = b_rooks[0]; r2, c2 = b_rooks[1]
        if r1 == r2 and all(b[r1][cc] == "." for cc in range(min(c1, c2) + 1, max(c1, c2))):
            sc -= 22
        elif c1 == c2 and all(b[rr][c1] == "." for rr in range(min(r1, r2) + 1, max(r1, r2))):
            sc -= 24

    for _, rc in w_rooks:
        if wp_files[rc] == 0: sc += 24 if bp_files[rc] == 0 else 14
    for _, rc in b_rooks:
        if bp_files[rc] == 0: sc -= 24 if wp_files[rc] == 0 else 14
    for r, c in wp_list:
        if not any(br < r and abs(bc - c) <= 1 for br, bc in bp_list):
            sc += int((20 + (7 - r) * 16) * (0.6 + 0.8 * eg))
    w_center = 7.0 - (abs(wkr - 3.5) + abs(wkc - 3.5))
    b_center = 7.0 - (abs(bkr - 3.5) + abs(bkc - 3.5))
    sc += int((w_center - b_center) * 9 * eg)

    for r, c in wp_list:
        if not any(br < r and abs(bc - c) <= 1 for br, bc in bp_list):
            sc += int((20 + (7 - r) * 16) * (0.6 + 0.8 * eg))
            k_dist = max(abs(wkr - r), abs(wkc - c))
            sc += int(max(0, 5 - k_dist) * 5 * eg)
    for r, c in bp_list:
        if not any(br > r and abs(bc - c) <= 1 for br, bc in wp_list):
            sc -= int((20 + r * 16) * (0.6 + 0.8 * eg))
            k_dist = max(abs(bkr - r), abs(bkc - c))
            sc -= int(max(0, 5 - k_dist) * 5 * eg)
    return sc + eval_solid_structure(b) + eval_center_structure_aims(b, True) + (38 if (b[4][2] == 'n' and b[1][2] == 'p' and b[6][1] == 'P') else 0) - (24 if (b[3][0] == 'n' and b[3][2] == 'p') else 0) + (20 if (b[4][3] == 'P' and b[4][4] == 'P' and b[3][4] != 'p' and b[3][2] == 'p' and b[2][3] == 'p') else 0) + (18 if (b[2][4] == 'b' and (b[6][3] == 'P' or b[4][3] == 'P') and b[5][2] == 'P') else 0) - (18 if (b[5][4] == 'B' and (b[1][3] == 'p' or b[3][3] == 'p') and b[2][2] == 'p') else 0)

import os
import subprocess
import sys
import time



import re as _re


def filter_book_by_theme(raw_text: str, theme: str, cur_rows: str = "") -> str:
    t = str(theme or "").strip().lower()
    if not t or t in ("all", "any", "none", "default"):
        return raw_text
    kept = []
    cur_header = ""
    for line in str(raw_text).splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            cur_header = s.lower()
            if t in cur_header:
                kept.append(line)
            continue
        if t in s.lower() or t in cur_header:
            if t == 'sicilian' and not s.lower().startswith('e2e4 c7c5'):
                continue
            kept.append(line)
    return "\n".join(kept) if kept else raw_text

def get_opening_repertoire_targets(current_fen: str, book_file: str = "main_lines.txt", book_lines: str = "e2e4 e7e5 g1f3 b8c6 f1c4 | e2e4 c7c5 g1f3 d7d6 d2d4 | d2d4 d7d5 c2c4 e7e6 | d2d4 g8f6 c2c4 g7g6"):
    b, turn, cr, _ = parse_fen(current_fen)
    cur_rows = board_to_fen_rows(b)
    if cur_rows == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR":
        set_state_raw("chess_opening_plan", "")
    raw = open(book_file, encoding="utf-8").read() if (book_file and os.path.exists(book_file)) else (open("main_lines.txt", encoding="utf-8").read() if os.path.exists("main_lines.txt") else book_lines)
    raw = filter_book_by_theme(raw, get_state_raw("chess_opening_theme", ""), cur_rows)
    uci_re = _re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    lines = []
    line_themes = {}
    for line in str(raw).replace("\n", "|").split("|"):
        code_part, _, comment_part = line.partition("#")
        line = code_part.strip()
        if not line:
            continue
        mvs = [t.strip().lower() for t in line.split() if uci_re.match(t.strip().lower())]
        if not mvs:
            continue
        m_str = " ".join(mvs)
        if "plan:" in comment_part.lower():
            p_raw = comment_part.lower().split("plan:", 1)[1].split("#")[0]
            variants = [[t.strip() for t in v.split(",") if t.strip()] for v in p_raw.split("|") if v.strip()]
            if variants:
                line_themes[m_str] = variants
        sb, st, sc = parse_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")[:3]
        states = [(board_to_fen_rows(sb), sb)]
        for mv in mvs:
            m_tup = (8 - int(mv[1]), ord(mv[0]) - 97, 8 - int(mv[3]), ord(mv[2]) - 97)
            sb = step_board(sb, m_tup)
            if len(mv) == 5:
                sb[m_tup[2]][m_tup[3]] = mv[4].upper() if st == "w" else mv[4]
            st = "b" if st == "w" else "w"
            states.append((board_to_fen_rows(sb), [r[:] for r in sb]))
        lines.append((" ".join(mvs), states))

    if not lines:
        return set(), None

    chosen_plan = get_state_raw("chess_opening_plan", "")
    exact_next_rows = set()
    active_line = None

    matching_lines = []
    for line_str, states in lines:
        for idx, (r_str, _) in enumerate(states):
            if r_str == cur_rows and idx + 1 < len(states):
                exact_next_rows.add(states[idx + 1][0])
                matching_lines.append((line_str, states))
                if chosen_plan and chosen_plan == line_str:
                    active_line = (line_str, states)

    if active_line is None and chosen_plan:
        for line_str, states in lines:
            if line_str == chosen_plan:
                active_line = (line_str, states)
                break

    recent_plans = get_state_json("chess_recent_openings", [])
    if not isinstance(recent_plans, list):
        recent_plans = []

    if active_line is None:
        cand_pool = matching_lines if matching_lines else lines
        scored_lines = []
        for line_str, states in cand_pool:
            target_bd = states[min(len(states) - 1, 6)][1]
            overlap = sum(
                1 for r in range(8) for c in range(8)
                if b[r][c] != "." and b[r][c] == target_bd[r][c]
            )
            recency_pen = 10 if line_str in recent_plans[-6:] else 0
            scored_lines.append((overlap - recency_pen, line_str, states))
        max_sc = max(item[0] for item in scored_lines)
        top_lines = [(ls, st) for sc_val, ls, st in scored_lines if sc_val == max_sc]
        import random as _rnd
        active_line = _rnd.choice(top_lines)
        chosen_plan = active_line[0]

    if chosen_plan:
        set_state_raw("chess_opening_plan", chosen_plan)
        variants = line_themes.get(chosen_plan, [])
        existing_th = get_state_json("chess_active_themes", [])
        if variants:
            if existing_th in variants and cur_rows != "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR":
                chosen_variants = existing_th
            else:
                last_th = get_state_json("chess_last_plan_variant", [])
                pool = [v for v in variants if v != last_th] or variants
                import random as _rnd
                chosen_variants = _rnd.choice(pool)
                set_state_json("chess_last_plan_variant", chosen_variants)
            set_state_json("chess_active_themes", chosen_variants)
        else:
            set_state_json("chess_active_themes", [])
        if not recent_plans or recent_plans[-1] != chosen_plan:
            recent_plans.append(chosen_plan)
            set_state_json("chess_recent_openings", recent_plans[-6:])

    # All future position rows in the repertoire for transposition detection
    all_book_rows = set()
    for _, states in lines:
        for r_str, _ in states:
            all_book_rows.add(r_str)

    target_bd = active_line[1][-1][1]
    return all_book_rows, target_bd




def eval_center_structure_aims(bd, wt: bool) -> int:
    # Classify central pawn structure (files c=2, d=3, e=4, f=5)
    w_d = any(bd[r][3] == "P" for r in range(2, 7))
    b_d = any(bd[r][3] == "p" for r in range(1, 6))
    w_e = any(bd[r][4] == "P" for r in range(2, 7))
    b_e = any(bd[r][4] == "p" for r in range(1, 6))
    w_c = any(bd[r][2] == "P" for r in range(2, 7))
    b_c = any(bd[r][2] == "p" for r in range(1, 6))

    # Locked center: blocked d4/d5 or e4/e5 pawn rams (only truly locked if no uncontested d-file outpost hole exists)
    has_d_hole = (bd[3][4] == "p" and bd[2][3] == "p" and not b_c) or (bd[4][4] == "P" and bd[5][3] == "P" and not w_c)
    locked = ((bd[4][3] == "P" and bd[3][3] == "p") or (bd[4][4] == "P" and bd[3][4] == "p")) and not has_d_hole
    # Open center: at least one central file (d or e) has zero pawns
    open_d = (not w_d and not b_d)
    open_e = (not w_e and not b_e)

    sc = 0
    if locked:
        # Locked center rewards flank breaks (f4/f5 or a4/b4/c5) and knight outposts/reroutes
        if bd[4][5] == "P" or bd[3][5] == "P": sc += 14
        if bd[3][5] == "p" or bd[4][5] == "p": sc -= 14
        if bd[4][1] == "P" or bd[4][0] == "P": sc += 9
        if bd[3][1] == "p" or bd[3][0] == "p": sc -= 9
        # Knights thrive in locked centers
        w_n = sum(1 for r in range(8) for c in range(8) if bd[r][c] == "N")
        b_n = sum(1 for r in range(8) for c in range(8) if bd[r][c] == "n")
        sc += (w_n - b_n) * 10
    elif open_d or open_e:
        # Open center rewards bishop pair, centralized pieces, and rooks on open d/e files
        w_b = sum(1 for r in range(8) for c in range(8) if bd[r][c] == "B")
        b_b = sum(1 for r in range(8) for c in range(8) if bd[r][c] == "b")
        if w_b >= 2: sc += 18
        if b_b >= 2: sc -= 18
        for r in range(8):
            if open_d:
                if bd[r][3] == "R": sc += 15
                elif bd[r][3] == "r": sc -= 15
            if open_e:
                if bd[r][4] == "R": sc += 15
                elif bd[r][4] == "r": sc -= 15
    else:
        # Semi-open tension (e.g. Ruy Lopez d4 vs e5/d6): reward strong bishop diagonals & central control
        if bd[5][1] == "B" or bd[6][2] == "B": sc += 10
        if bd[2][1] == "b" or bd[1][2] == "b": sc -= 10

    # 3b. Ruy Lopez / Spanish Structure (White e4 + c3 vs Black e5 + d6)
    if bd[4][4] == "P" and bd[3][4] == "p" and (bd[5][2] == "P" or bd[4][2] == "P"):
        # Spanish Bishop preserved on b3 or c2 (extra bonus for tucking Bc2 when Black plays ...Na5)
        if bd[6][2] == "B":
            sc += 34 if bd[3][0] == "n" else 22
        elif bd[5][1] == "B":
            sc += 2 if bd[3][0] == "n" else 16
        # Penalize premature Ng5 before d4 is played if Black can kick with ...h6
        if bd[3][6] == "N" and bd[4][3] != "P" and bd[1][7] == "p":
            sc -= 38
        # Classic Spanish Knight maneuver: Nb1 -> Nd2 -> Nf1 -> Ng3 / Ne3
        if bd[6][3] == "N" or bd[7][5] == "N":
            sc += 8
        elif bd[5][6] == "N" or bd[5][4] == "N":
            sc += 14
        # Central d4 duo, solid d3 slow-build setup, or locked d5 wedge
        if bd[4][3] == "P":
            sc += 12
        elif bd[5][3] == "P":
            sc += 18
            if bd[4][0] == "P" and bd[3][1] == "p": sc += 10  # Thematic a4 undermine vs ...b5/...Bc5
        elif bd[3][3] == "P":
            sc += 14
            if bd[4][2] == "P" or bd[3][2] == "P": sc += 10
            if bd[3][5] == "p" or bd[4][5] == "p": sc -= 14
        # Black counterplay: ...c5 break or ...b5 queenside space
        if bd[3][2] == "p" or bd[4][3] == "p":
            sc -= 12
        if bd[3][1] == "p":
            sc -= 7

    # 4. Sicilian-specific pawn structure recognition
    if (not b_c) and (not w_d) and w_e:
        for r in range(8):
            if bd[r][3] == "R": sc += 12
            if bd[r][2] == "r": sc -= 12
        # Harmonious Be2 / Bf3 development in Open Sicilian
        if bd[6][4] == "B":
            sc += 14
        # Boleslavsky / Najdorf / Sveshnikov d5 hole (Black pawns on d6 + e5)
        if bd[2][3] == "p" and bd[3][4] == "p":
            if bd[3][3] == "N" or bd[3][3] == "B": sc += 16
            if bd[2][4] == "B" or bd[3][5] == "B": sc += 10
        # Scheveningen / Kan / Taimanov / Hedgehog small center (Black e6 + d6)
        if bd[2][3] == "p" and bd[2][4] == "p":
            if bd[4][5] == "P" or bd[3][5] == "P": sc += 14
            if bd[3][1] == "p" or bd[4][1] == "p": sc -= 12
            if bd[2][1] == "p" and bd[1][1] == "b": sc -= 10  # Black coiled Hedgehog ...b6 + ...Bb7
        # Penalize premature e5 push against d6+e6 (surrenders d5 outpost & dark squares)
        if bd[3][4] == "P" and (bd[2][3] == "p" or bd[2][4] == "p") and bd[3][3] != "P" and bd[4][3] != "P":
            sc -= 42
        # Classical Dragon (White e4 vs Black d6 + g6 + Bg7): reroute Be2-f3 & push g4, avoid exposed Bc4
        if bd[2][3] == "p" and bd[2][6] == "p" and bd[1][6] == "b":
            if bd[5][5] == "B": sc += 28
            if bd[4][6] == "P": sc += 16
            if bd[4][2] == "B": sc -= 68
    # 4b. Maroczy Bind / Hedgehog (White c4 + e4, or transformed d5 + e4 wedge vs Black traded c-pawn)
    if bd[4][4] == "P" and (not b_c) and (bd[4][2] == "P" or (bd[3][3] == "P" and bd[2][3] == "p")):
        sc += 20
        if bd[3][3] == "N": sc += 32
        elif bd[3][3] == "B": sc += 18
        elif bd[3][3] == "P" and bd[2][3] == "p": sc += 24  # Transformed d5 pawn wedge cramping d6/c6
        if bd[5][2] == "N": sc += 10
        if bd[5][4] == "B" or bd[6][4] == "B": sc += 8
        for r in range(8):
            if bd[r][3] == "R": sc += 12
            if bd[r][2] == "R": sc += 10
        if bd[3][4] == "p" and bd[2][3] == "p":
            sc += 30
        if bd[3][1] == "p" or bd[4][1] == "p": sc -= 14
        if bd[3][3] == "p" and (not b_d): sc -= 16
    # 4c. Sveshnikov Caruana Wedge (White c4 + d5 vs Black d6 + e5/e4, both c-pawns/e-pawns traded)
    if bd[4][2] == "P" and bd[3][3] == "P" and bd[2][3] == "p" and (not b_c) and (not w_e):
        sc += 16                                          # White queenside majority & cramping d5 wedge
        if bd[5][3] == "B": sc += 8                       # Harmonious Bd3 diagonal
        if bd[4][1] == "P" or bd[3][1] == "P" or bd[3][2] == "P":
            sc += 14                                      # White thematic b4-c5 queenside majority roll
        if bd[3][5] == "p" or bd[4][5] == "p":
            sc -= 28                                      # Black thematic ...f5-f4 kingside counter-storm
        if bd[2][6] == "n":
            sc -= 8                                       # Black ...Ng6 eyeing f4/h4
        if bd[3][6] == "b":
            sc -= 10                                      # Black thematic ...Bg5 trading bad dark-squared bishop

    # 5. Caro-Kann pawn structure recognition (Black c6/c5 + e6 pyramid vs White d4/e5 or Panov IQP)
    if bd[2][4] == "p" and (bd[2][2] == "p" or bd[3][2] == "p"):
        # Advance Caro-Kann (White d4 + e5 vs Black d5 + e6)
        if bd[4][3] == "P" and bd[3][4] == "P" and bd[3][3] == "p":
            if bd[5][2] == "P": sc += 11                      # White solid c3 support for d4
            if bd[4][5] == "P" or bd[3][5] == "P": sc += 14  # White f4-f5 kingside expansion
            if bd[3][2] == "p" or bd[4][3] == "p": sc -= 18  # Black thematic ...c5 break
            if bd[3][1] == "b" or bd[4][6] == "b": sc -= 12  # Black active light-squared bishop outside chain
            # Tal / Bayonet Attack (White g4 + h4 vs Black Bg6): reward White h4-h5 & Black ...h6/...h5 luft
            if bd[2][6] == "b":
                if bd[4][6] == "P" and bd[4][7] == "P":
                    sc += 18
                    if bd[1][7] == "p":
                        sc += 28  # Bg6 trapped if h7 hasn't created luft!
        # Classical / Panov (White d4 without e5, d-file semi-open)
        elif bd[4][3] == "P" and (not w_e) and (not b_d):
            if bd[3][4] == "N": sc += 14  # White e5 outpost
            if bd[3][3] == "n": sc -= 15  # Black d5 IQP blockade
            if bd[4][5] == "P": sc += 10  # White f4 kingside support
    # 6. French Defense pawn structure recognition (Black e6 + d5 chain or Open Tarrasch IQP on d5)
    if bd[2][4] == "p" and (not b_c):
        # Closed French Chain (White d4 + e5 vs Black d5 + e6)
        if bd[4][3] == "P" and bd[3][4] == "P" and bd[3][3] == "p":
            if bd[5][2] == "P":
                sc += 11                                  # White solid c3 chain base
                if bd[6][4] == "N" and bd[6][5] == "P":
                    sc += 18                              # Thematic Tarrasch Ne2 keeping f2-f4 free
            if bd[4][5] == "P" or bd[3][5] == "P": sc += 13  # White f4-f5 kingside expansion
            if bd[3][2] == "p" or bd[4][3] == "p": sc -= 15  # Black thematic ...c5 chain break
            if bd[2][5] == "p" or bd[3][4] == "p": sc -= 13  # Black thematic ...f6 head break
        # Open Tarrasch (Black isolated d5 pawn, no c- or e-pawns on adjacent files)
        elif bd[3][3] == "p" and (not w_d) and (not b_e):
            if bd[4][3] == "N": sc += 16                  # White d4 IQP blockade
            if bd[4][2] == "p": sc -= 11                  # Black active ...c4 / piece pressure

    # 7. Slav / Semi-Slav & Chebanenko structure
    if bd[4][3] == "P" and bd[2][2] == "p":
        # 7a. Standard / Chebanenko 5.e3 b5 (White d4 + c4 vs Black d5 + c6)
        if bd[4][2] == "P" and bd[3][3] == "p":
            if bd[4][4] == "P": sc += 14                      # White thematic e4 central expansion
            if bd[3][4] == "N": sc += 12                      # White e5 knight outpost
            if bd[3][1] == "p" or bd[4][1] == "p": sc -= 13   # Black queenside ...b5 expansion
            if bd[3][1] == "b" or bd[4][6] == "b": sc -= 10   # Black active light-squared bishop outside chain
        # 7b. Chebanenko 5.c5 Clamp (White d4 + c5 vs Black d5 + c6)
        elif bd[3][2] == "P" and bd[3][3] == "p":
            sc += 12                                          # White queenside space clamp
            if bd[4][5] == "B": sc += 14                      # White thematic Bf4 preventing ...e5
            if bd[3][4] == "p" or bd[4][3] == "p": sc -= 18   # Black thematic ...e5 central counter-break
            if bd[2][1] == "p" or bd[3][2] == "p": sc -= 15   # Black thematic ...b6 queenside undermine
        # 7c. Classical Main-Line Slav 4...dxc4 (White d4 vs Black c6 + ...Bf5, d5 traded)
        elif (not b_d) and bd[4][6] == "b":
            if bd[3][4] == "N": sc += 14                      # White thematic Ne5 outpost
            if bd[4][4] == "P": sc += 16                      # White thematic e4 center expansion
            if bd[2][4] == "p": sc -= 11                      # Black solid ...e6 light-square structure
            if bd[4][1] == "b": sc -= 12                      # Black ...Bb4 pin clamping e4
    # 7d. Nimzo-Indian, Ragozin & Carlsbad QGD Structures
    # Nimzo Rubinstein / Huebner (White doubled c3+c4 pawns + d4 vs Black e6 + d5/d6)
    if bd[5][2] == "P" and bd[4][2] == "P" and bd[4][3] == "P" and bd[2][4] == "p":
        sc += 10                                          # Compensating central pawn mass (c3+c4+d4)
        if bd[5][0] == "B": sc += 16                      # Thematic Ba3 diagonal slicing across a3-f8
        if bd[4][4] == "P": sc += 18                      # Thematic e4 central steamroller
        if bd[4][4] == "n": sc -= 16                      # Black thematic ...Ne4 outpost
        if bd[2][0] == "b": sc -= 15                      # Black thematic ...Ba6 targeting weak c4 pawn
        if bd[3][0] == "n": sc -= 12                      # Black ...Na5 piling up on c4
    # Nimzo Classical (4.Qc2) & Ragozin (...Bb4 pin vs White d4+c4)
    elif bd[4][3] == "P" and bd[4][2] == "P" and bd[2][4] == "p" and (not b_c):
        if bd[5][2] == "Q" or bd[5][2] == "N": sc += 10   # Harmonious Qc2 / Nc3 control of e4
        if bd[4][4] == "P": sc += 15                      # White thematic e4 central expansion
        if bd[4][1] == "b": sc -= 12                      # Black active ...Bb4 pin on c3
        if bd[4][4] == "n": sc -= 14                      # Black ...Ne4 central outpost
        if bd[3][2] == "p" or bd[4][3] == "p": sc -= 12   # Black thematic ...c5 counter-strike
    # Carlsbad Structure (White cxd5 exd5: White c3+d4 vs Black d5+e6/c6)
    elif bd[4][3] == "P" and bd[5][2] == "P" and bd[3][3] == "p" and bd[2][4] == "p" and (not w_e):
        if bd[4][1] == "P" or bd[3][1] == "P": sc += 15   # White thematic b4-b5 minority attack
        if bd[7][1] == "R" or bd[6][1] == "R": sc += 10   # White Rb1 supporting b4-b5
        if bd[4][4] == "n": sc -= 14                      # Black ...Ne4 kingside counter-post
        if bd[3][5] == "p" or bd[4][5] == "p": sc -= 13   # Black ...f5 kingside attack

    # 8. Catalan & English Fianchetto structure (White g3 + Bg2 with c4)
    if bd[5][6] == "P" and bd[6][6] == "B" and (bd[4][2] == "P" or (not w_c)):
        sc += 11                                          # Long a1-h8 Catalan/English diagonal pressure
        if bd[4][1] == "P" or bd[3][1] == "P": sc += 11   # White queenside b4-b5 expansion
        if bd[3][3] == "N": sc += 12                      # White d5 outpost
        if bd[3][3] == "p" and (not b_d): sc -= 11        # Black central ...d5 counter-strike

    # 9. Anti-Sicilian structures (Alapin c3+d4 & Closed Sicilian / KIA d3+g3+Bg2+f4)
    if b_c and w_e:
        # Alapin (White c3 + d4 central duo vs Black c5)
        if bd[5][2] == "P" and bd[4][3] == "P":
            sc += 13                                          # Strong c3+d4 center
            if bd[5][3] == "B" or bd[4][2] == "B": sc += 9    # Active light-squared bishop on d3/c4
            if bd[4][3] == "N": sc += 12                      # Blockade on d4 if Black creates IQP
        # Closed Sicilian / KIA (White d3 + g3 + Bg2 kingside attack)
        elif bd[5][3] == "P" and bd[5][6] == "P" and bd[6][6] == "B":
            if bd[4][5] == "P" or bd[3][5] == "P": sc += 15   # Thematic f4-f5 kingside storm
            if bd[5][6] == "N" or bd[4][7] == "Q": sc += 11   # Kingside piece build-up (Nf3/Qh4)
    return sc

def score_thematic_plan(bd, wt: bool, themes: list) -> int:
    if not themes:
        return 0
    bonus = 0
    for th in themes:
        if th == "f4_push":
            if wt and (bd[4][5] == "P" or bd[3][5] == "P"): bonus += 12
            elif (not wt) and (bd[3][5] == "p" or bd[4][5] == "p"): bonus += 12
        elif th == "c4_bind":
            if wt and bd[4][2] == "P" and bd[4][4] == "P": bonus += 12
            elif (not wt) and bd[3][2] == "p" and bd[3][4] == "p": bonus += 12
        elif th == "c5_break":
            if (not wt) and (bd[3][2] == "p" or bd[4][3] == "p"): bonus += 11
            elif wt and (bd[4][2] == "P" or bd[3][3] == "P"): bonus += 11
        elif th == "d4_break":
            if wt and (bd[4][3] == "P" or bd[3][4] == "P"): bonus += 11
            elif (not wt) and (bd[3][3] == "p" or bd[4][4] == "p"): bonus += 11
        elif th == "queenside_play":
            if wt and (bd[4][0] == "P" or bd[3][0] == "P" or bd[4][1] == "P" or bd[3][1] == "P"): bonus += 10
            elif (not wt) and (bd[3][0] == "p" or bd[4][0] == "p" or bd[3][1] == "p" or bd[4][1] == "p"): bonus += 10
        elif th == "kingside_reroute":
            if wt and (bd[7][5] == "N" or bd[5][6] == "N" or bd[5][6] == "Q"): bonus += 11
            elif (not wt) and (bd[0][5] == "n" or bd[2][6] == "n" or bd[2][6] == "q"): bonus += 11
        elif th == "outpost_d5":
            if wt and bd[3][3] == "N": bonus += 14
            elif (not wt) and bd[4][3] == "n": bonus += 14
        elif th == "outpost_c4":
            # Only reward c4 outpost once c-pawn has advanced (e.g. ...c5 in Chigorin) and b2 pawn cannot kick with tempo
            if wt and bd[4][2] == "N" and bd[6][2] != "P" and bd[1][1] != "p": bonus += 14
            elif (not wt) and bd[4][2] == "n" and bd[1][2] != "p" and bd[6][1] != "P": bonus += 14
    return min(26, bonus)

def search_position_best_move(
    fen: str,
    max_depth: int = 4,
    time_limit_sec: float = 4.5,
    seed_move_uci: str = "",
    stop_token_key: str = "",
    expected_token: str = "",
):
    clean = str(fen).strip()
    b, turn, cr, ep = parse_fen(clean)
    wt = (turn == "w")
    mvs = legal_moves(b, wt, cr, ep)
    if not mvs:
        return "none", clean, 0, 0

    pos_key = f"{board_to_fen_rows(b)} {turn} {cr or '-'}"
    penalties = {}
    try:
        with sqlite3.connect(DB_PATH) as _c:
            _c.execute(
                "CREATE TABLE IF NOT EXISTS chess_experience "
                "(pos_key TEXT, move_uci TEXT, penalty INTEGER DEFAULT 0, last_eval INTEGER DEFAULT 0, PRIMARY KEY (pos_key, move_uci))"
            )
            penalties = dict(_c.execute("SELECT move_uci, penalty FROM chess_experience WHERE pos_key = ?", (pos_key,)).fetchall())
    except Exception:
        pass

    deadline = time.monotonic() + max(0.4, float(time_limit_sec))
    tt = {}
    nodes = 0
    aborted = False

    def should_stop() -> bool:
        nonlocal aborted, nodes
        nodes += 1
        if (nodes & 255) == 0:
            if time.monotonic() > deadline:
                aborted = True
                return True
            if stop_token_key and get_state_raw(stop_token_key, "") != expected_token:
                aborted = True
                return True
        return aborted

    def move_to_uci(m) -> str:
        return f"{chr(97 + m[1])}{8 - m[0]}{chr(97 + m[3])}{8 - m[2]}"

    def order(bd, ml, tt_move=None):
        def score_mv(m):
            if tt_move and m == tt_move:
                return 100000
            cap = bd[m[2]][m[3]]
            if cap != ".":
                return 10000 + ABS_VALS[cap.upper()] * 10 - ABS_VALS[bd[m[0]][m[1]].upper()]
            pt = bd[m[0]][m[1]].upper()
            if pt == "R" and m[2] in (1, 6):
                return 60
            if pt in ("N", "B") and 2 <= m[2] <= 5 and 2 <= m[3] <= 5:
                return 45
            return 15 if (2 <= m[2] <= 5 and 2 <= m[3] <= 5) else 0
        return sorted(ml, key=score_mv, reverse=True)

    def fast_captures(bd, side_w: bool):
        caps = []
        for r in range(8):
            for c in range(8):
                p = bd[r][c]
                if p == "." or (p.isupper() != side_w):
                    continue
                pt = p.upper()
                if pt == "P":
                    st = -1 if side_w else 1
                    nr = r + st
                    if 0 <= nr < 8:
                        if nr in (0, 7) and bd[nr][c] == ".":
                            caps.append((r, c, nr, c))
                        for dc in (-1, 1):
                            nc = c + dc
                            if 0 <= nc < 8 and bd[nr][nc] != "." and (bd[nr][nc].isupper() != side_w):
                                caps.append((r, c, nr, nc))
                else:
                    for dr, dc in CHESS_DIRS[pt]:
                        nr, nc = r + dr, c + dc
                        while 0 <= nr < 8 and 0 <= nc < 8:
                            t = bd[nr][nc]
                            if t != ".":
                                if t.isupper() != side_w:
                                    caps.append((r, c, nr, nc))
                                break
                            if pt not in ("B", "R", "Q"):
                                break
                            nr += dr
                            nc += dc
        return caps

    def qsearch(bd, a, bt, mx, qd=6):
        if should_stop():
            return eval_tactical_board(bd)
        sp = eval_tactical_board(bd)
        if qd <= 0:
            return sp
        if mx:
            if sp >= bt:
                return bt
            if sp > a:
                a = sp
            for m in order(bd, fast_captures(bd, True)):
                nb = step_board(bd, m)
                if in_check(nb, True):
                    continue
                sc = qsearch(nb, a, bt, False, qd - 1)
                if aborted:
                    return 0
                if sc >= bt:
                    return bt
                if sc > a:
                    a = sc
            return a
        else:
            if sp <= a:
                return a
            if sp < bt:
                bt = sp
            for m in order(bd, fast_captures(bd, False)):
                nb = step_board(bd, m)
                if in_check(nb, False):
                    continue
                sc = qsearch(nb, a, bt, True, qd - 1)
                if aborted:
                    return 0
                if sc <= a:
                    return a
                if sc < bt:
                    bt = sc
            return bt
    seen_rows = {h.split()[0] for h in get_state_json("chess_history", []) if isinstance(h, str) and h.strip()}
    non_pawn_cnt = sum(1 for r in range(8) for c in range(8) if b[r][c].upper() in ("N", "B", "R", "Q"))
    all_book_rows, plan_target_bd = get_opening_repertoire_targets(clean) if non_pawn_cnt >= 10 else (set(), None)
    active_themes = get_state_json("chess_active_themes", []) if non_pawn_cnt >= 8 else []
    if not isinstance(active_themes, list): active_themes = []

    killers = {}

    def mm(bd, d, a, bt, mx, ext=0, ply=1):
        if should_stop():
            return eval_tactical_board(bd)
        rows_str = board_to_fen_rows(bd)
        if ply > 0 and rows_str in seen_rows:
            return 0
        rkey = (rows_str, mx)
        hit = tt.get(rkey)
        tt_m = hit[3] if hit else None
        if hit and hit[0] >= d:
            _, flag, val, _ = hit
            if flag == 0:
                return val
            elif flag == 1 and val > a:
                a = val
            elif flag == 2 and val < bt:
                bt = val
            if a >= bt:
                return val

        ic = in_check(bd, mx)
        if ic and ext < 1:
            d += 1
            ext += 1
        if d <= 0:
            lm_check = legal_moves(bd, mx)
            if not lm_check:
                return (-90000 - d * 100 if mx else 90000 + d * 100) if ic else 0
            return qsearch(bd, a, bt, mx, 6)

        pm = pseudo_moves(bd, mx, "")
        k1, k2 = killers.get(ply, (None, None))
        def ord_mm(m):
            if tt_m and m == tt_m:
                return 100000
            cap = bd[m[2]][m[3]]
            if cap != ".":
                return 10000 + ABS_VALS[cap.upper()] * 10 - ABS_VALS[bd[m[0]][m[1]].upper()]
            if m == k1:
                return 5000
            if m == k2:
                return 4500
            pt = bd[m[0]][m[1]].upper()
            if pt in ("N", "B") and 2 <= m[2] <= 5 and 2 <= m[3] <= 5:
                return 45
            return 15 if (2 <= m[2] <= 5 and 2 <= m[3] <= 5) else 0

        orig_a, orig_bt = a, bt
        v = -999999 if mx else 999999
        best_local = None
        legal_cnt = 0
        for m in sorted(pm, key=ord_mm, reverse=True):
            nb = step_board(bd, m)
            if in_check(nb, mx):
                continue
            legal_cnt += 1
            if best_local is None:
                best_local = m
            sc = mm(nb, d - 1, a, bt, not mx, ext, ply + 1)
            if aborted:
                return 0
            if mx:
                if sc > v:
                    v, best_local = sc, m
                if v > a:
                    a = v
            else:
                if sc < v:
                    v, best_local = sc, m
                if v < bt:
                    bt = v
            if bt <= a:
                if bd[m[2]][m[3]] == "." and m != k1:
                    killers[ply] = (m, k1)
                break

        if legal_cnt == 0:
            return (-90000 - d * 100 if mx else 90000 + d * 100) if ic else 0

        flag = 0 if (orig_a < v < orig_bt) else (1 if v >= orig_bt else 2)
        if len(tt) < 60000:
            tt[rkey] = (d, flag, v, best_local)
        return v
    ordered_root = order(b, mvs)
    if seed_move_uci:
        for m in list(ordered_root):
            if move_to_uci(m) == seed_move_uci.lower():
                ordered_root.remove(m)
                ordered_root.insert(0, m)
                break

    best_move, best_eval, completed_depth = ordered_root[0], 0, 0
    for d in range(1, max(1, int(max_depth)) + 1):
        cur_best, cur_sc = ordered_root[0], (-999999 if wt else 999999)
        for m in ordered_root:
            mu = move_to_uci(m)
            nb_root = step_board(b, m, ep)
            r_a = (cur_sc - 80) if (wt and cur_sc > -900000) else -999999
            r_b = (cur_sc + 80) if ((not wt) and cur_sc < 900000) else 999999
            raw_sc = mm(nb_root, d - 1, r_a, r_b, not wt, 0, 1)
            if plan_target_bd is not None:
                nb_rows = board_to_fen_rows(nb_root)
                plan_bonus = 0
                if nb_rows in all_book_rows:
                    plan_bonus += 45
                else:
                    matches = 0
                    for rr in range(8):
                        for cc in range(8):
                            tp = plan_target_bd[rr][cc]
                            if tp != "." and (tp.isupper() == wt) and nb_root[rr][cc] == tp:
                                matches += 1
                    plan_bonus += min(28, matches * 4)
                raw_sc += plan_bonus if wt else -plan_bonus
            if active_themes:
                th_b = score_thematic_plan(nb_root, wt, active_themes)
                raw_sc += th_b if wt else -th_b
            if aborted:
                break
            pen = penalties.get(mu, 0)
            jitter = 0
            if len(seen_rows) <= 8:
                import random as _rnd
                game_seed = get_state_raw("chess_opening_plan", "") or str(len(seen_rows))
                rng = _rnd.Random(f"{game_seed}:{pos_key}:{mu}")
                jitter = rng.randint(-12, 12)
            adj_sc = (raw_sc - pen + jitter) if wt else (raw_sc + pen - jitter)
            if (wt and adj_sc > cur_sc) or ((not wt) and adj_sc < cur_sc):
                cur_sc, cur_best = adj_sc, m
        if aborted:
            break
        best_move, best_eval, completed_depth = cur_best, cur_sc, d
        ordered_root.remove(best_move)
        ordered_root.insert(0, best_move)

    uci = move_to_uci(best_move)
    next_fen = make_next_fen(b, step_board(b, best_move, ep), best_move, cr, wt)
    return uci, next_fen, int(best_eval), completed_depth


def run_background_ponder(human_turn_fen: str, max_depth: int = 4, total_budget_sec: float = 20.0):
    b, turn, cr, ep = parse_fen(human_turn_fen)
    human_side = get_state_raw("chess_player_side", "w")
    if turn != human_side or human_side not in ("w", "b"):
        return

    token = f"{time.time():.6f}:{os.getpid()}"
    set_state_raw("chess_ponder_token", token)
    set_state_json("chess_ponder_cache", {"base_fen": human_turn_fen, "entries": {}})

    wt_human = (turn == "w")
    opp_moves = legal_moves(b, wt_human, cr, ep)
    if not opp_moves:
        return

    scored_replies = []
    for m in opp_moves:
        nb = step_board(b, m, ep)
        nf = make_next_fen(b, nb, m, cr, wt_human)
        _, _, ev, _ = search_position_best_move(nf, max_depth=2, time_limit_sec=0.25)
        human_sc = ev if wt_human else -ev
        scored_replies.append((human_sc, m, nf))
        if get_state_raw("chess_ponder_token", "") != token:
            return

    scored_replies.sort(key=lambda x: x[0], reverse=True)
    candidates = scored_replies[:6]
    cache = {"base_fen": human_turn_fen, "entries": {}}
    worker_deadline = time.monotonic() + max(4.0, float(total_budget_sec))

    for target_d in range(3, max(4, int(max_depth) + 2)):
        for _, m, reply_fen in candidates:
            if time.monotonic() > worker_deadline:
                return
            if get_state_raw("chess_ponder_token", "") != token:
                return

            rb, rturn, rcr, _ = parse_fen(reply_fen)
            r_key = f"{board_to_fen_rows(rb)} {rturn} {rcr or '-'}"
            prev_entry = cache["entries"].get(r_key, {})
            seed_uci = prev_entry.get("uci", "")

            per_move_budget = min(3.5, max(0.8, (worker_deadline - time.monotonic()) / max(1, len(candidates))))
            uci, next_fen, ev, done_d = search_position_best_move(
                reply_fen,
                max_depth=target_d,
                time_limit_sec=per_move_budget,
                seed_move_uci=seed_uci,
                stop_token_key="chess_ponder_token",
                expected_token=token,
            )
            if get_state_raw("chess_ponder_token", "") != token:
                return
            if done_d >= prev_entry.get("depth", 0) and uci not in ("none", ""):
                cache["entries"][r_key] = {
                    "uci": uci,
                    "next_fen": next_fen,
                    "ev": ev,
                    "depth": done_d,
                }
                set_state_json("chess_ponder_cache", cache)


def start_ponder_daemon(human_turn_fen: str, max_depth: int = 4, total_budget_sec: float = 20.0):
    proj_dir = os.path.abspath(os.path.dirname(__file__))
    cmd = [
        sys.executable,
        "-c",
        (
            f"import sys; sys.path.insert(0, {proj_dir!r}); "
            f"from block_helpers import run_background_ponder; "
            f"run_background_ponder({human_turn_fen!r}, {int(max_depth)}, {float(total_budget_sec)})"
        ),
    ]
    subprocess.Popen(
        cmd,
        cwd=proj_dir,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def suggest_repertoire_move_for_fen(fen: str, book_file: str = "main_lines.txt") -> str:
    clean = str(fen).strip()
    b, turn, cr, _ = parse_fen(clean)
    cur_rows = board_to_fen_rows(b)
    cur_pos = f"{cur_rows} {turn}"
    raw = open(book_file, encoding="utf-8").read() if (book_file and os.path.exists(book_file)) else (open("main_lines.txt", encoding="utf-8").read() if os.path.exists("main_lines.txt") else "")
    raw = filter_book_by_theme(raw, get_state_raw("chess_opening_theme", ""), cur_rows)
    uci_re = _re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    matches, last_comment = {}, ""
    for raw_line in raw.splitlines():
        s = raw_line.strip()
        if not s: continue
        if s.startswith("#"):
            lbl = s.lstrip("#").strip("-= ").strip()
            if lbl and not lbl.isupper(): last_comment = lbl
            continue
        code_part, _, inline_c = s.partition("#")
        note = inline_c.strip() or last_comment
        mvs = [t.strip().lower() for t in code_part.split() if uci_re.match(t.strip().lower())]
        if not mvs: continue
        sim_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        for idx, mv in enumerate(mvs):
            sb, st, scr, sep = parse_fen(sim_fen)
            wt = (st == "w")
            m_tup = (8 - int(mv[1]), ord(mv[0]) - 97, 8 - int(mv[3]), ord(mv[2]) - 97)
            if m_tup not in legal_moves(sb, wt, scr, sep):
                break
            if f"{board_to_fen_rows(sb)} {st}" == cur_pos:
                if mv not in matches: matches[mv] = (note, " ".join(mvs[idx:idx+4]))
                break
            nb = step_board(sb, m_tup, sep)
            if len(mv) == 5: nb[m_tup[2]][m_tup[3]] = mv[4].upper() if wt else mv[4]
            sim_fen = make_next_fen(sb, nb, m_tup, scr, wt)
    if matches:
        set_state_raw("chess_suggested_uci", next(iter(matches.keys())))
        out = [f"📖 Repertoire Book ({len(matches)} line{'s' if len(matches) != 1 else ''}):"]
        for mv, (note, follow) in list(matches.items())[:5]:
            out.append(f"• {mv} ({follow}){f' — {note}' if note else ''}")
        return "\n".join(out)
    uci, _, ev_cp, d_done = search_position_best_move(clean, max_depth=3, time_limit_sec=1.2)
    if uci and uci != "none":
        set_state_raw("chess_suggested_uci", uci)
        return f"🧭 Out of book — Suggested move: {uci} (Eval {ev_cp / 100.0:+.2f}, depth {d_done})"
    return "No legal moves available."


def eval_position_chaos(b: list[list[str]]) -> tuple[int, str, dict]:
    """
    Classifies positional sharpness, loose pieces, pawn fractures, piece density,
    open-line mobility, and contested attack overlap on a 0-100 scale.
    """
    w_def, b_def = set(), set()
    w_att, b_att = set(), set()
    w_pieces, b_pieces = [], []
    w_pawns, b_pawns = [], []
    wkr, wkc, bkr, bkc = 7, 4, 0, 4
    w_mob = b_mob = 0

    for r in range(8):
        for c in range(8):
            p = b[r][c]
            if p == ".":
                continue
            is_w = p.isupper()
            pt = p.upper()
            if pt == "K":
                if is_w: wkr, wkc = r, c
                else: bkr, bkc = r, c
            elif pt == "P":
                if is_w: w_pawns.append((r, c))
                else: b_pawns.append((r, c))
            else:
                if is_w: w_pieces.append((pt, r, c))
                else: b_pieces.append((pt, r, c))

            if pt == "P":
                dr = -1 if is_w else 1
                for dc in (-1, 1):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        (w_def if is_w else b_def).add((nr, nc))
                        (w_att if is_w else b_att).add((nr, nc))
            elif pt == "N":
                for dr, dc in ((-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        (w_def if is_w else b_def).add((nr, nc))
                        (w_att if is_w else b_att).add((nr, nc))
                        if b[nr][nc] == "." or b[nr][nc].isupper() != is_w:
                            if is_w: w_mob += 1
                            else: b_mob += 1
            elif pt == "K":
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr or dc:
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < 8 and 0 <= nc < 8:
                                (w_def if is_w else b_def).add((nr, nc))
            else:
                dirs = []
                if pt in ("R", "Q"): dirs.extend(((-1,0),(1,0),(0,-1),(0,1)))
                if pt in ("B", "Q"): dirs.extend(((-1,-1),(-1,1),(1,-1),(1,1)))
                for dr, dc in dirs:
                    nr, nc = r + dr, c + dc
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        (w_def if is_w else b_def).add((nr, nc))
                        (w_att if is_w else b_att).add((nr, nc))
                        if b[nr][nc] == ".":
                            if is_w: w_mob += 1
                            else: b_mob += 1
                        else:
                            if b[nr][nc].isupper() != is_w:
                                if is_w: w_mob += 1
                                else: b_mob += 1
                            break
                        nr += dr
                        nc += dc

    # 1. Loose & Hanging Pieces (undefended or actively under attack)
    loose_score = 0
    w_hanging = b_hanging = 0
    for pt, r, c in w_pieces:
        if (r, c) not in w_def:
            loose_score += 8 if (r, c) in b_att else 4
            w_hanging += 1
        elif (r, c) in b_att:
            loose_score += 4
    for pt, r, c in b_pieces:
        if (r, c) not in b_def:
            loose_score += 8 if (r, c) in w_att else 4
            b_hanging += 1
        elif (r, c) in w_att:
            loose_score += 4

    # 2. Broken Pawn Islands, Isolated & Doubled Pawns
    def _pawn_fracture(pawns):
        if not pawns:
            return 0, 0
        files = sorted(set(c for _, c in pawns))
        islands = 1
        for i in range(1, len(files)):
            if files[i] > files[i - 1] + 1:
                islands += 1
        doubled = len(pawns) - len(files)
        isolated = sum(1 for c in files if (c - 1) not in files and (c + 1) not in files)
        return max(0, islands - 2) * 5 + doubled * 6 + isolated * 4, islands

    w_pf, w_isl = _pawn_fracture(w_pawns)
    b_pf, b_isl = _pawn_fracture(b_pawns)
    pawn_fracture = w_pf + b_pf

    # 3. King Exposure, Opposite-Side Castling & Uncastled King
    king_tension = 0
    opp_castled = (wkc <= 3 and bkc >= 5) or (wkc >= 5 and bkc <= 3)
    if opp_castled:
        king_tension += 18
    if (wkr == 7 and wkc == 4) or (bkr == 0 and bkc == 4):
        king_tension += 10
    for dc in (-1, 0, 1):
        if 0 <= wkc + dc < 8 and wkr == 7 and wkc != 4 and b[6][wkc + dc] != "P":
            king_tension += 5
        if 0 <= bkc + dc < 8 and bkr == 0 and bkc != 4 and b[1][bkc + dc] != "p":
            king_tension += 5

    # 4. Piece Density, Active Mobility & Attack-Overlap Clash
    total_pieces = len(w_pieces) + len(b_pieces)  # 0 to 14 non-pawn pieces
    queens_on = sum(1 for pt, _, _ in w_pieces + b_pieces if pt == "Q")
    total_mob = w_mob + b_mob
    clash_sq = len(w_att & b_att)
    # High piece count + high open-line mobility + many contested squares = tactical volatility
    density_mob_score = max(0, (total_pieces - 6) * 2) + (queens_on * 4) + max(0, (total_mob - 42) // 3) + max(0, (clash_sq - 14) // 2)

    # 5. Disorganized / Uncoordinated Pieces
    scatter_score = 0
    w_undev = sum(1 for pt, r, c in w_pieces if pt in ("N", "B") and r == 7)
    b_undev = sum(1 for pt, r, c in b_pieces if pt in ("N", "B") and r == 0)
    scatter_score += (w_undev + b_undev) * 2
    if any(pt == "Q" and r <= 4 for pt, r, _ in w_pieces) and w_undev >= 2:
        scatter_score += 8
    if any(pt == "Q" and r >= 3 for pt, r, _ in b_pieces) and b_undev >= 2:
        scatter_score += 8

    raw_chaos = loose_score + pawn_fracture + king_tension + density_mob_score + scatter_score
    chaos_idx = max(0, min(100, raw_chaos))

    if chaos_idx <= 30:
        label = "Calm & Harmonious"
    elif chaos_idx <= 52:
        label = "Balanced Tension"
    elif chaos_idx <= 72:
        label = "Sharp & Unbalanced"
    else:
        label = "Chaotic / Scattered"

    details = {
        "loose_score": loose_score,
        "w_loose": w_hanging,
        "b_loose": b_hanging,
        "pawn_fracture": pawn_fracture,
        "islands": (w_isl, b_isl),
        "king_tension": king_tension,
        "opp_castled": opp_castled,
        "pieces_left": total_pieces,
        "mobility": total_mob,
        "clash_sq": clash_sq,
        "density_mob": density_mob_score,
        "scatter_score": scatter_score,
    }
    return chaos_idx, label, details
