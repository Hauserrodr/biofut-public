"""Build the Retrospectiva BioFut 2026 datasets (public + per-member).

Reads the group's sheet CSV, live state.json, events.jsonl, canon.jsonl, costs.jsonl,
the curated 2026 editorial JSON (perolas, sagas, polls_ou, awards, member_quotes),
and the stitched 2026 WhatsApp logs (JSONL + optional read-only SQLite ingest DB).

Outputs (both kept outside git under site/data/):
  retro2026.json     public summary, stats, perolas, sagas, polls, awards
  retro2026_me.json  per-member 2026 stats keyed by canonical player name

Usage:
  python -X utf8 build_retro.py --selftest
  python -X utf8 build_retro.py --inputs <dir> --curated data/retro2026_curated.json
"""
import argparse, collections, datetime as dt, json, os, re, sqlite3, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import lista as lista_mod  # noqa: E402
import listas as listas_mod  # noqa: E402

BRT = dt.timezone(dt.timedelta(hours=-3))
MONTHS_PT = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
STOP_WORDS = {
    "de", "do", "da", "dos", "das", "no", "na", "nos", "nas", "em", "um", "uma", "uns", "umas",
    "que", "pra", "pro", "com", "por", "para", "mais", "mas", "nao", "não", "sim", "vai", "vou",
    "tem", "tá", "ta", "tô", "to", "é", "eh", "foi", "era", "ser", "ter", "só", "so", "ja", "já",
    "esse", "essa", "isso", "aquele", "aquela", "ele", "ela", "eles", "elas", "vcs", "vc", "voce",
    "você", "eu", "tu", "meu", "minha", "seu", "sua", "nosso", "nossa", "aqui", "ali", "lá", "la",
    "hoje", "hj", "ontem", "amanha", "amanhã", "dia", "hora", "vez", "tudo", "todo", "toda", "nada",
    "bom", "boa", "bem", "mal", "muito", "pouco", "agora", "depois", "antes", "ainda", "tambem",
    "também", "tbm", "pq", "porque", "como", "quando", "onde", "quem", "qual", "se", "ou", "ao",
    "aos", "às", "as", "os", "me", "te", "lhe", "ne", "né", "ai", "aí", "hein", "mano", "cara",
    "pô", "po", "bah", "tipo", "fazer", "ver", "dar", "ir", "vir", "pode", "quero", "acho", "sei",
    "fala", "falar", "coisa", "gente", "ate", "até", "mesmo", "sobre", "sem", "nem", "tava", "tão",
    "tao", "fui", "vão", "vao", "são", "sao", "num", "numa", "essa", "este", "esta", "isso", "kk",
    "kkk", "kkkk", "kkkkk", "kkkkkk", "haha", "hahaha", "rsrs", "sticker", "image", "audio", "video",
    "omitted", "message", "lista", "editada", "apagada", "mensagem", "arquivo", "anexado", "media",
    "https", "http", "www", "com", "org", "biofut", "h", "brain", "bot", "ai", "meta", "todos", "all",
    "jogadores", "jogo", "jogos", "time", "times", "gols", "gol", "dia", "dias", "semana", "ano",
}
CATCHPHRASES = [
    ("sombra", re.compile(r"\bsombra\w*", re.I)),
    ("draft", re.compile(r"\bdraft\w*", re.I)),
    ("bagre", re.compile(r"\bbagr\w*", re.I)),
    ("esquizobot", re.compile(r"\besquizobot\b", re.I)),
    ("axolotes", re.compile(r"\baxalot\w*|\baxolot\w*", re.I)),
    ("meta ai", re.compile(r"meta\s*ai", re.I)),
    ("canon", re.compile(r"!canon\b|\bc[aâ]none?\b", re.I)),
    ("diretoria", re.compile(r"\bdiretoria\b", re.I)),
    ("esquizofut", re.compile(r"\besquizofut\b", re.I)),
    ("desculpas e respeito", re.compile(r"desculpas\s+e\s+respeito", re.I)),
    ("dolomias", re.compile(r"\bdolomias\b", re.I)),
    ("estrategico", re.compile(r"\bestrat[eé]gic\w*", re.I)),
    ("careca", re.compile(r"\bcareca\w*", re.I)),
    ("vai chover", re.compile(r"vai\s+chover", re.I)),
    ("toma cachorro", re.compile(r"toma\s+cachorro", re.I)),
    ("nicogol", re.compile(r"nico\s*gol", re.I)),
]
NOISE_TYPES = {"senderKeyDistribution", "protocol", "messageContextInfo", "secretEncrypted", "unknown", "reaction", "pollUpdate", "stub"}
SINGLE_EMOJI = re.compile(r"^[\s\u2600-\u27bf\U0001f000-\U0001ffff\u200d\ufe0f]+$")
HIDDEN_MSG = re.compile(r"^(<[^>]*>|\[\w+\]|\.|null|mensagem apagada|esta mensagem foi apagada|voc[eê] apagou esta mensagem)$|arquivo anexado\)$", re.I)

def fold(s):
    return lista_mod.fold(s or "")


def canon_player(name, alias_map=None):
    n = (name or "").strip()
    if not n:
        return ""
    if alias_map:
        for _ in range(4):
            nxt = alias_map.get(n)
            if not nxt or nxt == n:
                break
            n = nxt
    return n


def build_alias_map(state, quem, case_fix=None):
    aliases = {}
    for k, v in (quem.get("merges") or {}).items():
        if isinstance(v, str) and v.strip():
            aliases[k.strip()] = v.strip()
    for k, v in (case_fix or {}).items():
        if isinstance(v, str) and v.strip():
            aliases[k.strip()] = v.strip()
    return aliases


def normalize_game_1008(g):
    """Game #1008 was OCR-dated 2024-12-10 / 2024/2 on the server; normalize in memory to 2026-12-10."""
    if g.get("n") == 1008 and g.get("date") == "2024-12-10":
        return {**g, "date": "2026-12-10", "season": "2026/2"}
    return g


def merge_2026_games(sheet_games, played, alias_map):
    by_date_key = set()
    all_games = []
    for raw in sheet_games:
        g = _clean_game(raw, alias_map)
        all_games.append(g)
        if g.get("date"):
            by_date_key.add(g["date"])
    for raw in played or []:
        g = _clean_game(normalize_game_1008(raw), alias_map)
        if g.get("date") and g["date"] not in by_date_key:
            all_games.append(g)
            by_date_key.add(g["date"])
    g26 = [g for g in all_games if str(g.get("date") or "").startswith("2026")]
    g26.sort(key=lambda x: (x.get("date") or "", x.get("n") or 0))
    return g26


def _clean_game(g, alias_map):
    teams = []
    for t in g.get("teams") or []:
        seen = {}
        players = []
        for p in t.get("players") or []:
            nm = canon_player(p[0], alias_map)
            row = [nm, int(p[1] or 0), int(p[2] or 0), int(p[3] or 0) if len(p) > 3 else 0, int(p[4] or 0) if len(p) > 4 else 0]
            if nm == "Sombra":
                players.append(row)
            elif nm in seen:
                prev = seen[nm]
                for i in (1, 2, 3, 4):
                    prev[i] += row[i]
            else:
                seen[nm] = row
                players.append(row)
        teams.append({**t, "players": players})
    return {**g, "teams": teams}


def agg_games(games):
    P = {}
    for g in games:
        for t in g["teams"]:
            res = t.get("res") or ""
            for p in t["players"]:
                nm, go, a, og, cap = p[0], p[1], p[2], p[3], p[4]
                if not nm or nm == "Sombra":
                    continue
                s = P.setdefault(nm, {"name": nm, "j": 0, "v": 0, "e": 0, "d": 0, "g": 0, "a": 0, "og": 0, "cap": 0, "pts": 0, "ga": 0})
                s["j"] += 1
                if res == "V":
                    s["v"] += 1; s["pts"] += 3
                elif res == "E":
                    s["e"] += 1; s["pts"] += 1
                elif res == "D":
                    s["d"] += 1
                s["g"] += go; s["a"] += a; s["og"] += og; s["cap"] += cap; s["ga"] += go + a
    for s in P.values():
        s["aprov"] = round(100 * s["pts"] / (3 * s["j"])) if s["j"] else 0
    return P


def football_stats(games_2026):
    total_goals = 0
    total_assists = 0
    total_og = 0
    by_season = collections.defaultdict(list)
    big_win = None
    high_score = None
    best_indiv = None
    teammate = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))  # p -> q -> [games, wins]
    opponent = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))  # p -> q -> [games, losses]
    best_game = {}
    seasons_played = collections.defaultdict(set)

    for g in games_2026:
        t0, t1 = g["teams"][0], g["teams"][1]
        gf0, gf1 = int(t0.get("gf") or 0), int(t1.get("gf") or 0)
        by_season[g.get("season") or "2026"].append(g)
        total_goals += gf0 + gf1
        margin = abs(gf0 - gf1)
        tot = gf0 + gf1
        if not big_win or margin > big_win["margin"]:
            big_win = {"n": g["n"], "date": g["date"], "margin": margin, "label": f"{t0['name']} {gf0}×{gf1} {t1['name']}"}
        if not high_score or tot > high_score["total"]:
            high_score = {"n": g["n"], "date": g["date"], "total": tot, "label": f"{t0['name']} {gf0}×{gf1} {t1['name']}"}
        for idx, t in enumerate((t0, t1)):
            opp = (t0, t1)[1 - idx]
            res = t.get("res") or ""
            mates = [p[0] for p in t["players"] if p[0] and p[0] != "Sombra"]
            opps = [p[0] for p in opp["players"] if p[0] and p[0] != "Sombra"]
            for p in t["players"]:
                nm, go, a, og = p[0], p[1], p[2], p[3]
                total_assists += a
                total_og += og
                if not nm or nm == "Sombra":
                    continue
                seasons_played[nm].add(g.get("season") or "2026")
                ga = go + a
                bg = best_game.get(nm)
                if not bg or (ga, go, g["date"]) > (bg["ga"], bg["g"], bg["date"]):
                    best_game[nm] = {"date": g["date"], "g": go, "a": a, "ga": ga, "score": f"{t['name']} {t['gf']}×{opp['gf']} {opp['name']}", "res": res}
                if not best_indiv or (go, a) > (best_indiv["g"], best_indiv["a"]):
                    best_indiv = {"name": nm, "date": g["date"], "g": go, "a": a, "score": f"{t['name']} {t['gf']}×{opp['gf']} {opp['name']}"}
                for m in mates:
                    if m != nm:
                        teammate[nm][m][0] += 1
                        if res == "V":
                            teammate[nm][m][1] += 1
                for o in opps:
                    opponent[nm][o][0] += 1
                    if res == "D":
                        opponent[nm][o][1] += 1

    overall = agg_games(games_2026)
    season_cards = []
    for s_name in sorted(by_season):
        sg = by_season[s_name]
        sp = list(agg_games(sg).values())
        max_j = max((x["j"] for x in sp), default=1)
        champ = sorted([x for x in sp if x["j"] >= max_j / 3], key=lambda x: (-x["pts"], -x["ga"], -x["g"]))[0]
        art = sorted(sp, key=lambda x: (-x["g"], -x["ga"]))[0]
        gar = sorted(sp, key=lambda x: (-x["a"], -x["ga"]))[0]
        season_cards.append({
            "season": s_name,
            "games": len(sg),
            "first_date": sg[0]["date"],
            "last_date": sg[-1]["date"],
            "champion": {"name": champ["name"], "pts": champ["pts"], "j": champ["j"], "v": champ["v"], "e": champ["e"], "d": champ["d"], "aprov": champ["aprov"]},
            "top_scorer": {"name": art["name"], "g": art["g"], "j": art["j"]},
            "top_assist": {"name": gar["name"], "a": gar["a"], "j": gar["j"]},
        })

    rows = list(overall.values())
    top_list = lambda key, tie="j", n=10: [
        {"name": x["name"], "v": x[key], "j": x["j"], "g": x["g"], "a": x["a"], "pts": x["pts"], "aprov": x["aprov"]}
        for x in sorted(rows, key=lambda x: (-x[key], -x[tie], x["name"]))[:n]
    ]
    per_player = {}
    for nm, st in overall.items():
        duplas = [(m, gw[0], gw[1]) for m, gw in teammate[nm].items() if gw[0] >= 3]
        duplas.sort(key=lambda x: (-(x[2] / x[1]), -x[2], -x[1], x[0]))
        dupla = {"name": duplas[0][0], "j": duplas[0][1], "v": duplas[0][2], "pct": round(100 * duplas[0][2] / duplas[0][1])} if duplas else None
        carrascos = [(o, gl[0], gl[1]) for o, gl in opponent[nm].items() if gl[1] >= 2]
        carrascos.sort(key=lambda x: (-x[2], -(x[2] / x[1]), -x[1], x[0]))
        carrasco = {"name": carrascos[0][0], "j": carrascos[0][1], "d": carrascos[0][2], "pct": round(100 * carrascos[0][2] / carrascos[0][1])} if carrascos else None
        per_player[nm] = {
            **st,
            "seasons": sorted(seasons_played[nm]),
            "best_game": best_game.get(nm),
            "dupla": dupla,
            "carrasco": carrasco,
        }

    pub = {
        "games": len(games_2026),
        "goals": total_goals,
        "assists": total_assists,
        "og": total_og,
        "unique_players": len(overall),
        "avg_goals": round(total_goals / len(games_2026), 1) if games_2026 else 0,
        "seasons": season_cards,
        "biggest_win": big_win,
        "highest_scoring": high_score,
        "best_single_game": best_indiv,
        "top_goals": top_list("g", "a"),
        "top_assists": top_list("a", "g"),
        "top_points": top_list("pts", "ga"),
        "top_games": top_list("j", "pts"),
    }
    return pub, per_player


def load_2026_messages(jsonl_path, wadb_path, senders_map, people_list, cfg=None):
    """Stitch 2026 BioFut messages from chat JSONL + optional read-only SQLite ingest DB."""
    cfg = cfg or {}
    group_id = cfg.get("group_id") or os.environ.get("BIOFUT_GROUP_ID", "")
    owner_name = cfg.get("owner_name") or ""
    bot_push_name = cfg.get("bot_push_name") or ""
    push_map = cfg.get("push_map") or {}
    t26 = int(dt.datetime(2026, 1, 1, 0, 0, 0, tzinfo=BRT).timestamp())
    msgs = []
    max_ts = t26
    with open(jsonl_path, encoding="utf-8") as f:
        for line in f:
            m = json.loads(line)
            ts = int(m.get("ts") or 0)
            if ts < t26:
                continue
            if ts > max_ts:
                max_ts = ts
            txt = (m.get("text") or "").replace("<Esta mensagem foi editada>", "").strip()
            raw_sn = (m.get("sender_name") or "").strip()
            raw_sender = (m.get("sender") or "").strip()
            key = raw_sn or raw_sender
            typ = m.get("type") or "export"
            if typ in NOISE_TYPES or not txt or HIDDEN_MSG.search(txt) or SINGLE_EMOJI.match(txt):
                continue
            if str(m.get("from_me")) == "1" and owner_name:
                who = owner_name
            elif raw_sn == "Meta AI" or "bot" in raw_sender:
                who = "Meta AI"
            else:
                who = senders_map.get(key) or senders_map.get(raw_sender) or push_map.get(raw_sn) or raw_sn or "?"
                if owner_name and who == owner_name and (txt.startswith("🤖") or txt.startswith("[ESQUIZOBOT]") or txt.startswith("[ESQUIZOFUT]")):
                    who = "ESQUIZOBOT"
            msgs.append({"ts": ts, "who": who, "text": txt, "type": typ})

    if wadb_path and group_id and os.path.exists(wadb_path):
        con = sqlite3.connect(Path(wadb_path).as_uri() + "?mode=ro", uri=True)
        mx = con.execute("select max(ts) from messages where chat_id=?", (group_id,)).fetchone()[0]
        scale = 1000 if mx and mx > 1e12 else 1
        rows = con.execute(
            "select ts, sender_name, type, text from messages where chat_id=? and ts > ? order by ts",
            (group_id, max_ts * scale),
        ).fetchall()
        con.close()
        for ts_raw, raw_sn, typ, txt in rows:
            ts = int(ts_raw // scale)
            t = (txt or "").replace("<Esta mensagem foi editada>", "").strip()
            if not t or HIDDEN_MSG.search(t) or SINGLE_EMOJI.match(t):
                continue
            if typ in ("reaction", "pollUpdate", "protocol", "secretEncrypted", "unknown", "stub"):
                continue
            # Skip pure SKD payloads that don't carry human chat text
            if typ == "senderKeyDistribution" and len(t) < 2:
                continue
            sn = (raw_sn or "").strip()
            if bot_push_name and sn == bot_push_name:
                is_bot = t.startswith("🤖") or t.startswith("[ESQUIZOBOT]") or t.startswith("[ESQUIZOFUT]") or "ESQUIZOBOT" in t[:28]
                who = "ESQUIZOBOT" if (is_bot or not owner_name) else owner_name
            elif sn == "Meta AI":
                who = "Meta AI"
            else:
                who = senders_map.get(sn) or push_map.get(sn) or sn or "?"
            msgs.append({"ts": ts, "who": who, "text": t, "type": typ})

    msgs.sort(key=lambda x: x["ts"])
    return msgs


def chat_and_list_stats(msgs, people_list, recorded_2026_dates, alias_map):
    months = collections.Counter()
    days = collections.Counter()
    by_who = collections.Counter()
    who_month = collections.defaultdict(collections.Counter)
    who_hour = collections.defaultdict(collections.Counter)
    who_words = collections.defaultdict(collections.Counter)
    bot_counts = collections.Counter()
    phrases = collections.Counter()
    msgs_for_lists = []

    for m in msgs:
        d = dt.datetime.fromtimestamp(m["ts"], tz=BRT)
        txt = m["text"]
        who = canon_player(m["who"], alias_map)
        is_bot = who in ("Meta AI", "ESQUIZOBOT")
        is_list = txt.count("\n") >= 6 and bool(lista_mod.parse_list(txt, m["ts"]))
        msgs_for_lists.append({"ts": m["ts"], "text": txt, "sender_name": who})
        months[d.month] += 1
        days[d.strftime("%Y-%m-%d")] += 1
        if is_bot:
            bot_counts[who] += 1
            continue
        if who in ("?", ""):
            continue
        by_who[who] += 1
        who_month[who][d.month] += 1
        who_hour[who][d.hour] += 1
        if not is_list:
            low = txt.lower()
            for label, rx in CATCHPHRASES:
                if rx.search(low):
                    phrases[label] += 1
            for w in re.findall(r"[a-zà-ú]{4,}", low):
                if w not in STOP_WORDS:
                    who_words[who][w] += 1

    canon_map = listas_mod.canon_names(people_list)
    list_report = listas_mod.build(msgs_for_lists, canon_map, recorded_2026_dates)
    list_by_person = {}
    for p in list_report["people"]:
        nm = canon_player(p["name"], alias_map)
        list_by_person[nm] = {
            "inscricoes": p.get("inscricoes", 0),
            "desistencias": p.get("desistencias", 0),
            "em_cima_da_hora": p.get("em_cima_da_hora", 0),
            "taxa": p.get("taxa", 0.0),
            "inscreve_h": p.get("inscreve_h"),
            "desiste_h": p.get("desiste_h"),
        }

    ranked_chatters = by_who.most_common()
    total_chatters = len(ranked_chatters)
    rank_of = {w: i + 1 for i, (w, _) in enumerate(ranked_chatters)}

    per_person = {}
    for who, count in ranked_chatters:
        tm = who_month[who].most_common(1)
        th = who_hour[who].most_common(1)
        fw = who_words[who].most_common(3)
        per_person[who] = {
            "msgs": count,
            "rank": rank_of[who],
            "total_chatters": total_chatters,
            "top_month": f"{MONTHS_PT[tm[0][0] - 1]} ({tm[0][1]})" if tm else None,
            "peak_hour": f"{th[0][0]:02d}h" if th else None,
            "top_words": [w for w, _ in fw],
            "list": list_by_person.get(who),
        }
    # Add players who appear in lists but had no direct text match
    for nm, lst in list_by_person.items():
        if nm not in per_person:
            per_person[nm] = {"msgs": 0, "rank": None, "total_chatters": total_chatters, "top_month": None, "peak_hour": None, "top_words": [], "list": lst}

    pub = {
        "total_msgs": sum(by_who.values()) + sum(bot_counts.values()),
        "human_msgs": sum(by_who.values()),
        "esquizobot_msgs": bot_counts["ESQUIZOBOT"],
        "meta_ai_msgs": bot_counts["Meta AI"],
        "active_senders": total_chatters,
        "monthly": [{"m": MONTHS_PT[i - 1], "n": months[i]} for i in range(1, 13)],
        "peak_days": [{"date": k, "n": v} for k, v in days.most_common(5)],
        "top_chatters": [{"name": w, "n": c} for w, c in ranked_chatters[:10]],
        "catchphrases": [{"term": k, "n": v} for k, v in phrases.most_common(12)],
        "flake_2026": list_report["flake"],
        "trophies_2026": list_report["trophies"],
    }
    return pub, per_person


def site_and_arcade_stats(state, events_path, canon_path, costs_path, alias_map):
    ev_total = 0
    ev_types = collections.Counter()
    if events_path and os.path.exists(events_path):
        with open(events_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                    ev_total += 1
                    ev_types[o.get("e") or o.get("type") or "other"] += 1
                except Exception:
                    continue

    canon_count = 0
    canon_by_who = collections.Counter()
    if canon_path and os.path.exists(canon_path):
        with open(canon_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                    canon_count += 1
                    a = canon_player(o.get("author") or "", alias_map)
                    if a:
                        canon_by_who[a] += 1
                except Exception:
                    continue

    ai_usd = 0.0
    ai_calls = 0
    if costs_path and os.path.exists(costs_path):
        with open(costs_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                    ai_usd += float(o.get("usd") or 0)
                    ai_calls += 1
                except Exception:
                    continue

    corre = state.get("corre") or {}
    corre_runs = 0
    corre_meters = 0
    corre_top = []
    for who, c in corre.items():
        if not isinstance(c, dict):
            continue
        corre_runs += int(c.get("runs") or 0)
        corre_meters += int((c.get("n") or {}).get("metros") or 0)
        if who != "Sombras":
            corre_top.append({"name": canon_player(who, alias_map), "best": int(c.get("best") or 0), "runs": int(c.get("runs") or 0)})
    corre_top.sort(key=lambda x: (-x["best"], x["name"]))

    cards = state.get("cards") or {}
    total_cards = sum(len(v) for v in cards.values() if isinstance(v, list))
    cromo = state.get("cromo") or {}
    duelo = state.get("duelo") or {}
    truco = state.get("truco") or {}
    mercados = state.get("mercados") or []
    bets_by = collections.Counter()
    for m in mercados:
        for b in m.get("bets") or []:
            bw = canon_player(b.get("who") or "", alias_map)
            if bw:
                bets_by[bw] += 1

    pub = {
        "events_total": ev_total,
        "corre_runs": corre_runs,
        "corre_km": round(corre_meters / 1000, 1),
        "corre_top5": corre_top[:5],
        "duelo_events": ev_types["duelo"],
        "truco_events": ev_types["truco"],
        "mercados_count": len(mercados),
        "cards_bought": total_cards,
        "cromadas_count": len(cromo),
        "canon_count": canon_count,
        "esquizobot_chats": ev_types["chat"],
        "ai_usd_total": round(ai_usd, 4),
        "ai_calls": ai_calls,
    }
    per_person = {}
    all_names = set(corre) | set(duelo) | set(truco) | set(cards) | set(bets_by) | set(canon_by_who)
    for raw in all_names:
        if raw == "Sombras":
            continue
        nm = canon_player(raw, alias_map)
        c = corre.get(raw) or {}
        d = duelo.get(raw) or {}
        tr = truco.get(raw) or {}
        per_person[nm] = {
            "corre_best": int(c.get("best") or 0),
            "corre_runs": int(c.get("runs") or 0),
            "corre_ach": len(c.get("ach") or []),
            "duelo_v": int(d.get("v") or 0),
            "duelo_d": int(d.get("d") or 0),
            "truco_v": int(tr.get("v") or 0),
            "truco_d": int(tr.get("d") or 0),
            "cards": len(cards.get(raw) or []),
            "bets": bets_by[nm],
            "canon": canon_by_who[nm],
        }
    return pub, per_person


def archetype_of(name, foot, chat, arcade, seasons):
    champs = {s["champion"]["name"] for s in seasons}
    arts = {s["top_scorer"]["name"] for s in seasons}
    gars = {s["top_assist"]["name"] for s in seasons}
    if name in champs:
        return ("Campeão 2026", "Fechou a temporada no topo da tabela com recibo.")
    if name in arts:
        return ("Artilheiro do Ano", "A bola procurou você na área em 2026.")
    if name in gars:
        return ("Garçom Oficial", "Entregou o passe limpo enquanto o resto discutia o draft.")
    if (chat.get("rank") or 999) <= 3:
        return ("Motor do Grupo", "Entre uma quinta e outra, o grupo não silencia com você online.")
    if (arcade.get("corre_best") or 0) >= 1200:
        return ("Corredor do Planet", "Chegou antes das 18h30 no Corre, Saul! mais vezes que o elenco na quadra.")
    if (arcade.get("cards") or 0) >= 4:
        return ("Colecionador Cromado", "Levou o mercado de cartas do BioFut mais a sério que a zaga.")
    lst = chat.get("list") or {}
    if lst.get("inscricoes", 0) >= 10 and lst.get("taxa", 1) <= 0.12:
        return ("Palavra de Honra", "Pôs o nome na lista e compareceu. Artigo raro em 2026.")
    if lst.get("desistencias", 0) >= 12:
        return ("Mestre do Arrego", "Presença garantida na lista... até o dia do jogo.")
    if (foot.get("j") or 0) >= 25:
        return ("Fiel à Pelada", "Não perdeu quinta nem sob garoa hipotética.")
    if (foot.get("g") or 0) >= 15:
        return ("Homem-Gol de Quinta", "Média alta mesmo nos dias de quadra molhada.")
    if (chat.get("msgs") or 0) >= 200:
        return ("Voz da Resenha", "Participação registrada em praticamente toda polêmica do trimestre.")
    if (foot.get("j") or 0) > 0:
        return ("Elenco de Apoio", "Fez parte oficial da história de 2026 na planilha.")
    return ("Lenda de Arquibancada", "Mais ativo no WhatsApp do que na súmula neste ano.")


def run_build(args):
    inp = Path(args.inputs)
    curated = json.loads(Path(args.curated).read_text(encoding="utf-8"))
    state = json.loads((inp / "state.json").read_text(encoding="utf-8"))
    quem = json.loads((inp / "quem.json").read_text(encoding="utf-8")) if (inp / "quem.json").exists() else {}
    senders_map = json.loads(Path(args.senders).read_text(encoding="utf-8"))
    people_list = json.loads(Path(args.people).read_text(encoding="utf-8"))["people"]
    cfg = curated.get("config") or {}
    alias_map = build_alias_map(state, quem, cfg.get("case_fix"))

    # Parse sheet.csv using server.sheet_games
    import server as srv
    sheet_raw = srv.sheet_games((inp / "sheet.csv").read_text(encoding="utf-8"))
    games_2026 = merge_2026_games(sheet_raw, state.get("played"), alias_map)
    foot_pub, foot_me = football_stats(games_2026)
    rec_dates = {g["date"] for g in games_2026 if g.get("date")}

    msgs = load_2026_messages(args.jsonl, args.wadb, senders_map, people_list, cfg)
    chat_pub, chat_me = chat_and_list_stats(msgs, people_list, rec_dates, alias_map)
    arc_pub, arc_me = site_and_arcade_stats(state, inp / "events.jsonl", inp / "canon.jsonl", inp / "costs.jsonl", alias_map)

    member_quotes = {canon_player(k, alias_map): v for k, v in (curated.get("member_quotes") or {}).items()}
    all_members = sorted((set(foot_me) | set(chat_me) | set(arc_me) | set(member_quotes)) - {"", "?", "Sombra", "Meta AI", "ESQUIZOBOT", "Sombras"})
    me_map = {}
    for nm in all_members:
        fm = foot_me.get(nm) or {"name": nm, "j": 0, "v": 0, "e": 0, "d": 0, "g": 0, "a": 0, "og": 0, "cap": 0, "pts": 0, "aprov": 0, "ga": 0, "seasons": [], "best_game": None, "dupla": None, "carrasco": None}
        cm = chat_me.get(nm) or {"msgs": 0, "rank": None, "total_chatters": chat_pub["active_senders"], "top_month": None, "peak_hour": None, "top_words": [], "list": None}
        am = arc_me.get(nm) or {"corre_best": 0, "corre_runs": 0, "corre_ach": 0, "duelo_v": 0, "duelo_d": 0, "truco_v": 0, "truco_d": 0, "cards": 0, "bets": 0, "canon": 0}
        badge, line = archetype_of(nm, fm, cm, am, foot_pub["seasons"])
        me_map[nm] = {
            "name": nm,
            "archetype": {"title": badge, "line": line},
            "football": fm,
            "chat": cm,
            "arcade": am,
            "quotes": member_quotes.get(nm, []),
        }

    pub = {
        "ready": True,
        "year": 2026,
        "built": dt.datetime.now(BRT).strftime("%Y-%m-%d %H:%M BRT"),
        "cutoff": "2026-12-22",
        "football": foot_pub,
        "chat": chat_pub,
        "arcade": arc_pub,
        "perolas": curated["perolas"],
        "sagas": curated["sagas"],
        "polls_ou": curated["polls_ou"],
        "supercopa_2026": curated["supercopa_2026"],
        "awards": curated["awards"],
    }
    me_out = {"year": 2026, "built": pub["built"], "aliases": alias_map, "members": me_map}

    Path(args.out_pub).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_pub).write_text(json.dumps(pub, ensure_ascii=False, indent=1), encoding="utf-8")
    Path(args.out_me).write_text(json.dumps(me_out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"games_2026={foot_pub['games']} goals={foot_pub['goals']} players={foot_pub['unique_players']}")
    print(f"seasons={[(s['season'], s['games'], s['champion']['name'], s['top_scorer']['name']) for s in foot_pub['seasons']]}")
    print(f"msgs_total={chat_pub['total_msgs']} human={chat_pub['human_msgs']} esquizobot={chat_pub['esquizobot_msgs']} meta_ai={chat_pub['meta_ai_msgs']}")
    print(f"flake_2026={chat_pub['flake_2026']} top3_chatters={chat_pub['top_chatters'][:3]}")
    print(f"members_me={len(me_map)} perolas={len(pub['perolas'])} awards={len(pub['awards'])}")
    print(f"wrote {args.out_pub} ({Path(args.out_pub).stat().st_size} B) and {args.out_me} ({Path(args.out_me).stat().st_size} B)")


def selftest():
    g = normalize_game_1008({"n": 1008, "date": "2024-12-10", "season": "2024/2", "teams": []})
    assert g["date"] == "2026-12-10" and g["season"] == "2026/2"
    raw = [
        {"n": 1, "date": "2026-03-01", "season": "2026/1", "teams": [
            {"name": "AZUL", "gf": 5, "ga": 2, "res": "V", "players": [["Mk", 2, 1, 0, 1], ["Ana", 3, 1, 0, 0]]},
            {"name": "PRETO", "gf": 2, "ga": 5, "res": "D", "players": [["Bob", 2, 0, 0, 1], ["Sombra", 0, 0, 0, 0]]},
        ]},
        {"n": 2, "date": "2026-03-08", "season": "2026/1", "teams": [
            {"name": "AZUL", "gf": 4, "ga": 1, "res": "V", "players": [["MK", 1, 2, 0, 0], ["Ana", 3, 0, 0, 1]]},
            {"name": "PRETO", "gf": 1, "ga": 4, "res": "D", "players": [["Bob", 1, 0, 0, 0]]},
        ]},
        {"n": 3, "date": "2026-03-15", "season": "2026/1", "teams": [
            {"name": "AZUL", "gf": 3, "ga": 2, "res": "V", "players": [["MK", 1, 0, 0, 0], ["Ana", 2, 1, 0, 0]]},
            {"name": "PRETO", "gf": 2, "ga": 3, "res": "D", "players": [["Bob", 2, 0, 0, 0]]},
        ]},
    ]
    merged = merge_2026_games(raw, [], {"Mk": "MK"})
    fp, fm = football_stats(merged)
    assert fp["games"] == 3 and fp["goals"] == 17 and "Sombra" not in fm and "Mk" not in fm and "MK" in fm
    assert fm["Ana"]["dupla"]["name"] == "MK" and fm["Ana"]["dupla"]["pct"] == 100
    assert fm["Bob"]["carrasco"]["d"] == 3
    print("build_retro selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.environ.get("BIOFUT_RETRO_INPUTS", os.path.join(os.environ.get("TEMP", "."), "biofut_retro_inputs")))
    ap.add_argument("--curated", default=str(HERE / "data" / "retro2026_curated.json"))
    ap.add_argument("--jsonl", default=os.environ.get("BIOFUT_CHAT_JSONL", ""))
    ap.add_argument("--wadb", default=os.environ.get("BIOFUT_WADB", ""))
    ap.add_argument("--senders", default=os.environ.get("BIOFUT_SENDERS", ""))
    ap.add_argument("--people", default=os.environ.get("BIOFUT_PEOPLE", ""))
    ap.add_argument("--out-pub", default=str(HERE / "data" / "retro2026.json"))
    ap.add_argument("--out-me", default=str(HERE / "data" / "retro2026_me.json"))
    run_build(ap.parse_args())
