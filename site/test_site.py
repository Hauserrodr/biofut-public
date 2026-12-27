"""Self-check: python test_site.py  (needs biofut.json with the GLM block: build_data.py, or --refit)"""
import base64, math, sys

import server
from server import DATA, sign, signed_name, too_many_fails, WELCOME, apply, balance, minted, new_state, odds, sheet_games, unsynced
import tempfile
from pathlib import Path
PHONES0, HERE0, BOT_POST0 = server.PHONES, server.HERE, server.bot_post
server.DRAFT_OPENS = ""  # the noon gate is checked once below; the rest of the file drafts whenever

BASE = minted(DATA["games"])

# Draft: snake order A, B, B, A; undo; both captains confirm.
st = new_state()
st["match"]["date"] = "2026-10-08"
for n in ["Victor", "Canova", "c", "d", "e", "f"]:
    apply(st, "signup", {"name": n})
apply(st, "signup", {"name": "victor"})  # case-insensitive dedupe
assert len(st["match"]["confirmed"]) == 6
apply(st, "signup", {"name": "g"}); apply(st, "unconfirm", {"name": "g"}); apply(st, "unconfirm", {"name": "nobody"})  # leaving costs LEAVE, once
assert balance(st, BASE, "g") == WELCOME - server.LEAVE and balance(st, BASE, "nobody") == WELCOME and len(st["match"]["confirmed"]) == 6
server.DRAFT_OPENS, st["match"]["date"] = "12:00", "2099-10-08"
try:
    apply(st, "draft_start", {"captains": ["Victor", "Canova"]}); raise AssertionError("a draft before noon of its day must wait")
except ValueError as e:
    assert "meio-dia" in str(e) and "08/10" in str(e), e
server.DRAFT_OPENS, st["match"]["date"] = "", "2026-10-08"
apply(st, "draft_start", {"captains": ["Victor", "Canova"]})
d = st["match"]["draft"]
try:
    apply(st, "draft_pick", {"captain": "Victor", "player": "c"}); raise AssertionError("no pick before the coin")
except ValueError:
    pass
# Who starts: coin (blind, a tie flips again) or both naming the same captain; a disagreement is a note, not a start.
apply(st, "draft_flip", {"captain": "Victor", "choice": "cara"}); apply(st, "draft_flip", {"captain": "Canova", "choice": "cara"})
assert d["first"] is None and d["flip"] == {} and "De novo" in d["note"], d
apply(st, "draft_flip", {"captain": "Victor", "choice": "Victor"}); apply(st, "draft_flip", {"captain": "Canova", "choice": "cara"})
assert d["first"] is None and "concordarem" in d["note"], d
apply(st, "draft_flip", {"captain": "Canova", "choice": "coroa"}); apply(st, "draft_flip", {"captain": "Victor", "choice": "cara"})
assert d["first"] == {"cara": "Victor", "coroa": "Canova"}[d["coin"]["result"]] and d["captains"][0] == d["first"] and "note" not in d, d
pub = server.public_state(st)["match"]["draft"]
assert pub["flip"] == ["Canova", "Victor"] and pub["votes"] == 0 and pub["first"] == d["first"], "the choices and the ballots stay on the server"
pub = server.public_state(st)
assert len(pub["gols"]) == 2 and set(pub["odds"]) == {"A", "E", "B"}, "the draft shows the odds and the expected score"
d["first"] = d["captains"][0] = "Victor"; d["captains"][1] = "Canova"; d["teams"] = {"Victor": ["Victor"], "Canova": ["Canova"]}  # a known order for the rest
for p in ["c", "d", "e", "f"]:
    apply(st, "draft_pick", {"captain": "Victor" if p in ("c", "f") else "Canova", "player": p})
apply(st, "draft_undo", {})
assert st["match"]["draft"]["teams"]["Victor"] == ["Victor", "c"]
apply(st, "draft_pick", {"captain": "Victor", "player": "f"})
for cap in ("Victor", "Canova"):
    apply(st, "draft_confirm", {"captain": cap})
# Redraft vote: a whole team plus half of the other; captains don't vote; Modo Ditador (both) closes the vote.
import copy
v = copy.deepcopy(st)
for bad in ({"voter": "Victor", "ok": True}, {"voter": "nobody", "ok": True}):
    try:
        apply(v, "redraft_vote", bad); raise AssertionError(bad)
    except ValueError:
        pass
apply(v, "redraft_vote", {"voter": "c", "ok": True}); apply(v, "redraft_vote", {"voter": "d", "ok": False})
assert v["match"]["draft"]["ok"] == ["Victor", "Canova"], "c + f is not the whole Time Victor yet"
apply(v, "redraft_vote", {"voter": "f", "ok": True})  # Time Victor (c, f) whole; Time Canova (d, e): d no -> 0 of 2 < half
assert v["match"]["draft"]["ok"] == ["Victor", "Canova"]
apply(v, "redraft_vote", {"voter": "e", "ok": True})  # 1 of 2 = half
dv = v["match"]["draft"]
assert dv["ok"] == [] and dv["teams"] == {"Victor": ["Victor"], "Canova": ["Canova"]} and dv["votes"] == {} and dv["first"] == "Victor" and "Time Victor inteiro" in dv["redraft"], dv
v = copy.deepcopy(st)
apply(v, "draft_ditador", {"captain": "Victor"}); apply(v, "redraft_vote", {"voter": "c", "ok": True})
apply(v, "draft_ditador", {"captain": "Canova"})
assert v["match"]["draft"]["ditador"] == ["Victor", "Canova"] and v["match"]["draft"]["votes"] == {}
try:
    apply(v, "redraft_vote", {"voter": "c", "ok": True}); raise AssertionError("ditador")
except ValueError:
    pass
apply(v, "draft_ditador", {"captain": "Canova", "on": False}); apply(v, "redraft_vote", {"voter": "c", "ok": True})
assert v["match"]["draft"]["votes"] == {"c": True}

# BioBet: stake leaves the wallet, the draft locks, a winning bet pays floor(stake * odds).
assert balance(st, BASE, "c") == WELCOME and BASE["Victor"] == WELCOME + 174 + 125
apply(st, "bet", {"bettor": "c", "pick": "A", "stake": 4}, DATA, BASE)
apply(st, "bet", {"bettor": "d", "pick": "B", "stake": 10}, DATA, BASE)
for bad in ({"bettor": "e", "pick": "A", "stake": WELCOME + 1}, {"bettor": "e", "pick": "X", "stake": 1}, {"bettor": "e", "pick": "A", "stake": 1.5}):
    try:
        apply(st, "bet", bad, DATA, BASE); raise AssertionError(bad)
    except ValueError:
        pass
try:
    apply(st, "draft_undo", {}); raise AssertionError("draft must lock after a bet")
except ValueError:
    pass
odd_a = st["match"]["bets"][0]["odds"]
apply(st, "close_match", {"score": [5, 3], "stats": {"c": [2, 1], "Victor": [3, 0]}}, DATA, BASE)
g = st["played"][0]
assert g["season"] == "2026/2" and [t["res"] for t in g["teams"]] == ["V", "D"] and g["teams"][0]["players"][1] == ["c", 2, 1, 0, 0]
assert balance(st, BASE, "c") == WELCOME - 4 + int(4 * odd_a) + server.PLAY and minted([g])["c"] == WELCOME + 3 and balance(st, BASE, "d") == WELCOME - 10 + server.PLAY
assert st["match"]["confirmed"] == [] and st["casa"] == 1, "the house keeps 4.2% of the 14 coins bet"
assert server.card_prices(DATA["games"])["Victor"] == (174 + 125) // 2  # #36: half the career goals + assists

# Cancelled match refunds open bets.
st2 = new_state()
st2["match"] = {"date": "", "confirmed": ["x", "y"], "draft": {"captains": ["x", "y"], "teams": {"x": ["x"], "y": ["y"]}, "ok": ["x", "y"]}, "bets": []}
apply(st2, "bet", {"bettor": "x", "pick": "E", "stake": 7}, DATA, BASE)
apply(st2, "new_match", {"date": "2026-10-15"})
assert balance(st2, BASE, "x") == WELCOME and st2["match"]["date"] == "2026-10-15"
assert st2["cancelados"][0]["bets"][0]["bettor"] == "x", "the BioBet history keeps a cancelled game's bets"

# BioBet mercados: the losing side's coins go to the winners by stake and no coin is lost; the list, the tabela and the
# draft decide; nobody bets on their own name, the list stays out of jogadores, a capitao bettor can't captain early.
import datetime as _dt
from server import kickoff, new_mercado, bet_mercado, pay, settle
D15 = "2026-10-15"
K = kickoff(D15)
assert K == _dt.datetime(2026, 10, 15, 21, 30, tzinfo=_dt.timezone.utc).timestamp() and kickoff(D15, "20:00") == K + 5400
t0, cash = K - 3 * 86400, {n: 50 for n in "abcdef"} | {"pobre": 2}
st3 = new_state()
st3["match"].update(date=D15, confirmed=["Zé", "e"])
for kind, by, body, now in (("lista", "Zé", {"p": "Zé"}, t0), ("lista", "a", {"p": "Zé"}, t0), ("capitao", "a", {"h": 8}, t0),
                            ("jogadores", "a", {"n": 1}, t0), ("x", "a", {}, t0), ("lista", "a", {"p": "Rafo", "min": 0}, t0),
                            ("jogo", "a", {}, K - 86400)):
    try:
        new_mercado(st3, kind, by, body, now); raise AssertionError((kind, body))
    except ValueError:
        pass
m1 = new_mercado(st3, "lista", "a", {"p": "Rafo", "min": 3}, t0)
assert m1["text"] == "Rafo vai entrar na lista do jogo de 15/10" and m1["fecha"] == K - 86400
try:
    new_mercado(st3, "lista", "b", {"p": "Rafo"}, t0); raise AssertionError("same bet twice")
except ValueError:
    pass
for who, side, stake in (("a", "sim", 5), ("d", "sim", 3), ("b", "não", 3), ("c", "não", 4)):
    bet_mercado(st3, cash, who, 1, side, stake, t0)
for who, side, stake, now in (("e", "sim", 2, t0), ("e", "talvez", 5, t0), ("a", "não", 5, t0), ("Rafo", "sim", 5, t0),
                              ("pobre", "sim", 3, t0), ("e", "sim", 5, K - 86400), ("e", "sim", 3.5, t0)):
    try:
        bet_mercado(st3, cash, who, 1, side, stake, now); raise AssertionError((who, side, stake))
    except ValueError:
        pass
assert balance(st3, cash, "a") == 45
assert [b["odds"] for b in m1["bets"]] == [None, None, 3.51, 2.05], "the pot's odds when each one bet"
note = pay(st3, m1, "sim", t0)  # pot 15: the house 1, the losers' other 6 to stakes 5 and 3 (3.75, 2.25), the extra coin to a
assert [b["pay"] for b in m1["bets"]] == [9, 5, 0, 0] and sum(x["amount"] for x in st3["ledger"]) == -1 == -st3["casa"], m1["bets"]
assert m1["status"] == "sim" and m1["casa"] == 1 and "a, d levam 6 moedas, a casa 1." in note
s8 = new_state()  # the house never takes more than the losers put in
m8 = {"id": 8, "text": "x", "bets": [{"who": "a", "side": "sim", "stake": 39}, {"who": "b", "side": "não", "stake": 1}]}
pay(s8, m8, "sim", t0)
assert [b["pay"] for b in m8["bets"]] == [39, 0] and s8["casa"] == 1
m2 = new_mercado(st3, "jogadores", "a", {"n": 3}, t0)
try:
    bet_mercado(st3, cash, "e", m2["id"], "sim", 1, t0); raise AssertionError("on the list")
except ValueError:
    pass
bet_mercado(st3, cash, "a", m2["id"], "sim", 2, t0)
m3 = new_mercado(st3, "capitao", "b", {"h": 6}, t0)
m4 = new_mercado(st3, "capitao", "b", {"h": 24}, t0)
m5 = new_mercado(st3, "jogo", "b", {}, t0)
bet_mercado(st3, cash, "b", m5["id"], "não", 2, t0)
assert settle(st3, t0) == [] and m2["status"] == "aberta"
assert settle(st3, K - 86400) == [None] and (m3["status"], m4["status"]) == ("aberta", "não"), "24 h before: no captains yet"
st3["match"]["caps_at"] = K - 10 * 3600
st3["match"]["confirmed"].append("Rafo")
settle(st3, K)
assert (m2["status"], m3["status"], m5["status"]) == ("sim", "sim", "aberta") and m2["back"] and balance(st3, cash, "a") == 54
st3["played"].append({"date": D15})
settle(st3, K + 3600)
assert m5["status"] == "sim" and m5["back"] and balance(st3, cash, "b") == 47
m6 = {"id": 9, "kind": "jogo", "date": "2026-10-22", "kick": kickoff("2026-10-22"), "bets": [], "status": "aberta"}
st3["mercados"].append(m6)
settle(st3, m6["kick"] + 86400)
assert m6["status"] == "aberta" and settle(st3, m6["kick"] + server.GRACE + 1) == [None] and m6["status"] == "não"
st4 = new_state()  # far in the future, so the real clock is before the captains' deadline
st4["match"].update(date="2099-10-15", confirmed=["a", "b", "c"])
m7 = new_mercado(st4, "capitao", "c", {"h": 12})
bet_mercado(st4, cash, "a", m7["id"], "não", 1)
try:
    apply(st4, "draft_start", {"captains": ["a", "b"]}); raise AssertionError("a bet on the captains' deadline")
except ValueError as e:
    assert "a apostou" in str(e)
apply(st4, "draft_start", {"captains": ["b", "c"]})
assert st4["match"]["caps_at"]
apply(st4, "new_match", {"date": "2099-10-22"})
assert server.snap(st4, "2099-10-15")["caps_at"] and server.snap(st4, "2099-10-15")["confirmed"] == ["a", "b", "c"]

# Sheet rows -> games: d/m dates, cup without date, stray 3rd team, bogus score cell, SOMBRA.
row = lambda ano, n, gf, ga, res, season, data, team, name, gl="", ast="", og="", cap="": \
    [ano, "", str(n), "", "", "", str(gf), str(ga), res, "", season, data, team, name, gl, ast, og, cap]
csv_text = "\n".join(",".join(r) for r in [row("Ano", "x", "", "", "", "", "", "", "")] + [
    row("2026", 300, 2, 1, "V", "2026/2", "1/10", "AXOLOTES", "Victor", "2", "", "", "1"),
    row("2026", 300, 1, 2, "D", "2026/2", "1/10", "Time B", "SOMBRA", "", "", "1"),
    row("2026", 300, 2959, 0, "V", "2026/2", "1/10", "lixo", "Ghost", "9"),
    row("2019", 1, 99, 6, "V", "2019/1", "27/05/2019", "PAVÕES", "Bruno", "3"),
    row("2019", 1, 6, 99, "D", "2019/1", "27/05/2019", "PAPAGAIOS", "Dan", "6"),
    row("2025", 280, 0, 0, "E", "IV COPA", "", "LOBOS", "Matte"),
    row("2025", 280, 0, 0, "E", "IV COPA", "", "URSOS", "Guih"),
    row("1899", 301, 0, 0, "", "", "", "", ""),
])
sg = sheet_games(csv_text)
assert [g["n"] for g in sg] == [1, 280, 300], sg
assert sg[0]["date"] == "2019-05-27" and [(t["gf"], t["ga"], t["res"]) for t in sg[0]["teams"]] == [(3, 6, "D"), (6, 3, "V")]
assert sg[1]["date"] is None and sg[1]["season"] == "IV COPA"
assert sg[2]["date"] == "2026-10-01" and [t["name"] for t in sg[2]["teams"]] == ["AXOLOTES", "Time B"]
assert sg[2]["teams"][0]["players"] == [["Victor", 2, 0, 0, 1]] and sg[2]["teams"][1]["players"][0][0] == "Sombra"

# Once the sheet has a site-recorded game's date, the sheet's copy wins (no double goals/coins).
assert unsynced(st["played"], sg) == st["played"]
assert unsynced(st["played"], sg + [{**g, "n": 302}]) == []

# BioBet GLM (glm.py with the shipped coefficients): the odds are a distribution, symmetric, and favour the stronger team.
import glm
M = DATA["model"]
assert M["kind"] == "poisson_glm" and len(M["coef"]) == len(M["mu"]) == len(M["sd"]) == len(glm.FEATURES), "biofut.json has no GLM block"
for la, lb in ((0.5, 0.5), (6.1, 5.4), (1.0, 9.0), (12.0, 3.0)):
    w, e, l = glm.outcome(la, lb)
    assert abs(w + e + l - 1) < 1e-9 and min(w, e, l) > 0, (la, lb, w, e, l)
    pois = lambda lam, k: math.exp(-lam) * lam ** k / math.factorial(k)  # brute force over the score grid
    assert abs(e - sum(pois(la, k) * pois(lb, k) for k in range(60))) < 1e-9
    assert abs(w - sum(pois(la, i) * pois(lb, j) for i in range(60) for j in range(i))) < 1e-9
assert glm.outcome(4, 4)[0] == glm.outcome(4, 4)[2] and glm.outcome(5, 3)[0] > glm.outcome(3, 5)[0]
a, b = [p[0] for p in DATA["games"][-1]["teams"][0]["players"]], [p[0] for p in DATA["games"][-1]["teams"][1]["players"]]
pa, pe, pb, ga, gb = server.predict(DATA, a, b)
qa, qe, qb, hb, ha = server.predict(DATA, b, a)
assert abs(pa + pe + pb - 1) < 1e-9 and 0 < ga < 30 and 0 < gb < 30, (pa, pe, pb, ga, gb)
assert abs(pa - qb) < 1e-12 and abs(pe - qe) < 1e-12 and abs(ga - ha) < 1e-12, "swapping the teams swaps the odds"
pa, pe, pb, ga, gb = server.predict(DATA, a, list(a))
assert abs(pa - pb) < 1e-12 and abs(ga - gb) < 1e-12, "the same team on both sides is a coin flip"
o = odds(DATA, a, b)
assert set(o) == {"A", "E", "B"} and abs(sum(1 / v for v in o.values()) - 1) < 0.01 and all(v > 1 for v in o.values()), o
# The six regulars (20+ games) with the best win rate against the six with the worst: the first must be the favourite,
# and a team of three of each sits in between.
tab, _ = glm.player_table(DATA["games"])
games_of = {}
for _g in DATA["games"]:
    for _t in _g["teams"]:
        for _p in _t["players"]:
            games_of[_p[0]] = games_of.get(_p[0], 0) + 1
reg = sorted((p for p in tab if games_of[p] >= 20 and p != "Sombra"), key=lambda p: tab[p]["win"])
weak, strong, mixed = reg[:6], reg[-6:], reg[:3] + reg[-3:]
pa, pe, pb, ga, gb = server.predict(DATA, strong, weak)
assert pa > 0.6 > pb and ga > gb, (pa, pe, pb, ga, gb)
assert server.predict(DATA, strong, mixed)[0] > 0.5 > server.predict(DATA, weak, mixed)[0], "half-strong sits in between"

# login cookie: round trip, tamper, expiry, bound to the IP; PIN lockout
assert server.session(sign("Dan", "1.1.1.1", now=server.STALE_BEFORE - 1)) is None, "signed under the stale phones.json"
server.STALE_BEFORE = 0
t = sign("Gab", "1.1.1.1", now=1000)
assert signed_name(t, "1.1.1.1", now=1001) == "Gab"
assert signed_name(t, "2.2.2.2", now=1001) is None and server.session(t, now=1001) == ("Gab", "1.1.1.1", ""), "new IP: log in again"
assert signed_name(t[:-1] + ("0" if t[-1] != "0" else "1"), "1.1.1.1", now=1001) is None
assert signed_name(sign("Dan", "1.1.1.1", now=1000).split(".")[0] + "." + t.split(".")[1], "1.1.1.1", now=1001) is None
assert signed_name(t, "1.1.1.1", now=1000 + server.SESSION_DAYS * 86400 + 1) is None
assert signed_name("", "", now=1) is None and signed_name("lixo", "", now=1) is None
import base64 as _b64, hashlib as _hl, hmac as _hm, json as _js  # an old name + PIN cookie (no IP) is logged out
_old = _b64.urlsafe_b64encode(_js.dumps(["Gab", 9e9]).encode()).decode()
assert server.session(_old + "." + _hm.new(server.KEY, _old.encode(), _hl.sha256).hexdigest()) is None
_mid = _b64.urlsafe_b64encode(_js.dumps(["Zé Zap", 9e9, "1.1.1.1"]).encode()).decode()  # nor one from before the "~" rule (no number)
assert server.session(_mid + "." + _hm.new(server.KEY, _mid.encode(), _hl.sha256).hexdigest()) is None

# "stay in when the IP changes", asked after the login: only a valid cookie from this IP turns into an any-IP one
t = server.sign("Fischer", "1.1.1.1", "pk1")
k = server.keep_token(t, "1.1.1.1")
assert server.signed(k, "8.8.8.8") == server.signed(t, "1.1.1.1"), "same member, now from any IP"
assert server.keep_token(t, "9.9.9.9") is None, "a cookie stolen to another IP can't be widened"
assert server.keep_token(t[:-1] + ("1" if t[-1] == "0" else "0"), "1.1.1.1") is None and server.keep_token("", "1.1.1.1") is None

# WhatsApp login: strict numbers, the bot's answers, the per-number limit
vp = server.valid_phone
assert vp("(51) 90000-0003") == vp("+55 51 90000-0003") == vp("5551900000003") == "5551900000003"
assert vp("90000-0003") is None and vp("51 0000-0003") is None and vp("(01) 90000-0003") is None, "no DDD / no 9 / bad DDD"
assert vp("+1 415 555 2671") == "14155552671" and vp("+351912345678") == "351912345678"
assert vp("51900000003a") is None and vp("+5551 0000 0003") is None and vp("") is None and vp("+1234") is None
bot = {"/login": {"ok": True}}
server.bot_post = lambda route, obj: bot[route]
out, code = server.login_start("(51) 90000-0003", "1.1.1.1", now=100)
assert code == 200 and set(out) == {"id"} and server.LOGINS[out["id"]]["phone"] == "5551900000003", "the code never reaches the page"
real = server.LOGINS[out["id"]]["code"]
assert server.login_status(out["id"], "1.1.1.1", now=101) == (None, None, ""), "waiting for the code"
assert server.login_code(out["id"], "1.1.1.1", "x" + real)[1] == 400 and server.login_status(out["id"], "1.1.1.1", now=101)[0] is None
assert server.login_code(out["id"], "9.9.9.9", real)[1] == 404, "another IP can't type it"
assert server.login_code(out["id"], "1.1.1.1", real) == ({"ok": True}, 200)
assert server.login_status(out["id"], "9.9.9.9", now=101)[1], "another IP can't pick it up"
assert server.login_status(out["id"], "1.1.1.1", now=100 + 601)[1], "expired"
QUEM0, server.PHONES, server.HERE, server.QUEM = server.QUEM, Path(tempfile.mkdtemp()) / "none.json", Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "q.json"
assert server.login_status(out["id"], "1.1.1.1", now=101) == ("~Tel 0003", None, server.phone_pk("5551900000003")), "a number no list knows: unverified"
assert server.login_status(out["id"], "1.1.1.1", now=101)[1], "used once"
bot["/login"] = {"ok": False, "error": "esse número não está no grupo do BioFut"}
assert server.login_start("+1 415 555 2671", "1.1.1.1") == ({"error": bot["/login"]["error"]}, 502)
assert [server.login_start("51900000003", "1.1.1.1")[1] for _ in range(3)] == [502, 502, 429], "3 an hour per number"
assert server.login_start("51 9", "1.1.1.1")[1] == 400
server.PHONES, server.HERE, server.bot_post, server.QUEM = PHONES0, HERE0, BOT_POST0, QUEM0
assert not any(too_many_fails("1.2.3.4", failed=True) for _ in range(9)) and too_many_fails("1.2.3.4", failed=True)
assert not too_many_fails("5.6.7.8")

# Review queue, in a temp dir: inbox -> pending -> approve / reject / auto-release after 6 h.
import json, tempfile, time
from pathlib import Path
tmp = Path(tempfile.mkdtemp())
server.REVIEW, server.INBOX, server.AVISOS, server.STATE, server.WIKI = tmp / "review.json", tmp / "inbox", tmp / "avisos.jsonl", tmp / "state.json", tmp / "wiki"
server.INBOX.mkdir(); server.WIKI.mkdir()
for f in ("member.json", "public.json"):
    (server.WIKI / f).write_text(json.dumps({"pages": [{"slug": "p", "bits": ["old", "keep"]}], "bits": {"old": {"title": "o"}, "keep": {"title": "k"}}, "chats": {}}))
wiki_item = {"kind": "wiki", "title": "Wiki: 1 entra, 1 sai", "payload": {
    "ops": [{"page": "p", "order": ["new", "keep"]}], "bits": {"new": {"title": "n", "ref": "c1"}}, "chats": {"c1": [["10:00", "Dan", "kkk"]]}}}
sumula = {"kind": "sumula", "title": "Súmula 2026-10-08", "payload": {"date": "2026-10-08", "games": [{"team_a": "A", "team_b": "B", "score_a": 2, "score_b": 1,
          "players_a": [{"name": "Victor", "goals": 2, "assists": 0, "own_goals": 0}], "players_b": [{"name": "Dan", "goals": 0, "assists": 1, "own_goals": 1}]}]}}
for i, it in enumerate((wiki_item, sumula, {"kind": "lixo"})):
    (server.INBOX / f"{i}.json").write_text(json.dumps(it))
notes = server.review_tick(now=1000)
assert len(notes) == 3 and "inválido" in notes[2] and not list(server.INBOX.iterdir())
assert [x["status"] for x in server.load_review()] == ["pending", "pending"]
server.review_act(1, "approve")
m, p = (json.loads((server.WIKI / f).read_text()) for f in ("member.json", "public.json"))
assert m["pages"][0]["bits"] == ["new", "keep"] and set(m["bits"]) == {"new", "keep"} and m["bits"]["new"]["ref"] == "c1" and "c1" in m["chats"]
assert "ref" not in p["bits"]["new"] and "old" not in p["bits"]
try:
    server.review_act(1, "reject"); raise AssertionError("decided twice")
except ValueError:
    pass
assert server.review_tick(now=1000 + server.COOLDOWN - 1) == []
assert "6 h" in server.review_tick(now=1000 + server.COOLDOWN)[0]
g = server.load_state()["played"][0]
assert g["date"] == "2026-10-08" and g["teams"][1]["players"] == [["Dan", 0, 1, 1, 0]] and [t["res"] for t in g["teams"]] == ["V", "D"]
assert [x["status"] for x in server.load_review()] == ["approved", "auto"] and "payload" not in server.log_view()[0]

# Listas and plain avisos through the inbox: listas waits like the rest, an aviso only goes to the group.
(server.INBOX / "a.json").write_text(json.dumps({"kind": "aviso", "title": "", "payload": {"text": "12 fotos legendadas"}}))
(server.INBOX / "b.json").write_text(json.dumps({"kind": "listas", "title": "Listas", "payload": {"people": [], "flake": 0.3}}))
server.LISTAS = tmp / "listas.json"
notes = server.review_tick(now=5000)
assert notes[0] == "🤖 12 fotos legendadas" and "#3 Listas" in notes[1] and len(server.load_review()) == 3
server.review_act(3, "approve")
assert json.loads(server.LISTAS.read_text())["flake"] == 0.3

# Google Sheet changes wait in the queue: one pending item updated in place, approve swaps the games, reject sticks.
server.SHEET_CACHE = tmp / "sheet.csv"
server.use_games(sg)
assert server.propose_sheet(csv_text) is None  # same games: nothing to review
csv2 = csv_text.replace(",".join(row("2026", 300, 2, 1, "V", "2026/2", "1/10", "AXOLOTES", "Victor", "2", "", "", "1")),
                        ",".join(row("2026", 300, 2, 1, "V", "2026/2", "1/10", "AXOLOTES", "Victor", "3", "", "", "1")))
csv3 = csv2 + "\n" + "\n".join(",".join(r) for r in [row("2026", 302, 1, 0, "V", "2026/2", "8/10", "A", "Dan", "1"),
                                                     row("2026", 302, 0, 1, "D", "2026/2", "8/10", "B", "Guih")])
note = server.propose_sheet(csv2, now=9000)
assert "#4" in note and "~ #300 2026-10-01 AXOLOTES 2x1 Time B" in note, note
assert server.propose_sheet(csv2) is None  # already waiting
assert "atualizado" in server.propose_sheet(csv3) and "+ #302" in server.load_review()[-1]["payload"]["diff"][0]
assert len(server.load_review()) == 4 and server.load_review()[-1]["created"] == 9000  # the 6 h clock didn't restart
assert server.DATA["games"][2]["teams"][0]["players"][0][1] == 2  # nothing live yet
server.review_act(4, "approve")
assert [g["n"] for g in server.DATA["games"]] == [1, 280, 300, 302] and server.DATA["games"][2]["teams"][0]["players"][0][1] == 3
assert server.SHEET_CACHE.read_text() == csv3 and "csv" not in server.load_review()[-1]["payload"]
assert server.propose_sheet(csv3) is None
assert "#5" in server.propose_sheet(csv2)  # someone deletes game 302 again
server.review_act(5, "reject")
assert server.propose_sheet(csv2) is None and len(server.load_review()) == 5  # a rejected copy isn't proposed again
assert "#6" in server.propose_sheet(csv_text)
assert "descartada" in server.propose_sheet(csv3) and server.load_review()[-1]["status"] == "obsolete"
assert "#7" in server.propose_sheet(csv_text, now=1)
assert "6 h" in server.review_tick(now=1 + server.COOLDOWN)[0] and len(server.DATA["games"]) == 3  # unreviewed: ships itself

# Súmula photo from the bot: a meme is dropped, a match sheet joins the queue with its photo; release pushes it to the sheet hook.
import http.server, threading, sumula
server.REVIEW_MEDIA, server.OCR_BUDGET = tmp / "media", tmp / "ocr.json"
fake = {"is_sumula": True, "date": None, "games": [{"team_a": "Preto", "team_b": "Verde", "score_a": None, "score_b": None,
        "players_a": [{"name": "VICTOR", "goals": 4, "captain": True}], "players_b": [{"name": "Hanauer", "goals": 1}]}]}
sumula.ask = lambda img, roster, *t: fake if img == b"sheet" else {"is_sumula": False}
server.ocr_photo(b"meme", "2026-10-09", "Fulano")
assert not list(server.INBOX.glob("*.json"))
server.ocr_photo(b"sheet", "2026-10-09", "Fulano")
server.review_tick(now=5000)
it = server.load_review()[-1]
p = it["payload"]
assert it["kind"] == "sumula" and p["date"] == "2026-10-09" and (server.REVIEW_MEDIA / p["image"]).exists(), it
assert p["games"][0]["score_a"] == 4 and p["games"][0]["players_a"][0]["written"] == "VICTOR" and p["games"][0]["players_a"][0]["name"] == "Victor", p  # name mapped to the sheet's spelling
got = []
real_push, server.sheet.ID = server.sheet.push, "fake-id"
server.sheet.push = lambda games, who="": got.append(games) or [300]
server.review_act(it["id"], "approve")
it = server.load_review()[-1]
assert it["sheet"] == "ok: jogo 300" and got[0][0]["teams"][0]["players"][0][4] == 1, (it, got)  # captain flag reaches the sheet
assert server.load_state()["played"][-1]["sumula"] == p["image"] and (server.WIKI / "media" / p["image"]).exists()  # #34: the open game shows it
# the group checks it (conferir_grupo): text, pictures, poll. The fake photo is not a JPEG, so no súmula picture until it is
sent, real_rows = [], server.sheet.rows_of
server.BOT_URL, server.bot_post, server.sheet.rows_of = "http://bot", lambda route, obj, **kw: sent.append((route, obj)), lambda jogo: [[4899, "9/10/26", "AZUL", "Victor", "2", "", "", "1"]]
server.conferir_grupo(server.load_state()["played"][-1], 300)
(route, o), = sent
assert route == "/group" and o["text"].startswith("🤖 📋 Tabela atualizada") and "(jogo 300)" in o["text"], o["text"]
assert o["poll"] == {"name": "A tabela tá correta (bate com a foto da súmula)?", "values": ["Sim", "Ou", "Não"]}, o["poll"]
assert [i["caption"] for i in o["images"]] == ["🌐 No site", "📊 Na planilha (jogo 300)"], o["images"]
assert all(base64.b64decode(i["data"])[:3] == b"\xff\xd8\xff" for i in o["images"])
(server.WIKI / "media" / p["image"]).write_bytes(b"\xff\xd8\xff\xe0 a photo")
server.conferir_grupo(server.load_state()["played"][-1], 300)
assert [i["caption"] for i in sent[-1][1]["images"]] == ["📷 Súmula", "🌐 No site", "📊 Na planilha (jogo 300)"]
server.BOT_URL, server.bot_post, server.sheet.rows_of = "", BOT_POST0, real_rows
server.sheet.push = lambda games, who="": (_ for _ in ()).throw(ValueError("Sheets API 400"))  # the game stays on the site, the failure is reported
assert server.push_sheet([]).startswith("falhou") and "planilha não foi atualizada" in server.AVISOS.read_text(encoding="utf-8")
server.ocr_photo(b"sheet", "2026-10-09", "Fulano")  # same photo again: refused by the budget, no queue item
assert not list(server.INBOX.glob("*.json"))
server.sheet.push, server.sheet.ID = real_push, ""
# The day's list goes first: RAFA on a súmula is the Rafo who signed up that day, not Rafael M (more games, a prefix match).
real_games, st_before = server.DATA["games"], server.load_state()
server.DATA["games"] = [{"date": "2026-10-01", "teams": [{"players": [["Rafael M"], ["Rafael M"], ["Tavares"]]}, {"players": [["Rafo"]]}]}]
st = server.load_state(); st["match"] = {**server.new_match("2026-10-22"), "confirmed": ["Rafo"]}; server.save_state(st)
fake = {"is_sumula": True, "date": None, "games": [{"team_a": "A", "team_b": "B", "score_a": None, "score_b": None,
        "players_a": [{"name": "RAFA", "goals": 1}], "players_b": [{"name": "TAVA", "goals": 1}]}]}
import copy as _copy
sumula.ask = lambda img, roster, *t: _copy.deepcopy(fake)  # read() writes the names back into it
for img, day, rafa in ((b"listed", "2026-10-22", "Rafo"), (b"after midnight", "2026-10-23", "Rafo"), (b"other week", "2026-10-30", "Rafael M")):
    server.ocr_photo(img, day, "Fulano")
    server.review_tick(now=6000)
    g = server.load_review()[-1]["payload"]["games"][0]
    assert (g["players_a"][0]["name"], g["players_b"][0]["name"]) == (rafa, "Tavares"), (day, g)  # TAVA: not listed, full roster as before
server.DATA["games"] = real_games
server.save_state(st_before)
# Súmula guards: a failed read is retried, then queued as "não lida" (held, photo kept); checks and a 2nd read become warnings.
server.OCR_BUDGET, tries = tmp / "ocr2.json", []
def flaky(img, roster, *t):
    tries.append(t)
    if len(tries) == 1:
        raise TimeoutError("timed out")
    return _copy.deepcopy(fake)
sumula.ask = flaky
server.ocr_photo(b"flaky", "2026-10-09", "Fulano"); server.review_tick(now=6000)
assert len(tries) == 3 and tries[2] == (0.5,) and server.load_review()[-1]["payload"]["games"], tries  # retry, then the 2nd read
sumula.ask = lambda img, roster, *t: "not json"
server.ocr_photo(b"unreadable", "2026-10-09", "Fulano"); server.review_tick(now=6000)
it = server.load_review()[-1]
assert "não lida" in it["title"] and it["payload"]["games"] == [] and "Não consegui ler" in it["payload"]["warnings"][0], it
assert (server.REVIEW_MEDIA / it["payload"]["image"]).exists() and server.held(it), "never dropped, never auto-released"
try:
    server.review_act(it["id"], "approve"); raise AssertionError("approved an empty súmula")
except ValueError as e:
    assert "sem jogos" in str(e)
reads = iter([{**_copy.deepcopy(fake), "games": [{**fake["games"][0], "players_a": [{"name": "RAFA", "goals": 2}]}]}, _copy.deepcopy(fake)])
sumula.ask = lambda img, roster, *t: next(reads)  # 2nd read sees 1 goal where the 1st saw 2: a digit to check on the photo
server.ocr_photo(b"two reads", "2026-10-09", "Fulano"); server.review_tick(now=6000)
w = server.load_review()[-1]["payload"]["warnings"]
assert any("Leituras diferentes" in x and "gols: 2 ou 1" in x for x in w), w
mis = {"kind": "sumula", "status": "pending", "payload": {"date": "2026-10-08", "games": [{"score_a": 3, "score_b": 1}],
       "warnings": ["Placar escrito de A (3) ≠ soma dos gols (2)"]}}
assert server.held(mis) and not server.held({**mis, "payload": {**mis["payload"], "warnings": []}}), "score ≠ tally: staff only"
sq = lambda n, c=False, **k: {"name": n, "goals": 0, "assists": 0, "own_goals": 0, "captain": c, **k}
d = sumula.checks({"date": "2026-10-20", "games": [{"team_a": "", "team_b": "Verde",
    "players_a": [sq("Bruno M", True, written="BRUNO"), sq("Bruno M", written="BRUNO M."), sq("Dan", assists=1)],
    "players_b": [sq("Dan", True), sq("Dam", True), *[sq("Sombra")] * 3]}]}, ["Bruno M", "Dan", "Leo Saul"], "2026-10-09")
w = " | ".join(d["warnings"])
for want in ("time sem nome", "com 3 jogadores", "Verde com 2 capitães", "1 assistências para 0 gols",
             "BRUNO e BRUNO M. viraram o mesmo jogador: Bruno M", "nos dois times: Dan", "Dam (seria Dan?)", "longe do dia da foto"):
    assert want in w, (want, w)
st = server.load_state(); st["match"] = {**server.new_match("2026-11-05"), "confirmed": ["Rafo"]}; server.save_state(st)
assert server.match_day("2026-11-06") == "2026-11-05" and server.match_day("2026-11-05") == "2026-11-05"  # posted after midnight
assert server.match_day("2026-11-12") == "2026-11-12"
server.save_state(st_before)
# Public photos: only what public.json lists; the cache follows the file.
assert server.public_media() == set()
(server.WIKI / "public.json").write_text(json.dumps({"media": ["IMG-1.jpg"]}))
import os; os.utime(server.WIKI / "public.json", (1, 1))
assert server.public_media() == {"IMG-1.jpg"}

# Phone -> name: hashed, any format of the same number matches, other numbers don't.
salt = "00" * 16
server.PHONES = tmp / "phones.json"
server.PHONES.write_text(json.dumps({"salt": salt, "map": {server.phone_key("+55 51 99876-5432", salt): "Dan"}}))
assert server.phone_name("(51) 99876-5432") == "Dan" and server.phone_name("9876-5432") == "Dan"
assert server.phone_name("51 99876-5433") is None and server.phone_name("123") is None
assert server.phone_lookup("(51) 99876-5432") == ("Dan", None)  # older phones.json without "how"
k = server.phone_key("51 99876-5432", salt)
server.PHONES.write_text(json.dumps({"salt": salt, "map": {k: "Dan"}, "how": {k: "contato"}}))
assert server.phone_lookup("99876-5432") == ("Dan", "contato") and server.phone_lookup("99876-0000") == (None, None)
# Roles: Gab by his number (his own export has no number of his, so his name is phones.json's "me"), the Conselho by name,
# "~" for a number no list knows. Who-is-who: a doubtful list name is answered by whoever wrote it or by the staff, a merge only
# by the staff, a "~" member claims a tabela name and the staff confirms it; the cookie then carries that name.
server.ADMIN_PHONE, server.QUEM, server.HERE = "+55 51 91234-5678", tmp / "quem.json", tmp
gab, ze = server.phone_pk("51 91234-5678"), server.phone_pk("(51) 98888-7777")
assert gab and gab != ze and server.phone_pk("123") == ""
assert server.role_of("Gabi Steinhaus", gab) == "admin" and server.role_of("Leo Saul", ze) == "conselho"
assert server.role_of("~Leo Saul", ze) == "membro" and server.role_of(None, "") is None
server.PHONES.write_text(json.dumps({"salt": salt, "map": {k: "Dan"}, "me": "Gabi Steinhaus", "alias": {"Mk": "MK"}, "suggest": [["Fischer", "Lucas Fischer"]],
    "switches": [{"name": "Dan", "old": "1111", "new": "2222", "date": "2024-01-01", "at_once": False}],
    "dubious": [{"id": "2026-10-01:victor", "date": "2026-10-01", "name": "Victor", "wrote": "vitinho", "by": "Dan", "options": ["Victor", "Guih", "Sombra"]}]}))
bot = {"/login": {"ok": True}}
server.bot_post = lambda route, obj: bot[route]
lid = server.login_start("+55 51 91234-5678", "1.1.1.1")[0]["id"]
server.login_code(lid, "1.1.1.1", server.LOGINS[lid]["code"])
assert server.login_status(lid, "1.1.1.1") == ("Gabi Steinhaus", None, gab), "Gab gets his tabela name"
assert [x["id"] for x in server.quem_view("Dan", "", "membro")["items"]] == ["2026-10-01:victor"] and server.quem_view("Guih", "", "membro")["items"] == []
assert "switches" not in server.quem_view("Andrei", "", "conselho") and server.quem_view("Gabi Steinhaus", gab, "admin")["switches"][0]["old"] == "1111"
for who, body in (("Guih", {"id": "2026-10-01:victor", "choice": "Guih"}), ("Dan", {"id": "2026-10-01:victor", "choice": "Fulano"}),
                  ("Dan", {"merge": "Fischer", "to": "Lucas Fischer", "ok": True}), ("Dan", {"claim": "Victor"}), ("~Zé", {"claim": "Ninguém"}),
                  ("~Zé", {"claim": ["Victor"]}), ("~Zé", {"ask": ze, "ok": True})):
    try:
        server.quem_act(who, ze if who[0] == "~" else "", False, body); raise AssertionError((who, body))
    except ValueError:
        pass
server.quem_act("Dan", "", False, {"id": "2026-10-01:victor", "choice": "Sombra"})
server.quem_act("Andrei", "", True, {"merge": "Fischer", "to": "Lucas Fischer", "ok": True})
assert server.name_fixes() == ({"Mk": "MK", "Fischer": "Lucas Fischer"}, {"2026-10-01|Victor": "Sombra"})
assert server.signed(server.sign("Fischer", "1.1.1.1", ze), "1.1.1.1")[0] == "Lucas Fischer", "merged after the login: the new name"
tok = server.sign("~Zé", "1.1.1.1", ze)
assert server.signed(tok, "1.1.1.1") == ("~Zé", ze) and "Victor" in server.quem_act("~Zé", ze, False, {"claim": "Victor"})
assert server.quem_view("~Zé", ze, "membro")["asked"] == "Victor" and server.quem_view("Andrei", "", "conselho")["asks"][0]["known"] is False
server.quem_act("Andrei", "", True, {"ask": ze, "ok": True})
assert server.signed(tok, "1.1.1.1") == ("Victor", ze) and server.quem_view("Victor", ze, "membro")["asked"] is None, "confirmed: same cookie, tabela name"
server.ADMIN_PHONE, server.HERE = "", HERE0
# Site sign-up -> bot /draft/join with the draft's captains; a repeat sign-up sends nothing.
sent = []
server.bot_post = lambda route, obj: sent.append((route, obj))
st = new_state()
for n in ["Victor", "Canova", "Zé"]:
    before = server.heads(st["match"]); apply(st, "signup", {"name": n}); server.join_ping(st, before)
apply(st, "draft_start", {"captains": ["Victor", "Canova"]})
# A late name while the draft runs waits on both captains; a repeat sign-up sends nothing; both yes -> on the list, draft restarts.
before = server.heads(st["match"]); apply(st, "signup", {"name": "Bia"}); server.join_ping(st, before)
before = server.heads(st["match"]); apply(st, "signup", {"name": "bia"}); server.join_ping(st, before)
time.sleep(0.2)
assert sent[0] == ("/draft/join", {"player": "Victor", "count": 1, "captains": []}), sent
assert sent[3] == ("/draft/join", {"player": "Bia", "count": 3, "captains": ["Victor", "Canova"], "pending": True}) and len(sent) == 4, sent
d = st["match"]["draft"]; d["first"] = "Victor"
apply(st, "draft_pick", {"captain": "Victor", "player": "Zé"}); server.pick_ping(st, "Victor")
time.sleep(0.2)
assert sent[4] == ("/draft/pick", {"captain": "Victor", "player": "Zé", "turn": "Canova", "teams": {"Victor": ["Victor", "Zé"], "Canova": ["Canova"]}, "available": []}), sent[4]
assert sent[5][0] == "/group" and "Victor escolheu Zé" in sent[5][1]["text"], sent[5]
apply(st, "draft_admit", {"captain": "Victor", "player": "Bia", "ok": False})
assert d["pending"] == {} and "Bia" not in st["match"]["confirmed"]
apply(st, "signup", {"name": "Bia"}); apply(st, "draft_admit", {"captain": "Victor", "player": "Bia"}); apply(st, "draft_admit", {"captain": "Victor", "player": "Bia"})
assert d["pending"] == {"Bia": ["Victor"]} and d["teams"]["Victor"] == ["Victor", "Zé"], "one captain is not enough"
apply(st, "draft_admit", {"captain": "Canova", "player": "Bia"})
assert "Bia" in st["match"]["confirmed"] and d["teams"] == {"Victor": ["Victor"], "Canova": ["Canova"]} and d["first"] == "Victor" and "Bia entrou" in d["redraft"], d
assert "Redraft" in server.draft_news(st, "draft_admit", None) and "redraft" not in d
# Signed up as themself with the group's list for that date (Gab, 2026-10-26): ONE untagged post, the name on the first
# empty spot, the site's list follows; the bot's echo of it changes nothing and the owner stays. No list yet: the old line.
sent.clear(); st = new_state()
L0 = "🚨 [QUINTA - 29/10 18:30]🚨\n\nGoleiro 1 - \nGoleiro 2 -\n\n1 - Victor\n2 - Canova\n3 - \n4 -\n5 -\n6 -\n\nSuplência:\n- Vavá\n"
server.sync_list(st, L0, time.time(), "Rafo")
before = server.heads(st["match"]); apply(st, "signup", {"name": "Zé"}); assert server.join_ping(st, before, "Zé")
time.sleep(0.2)
grp = [o for r, o in sent if r == "/group"]
assert grp == [{"text": L0.replace("\n3 - \n", "\n3 - Zé\n").rstrip("\n"), "raw": True}] and not grp[0]["text"].startswith("🤖"), grp
assert st["last_list"]["text"] == grp[0]["text"] and st["match"]["confirmed"].count("Zé") == 1 and "Zé" in st["match"]["lista"]["names"]
assert server.sync_list(st, grp[0]["text"], time.time(), "Bot") == {"date": "2026-10-29", "added": [], "removed": []} and st["owners"]["2026-10-29"][0] == "Rafo"
sent.clear(); st = new_state(); st["match"]["date"] = "2026-10-29"
before = server.heads(st["match"]); apply(st, "signup", {"name": "Bia"}); server.join_ping(st, before, "Bia")
assert [o for r, o in sent if r == "/group"] == [{"text": "🤖 Bia disse no site que tá dentro no jogo de 29/10."}], sent

# Activity log: the IP never reaches the file, the visitor id holds for a day and changes the next, a login's phone is not logged.
server.EVENTS = tmp / "events.jsonl"
server.log_event("view", None, "203.0.113.9", True, p="/#/tabela", d="")
assert "203.0.113.9" not in server.EVENTS.read_text(encoding="utf-8")
e = server.recent_events()[-1]
assert e["ev"] == "view" and e["mob"] == 1 and e["p"] == "/#/tabela" and "d" not in e, e
for d in ("Script error. @:0", "TypeError: undefined is not an object (evaluating 'window.ethereum.selectedAddress = undefined') @duelo:1"):
    server.log_event("js_error", "Abel", "203.0.113.9", True, p="/#/duelo", d=d)
assert server.recent_events()[-1]["ev"] == "view", "a phone browser's injected scripts are not our errors"
server.log_event("js_error", "Abel", "203.0.113.9", True, p="/#/duelo", d="TypeError: x is null @:1200")
assert server.recent_events()[-1]["ev"] == "js_error", "our own errors still log"
assert server.visitor("203.0.113.9", "2026-10-08") == server.visitor("203.0.113.9", "2026-10-08") != server.visitor("203.0.113.9", "2026-10-09")
class Req:  # just enough of a handler for track()
    path, body, headers = "/api/login/start", {"phone": "(51) 99876-5432"}, {"User-Agent": "Mobile"}
    user = lambda self: None
    ip = lambda self: "203.0.113.9"
    mobile = server.Handler.mobile
server.Handler.track(Req(), {"ok": True}, 200)
assert "99876" not in server.EVENTS.read_text(encoding="utf-8") and server.recent_events()[-1]["ev"] == "login/start"
# Sheet copy page (#/planilha): a site game as the DATABASE tab's L..R cells, zeros blank.
g = {"date": "2026-10-01", "teams": [{"name": "Azul", "players": [["Victor", 2, 0, 0, 1], ["Dan", 0, 1, 1, 0]]}]}
assert server.sheet_rows(g) == [["1/10/26", "Azul", "Victor", "2", "", "", "1"], ["1/10/26", "Azul", "Dan", "", "1", "1", ""]]
# Member page: a profile is trimmed and only the given name's; the tabela queue shows pending súmulas without the photo.
server.PROFILES = tmp / "profiles.json"
assert server.set_profile("Victor", {"nick": "  O   Mito ", "status": "x" * 200}) == {"nick": "O Mito", "status": "x" * 80}
assert server.set_profile("Victor", {"hide": 1}) == {"nick": "O Mito", "status": "x" * 80, "hide": True}, "only the fields sent"
assert server.set_profile("Victor", {"nick": "", "status": "", "hide": False}) == {} and server.load_profiles() == {}
item = {"id": 7, "kind": "sumula", "title": "Súmula", "status": "pending", "created": 1000.0,
        "payload": {"date": "2026-10-08", "image": "a.jpg", "games": [{"team_a": "Azul", "score_a": 2, "team_b": "Rosa", "score_b": 1,
                    "players_a": [{"name": "Victor", "goals": 2}], "players_b": [{"name": "Dan", "assists": 1}]}]}}
f = server.fila([item, {**item, "id": 8, "kind": "wiki"}, {**item, "id": 9, "status": "approved", "created": 0.0}], now=1000.0 + 8 * 86400)
assert [x["id"] for x in f] == [7] and f[0]["games"][0]["teams"][1] == {"name": "Rosa", "gf": 1, "players": [["Dan", 0, 1]]}, f
assert "image" not in str(f) and f[0]["release"] == 1000.0 + server.COOLDOWN
# A súmula without a single goal (a lineup photo: the OCR fills null scores from the tallies, so 0 x 0) never ships on its own.
lineup = {"kind": "sumula", "title": "Escalação", "payload": {"date": "2026-10-08", "games": [
    {"team_a": "Azul", "score_a": 0, "team_b": "Rosa", "score_b": 0, "players_a": [{"name": "Victor"}], "players_b": [{"name": "Dan"}]}]}}
(server.INBOX / "d.json").write_text(json.dumps(lineup))
assert any("Sem nenhum gol" in n for n in server.review_tick(now=1000))
server.review_tick(now=9e9)
it = next(x for x in server.load_review() if x["title"] == "Escalação")
assert it["status"] == "pending" and server.fila([it], now=2000)[0]["release"] is None and server.held(it)
assert not server.held(item), "2 x 1: the 6 h clock as before"
# 3 photos of one sheet (5 Nov 2026) went in alone as 3 games: the second photo of a day holds both, and a day already on the site holds too.
st0 = server.load_state(); n0 = len(st0["played"])
for i, gf in enumerate((6, 7)):
    (server.INBOX / f"s{i}.json").write_text(json.dumps({"kind": "sumula", "title": f"Foto {i}", "payload": {"date": "2031-11-05", "games": [
        {"team_a": "Preto", "score_a": gf, "team_b": "Verde", "score_b": 3, "players_a": [{"name": "Victor", "goals": gf}], "players_b": [{"name": "Dan", "goals": 3}]}]}}))
    notes = server.review_tick(now=1000 + i)
assert any("#" in n and "outra súmula do mesmo dia" in n for n in notes) and any("Já tem jogo ou súmula desse dia" in n for n in notes), notes
server.review_tick(now=9e9)
two = [x for x in server.load_review() if x["title"] in ("Foto 0", "Foto 1")]
assert [x["status"] for x in two] == ["pending", "pending"] and all(server.held(x) for x in two) and len(server.load_state()["played"]) == n0, two
server.review_act(two[0]["id"], "approve")
server.review_act(two[1]["id"], "reject")
assert len(server.load_state()["played"]) == n0 + 1, "one game for the day"
(server.INBOX / "s2.json").write_text(json.dumps({"kind": "sumula", "title": "Foto 2", "payload": {"date": "2031-11-05", "games": [
    {"team_a": "Preto", "score_a": 6, "team_b": "Verde", "score_b": 3, "players_a": [], "players_b": []}]}}))
server.review_tick(now=1000)
server.review_tick(now=9e9)
assert next(x for x in server.load_review() if x["title"] == "Foto 2")["status"] == "pending", "the day is on the site: a late photo waits"
server.save_state(st0)  # later checks read played[-1]
assert server.re.findall(r"'([^']+)'", server.re.search(r"const TIMES = \[(.*?)\]", (server.HERE / "admin.html").read_text(encoding="utf-8"))[1]) == server.lista.TIMES, "the admin form offers the sheet's teams"
# The sheet names no team; the day's draft knows each captain's uniform: Time 1 -> AXOLOTES, Time 2 -> BABUÍNOS (one Sombra off-list).
dr = {"match": {"date": "2031-11-05", "draft": {"teams": {"Weslley": ["Weslley", "Dan", "Hanauer"], "Victor B": ["Victor B", "Will", "K9"]},
                                               "animal": {"Weslley": "AXOLOTES", "Victor B": "BABUÍNOS"}}}}
pl = server.name_teams({"date": "2031-11-05", "games": [{"team_a": "Time 1", "team_b": "Preto", "players_a": [{"name": "Dan"}, {"name": "Hanauer"}, {"name": "Weslley"}],
                         "players_b": [{"name": "Will"}, {"name": "Victor B"}, {"name": "Canova"}]}]}, dr)
assert (pl["games"][0]["team_a"], pl["games"][0]["team_b"]) == ("AXOLOTES", "Preto"), pl  # Preto is already a color: BABUÍNOS on release
pl = server.name_teams({"date": "2031-11-05", "games": [{"team_a": "Time 2", "players_a": [{"name": "Will"}, {"name": "Zé"}, {"name": "Tito"}]}]}, dr)
assert pl["games"][0]["team_a"] == "Time 2", "1 of 3 players is no match: leave it for a person"
# The Conselho decides data (súmulas, tabela, listas), not the wiki.
(server.INBOX / "c.json").write_text(json.dumps(wiki_item))
server.review_tick(now=9e9)
try:
    server.review_act(server.load_review()[-1]["id"], "approve", kinds=server.DATA_KINDS); raise AssertionError("the Conselho decided a wiki item")
except ValueError as e:
    assert "Gab" in str(e)
# The group's sign-up list fills Jogo da semana: tabela spellings (and aliases), site sign-ups stay, the first copy's
# poster owns the list, a truncated copy removes nobody, next week's list waits for this week's game.
import datetime as _dt
brt = lambda m, d: _dt.datetime(2026, m, d, 12, tzinfo=_dt.timezone(_dt.timedelta(hours=-3))).timestamp()
lst = lambda date, *ns: f"🚨 [QUINTA - {date} 18:30]🚨\n\nGoleiro 1 - {ns[0] if ns else ''}\nGoleiro 2 -\n\n" + \
    "".join(f"{i} - {n}\n" for i, n in enumerate([*ns[1:], *[""] * 8], 1)) + "\nSuplência:\n- Vavá\n"
G0 = server.DATA["games"]
server.use_games([{"n": 1, "season": "2026/2", "date": "2026-10-01", "teams": [
    {"name": "A", "gf": 1, "ga": 0, "res": "V", "players": [["Leo Saul", 1, 0, 0, 1], ["Mk", 0, 0, 0, 0]]},
    {"name": "B", "gf": 0, "ga": 1, "res": "D", "players": [["Dan", 0, 0, 0, 1], ["Tito", 0, 0, 0, 0]]}]}])
st = new_state()
st["match"].update(date="2026-10-08", confirmed=["Victor"])  # last week's, never closed here
assert server.sync_list(st, "oi", brt(10, 9), "Andrei") is None and st["last_list"]["why"] == "não é uma lista"
assert server.sync_list(st, lst("15/10"), brt(10, 9), "Andrei") == {"date": "2026-10-15", "added": [], "removed": []}
assert st["match"]["lista"]["hora"] == "18:30" and server.lista.parse_list(lst("15/10").replace(" 18:30", ""), brt(10, 9))["hora"] == ""
assert st["match"]["confirmed"] == [] and st["match"]["lista"]["owner"] == "Andrei"
apply(st, "signup", {"name": "Leo Saul"})
r = server.sync_list(st, lst("15/10", "Zeca", "Saul", "dan", "mk", "Fulano", "tito"), brt(10, 10), "Rafo")
assert r["added"] == ["Zeca", "Dan", "MK", "Fulano", "Tito"] and st["match"]["confirmed"][0] == "Leo Saul", r
import copy as _copy  # '(C)' on the list: the players' captains, preselected on the draft and DM'd by the bot
c = _copy.deepcopy(st); server.sync_list(c, lst("15/10", "Zeca", "Saul (C)", "dan", "mk (c)", "Fulano", "tito"), brt(10, 10), "Rafo")
assert c["match"]["lista"]["captains"] == ["Leo Saul", "MK"], c["match"]["lista"]
c = new_state()  # 22/10: the list as team blocks, bare names; their players are in
assert server.sync_list(c, "🚨 [QUINTA - 15/10 18:30]🚨\nTime MK\nmk (C)\nSaul\nTime Nego Dei\n- dan\nZeca (c)\n", brt(10, 10), "Rafo")["added"] == ["MK", "Leo Saul", "Dan", "Zeca"]
assert c["match"]["confirmed"] == ["MK", "Leo Saul", "Dan", "Zeca"] and c["match"]["lista"]["captains"] == ["MK", "Zeca"], c["match"]
c = new_state()  # teams under the numbered list repeat its names: counted once, their '(C)' still counts
server.sync_list(c, lst("15/10", "Zeca", "Saul", "dan") + "Time A\nSaul (C)\nZeca\nTime B\nDan\nNovo\n", brt(10, 10), "Rafo")
assert c["match"]["confirmed"] == ["Zeca", "Leo Saul", "Dan", "Novo"] and c["match"]["lista"]["captains"] == ["Leo Saul"], c["match"]
assert st["match"]["lista"]["owner"] == "Andrei" and st["match"]["lista"]["by"] == "Rafo" and st["match"]["lista"]["waiting"] == ["Vavá"]
assert server.sync_list(st, lst("15/10", "Zeca", "Saul", "dan", "mk", "tito"), brt(10, 11), "Rafo")["removed"] == ["Fulano"]
r = server.sync_list(st, lst("15/10", "Zeca", "Novo"), brt(10, 11), "Rafo")
assert r == {"date": "2026-10-15", "added": ["Novo"], "removed": []} and "Dan" in st["match"]["confirmed"], "a truncated copy"
assert st["last_list"]["why"].startswith("aplicada: +1 -0, ninguém saiu (4 nomes"), st["last_list"]
assert server.sync_list(st, lst("08/10", "Zeca"), brt(10, 12), "Rafo") is None and st["last_list"]["why"] == "lista de um jogo antigo", "an old list"
off = _copy.deepcopy(st)  # cancelled: that day's list, edited again in the group, no longer reopens the game
server.cancel_match(off, "Zeca avisou no grupo", brt(10, 12))
assert server.sync_list(off, lst("15/10", "Zeca", "Nando"), brt(10, 13), "Rafo") is None and off["match"]["date"] == "" and off["last_list"]["why"] == "jogo desse dia foi cancelado"
assert server.sync_list(off, lst("22/10", "Zeca"), brt(10, 13), "Rafo")["date"] == "2026-10-22", "next week's list still opens"
server.apply(off, "new_match", {"date": "2026-10-15"})
assert off["off"] == [] and server.sync_list(off, lst("15/10", "Zeca"), brt(10, 13), "Rafo")["date"] == "2026-10-15", "marked again on the site"
resched = _copy.deepcopy(st)  # no draft, no bets: the game was rescheduled (new date, list reset), so the new list replaces it
server.sync_list(resched, lst("17/10", "Zeca", "Nando"), brt(10, 14), "Dan")
assert resched["match"]["date"] == "2026-10-17" and resched["match"]["confirmed"] == ["Zeca", "Nando"], "rescheduled"
st["match"]["bets"].append({"id": "b1", "bettor": "Dan", "pick": "A", "stake": 1, "odds": 2})  # with a bet the game stands
assert server.sync_list(st, lst("22/10", "Zeca"), brt(10, 14), "Dan") is None and st["match"]["date"] == "2026-10-15", "game not played yet"
assert st["last_list"] == {"text": lst("22/10", "Zeca"), "at": int(brt(10, 14)), "by": "Dan", "date": "2026-10-22", "why": "próximo jogo: espera o de 2026-10-15"}
assert server.retry_list(st, brt(10, 14)) is None and st["match"]["date"] == "2026-10-15", "still held"
st["match"]["bets"].clear()
w = _copy.deepcopy(st)  # the hold cleared: the waiting list applies on the next read, nobody reposts
assert server.retry_list(w, brt(10, 14)) and w["match"]["date"] == "2026-10-22" and w["last_list"]["at"] == int(brt(10, 14))
assert server.retry_list(w, brt(10, 14)) is None, "applied once"
server.sync_list(st, lst("22/10", "Zeca", "dan", "tito"), brt(10, 16), "Rafo")
assert st["match"]["date"] == "2026-10-22" and st["match"]["confirmed"] == ["Zeca", "Dan", "Tito"] and st["match"]["lista"]["owner"] == "Dan"
apply(st, "draft_start", {"captains": ["Zeca", "Dan"]})
assert server.sync_list(st, lst("22/10", "Zeca"), brt(10, 17), "Rafo")["removed"] == ["Tito"], "drafted names stay"
# A stale number map (Leo Saul's number read "Victor"): the WhatsApp name flags it, and the owner heals when the opener
# posts again under the fixed map. An owner saved as a bare name (before 2026-10-10) has no number to match.
st = new_state()
server.sync_list(st, lst("29/10", "Zeca"), brt(10, 20), "Victor", "pk1", "Leonardo Saul")
assert st["match"]["lista"]["owner"] == "Victor" and st["last_list"]["check"] == "o número diz Victor, o WhatsApp diz Leonardo Saul (Leo Saul)"
server.sync_list(st, lst("29/10", "Zeca"), brt(10, 21), "Dan", "pk2", "Daniel")
assert st["match"]["lista"]["owner"] == "Victor" and "check" not in st["last_list"], "Daniel is Dan"
server.sync_list(st, lst("29/10", "Zeca"), brt(10, 21), "Leo Saul", "pk1", "Leonardo Saul")
assert st["match"]["lista"]["owner"] == "Leo Saul" and "check" not in st["last_list"] and st["owners"]["2026-10-29"] == ["Leo Saul", "pk1"]
st["owners"]["2026-10-29"] = "Victor"
server.sync_list(st, lst("29/10", "Zeca"), brt(10, 21), "Leo Saul", "pk1")
assert st["match"]["lista"]["owner"] == "Victor" and st["owners"]["2026-10-29"] == ["Victor", ""]
assert server.wa_check("~Fulano", "Leonardo Saul", ["Leo Saul"]) is None and server.wa_check("Dan", "", ["Leo Saul"]) is None
# Chat draft (Gab, 2026-10-23): a list with 2 full team blocks is the site draft, closed, BioBet open, "Times fechados"
# once. The same teams again post nothing; a switch reposts and gives the bets back; a give-up without a replacement keeps
# the last full teams; a site draft is never touched; a short block does nothing.
sent = []
server.bot_post = lambda route, obj: sent.append((route, obj))
A = ["Abel (C)", "Bruno", "Caio", "Davi", "Edu", "Fabio", "Gil"]
B = ["Hugo (c)", "Igor", "Joca", "Kaue", "Lino", "Mauro", "Nilo"]
blocks = lambda a, b: "🚨 [QUINTA - 05/11 18:30]🚨\nTime Abel\n" + "\n".join(a) + "\n\nTime Hugo 🩷\n" + "\n".join(b) + "\n\nBom jogo\n"
nm = lambda xs: [x.split(" (")[0] for x in xs]
st = new_state()
server.sync_list(st, blocks(A, B), brt(11, 4), "Rafo"); time.sleep(0.2)
d = st["match"]["draft"]
assert d["captains"] == ["Abel", "Hugo"] and d["teams"] == {"Abel": nm(A), "Hugo": nm(B)} and d["ok"] == ["Abel", "Hugo"] and d["chat"], d
assert d["animal"] == {"Hugo": "AXOLOTES"}, "the pink heart on the team header names the team on the sheet"
assert len(sent) == 1 and sent[0][0] == "/group" and "Times fechados!\nTime Abel: Abel, Bruno" in sent[0][1]["text"] and "BioBet: Abel" in sent[0][1]["text"], sent
b0 = balance(st, BASE, "Bruno")
apply(st, "bet", {"bettor": "Bruno", "pick": "A", "stake": 5}, DATA, BASE)
for again in (blocks(A, B), blocks(B, A)):  # the same list, or the blocks the other way round
    server.sync_list(st, again, brt(11, 4), "Dan")
time.sleep(0.2)
assert len(sent) == 1 and len(st["match"]["bets"]) == 1 and st["match"]["draft"]["captains"] == ["Abel", "Hugo"], sent
try:
    apply(st, "draft_confirm", {"captain": "Abel"}); raise AssertionError("a chat draft changes in the group only")
except ValueError as e:
    assert "lista do grupo" in str(e)
server.mercado_act(st, "mercado", {"kind": "jogo", "side": "sim", "stake": 2}, "Igor", "membro", now=brt(11, 4))
m0 = _copy.deepcopy(st["mercados"])  # a list mercado rides out a team change: its bets and status stay (Gab, 2026-10-23)
B2 = B[:-1] + ["Gil"]  # Gil switched sides, Nilo is out
server.sync_list(st, blocks(A[:-1] + ["Nilo"], B2), brt(11, 5), "Dan"); time.sleep(0.2)
assert st["mercados"] == m0 and m0[0]["bets"] and m0[0]["status"] == "aberta", st["mercados"]
assert st["match"]["draft"]["teams"]["Hugo"] == nm(B2) and st["match"]["bets"] == [] and st["cancelados"][-1]["bets"][0]["bettor"] == "Bruno", (st["match"]["draft"], st["match"]["bets"], st.get("cancelados"), st["last_list"])
assert st["ledger"][-1] == {"player": "Bruno", "amount": 5, "reason": "times mudaram 2026-11-05"} and balance(st, BASE, "Bruno") == b0
assert len(sent) == 2 and sent[1][1]["text"].startswith("🤖 🔁 Os times mudaram na lista: 1 aposta devolvida, apostem de novo.\nTimes fechados!"), sent[1]
server.sync_list(st, blocks(A[:-1], B2), brt(11, 5), "Dan"); time.sleep(0.2)  # Nilo gave up, nobody in yet: 6 in team Abel
assert st["match"]["draft"]["teams"]["Abel"] == nm(A[:-1]) + ["Nilo"] and len(sent) == 2 and st["last_list"]["why"].endswith("times incompletos: ficam os últimos completos")
server.sync_list(st, blocks(A[:-1] + ["Otto"], B2), brt(11, 5), "Dan"); time.sleep(0.2)  # Otto takes the spot
assert st["match"]["draft"]["teams"]["Abel"][-1] == "Otto" and "Nilo" not in st["match"]["confirmed"] and len(sent) == 3 and "devolvida" not in sent[2][1]["text"], sent[2]
st = new_state()  # the captains drafted on the site: the group's teams don't overwrite it
server.sync_list(st, lst("05/11", "Abel", "Hugo", "Bruno"), brt(11, 4), "Rafo")
apply(st, "draft_start", {"captains": ["Abel", "Hugo"]})
server.sync_list(st, blocks(A, B), brt(11, 5), "Rafo"); time.sleep(0.2)
assert st["match"]["draft"]["teams"] == {"Abel": ["Abel"], "Hugo": ["Hugo"]} and "chat" not in st["match"]["draft"] and len(sent) == 3
st = new_state()  # one short block: no draft
server.sync_list(st, blocks(A[:-1], B), brt(11, 4), "Rafo"); time.sleep(0.2)
assert st["match"]["draft"] is None and len(sent) == 3 and len(st["match"]["confirmed"]) == 13
# A site sign-up during a chat draft (Gab, 2026-10-23): room left -> in, the draft is undone, the bets go back, the
# group redraws on the list; no room -> waits on the captains as before; a site draft is untouched.
st = new_state()
server.sync_list(st, blocks(A, B), brt(11, 4), "Rafo"); time.sleep(0.2)
apply(st, "bet", {"bettor": "Bruno", "pick": "A", "stake": 5}, DATA, BASE)
sent.clear(); apply(st, "signup", {"name": "Zeca"}); time.sleep(0.2)
assert st["match"]["draft"] is None and st["match"]["confirmed"][-1] == "Zeca" and st["match"]["bets"] == [], st["match"]
assert st["ledger"][-1] == {"player": "Bruno", "amount": 5, "reason": "draft refeito 2026-11-05"}
assert sent == [("/group", {"text": "🤖 Zeca entrou pelo site durante o draft. O draft foi refeito: montem os times de novo na lista. 1 aposta devolvida."})], sent
st = new_state()  # 16 on the list already: no room, Zeca waits
server.sync_list(st, blocks(A + ["Otto"], B + ["Pepe"]), brt(11, 4), "Rafo"); time.sleep(0.2)
sent.clear(); apply(st, "signup", {"name": "Zeca"}); time.sleep(0.2)
assert st["match"]["draft"]["chat"] and st["match"]["draft"]["pending"] == {"Zeca": []} and "Zeca" not in st["match"]["confirmed"] and sent == []
st = new_state()  # a site draft: the name waits on the captains, nothing posted
server.sync_list(st, lst("05/11", "Abel", "Hugo", "Bruno"), brt(11, 4), "Rafo")
apply(st, "draft_start", {"captains": ["Abel", "Hugo"]})
sent.clear(); apply(st, "signup", {"name": "Zeca"}); time.sleep(0.2)
assert "chat" not in st["match"]["draft"] and st["match"]["draft"]["pending"] == {"Zeca": []} and sent == []
server.bot_post = BOT_POST0
server.use_games(G0)
# #/eu: a member reads their own messages only, with a spelling merged since the phones.py build
server.MSGS = tmp / "mensagens.json"
assert server.my_messages("Rafo") == [] and server.name_fixes()[0].get("Mk") == "MK"
server.MSGS.write_text(json.dumps({"Rafo": [[2, "b"], [1, "a"]], "Mk": [[5, "x"]], "MK": [[3, "y"]]}), encoding="utf-8")
assert server.my_messages("Rafo") == [[1, "a"], [2, "b"]] and server.my_messages("MK") == [[3, "y"], [5, "x"]] and server.my_messages("Mk") == []
# A better photo (kind foto): held, then the page's lead for members only (not public media) and the player's site photo.
server.LEADS, server.PHOTOS = server.WIKI / "leads.json", tmp / "photos"
(server.WIKI / "media").mkdir(parents=True, exist_ok=True)
(server.WIKI / "media" / "u1.jpg").write_bytes(b"\xff\xd8x")
(server.INBOX / "f.json").write_text(json.dumps({"kind": "foto", "title": "Foto", "payload": {"page": "victor", "file": "u1.jpg", "player": "Victor"}}))
server.review_tick(now=9e9)
it = server.load_review()[-1]
assert it["status"] == "pending" and server.held(it)
server.review_act(it["id"], "approve", kinds=server.DATA_KINDS)
wd = lambda: {"pages": [{"slug": "victor", "photos": [{"file": "a.jpg", "legenda": "x"}]}]}
assert [x["file"] for x in server.with_leads(wd(), "Dan")["pages"][0]["photos"]] == ["u1.jpg", "a.jpg"]
assert server.with_leads(wd(), None)["pages"][0]["photos"] == wd()["pages"][0]["photos"] and (server.PHOTOS / "victor.jpg").exists()
# Transparência opt-out: the name goes, the numbers stay.
ls = server.hide_names({"people": [{"name": "Dan", "n": 3}], "trophies": {"x": [{"name": "Dan", "n": 1}]}, "games": [{"eventos": [["t", "Dan", "+"]]}]}, {"Dan"})
assert ls == {"people": [{"name": None, "n": 3}], "trophies": {"x": [{"name": None, "n": 1}]}, "games": [{"eventos": [["t", None, "+"]]}]}
# WhatsApp profile photos (#35): the bot's token, a number the site can name, a JPEG; members only.
import threading, urllib.request, base64 as b64
from http.server import ThreadingHTTPServer
server.AVATARS, server.BOT_TOKEN = tmp / "avatars", "tok"
httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{httpd.server_port}"
def call(path, body=None, token="tok", cookie=""):
    rq = urllib.request.Request(url + path, json.dumps(body).encode() if body is not None else None,
                                {"Content-Type": "application/json", "X-BioFut-Token": token, "Cookie": cookie})
    try:
        with urllib.request.urlopen(rq) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
jpg = b64.b64encode(b"\xff\xd8 face").decode()
for junk in (b"null", b"42", b"[1]", b'"x"'):  # #10: a JSON body that isn't an object is a 400, not a dropped connection
    for path, ck in (("/api/vote", "biofut=" + server.sign("Dan", "127.0.0.1")), ("/api/cancelado", "")):
        try: urllib.request.urlopen(urllib.request.Request(url + path, junk, {"X-BioFut-Token": "tok", "Cookie": ck})); code = 200
        except urllib.error.HTTPError as e: code = e.code
        assert code == (400 if "vote" in path else 200), (path, junk, code)
assert call("/api/avatar", {"phone": "5551998765432", "image": jpg}, token="no")[0] == 401
assert json.loads(call("/api/avatar", {"phone": "5551900000000", "image": jpg})[1]) == {"ok": False}, "nobody's number"
assert json.loads(call("/api/avatar", {"phone": "5551998765432", "image": jpg})[1]) == {"ok": True}
assert (server.AVATARS / "dan.jpg").read_bytes() == b"\xff\xd8 face"
assert b"Disallow: /api/" in call("/robots.txt")[1] and b"/wiki</loc>" in call("/sitemap.xml")[1]  # SEO: Google reads both
c = server.COPA_TS  # /copa: the countdown preview, then on to #/copa
assert b"faltam 2 dias" in server.copa_page(c - 86400 - 60) and b"falta 1 dia<" in server.copa_page(c - 60) and b"hoje" in server.copa_page(c + 60)
assert b"/og.png" in server.copa_page(c + 2 * 86400) and b'location.replace("/#/copa")' in call("/copa")[1]
# After kickoff + 24h (/copa and #/copa): the countdown and the sign-up CTA give way to the champions, the podium and the photos.
pre, post = server.copa_page(c - 60).decode(), server.copa_page(c + 86400).decode()
assert "falta 1 dia" in pre and "Axolotes" not in pre and "Garanta a vaga" in pre, pre
assert "SuperCopa BioFut 2026: Axolotes campeões" in post and all(t in post for t in ("Pavões", "Babuínos", "Bagres", "Fotos da Copa")), post
assert "Garanta a vaga" not in post and "falta" not in post and "/og.png" in post and 'location.replace("/#/copa")' in post, post
copa_idx = (server.HERE / "index.html").read_text(encoding="utf-8")
assert "2026-11-22T08:30:00-03:00" in copa_idx and "if (copaPost()) return pageCopaPost();" in copa_idx and "if (copaPost()) return bindCopaPost();" in copa_idx, "post-cup state and binds"
assert all(u in copa_idx for u in ("carlosaugustofoto.wfolio.pro/disk/biofut-primeira-fase-lts9ht", "carlosaugustofoto.wfolio.pro/disk/biofut-finais-c7wbv2", "carlosaugustofoto.wfolio.pro/")) and "R$ 15" in copa_idx and "Mais de 60 fotos" in copa_idx and "Carlos Augusto Schnorr" in copa_idx and "08/01/2027" in copa_idx, "the photographer's albums and prices"
assert all(a in copa_idx for a in ("/copa_time_800.webp", "/copa_time_1200.webp", "/copa_time_1600.webp", "/copa_gill.svg", "/copa_axo.svg", "Os Axolotes com a taça da 5ª Copa BioFut")) and 'class="sc-tro"' not in copa_idx, "champion card: the team photo with the trophy and the axolotl gills replace the emoji"
assert all(call(p)[0] == 200 for p in ("/copa_time_800.webp", "/copa_time_1200.webp", "/copa_time_1600.webp", "/copa_gill.svg", "/copa_axo.svg")), "champion card assets are served"
assert '{d: "2026-12-14", h: "#/copa"' in copa_idx and "Ver fotos e pódio" in copa_idx, "the news item and the home card after the cup"
assert "Fotografia da Copa" in copa_idx and "Fotografia oficial" not in copa_idx, "no unsupported 'official photographer' claim"
assert 'copaPost() ? "Axolotes campeões" : "SuperCopa BioFut"' in copa_idx and "Ver o pódio e as fotos →" in copa_idx and "Ver a Copa 2026 →" in copa_idx, "#/historia: upcoming before the cup, result after it"
assert call("/api/avatars")[0] == 403 and call("/api/avatar/dan.jpg")[0] == 403
me = "biofut=" + server.sign("Dan", "127.0.0.1")
assert json.loads(call("/api/avatars", cookie=me)[1]) == ["dan"] and call("/api/avatar/dan.jpg", cookie=me)[1] == b"\xff\xd8 face"
# #34: the night's photos are members only; "a súmula não bate" waits in the queue with the súmula photos until someone decides.
g = server.load_state()["played"][-1]
assert json.loads(call("/api/me", cookie=me)[1])["tour"] and not json.loads(call("/api/me")[1])["tour"]
assert "tour" not in json.loads(call("/api/tour", {}, cookie=me)[1]) and not json.loads(call("/api/me", cookie=me)[1])["tour"]
# The BioTruco popup + tutorial: its own flag, kept on the server (a new browser doesn't show it again); done stays true.
assert json.loads(call("/api/me", cookie=me)[1])["truco_tour"]
call("/api/tour", {"which": "truco", "done": True, "step": 5}, cookie=me); call("/api/tour", {"which": "truco", "done": False, "step": 2}, cookie=me)
assert not json.loads(call("/api/me", cookie=me)[1])["truco_tour"] and server.load_state()["tour_truco"]["Dan"]["done"]
assert "tour_truco" not in json.loads(call("/api/state")[1])
st0 = server.load_state(); st0["tour_truco"]["Dan"].pop("v"); server.save_state(st0)
assert json.loads(call("/api/me", cookie=me)[1])["truco_tour"], "saw the v0.2 popup: the v0.3 one shows once"
assert call("/truco-v03.jpg")[0] == 200, "the popup banner"
# Corre, Saul! (#/corre): the server holds the clock, the daily cap, the upgrades and the rankings; a visitor runs as Sombras.
assert call("/corre.js")[0] == 200 and "corre_up" in json.loads(call("/api/state")[1])
assert all(call(f"/ad-{n}.png")[0] == 200 and f"ad-{n}.png" in (server.HERE / "deploy.ps1").read_text(encoding="utf-8") for n in ("torres", "baita", "duplaface")), "the sponsor billboards in the game"
page = (server.HERE / "index.html").read_text(encoding="utf-8")
assert "offGame(tour), offGame(gift)" in page and "offGame(insta)" in page, "launch popups must wait until the player leaves Corre (a modal mid-run takes the keyboard)"
assert "recarregue" in json.loads(call("/api/corre", {"op": "go"})[1])["error"], "a visitor needs their browser's id"
assert "recarregue" in json.loads(call("/api/corre", {"op": "go", "sombra": "a b"})[1])["error"]
assert json.loads(call("/api/corre", {"op": "go", "sombra": "Visit0rAbc123456"})[1])["dia"], "no login, no PIN: the game is open"
assert json.loads(call("/api/corre", {"op": "go"}, cookie=me)[1])["dia"]
cs, T0 = {"ledger": []}, 1_800_000_000
C = lambda body, now: server.corre_act(cs, {}, "Abel", body, now)
for bad in ({"op": "fim", "t": 30, "pts": 500}, {"op": "voa"}, {"op": "up", "item": "asa"}):  # no "go" first; unknown op; unknown upgrade
    try: C(bad, T0); raise AssertionError(bad)
    except ValueError: pass
C({"op": "go"}, T0)
try: C({"op": "fim", "t": 30, "pts": 500, "chegou": True}, T0 + 10); raise AssertionError("30 s of game in 10 s of clock")
except ValueError: pass
run = {"op": "fim", "t": 26, "pts": 3200, "pilas": 30, "chegou": True, "rei": True, "ach": ["rei", "pontual", "voar"]}
C({"op": "go"}, T0); got = C(run, T0 + 27)["coins"]
assert got == round(30 * server.CORRE_PILA + server.CORRE_META + server.CORRE_REI, 4), got
r = cs["corre"]["Abel"]
assert r["best"] == 3200 and r["runs"] == 1 and r["ach"] == ["pontual", "rei"] and r["cedo"] == server.CORRE_T0 + 26 * 15 <= server.CORRE_GOL
for i in range(4): C({"op": "go"}, T0 + 100 * i + 100); C(run, T0 + 100 * i + 130)
assert sum(x["amount"] for x in cs["ledger"]) == server.CORRE_CAP, "coins stop at the daily cap"
C({"op": "go"}, T0 + 86400); C({**run, "pts": 900}, T0 + 86430)
assert r["dia"][1] == 900 and r["best"] == 3200 and C({"op": "go"}, T0 + 86500)["dia"] != C({"op": "go"}, T0)["dia"], "a new day, a new daily ranking"
b0 = server.balance(cs, {}, "Abel"); C({"op": "up", "item": "chuteira"}, T0)
assert r["up"] == {"chuteira": 1} and server.balance(cs, {}, "Abel") == round(b0 - server.CORRE_UP["chuteira"][0], 4)
for c in server.CORRE_UP["folego"]: C({"op": "up", "item": "folego"}, T0)
try: C({"op": "up", "item": "folego"}, T0); raise AssertionError("past the last level")
except ValueError: pass
try: server.corre_act({"ledger": []}, {"Eve": 2}, "Eve", {"op": "up", "item": "folego", }, T0); raise AssertionError("3 coins with 2")
except ValueError as e: assert "custa 3" in str(e)
vs = {"ledger": []}; V = lambda body, now, who="~Visit0r1": server.corre_act(vs, {}, who, body, now)
V({"op": "go"}, T0); V({"op": "go"}, T0, "~Visit0r2")
got = V({**run, "n": {"pulos": 10**6, "tombos": 2, "metros": 1200, "voos": 9}}, T0 + 27); V({**run, "pts": 4000}, T0 + 28, "~Visit0r2")
assert got == {"coins": 0} and not vs["ledger"] and list(vs["corre"]) == ["Sombras"], "visitors: one name, no coins"
r = vs["corre"]["Sombras"]
assert r["runs"] == 2 and r["best"] == 4000 and r["n"]["pulos"] == 6 * 26, "counts capped per second of run"
assert r["n"]["tombos"] == 2 and r["n"]["metros"] == 1200 and "voos" not in r["n"] and r["n"]["chegadas"] == 2 and r["n"]["reis"] == 2, r["n"]
try: V({"op": "up", "item": "chuteira"}, T0); raise AssertionError("a visitor buys nothing")
except ValueError as e: assert "entre" in str(e)
assert server.CORRE_T0 + server.CORRE_TMIN * server.CORRE_K < server.CORRE_GOL, "the fastest run arrives before kick-off"
call("/api/tour", {"which": "truco", "done": False, "step": 0}, cookie=me)
assert not json.loads(call("/api/me", cookie=me)[1])["truco_tour"] and server.load_state()["tour_truco"]["Dan"]["done"]
assert call("/api/jogos")[0] == 403 and json.loads(call("/api/jogos", cookie=me)[1]) == {}
assert json.loads(call("/api/jogo_errado", {"n": g["n"], "text": "o Victor fez 3"}, cookie=me)[1]) == {"ok": True}
server.review_tick(now=9e9)
it = server.load_review()[-1]
assert it["kind"] == "jogo" and it["status"] == "pending" and server.held(it) and it["payload"]["fotos"] == [g["sumula"]], it
assert "error" in json.loads(call("/api/jogo_errado", {"n": 1}, cookie="")[1])
# Phase 0 item 5: the report carries a copy of the site game; edited and released, it replaces game n (same n, no
# duplicate). Bets already paid on the old result stay paid once: nothing is paid or taken back.
st0 = server.load_state()
st0["played"][-1]["bets"] = [{"id": 1, "bettor": "Dan", "pick": "A", "stake": 4, "odds": 2.0, "payout": 8}]
server.save_state(st0)
p = it["payload"]
assert p["games"][0]["score_a"] == g["teams"][0]["gf"] and p["games"][0]["players_a"][0]["name"] == g["teams"][0]["players"][0][0], p
p["games"][0].update(score_a=0, score_b=3)
server.review_act(it["id"], "edit", p)
st1, it = server.load_state(), server.load_review()[-1]
assert [x["n"] for x in st1["played"]] == [x["n"] for x in st0["played"]], "same games, same n, no duplicate"
g2 = next(x for x in st1["played"] if x["n"] == g["n"])
assert [t["gf"] for t in g2["teams"]] == [0, 3] and [t["res"] for t in g2["teams"]] == ["D", "V"] and g2["sumula"] == g["sumula"], g2
assert st1["ledger"] == st0["ledger"] and g2["bets"] == st0["played"][-1]["bets"] and it["status"] == "approved" and "não paga de novo" in it["note"], it
# #36: a member buys a card with their points; it joins their deck once, and only for whoever is logged in.
server.card_prices = lambda games: {"Victor": 7, "Regio": 5}  # the few test games here give nobody 10 jogos
s0 = json.loads(call("/api/state")[1])
price = s0["prices"]["Victor"]
# The first buyer gets the cromada and must pick its +1 stat; the stat map stays private, the holder is public.
assert "cromada" in json.loads(call("/api/buy_card", {"card": "Victor"}, cookie=me)[1])["error"]
s1 = json.loads(call("/api/buy_card", {"card": "Victor", "stat": "VIT"}, cookie=me)[1])
assert s1["cards"]["Dan"] == ["Victor"] and s1["balances"]["Dan"] == s0["balances"]["Dan"] - price, s1.get("error")
assert s1["cromadas"] == {"Victor": {"by": "Dan", "stat": "VIT"}} and "cromo" not in s1, s1["cromadas"]
for bad, ck in (({"card": "Victor"}, me), ({"card": "Ninguém", "stat": "GOL"}, me), ({"card": "Regio", "stat": "GOL"}, "")):
    assert "error" in json.loads(call("/api/buy_card", bad, cookie=ck)[1]), bad
for bad, ck in (({"card": "Victor", "stat": "GOL"}, me), ({"card": "Regio", "stat": "GOL"}, "")):  # already picked; nobody's card
    assert "error" in json.loads(call("/api/cromo", bad, cookie=ck)[1]), bad
# A later buyer gets a plain copy; a card bought before cromadas existed lets its first buyer pick the stat once.
st = {"ledger": [{"player": "Ana", "amount": -5, "reason": "carta Regio"}], "cards": {"Ana": ["Regio"]}}
server.buy_card(st, {"Bia": 20}, {"Regio": 5}, "Bia", "Regio")
assert server.card_cost({"Bia": 10, "Regio": 5}, "Bia", "Bia") == 7 and server.card_cost({"Bia": 10}, "Regio", "Bia") == 10  # 30% off your own card
assert st["cards"]["Bia"] == ["Regio"] and "cromo" not in st and server.first_buyers(st) == {"Regio": "Ana"}
for who, stat in (("Bia", "GOL"), (None, "GOL"), ("Ana", "XYZ")):
    try:
        server.claim_cromo(st, who, "Regio", stat)
        raise AssertionError((who, stat))
    except ValueError:
        pass
server.claim_cromo(st, "Ana", "Regio", "GOL")
assert st["cromo"] == {"Regio": "GOL"}
# BioBet mercados over HTTP: the list opens the game's own, a member opens and joins with their own coins, staff decide.
st = server.load_state()
st["match"] = {"date": "2099-10-15", "confirmed": ["Dan", "Victor"], "bets": [],
               "draft": {"captains": ["Dan", "Victor"], "teams": {"Dan": ["Dan"], "Victor": ["Victor"]}, "ok": ["Dan", "Victor"]}}
server.save_state(st)
assert len(server.mercado_tick(server.kickoff("2099-10-15") - 3 * 86400)) == 1 and server.mercado_tick() == []
ana, andrei = ("biofut=" + server.sign(n, "127.0.0.1") for n in ("Ana", "Andrei"))
s0 = json.loads(call("/api/state")[1])
assert "error" in json.loads(call("/api/mercado", {"kind": "lista", "p": "Regio", "side": "sim", "stake": 3})[1])
assert "error" in json.loads(call("/api/mercado", {"kind": "jogadores", "n": 9, "side": "sim", "stake": 1}, cookie=me)[1]), "Dan is on the list"
s1 = json.loads(call("/api/mercado", {"kind": "lista", "p": "Regio", "min": 2, "side": "sim", "stake": 3}, cookie=me)[1])
mid = s1["mercados"][-1]["id"]
assert s1["mercados"][-1]["bets"][0]["who"] == "Dan" and s1["balances"]["Dan"] == s0["balances"]["Dan"] - 3 and "fechados" not in s1
assert "error" not in json.loads(call("/api/mercado_bet", {"id": mid, "side": "não", "stake": 2}, cookie=ana)[1])
for ck, out in ((me, "sim"), (ana, "não"), (ana, "anular")):  # Dan is in it; Ana is no staff and not alone
    assert "error" in json.loads(call("/api/mercado_fim", {"id": mid, "out": out}, cookie=ck)[1]), (ck, out)
s2 = json.loads(call("/api/mercado_fim", {"id": mid, "out": "sim"}, cookie=andrei)[1])
assert s2["mercados"][-1]["status"] == "sim" and s2["balances"]["Dan"] == s0["balances"]["Dan"] + 2 and s2["balances"].get("Ana", WELCOME - 2) == WELCOME - 2
s3 = json.loads(call("/api/bet", {"bettor": "Victor", "pick": "A", "stake": 1}, cookie=me)[1])
assert s3["match"]["bets"][-1]["bettor"] == "Dan", "the logged-in member bets, never the name in the body"
assert "error" in json.loads(call("/api/bet", {"bettor": "Victor", "pick": "A", "stake": 1})[1])
# The jogo da semana closed on the site goes into the group's sheet too, not only a released súmula.
got, server.sheet.ID = [], "fake-id"
real_push, server.sheet.push = server.sheet.push, lambda games, who="": got.append(games) or [301]
for ts in (["Time Dan", "BAGRES"], ["BAGRES", "BAGRES"]):  # a captain's name, or both teams the same color: never on the sheet
    assert "time fora da lista" in server.push_sheet([{"teams": [{"name": t} for t in ts]}]) and not got, ts
with server.LOCK:
    st = server.load_state()
    st["match"]["draft"]["animal"] = {st["match"]["draft"]["captains"][0]: "BAGRES", st["match"]["draft"]["captains"][1]: "PAVÕES"}
    server.save_state(st)
s4 = json.loads(call("/api/close_match", {"score": [2, 1]}, cookie=me)[1])
assert "error" not in s4 and len(got) == 1 and got[0][0]["date"] == "2099-10-15" and got[0][0]["teams"][0]["gf"] == 2, (s4.get("error"), got)
assert [t["name"] for t in got[0][0]["teams"]] == ["BAGRES", "PAVÕES"], "the game day's uniform names the teams"
server.sheet.push, server.sheet.ID = real_push, ""
# #/planilha "Atualizar tabela": staff only; a hand fix reaches the site's copy, the sheet and the corrections log.
server.CORRECOES = tmp / "correcoes.jsonl"
g9 = next(g for g in json.loads(call("/api/planilha")[1]) if "2099-10-15" in g["line"])
rows = [list(r) for r in g9["rows"]]
rows[0][2] += 1
assert "Conselho" in json.loads(call("/api/planilha", {"n": g9["n"], "rows": rows}, cookie=ana)[1])["error"]
got, server.sheet.ID = [], "fake-id"
server.sheet.push = lambda games, who="": got.append(games) or [302]
r = json.loads(call("/api/planilha", {"n": g9["n"], "rows": rows}, cookie=andrei)[1])
assert r == {"sheet": "ok: jogo 302"} and got[0][0]["teams"][0]["players"][0][1] == rows[0][2], (r, got)
log = [json.loads(x) for x in server.CORRECOES.read_text(encoding="utf-8").splitlines()]
assert len(log) == 1 and log[0]["by"] == "Andrei" and log[0]["depois"] == [rows[0]] and log[0]["antes"][0][2] == rows[0][2] - 1, log
assert server.load_state()["played"][-1]["teams"][0]["players"][0][1] == rows[0][2], "the site's copy has the fix too"
assert "error" in json.loads(call("/api/planilha", {"n": g9["n"], "rows": [["X", "a", 0, 0, 0, 0]]}, cookie=andrei)[1]), "unknown team"
assert "error" in json.loads(call("/api/planilha", {"n": g9["n"], "rows": rows, "times": ["MK", "BAGRES"]}, cookie=andrei)[1]), "a team is an animal"
assert len(log) == 1 and json.loads(call("/api/planilha", {"n": g9["n"]}, cookie=andrei)[1]) == {"sheet": "ok: jogo 302"}, "as is: no log line"
assert g9["nomes"] == [], "no sheet configured: no list, no marks"
(server.REVIEW_MEDIA / "00000000000000aa.jpg").write_bytes(b"other"); (server.REVIEW_MEDIA / "00000000000000bb.jpg").write_bytes(b"foto")  # #/planilha shows a played game's súmula photo to anyone, never other review media
with server.LOCK:
    st = server.load_state(); st["played"][-1]["sumula"] = "00000000000000bb.jpg"; server.save_state(st)
assert call("/api/sumula/00000000000000bb.jpg") == (200, b"foto"), "no cookie: the photo"
assert call("/api/sumula/00000000000000aa.jpg")[0] == 404 and call("/api/sumula/../server.py")[0] == 404
assert next(g for g in json.loads(call("/api/planilha")[1]) if "2099-10-15" in g["line"])["sumula"] == "00000000000000bb.jpg"
real_names, server.sheet.names = server.sheet.names, lambda: ["Andrei", "SOMBRA"]
assert json.loads(call("/api/planilha")[1])[0]["nomes"] == ["Andrei", "SOMBRA"], "the sheet's Nome list reaches #/planilha"
nomes = ["Andrei", "Bruno", "Bruno M", "Dan", "Matte", "Sombra"]
assert server.sheet_names(["Neco Dei", "Bruney", "Mateus", "Matte", "bruno m", "Daniel"], nomes) == [
    "Andrei", "Bruno", "Sombra", "Matte", "Bruno M", "Dan"], "22/10: the names fixed by hand come out fixed"
g9 = next(g for g in json.loads(call("/api/planilha")[1]) if "2099-10-15" in g["line"])
assert g9["times"] == ["AXOLOTES", "BABUÍNOS", "BAGRES", "PAVÕES"] and len(g9["era"]) == len(g9["rows"]), g9
assert all(r[1] in ("Andrei", "SOMBRA") for r in g9["rows"]) and all(e == "" or e != r[1] for e, r in zip(g9["era"], g9["rows"])), g9
real_names2 = server.sheet.names
server.sheet.names = lambda: ["Andrei", "Bruno", "Dan", "Sombra"]
g9 = next(g for g in json.loads(call("/api/planilha")[1]) if "2099-10-15" in g["line"])
rows = [list(r) for r in g9["rows"]]
got = []
r = json.loads(call("/api/planilha", {"n": g9["n"], "rows": [[{g9["rows"][0][0]: "AXOLOTES"}.get(x[0], "BABUÍNOS"), *x[1:]] for x in rows],
                                      "times": ["AXOLOTES", "BABUÍNOS"]}, cookie=andrei)[1])
assert r == {"sheet": "ok: jogo 302"} and [t["name"] for t in got[0][0]["teams"]] == ["AXOLOTES", "BABUÍNOS"], (r, got)
assert server.CORRECOES.read_text(encoding="utf-8").count("\n") == 2, "the rename is logged too"
server.sheet.names = real_names2
server.sheet.names = lambda: (_ for _ in ()).throw(ValueError("Sheets API 500"))
assert json.loads(call("/api/planilha")[1])[0]["nomes"] == [], "list unreadable: the page still loads"
server.sheet.names = real_names
server.sheet.push, server.sheet.ID = real_push, ""
# Ideas become GitHub issues on their own: a failure is retried on the next sweep, nothing is filed twice.
server.FEEDBACK, server.ISSUES, server.GITHUB_TOKEN = tmp / "feedback.jsonl", tmp / "issues.json", ""  # the POST's own sweep stays off; the test drives it
issued = []
def gh(route, obj):
    issued.append(obj)
    if len(issued) == 1:
        raise OSError("down")
    return json.dumps({"html_url": f"https://github.com/x/issues/{len(issued)}"})
assert json.loads(call("/api/feedback", {"text": "placar ao vivo", "kind": "bug"}, cookie=me)[1]) == {"ok": True}
server.GITHUB_TOKEN = "t"
server.file_issues(gh)
assert not server.ISSUES.exists() and issued[0]["title"] == "[bug] placar ao vivo" and issued[0]["labels"] == ["bug"]
server.file_issues(gh); server.file_issues(gh)
assert len(issued) == 2 and json.loads(call("/api/feedback", cookie=me)[1])[0]["issue"] == "https://github.com/x/issues/2"
# Duelo: the server deals and judges. The daily deal is the same for everyone and once a day, one open duel each
# (opening again resumes it), the machine's cards stay hidden until played, a win pays DUEL_WIN coins and counts.
dc = server.duel_cards(DATA["games"])  # the real cards (biofut.json): the test games here give nobody 10 jogos
assert "poucas" in json.loads(call("/api/duelo", {}, cookie=me)[1])["error"]
server.duel_cards = lambda games: dc
# a visitor (Sombras) plays the Duelo and the BioTruco without login or PIN; challenges stay for members
assert json.loads(call("/api/duelo", {"mode": "dia", "sombra": "Visit0rAbc123456"})[1])["duel"]["you"]
assert "entre para desafiar" in json.loads(call("/api/truco", {"op": "desafiar", "para": "Dan", "alvo": 13, "sombra": "Visit0rAbc123456"})[1])["error"]
assert json.loads(call("/api/truco", {"op": "novo", "alvo": 13, "sombra": "Visit0rAbc123456"})[1])["jogo_truco"]["h"]
o = json.loads(call("/api/duelo", {}, cookie=me)[1])
bal0 = o["balances"]["Dan"]
assert o["duel"]["cpu"] == [None] * 5 and len(o["duel"]["you"]) == 5 and "duelo_aberto" not in o, o.get("error")
assert "error" in json.loads(call("/api/duelo", {}, cookie="")[1])
assert json.loads(call("/api/duelo", {"mode": "livre", "name": "Victor"}, cookie=me)[1])["duel"] == o["duel"]
for i in range(5):
    o = json.loads(call("/api/duelo", {"at": "GOL"}, cookie=me)[1])
    assert len(o["duel"]["log"]) == i + 1 and None not in o["duel"]["cpu"][:i + 1] and o["duel"]["cpu"][i + 1:] == [None] * (4 - i)
r = o["duelo"]["Dan"]
assert r["v"] + r["e"] + r["d"] == 1 and r["dia"][1] == r["best"] and o["balances"]["Dan"] == round(bal0 + r["v"] * server.DUEL_WIN, 4)
assert json.loads(call("/api/duelo", {}, cookie=me)[1])["duel"] == {"feito": r["best"]} and "error" in json.loads(call("/api/duelo", {"at": "GOL"}, cookie=me)[1])
assert server.duel_act({}, "Ana", dc, {}, "2026-10-11")["you"] == server.duel_act({}, "Bia", dc, {}, "2026-10-11")["you"] != server.duel_act({}, "Ana", dc, {}, "2026-10-12")["you"]
assert server.duel_act({}, "Ana", dc, {"mode": "livre", "name": "Victor"}, "x")["you"][0]["name"] == "Victor"
st = {"cards": {"Ana": [c["name"] for c in dc[10:14]]}, "ledger": [{"player": "Ana", "amount": -5, "reason": f"carta {dc[20]['name']}"}], "cromo": {dc[20]["name"]: "CAP"}}
try:
    server.duel_act(st, "Ana", dc, {"mode": "deck"}, "x")
    raise AssertionError("a deck needs 5 cards")
except ValueError:
    pass
st["cards"]["Ana"].append(dc[20]["name"])
y = server.duel_act(st, "Ana", dc, {"mode": "deck"}, "x")["you"]
assert {c["name"] for c in y} == set(st["cards"]["Ana"]) and [c for c in y if c.get("crom")] == [{**dc[20], "crom": "CAP", "at": {**dc[20]["at"], "CAP": dc[20]["at"]["CAP"] + 1}}]
# #/deck: the first 5 cards bought make the deck; then the member picks any 5 of the collection, and the duel plays those.
st = {"ledger": [], "cards": {}}
names = [c["name"] for c in dc[:7]]
for n in names:
    server.buy_card(st, {"Ana": 999}, dict.fromkeys(names, 5), "Ana", n, "GOL")
assert st["deck"]["Ana"] == names[:5] and server.deck_of(st, "Ana") == names[:5]
for bad in (names[:4], names[:4] + names[:1], names[1:5] + ["Ninguém"], "abcde", None):
    try:
        server.set_deck(st, "Ana", bad)
        raise AssertionError(bad)
    except ValueError:
        pass
server.set_deck(st, "Ana", names[2:])
assert {c["name"] for c in server.duel_act(st, "Ana", dc, {"mode": "deck"}, "x")["you"]} == set(names[2:])
st["cards"]["Ana"].remove(names[6])  # a deck card no longer theirs: back to the first 5 of the collection
assert server.deck_of(st, "Ana") == names[:5]
card = lambda n, v, tier="prata", **at: {"name": n, "tier": tier, "at": {**dict.fromkeys(server.STATS, v), **at}}
def duel(st, you, cpu, picks="GOL" * 5):
    st.setdefault("duelo_aberto", {})["Eve"] = {"mode": "livre", "day": "x", "ace": "ace", "you": you, "cpu": cpu, "log": []}
    for a in [picks[k:k + 3] for k in range(0, 15, 3)]:
        v = server.duel_act(st, "Eve", dc, {"at": a}, "x")
    return [w for _, w in v["log"]], v["log"]
st = {"ledger": []}
assert duel(st, [card(f"y{i}", 90) for i in range(5)], [card("c0", 50), card("c1", 50, CAP=99)] + [card(f"c{i}", 50) for i in range(2, 5)]) == (
    [1, -1, 1, 1, 1], [["GOL", 1], ["CAP", -1], ["GOL", 1], ["GOL", 1], ["GOL", 1]])  # the machine plays its card's best
assert duel(st, [card("ace", 10)] + [card(f"y{i}", 90) for i in range(4)], [card("c0", 90)] + [card(f"c{i}", 50) for i in range(4)])[0] == [1] * 5  # Super Craque
assert duel(st, [card("ace", 99)] + [card(f"y{i}", 10) for i in range(4)], [card("z", 1, "bronze")] + [card(f"c{i}", 50) for i in range(4)])[0] == [-1] * 5  # zebra
assert duel(st, [card("y", 50, "bronze")] + [card(f"y{i}", 50) for i in range(4)], [card("ace", 99)] + [card(f"c{i}", 50) for i in range(4)])[0] == [1, 0, 0, 0, 0]  # zebra too
r = st["duelo"]["Eve"]
assert (r["v"], r["e"], r["d"], r["run"], r["top"], r["best"], r["dia"]) == (3, 0, 1, 1, 2, [5, 0], None) and not st["duelo_aberto"], r
assert balance(st, {}, "Eve") == WELCOME + 0.0003 and balance(st, {}, "Bob") == WELCOME and type(balance(st, {}, "Bob")) is int
for body, who in (({"at": "XYZ"}, "Eve"),):  # no user at all: server.jogador refuses before (the /api/corre test above)
    st["duelo_aberto"]["Eve"] = {"mode": "livre", "day": "x", "ace": "ace", "you": [card("y", 50)] * 5, "cpu": [card("c", 50)] * 5, "log": []}
    try:
        server.duel_act(st, who, dc, body, "x")
        raise AssertionError(body)
    except ValueError:
        pass
# BioTruco v0.2: the rules of a hand, then 400 random matches that all end and pay only a win (x10 in the launch week).
import random
H = server.truco_hand_end
assert H([0, 0], 1) == 0 and H([None, 1], 0) == 1 and H([0, None], 1) == 0 and H([1, 0, None], 0) == 1 and H([None, None, None], 1) == 1
assert H([0, 1], 0) is None and H([None], 0) is None and H([None, None], 0) is None
rng = random.Random(7)
for k in range(400):
    st, day = {"ledger": []}, "2026-10-23" if k % 2 else "2026-11-01"
    v = server.truco_act(st, "Eve", dc, {"op": "novo", "alvo": rng.choice(server.TRUCO_ALVOS)}, day, rng)
    for _ in range(3000):
        if v.get("fim"):
            break
        h = v["h"]
        assert h["turn"] == 0 or h["call"] and h["call"]["by"] == 1, "the machine plays until it is your move"
        ops = [{"op": "quero"}, {"op": "nao"}, {"op": "truco"}] if h["call"] else [{"op": "jogar", "i": i} for i in range(3) if i not in h["usou"][0]] + [{"op": "truco"}, {"op": "aposta"}]
        try:
            v = server.truco_act(st, "Eve", dc, op := rng.choice(ops), day, rng)
        except ValueError:
            continue
        # the replay list (#/truco animates it): opens with your move, never shows the machine's hand, ends on the table returned
        ev = v["ev"]
        assert ev[0]["k"] == {"jogar": "carta", "truco": "pede", "quero": "resp", "nao": "resp", "aposta": "aposta"}[op["op"]] and ev[0].get("s", 0) == 0
        assert all(x is None or i in e["v"]["h"]["usou"][1] for e in ev if e["v"].get("h") for i, x in enumerate(e["v"]["h"]["cpu"]))
        assert ev[-1]["k"] == "fim" if v.get("fim") else ev[-1]["v"] == {k: x for k, x in v.items() if k not in ("ev", "ultima")}
    else:
        raise AssertionError("a BioTruco match that never ends")
    assert max(v["pts"]) >= v["alvo"] and v["fim"]["won"] == (v["pts"][0] >= v["alvo"]) and not st["truco_aberto"]
    assert sum(x["amount"] for x in st["ledger"]) == (server.TRUCO_WIN * (10 if k % 2 else 1) if v["fim"]["won"] else 0)
assert server.truco_act(st, "Eve", dc, {}, day) is None and server.truco_act(st, "Eve", dc, {"op": "novo", "alvo": 13}, day)["h"]["cpu"] == [None] * 3
for s0, body in (({"ledger": []}, {"op": "novo", "alvo": 12}), (st, {"op": "jogar", "i": 5}), ({"ledger": []}, {"op": "jogar", "i": 0})):
    before = json.dumps(s0)
    try:
        server.truco_act(s0, "Eve", dc, body, day); raise AssertionError(body)
    except ValueError:
        assert json.dumps(s0) == before, "a refused BioTruco move changes nothing"
s0 = {"ledger": []}
assert server.truco_act(s0, "Eve", dc, {}, day) is None and s0 == {"ledger": []}, "opening #/truco writes no ranking row"
# The machine's decisions: it reads only its cards, the table and your public deck, never your hand.
nb = [c for c in dc[1:] if c["tier"] != "bronze"]  # no Super Craque, no bronze: plain OVR fights


def tt(deck, you, cpu, **h):
    t = {"alvo": 13, "pts": [0, 0], "n": 0, "ace": dc[0]["name"], "ultima": None, "fim": None, "x10": False, "deck_proprio": True, "deck": deck}
    t["h"] = {"you": you, "cpu": cpu, "usou": [[], []], "mesa": [None, None], "jogadas": [], "rw": [], "mao": 0, "turn": 0, "val": 1, "call": None, "pode": None, "aposta": None, **json.loads(json.dumps(h))}
    return t


def cpu_moves(t, seed=3):
    server.truco_cpu(t, dc, random.Random(seed))
    return [(e["k"], e.get("i"), e.get("quero"), e.get("to")) for e in t.pop("ev", [])]


strong, weak = nb[:5], nb[-5:]
for deck, cpu, ok in ((strong, weak[:3], False), (weak, strong[:3], True)):
    s1 = {"ledger": [], "truco_aberto": {"Eve": tt(deck, deck[:3], cpu)}}
    assert server.truco_act(s1, "Eve", dc, {"op": "aposta"}, day)["h"]["aposta"]["ok"] is ok, "the machine takes 'aposto que perco' only when it expects to win"
t = tt(strong, strong[:3], weak[:3], call={"by": 0, "to": 2})
assert cpu_moves(t)[0] == ("resp", None, False, 2), "the machine refuses a truco it cannot win"
t = tt(weak, weak[:3], strong[:3], call={"by": 0, "to": 2})
assert cpu_moves(t)[0][0] == "pede", "the machine raises a truco it is sure to win"
t = tt(strong, [dc[0]] + strong[:2], weak[:3], mesa=[0, None], usou=[[0], []], turn=1, pode=0)
t["deck"] = [dc[0]] + strong[:4]
assert cpu_moves(t)[0] == ("carta", 2, None, None), "the machine throws its weakest card on a round it cannot take"
mid = nb[len(nb) // 2]
cpu = [c for c in nb if c["ovr"] > mid["ovr"]][-1:] + nb[:1] + nb[-1:]  # takes it cheaply, the best one, cannot take it
t = tt([mid] + nb[1:5], [mid] + nb[1:3], cpu, mesa=[0, None], usou=[[0], []], turn=1, pode=0)  # pode=0: no truco from it now
assert cpu_moves(t)[0] == ("carta", 0, None, None), "the machine takes a round with its cheapest winning card"
for k in range(40):  # same table, different hands in your deck: the machine plays the same (no peeking)
    g = random.Random(k)
    deck, cpu, lead = g.sample(dc, 5), g.sample(dc, 3), k % 2
    a = g.sample(deck, 3)
    b = g.sample(deck, 3) if lead else a[:1] + g.sample([c for c in deck if c is not a[0]], 2)  # your card on the table stays
    kw = dict(mao=lead, turn=1, mesa=[None if lead else 0, None], usou=[[] if lead else [0], []])
    if k % 4 == 3:
        kw.update(turn=0, mesa=[None, None], usou=[[], []], call={"by": 0, "to": 2})
    assert cpu_moves(tt(deck, a, cpu, **kw), k) == cpu_moves(tt(deck, b, cpu, **kw), k), "the machine never looks at your hand"
assert all(m[0] != "pede" for k in range(20) for m in cpu_moves(tt(weak, weak[:3], strong[:3], mao=1, turn=1, aposta={"by": 0, "ok": True}), k)), "no truco when it cannot score"
r1, r2 = ({"ledger": []} for _ in range(2))
assert server.truco_act(r1, "Eve", dc, {"op": "novo", "alvo": 13}, day, random.Random(9)) == server.truco_act(r2, "Eve", dc, {"op": "novo", "alvo": 13}, day, random.Random(9)), "a seed replays a match"
o = json.loads(call("/api/truco", {"op": "novo", "alvo": 25}, cookie=me)[1])
assert o["jogo_truco"]["alvo"] == 25 and "truco_aberto" not in o and {**json.loads(call("/api/truco", {}, cookie=me)[1])["jogo_truco"], "ev": o["jogo_truco"]["ev"]} == o["jogo_truco"]
assert "error" in json.loads(call("/api/truco", {"op": "novo", "alvo": 25}, cookie="")[1])
# BioTruco v0.3: challenge a member. Online, both play; each sees the table as side 0 and never the other's hand.
T = lambda st, who, body, now=1000: server.truco_act(st, who, dc, body, day, rng, now)
for st, body in (({"ledger": []}, {"op": "desafiar", "para": "Hugo", "alvo": 13}), ({"ledger": [], "cards": {"Abel": []}}, {"op": "desafiar", "para": "Abel", "alvo": 13}),
                 ({"ledger": [], "cards": {"Bia": []}}, {"op": "desafiar", "para": "Bia", "alvo": 12}), ({"ledger": []}, {"op": "aceitar", "de": "Bia"})):
    try:
        T(st, "Abel", body); raise AssertionError(body)
    except ValueError:
        pass
for k in range(60):
    st = {"ledger": [], "cards": {"Bia": []}}
    T(st, "Abel", {"op": "desafiar", "para": "Bia", "alvo": 13})
    assert server.truco_desafios(st, "Bia", 1000)[0]["de"] == "Abel" and not server.truco_desafios(st, "Bia", 1000 + server.TRUCO_DESAFIO)
    vb = T(st, "Bia", {"op": "aceitar", "de": "Abel"})
    i, t = next(iter(st["truco_online"].items()))
    va = T(st, "Abel", {})
    assert va["rival"] == "Bia" and vb["rival"] == "Abel" and va["online"] and not st["truco_desafios"] and vb["ev"][0]["k"] == "da"
    assert va["h"]["you"] == t["h"]["you"] and vb["h"]["you"] == t["h"]["cpu"] and va["h"]["cpu"] == vb["h"]["cpu"] == [None] * 3
    for _ in range(3000):
        if t.get("fim"):
            break
        who = t["lados"][server.truco_vez(t["h"])]
        other = t["lados"][1 - t["lados"].index(who)]
        h = T(st, who, {})["h"]
        if h["aposta"] and h["aposta"]["ok"] is None:
            ops = [{"op": "aposta_sim"}, {"op": "aposta_nao"}]
        elif h["call"]:
            ops = [{"op": "quero"}, {"op": "nao"}, {"op": "truco"}]
        else:
            ops = [{"op": "jogar", "i": i} for i in range(3) if i not in h["usou"][0]] + [{"op": "truco"}, {"op": "aposta"}]
        try:
            v = T(st, who, {"op": "desisto"} if rng.random() < .002 else rng.choice(ops))
        except ValueError:
            continue
        assert all(x is None or i in e["v"]["h"]["usou"][1] for e in v["ev"] if e["v"].get("h") for i, x in enumerate(e["v"]["h"]["cpu"])), "never the other's hand"
        if not v.get("fim"):
            w = T(st, other, {"desde": v["evn"] - len(v["ev"])})
            assert w["pts"] == v["pts"][::-1] and w["ev"] == T(st, other, {"desde": v["evn"] - len(v["ev"])})["ev"]
            assert [e["k"] for e in w["ev"]] == [e["k"] for e in v["ev"]] and all(e.get("s") in (None, 1 - x.get("s", 0)) for e, x in zip(w["ev"], v["ev"]) if "s" in x)
            for x in (v, w):
                assert x["ev"][-1]["v"] == {k: y for k, y in x.items() if k not in ("ev", "ultima", "at", "evn")}
            assert all(c is None or c == w["h"]["you"][j] for j, c in enumerate(v["h"]["cpu"])), "the other's played cards, as they hold them"
    else:
        raise AssertionError("an online BioTruco match that never ends")
    w = T(st, other, {})
    assert v["fim"]["won"] != w["fim"]["won"] and not st["truco_online"], "both saw the end: the match goes"
    win = [x for x in (v, w) if x["fim"]["won"]][0]
    assert sum(x["amount"] for x in st["ledger"]) == win["fim"]["coins"] > 0 and sorted(r["v"] for r in st["truco"].values()) == [0, 1]
# A bet waits for the other's answer; W.O. after 30 min without the other's move.
st = {"ledger": [], "cards": {"Bia": []}}
T(st, "Abel", {"op": "desafiar", "para": "Bia", "alvo": 13}); T(st, "Bia", {"op": "aceitar", "de": "Abel"})
t = next(iter(st["truco_online"].values()))
T(st, "Abel", {"op": "aposta"})
assert T(st, "Bia", {})["h"]["aposta"] == {"by": 1, "ok": None}
for who, body, now in (("Abel", {"op": "jogar", "i": 0}, 1000), ("Bia", {"op": "jogar", "i": 0}, 1000), ("Bia", {"op": "wo"}, 9999), ("Abel", {"op": "wo"}, 2799)):
    try:
        T(st, who, body, now); raise AssertionError(body)
    except ValueError:
        pass
assert T(st, "Bia", {"op": "aposta_sim"})["h"]["aposta"] == {"by": 1, "ok": True} and t["h"]["aposta"] == {"by": 0, "ok": True}
assert T(st, "Bia", {"op": "wo"}, 1000 + server.TRUCO_ESPERA)["fim"]["won"] and st["truco"]["Abel"]["d"] == 1
# Against the machine with that member's deck: it deals only from those 5 cards; it counts and pays like a normal match.
for body in ({"op": "novo", "alvo": 13, "contra": "Eve"}, {"op": "novo", "alvo": 13, "contra": "Hugo"}):
    try:
        T({"ledger": [], "cards": {"Eve": [c["name"] for c in dc[:5]]}}, "Eve", body); raise AssertionError(body)
    except ValueError:
        pass
st = {"ledger": [], "cards": {"Bia": [c["name"] for c in dc[5:10]]}}
v = T(st, "Eve", {"op": "novo", "alvo": 13, "contra": "Bia"})
while not v.get("fim"):
    assert {c["name"] for c in st["truco_aberto"]["Eve"]["h"]["cpu"]} <= set(st["cards"]["Bia"]) and v["rival"] == "Bia"
    v = T(st, "Eve", {"op": "desisto"})
assert "máquina de Bia" not in str(st["ledger"]) and st["truco"]["Eve"]["d"] == 1
st0 = server.load_state(); st0.setdefault("cards", {})["Bia"] = []; server.save_state(st0)
o = json.loads(call("/api/truco", {"op": "desafiar", "para": "Bia", "alvo": 13}, cookie=me)[1])
assert o["truco_desafios"][0]["para"] == "Bia" and "truco_desafios" not in json.loads(call("/api/state")[1])
assert set(json.loads(call("/api/truco", {"poll": 1}, cookie=me)[1])) == {"jogo_truco", "truco_desafios"}
assert json.loads(call("/api/truco", {"op": "cancelar"}, cookie=me)[1])["truco_desafios"] == []
# Notifications: a phone's subscription (https only), Gab alone sends; the Pix bonus pays each name once per game.
server.PUSH_SUBS = tmp / "push.json"
sub = {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "BPk", "auth": "xyz"}}
assert "error" in json.loads(call("/api/push_sub", {"sub": {**sub, "endpoint": "http://evil"}})[1]) and "error" in json.loads(call("/api/push_sub", {"sub": {"endpoint": sub["endpoint"]}})[1])
assert json.loads(call("/api/push_sub", {"sub": sub}, cookie=me)[1]) == {"ok": True} and json.loads(server.PUSH_SUBS.read_text())[sub["endpoint"]]["user"] == "Dan"
assert json.loads(call("/api/push_sub", {"sub": sub, "off": True})[1]) == {"ok": True} and json.loads(server.PUSH_SUBS.read_text()) == {}
assert "error" in json.loads(call("/api/push_send", {"body": "oi"}, cookie=me)[1])
if server.push:
    assert len(json.loads(call("/api/push/key")[1])["key"]) == 87
eve = "biofut=" + server.sign("Eve", "127.0.0.1")  # Dan is Conselho: a plain member can't pay the bonus, nor push
assert "error" in json.loads(call("/api/pix_bonus", {"names": ["Eve"]}, cookie=eve)[1]) and "error" in json.loads(call("/api/push_send", {"body": "oi"}, cookie=eve)[1])
server.ADMIN = "adm"
def staff(path, body):
    rq = urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json", "X-BioFut-Admin": "adm"})
    try:
        with urllib.request.urlopen(rq) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())
assert staff("/api/pix_bonus", {"names": ["Dan", "Dan", " ", "Eve"], "date": "2026-10-22"})["pix_bonus"] == ["Dan", "Eve"]
assert staff("/api/pix_bonus", {"names": ["Dan"], "date": "2026-10-22"})["pix_bonus"] == [] and staff("/api/pix_bonus", {"names": ["Dan"], "date": "2026-10-29"})["pix_bonus"] == ["Dan"]
# Gab's buttons on a member's page: coins and a gift card (admin only: the Conselho can't), a push to one member's phones.
assert "error" in json.loads(call("/api/admin_give", {"name": "Eve", "coins": 5}, cookie=me)[1])
b0, k = staff("/api/admin_give", {"name": "Eve", "coins": 0, "card": ""}), None
assert "error" in b0 and "error" in staff("/api/admin_give", {"name": "Eve", "coins": 5000})
o = staff("/api/admin_give", {"name": "Eve", "coins": 7.5, "reason": "teste"})
k = next(n for n in o["prices"] if n not in (o["cards"].get("Eve") or []))
o2 = staff("/api/admin_give", {"name": "Eve", "card": k})
assert o2["balances"]["Eve"] == o["balances"]["Eve"] and k in o2["cards"]["Eve"] and "error" in staff("/api/admin_give", {"name": "Eve", "card": k})
assert "error" in staff("/api/admin_give", {"name": "Eve", "card": "Ninguém Assim"})
if server.push:
    assert "não ativou" in staff("/api/push_send", {"to": "Eve", "body": "oi"})["error"]
server.ADMIN = ""
# Cup streaming: mediamtx asks /api/stream_auth; watching is public, publishing needs the PIN and a cam-* path.
ok = lambda **a: server.stream_ok(a, pin="1234")
assert ok(action="read", path="anything") and ok(action="publish", path="cam-gol-norte", password="1234")
assert not ok(action="publish", path="cam-gol-norte", password="12345") and not ok(action="publish", path="cam-x")
assert not ok(action="publish", path="youtube", password="1234") and not ok(action="publish", path="cam-" + "x" * 30, password="1234")
assert not server.stream_ok({"action": "publish", "path": "cam-a", "password": ""}, pin="")  # no PIN set: nobody streams
assert server.live_cams("http://127.0.0.1:1/v3/paths/list") == []  # relay off: no cameras, no crash
server.STREAM_PIN, server.LANCES, lances0 = "1234", tmp / "lances.jsonl", server.LANCES
def raw(path, body, **hd):
    try:
        with urllib.request.urlopen(urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json", **hd})) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
pub = {"action": "publish", "path": "cam-principal", "password": "1234", "ip": "203.0.113.9"}
assert raw("/api/stream_auth", pub) == 200 and raw("/api/stream_auth", dict(pub, password="9")) == 401
assert raw("/api/stream_auth", pub, **{"X-Forwarded-For": "203.0.113.9"}) == 403, "through nginx: refused"
assert call("/api/lance", {"text": "!gol", "sender": "Fulano", "phone": "5551998765432"})[0] == 200
assert raw("/api/lance", {"cam": "principal"}, **{"X-Stream-Pin": "1234"}) == 200 and raw("/api/lance", {}, **{"X-Stream-Pin": "0"}) == 403
rows = [json.loads(l) for l in server.LANCES.read_text(encoding="utf-8").splitlines()]
assert [r["src"] for r in rows] == ["bot", "cam"] and rows[1]["cam"] == "principal" and "5551998765432" not in server.LANCES.read_text(encoding="utf-8")
assert [r["kind"] for r in rows] == ["gol", "lance"] and rows[1]["t"] is None
now = time.time()  # a mark from a phone that is not streaming, queued offline 10 min ago: its tap time stays
assert raw("/api/lance", {"kind": "escanteio", "t": now - 600, "off": -250, "sender": "beira"}, **{"X-Stream-Pin": "1234"}) == 200
r = json.loads(server.LANCES.read_text(encoding="utf-8").splitlines()[-1])
assert (r["kind"], r["t"], r["off"], r["cam"], r["who"]) == ("escanteio", round(now - 600, 2), -250, "", "beira")
w = server.lance_row({"kind": "x", "t": now + 60, "off": "a"}, "?", "cam", now)
assert (w["kind"], w["t"], w["off"]) == ("lance", None, None), "unknown kind, a tap in the future and a bad offset are dropped"
assert json.load(urllib.request.urlopen(url + "/api/stream"))["t"] > now - 5
# SuperCopa live: the staff's schedule, the group table (head-to-head breaks a tie), the final and 3rd place filled from it,
# events and scorers, the /transmitir marks inside each game's time, the palpite, and only the staff can change it.
cp = server.copa_default()
assert [(j["id"], j["fase"], j["hora"], j["a"], j["b"], j["duracao"]) for j in cp["jogos"]][:2] == [
    ("j1", "grupo", "08:30", "Bagres", "Pavões", 25), ("j2", "grupo", "09:10", "Axolotes", "Babuínos", 25)]
grupo = [j for j in cp["jogos"] if j["fase"] == "grupo"]
assert len(grupo) == 6 and len({frozenset((j["a"], j["b"])) for j in grupo}) == 6, "every pair once"
assert [(j["fase"], j["hora"], j["a"]) for j in cp["jogos"][6:]] == [("3o", "13:30", None), ("final", "14:00", None)]
t0 = 1.79e9
for jid, ga, gb in (("j1", 1, 2), ("j2", 1, 1), ("j3", 0, 3), ("j4", 0, 1), ("j5", 0, 1)):
    server.copa_act(cp, {"op": "status", "id": jid, "status": "ao_vivo"}, t0)
    server.copa_act(cp, {"op": "placar", "id": jid, "gols_a": ga, "gols_b": gb}, t0)
    server.copa_act(cp, {"op": "status", "id": jid, "status": "fim"}, t0 + 1500)
assert cp["jogos"][7]["a"] is None, "the final waits for the last group game"
server.copa_act(cp, {"op": "status", "id": "j6", "status": "ao_vivo"}, t0)
server.copa_act(cp, {"op": "evento", "id": "j6", "tipo": "falta", "time": "a"}, t0 + 60)
server.copa_act(cp, {"op": "status", "id": "j6", "status": "fim"}, t0 + 1500)
tab = server.copa_tabela(cp)
assert [r["time"] for r in tab] == ["Bagres", "Babuínos", "Pavões", "Axolotes"], "Babuínos beat Pavões, tied on P, SG and GP"
assert {k: tab[0][k] for k in ("P", "J", "V", "E", "D", "GP", "GC", "SG")} == {"P": 6, "J": 3, "V": 2, "E": 0, "D": 1, "GP": 5, "GC": 2, "SG": 3}
assert [(j["a"], j["b"]) for j in cp["jogos"][6:]] == [("Pavões", "Axolotes"), ("Bagres", "Babuínos")]
server.copa_act(cp, {"op": "jogo", "id": "j7", "a": "Axolotes", "b": "Pavões"}, t0)
server.copa_act(cp, {"op": "placar", "id": "j6", "gols_a": 0, "gols_b": 0}, t0)
assert (cp["jogos"][6]["a"], cp["jogos"][6]["manual"]) == ("Axolotes", True), "set by hand: the table leaves it"
f = cp["jogos"][7]
server.copa_act(cp, {"op": "jogo", "id": "j8", "yt_video": "https://www.youtube.com/live/abcdefghijk?si=x", "yt_inicio": t0 + 2000, "duracao": 30, "hora": "14:10"}, t0)
assert (f["yt_video"], f["duracao"], f["hora"]) == ("abcdefghijk", 30, "14:10")
server.copa_act(cp, {"op": "status", "id": "j8", "status": "ao_vivo"}, t0 + 2100)
for i, (lado, quem) in enumerate((("a", "Fulano"), ("a", "Fulano"), ("b", None))):  # 10 s apart: the same goal twice within 5 s is one double tap
    server.copa_act(cp, {"op": "evento", "id": "j8", "tipo": "gol", "time": lado, "jogador": quem}, t0 + 2200 + 10 * i)
server.copa_act(cp, {"op": "evento", "id": "j8", "tipo": "gol", "time": "b", "jogador": "Ciclano"}, t0 + 2300)
server.copa_act(cp, {"op": "del_evento", "id": "j8", "idx": -1}, t0 + 2310)
assert (f["gols_a"], f["gols_b"], len(f["eventos"])) == (2, 1, 3), "undo takes the goal back"
assert server.copa_artilharia(cp) == [{"jogador": "Fulano", "time": "Bagres", "gols": 2, "assist": 0}]
for ev in ({"tipo": "gol", "time": "b", "jogador": "Beltrano", "assist": "Fulano", "sofreu": "x"}, {"tipo": "falta", "time": "a", "jogador": "Fulano", "sofreu": "Beltrano", "assist": "x"},
           {"tipo": "amarelo", "time": "a", "jogador": "Fulano"}, {"tipo": "vermelho", "time": "b"}):
    server.copa_act(cp, {"op": "evento", "id": "j8", **ev}, t0 + 2320)
g, fa, am, vm = f["eventos"][-4:]
assert (g["assist"], g["sofreu"], fa["sofreu"], fa["assist"], am["tipo"], vm["jogador"]) == ("Fulano", None, "Beltrano", None, "amarelo", None), "assist only on goals, fouled only on fouls"
assert server.copa_artilharia(cp)[:2] == [{"jogador": "Fulano", "time": "Bagres", "gols": 2, "assist": 0}, {"jogador": "Beltrano", "time": "Babuínos", "gols": 1, "assist": 0}]
assert {"jogador": "Fulano", "time": "Babuínos", "gols": 0, "assist": 1} in server.copa_artilharia(cp), "an assist counts for the scoring side"
for _ in range(4):
    server.copa_act(cp, {"op": "del_evento", "id": "j8", "idx": -1}, t0 + 2325)
assert server.copa_artilharia(cp) == [{"jogador": "Fulano", "time": "Bagres", "gols": 2, "assist": 0}]
lances = [{"t": t0 + 2330, "kind": "escanteio", "who": "beira"}, {"t": None, "ts": t0 + 2340, "kind": "zzz"}, {"t": t0 + 50, "kind": "gol"}, "x"]
v = server.copa_view(cp, [r for r in lances if isinstance(r, dict)], t0 + 2400)
vf = v["jogos"][7]
assert [(r["kind"], r["seg"]) for r in vf["lances"]] == [("escanteio", 230), ("lance", 240)], "only the marks inside this game"
assert vf["lances"][0]["link"] == f"https://youtu.be/abcdefghijk?t={330 - server.COPA_LEAD}" and vf["eventos"][0]["seg"] == 100
assert [r["kind"] for r in v["jogos"][5]["lances"]] == ["gol"] and v["jogos"][0]["vencedor"] == "Pavões" and v["tabela"][0]["time"] == "Bagres"
fz = server.copa_forca(cp)
p = server.copa_palpite(fz, "Bagres", "Axolotes")
assert abs(p["v"] + p["e"] + p["d"] - 1) < 1e-3 and p["v"] > p["d"] and p["xa"] > p["xb"]
p0 = server.copa_palpite(server.copa_forca(server.copa_default()), "Bagres", "Pavões")
assert p0["v"] == p0["d"] and p0["xa"] == 1.5
f["status"], f["pen_a"], f["pen_b"], f["gols_b"] = "fim", 4, 3, 2
assert server.copa_vencedor(f) == "Bagres" and server.copa_vencedor({**f, "pen_a": None, "pen_b": None}) is None
for bad in ({"op": "x"}, {"op": "placar", "id": "j1", "gols_a": 100, "gols_b": 0}, {"op": "placar", "id": "j1", "gols_a": "1", "gols_b": 0},
            {"op": "placar", "id": "j1", "gols_a": 1, "gols_b": 0, "pen_a": 3, "pen_b": 2}, {"op": "placar", "id": "j8", "gols_a": 1, "gols_b": 1, "pen_a": 3},
            {"op": "status", "id": "j1", "status": "pausa"}, {"op": "evento", "id": "j1", "tipo": "gol"}, {"op": "evento", "id": "j1", "tipo": "voo"},
            {"op": "evento", "id": "j1", "tipo": "falta", "jogador": "x" * 41}, {"op": "del_evento", "id": "j1", "idx": 5}, {"op": "jogo", "id": "j9"},
            {"op": "jogo", "id": "j1", "a": "Zebras"}, {"op": "jogo", "id": "j1", "b": "Bagres", "a": "Bagres"}, {"op": "jogo", "id": "j1", "duracao": 3},
            {"op": "jogo", "id": "j1", "hora": "25:00"}, {"op": "jogo", "id": "j1", "yt_video": "nada"}, {"op": "jogo", "id": "j1", "inicio": 5},
            {"op": "jogo", "id": "j1", "remover": True}, {"op": "times", "times": ["A"]}, {"op": "times", "times": ["A", "A"]}, {"op": "times", "times": ["Zebras", "Bagres"]},
            {"op": "status", "id": "j99", "status": "fim"}):
    try: server.copa_act(cp, bad, t0); raise AssertionError(bad)
    except ValueError: pass
c5 = server.copa_act(server.copa_default(), {"op": "times", "times": ["A", "B", "C", "D", "E"]}, t0)
assert sum(j["fase"] == "grupo" for j in c5["jogos"]) == 10 and c5["jogos"][-1]["fase"] == "final"
server.copa_act(c5, {"op": "jogo", "fase": "grupo", "a": "A", "b": "B"}, t0)
assert c5["jogos"][-1]["id"] == "j13" and server.copa_act(c5, {"op": "jogo", "id": "j13", "remover": True}, t0)["jogos"][-1]["id"] == "j12"
cr, T = server.copa_default(), 1_800_000_000.0
jr = cr["jogos"][0]  # j1 has both teams
for st, dt in (("ao_vivo", 0), ("agendado", 60), ("ao_vivo", 120)): server.copa_act(cr, {"op": "status", "id": jr["id"], "status": st}, T + dt)
assert jr["inicio"] == T + 120, "no events yet: a mis-start resets the clock"
server.copa_act(cr, {"op": "evento", "id": jr["id"], "tipo": "gol", "time": "a"}, T + 200)
for st, dt in (("agendado", 300), ("ao_vivo", 360)): server.copa_act(cr, {"op": "status", "id": jr["id"], "status": st}, T + dt)
assert jr["inicio"] == T + 120 and jr["gols_a"] == 1, "a game with a goal keeps its clock after agendado and ao vivo again"
for dt in (400, 401, 420): server.copa_act(cr, {"op": "evento", "id": jr["id"], "tipo": "escanteio", "time": "b"}, T + dt)
for dt in (500, 503): server.copa_act(cr, {"op": "evento", "id": jr["id"], "tipo": "gol", "time": "a", "jogador": "Fulano", "ts": T + 499}, T + dt)
assert [e["tipo"] for e in jr["eventos"]].count("escanteio") == 2 and jr["gols_a"] == 2, "a double tap or a resent goal counts once; a corner 20 s later is a new one"
try: server.copa_act(server.copa_default(), {"op": "status", "id": "j7", "status": "ao_vivo"}, t0); raise AssertionError("no teams yet")
except ValueError: pass
server.COPA, copa0, server.ADMIN = tmp / "copa.json", server.COPA, "adm"
assert json.loads(call("/api/copa")[1])["jogos"][0]["a"] == "Bagres"
assert call("/api/copa", {"action": "copa", "op": "status", "id": "j1", "status": "ao_vivo"}, cookie=eve)[0] == 403
assert call("/api/copa", {"action": "copa", "op": "status", "id": "j1", "status": "ao_vivo"})[0] == 403
assert call("/api/copa", {"action": "copa", "op": "placar", "id": "j1", "gols_a": 120, "gols_b": 0}, cookie=me)[0] == 400
s, b = call("/api/copa", {"action": "copa", "op": "status", "id": "j1", "status": "ao_vivo"}, cookie=me)
assert s == 200 and json.loads(b)["jogos"][0]["status"] == "ao_vivo" and json.loads(server.COPA.read_text(encoding="utf-8"))["jogos"][0]["inicio"]
server.LANCES.parent.mkdir(exist_ok=True)
with server.LANCES.open("w", encoding="utf-8") as fh:
    fh.write(json.dumps({"t": json.loads(server.COPA.read_text(encoding="utf-8"))["jogos"][0]["inicio"], "kind": "falta", "who": "beira"}) + "\n")
time.sleep(.06)  # inicio is rounded to 0.1 s: the lance goes on it, the view comes after it, and "w" drops the earlier lances that can fall in the rounded window
o = staff("/api/copa", {"action": "copa", "op": "evento", "id": "j1", "tipo": "gol", "time": "b", "jogador": "Fulano"})
assert o["jogos"][0]["gols_b"] == 1 and o["artilharia"][0]["time"] == "Pavões" and [r["kind"] for r in o["jogos"][0]["lances"]] == ["falta"]
server.COPA, server.ADMIN = copa0, ""
# #/historia: GET is public ({"copas": []} with no file), the facts carry their sources; only the staff change a status or a text
server.HISTORIA, hist0, server.ADMIN = tmp / "historia.json", server.HISTORIA, "adm"
assert json.loads(call("/api/historia")[1]) == {"copas": []}, "no file yet: an empty history, not a 404"
fone = "tel " + "9" * 11  # built here: no phone number in the repo
server.HISTORIA.write_text(json.dumps({
    "copas": [{"ano": 2023, "campeao": "Bagres", "vice": "Pavões", "final": {"a": "Bagres", "b": "Pavões", "gols_a": 1, "gols_b": 1, "nota": "planilha"},
               "artilheiro": {"nome": "Fulano", "gols": 3}, "melhor_jogador": "Beltrano", "melhor_goleiro": None, "local": None,
               "fontes": [{"campo": "jogos, placares, artilheiro", "data": None, "autor": None, "trecho": "planilha"},
                          {"campo": "campeao (capitao)", "data": "2026-10-03", "autor": "Ciclano", "trecho": "Bagres campeões " + fone}]},
              {"ano": 2022, "campeao": "Axolotes", "final": None, "artilheiro": None, "fontes": []}],
    "conflitos": [{"tema": "2023 melhor jogador", "site": "Beltrano", "fonte": "Ciclano diz Fulano"}, {"tema": "2026 capitaes", "site": "x", "fonte": "y"}, {"tema": "2023 melhor goleiro", "site": "a", "fonte": "b", "decisao": "a, decidido em 2026-11-20"}],
    "sem_fonte": ["2023: melhor goleiro"]}), encoding="utf-8")
s, b = call("/api/historia")
h = json.loads(b)
assert s == 200 and [c["ano"] for c in h["copas"]] == [2022, 2023] and "9" * 10 not in b.decode(), "sorted by year, phones cut"
f = {x["campo"]: x for x in h["copas"][1]["fatos"]}
assert f["campeao"]["status"] == "com_fonte" and f["campeao"]["fontes"][0]["autor"] == "Ciclano" and f["campeao"]["fontes"][0]["trecho"].endswith("…")
assert f["final"]["valor"] == "Bagres 1×1 Pavões" and f["final"]["nota"] == "planilha" and f["artilheiro"]["valor"] == "Fulano · 3 gols"
assert f["melhor_jogador"]["status"] == "em_disputa" and f["melhor_jogador"]["disputa"] == {"site": "Beltrano", "fonte": "Ciclano diz Fulano", "decisao": None}
assert f["melhor_goleiro"]["status"] != "em_disputa" and not f["melhor_goleiro"]["disputa"] and f["melhor_goleiro"]["decisao"] == "a, decidido em 2026-11-20", "decisao = settled"
assert f["melhor_goleiro"]["status"] == "sem_registro" and "nota" not in f
assert {x["campo"]: x["status"] for x in h["copas"][0]["fatos"]}["campeao"] == "sem_fonte"
ano = {"action": "historia", "op": "status", "ano": 2023, "campo": "melhor_jogador", "status": "confirmado"}
assert call("/api/historia", ano)[0] == 403, "anon"
assert call("/api/historia", ano, cookie=eve)[0] == 403, "membro"
for bad in ({"op": "x", "ano": 2023, "campo": "final"}, {"op": "status", "ano": 1999, "campo": "final", "status": "confirmado"},
            {"op": "status", "ano": "2023", "campo": "final", "status": "confirmado"}, {"op": "status", "ano": 2023, "campo": "vice", "status": "confirmado"},
            {"op": "status", "ano": 2023, "campo": "final", "status": "talvez"}, {"op": "status", "ano": 2023, "campo": "nota", "status": "confirmado"},
            {"op": "texto", "ano": 2023, "campo": "final", "texto": "x" * 161}, {"op": "texto", "ano": 2023, "campo": "final", "texto": 3}):
    assert call("/api/historia", {"action": "historia", **bad}, cookie=me)[0] == 400, bad
s, b = call("/api/historia", ano, cookie=me)
f = {x["campo"]: x for x in json.loads(b)["copas"][1]["fatos"]}
assert s == 200 and f["melhor_jogador"]["status"] == "confirmado" and f["melhor_jogador"]["staff"]["por"] == "Dan" and f["melhor_jogador"]["disputa"]
o = staff("/api/historia", {"action": "historia", "op": "texto", "ano": 2023, "campo": "melhor_goleiro", "texto": " Fulano "})
f = {x["campo"]: x for x in o["copas"][1]["fatos"]}
assert f["melhor_goleiro"]["valor"] == "Fulano" and f["melhor_goleiro"]["status"] == "com_fonte" and f["melhor_goleiro"]["fontes"][0]["autor"] == "admin"
o = staff("/api/historia", {"action": "historia", "op": "texto", "ano": 2023, "campo": "nota", "texto": "Final na chuva."})
assert [x["valor"] for x in o["copas"][1]["fatos"] if x["campo"] == "nota"] == ["Final na chuva."]
disk = json.loads(server.HISTORIA.read_text(encoding="utf-8"))
assert disk["copas"][0]["melhor_goleiro"] is None and disk["copas"][0]["staff"]["melhor_goleiro"]["texto"] == "Fulano", "the mined value stays, the staff text lies over it"
assert json.loads(call("/api/historia")[1]) == o, "the GET sees the write at once"
staff("/api/historia", {"action": "historia", "op": "texto", "ano": 2023, "campo": "melhor_goleiro", "texto": ""})
staff("/api/historia", {"action": "historia", "op": "status", "ano": 2023, "campo": "melhor_jogador", "status": None})
f = {x["campo"]: x for x in json.loads(call("/api/historia")[1])["copas"][1]["fatos"]}
assert f["melhor_goleiro"]["status"] == "sem_registro" and f["melhor_jogador"]["status"] == "em_disputa" and f["melhor_jogador"]["staff"] is None, "undo = back to the data"
assert "melhor_goleiro" not in json.loads(server.HISTORIA.read_text(encoding="utf-8"))["copas"][0]["staff"]
server.HISTORIA, server.ADMIN = hist0, ""
server.STREAM_PIN, server.LANCES = "", lances0
server.FAILS.clear()
httpd.shutdown()

# Pix reminder: the day after a game, from 10:00, once per game (a flag in the state), never on the game's day, never muted,
# never a name (the joke comes from the wiki at runtime; a title with a name of the state, or a capital, is skipped).
ptmp = Path(tempfile.mkdtemp())
server.STATE, server.WIKI, server.AVISOS, server.PIX_JOKES = ptmp / "state.json", ptmp / "wiki", ptmp / "avisos.jsonl", ptmp / "piadas.txt"
server.WIKI.mkdir()
(server.WIKI / "public.json").write_text(json.dumps({"bits": {
    "a": {"title": "A bola foi parar no telhado", "score": 9}, "b": {"title": "Zezinho Teste sumiu", "score": 10},
    "c": {"title": "Chegou o Fulanão", "score": 10}, "d": {"title": "Ninguém riu", "score": 3}}}), encoding="utf-8")
DATA.setdefault("pix", {"key": "pix@example.com"})
key = DATA["pix"]["key"]
pst = new_state()
pst["match"].update(date="2026-10-22", confirmed=[f"Jog{i}" for i in range(11)] + ["Zezinho Teste"])
pst["ledger"].append({"player": "Devedor Silva", "amount": -40, "reason": "teste"})
server.save_state(pst)
sent = []
server.bot_post = lambda route, obj: sent.append((route, obj))
assert server.pix_tick(server.kickoff("2026-10-22", "23:00")) == [] and not sent, "not on the game's day"
assert server.pix_tick(server.kickoff("2026-10-23", "09:59")) == [] and not sent, "not before 10:00"
pst["silencio"] = server.kickoff("2026-10-23", "12:00")
server.save_state(pst)
server.pix_tick(server.kickoff("2026-10-23", "10:30"))
assert not sent and "pix_lembrete" not in server.load_state(), "muted: nothing, and it still owes the reminder"
server.pix_tick(server.kickoff("2026-10-23", "12:01"))
assert len(sent) == 1 and sent[0][0] == "/group", sent
text = sent[0][1]["text"]
assert text.startswith("🤖 ") and text.endswith(f"Pix da quadra: {key}") and "telhado" in text, text  # 🤖 = the bot puts its AG tag on it
names = server.name_words(server.load_state())
assert {"zezinho", "devedor", "silva", "jog0"} <= names and not names & {w.lower() for w in __import__("re").findall(r"\w{3,}", text)}, text
for t in ("12:30", "23:59"):
    server.pix_tick(server.kickoff("2026-10-23", t))
assert len(sent) == 1 and server.load_state()["pix_lembrete"] == "2026-10-22", "once per game, the flag survives a restart"
server.pix_tick(server.kickoff("2026-10-24", "10:30"))
assert len(sent) == 1, "two days later: nothing"
# no clean joke anywhere -> the neutral line; Gab's own file goes first, still without names
(server.WIKI / "public.json").write_text(json.dumps({"bits": {"b": {"title": "Zezinho Teste sumiu", "score": 10}}}), encoding="utf-8")
assert server.pix_jokes(server.load_state()) == []
server.PIX_JOKES.write_text("Zezinho Teste pagou\nQuadra paga, consciência leve\n", encoding="utf-8")
assert server.pix_jokes(server.load_state()) == ["Quadra paga, consciência leve"]
st2 = server.load_state(); st2["match"]["date"], st2["pix_lembrete"] = "2026-10-29", None; server.PIX_JOKES.unlink(); server.save_state(st2)
server.pix_tick(server.kickoff("2026-10-30", "10:00"))
assert len(sent) == 2 and server.PIX_FALLBACK in sent[1][1]["text"], sent
st2["match"]["confirmed"] = st2["match"]["confirmed"][:3]; st2["match"]["date"] = "2026-11-05"; server.save_state(st2)
server.pix_tick(server.kickoff("2026-11-06", "10:00"))
assert len(sent) == 2, "3 on the list and not in the tabela: no game, no reminder"
# SuperCopa noon post (2026-10-26): once a day from 12:00, never 23:00-08:00, never muted, "é hoje" on the day, nothing after
sent.clear()
k = server.kickoff
server.COPA_COUNT_URL = ""  # no network in tests; the count has its own block below
assert [d for d in range(-2, 27) if server.copa_day(d)] == [0, 1, 2, 3, 4, 6, 8, 10, 12, 14] + list(range(16, 27)), "daily to 05/11, every 2 days, daily from 18/11"
COPA_DAY0, server.copa_day = server.copa_day, lambda d: d >= 0  # the timing below, every day
assert server.copa_days(k("2026-11-10", "11:00")) == 11 and server.copa_days(k("2026-11-21", "20:00")) == 0 and server.copa_days(k("2026-11-22")) == -1
server.copa_tick(k("2026-11-10", "11:59"))
assert not sent, "not before 12:00"
told, server.bot_post = [], lambda route, obj: (told if route == "/notify" else sent).append((route, obj))  # avisos: the story to post by hand
server.copa_tick(k("2026-11-10", "12:00"))
assert len(told) == 1 and told[0][1]["text"].startswith("📸 Story de hoje") and "Sticker de link" not in told[0][1]["text"] and "#supercopa" in told[0][1]["text"], told
assert told[0][1].get("image", f"{server.SITE}/og/story-11.jpg") == f"{server.SITE}/og/story-11.jpg"
assert server.COPA_FORM in server.story_note(k("2026-11-05", "12:00")), "the form for the link sticker while it is open"
assert len(sent) == 1 and sent[0][0] == "/group" and sent[0][1]["text"].startswith("🤖 Faltam 11 dias.") and server.COPA_FORM not in sent[0][1]["text"], "after 05/11: no form"
assert sent[0][1].get("image", f"{server.SITE}/og/copa-11.jpg") == f"{server.SITE}/og/copa-11.jpg" and "inscrito" not in sent[0][1]["text"]
for t in ("12:30", "22:59"):
    server.copa_tick(k("2026-11-10", t))
server.copa_tick(k("2026-11-11", "23:30")); server.copa_tick(k("2026-11-12", "07:59"))
assert len(sent) == 1 and server.load_state()["copa_post"] == "2026-11-10", "once a day, never at night"
cst = server.load_state(); cst["silencio"] = k("2026-11-12", "13:00"); server.save_state(cst)
server.copa_tick(k("2026-11-12", "12:00"))
assert len(sent) == 1 and server.load_state()["copa_post"] == "2026-11-10", "muted: nothing, still owed"
server.copa_tick(k("2026-11-12", "13:01"))
assert len(sent) == 2 and "episódio 9:" in sent[1][1]["text"] and sent[1][1]["text"].split(".")[0] != sent[0][1]["text"].split(".")[0], sent
server.copa_tick(k("2026-11-20", "12:00"))
assert sent[-1][1]["text"].startswith("🤖 Falta 1 dia."), sent[-1]
server.copa_tick(k("2026-11-21", "07:59"))
assert len(sent) == 3, "the day itself: not before 08:00"
server.copa_tick(k("2026-11-21", "08:00"))
assert len(sent) == 4 and sent[-1][1]["text"].startswith("🤖 É hoje"), sent[-1]
server.copa_tick(k("2026-11-22", "12:00")); server.copa_tick(k("2026-11-30", "12:00"))
assert len(sent) == 4, "nothing after the Copa"
server.copa_day = COPA_DAY0
# The one-time group post: once ever, with its banner, never at night, never muted
n = len(sent); cst = server.load_state(); cst["silencio"] = k("2026-11-12", "13:00"); server.save_state(cst)
for t in (k("2026-11-12", "07:59"), k("2026-11-12", "12:00"), k("2026-11-12", "23:00")):
    server.anuncio_tick(t)
assert len(sent) == n and "anuncio" not in server.load_state(), "night or muted: nothing, still owed"
server.anuncio_tick(k("2026-11-12", "13:01")); server.anuncio_tick(k("2026-11-13", "13:01"))
assert sent[n:] == [("/group", {"text": server.ANUNCIO[1].replace("{pin}", server.STREAM_PIN), "image": f"{server.SITE}/copa_art.jpg"})] and server.load_state()["anuncio"] == "copa-2026-11-20", sent
assert "PIN {pin}" in server.ANUNCIO[1], "the PIN is filled at send time, never written in the repo"
assert (server.HERE / "copa_art.jpg").exists() and "copa_art.jpg" in (server.HERE / "deploy.ps1").read_text(encoding="utf-8")
assert 'data-mark="gol"' in (server.HERE / "index.html").read_text(encoding="utf-8"), "members mark goals and lances on #/copa"
av = (server.HERE / "aovivo.html").read_text(encoding="utf-8")
assert "fetch('/api/copa')" in av and 'class="pl"' in av and 'class="clk"' in av and "tvHref" not in (server.HERE / "index.html").read_text(encoding="utf-8"), "/aovivo shows the score bar and the Copa button opens it"
del sent[n:]
# The bot's health (2026-10-30, it sat logged out for 3 days): checked every 10 min, down 20 min -> one push to Gab, back -> one more
pushed, health, saved = [], {"ok": True, "up": False}, (server.push_to, server.bot_post, server.BOT_URL)
server.push_to, server.BOT_URL = lambda u, m: pushed.append(m["title"]), "http://127.0.0.1:1/notify"
server.bot_post = lambda route, obj: asked.append(route) or health
asked = []
for t in range(0, 3000, 60):
    server.bot_tick(1e6 + t)
assert pushed == ["🤖 Bot fora do WhatsApp"] and len(asked) == 5, (pushed, asked)
health["up"] = True; server.bot_tick(1e6 + 3600); server.bot_tick(1e6 + 4200)
assert pushed == ["🤖 Bot fora do WhatsApp", "🤖 Bot voltou"] and not server.BOT_DOWN["told"]
server.push_to, server.bot_post, server.BOT_URL = saved
cst = server.load_state(); cst["copa_post"] = ""; server.save_state(cst)
server.copa_tick(k("2026-11-13", "12:00")); server.copa_tick(k("2026-11-14", "12:00"))
assert len(sent) == 5 and "Tu tem 8 dias" in sent[-1][1]["text"], "13/11 (8 left) posts, 14/11 (7 left) does not"
# the count: only when the URL answers {"inscritos": N}; a goalie call while open and short of 4; no form after 05/11
URLOPEN0, server.COPA_COUNT_URL = server.urllib.request.urlopen, "http://127.0.0.1:9/inscritos"
def answer(body):
    server.urllib.request.urlopen = lambda url, timeout=None: __import__("io").BytesIO(body)
answer(b'{"inscritos": 23}')
cap = server.copa_caption(k("2026-11-01", "12:00"))
assert cap == server.COPA_LINES[0].format(n=20) + f" Já são 23 inscritos. Inscrição até 05/11: {server.COPA_FORM}", cap
answer(b'{"inscritos": 23, "goleiros": 2}')
assert "Já são 23 inscritos. Procura-se goleiro: só 2 pra 4 times. Inscrição até 05/11" in server.copa_caption(k("2026-11-01", "12:00"))
answer(b'{"inscritos": 1, "goleiros": 0}')
assert "Já tem 1 inscrito. Procura-se goleiro: nenhum inscrito ainda pra 4 times." in server.copa_caption(k("2026-11-01", "12:00"))
answer(b'{"inscritos": 23, "goleiros": 4}')
assert "goleiro" not in server.copa_caption(k("2026-11-01", "12:00"))
assert server.copa_caption(k("2026-11-05", "12:00")).endswith(f"Última chance: a inscrição fecha hoje: {server.COPA_FORM}")
cap = server.copa_caption(k("2026-11-06", "12:00"))
assert cap.endswith(" 23 artistas confirmados.") and server.COPA_FORM not in cap, cap
def boom(url, timeout=None):
    raise OSError("down")
server.urllib.request.urlopen = boom
assert "inscrito" not in server.copa_caption(k("2026-11-01", "12:00")) and server.COPA_FORM in server.copa_caption(k("2026-11-01", "12:00"))
answer(b'{"nomes": ["Rui"]}')
assert "inscrito" not in server.copa_caption(k("2026-11-01", "12:00")) and server.copa_stats() is None
server.urllib.request.urlopen, server.COPA_COUNT_URL = URLOPEN0, ""
# cancel and result texts carry the Copa line before the Copa, not after
cst = server.load_state(); cst["match"]["date"] = "2026-11-12"
cn = server.cancel_match(json.loads(json.dumps(cst)), "teste", k("2026-11-03", "10:00"))
assert cn.startswith("❌ Jogo de 12/11 cancelado (teste).") and "Sabe o que não foi? A SuperCopa BioFut: faltam 18 dias. Inscrição até 05/11" in cn and cn.endswith(server.COPA_FORM), cn
assert "SuperCopa" not in server.cancel_match(json.loads(json.dumps(cst)), "teste", k("2026-11-21", "10:00"))
game = {"teams": [{"name": "Pavões", "gf": 2, "players": [["Zé", 2]]}, {"name": "Bagres", "gf": 1, "players": [["Rui", 1]]}]}
mn = server.match_news(game, k("2026-11-19", "22:00"))
assert mn.startswith("Fim de jogo: Pavões 2 × 1 Bagres.") and mn.endswith("Guarda energia: faltam 2 dias pra SuperCopa."), mn
assert "SuperCopa" not in server.match_news(game, k("2026-11-21", "22:00"))
server.bot_post = BOT_POST0
# Sheet writer guards (sheet.py) on a fake DATABASE tab: no Google call. The 5-year sheet is only ever appended to.
import re as _re, urllib.parse as _up
S, real_sheet = server.sheet, {k: getattr(server.sheet, k) for k in ("ID", "tab", "values", "api", "rules", "BACKUPS", "KEEP")}
def fake_tab(tweak=None, after_put=None, names=("Dan", "P0", "P1", "Ana")):
    grid = [["", "", "Jogo Total"] + [""] * 8 + list(S.HEAD), ["", "", "299"] + [""] * 8 + ["1/10/26", "PRETO", "Dan", "", "", "", ""]]
    grid += [["", "", str(j)] + [""] * 15 for j in (300, 300, 300, 301, 301, 301)]  # empty blocks for the next games
    (tweak or (lambda g: None))(grid)
    puts = []
    def box(rng):
        m = _re.match(r".*!([A-Z])(\d+):([A-Z])(\d*)$", rng)
        return ord(m[1]) - 65, ord(m[3]) - 65, int(m[2]) - 1, int(m[4]) if m[4] else len(grid)
    def values(rng, render=None):
        c0, c1, r0, r1 = box(rng)
        return [list(r[c0:c1 + 1]) for r in grid[r0:r1]]
    def api(path, body=None, method=None):
        rng = _up.unquote(path.split("/values/")[1].split("?")[0])
        c0, _, r0, _ = box(rng)
        puts.append(rng)
        for i, row in enumerate(body["values"]):
            grid[r0 + i][c0:c0 + len(row)] = row
        (after_put or (lambda g: None))(grid)
        return {}
    S.ID, S.tab, S.values, S.api, S.rules = "fake-id", lambda: "DATABASE", values, api, lambda rng: {2: list(names)} if names else {}
    S.BACKUPS, S.KEEP = str(tmp / "sheet-backups"), 2
    return grid, puts
def refused(games, why, **kw):
    grid, puts = fake_tab(**kw)
    before = [list(r) for r in grid]
    try:
        S.push(games, "test"); raise AssertionError(why)
    except ValueError as e:
        assert why in str(e), e
        return grid, puts, before, str(e)
day = lambda date, *names: {"date": date, "teams": [{"name": "PRETO", "players": [[names[0], 1, 0, 0, 1]]},
                                                     {"name": "VERDE", "players": [[n, 0, 1, 0, 0] for n in names[1:]]}]}
grid, puts = fake_tab()
assert S.push([day("2030-01-08", "Dan", "P0")], "Andrei") == [300] and grid[2][11:18] == ["2030-01-08", "PRETO", "Dan", 1, "", "", 1], grid[2]
w = [_js.loads(l) for l in (tmp / "sheet-writes.jsonl").read_text(encoding="utf-8").splitlines()]
assert w[-1]["who"] == "Andrei" and w[-1]["range"] == "'DATABASE'!L3:R4" and w[-1]["ok"] and Path(w[-1]["snapshot"]).exists(), w[-1]  # audit line + snapshot
assert grid[4][11:18] == [""] * 7 and grid[1][13] == "Dan", "nothing outside the new range changes"
try:
    S.push([day("2030-01-08", "Dan", "P0")]); raise AssertionError("double press")
except ValueError as e:
    assert "já tem jogo" in str(e) and puts == ["'DATABASE'!L3:R4"], (e, puts)  # a retry after a timeout writes nothing
grid, puts = fake_tab()
assert S.push([day("2030-02-01", "Dan", "P0"), day("2030-02-01", "Ana", "P1")]) == [300, 301], "two games on one date: both, not half"
assert len(list((tmp / "sheet-backups").glob("sheet-*.json"))) == 2, "only the last KEEP snapshots"
g2 = [day("2030-02-01", "Dan", "P0"), day("2030-02-01", "Ana", "Bruney")]
_, puts, *_ = refused(g2, "fora da lista")
assert puts == [], "all or nothing: the 2nd game's refusal keeps the 1st out too"
_, puts, *_ = refused([day("2030-01-08", "Dan")], "já tem jogo", tweak=lambda g: g[1].__setitem__(11, "08/01/2030"))
_, puts, *_ = refused([day("2030-01-08", "Dan")], "não estão vazias", tweak=lambda g: g[2].__setitem__(12, "AZUL"))  # typed by hand, no Nome
assert puts == [], "non-empty target refused"
_, puts, *_ = refused([day("2030-01-08", "Dan")], "mudou de colunas", tweak=lambda g: g[0].insert(12, "Nova"))
assert puts == [], "a column a human inserted: refused"
_, puts, *_ = refused([day("2030-01-08", "Dan", "P0")], "não são mais do jogo", tweak=lambda g: g[3].__setitem__(2, "999"))  # a sorted block: its rows apart
_, puts, *_ = refused([day("2030-01-08", "Dan")], "lista de nomes", names=())
assert puts == [], "no dropdown on the target rows: refused"
grid, puts, before, err = refused([day("2030-01-08", "Dan", "P0")], "não confere", after_put=lambda g: g[3].__setitem__(13, "Outro") if g[2][13] == "Dan" else None)
assert "sheet-backups" in err and "desfeito: 'DATABASE'!L3:R4" in err and grid == before, (err, grid[2:4])  # read-back mismatch: reported, range put back
assert not _js.loads((tmp / "sheet-writes.jsonl").read_text(encoding="utf-8").splitlines()[-2])["ok"]
# !canon: canon.json lies over member.json, for members only
server.CANON_PAGES = server.WIKI / "canon.json"
(server.WIKI / "member.json").write_text(json.dumps({"pages": [{"slug": "p", "title": "P", "md": "old"}]}))
server.CANON_PAGES.write_text(json.dumps({"p": {"md": "lore"}, "o-bk": {"slug": "o-bk", "title": "O BK", "md": "x"}}))
mem = json.loads(server.wiki_bytes(server.WIKI / "member.json", True)[0])
assert [x["md"] for x in mem["pages"]] == ["lore", "x"] and mem["pages"][1]["photos"] == [], mem
(server.WIKI / "public.json").write_text(json.dumps({"pages": [{"slug": "p", "title": "P", "md": "old"}]}))
assert "o-bk" not in server.wiki_bytes(server.WIKI / "public.json", False)[0].decode(), "canon pages are members only"
# Retrospectiva 2026: OG redirect, public view + hide masking, member-only /me, live voting, static allowlist
r_pub0, r_me0, r_votes0, r_prof0 = server.RETRO_PUB, server.RETRO_ME, server.RETRO_VOTES, server.PROFILES
server.RETRO_PUB = tmp / "retro2026.json"
server.RETRO_ME = tmp / "retro2026_me.json"
server.RETRO_VOTES = tmp / "retro_votes_2026.json"
server.PROFILES = tmp / "retro_profiles.json"
server.RETRO_PUB.write_text(json.dumps({
    "year": 2026,
    "football": {"games": 1, "top_goals": [{"name": "Alice", "v": 3}, {"name": "HiddenGuy", "v": 2}]},
    "perolas": [{"id": "p1", "who": "HiddenGuy", "quote": "teste", "quarter": "Q1"}],
    "sagas": [{"id": "s1", "cast": ["Alice", "HiddenGuy"], "quote_who": "HiddenGuy"}],
    "awards": [{"id": "perola", "title": "Pérola", "subtitle": "", "nominees": [
        {"id": "n1", "title": "A", "who": "Alice", "date": "2026-01-01", "quote": "q1", "desc": "d1"},
        {"id": "n2", "title": "B", "who": "Bob", "date": "2026-01-02", "quote": "q2", "desc": "d2"},
    ]}],
}), encoding="utf-8")
server.RETRO_ME.write_text(json.dumps({
    "year": 2026,
    "aliases": {"Ali": "Alice"},
    "members": {"Alice": {"name": "Alice", "football": {"j": 5}, "chat": {"msgs": 10}, "arcade": {}, "quotes": []}},
}), encoding="utf-8")
server.PROFILES.write_text(json.dumps({"HiddenGuy": {"hide": True}}), encoding="utf-8")
og_retro = server.retro_page().decode()
assert "Retrospectiva BioFut 2026" in og_retro and "/#/retrospectiva" in og_retro
pv_anon = server.retro_public_view(None)
assert pv_anon["ready"] and not pv_anon["logged_in"] and pv_anon["voters_count"] == 0
assert pv_anon["football"]["top_goals"][1]["name"] == "Membro oculto"
assert pv_anon["perolas"][0]["who"] == "Membro oculto"
assert pv_anon["sagas"][0]["cast"] == ["Alice", "Membro oculto"]
assert server.retro_public_view("HiddenGuy")["perolas"][0]["who"] == "HiddenGuy"
me_a = server.retro_me_view("Ali")
assert me_a["found"] and me_a["me"]["name"] == "Alice" and me_a["me"]["football"]["j"] == 5
v1 = server.retro_vote_act("Alice", "perola", "n1")
assert v1["voters_count"] == 1 and v1["tallies"]["perola"]["counts"] == {"n1": 1, "n2": 0} and v1["tallies"]["perola"]["mine"] == "n1"
v2 = server.retro_vote_act("Alice", "perola", "n2")
assert v2["voters_count"] == 1 and v2["tallies"]["perola"]["counts"] == {"n1": 0, "n2": 1} and v2["tallies"]["perola"]["mine"] == "n2"
v3 = server.retro_vote_act("Alice", "perola", "")
assert v3["voters_count"] == 0 and v3["tallies"]["perola"]["total"] == 0 and v3["tallies"]["perola"]["mine"] is None
for bad_cat, bad_nom in (("nope", "n1"), ("perola", "nope")):
    try:
        server.retro_vote_act("Alice", bad_cat, bad_nom); raise AssertionError((bad_cat, bad_nom))
    except ValueError:
        pass
# HTTP checks against test server
_rhttpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
_rport = _rhttpd.server_address[1]
import threading as _thr
_thr.Thread(target=_rhttpd.serve_forever, daemon=True).start()
def _rreq(path, body=None, cookie=None, headers=None):
    h = dict(headers or {})
    if cookie: h["Cookie"] = f"biofut={cookie}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    rq = urllib.request.Request(f"http://127.0.0.1:{_rport}{path}", data, h)
    try:
        with urllib.request.urlopen(rq) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
pin0 = server.PIN; server.PIN = "123456"
_ck_alice = server.sign("Alice", "127.0.0.1")
_ck_tilde = server.sign("~Guest", "127.0.0.1")
assert _rreq("/2026")[0] == 200 and b"Retrospectiva BioFut 2026" in _rreq("/retrospectiva")[1]
assert _rreq("/api/retrospectiva")[0] == 200 and json.loads(_rreq("/api/retrospectiva")[1])["football"]["top_goals"][1]["name"] == "Membro oculto"
assert _rreq("/api/retrospectiva/me")[0] == 403
assert _rreq("/api/retrospectiva/me", cookie=_ck_tilde)[0] == 403
assert _rreq("/api/retrospectiva/me", cookie=_ck_alice)[0] == 200 and json.loads(_rreq("/api/retrospectiva/me", cookie=_ck_alice)[1])["me"]["name"] == "Alice"
assert _rreq("/api/retrospectiva/vote", {"cat": "perola", "nominee": "n1"})[0] == 403
assert _rreq("/api/retrospectiva/vote", {"cat": "perola", "nominee": "n1"}, headers={"X-BioFut-Pin": "123456"})[0] == 403
assert _rreq("/api/retrospectiva/vote", {"cat": "perola", "nominee": "n1"}, cookie=_ck_tilde)[0] == 403
assert _rreq("/api/retrospectiva/vote", {"cat": "perola", "nominee": "n1"}, cookie=_ck_alice)[0] == 200
assert json.loads(_rreq("/api/retrospectiva")[1])["voters_count"] == 1
assert _rreq("/retro.js")[0] == 200 and _rreq("/retro.css")[0] == 200 and _rreq("/og/retro-2026.jpg")[0] == 200
# BioGrid: OG page, anonymous play without PIN, member score/streak + idempotency, hide masking, static allowlist
grid0 = server.GRID
server.GRID = tmp / "grid.json"
og_grid = server.grid_page().decode()
assert "BioGrid" in og_grid and "/#/grid" in og_grid
assert _rreq("/grid")[0] == 200 and b"BioGrid" in _rreq("/grid")[1]
assert _rreq("/grid.js")[0] == 200 and _rreq("/grid.css")[0] == 200
gv0 = json.loads(_rreq("/api/grid")[1])
assert gv0["plays"] == 0 and gv0["today"] == [] and gv0["ranking"] == []
today_g = server.grid_today()
# Anonymous visitor can submit without PIN; updates plays/picks only, not member boards
st_anon, b_anon = _rreq("/api/grid", {"day": today_g, "score": 6, "rarity": 380, "picks": ["Alice", "", "Bob", "", "", "", "", "", ""]})
assert st_anon == 200, b_anon
gv1 = json.loads(b_anon)
assert gv1["plays"] == 1 and gv1["picks"]["0"]["Alice"] == 1 and gv1["today"] == [] and gv1["ranking"] == []
# Logged-in member score + duplicate idempotency + hide masking
_ck_hid = server.sign("HiddenGuy", "127.0.0.1")
st_m1, b_m1 = _rreq("/api/grid", {"day": today_g, "score": 9, "rarity": 140, "picks": ["Alice", "Bob", "HiddenGuy", "A", "B", "C", "D", "E", "F"]}, cookie=_ck_hid)
assert st_m1 == 200, b_m1
st_m2, _ = _rreq("/api/grid", {"day": today_g, "score": 5, "rarity": 500, "picks": ["", "", "", "", "", "", "", "", ""]}, cookie=_ck_hid)
assert st_m2 == 200
gv2 = json.loads(_rreq("/api/grid")[1])  # anonymous view masks HiddenGuy
assert gv2["plays"] == 2 and gv2["today"][0]["name"] == "Membro oculto" and gv2["today"][0]["score"] == 9
assert gv2["ranking"][0]["name"] == "Membro oculto" and gv2["ranking"][0]["perfect"] == 1 and gv2["ranking"][0]["streak"] == 1
assert gv2["picks"]["2"]["Membro oculto"] == 1
assert json.loads(_rreq("/api/grid", cookie=_ck_hid)[1])["today"][0]["name"] == "HiddenGuy"
server.GRID = grid0
_rhttpd.shutdown()
server.PIN = pin0
server.RETRO_PUB, server.RETRO_ME, server.RETRO_VOTES, server.PROFILES = r_pub0, r_me0, r_votes0, r_prof0
for k, v in real_sheet.items():
    setattr(S, k, v)
print("ok")
