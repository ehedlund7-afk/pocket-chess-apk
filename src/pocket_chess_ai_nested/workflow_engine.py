__OVERRIDES = {}
def __apply_overrides(kw):
    for _ok, _ov in __OVERRIDES.items():
        for _ak in list(kw.keys()):
            if _ak == _ok or _ak.endswith('.' + _ok) or _ok.endswith('.' + _ak):
                kw[_ak] = _ov
    return kw
# === AUTO-GENERATED SCRIPT ===
from typing import Any
from block_helpers import del_state_keys, set_state_raw, set_state_json, get_state_raw
from block_helpers import get_state_json, set_state_json
from block_helpers import get_state_raw
from block_helpers import parse_fen, board_to_fen_rows, get_state_raw, set_state_raw, get_state_json, set_state_json, del_state_keys, search_position_best_move, start_ponder_daemon
from block_helpers import parse_fen, board_to_fen_rows, legal_moves, in_check, eval_tactical_board, set_state_raw, get_state_json, eval_position_chaos
from block_helpers import parse_fen, board_to_fen_rows, step_board, make_next_fen, get_state_raw, get_state_json, set_state_json, set_state_raw, start_ponder_daemon, filter_book_by_theme
from block_helpers import parse_fen, legal_moves, step_board, make_next_fen
from block_helpers import set_state_raw
from block_helpers import set_state_raw, suggest_repertoire_move_for_fen
import json
import os
import pprint
import random
import re
import sqlite3

# === BLOCKS ===
def load_state(key: str = 'app_data', default_value: str = '') -> str:
    return get_state_raw(key, default_value)
def reset_chess_session(fen: Any, move_uci: str = '') -> str:
    start = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
    mv = str(move_uci).strip().lower()
    if mv.startswith('theme:'):
        th = mv.split(':', 1)[1].strip()
        del_state_keys('chess_game_moves', 'chess_commentary', 'chess_suggested_uci', 'chess_last_ai_move', 'chess_ponder_cache', 'chess_ponder_token', 'chess_last_search_eval', 'chess_opening_plan')
        set_state_raw('chess_opening_theme', th)
        set_state_raw('chess_eval_label', '0.00 (Equal)')
        if get_state_raw('chess_player_side', 'w') not in ('w', 'b'):
            set_state_raw('chess_player_side', 'w')
        set_state_json('chess_history', [' '.join(start.split()[:3])])
        return start
    if mv in ('new', 'reset', 'start', 'flip_black', 'flip_white'):
        del_state_keys('chess_game_moves', 'chess_commentary', 'chess_suggested_uci', 'chess_last_ai_move', 'chess_ponder_cache', 'chess_ponder_token', 'chess_last_search_eval', 'chess_opening_plan')
        set_state_raw('chess_eval_label', '0.00 (Equal)')
        set_state_raw('chess_player_side', 'b' if mv == 'flip_black' else 'w')
        set_state_json('chess_history', [' '.join(start.split()[:3])])
        return start
    return str(fen).strip()
def route_chess_flags(fen: Any, move_uci: str = '') -> str:
    clean, mv = str(fen).strip(), str(move_uci).strip().lower()
    if mv in ('ai_vs_ai', 'ai_step'): set_state_raw('chess_player_side', 'none')
    elif mv in ('suggest', 'commentary', 'analyze', 'coach'): set_state_raw('chess_commentary', suggest_repertoire_move_for_fen(clean))
    elif len(mv) >= 4: set_state_raw('chess_commentary', ''); set_state_raw('chess_suggested_uci', '')
    return clean
def chess_validate_apply_move(fen: Any, move_uci: str = '') -> str:
    clean, mv = str(fen).strip(), str(move_uci).strip().lower()
    if len(mv) < 4 or mv[0] not in 'abcdefgh' or mv[2] not in 'abcdefgh':
        return clean
    b, turn, cr, ep = parse_fen(clean)
    wt = (turn == 'w')
    tgt = (8 - int(mv[1]), ord(mv[0]) - 97, 8 - int(mv[3]), ord(mv[2]) - 97)
    if tgt not in legal_moves(b, wt, cr, ep):
        return clean
    nb = step_board(b, tgt, ep)
    if len(mv) > 4 and mv[4] in 'qrbn':
        nb[tgt[2]][tgt[3]] = mv[4].upper() if wt else mv[4]
    return f'{board_to_fen_rows(nb)} {"b" if wt else "w"} {cr or "-"} - 0 1'
def chess_record_history(fen: Any) -> str:
    clean = str(fen).strip()
    pos_key = ' '.join(clean.split()[:3])
    hist = get_state_json('chess_history', [])
    if not hist or hist[-1] != pos_key:
        hist.append(pos_key)
        set_state_json('chess_history', hist)
    return clean
def chess_opening_book(fen: Any, book_file: str = 'main_lines.txt', book_lines: str = 'e2e4 e7e5 g1f3 b8c6 f1c4 | e2e4 c7c5 g1f3 d7d6 d2d4 | d2d4 d7d5 c2c4 e7e6 | d2d4 g8f6 c2c4 g7g6') -> str:
    clean = str(fen).strip()
    b, turn, cr, _ = parse_fen(clean)
    player_side = get_state_raw('chess_player_side', 'w')
    if turn == player_side:
        return clean
    cur_pos = f'{board_to_fen_rows(b)} {turn}'
    cur_key = f'{cur_pos} {cr or "-"}'
    if book_file and os.path.exists(book_file):
        raw = open(book_file, encoding='utf-8').read()
    elif os.path.exists('main_lines.txt'):
        raw = open('main_lines.txt', encoding='utf-8').read()
    else:
        raw = book_lines
    raw = filter_book_by_theme(raw, get_state_raw('chess_opening_theme', ''))
    uci_re = re.compile(r'^[a-h][1-8][a-h][1-8][qrbn]?$')
    cands = []
    for line in str(raw).replace('\n', '|').split('|'):
        line = line.split('#')[0].strip()
        if not line: continue
        mvs = [t.strip().lower() for t in line.split() if uci_re.match(t.strip().lower())]
        if not mvs: continue
        line_str = ' '.join(mvs)
        sb, st = parse_fen('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1')[:2]
        for mv in mvs:
            if f'{board_to_fen_rows(sb)} {st}' == cur_pos:
                cands.append((mv, line_str))
                break
            m_tup = (8 - int(mv[1]), ord(mv[0]) - 97, 8 - int(mv[3]), ord(mv[2]) - 97)
            sb = step_board(sb, m_tup)
            if len(mv) == 5: sb[m_tup[2]][m_tup[3]] = mv[4].upper() if st == 'w' else mv[4]
            st = 'b' if st == 'w' else 'w'
    if not cands: return clean
    with sqlite3.connect('blocks.db') as _c:
        _c.execute('CREATE TABLE IF NOT EXISTS chess_experience (pos_key TEXT, move_uci TEXT, penalty INTEGER DEFAULT 0, last_eval INTEGER DEFAULT 0, PRIMARY KEY (pos_key, move_uci))')
        bad = {r[0] for r in _c.execute('SELECT move_uci FROM chess_experience WHERE pos_key = ? AND (penalty >= 120 OR last_eval <= -150)', (cur_key,)).fetchall()}
    good_cands = [(m, ls) for m, ls in cands if m not in bad]
    if not good_cands: return clean
    recent = get_state_json('chess_recent_openings', [])
    if not isinstance(recent, list): recent = []
    recent_set = set(recent[-8:])
    active_plan = get_state_raw('chess_opening_plan', '')
    plan_matches = [(m, ls) for m, ls in good_cands if ls == active_plan]
    if plan_matches and active_plan not in recent_set:
        ch, chosen_line = random.choice(plan_matches)
    else:
        # Pick from unplayed lines first across the entire filtered book so every line gets played before repeating
        fresh_cands = [(m, ls) for m, ls in good_cands if ls not in recent_set]
        pool = fresh_cands if fresh_cands else good_cands
        # At Ruy Lopez 3. Bb5, weight 3...a6 mainlines 3x higher than 3rd-move sidelines (Berlin/Bird/Schliemann/Cozio)
        weighted_pool = []
        for m, ls in pool:
            w = 3 if (cur_pos == 'r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b' and m == 'a7a6') else 1
            weighted_pool.extend([(m, ls)] * w)
        ch, chosen_line = random.choice(weighted_pool)
        set_state_raw('chess_opening_plan', chosen_line)
        if not recent or recent[-1] != chosen_line:
            recent.append(chosen_line)
            set_state_json('chess_recent_openings', recent[-12:])
    wt = (turn == 'w')
    m_tup = (8 - int(ch[1]), ord(ch[0]) - 97, 8 - int(ch[3]), ord(ch[2]) - 97)
    nb = step_board(b, m_tup)
    if len(ch) == 5: nb[m_tup[2]][m_tup[3]] = ch[4].upper() if wt else ch[4]
    next_fen = make_next_fen(b, nb, m_tup, cr, wt)
    if player_side in ('w', 'b'):
        start_ponder_daemon(next_fen, max_depth=4, total_budget_sec=20.0)
    return next_fen
def chess_search_best_move(fen: Any, max_depth: int = 4, time_limit_sec: float = 5.0) -> tuple[Any, Any]:
    clean = str(fen).strip()
    b, turn, cr, _ = parse_fen(clean)
    player_side = get_state_raw('chess_player_side', 'w')
    if turn == player_side:
        return 'waiting', clean
    set_state_raw('chess_ponder_token', 'stopped')
    pos_key = f'{board_to_fen_rows(b)} {turn} {cr or "-"}'
    ponder_cache = get_state_json('chess_ponder_cache', {})
    hit = (ponder_cache.get('entries') or {}).get(pos_key) if isinstance(ponder_cache, dict) else None
    del_state_keys('chess_ponder_cache')
    seed_uci = hit.get('uci', '') if isinstance(hit, dict) else ''
    ponder_hit = bool(seed_uci)
    target_depth = max(1, int(max_depth)) + (1 if ponder_hit else 0)
    uci, next_fen, best_eval, done_d = search_position_best_move(clean, max_depth=target_depth, time_limit_sec=float(time_limit_sec), seed_move_uci=seed_uci)
    if uci == 'none':
        return 'none', clean
    if hit and done_d < hit.get('depth', 0) and hit.get('next_fen'):
        uci, next_fen, best_eval, done_d = hit['uci'], hit['next_fen'], hit.get('ev', best_eval), hit.get('depth', done_d)
    wt = (turn == 'w')
    my_ev = best_eval if wt else -best_eval
    prev_raw = get_state_raw('chess_last_ai_move', '')
    if prev_raw:
        try:
            pv = json.loads(prev_raw)
            prev_ev = pv.get('ev', 0)
            # Only penalize the EXACT move where the position collapsed (not subsequent moves in an already-lost game)
            if pv.get('wt') == wt and prev_ev > -180:
                drop = prev_ev - my_ev
                if drop >= 135:
                    add_pen = max(140, min(600, int(drop)))
                    with sqlite3.connect('blocks.db') as _c:
                        _c.execute('INSERT INTO chess_experience (pos_key, move_uci, penalty, last_eval) VALUES (?,?,?,?) ON CONFLICT(pos_key, move_uci) DO UPDATE SET penalty = MIN(900, penalty + excluded.penalty), last_eval = excluded.last_eval', (pv['pos_key'], pv['uci'], add_pen, int(my_ev)))
        except Exception:
            pass
    set_state_raw('chess_last_ai_move', json.dumps({'pos_key': pos_key, 'uci': uci, 'ev': int(my_ev), 'wt': wt}))
    nb, nturn, ncr, _ = parse_fen(next_fen)
    next_key = f'{board_to_fen_rows(nb)} {nturn} {ncr or "-"}'
    set_state_json('chess_last_search_eval', {'pos_key': next_key, 'cp': int(best_eval), 'depth': int(done_d), 'ponder': ponder_hit})
    if player_side in ('w', 'b'):
        start_ponder_daemon(next_fen, max_depth=int(max_depth), total_budget_sec=20.0)
    return uci, next_fen
def save_state(data: Any, key: str = 'app_data') -> str:
    return set_state_raw(key, str(data))
def evaluate_chess_fen(fen: Any) -> str:
    b, turn, cr, ep = parse_fen(str(fen))
    wt = (turn == 'w')
    if not legal_moves(b, wt, cr, ep):
        lbl = ('-999.00 (Black Checkmate!)' if wt else '+999.00 (White Checkmate!)') if in_check(b, wt) else '0.00 (Draw / Stalemate)'
        set_state_raw('chess_eval_label', lbl)
        return lbl
    pos_key = f'{board_to_fen_rows(b)} {turn} {cr or "-"}'
    deep = get_state_json('chess_last_search_eval', {})
    tag = ''
    if isinstance(deep, dict) and deep.get('pos_key') == pos_key and 'cp' in deep:
        cp = int(deep['cp'])
        d_num = int(deep.get('depth', 0))
        tag = f' [d{d_num}{" ⚡ponder" if deep.get("ponder") else ""}]'
        if abs(cp) >= 85000:
            winner = 'White' if cp > 0 else 'Black'
            lbl = f'{"+" if cp > 0 else "-"}M ({winner} Forced Mate){tag}'
            set_state_raw('chess_eval_label', lbl)
            return lbl
        pawns = round(cp / 100.0, 2)
    else:
        pawns = round(eval_tactical_board(b) / 100.0, 2)
    side = 'White' if pawns >= 0 else 'Black'
    ap = abs(pawns)
    verdict = 'Equal' if ap < 0.6 else (f'{side} Slightly Better' if ap < 1.8 else (f'{side} Winning' if ap < 4.5 else f'{side} Dominant'))
    c_idx, c_lbl, _ = eval_position_chaos(b)
    lbl = f'{pawns:+.2f} ({verdict}){tag} • Chaos: {c_idx}/100 [{c_lbl}]'
    set_state_raw('chess_eval_label', lbl)
    return lbl
def render_chess_html(fen: Any, output_path: str = 'chess_board.html') -> None:
    import json, sqlite3
    clean_fen = str(fen).strip()
    pos_key = ' '.join(clean_fen.split()[:3])
    rep_count = 1
    player_side = 'w'
    try:
        with sqlite3.connect('blocks.db') as conn:
            rps = conn.execute("SELECT value FROM app_state WHERE key = 'chess_player_side'").fetchone()
            if rps and next(iter(rps)) in ('w', 'b', 'none'): player_side = next(iter(rps))
    except Exception:
        pass
    try:
        with sqlite3.connect('blocks.db') as conn:
            row = conn.execute("SELECT value FROM app_state WHERE key = 'chess_history'").fetchone()
            if row and next(iter(row)):
                rep_count = json.loads(next(iter(row))).count(pos_key)
    except Exception:
        pass
    is_rep = 'true' if rep_count >= 3 else 'false'
    eval_lbl = '0.00 (Equal)'
    try:
        with sqlite3.connect('blocks.db') as conn:
            evr = conn.execute("SELECT value FROM app_state WHERE key = 'chess_eval_label'").fetchone()
            if evr and evr[0]: eval_lbl = evr[0]
    except Exception:
        pass
    commentary_txt = ''
    suggested_uci = ''
    active_theme = ''
    try:
        with sqlite3.connect('blocks.db') as conn:
            rc = conn.execute("SELECT value FROM app_state WHERE key = 'chess_commentary'").fetchone()
            if rc and rc[0]: commentary_txt = rc[0]
            rs = conn.execute("SELECT value FROM app_state WHERE key = 'chess_suggested_uci'").fetchone()
            if rs and rs[0]: suggested_uci = rs[0]
            rt = conn.execute("SELECT value FROM app_state WHERE key = 'chess_opening_theme'").fetchone()
            if rt and rt[0]: active_theme = rt[0]
    except Exception:
        pass
    gm_banner_txt = ''
    try:
        import os as _os
        if _os.path.exists('gm_positions.db'):
            _pts = clean_fen.split()
            if len(_pts) >= 2:
                _gkey = f'{_pts[0]} {_pts[1]}'
                with sqlite3.connect('gm_positions.db') as _gconn:
                    _grow = _gconn.execute('SELECT games, sample, top_next FROM gm_pos WHERE fen_rows = ?', (_gkey,)).fetchone()
                if _grow and int(_grow[0] or 0) > 0:
                    _gcnt = int(_grow[0])
                    _gsamp = (_grow[1] or '').strip()
                    _gtop = (_grow[2] or '').strip()
                    gm_banner_txt = f'🏛️ GM Database: {_gcnt:,} master game{"s" if _gcnt != 1 else ""}' + (f' • Top: {_gtop}' if _gtop else '') + (f'\n📜 Sample: {_gsamp}' if _gsamp else '')
    except Exception:
        pass
    if gm_banner_txt:
        commentary_txt = (gm_banner_txt + ('\n\n' + commentary_txt if commentary_txt else '')).strip()
    html = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chess Board</title>
<style>
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:#121212; color:#fff; font-family:system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:100dvh; padding:6px 8px; gap:6px; overflow-x:hidden; }}
  #board {{ display:grid; grid-template-columns:repeat(8,1fr); grid-template-rows:repeat(8,1fr); width:min(90vw, calc(100dvh - 185px), 380px); height:min(90vw, calc(100dvh - 185px), 380px); border:3px solid #444; border-radius:6px; overflow:hidden; flex-shrink:0; }}
  .sq {{ display:flex; align-items:center; justify-content:center; width:100%; height:100%; aspect-ratio:1; font-size:clamp(18px, min(7vw, calc((100dvh - 185px) / 9)), 38px); line-height:1; cursor:pointer; user-select:none; position:relative; }}
  .light {{ background:#f0d9b5; color:#111; }} .dark {{ background:#b58863; color:#111; }}
  .sel {{ background:#f6f669 !important; }}
  .sug {{ box-shadow: inset 0 0 0 4px #00e5ff !important; background-color: rgba(0, 229, 255, 0.28) !important; }}
  .hint::after {{ content:""; width:28%; height:28%; background:rgba(0,0,0,0.32); border-radius:50%; position:absolute; }}
  .cap::after {{ content:""; width:82%; height:82%; border:4px solid rgba(192,57,43,0.75); border-radius:50%; position:absolute; }}
  .bar {{ display:flex; gap:5px; align-items:center; flex-wrap:wrap; justify-content:center; max-width:96vw; }}
  button {{ padding:5px 9px; border:none; border-radius:6px; background:#2d6cdf; color:#fff; font-weight:600; cursor:pointer; font-size:11px; }}
</style></head><body>
<div id="status" style="font-weight:700; font-size:14px;"></div><div id="eval-pill" style="font-size:12px; font-weight:700; padding:3px 10px; border-radius:999px; background:#1c2536; border:1px solid #30363d; color:#79c0ff;">Eval: {eval_lbl}</div>
<div id="board"></div>
<div id="promo-modal" style="display:none; position:fixed; inset:0; background:rgba(0,0,0,0.82); align-items:center; justify-content:center; z-index:99;">
  <div style="background:#1e1e1e; border:2px solid #4ea1ff; border-radius:10px; padding:14px; display:flex; flex-direction:column; gap:10px; align-items:center;">
    <strong style="font-size:14px;">Promote Pawn To:</strong>
    <div style="display:flex; gap:8px;">
      <button style="font-size:24px; padding:10px 14px;" onclick="finishPromo('q')">♕</button>
      <button style="font-size:24px; padding:10px 14px;" onclick="finishPromo('r')">♖</button>
      <button style="font-size:24px; padding:10px 14px;" onclick="finishPromo('b')">♗</button>
      <button style="font-size:24px; padding:10px 14px;" onclick="finishPromo('n')">♘</button>
    </div>
  </div>
</div>
<div class="bar">
  <span id="last-mv" style="font-size:12px; color:#7ee787;"></span>
  <button style="background:#c0392b;" onclick="newGame()">🆕 New Game</button>
  <select id="theme-sel" onchange="setTheme(this.value)" style="padding:5px 7px; border-radius:6px; background:#1e293b; color:#f8fafc; border:1px solid #475569; font-weight:600; font-size:11px;">
    <option value="">🎯 Theme: All Openings</option>
    <option value="chebanenko">🎯 Chebanenko Slav (4...a6)</option>
    <option value="slav">🎯 Slav / Semi-Slav</option>
    <option value="sicilian">🎯 Sicilian Defense</option>
    <option value="ruy lopez">🎯 Ruy Lopez</option>
    <option value="italian">🎯 Italian Game</option>
    <option value="petroff">🎯 Petroff Defense</option>
    <option value="philidor">🎯 Philidor Defense</option>
    <option value="french">🎯 French Defense</option>
    <option value="caro-kann">🎯 Caro-Kann Defense</option>
    <option value="queen's gambit">🎯 Queen's Gambit</option>
    <option value="london">🎯 London / Colle</option>
    <option value="king's indian">🎯 King's Indian Defense</option>
    <option value="nimzo-indian">🎯 Nimzo-Indian Defense</option>
  </select>
  <button id="flip-btn" style="background:#6f42c1;" onclick="flipSide()"></button>
  <button id="aivai-btn" style="background:#0d9488;" onclick="toggleAiVsAi()"></button>
  <button onclick="copyFen()">📋 Copy FEN</button>
  <button id="coach-btn" style="background:#0284c7;" onclick="suggestRepertoire()">📖 Suggest Repertoire Move</button>
</div>
<div id="fen-out" style="font-size:11px; color:#8ab4f8; max-width:90vw; word-break:break-all; text-align:center;"></div>
<div id="coach-box" style="display:{'block' if commentary_txt else 'none'}; width:min(92vw,420px); background:#1c2536; border:1px solid #2d6cdf; border-radius:8px; padding:10px 12px; font-size:12px; line-height:1.45; color:#e6edf3; white-space:pre-wrap;">{commentary_txt}</div>
<script>
  const INIT_FEN = {repr(clean_fen)};
  const IS_REP_DRAW = {is_rep};
  const SUGGESTED_UCI = {repr(suggested_uci)};
  const ACTIVE_THEME = {repr(active_theme)};
  let PLAYER_SIDE = {repr(player_side)};
  let flipped = (PLAYER_SIDE === 'b');
  const GLYPHS = {{p:"♟",r:"♜",n:"♞",b:"♝",q:"♛",k:"♚",P:"♙",R:"♖",N:"♘",B:"♗",Q:"♕",K:"♔"}};
  const N_VEC = Array.of(Array.of(-2,-1),Array.of(-2,1),Array.of(-1,-2),Array.of(-1,2),Array.of(1,-2),Array.of(1,2),Array.of(2,-1),Array.of(2,1));
  const B_VEC = Array.of(Array.of(-1,-1),Array.of(-1,1),Array.of(1,-1),Array.of(1,1));
  const R_VEC = Array.of(Array.of(-1,0),Array.of(1,0),Array.of(0,-1),Array.of(0,1));
  const DIRS = {{ N: N_VEC, B: B_VEC, R: R_VEC, Q: B_VEC.concat(R_VEC), K: B_VEC.concat(R_VEC) }};
  let board = Array.of(), turn = "w", castle = "", epSq = "-", sel = null, lastMove = "", locked = false;
  function loadFen(f) {{
    const parts = f.trim().split(" ");
    const bStr = parts.shift() || "";
    turn = parts.shift() || "w";
    castle = parts.shift() || "-";
    if (castle === "-") castle = "";
    epSq = parts.shift() || "-";
    board = bStr.split("/").map(r => {{
      const row = Array.of();
      for (const ch of r) {{
        if (ch >= "1" && ch <= "8") for (let i = 0; i < Number(ch); i++) row.push("");
        else row.push(ch);
      }}
      return row;
    }});
  }}

  function toFen() {{
    const rows = board.map(row => {{
      let s = "", empty = 0;
      for (const c of row) {{
        if (!c) empty++;
        else {{ if (empty) {{ s += empty; empty = 0; }} s += c; }}
      }}
      if (empty) s += empty;
      return s;
    }});
    return rows.join("/") + " " + turn + " " + (castle || "-") + " " + (epSq || "-") + " 0 1";
  }}

  function isW(p) {{ return p && p === p.toUpperCase(); }}
  function cellAt(b, r, c) {{ return b.at(r)?.at(c) || ""; }}

  function getEpRc() {{
    if (!epSq || epSq.length !== 2) return null;
    const f = "abcdefgh".indexOf(epSq.charAt(0));
    const r = 8 - Number(epSq.charAt(1));
    return (f >= 0 && (r === 2 || r === 5)) ? Array.of(r, f) : null;
  }}

  function pseudoMoves(b, wt, cr, ep) {{
    const mvs = Array.of();
    for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) {{
      const p = cellAt(b, r, c);
      if (!p || isW(p) !== wt) continue;
      const pt = p.toUpperCase();
      if (pt === "P") {{
        const st = wt ? -1 : 1, sr = wt ? 6 : 1;
        if (r + st >= 0 && r + st < 8 && !cellAt(b, r + st, c)) {{
          mvs.push(Array.of(r, c, r + st, c));
          if (r === sr && !cellAt(b, r + 2 * st, c)) mvs.push(Array.of(r, c, r + 2 * st, c));
        }}
        for (const dc of Array.of(-1, 1)) {{
          const nr = r + st, nc = c + dc;
          if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && ((cellAt(b, nr, nc) && isW(cellAt(b, nr, nc)) !== wt) || (ep && ep.at(0) === nr && ep.at(1) === nc))) mvs.push(Array.of(r, c, nr, nc));
        }}
      }} else {{
        const slide = (pt === "B" || pt === "R" || pt === "Q");
        for (const pair of DIRS[pt]) {{
          let nr = r + pair.at(0), nc = c + pair.at(1);
          while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {{
            const t = cellAt(b, nr, nc);
            if (!t) mvs.push(Array.of(r, c, nr, nc));
            else if (isW(t) !== wt) {{ mvs.push(Array.of(r, c, nr, nc)); break; }}
            else break;
            if (!slide) break;
            nr += pair.at(0); nc += pair.at(1);
          }}
        }}
      }}
    }}
    if (wt && cr.includes("K") && cellAt(b,7,4)==="K" && cellAt(b,7,7)==="R" && !cellAt(b,7,5) && !cellAt(b,7,6)) mvs.push(Array.of(7,4,7,6));
    if (wt && cr.includes("Q") && cellAt(b,7,4)==="K" && cellAt(b,7,0)==="R" && !cellAt(b,7,1) && !cellAt(b,7,2) && !cellAt(b,7,3)) mvs.push(Array.of(7,4,7,2));
    if (!wt && cr.includes("k") && cellAt(b,0,4)==="k" && cellAt(b,0,7)==="r" && !cellAt(b,0,5) && !cellAt(b,0,6)) mvs.push(Array.of(0,4,0,6));
    if (!wt && cr.includes("q") && cellAt(b,0,4)==="k" && cellAt(b,0,0)==="r" && !cellAt(b,0,1) && !cellAt(b,0,2) && !cellAt(b,0,3)) mvs.push(Array.of(0,4,0,2));
    return mvs;
  }}

  function stepB(b, m, ep) {{
    const r1 = m.at(0), c1 = m.at(1), r2 = m.at(2), c2 = m.at(3);
    const nb = b.map(row => row.slice());
    let p = cellAt(nb, r1, c1);
    if (p.toUpperCase() === "P" && ep && ep.at(0) === r2 && ep.at(1) === c2 && !cellAt(nb, r2, c2)) nb.at(r1).splice(c2, 1, "");
    if (p === "P" && r2 === 0) p = "Q";
    if (p === "p" && r2 === 7) p = "q";
    nb.at(r2).splice(c2, 1, p); nb.at(r1).splice(c1, 1, "");
    if (p.toUpperCase() === "K" && Math.abs(c2 - c1) === 2) {{
      if (c2 === 6) {{ nb.at(r1).splice(5, 1, cellAt(nb, r1, 7)); nb.at(r1).splice(7, 1, ""); }}
      if (c2 === 2) {{ nb.at(r1).splice(3, 1, cellAt(nb, r1, 0)); nb.at(r1).splice(0, 1, ""); }}
    }}
    return nb;
  }}

  function inCheck(b, wk) {{
    const kc = wk ? "K" : "k";
    let kr = -1, kcCol = -1;
    for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) if (cellAt(b, r, c) === kc) {{ kr = r; kcCol = c; }}
    return kr === -1 || pseudoMoves(b, !wk, "").some(m => m.at(2) === kr && m.at(3) === kcCol);
  }}

  function getLegalMoves(b, wt) {{
    const ep = getEpRc();
    return pseudoMoves(b, wt, castle, ep).filter(m => {{
      const r1 = m.at(0), c1 = m.at(1), c2 = m.at(3);
      if (cellAt(b, r1, c1).toUpperCase() === "K" && Math.abs(c2 - c1) === 2) {{
        if (inCheck(b, wt) || inCheck(stepB(b, Array.of(r1, c1, r1, (c1 + c2) / 2)), wt)) return false;
      }}
      return !inCheck(stepB(b, m, ep), wt);
    }});
  }}

  function sqName(r, c) {{ return "abcdefgh".charAt(c) + (8 - r); }}

  function isMine(p) {{ return p && (PLAYER_SIDE === "w" ? isW(p) : !isW(p)); }}

  function finishPromo(pieceCh) {{
    document.getElementById("promo-modal").style.display = "none";
    const p = window._pendingPromo;
    if (!p) return;
    window._pendingPromo = null;
    const ch = PLAYER_SIDE === "w" ? pieceCh.toUpperCase() : pieceCh.toLowerCase();
    commitMove(p.chosen, p.from + p.to + pieceCh, ch);
  }}

  function commitMove(chosen, uciStr, promoCh) {{
    lastMove = uciStr;
    board = stepB(board, chosen, getEpRc());
    if (promoCh) board.at(chosen.at(2)).splice(chosen.at(3), 1, promoCh);
    turn = (PLAYER_SIDE === "w") ? "b" : "w"; sel = null; draw();
    if (true) {{
      locked = true;
      document.getElementById("status").textContent = "⏳ Engine thinking...";
      window.postMessage({{ type: "ide_field_update", field: "move_uci", value: lastMove, autoRun: true }}, "*");
    }}
  }}

  function onSqClick(r, c) {{
    if (locked || IS_REP_DRAW || turn !== PLAYER_SIDE) return;
    const allLegal = getLegalMoves(board, PLAYER_SIDE === "w");
    if (!allLegal.length) return;
    const p = cellAt(board, r, c);
    if (sel) {{
      if (sel.r === r && sel.c === c) {{ sel = null; draw(); return; }}
      const chosen = allLegal.find(m => m.at(0) === sel.r && m.at(1) === sel.c && m.at(2) === r && m.at(3) === c);
      if (chosen) {{
        const moving = cellAt(board, sel.r, sel.c);
        if ((moving === "P" && r === 0) || (moving === "p" && r === 7)) {{
          window._pendingPromo = {{ chosen, from: sqName(sel.r, sel.c), to: sqName(r, c) }};
          document.getElementById("promo-modal").style.display = "flex";
          return;
        }}
        commitMove(chosen, sqName(sel.r, sel.c) + sqName(r, c), "");
        return;
      }}
      if (isMine(p)) {{ sel = {{ r, c }}; draw(); return; }}
      sel = null; draw(); return;
    }}
    if (isMine(p)) {{ sel = {{ r, c }}; draw(); }}
  }}

  function draw() {{
    const el = document.getElementById("board"); el.innerHTML = "";
    const wt = (turn === "w"), allLegal = getLegalMoves(board, wt);
    const selMoves = sel ? allLegal.filter(m => m.at(0) === sel.r && m.at(1) === sel.c) : Array.of();
    for (let vr = 0; vr < 8; vr++) for (let vc = 0; vc < 8; vc++) {{
      const r = flipped ? (7 - vr) : vr, c = flipped ? (7 - vc) : vc;
      const d = document.createElement("div");
      const sq = sqName(r, c);
      const isSel = sel && sel.r === r && sel.c === c;
      const isSug = SUGGESTED_UCI.length >= 4 && (sq === SUGGESTED_UCI.slice(0,2) || sq === SUGGESTED_UCI.slice(2,4));
      const isTarget = selMoves.some(m => m.at(2) === r && m.at(3) === c);
      const ep = getEpRc(), isEpCap = ep && ep.at(0) === r && ep.at(1) === c && sel && cellAt(board, sel.r, sel.c).toUpperCase() === "P";
      const p = cellAt(board, r, c);
      d.className = "sq " + ((r + c) % 2 === 0 ? "light" : "dark") + (isSel ? " sel" : "") + (isSug ? " sug" : "") + (isTarget ? ((p || isEpCap) ? " cap" : " hint") : "");
      if (p) d.textContent = GLYPHS[p] || p;
      d.onclick = () => onSqClick(r, c); el.appendChild(d);
    }}
    const check = inCheck(board, wt), st = document.getElementById("status");
    st.textContent = IS_REP_DRAW ? "🤝 Draw by Threefold Repetition!" : (!allLegal.length ? (check ? ("🏆 Checkmate! " + (wt ? "Black" : "White") + " wins!") : "🤝 Stalemate!") : ((wt ? "⬜ White" : "⬛ Black") + " to move" + (check ? " — ⚠️ CHECK!" : "")));
    const isAiVsAi = (PLAYER_SIDE === "none");
    document.getElementById("last-mv").textContent = isAiVsAi ? "🤖 AI vs AI Mode" : (lastMove ? ("Move: " + lastMove) : (turn === PLAYER_SIDE ? ("Tap a " + (PLAYER_SIDE === "w" ? "white" : "black") + " piece") : "Engine turn..."));
    document.getElementById("flip-btn").textContent = PLAYER_SIDE === "b" ? "🔄 Play as White" : "🔄 Play as Black";
    document.getElementById("aivai-btn").textContent = isAiVsAi ? "⏹ Stop AI vs AI" : "🤖 Engine vs Engine";
    document.getElementById("fen-out").textContent = toFen();
    if (isAiVsAi && !IS_REP_DRAW && allLegal.length > 0 && !locked && true) {{
      locked = true;
      setTimeout(() => {{
        if (PLAYER_SIDE === "none") {{
          document.getElementById("status").textContent = "🤖 Engine (" + (wt ? "White" : "Black") + ") thinking...";
          window.postMessage({{ type: "ide_field_update", field: "move_uci", value: "ai_step", autoRun: true }}, "*");
        }}
      }}, 650);
    }}
  }}

  function newGame() {{
    if (true) window.postMessage({{ type: "ide_reset_state" }}, "*");
    else {{ loadFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"); lastMove = ""; sel = null; draw(); }}
  }}

  function flipSide() {{
    const cmd = (PLAYER_SIDE === "w") ? "flip_black" : "flip_white";
    if (true) {{
      locked = true;
      document.getElementById("status").textContent = "🔄 Switching sides...";
      window.postMessage({{ type: "ide_field_update", field: "move_uci", value: cmd, autoRun: true }}, "*");
    }}
  }}

  function toggleAiVsAi() {{
    const cmd = (PLAYER_SIDE === "none") ? (flipped ? "flip_black" : "flip_white") : "ai_vs_ai";
    if (true) {{
      locked = true;
      document.getElementById("status").textContent = (PLAYER_SIDE === "none") ? "⏹ Stopping AI vs AI..." : "🤖 Starting Engine vs Engine...";
      window.postMessage({{ type: "ide_field_update", field: "move_uci", value: cmd, autoRun: true }}, "*");
    }}
  }}

  function copyFen() {{ navigator.clipboard.writeText(toFen()); alert("FEN copied!"); }}
  function suggestRepertoire() {{
    if (locked) return;
    if (true) {{
      locked = true;
      document.getElementById("status").textContent = "📖 Checking repertoire...";
      window.postMessage({{ type: "ide_field_update", field: "move_uci", value: "suggest", autoRun: true }}, "*");
    }}
  }}
  const _ts = document.getElementById("theme-sel");
  if (_ts && ACTIVE_THEME) _ts.value = ACTIVE_THEME;
  function setTheme(val) {{
    if (locked) return;
    if (true) {{
      locked = true;
      document.getElementById("status").textContent = "🎯 Starting themed game...";
      window.postMessage({{ type: "ide_field_update", field: "move_uci", value: "theme:" + val, autoRun: true }}, "*");
    }}
  }}
  loadFen(INIT_FEN); draw();
const BASE_EVAL_TXT = document.getElementById("eval-pill").textContent;
if (turn === PLAYER_SIDE && !IS_REP_DRAW && (PLAYER_SIDE === "w" || PLAYER_SIDE === "b")) {{
  let _pTimer = setInterval(async () => {{
    if (locked || turn !== PLAYER_SIDE) {{ clearInterval(_pTimer); return; }}
    try {{
      const hdrs = {{}};
      const pw = localStorage.getItem("app_password") || localStorage.getItem("x-app-password") || "";
      if (pw) hdrs["x-app-password"] = pw;
      const r = await fetch("/api/state/chess_ponder_cache", {{ headers: hdrs }});
      if (!r.ok) return;
      const d = await r.json();
      if (!d || !d.value) return;
      const obj = JSON.parse(d.value);
      if (obj.base_fen !== INIT_FEN) return;
      const vals = Object.values(obj.entries || {{}});
      if (vals.length > 0) {{
        const maxD = Math.max(...vals.map(v => v.depth || 0));
        document.getElementById("eval-pill").textContent = `${{BASE_EVAL_TXT}} • 🧠 Ponder (${{vals.length}}/6, d${{maxD}})`;
      }}
    }} catch (e) {{}}
  }}, 2200);
  setTimeout(() => clearInterval(_pTimer), 26000);
}}
</script></body></html>'''
    with open(output_path, 'w', encoding='utf-8') as f: f.write(html)
    pass
def print_output(data: Any, label: str = 'RESULT') -> None:
    print(f'=== {label} ===')
    pprint.pprint(data)

import gc as _gc
_MEM_LIMIT = 180
def __avail_mb():
    try:
        with open('/proc/meminfo') as _f:
            for _line in _f:
                if _line.startswith('MemAvailable:'):
                    return int(_line.split()[1]) // 1024
    except Exception:
        pass
    return -1
def __mem_guard(nid, phase='post'):
    _gc.collect()
    _mb = __avail_mb()
    if _MEM_LIMIT > 0 and _mb != -1 and _mb < _MEM_LIMIT:
        raise MemoryError(f'[MEM GUARD] Critical low RAM ({_mb} MB available) {phase} {nid}. Process fewer pages/items per batch or reduce image DPI.')


__FLIGHT_LOG = {}
def __summarize(val):
    if hasattr(val, 'shape') and hasattr(val, 'columns'):
        return f'DataFrame(shape={val.shape}, cols={list(val.columns)})'
    s = repr(val)
    return s[:300] + '...' if len(s) > 300 else s

def __trace(nid, block_id, fn_name, fn, *args, **kwargs):
    import time as _t, json as _j, sys as _sys, traceback as _tb
    _t0 = _t.perf_counter()
    in_snap = {k: __summarize(v) for k, v in kwargs.items()}
    try:
        res = fn(*args, **kwargs)
        _ms = (_t.perf_counter() - _t0) * 1000
        out_snap = __summarize(res)
        __FLIGHT_LOG[nid] = {'block_id': block_id, 'inputs': in_snap, 'output': out_snap, 'status': 'ok'}
        print(f'[TRACE] {nid} ({fn_name}) [{_ms:.1f}ms] -> {type(res).__name__}: {out_snap}')
        return res
    except Exception as e:
        __FLIGHT_LOG[nid] = {'block_id': block_id, 'inputs': in_snap, 'error': f'{type(e).__name__}: {e}', 'status': 'failed'}
        diag = {'failed_node': nid, 'failed_block_id': block_id, 'error_type': type(e).__name__, 'error_msg': str(e), 'traceback': _tb.format_exc(), 'flight_log': __FLIGHT_LOG}
        print('__NODE_CRASH_JSON__' + _j.dumps(diag), file=_sys.stderr)
        raise


def run_workflow(overrides: dict | None = None):
    global __OVERRIDES
    __OVERRIDES = dict(overrides or {})
    node_1_out = __trace('node_1', 'load_state', 'load_state', load_state, **__apply_overrides(dict(key='chess_fen', default_value='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1')))
    __mem_guard('node_1')
    node_2__n1_out = __trace('node_2__n1', 'reset_chess_session', 'reset_chess_session', reset_chess_session, **__apply_overrides(dict(move_uci='', fen=node_1_out)))
    __mem_guard('node_2__n1')
    node_2__n2_out = __trace('node_2__n2', 'route_chess_flags', 'route_chess_flags', route_chess_flags, **__apply_overrides(dict(move_uci='', fen=node_2__n1_out)))
    __mem_guard('node_2__n2')
    node_2__n3_out = __trace('node_2__n3', 'chess_validate_apply_move', 'chess_validate_apply_move', chess_validate_apply_move, **__apply_overrides(dict(move_uci='', fen=node_2__n2_out)))
    __mem_guard('node_2__n3')
    node_2__n4_out = __trace('node_2__n4', 'chess_record_history', 'chess_record_history', chess_record_history, **__apply_overrides(dict(fen=node_2__n3_out)))
    __mem_guard('node_2__n4')
    node_3__n1_out = __trace('node_3__n1', 'chess_opening_book', 'chess_opening_book', chess_opening_book, **__apply_overrides(dict(book_file='main_lines.txt', book_lines='e2e4 e7e5 g1f3 b8c6 f1c4 | e2e4 c7c5 g1f3 d7d6 d2d4 | d2d4 d7d5 c2c4 e7e6 | d2d4 g8f6 c2c4 g7g6', fen=node_2__n4_out)))
    __mem_guard('node_3__n1')
    node_3__n2_out_1, node_3__n2_out_2 = __trace('node_3__n2', 'chess_search_best_move', 'chess_search_best_move', chess_search_best_move, **__apply_overrides(dict(max_depth=4, time_limit_sec=4.5, fen=node_3__n1_out)))
    __mem_guard('node_3__n2')
    node_3__n3_out = __trace('node_3__n3', 'chess_record_history', 'chess_record_history', chess_record_history, **__apply_overrides(dict(fen=node_3__n2_out_2)))
    __mem_guard('node_3__n3')
    node_4_out = __trace('node_4', 'save_state', 'save_state', save_state, **__apply_overrides(dict(key='chess_fen', data=node_3__n3_out)))
    __mem_guard('node_4')
    node_6_out = __trace('node_6', 'evaluate_chess_fen', 'evaluate_chess_fen', evaluate_chess_fen, **__apply_overrides(dict(fen=node_4_out)))
    __mem_guard('node_6')
    __trace('node_5', 'render_chess_html', 'render_chess_html', render_chess_html, **__apply_overrides(dict(output_path='chess_board.html', fen=node_4_out)))
    __mem_guard('node_5')
    __trace('node_8', 'print_output', 'print_output', print_output, **__apply_overrides(dict(label='POSITION EVAL', data=node_6_out)))
    __mem_guard('node_8')
    return True

if __name__ == '__main__':
    run_workflow()