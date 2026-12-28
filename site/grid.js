/* BioGrid (#/grid): daily 3x3 football trivia grid powered by live BioFut history.
 * Strictly client-side indexing & deterministic solvable board generation from window.G,
 * with optional live rarity and member leaderboards via GET/POST /api/grid.
 */
window.BioFutGrid = (() => {
  "use strict";

  const FAM_LABEL = { team: "TIME", era: "ERA", stat: "MARCA", mate: "DUPLA" };
  const TEAM_DISPLAY = {
    "PAVÕES": "Pavões",
    "BAGRES": "Bagres",
    "PAPAGAIOS": "Papagaios",
    "BABUÍNOS": "Babuínos",
    "AXOLOTES": "Axolotes",
  };

  const st = {
    mode: "daily", // "daily" | "free"
    day: "",
    seed: "",
    idx: null,
    gamesCount: 0,
    puzzle: null,
    cells: Array(9).fill(null), // { name, rarity, proof, live }
    guessesLeft: 9,
    misses: [], // { cell, name, reason }
    done: false,
    won: false,
    revealed: false,
    showRank: false,
    showRules: false,
    pickerCell: null, // 0..8
    pickerQ: "",
    pickerHi: 0,
    inspectCell: null, // 0..8 post-game answers drawer
    lastShake: -1,
    lastMsg: null, // { kind: "ok" | "err" | "rare", text }
    server: null, // response from /api/grid
    submittedDay: "",
    fetching: false,
    freeCount: 0,
  };

  const brToday = () => new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10);
  const brDate = iso => (iso && iso.length >= 10) ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : String(iso || "");
  const fold = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  const safeEsc = s => (typeof esc === "function" ? esc(s) : String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])));
  const safeSlug = n => (typeof slug === "function" ? slug(n) : fold(n).replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, ""));
  const lsGet = k => { try { return localStorage.getItem(k); } catch { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch {} };

  function fnv1a(str) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function shuffle(arr, rnd) {
    const out = arr.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }

  function titleCaseTeam(raw) {
    const up = String(raw || "").trim().toUpperCase();
    if (TEAM_DISPLAY[up]) return TEAM_DISPLAY[up];
    return up.toLowerCase().replace(/(^|\s)\S/g, m => m.toUpperCase());
  }

  function buildIndex(games) {
    const players = new Map();
    const teamCounts = new Map();
    const yearCounts = new Map();
    let copaCount = 0;

    const ensure = name => {
      let p = players.get(name);
      if (!p) {
        p = {
          name, j: 0, v: 0, e: 0, d: 0, g: 0, a: 0, og: 0, cap: 0, pts: 0, aprov: 0,
          hat: 0, hatDate: "", a3g: 0, a3gDate: "",
          teams: new Map(), // UPPER -> count
          years: new Map(), // YYYY -> count
          copa: false, copaNames: new Set(),
          mates: new Set(),
        };
        players.set(name, p);
      }
      return p;
    };

    for (const g of games || []) {
      const year = g.date && /^\d{4}/.test(g.date) ? g.date.slice(0, 4) : "";
      const season = String(g.season || "");
      const isCopa = /copa/i.test(season);
      for (const t of g.teams || []) {
        const tUp = String(t.name || "").trim().toUpperCase();
        const res = t.res || "";
        const roster = [];
        for (const row of t.players || []) {
          const nm = String(row[0] || "").trim();
          if (!nm || nm === "Sombra" || nm === "Sombras") continue;
          roster.push({ nm, g: +row[1] || 0, a: +row[2] || 0, og: +row[3] || 0, cap: +row[4] || 0 });
        }
        const namesOnTeam = roster.map(r => r.nm);
        for (const r of roster) {
          const p = ensure(r.nm);
          p.j += 1;
          if (res === "V") { p.v += 1; p.pts += 3; }
          else if (res === "E") { p.e += 1; p.pts += 1; }
          else if (res === "D") { p.d += 1; }
          p.g += r.g;
          p.a += r.a;
          p.og += r.og;
          p.cap += r.cap;
          if (r.g >= 3 && r.g > p.hat) { p.hat = r.g; p.hatDate = g.date || ""; }
          if (r.a >= 3 && r.a > p.a3g) { p.a3g = r.a; p.a3gDate = g.date || ""; }
          if (tUp) p.teams.set(tUp, (p.teams.get(tUp) || 0) + 1);
          if (year) p.years.set(year, (p.years.get(year) || 0) + 1);
          if (isCopa) { p.copa = true; p.copaNames.add(season); }
          for (const m of namesOnTeam) if (m !== r.nm) p.mates.add(m);
        }
      }
    }

    for (const p of players.values()) {
      p.aprov = p.j ? Math.round((100 * p.pts) / (3 * p.j)) : 0;
      for (const tUp of p.teams.keys()) teamCounts.set(tUp, (teamCounts.get(tUp) || 0) + 1);
      for (const yr of p.years.keys()) yearCounts.set(yr, (yearCounts.get(yr) || 0) + 1);
      if (p.copa) copaCount += 1;
    }

    const list = [...players.values()].sort((a, b) => a.name.localeCompare(b.name, "pt"));
    return { players, list, teamCounts, yearCounts, copaCount };
  }

  function buildCriteria(idx) {
    const all = idx.list;
    const out = [];
    const add = (id, fam, label, sub, test, proof, group = "") => {
      const set = new Set();
      for (const p of all) if (test(p)) set.add(p.name);
      if (set.size >= 15) out.push({ id, fam, label, sub, test, proof, group, set });
    };

    // Teams (>= 15 unique players)
    for (const [tUp, cnt] of [...idx.teamCounts.entries()].sort((a, b) => b[1] - a[1])) {
      if (cnt < 15) continue;
      const nice = titleCaseTeam(tUp);
      add(
        `team:${tUp}`, "team", nice, "Jogou pelo time",
        p => p.teams.has(tUp),
        p => `${p.teams.get(tUp)}J nos ${nice}`,
        "team"
      );
    }

    // Years (>= 20 unique players) + Copa
    for (const [yr, cnt] of [...idx.yearCounts.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
      if (cnt < 20) continue;
      add(
        `yr:${yr}`, "era", `Em ${yr}`, "Atuou no ano",
        p => p.years.has(yr),
        p => `${p.years.get(yr)}J em ${yr}`,
        "year"
      );
    }
    if (idx.copaCount >= 15) {
      add(
        "era:copa", "era", "Jogou Copa", "Pelo menos 1 edição",
        p => p.copa,
        p => `${p.copaNames.size} Copa${p.copaNames.size > 1 ? "s" : ""}`,
        "copa"
      );
    }

    // Career milestones (dynamically gated on >= 15 players)
    add("st:cap", "stat", "Foi Capitão", "Braçadeira 1+ vez", p => p.cap >= 1, p => `${p.cap}× capitão`, "cap");
    add("st:hat", "stat", "Hat-trick", "3+ gols num jogo", p => p.hat >= 3, p => `${p.hat}G num jogo`, "hat");
    add("st:og", "stat", "Gol contra", "Marcou contra 1+ vez", p => p.og >= 1, p => `${p.og} gol${p.og > 1 ? "s" : ""} contra`, "og");
    add("st:g10", "stat", "10+ gols", "Na carreira", p => p.g >= 10, p => `${p.g} gols`, "goals");
    add("st:g30", "stat", "30+ gols", "Na carreira", p => p.g >= 30, p => `${p.g} gols`, "goals");
    add("st:a10", "stat", "10+ assist.", "Na carreira", p => p.a >= 10, p => `${p.a} assist.`, "assists");
    add("st:a3g", "stat", "3A num jogo", "Numa única partida", p => p.a3g >= 3, p => `${p.a3g}A num jogo`, "assists_g");
    add("st:j30", "stat", "30+ jogos", "Veterano da planilha", p => p.j >= 30, p => `${p.j} jogos`, "games");
    add("st:v10", "stat", "10+ vitórias", "Na carreira", p => p.v >= 10, p => `${p.v} vitórias`, "wins");
    add("st:ap50", "stat", "50%+ aprov.", "Mínimo 10 jogos", p => p.j >= 10 && p.aprov >= 50, p => `${p.aprov}% (${p.j}J)`, "aprov");

    // Teammates: top 15 by career games (zero hardcoded names)
    const topMates = all.slice().sort((a, b) => b.j - a.j || a.name.localeCompare(b.name, "pt")).slice(0, 15);
    for (const tm of topMates) {
      const mName = tm.name;
      add(
        `mate:${mName}`, "mate", `Com ${mName}`, "Mesmo time 1+ vez",
        p => p.name !== mName && p.mates.has(mName),
        () => `Dupla de ${mName}`,
        "mate"
      );
    }
    return out;
  }

  function hasPerfectMatching(cellSets) {
    // Sort cells by smallest domain first for fast exact DFS matching
    const order = cellSets.map((s, i) => ({ i, arr: [...s] })).sort((a, b) => a.arr.length - b.arr.length);
    const used = new Set();
    function dfs(k) {
      if (k === order.length) return true;
      const dom = order[k].arr;
      for (let idx = 0; idx < dom.length; idx++) {
        const name = dom[idx];
        if (used.has(name)) continue;
        used.add(name);
        if (dfs(k + 1)) return true;
        used.delete(name);
      }
      return false;
    }
    return dfs(0);
  }

  function intersectSets(a, b) {
    const out = new Set();
    const [sm, lg] = a.size <= b.size ? [a, b] : [b, a];
    for (const x of sm) if (lg.has(x)) out.add(x);
    return out;
  }

  function compatiblePair(r, c) {
    if (r.id === c.id) return false;
    if (r.group === "goals" && c.group === "goals") return false;
    if (r.group === "games" && c.group === "wins") return false;
    if (r.group === "wins" && c.group === "games") return false;
    if (r.group === "goals" && c.group === "hat") return false;
    if (r.group === "hat" && c.group === "goals") return false;
    if (r.group === "assists" && c.group === "assists_g") return false;
    if (r.group === "assists_g" && c.group === "assists") return false;
    if (r.id.startsWith("mate:") && c.id.startsWith("mate:")) return false;
    return true;
  }

  function makePuzzle(idx, seedStr) {
    const pool = buildCriteria(idx);
    const totalPlayers = Math.max(1, idx.list.length);
    const maxCell = Math.floor(totalPlayers * 0.8);
    const rnd = mulberry32(fnv1a(seedStr));

    const tryBuild = (strict) => {
      for (let attempt = 0; attempt < 900; attempt++) {
        const picked = shuffle(pool, rnd);
        const rows = [];
        const cols = [];
        const famCount = { team: 0, era: 0, stat: 0, mate: 0 };
        const usedGroups = new Set();

        const canTake = (crit, axis) => {
          const capFam = strict ? 2 : 3;
          if (famCount[crit.fam] >= capFam) return false;
          if (strict && crit.group === "mate" && famCount.mate >= 1) return false;
          if (strict && crit.group && crit.group !== "team" && crit.group !== "year" && usedGroups.has(crit.group)) return false;
          if (axis === "row") {
            if (crit.fam === "team" && rows.some(x => x.fam === "team")) return strict ? false : rows.filter(x => x.fam === "team").length < 2;
          }
          return true;
        };

        for (const crit of picked) {
          if (rows.length < 3 && canTake(crit, "row")) {
            rows.push(crit); famCount[crit.fam]++; if (crit.group) usedGroups.add(crit.group);
          } else if (cols.length < 3 && canTake(crit, "col")) {
            if (rows.every(r => compatiblePair(r, crit))) {
              cols.push(crit); famCount[crit.fam]++; if (crit.group) usedGroups.add(crit.group);
            }
          }
          if (rows.length === 3 && cols.length === 3) break;
        }
        if (rows.length < 3 || cols.length < 3) continue;

        const cellSets = [];
        let ok = true;
        for (let r = 0; r < 3 && ok; r++) {
          for (let c = 0; c < 3 && ok; c++) {
            const inter = intersectSets(rows[r].set, cols[c].set);
            const minReq = strict ? 3 : 2;
            if (inter.size < minReq || inter.size > maxCell) { ok = false; break; }
            cellSets.push(inter);
          }
        }
        if (!ok) continue;
        // Prefer puzzles with distinct sets & guaranteed 9 unique players
        if (!hasPerfectMatching(cellSets)) continue;
        return { seed: seedStr, rows, cols, cellSets };
      }
      return null;
    };

    const res = tryBuild(true) || tryBuild(false);
    if (!res) {
      // Deterministic safe fallback from top teams & eras
      const fallback = pool.slice(0, 6);
      const rows = fallback.slice(0, 3);
      const cols = fallback.slice(3, 6);
      const cellSets = [];
      for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) cellSets.push(intersectSets(rows[r].set, cols[c].set));
      return { seed: seedStr, rows, cols, cellSets };
    }
    return res;
  }

  function cellRarity(cellIdx, playerName) {
    const validSet = st.puzzle.cellSets[cellIdx];
    let totalJ = 0;
    let pJ = 1;
    for (const nm of validSet) {
      const p = st.idx.players.get(nm);
      const w = p ? Math.max(1, p.j) : 1;
      totalJ += w;
      if (nm === playerName) pJ = w;
    }
    const share = totalJ ? pJ / totalJ : 0.1;
    // Scale prior share smoothly into classic 1%..65% rarity band
    const priorPct = Math.max(1, Math.min(65, Math.round(share * 140 + 1)));

    // Blend live empirical picks when daily server has >= 3 plays
    if (st.mode === "daily" && st.server && st.server.day === st.day && st.server.plays >= 3) {
      const bucket = (st.server.picks || {})[String(cellIdx)] || {};
      let sumPicks = 0;
      for (const k in bucket) sumPicks += Number(bucket[k] || 0);
      if (sumPicks >= 3) {
        const hits = Number(bucket[playerName] || 0) + 1;
        const empPct = Math.max(1, Math.min(99, Math.round((100 * hits) / (sumPicks + 1))));
        const alpha = Math.min(0.85, sumPicks / 18);
        return { pct: Math.max(1, Math.min(99, Math.round(alpha * empPct + (1 - alpha) * priorPct))), live: true };
      }
    }
    return { pct: priorPct, live: false };
  }

  function scoreStats() {
    let hits = 0;
    let rarity = 0;
    for (let i = 0; i < 9; i++) {
      if (st.cells[i]) {
        hits += 1;
        rarity += st.cells[i].rarity;
      } else if (st.done) {
        rarity += 100;
      }
    }
    return { hits, rarity };
  }

  function saveDailyLocal() {
    if (st.mode !== "daily") return;
    lsSet(`biofutGrid:${st.day}`, JSON.stringify({
      day: st.day,
      cells: st.cells,
      guessesLeft: st.guessesLeft,
      misses: st.misses,
      done: st.done,
      won: st.won,
      revealed: st.revealed,
      submitted: st.submittedDay === st.day,
    }));
  }

  function loadDailyLocal(day) {
    try {
      const raw = JSON.parse(lsGet(`biofutGrid:${day}`) || "null");
      if (!raw || raw.day !== day || !Array.isArray(raw.cells) || raw.cells.length !== 9) return false;
      st.cells = raw.cells;
      st.guessesLeft = typeof raw.guessesLeft === "number" ? raw.guessesLeft : 9;
      st.misses = Array.isArray(raw.misses) ? raw.misses : [];
      st.done = Boolean(raw.done);
      st.won = Boolean(raw.won);
      st.revealed = Boolean(raw.revealed);
      st.submittedDay = raw.submitted ? day : "";
      return true;
    } catch {
      return false;
    }
  }

  function ensureReady(forceFree) {
    const games = typeof G !== "undefined" && Array.isArray(G) ? G : [];
    if (!st.idx || st.gamesCount !== games.length) {
      st.idx = buildIndex(games);
      st.gamesCount = games.length;
    }
    const today = brToday();
    if (forceFree) {
      st.mode = "free";
      st.freeCount += 1;
      st.day = today;
      st.seed = `biogrid:free:${today}:${Date.now().toString(36)}:${st.freeCount}`;
      st.puzzle = makePuzzle(st.idx, st.seed);
      st.cells = Array(9).fill(null);
      st.guessesLeft = 9;
      st.misses = [];
      st.done = false;
      st.won = false;
      st.revealed = false;
      st.pickerCell = null;
      st.inspectCell = null;
      st.lastMsg = null;
      return;
    }
    if (!forceFree && st.puzzle && (st.mode === "free" || st.day === today)) return;
    st.mode = "daily";
    st.day = today;
    st.seed = `biogrid:${today}`;
    st.puzzle = makePuzzle(st.idx, st.seed);
    st.cells = Array(9).fill(null);
    st.guessesLeft = 9;
    st.misses = [];
    st.done = false;
    st.won = false;
    st.revealed = false;
    st.pickerCell = null;
    st.inspectCell = null;
    st.lastMsg = null;
    loadDailyLocal(today);
  }

  async function fetchServer() {
    if (st.fetching) return;
    st.fetching = true;
    try {
      const r = await fetch("/api/grid");
      if (r.ok) {
        st.server = await r.json();
        // Refresh rarity numbers on filled daily cells when live picks arrive (freeze once finished so KPI matches Ranking)
        if (!st.done && st.mode === "daily" && st.server?.day === st.day && st.puzzle) {
          for (let i = 0; i < 9; i++) {
            if (st.cells[i]) {
              const rr = cellRarity(i, st.cells[i].name);
              st.cells[i].rarity = rr.pct;
              st.cells[i].live = rr.live;
            }
          }
        }
        rerender();
      }
    } catch {
      // Offline or local static preview: keep playing smoothly
    } finally {
      st.fetching = false;
    }
  }

  async function submitDaily() {
    if (st.mode !== "daily" || !st.done || st.submittedDay === st.day) return;
    const { hits, rarity } = scoreStats();
    const picks = st.cells.map(c => (c ? c.name : ""));
    st.submittedDay = st.day;
    saveDailyLocal();
    try {
      const r = await fetch("/api/grid", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ day: st.day, score: hits, rarity, picks }),
      });
      if (r.ok) {
        st.server = await r.json();
        rerender();
      }
    } catch {
      // Non-fatal: local result stays saved
    }
  }

  function avatarHtml(name) {
    const sl = safeSlug(name);
    const hasUpload = typeof ST !== "undefined" && ST?.photos && ST.photos.includes && ST.photos.includes(sl);
    const hasAv = typeof AV !== "undefined" && AV && typeof AV.has === "function" && AV.has(sl);
    const src = hasUpload ? `/data/photos/${sl}.jpg` : (typeof ME !== "undefined" && ME && hasAv) ? `/api/avatar/${sl}.jpg` : "";
    const init = String(name || "?").trim().split(/\s+/).slice(0, 2).map(w => w[0] || "").join("").toUpperCase();
    if (src) {
      return `<span class="bg-av"><img src="${safeEsc(src)}" alt="" onerror="this.remove()">${safeEsc(init)}</span>`;
    }
    return `<span class="bg-av">${safeEsc(init)}</span>`;
  }

  function shareText() {
    const { hits, rarity } = scoreStats();
    const rows = [];
    for (let r = 0; r < 3; r++) {
      let line = "";
      for (let c = 0; c < 3; c++) {
        const cell = st.cells[r * 3 + c];
        if (!cell) line += "⬛";
        else if (cell.rarity < 10) line += "🟨";
        else line += "🟩";
      }
      rows.push(line);
    }
    const label = st.mode === "daily" ? `#${st.day}` : "(Treino Livre)";
    return `BioGrid ${label} — ${hits}/9 · Raridade ${rarity} (menor = mais raro)\n${rows.join("\n")}\nhttps://biofut.h-brain.org/grid`;
  }

  function usedNames() {
    return new Set(st.cells.filter(Boolean).map(c => c.name));
  }

  function pickPlayer(name) {
    const idx = st.pickerCell;
    if (idx === null || st.done || st.cells[idx]) return;
    if (usedNames().has(name)) {
      if (typeof toast === "function") toast(`${name} já está no grid`, true);
      return;
    }
    const rIdx = Math.floor(idx / 3);
    const cIdx = idx % 3;
    const rowCrit = st.puzzle.rows[rIdx];
    const colCrit = st.puzzle.cols[cIdx];
    const p = st.idx.players.get(name);
    if (!p) return;

    const okR = rowCrit.test(p);
    const okC = colCrit.test(p);
    st.guessesLeft = Math.max(0, st.guessesLeft - 1);
    st.pickerCell = null;
    st.pickerQ = "";

    if (okR && okC) {
      const rar = cellRarity(idx, name);
      const proof = `${rowCrit.proof(p)} · ${colCrit.proof(p)}`;
      st.cells[idx] = { name, rarity: rar.pct, live: rar.live, proof };
      const hitsNow = st.cells.filter(Boolean).length;
      if (hitsNow === 9) {
        st.done = true;
        st.won = true;
        st.lastMsg = { kind: "rare", text: `✦ Gênio da Planilha! 9/9 completo.` };
        if (typeof toast === "function") toast("✦ Gênio da Planilha! 9/9 no BioGrid");
      } else if (rar.pct < 10) {
        st.lastMsg = { kind: "rare", text: `✦ Achado de Planilha! ${name} (${rar.pct}%).` };
        if (typeof toast === "function") toast(`✦ Achado de Planilha! ${rar.pct}%`);
      } else {
        st.lastMsg = { kind: "ok", text: `Boa! ${name} fechou a casa (${rar.pct}%).` };
      }
      if (typeof BF !== "undefined" && BF?.ev) BF.ev("grid_hit", `${hitsNow}/9 ${rar.pct}%`);
    } else {
      let reason;
      if (!okR && !okC) reason = `${name} não fecha nenhum dos dois critérios dessa casa.`;
      else if (okR && !okC) reason = `${name} fecha "${rowCrit.label}", mas não fecha "${colCrit.label}".`;
      else reason = `${name} fecha "${colCrit.label}", mas não fecha "${rowCrit.label}".`;
      st.misses.push({ cell: idx, name, reason });
      st.lastShake = idx;
      st.lastMsg = { kind: "err", text: reason };
      setTimeout(() => { st.lastShake = -1; }, 450);
      if (typeof BF !== "undefined" && BF?.ev) BF.ev("grid_miss", st.mode);
    }

    if (st.guessesLeft === 0 && !st.won) {
      st.done = true;
      st.lastMsg = { kind: "err", text: "Fim das 9 tentativas. Veja o seu placar e as respostas abaixo." };
    }
    saveDailyLocal();
    if (st.done) submitDaily();
    rerender();
  }

  function finishEarly() {
    if (st.done) return;
    st.done = true;
    st.revealed = true;
    st.lastMsg = { kind: "ok", text: "Rodada encerrada. Toque em qualquer casa para ver todas as respostas." };
    saveDailyLocal();
    submitDaily();
    rerender();
  }

  function copyShare() {
    const text = shareText();
    const ok = () => { if (typeof toast === "function") toast("Resultado copiado! Só colar no grupo."); };
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(ok, () => fallbackCopy(text, ok));
    } else {
      fallbackCopy(text, ok);
    }
  }

  function fallbackCopy(text, ok) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); ok(); } catch {}
    ta.remove();
  }

  function renderCritHead(crit, extraCls) {
    return `<div class="bg-crit ${extraCls || ""}" data-fam="${crit.fam}">
      <span class="bg-fam">${FAM_LABEL[crit.fam] || ""}</span>
      <strong class="bg-ct">${safeEsc(crit.label)}</strong>
      <small class="bg-cs">${safeEsc(crit.sub)}</small>
    </div>`;
  }

  function renderCell(i) {
    const r = Math.floor(i / 3);
    const c = i % 3;
    const cell = st.cells[i];
    const shaking = st.lastShake === i ? " shake" : "";
    const count = st.puzzle.cellSets[i].size;
    if (cell) {
      const rare = cell.rarity < 10 ? " rare" : "";
      const inspectAttr = st.done ? `data-inspect="${i}"` : "";
      return `<button type="button" class="bg-cell filled${rare}${shaking}" ${inspectAttr} aria-label="${safeEsc(cell.name)} (${cell.rarity}%)">
        <span class="bg-rar">${cell.rarity}%</span>
        ${avatarHtml(cell.name)}
        <span class="bg-cn">${safeEsc(cell.name)}</span>
        <span class="bg-cp">${safeEsc(cell.proof)}</span>
      </button>`;
    }
    if (st.done) {
      return `<button type="button" class="bg-cell open-done${shaking}" data-inspect="${i}" aria-label="Ver respostas de ${safeEsc(st.puzzle.rows[r].label)} × ${safeEsc(st.puzzle.cols[c].label)}">
        <span class="bg-miss-x">${st.revealed ? "VER" : "—"}</span>
        <span class="bg-cp">${count} válid${count === 1 ? "o" : "os"}</span>
      </button>`;
    }
    return `<button type="button" class="bg-cell empty${shaking}" data-cell="${i}" aria-label="Escolher jogador para ${safeEsc(st.puzzle.rows[r].label)} × ${safeEsc(st.puzzle.cols[c].label)}">
      <span class="bg-plus">+</span>
      <span class="bg-hint">${count} opç${count === 1 ? "ão" : "ões"}</span>
    </button>`;
  }

  function filteredCandidates() {
    const q = fold(st.pickerQ);
    const used = usedNames();
    const list = st.idx.list.filter(p => !q || fold(p.name).includes(q));
    list.sort((a, b) => {
      const ua = used.has(a.name) ? 1 : 0;
      const ub = used.has(b.name) ? 1 : 0;
      if (ua !== ub) return ua - ub;
      return b.j - a.j || a.name.localeCompare(b.name, "pt");
    });
    return list.slice(0, 60);
  }

  function renderPicker() {
    if (st.pickerCell === null) return "";
    const r = Math.floor(st.pickerCell / 3);
    const c = st.pickerCell % 3;
    const rc = st.puzzle.rows[r];
    const cc = st.puzzle.cols[c];
    const used = usedNames();
    const items = filteredCandidates();
    if (st.pickerHi >= items.length) st.pickerHi = 0;
    return `<div class="bg-modal-bg" id="bgPickerBg">
      <div class="bg-modal" role="dialog" aria-modal="true" aria-label="Escolher jogador">
        <div class="bg-mh">
          <div>
            <div class="bg-mk">Escolha um jogador da história</div>
            <div class="bg-mt">${safeEsc(rc.label)} <span>×</span> ${safeEsc(cc.label)}</div>
          </div>
          <button type="button" class="bg-x" id="bgPickerClose" aria-label="Fechar">×</button>
        </div>
        <input id="bgSearch" class="bg-search" type="search" placeholder="Digite o nome do jogador…" value="${safeEsc(st.pickerQ)}" autocomplete="off" spellcheck="false">
        <div class="bg-plist" id="bgPlist">
          ${items.length ? items.map((p, i) => {
            const u = used.has(p.name);
            const hi = i === st.pickerHi ? " hi" : "";
            return `<button type="button" class="bg-pitem${hi}${u ? " used" : ""}" data-pick="${safeEsc(p.name)}" ${u ? "disabled" : ""}>
              ${avatarHtml(p.name)}
              <span class="bg-pinf"><b>${safeEsc(p.name)}</b><small>${p.j}J · ${p.g}G · ${p.a}A</small></span>
              <span class="bg-ptag">${u ? "Usado" : "Escolher"}</span>
            </button>`;
          }).join("") : `<div class="bg-empty-list">Nenhum jogador encontrado com "${safeEsc(st.pickerQ)}".</div>`}
        </div>
      </div>
    </div>`;
  }

  function renderInspect() {
    if (st.inspectCell === null) return "";
    const i = st.inspectCell;
    const rc = st.puzzle.rows[Math.floor(i / 3)];
    const cc = st.puzzle.cols[i % 3];
    const names = [...st.puzzle.cellSets[i]];
    const rows = names.map(nm => {
      const p = st.idx.players.get(nm);
      const rar = cellRarity(i, nm);
      return { nm, p, pct: rar.pct, live: rar.live, proof: `${rc.proof(p)} · ${cc.proof(p)}` };
    }).sort((a, b) => a.pct - b.pct || a.p.j - b.p.j);
    return `<div class="bg-modal-bg" id="bgInspBg">
      <div class="bg-modal" role="dialog" aria-modal="true" aria-label="Respostas possíveis">
        <div class="bg-mh">
          <div>
            <div class="bg-mk">${rows.length} respostas válidas (mais raras primeiro)</div>
            <div class="bg-mt">${safeEsc(rc.label)} <span>×</span> ${safeEsc(cc.label)}</div>
          </div>
          <button type="button" class="bg-x" id="bgInspClose" aria-label="Fechar">×</button>
        </div>
        <div class="bg-plist">
          ${rows.map(r => `<div class="bg-pitem ans">
            ${avatarHtml(r.nm)}
            <span class="bg-pinf"><b>${safeEsc(r.nm)}</b><small>${safeEsc(r.proof)}</small></span>
            <span class="bg-rar-sm${r.pct < 10 ? " rare" : ""}">${r.pct}%</span>
          </div>`).join("")}
        </div>
      </div>
    </div>`;
  }

  function renderRanking() {
    if (!st.showRank) return "";
    const srv = st.server;
    const today = srv?.today || [];
    const all = srv?.ranking || [];
    const isAnon = !(typeof ME !== "undefined" && ME);
    return `<section class="bg-panel bg-rank">
      <div class="bg-ph">
        <h3>Ranking do BioGrid</h3>
        <span class="bg-psub">${srv ? `${srv.plays || 0} jogada${srv.plays === 1 ? "" : "s"} hoje` : "Conectando…"}</span>
      </div>
      ${isAnon ? `<p class="bg-note">Você pode jogar como visitante. <a class="link" href="/entrar?next=%2F%23%2Fgrid">Entre com seu WhatsApp</a> para registrar sua sequência no ranking.</p>` : ""}
      <div class="bg-rcols">
        <div>
          <h4>Hoje (${brDate(st.day)})</h4>
          ${today.length ? `<ol class="bg-rlist">${today.map(r => `<li class="${r.me ? "me" : ""}"><b>${safeEsc(r.name)}</b><span>${r.score}/9 · ${r.rarity}</span></li>`).join("")}</ol>` : `<p class="bg-dim">Ninguém fechou o grid de hoje ainda. Seja o primeiro.</p>`}
        </div>
        <div>
          <h4>Geral (Membros)</h4>
          ${all.length ? `<ol class="bg-rlist">${all.map(r => `<li class="${r.me ? "me" : ""}"><b>${safeEsc(r.name)}</b><span>${r.perfect}× 9/9 · ${r.played}J · ${r.streak}🔥</span></li>`).join("")}</ol>` : `<p class="bg-dim">O ranking geral abre assim que o primeiro membro terminar uma rodada.</p>`}
        </div>
      </div>
    </section>`;
  }

  function renderRules() {
    if (!st.showRules) return "";
    return `<section class="bg-panel bg-rules">
      <div class="bg-ph"><h3>Como jogar</h3><button type="button" class="bg-btn sm" id="bgRulesClose">Fechar</button></div>
      <ul>
        <li>Preencha as 9 casas com jogadores reais da planilha do BioFut (2019 até hoje).</li>
        <li>Cada jogador deve fechar ao mesmo tempo o critério da <b>linha</b> e o da <b>coluna</b>, e não pode repetir.</li>
        <li>Você tem <b>9 tentativas</b> ao todo (erro também gasta 1). Todas as grades têm solução garantida com 9 jogadores distintos.</li>
        <li>A <b>Raridade</b> (0 a 900, menor é melhor) soma a porcentagem de cada escolha. Casa vazia no fim conta 100. Escolhas abaixo de 10% viram <b>Achado de Planilha</b>.</li>
      </ul>
    </section>`;
  }

  function renderFinishCard() {
    if (!st.done) return "";
    const { hits, rarity } = scoreStats();
    const emojiRows = [];
    for (let r = 0; r < 3; r++) {
      let row = "";
      for (let c = 0; c < 3; c++) {
        const cell = st.cells[r * 3 + c];
        row += !cell ? "⬛" : cell.rarity < 10 ? "🟨" : "🟩";
      }
      emojiRows.push(row);
    }
    return `<section class="bg-panel bg-finish">
      <div class="bg-fin-grid">
        <div>
          <div class="bg-mk">${st.won ? "✦ Gabaritou o BioGrid" : "Rodada encerrada"}</div>
          <h3>${hits}/9 · Raridade ${rarity}</h3>
          <div class="bg-ksub-fin">Raridade: quanto menor, mais raro</div>
          <p class="bg-dim">Toque em qualquer casa do grid acima para ver todas as respostas possíveis, ordenadas das mais raras às mais comuns.</p>
          <div class="bg-fin-btns">
            <button type="button" class="bg-btn pri" id="bgCopy">Copiar pro WhatsApp</button>
            <button type="button" class="bg-btn" id="bgNewFree">Jogar Treino Livre</button>
            ${st.mode === "free" ? `<button type="button" class="bg-btn" id="bgBackDaily">Voltar ao Diário</button>` : ""}
          </div>
        </div>
        <pre class="bg-emoji" aria-label="Resumo em emojis">${emojiRows.join("\n")}</pre>
      </div>
    </section>`;
  }

  function renderBody() {
    ensureReady(false);
    const { hits, rarity } = scoreStats();
    const streak = st.server?.me?.stats?.streak ?? 0;
    return `
      <header class="bg-head">
        <div>
          <div class="bg-kicker">DESAFIO DIÁRIO · BIOFUT DESDE 2019</div>
          <h1 class="bg-title"><span>BIO<b>GRID</b></span> <span class="bg-day">${st.mode === "daily" ? `#${st.day}` : "TREINO LIVRE"}</span></h1>
        </div>
        <div class="bg-tools">
          <div class="bg-seg" role="tablist" aria-label="Modo do jogo">
            <button type="button" class="${st.mode === "daily" ? "on" : ""}" id="bgModeDaily">Diário</button>
            <button type="button" class="${st.mode === "free" ? "on" : ""}" id="bgModeFree">Treino Livre</button>
          </div>
          <button type="button" class="bg-btn sm${st.showRank ? " on" : ""}" id="bgRankBtn">Ranking</button>
          <button type="button" class="bg-btn sm${st.showRules ? " on" : ""}" id="bgRulesBtn" aria-label="Como jogar">?</button>
        </div>
      </header>

      <div class="bg-kpis">
        <div class="bg-kpi"><b>${hits}/9</b><span>Acertos</span></div>
        <div class="bg-kpi"><b>${st.guessesLeft}</b><span>Tentativas</span></div>
        <div class="bg-kpi"><b>${rarity}</b><span>Raridade</span><small class="bg-ksub">menor = melhor</small></div>
        <div class="bg-kpi"><b>${streak}</b><span>Sequência</span></div>
      </div>

      ${st.lastMsg ? `<div class="bg-msg ${st.lastMsg.kind}" role="status">${safeEsc(st.lastMsg.text)}</div>` : ""}
      ${renderRules()}

      <div class="bg-board" role="grid" aria-label="Tabuleiro BioGrid 3 por 3">
        <div class="bg-corner">
          <img src="/logo.png" alt="">
          <span>${st.idx.list.length} atletas</span>
        </div>
        ${st.puzzle.cols.map(c => renderCritHead(c, "col")).join("")}
        ${[0, 1, 2].map(r => `
          ${renderCritHead(st.puzzle.rows[r], "row")}
          ${renderCell(r * 3)}
          ${renderCell(r * 3 + 1)}
          ${renderCell(r * 3 + 2)}
        `).join("")}
      </div>

      <div class="bg-under">
        ${!st.done
          ? `<button type="button" class="bg-btn sm ghost" id="bgFinishBtn">Encerrar e ver respostas</button>`
          : `<span class="bg-dim">Toque em qualquer casa para abrir as respostas.</span>`}
        ${st.mode === "free" ? `<button type="button" class="bg-btn sm" id="bgShuffleFree">Sortear novo grid ↻</button>` : ""}
      </div>

      ${renderFinishCard()}
      ${renderRanking()}
      ${st.misses.length ? `<section class="bg-panel bg-misses">
        <h4>Erros desta rodada (${st.misses.length})</h4>
        <ul>${st.misses.map(m => `<li><b>${safeEsc(m.name)}</b>: ${safeEsc(m.reason)}</li>`).join("")}</ul>
      </section>` : ""}

      <footer class="bg-colophon">✦ Presente do Gemini · Dez 2026 — 100% gerado dos jogos reais do BioFut desde 2019.</footer>
      ${renderPicker()}
      ${renderInspect()}
    `;
  }

  function page() {
    return `<div class="bg26" id="bgRoot">${renderBody()}</div>`;
  }

  function rerender() {
    const root = document.getElementById("bgRoot");
    if (!root) return;
    const activeId = document.activeElement?.id;
    const selStart = activeId === "bgSearch" ? document.activeElement.selectionStart : null;
    root.innerHTML = renderBody();
    bind();
    if (activeId === "bgSearch") {
      const inp = document.getElementById("bgSearch");
      if (inp) {
        inp.focus();
        if (selStart !== null) inp.setSelectionRange(selStart, selStart);
      }
    }
  }

  function bindPickerList() {
    const plist = document.getElementById("bgPlist");
    if (!plist) return;
    const used = usedNames();
    const items = filteredCandidates();
    if (st.pickerHi >= items.length) st.pickerHi = 0;
    plist.innerHTML = items.length ? items.map((p, i) => {
      const u = used.has(p.name);
      const hi = i === st.pickerHi ? " hi" : "";
      return `<button type="button" class="bg-pitem${hi}${u ? " used" : ""}" data-pick="${safeEsc(p.name)}" ${u ? "disabled" : ""}>
        ${avatarHtml(p.name)}
        <span class="bg-pinf"><b>${safeEsc(p.name)}</b><small>${p.j}J · ${p.g}G · ${p.a}A</small></span>
        <span class="bg-ptag">${u ? "Usado" : "Escolher"}</span>
      </button>`;
    }).join("") : `<div class="bg-empty-list">Nenhum jogador encontrado com "${safeEsc(st.pickerQ)}".</div>`;
    plist.querySelectorAll("[data-pick]").forEach(b => b.onclick = () => pickPlayer(b.dataset.pick));
  }

  function bind() {
    const root = document.getElementById("bgRoot");
    if (!root) return;
    if (!st.server && !st.fetching) fetchServer();

    const on = (id, fn) => { const el = document.getElementById(id); if (el) el.onclick = fn; };
    on("bgModeDaily", () => { if (st.mode !== "daily") { st.mode = "daily"; ensureReady(false); rerender(); } });
    on("bgModeFree", () => { ensureReady(true); rerender(); });
    on("bgShuffleFree", () => { ensureReady(true); rerender(); });
    on("bgNewFree", () => { ensureReady(true); rerender(); });
    on("bgBackDaily", () => { st.mode = "daily"; ensureReady(false); rerender(); });
    on("bgRankBtn", () => { st.showRank = !st.showRank; if (st.showRank) fetchServer(); rerender(); });
    on("bgRulesBtn", () => { st.showRules = !st.showRules; rerender(); });
    on("bgRulesClose", () => { st.showRules = false; rerender(); });
    on("bgFinishBtn", () => finishEarly());
    on("bgCopy", () => copyShare());

    root.querySelectorAll("[data-cell]").forEach(b => {
      b.onclick = () => {
        st.pickerCell = +b.dataset.cell;
        st.pickerQ = "";
        st.pickerHi = 0;
        rerender();
        setTimeout(() => document.getElementById("bgSearch")?.focus(), 20);
      };
    });
    root.querySelectorAll("[data-inspect]").forEach(b => {
      b.onclick = () => { st.inspectCell = +b.dataset.inspect; rerender(); };
    });

    on("bgPickerClose", () => { st.pickerCell = null; rerender(); });
    on("bgInspClose", () => { st.inspectCell = null; rerender(); });
    const pbg = document.getElementById("bgPickerBg");
    if (pbg) pbg.onclick = e => { if (e.target === pbg) { st.pickerCell = null; rerender(); } };
    const ibg = document.getElementById("bgInspBg");
    if (ibg) ibg.onclick = e => { if (e.target === ibg) { st.inspectCell = null; rerender(); } };

    const inp = document.getElementById("bgSearch");
    if (inp) {
      inp.oninput = () => { st.pickerQ = inp.value; st.pickerHi = 0; bindPickerList(); };
      inp.onkeydown = e => {
        const items = filteredCandidates().filter(p => !usedNames().has(p.name));
        if (e.key === "Escape") { st.pickerCell = null; rerender(); }
        else if (e.key === "ArrowDown") { e.preventDefault(); st.pickerHi = Math.min(Math.max(0, items.length - 1), st.pickerHi + 1); bindPickerList(); }
        else if (e.key === "ArrowUp") { e.preventDefault(); st.pickerHi = Math.max(0, st.pickerHi - 1); bindPickerList(); }
        else if (e.key === "Enter" && items.length) {
          e.preventDefault();
          const allItems = filteredCandidates();
          const pick = allItems[st.pickerHi];
          if (pick && !usedNames().has(pick.name)) pickPlayer(pick.name);
          else if (items[0]) pickPlayer(items[0].name);
        }
      };
    }
    bindPickerList();
  }

  return {
    page, bind,
    _test: { buildIndex, buildCriteria, makePuzzle, hasPerfectMatching },
  };
})();
