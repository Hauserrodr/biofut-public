// Retrospectiva BioFut 2026 — Story Deck (public), Seu BioFut 2026 (member), Prêmios 2026 (live voting)
(() => {
  "use strict";

  const e = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const nfmt = n => Number(n || 0).toLocaleString("pt-BR");
  const brDate = d => {
    if (!d) return "";
    const s = String(d).slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
    const [, m, day] = s.split("-");
    return `${day}/${m}` + (String(d).length > 10 ? " · " + String(d).slice(11, 16) : "");
  };
  const toastFn = (msg, bad) => (window.toast ? window.toast(msg, bad) : alert(msg));
  const pinHeader = () => { try { return localStorage.getItem("biofutPin") || ""; } catch { return ""; } };

  const st = {
    pub: null,
    meData: null,
    meLoading: false,
    tab: "historia",
    slide: 0,
    playing: false,
    timer: null,
    quarter: "Todas",
  };

  function readTabFromHash() {
    const q = location.hash.split("?")[1] || "";
    const p = new URLSearchParams(q).get("tab");
    if (p === "eu" || p === "premios" || p === "historia") st.tab = p;
    else st.tab = "historia";
  }

  function setTab(tab) {
    st.tab = tab;
    stopTimer();
    const base = "#/retrospectiva";
    const url = tab === "historia" ? base : `${base}?tab=${tab}`;
    if (location.hash !== url) history.replaceState(null, "", url);
    draw();
  }

  function stopTimer() {
    st.playing = false;
    if (st.timer) { clearInterval(st.timer); st.timer = null; }
  }

  function toggleTimer(total) {
    if (st.playing) return stopTimer(), drawStageOnly();
    st.playing = true;
    st.timer = setInterval(() => {
      if (st.tab !== "historia" || document.hidden) return stopTimer();
      st.slide = (st.slide + 1) % total;
      drawStageOnly();
    }, 9000);
    drawStageOnly();
  }

  async function copyText(text, okMsg = "Copiado para a área de transferência") {
    try {
      await navigator.clipboard.writeText(text);
      toastFn(okMsg);
    } catch {
      toastFn("Não consegui copiar automaticamente", true);
    }
  }

  // ---------- 11 Story Slides (PUBLIC) ----------
  function buildSlides(d) {
    const f = d.football || {}, c = d.chat || {}, a = d.arcade || {}, sc = d.supercopa_2026 || {};
    const perolas = d.perolas || [];
    const hi = perolas.filter(p => p.highlight);
    const pFirst = hi.filter(p => p.quarter === "Q1" || p.quarter === "Q2").slice(0, 4);
    const pSecond = hi.filter(p => p.quarter === "Q3" || p.quarter === "Q4").slice(0, 4);
    const seasons = f.seasons || [];
    const maxM = Math.max(1, ...(c.monthly || []).map(x => x.n));
    const peakM = (c.monthly || []).slice().sort((x, y) => y.n - x.n)[0] || {m: "Abr", n: 0};
    const topPhrases = (c.catchphrases || []).slice(0, 10);
    const ouPoll = (d.polls_ou || []).find(p => p.question.includes("Mapelli")) || (d.polls_ou || [])[0];
    const flake = c.flake_2026 || {games: 0, cancelled: 0, rate: 0};

    return [
      {
        plate: "dark", light: false, label: "Capa",
        html: `
          <div>
            <span class="r26-stamp">Edição Anual · ${e(d.year)}</span>
            <h2 class="r26-sh" style="margin-top:20px">Retrospectiva<br><b>BioFut 2026</b></h2>
            <p class="r26-slead">Um ano inteiro de quinta-feira, garoa hipotética, súmula manuscrita e <b>${nfmt(c.total_msgs)}</b> mensagens registradas até ${brDate(d.cutoff)}.</p>
          </div>
          <div class="r26-mega-grid">
            <div class="r26-mega"><b>${nfmt(f.games)}</b><span>Jogos oficiais</span></div>
            <div class="r26-mega"><b>${nfmt(f.goals)}</b><span>Gols na rede</span></div>
            <div class="r26-mega"><b>${nfmt(c.total_msgs)}</b><span>Mensagens no ano</span></div>
            <div class="r26-mega"><b>${Math.round((flake.rate || 0) * 100)}%</b><span>Jogos cancelados</span></div>
          </div>`
      },
      {
        plate: "pitch", light: false, label: "O ano no chat",
        html: `
          <div>
            <div class="r26-sk">Ritmo do grupo · Jan a Dez</div>
            <h2 class="r26-sh"><b>${e(peakM.m)}</b> foi o pico</h2>
            <p class="r26-slead">${nfmt(peakM.n)} mensagens só em ${e(peakM.m)}. O dia mais movimentado foi <b>${brDate(c.peak_days?.[0]?.date)}</b> com ${nfmt(c.peak_days?.[0]?.n)} mensagens.</p>
          </div>
          <div>
            <div class="r26-chart" role="img" aria-label="Mensagens por mês em 2026">
              ${(c.monthly || []).map(x => `<div class="r26-barcol${x.m === peakM.m ? " peak" : ""}">
                <em>${nfmt(x.n)}</em>
                <div class="b" style="height:${Math.max(5, Math.round(100 * x.n / maxM))}%"></div>
                <small>${e(x.m)}</small></div>`).join("")}
            </div>
            <div class="r26-chips">
              ${(c.peak_days || []).slice(0, 3).map(pd => `<span class="r26-chip">${brDate(pd.date)}<b>${nfmt(pd.n)} msgs</b></span>`).join("")}
            </div>
          </div>`
      },
      {
        plate: "gold", light: false, label: "Campeões",
        html: `
          <div>
            <div class="r26-sk">Taças e temporadas 2026</div>
            <h2 class="r26-sh">Os donos do <b>ano</b></h2>
            <p class="r26-slead">Duas ligas fechadas e uma SuperCopa com quatro elencos na Quadra 6.</p>
          </div>
          <div class="r26-qgrid">
            ${seasons.map(s => `<div class="r26-qcard">
              <div class="qmeta">Temporada ${e(s.season)} · ${s.games} jogos</div>
              <blockquote style="font-size:26px;font-family:var(--r-cond);text-transform:uppercase">${e(s.champion.name)}</blockquote>
              <p>${s.champion.pts} pts (${s.champion.aprov}%) · Artilheiro: <b>${e(s.top_scorer.name)}</b> (${s.top_scorer.g}G) · Garçom: <b>${e(s.top_assist.name)}</b> (${s.top_assist.a}A)</p>
            </div>`).join("")}
            <div class="r26-qcard">
              <div class="qmeta">SuperCopa 2026 · ${brDate(sc.date)}</div>
              <blockquote style="font-size:26px;font-family:var(--r-cond);text-transform:uppercase">1º Axolotes</blockquote>
              <p>${(sc.podium || []).map(p => `${p.pos}º ${e(p.team)}`).join(" · ")}</p>
            </div>
          </div>`
      },
      {
        plate: "dark", light: false, label: "Artilharia",
        html: `
          <div>
            <div class="r26-sk">Quadra 2026 · ${f.unique_players} jogadores</div>
            <h2 class="r26-sh">Média de <b>${String(f.avg_goals).replace(".", ",")}</b> gols</h2>
            <p class="r26-slead">Maior placar: ${e(f.highest_scoring?.label || "-")} (${brDate(f.highest_scoring?.date)}). Maior goleada: ${e(f.biggest_win?.label || "-")}.</p>
          </div>
          <div class="r26-split">
            <div class="r26-list" style="margin-top:0">
              <div class="r26-sk" style="margin-bottom:4px">Top 5 Gols no Ano</div>
              ${(f.top_goals || []).slice(0, 5).map((p, i) => `<div class="r26-row"><span class="pos">${i + 1}</span><span class="nm">${e(p.name)}<small>${p.j} jogos · ${p.a} assist.</small></span><span class="val">${p.v}G</span></div>`).join("")}
            </div>
            <div class="r26-list" style="margin-top:0">
              <div class="r26-sk" style="margin-bottom:4px">Top 5 Assistências</div>
              ${(f.top_assists || []).slice(0, 5).map((p, i) => `<div class="r26-row"><span class="pos">${i + 1}</span><span class="nm">${e(p.name)}<small>${p.j} jogos · ${p.g} gols</small></span><span class="val">${p.v}A</span></div>`).join("")}
            </div>
          </div>`
      },
      {
        plate: "crimson", light: false, label: "Bordões",
        html: `
          <div>
            <div class="r26-sk">Jurisprudência empírica</div>
            <h2 class="r26-sh">Quem mais <b>falou</b></h2>
            <p class="r26-slead">${nfmt(c.human_msgs)} mensagens humanas de ${c.active_senders} pessoas, além de ${nfmt(c.esquizobot_msgs)} falas do ESQUIZOBOT e ${nfmt(c.meta_ai_msgs)} da Meta AI.</p>
          </div>
          <div class="r26-split">
            <div class="r26-list" style="margin-top:0">
              ${(c.top_chatters || []).slice(0, 5).map((p, i) => `<div class="r26-row"><span class="pos">${i + 1}</span><span class="nm">${e(p.name)}</span><span class="val">${nfmt(p.n)}</span></div>`).join("")}
            </div>
            <div>
              <div class="r26-sk">Termos mais repetidos (fora de listas)</div>
              <div class="r26-chips">
                ${topPhrases.map(t => `<span class="r26-chip">${e(t.term)}<b>${nfmt(t.n)}</b></span>`).join("")}
              </div>
            </div>
          </div>`
      },
      {
        plate: "cream", light: true, label: "A opção Ou",
        html: `
          <div>
            <div class="r26-sk">Democracia no WhatsApp</div>
            <h2 class="r26-sh">A campeã invicta: <b>“Ou”</b></h2>
            <p class="r26-slead">Em 2026 o grupo ignorou dilemas reais, finais de campeonato e até a contagem de dedos em uma foto para eleger a conjunção alternativa.</p>
          </div>
          ${ouPoll ? `<div class="r26-qcard" style="margin-top:18px">
            <div class="qmeta">${brDate(ouPoll.date)} · ${e(ouPoll.author)}</div>
            <blockquote style="font-size:22px;font-family:var(--r-cond);text-transform:uppercase">${e(ouPoll.question)}</blockquote>
            <div class="r26-list" style="margin-top:12px">
              ${ouPoll.options.map(([opt, v]) => `<div class="r26-row"><span class="nm">${e(opt)}</span><span class="val">${v} voto${v === 1 ? "" : "s"}</span></div>`).join("")}
            </div>
            <p style="margin-top:10px">${e(ouPoll.note)}</p>
          </div>` : ""}`
      },
      {
        plate: "cream", light: true, label: "Pérolas 1º Sem",
        html: `
          <div>
            <div class="r26-sk">Arquivo Q1 &amp; Q2 · 100% verbatim</div>
            <h2 class="r26-sh">Pérolas do <b>1º semestre</b></h2>
          </div>
          <div class="r26-qgrid two">
            ${pFirst.map(p => `<div class="r26-qcard">
              <blockquote>“${e(p.quote)}”</blockquote>
              <div class="qmeta">${e(p.who)} · ${brDate(p.date)}</div>
              <p>${e(p.ctx)}</p>
            </div>`).join("")}
          </div>`
      },
      {
        plate: "cream", light: true, label: "Pérolas 2º Sem",
        html: `
          <div>
            <div class="r26-sk">Arquivo Q3 &amp; Q4 · 100% verbatim</div>
            <h2 class="r26-sh">Pérolas do <b>2º semestre</b></h2>
          </div>
          <div class="r26-qgrid two">
            ${pSecond.map(p => `<div class="r26-qcard">
              <blockquote>“${e(p.quote)}”</blockquote>
              <div class="qmeta">${e(p.who)} · ${brDate(p.date)}</div>
              <p>${e(p.ctx)}</p>
            </div>`).join("")}
          </div>`
      },
      {
        plate: "dark", light: false, label: "IA & Bot",
        html: `
          <div>
            <div class="r26-sk">Meta AI × ESQUIZOBOT</div>
            <h2 class="r26-sh">O ano em que o grupo <b>virou cânone</b></h2>
            <p class="r26-slead">De “Burrice Artificial” e gavetas de Tupperware em março até o ESQUIZOBOT usando dieta de frutas para desempatar draft em dezembro.</p>
          </div>
          <div class="r26-mega-grid">
            <div class="r26-mega"><b>${nfmt(a.canon_count)}</b><span>Entradas !canon</span></div>
            <div class="r26-mega"><b>${nfmt(a.esquizobot_chats)}</b><span>Conversas no bot</span></div>
            <div class="r26-mega"><b>US$ ${Number(a.ai_usd_total || 0).toFixed(2).replace(".", ",")}</b><span>Custo total de IA</span></div>
            <div class="r26-mega"><b>${nfmt(a.ai_calls)}</b><span>Chamadas registradas</span></div>
          </div>`
      },
      {
        plate: "pitch", light: false, label: "Arcade & Flake",
        html: `
          <div>
            <div class="r26-sk">Site no ar desde outubro</div>
            <h2 class="r26-sh"><b>${Math.round((flake.rate || 0) * 100)}%</b> de cancelamento</h2>
            <p class="r26-slead">Em 2026 foram ${flake.cancelled} jogos cancelados de ${flake.games} listas. Quando não tinha futebol, o grupo correu <b>${String(a.corre_km).replace(".", ",")} km</b> no Corre, Saul!.</p>
          </div>
          <div class="r26-mega-grid">
            <div class="r26-mega"><b>${nfmt(a.corre_runs)}</b><span>Corridas no Corre, Saul!</span></div>
            <div class="r26-mega"><b>${nfmt(a.duelo_events)}</b><span>Ações no Duelo</span></div>
            <div class="r26-mega"><b>${nfmt(a.cards_bought)}</b><span>Cartas compradas</span></div>
            <div class="r26-mega"><b>${nfmt(a.mercados_count)}</b><span>Mercados na BioBet</span></div>
          </div>`
      },
      {
        plate: "gold", light: false, label: "Sua vez",
        html: `
          <div>
            <div class="r26-sk">Fim do resumo coletivo</div>
            <h2 class="r26-sh">Agora é com <b>você</b></h2>
            <p class="r26-slead">Entre com seu WhatsApp para abrir o seu resumo individual com Story pronto para o grupo e votar nas 6 categorias dos Prêmios BioFut 2026.</p>
          </div>
          <div class="r26-actions" style="margin-top:24px">
            <button class="r26-btn pri" data-go-tab="eu">Abrir Seu BioFut 2026 →</button>
            <button class="r26-btn gold" data-go-tab="premios">Votar nos Prêmios 2026 →</button>
            <button class="r26-btn" id="r26JumpArch">Ver arquivo de pérolas ↓</button>
          </div>`
      },
    ];
  }

  function renderStage(d) {
    const slides = buildSlides(d);
    if (st.slide >= slides.length) st.slide = 0;
    const s = slides[st.slide];
    return `
      <div class="r26-stage-shell">
        <div class="r26-stage${s.light ? " light" : ""}" data-plate="${s.plate}" id="r26Stage" tabindex="0">
          <div class="r26-prog" role="tablist" aria-label="Slides da retrospectiva">
            ${slides.map((x, i) => `<button type="button" class="${i < st.slide ? "done" : i === st.slide ? "on" : ""}" data-slide="${i}" aria-label="${e(x.label)}"><i></i></button>`).join("")}
          </div>
          <div class="r26-stage-bar">
            <span class="r26-stage-meta">${st.slide + 1} / ${slides.length} · ${e(s.label)}</span>
            <div class="r26-stage-ctrl">
              <button type="button" class="r26-icon-btn" id="r26Play">${st.playing ? "Pausar" : "Auto"}</button>
              ${d.logged_in
                ? `<button type="button" class="r26-icon-btn" id="r26Sound">Rádio</button>`
                : `<a class="r26-icon-btn" href="https://soundcloud.com/h-mind/sets/biofut-hits-2025-1" target="_blank" rel="noopener">Trilha ↗</a>`}
            </div>
          </div>
          <div class="r26-slide">${s.html}</div>
          <div class="r26-navrow">
            <button type="button" class="r26-icon-btn" id="r26Prev" ${st.slide === 0 ? "disabled style='opacity:.35'" : ""}>← Anterior</button>
            <span class="r26-hint">Setas do teclado ou deslize para avançar</span>
            <button type="button" class="r26-icon-btn" id="r26Next">${st.slide === slides.length - 1 ? "Recomeçar ↺" : "Próximo →"}</button>
          </div>
        </div>
      </div>`;
  }

  function renderHistoria(d) {
    const qs = ["Todas", "Q1", "Q2", "Q3", "Q4"];
    const filtered = (d.perolas || []).filter(p => st.quarter === "Todas" || p.quarter === st.quarter);
    return `
      ${renderStage(d)}
      <section class="r26-sec" id="r26ArchiveSec">
        <div class="r26-sech">
          <div>
            <div class="r26-kicker">100% Verbatim · Jan a Dez 2026</div>
            <h2>Arquivo de Pérolas do Ano</h2>
            <p>${(d.perolas || []).length} falas verificadas no chat oficial, em tom de ata. Filtre por trimestre ou copie para mandar no grupo.</p>
          </div>
          <div class="r26-filters" role="group" aria-label="Filtrar por trimestre">
            ${qs.map(q => `<button type="button" class="r26-pill${st.quarter === q ? " on" : ""}" data-q="${q}">${q}</button>`).join("")}
          </div>
        </div>
        <div class="r26-archive">
          ${filtered.map(p => `<article class="r26-pcard">
            <div class="ph"><span>${e(p.quarter)} · ${brDate(p.date)}</span><span class="ptag">${e(p.tag)}</span></div>
            <blockquote>“${e(p.quote)}”</blockquote>
            <p class="pctx">${e(p.ctx)}</p>
            <div class="pf">
              <div><div class="pwho">${e(p.who)}</div></div>
              <button type="button" class="r26-copy" data-copy="${e(`"${p.quote}" — ${p.who} (${brDate(p.date)})\nhttps://biofut.h-brain.org/2026`)}">Copiar</button>
            </div>
          </article>`).join("")}
        </div>
      </section>

      <section class="r26-sec">
        <div class="r26-sech">
          <div>
            <div class="r26-kicker">Cronologia</div>
            <h2>As 8 Sagas de 2026</h2>
            <p>Do Grande Expurgo em fevereiro até a taça dos Axolotes e o "New Caniva" em dezembro.</p>
          </div>
        </div>
        <div class="r26-sagas">
          ${(d.sagas || []).map(s => `<article class="r26-saga">
            <span class="sp">${e(s.quarter)} · ${e(s.period)}</span>
            <h3>${e(s.title)}</h3>
            <p>${e(s.summary)}</p>
            <q>${e(s.quote)} — <b>${e(s.quote_who)}</b></q>
          </article>`).join("")}
        </div>
      </section>

      <section class="r26-sec">
        <div class="r26-sech">
          <div>
            <div class="r26-kicker">Dossiê Eleitoral</div>
            <h2>A Hegemonia da Opção “Ou”</h2>
            <p>Resultados verificados nas enquetes oficiais do primeiro semestre.</p>
          </div>
        </div>
        <div class="r26-polls">
          ${(d.polls_ou || []).map(pl => {
            const mx = Math.max(1, ...pl.options.map(o => o[1]));
            return `<article class="r26-poll">
              <div class="r26-kicker">${brDate(pl.date)} · ${e(pl.author)}</div>
              <div class="pq">${e(pl.question)}</div>
              <div class="r26-popt">
                ${pl.options.map(([opt, v]) => `<div class="r26-popt-row">
                  <span>${e(opt)}</span><b class="r-num">${v}</b>
                  <div class="r26-popt-bar"><i style="width:${Math.round(100 * v / mx)}%"></i></div>
                </div>`).join("")}
              </div>
              <p style="margin:10px 0 0;font-size:12px;color:var(--r-mut)">${e(pl.note)}</p>
            </article>`;
          }).join("")}
        </div>
      </section>`;
  }

  // ---------- Tab 2: Seu BioFut 2026 (PERSONAL) ----------
  function renderMeTab(d) {
    if (!d.logged_in) {
      const next = encodeURIComponent("/#/retrospectiva?tab=eu");
      return `
        <div class="r26-me-gate">
          <span class="r26-stamp" style="width:fit-content;color:var(--r-lime)">Área de Membro</span>
          <h2>Seu BioFut 2026</h2>
          <p class="r26-slead" style="margin-top:0">O resumo coletivo é público. Os seus números pessoais e o cartão vertical para colar no grupo aparecem só depois do login pelo WhatsApp.</p>
          <ul>
            <li>Jogos, gols, assistências, melhor partida, dupla e carrasco em 2026</li>
            <li>Sua posição no ranking de mensagens, mês mais ativo e índice de desistência na lista</li>
            <li>Sua pérola registrada em 2026 e arquétipo oficial</li>
            <li>Cartão 9:16 (1080×1920) pronto para baixar e postar no grupo ou no Story</li>
          </ul>
          <div class="r26-actions">
            <a class="r26-btn pri" href="/entrar?next=${next}">Entrar com meu WhatsApp →</a>
            <button type="button" class="r26-btn" data-go-tab="premios">Ver Prêmios 2026</button>
          </div>
        </div>`;
    }
    if (st.meLoading || !st.meData) {
      return `<div class="r26-me-gate"><p class="r26-slead" style="margin:0">Carregando o seu dossiê de 2026…</p></div>`;
    }
    if (!st.meData.found || !st.meData.me) {
      return `<div class="r26-me-gate"><h2>${e(st.meData.user)}</h2><p class="r26-slead">Ainda não encontramos jogos ou mensagens suficientes no seu nome em 2026. Confira se seu número está confirmado em <a href="/#/eu" style="color:var(--r-lime);text-decoration:underline">#/eu</a>.</p></div>`;
    }
    const m = st.meData.me;
    const f = m.football || {}, c = m.chat || {}, a = m.arcade || {}, lst = c.list;
    const q = (m.quotes || [])[0];
    return `
      <div class="r26-me-layout">
        <div>
          <div class="r26-me-hero">
            <div class="r26-kicker">Seu BioFut 2026 · Só você vê esta aba</div>
            <h2>${e(m.name)}</h2>
            <span class="r26-arch">${e(m.archetype?.title || "Integrante 2026")}</span>
            <p class="r26-slead" style="font-size:16px">${e(m.archetype?.line || "")}</p>
          </div>

          <div class="r26-me-grid">
            <div class="r26-me-card">
              <div class="mk">Em quadra</div>
              <div class="mv">${f.j || 0}J</div>
              <p class="md">${f.g || 0} gols · ${f.a || 0} assist. · ${f.v || 0}V / ${f.e || 0}E / ${f.d || 0}D (${f.aprov || 0}%)</p>
            </div>
            <div class="r26-me-card">
              <div class="mk">Na resenha</div>
              <div class="mv">${nfmt(c.msgs || 0)}</div>
              <p class="md">${c.rank ? `#${c.rank} de ${c.total_chatters} no ano` : "Sem mensagens mapeadas"}${c.top_month ? ` · Pico em ${e(c.top_month)}` : ""}</p>
            </div>
            <div class="r26-me-card">
              <div class="mk">Dupla de ouro</div>
              <div class="mv" style="font-size:28px">${f.dupla ? e(f.dupla.name) : "—"}</div>
              <p class="md">${f.dupla ? `${f.dupla.v}/${f.dupla.j} vitórias juntos (${f.dupla.pct}%)` : "Menos de 3 jogos com mesmo parceiro"}</p>
            </div>
            <div class="r26-me-card">
              <div class="mk">Carrasco de 2026</div>
              <div class="mv" style="font-size:28px">${f.carrasco ? e(f.carrasco.name) : "—"}</div>
              <p class="md">${f.carrasco ? `${f.carrasco.d} derrota${f.carrasco.d === 1 ? "" : "s"} em ${f.carrasco.j} confrontos` : "Sem carrasco definido no ano"}</p>
            </div>
            <div class="r26-me-card">
              <div class="mk">Listas 2026</div>
              <div class="mv">${lst ? `${Math.round((lst.taxa || 0) * 100)}%` : "—"}</div>
              <p class="md">${lst ? `${lst.inscricoes} inscrições · ${lst.desistencias} desistências (${lst.em_cima_da_hora || 0} no dia)` : "Menos de 3 listas em 2026"}</p>
            </div>
            <div class="r26-me-card">
              <div class="mk">Arcade &amp; Moedas</div>
              <div class="mv">${nfmt(a.balance ?? 0)}</div>
              <p class="md">Moedas · Corre: ${nfmt(a.corre_best || 0)} · Cartas: ${a.cards || 0} · Duelo: ${a.duelo_v || 0}V</p>
            </div>
          </div>

          ${f.best_game ? `<div class="r26-me-card" style="margin-top:14px">
            <div class="mk">Seu melhor jogo em 2026</div>
            <div style="font:800 26px/1.1 var(--r-cond);text-transform:uppercase;margin-top:8px">${e(f.best_game.score)} (${brDate(f.best_game.date)})</div>
            <p class="md">${f.best_game.g} gol${f.best_game.g === 1 ? "" : "s"} e ${f.best_game.a} assistência${f.best_game.a === 1 ? "" : "s"}.</p>
          </div>` : ""}

          ${q ? `<div class="r26-pcard" style="margin-top:14px">
            <div class="ph"><span>Sua pérola de 2026</span><span class="ptag">${brDate(q.date)}</span></div>
            <blockquote>“${e(q.quote)}”</blockquote>
            <p class="pctx">${e(q.ctx)}</p>
            <div class="pf"><span class="pwho">${e(m.name)}</span>
              <button type="button" class="r26-copy" data-copy="${e(`"${q.quote}" — ${m.name} (BioFut 2026)\nhttps://biofut.h-brain.org/2026`)}">Copiar</button>
            </div>
          </div>` : ""}
        </div>

        <aside class="r26-story-box">
          <div class="r26-kicker">Cartão 9:16 · Story / WhatsApp</div>
          <canvas id="r26Canvas" width="1080" height="1920"></canvas>
          <button type="button" class="r26-btn pri" id="r26Download">Baixar Story (PNG)</button>
          <button type="button" class="r26-btn" id="r26ShareStory">Compartilhar</button>
        </aside>
      </div>`;
  }

  function wrapLines(ctx, text, maxW, maxLines) {
    const words = String(text || "").split(/\s+/);
    const lines = [];
    let cur = "";
    for (const w of words) {
      const test = cur ? `${cur} ${w}` : w;
      if (ctx.measureText(test).width > maxW && cur) {
        lines.push(cur);
        cur = w;
        if (lines.length === maxLines - 1) break;
      } else {
        cur = test;
      }
    }
    const used = lines.join(" ").split(/\s+/).filter(Boolean).length;
    const rest = words.slice(used).join(" ");
    if (rest) lines.push(rest.length > 52 ? rest.slice(0, 50) + "…" : rest);
    return lines.slice(0, maxLines);
  }

  async function drawStoryCanvas() {
    const cv = document.getElementById("r26Canvas");
    if (!cv || !st.meData?.me) return;
    if (document.fonts?.ready) { try { await document.fonts.ready; } catch {} }
    const m = st.meData.me, f = m.football || {}, c = m.chat || {}, a = m.arcade || {};
    const ctx = cv.getContext("2d");
    const W = 1080, H = 1920;

    // Background floodlight charcoal + subtle pitch lines
    ctx.fillStyle = "#0d100e";
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = "#1f2822";
    ctx.lineWidth = 4;
    ctx.strokeRect(54, 54, W - 108, H - 108);
    ctx.beginPath();
    ctx.arc(W / 2, H / 2 + 120, 220, 0, Math.PI * 2);
    ctx.stroke();

    // Top stripe
    ctx.fillStyle = "#ff3b63"; ctx.fillRect(0, 0, 380, 18);
    ctx.fillStyle = "#f4bf38"; ctx.fillRect(380, 0, 340, 18);
    ctx.fillStyle = "#b8f244"; ctx.fillRect(720, 0, 360, 18);

    // Kicker
    ctx.fillStyle = "#f4bf38";
    ctx.font = '800 34px "Saira Semi Condensed", "Barlow Condensed", sans-serif';
    ctx.fillText("RETROSPECTIVA BIOFUT 2026", 92, 165);

    // Member Name
    ctx.fillStyle = "#f5f0e6";
    ctx.font = '800 108px "Saira Semi Condensed", "Barlow Condensed", sans-serif';
    const nameLines = wrapLines(ctx, m.name.toUpperCase(), W - 184, 2);
    let y = 290;
    for (const ln of nameLines) { ctx.fillText(ln, 92, y); y += 108; }

    // Archetype badge
    ctx.fillStyle = "#b8f244";
    const archTxt = (m.archetype?.title || "BIOFUT 2026").toUpperCase();
    ctx.font = '800 36px "Saira Semi Condensed", "Barlow Condensed", sans-serif';
    const bw = Math.min(W - 184, ctx.measureText(archTxt).width + 54);
    ctx.fillRect(92, y - 10, bw, 66);
    ctx.fillStyle = "#0e120c";
    ctx.fillText(archTxt, 119, y + 36);
    y += 126;

    // 2x2 big stat grid
    const stats = [
      ["JOGOS", String(f.j || 0), `${f.aprov || 0}% aprov.`],
      ["GOLS + ASSIST.", `${f.g || 0} + ${f.a || 0}`, `${f.v || 0} vitórias`],
      ["MENSAGENS", nfmt(c.msgs || 0), c.rank ? `#${c.rank} no grupo` : "—"],
      ["CORRE, SAUL!", nfmt(a.corre_best || 0), `${nfmt(a.balance ?? 0)} moedas`],
    ];
    const cw = 428, ch = 220, gap = 40;
    stats.forEach((s, i) => {
      const col = i % 2, row = Math.floor(i / 2);
      const sx = 92 + col * (cw + gap), sy = y + row * (ch + 32);
      ctx.fillStyle = "#161c17";
      ctx.fillRect(sx, sy, cw, ch);
      ctx.fillStyle = row === 0 ? "#b8f244" : "#f4bf38";
      ctx.fillRect(sx, sy, cw, 8);
      ctx.fillStyle = "#b4b8b0";
      ctx.font = '700 28px "Saira Semi Condensed", sans-serif';
      ctx.fillText(s[0], sx + 28, sy + 56);
      ctx.fillStyle = "#f5f0e6";
      ctx.font = '800 76px "Saira Semi Condensed", sans-serif';
      ctx.fillText(s[1], sx + 28, sy + 142);
      ctx.fillStyle = "#a5aaa2";
      ctx.font = '600 28px "Barlow", sans-serif';
      ctx.fillText(s[2], sx + 28, sy + 190);
    });
    y += 520;

    // Dupla & Carrasco bar
    ctx.fillStyle = "#161c17";
    ctx.fillRect(92, y, W - 184, 150);
    ctx.fillStyle = "#f4bf38";
    ctx.font = '700 26px "Saira Semi Condensed", sans-serif';
    ctx.fillText("DUPLA DE OURO", 124, y + 48);
    ctx.fillText("CARRASCO", W / 2 + 24, y + 48);
    ctx.fillStyle = "#f5f0e6";
    ctx.font = '800 46px "Saira Semi Condensed", sans-serif';
    ctx.fillText(f.dupla ? f.dupla.name : "—", 124, y + 110);
    ctx.fillText(f.carrasco ? f.carrasco.name : "—", W / 2 + 24, y + 110);
    y += 206;

    // Cream pull-quote box
    const q = (m.quotes || [])[0];
    if (q) {
      ctx.fillStyle = "#f5f0e6";
      ctx.fillRect(92, y, W - 184, 310);
      ctx.fillStyle = "#cc1544";
      ctx.fillRect(92, y, 16, 310);
      ctx.font = '700 28px "Saira Semi Condensed", sans-serif';
      ctx.fillText("MINHA PÉROLA DE 2026", 140, y + 58);
      ctx.fillStyle = "#141210";
      ctx.font = '600 40px "Barlow", sans-serif';
      const ql = wrapLines(ctx, `“${q.quote}”`, W - 280, 4);
      let qy = y + 124;
      for (const ln of ql) { ctx.fillText(ln, 140, qy); qy += 50; }
    }

    // Footer
    ctx.fillStyle = "#f4bf38";
    ctx.font = '800 34px "Saira Semi Condensed", sans-serif';
    ctx.fillText("biofut.h-brain.org/2026", 92, H - 106);
    ctx.fillStyle = "#9aa097";
    ctx.font = '600 28px "Barlow", sans-serif';
    ctx.textAlign = "right";
    ctx.fillText("Prêmios 2026 · votação aberta", W - 92, H - 106);
    ctx.textAlign = "left";
  }

  // ---------- Tab 3: Prêmios BioFut 2026 (INTERACTIVE LIVE VOTING) ----------
  function renderPremios(d) {
    const awards = d.awards || [];
    const tallies = d.tallies || {};
    const votedCount = awards.filter(c => tallies[c.id]?.mine).length;
    const pctDone = awards.length ? Math.round(100 * votedCount / awards.length) : 0;
    const next = encodeURIComponent("/#/retrospectiva?tab=premios");
    return `
      <div class="r26-aw-head">
        <div class="r26-aw-prog">
          <b>${votedCount}/${awards.length} categorias votadas</b>
          <div style="font-size:13px;color:var(--r-mut);margin-top:4px">${d.voters_count || 0} membro${d.voters_count === 1 ? "" : "s"} já votaram · Placar atualizado ao vivo.</div>
          <div class="r26-aw-track"><i style="transform:scaleX(${pctDone / 100})"></i></div>
        </div>
        <div class="r26-actions">
          ${d.logged_in
            ? (votedCount > 0 ? `<button type="button" class="r26-btn pri" id="r26ShareVotes">Compartilhar meus votos</button>` : "")
            : `<a class="r26-btn pri" href="/entrar?next=${next}">Entrar para votar →</a>`}
        </div>
      </div>

      <div class="r26-aw-cats">
        ${awards.map(cat => {
          const t = tallies[cat.id] || {counts: {}, total: 0, mine: null};
          const maxV = Math.max(0, ...Object.values(t.counts || {}));
          return `<section class="r26-cat">
            <div class="r26-cat-h">
              <div>
                <h3>${e(cat.title)}</h3>
                <p class="r26-cat-sub">${e(cat.subtitle)}</p>
              </div>
              <span>${t.total} voto${t.total === 1 ? "" : "s"}${t.mine ? " · você votou ✓" : ""}</span>
            </div>
            <div class="r26-noms">
              ${cat.nominees.map(n => {
                const cnt = (t.counts || {})[n.id] || 0;
                const pct = t.total ? Math.round(100 * cnt / t.total) : 0;
                const isMine = t.mine === n.id;
                const isLead = maxV > 0 && cnt === maxV;
                return `<button type="button" class="r26-nom${isMine ? " mine" : ""}${isLead ? " lead" : ""}" data-cat="${e(cat.id)}" data-nom="${e(n.id)}" aria-pressed="${isMine}">
                  <span class="r26-nom-bar" style="transform:scaleX(${t.total ? cnt / t.total : 0})"></span>
                  <div class="r26-nom-top">
                    <span class="r26-nom-title">${e(n.title)}</span>
                    <span class="r26-nom-pct">${pct}%</span>
                  </div>
                  <div class="r26-nom-q">“${e(n.quote)}”</div>
                  <div class="r26-nom-d">${e(n.desc)}</div>
                  <div class="r26-nom-f">
                    <span>${e(n.who)} · ${brDate(n.date)}</span>
                    <b>${isMine ? "Seu voto ✓" : `${cnt} voto${cnt === 1 ? "" : "s"}`}</b>
                  </div>
                </button>`;
              }).join("")}
            </div>
          </section>`;
        }).join("")}
      </div>`;
  }

  function pageHtml() {
    if (!st.pub) return `<div class="r26"><div class="r26-wrap"><p class="r26-slead">Carregando a Retrospectiva 2026…</p></div></div>`;
    if (!st.pub.ready) return `<div class="r26"><div class="r26-wrap"><div class="r26-me-gate"><h2>Retrospectiva 2026 em preparo</h2><p class="r26-slead">Os dados consolidados de 2026 ainda não foram publicados neste servidor.</p></div></div></div>`;
    const d = st.pub;
    const body = st.tab === "eu" ? renderMeTab(d) : st.tab === "premios" ? renderPremios(d) : renderHistoria(d);
    return `
      <div class="r26">
        <div class="r26-top">
          <div class="r26-mast">
            <div>
              <div class="r26-kicker">Edição Especial · BioFut UFRGS</div>
              <h1 class="r26-title">Retrospectiva <b>2026</b></h1>
              <p class="r26-sub">Pérolas do ano, seu dossiê pessoal e votação ao vivo dos Prêmios 2026.</p>
            </div>
            <div class="r26-actions">
              <button type="button" class="r26-btn sm" id="r26CopyLink">Copiar link /2026</button>
              <a class="r26-btn sm" href="/#/">← Início</a>
            </div>
          </div>
          <nav class="r26-tabs" aria-label="Seções da Retrospectiva">
            <button type="button" class="r26-tab${st.tab === "historia" ? " on" : ""}" data-tab="historia">História &amp; Pérolas</button>
            <button type="button" class="r26-tab${st.tab === "eu" ? " on" : ""}" data-tab="eu">Seu BioFut 2026</button>
            <button type="button" class="r26-tab${st.tab === "premios" ? " on" : ""}" data-tab="premios">Prêmios 2026<span class="r-badge">${d.voters_count || 0}</span></button>
          </nav>
        </div>
        <div class="r26-wrap">${body}</div>
      </div>`;
  }

  function drawStageOnly() {
    const shell = document.querySelector(".r26-stage-shell");
    if (!shell || !st.pub) return draw();
    shell.outerHTML = renderStage(st.pub);
    bindStage();
  }

  function draw() {
    const app = document.getElementById("app");
    if (!app || !/^#\/(retrospectiva|2026)/.test(location.hash)) return;
    app.innerHTML = pageHtml();
    bindAll();
    if (st.tab === "eu" && st.pub?.logged_in && st.meData?.found) drawStoryCanvas();
  }

  function bindStage() {
    const stage = document.getElementById("r26Stage");
    if (!stage || !st.pub) return;
    const total = buildSlides(st.pub).length;
    const prev = document.getElementById("r26Prev");
    const next = document.getElementById("r26Next");
    const play = document.getElementById("r26Play");
    const sound = document.getElementById("r26Sound");
    const jump = document.getElementById("r26JumpArch");

    if (prev) prev.onclick = () => { if (st.slide > 0) { stopTimer(); st.slide--; drawStageOnly(); } };
    if (next) next.onclick = () => { stopTimer(); st.slide = (st.slide + 1) % total; drawStageOnly(); };
    if (play) play.onclick = () => toggleTimer(total);
    if (sound) sound.onclick = () => { location.hash = "#/radio"; };
    if (jump) jump.onclick = () => document.getElementById("r26ArchiveSec")?.scrollIntoView({behavior: "smooth"});
    stage.querySelectorAll("[data-slide]").forEach(b => b.onclick = () => { stopTimer(); st.slide = +b.dataset.slide; drawStageOnly(); });
    stage.querySelectorAll("[data-go-tab]").forEach(b => b.onclick = () => setTab(b.dataset.goTab));

    let sx = 0;
    stage.addEventListener("touchstart", ev => { sx = ev.touches[0].clientX; }, {passive: true});
    stage.addEventListener("touchend", ev => {
      const dx = ev.changedTouches[0].clientX - sx;
      if (Math.abs(dx) > 48) {
        stopTimer();
        st.slide = dx < 0 ? Math.min(total - 1, st.slide + 1) : Math.max(0, st.slide - 1);
        drawStageOnly();
      }
    }, {passive: true});
    stage.onkeydown = ev => {
      if (ev.key === "ArrowRight") { stopTimer(); st.slide = Math.min(total - 1, st.slide + 1); drawStageOnly(); }
      else if (ev.key === "ArrowLeft") { stopTimer(); st.slide = Math.max(0, st.slide - 1); drawStageOnly(); }
      else if (ev.key === " ") { ev.preventDefault(); toggleTimer(total); }
    };
  }

  function bindAll() {
    document.querySelectorAll(".r26 [data-tab]").forEach(b => b.onclick = () => setTab(b.dataset.tab));
    document.querySelectorAll(".r26 [data-go-tab]").forEach(b => b.onclick = () => setTab(b.dataset.goTab));
    document.querySelectorAll(".r26 [data-copy]").forEach(b => b.onclick = () => copyText(b.dataset.copy, "Pérola copiada"));
    const cl = document.getElementById("r26CopyLink");
    if (cl) cl.onclick = () => copyText(`${location.origin}/2026`, "Link /2026 copiado");

    if (st.tab === "historia") {
      bindStage();
      document.querySelectorAll(".r26 [data-q]").forEach(b => b.onclick = () => { st.quarter = b.dataset.q; draw(); });
    }
    if (st.tab === "eu" && st.pub?.logged_in && st.meData?.found) {
      const dl = document.getElementById("r26Download");
      const sh = document.getElementById("r26ShareStory");
      const cv = document.getElementById("r26Canvas");
      if (dl && cv) dl.onclick = () => cv.toBlob(blob => {
        if (!blob) return;
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `biofut-2026-${st.meData.me.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.png`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 5000);
        toastFn("Story PNG baixado");
      }, "image/png");
      if (sh && cv) sh.onclick = () => {
        const m = st.meData.me, f = m.football || {}, c = m.chat || {};
        const txt = `Meu BioFut 2026: ${m.name} (${m.archetype.title}) · ${f.j || 0}J, ${f.g || 0}G, ${f.a || 0}A · ${nfmt(c.msgs || 0)} msgs\n${location.origin}/2026`;
        cv.toBlob(async blob => {
          try {
            if (blob && navigator.canShare) {
              const file = new File([blob], "biofut-2026.png", {type: "image/png"});
              if (navigator.canShare({files: [file]})) return await navigator.share({files: [file], text: txt});
            }
          } catch {}
          copyText(txt, "Resumo copiado para colar no grupo");
        }, "image/png");
      };
    }
    if (st.tab === "premios") {
      document.querySelectorAll(".r26-nom").forEach(b => b.onclick = async () => {
        if (!st.pub.logged_in) {
          toastFn("Entre com seu WhatsApp para votar", true);
          location.href = `/entrar?next=${encodeURIComponent("/#/retrospectiva?tab=premios")}`;
          return;
        }
        const cat = b.dataset.cat, nom = b.dataset.nom;
        const cur = st.pub.tallies?.[cat]?.mine;
        const nextNom = cur === nom ? "" : nom;
        try {
          const r = await fetch("/api/retrospectiva/vote", {
            method: "POST",
            headers: {"Content-Type": "application/json", "X-BioFut-Pin": pinHeader()},
            body: JSON.stringify({cat, nominee: nextNom}),
          });
          const j = await r.json();
          if (!r.ok || j.error) return toastFn(j.error || "Erro ao registrar voto", true);
          st.pub.tallies = j.tallies;
          st.pub.voters_count = j.voters_count;
          toastFn(nextNom ? "Voto registrado" : "Voto removido");
          draw();
        } catch {
          toastFn("Sem conexão com o servidor", true);
        }
      });
      const sv = document.getElementById("r26ShareVotes");
      if (sv) sv.onclick = () => {
        const lines = ["Meus votos nos Prêmios BioFut 2026:"];
        for (const cat of st.pub.awards || []) {
          const mine = st.pub.tallies?.[cat.id]?.mine;
          const nom = cat.nominees.find(x => x.id === mine);
          if (nom) lines.push(`• ${cat.title}: ${nom.title} (${nom.who})`);
        }
        lines.push(`${location.origin}/2026`);
        copyText(lines.join("\n"), "Votos copiados para o WhatsApp");
      };
    }
  }

  async function ensureData() {
    readTabFromHash();
    try {
      st.pub = await fetch("/api/retrospectiva", {cache: "no-store"}).then(r => r.json());
    } catch {
      st.pub = {ready: false};
    }
    draw();
    if (st.pub?.logged_in && !st.meData && !st.meLoading) {
      st.meLoading = true;
      fetch("/api/retrospectiva/me", {cache: "no-store"})
        .then(r => r.ok ? r.json() : null)
        .then(j => { st.meData = j; st.meLoading = false; if (st.tab === "eu") draw(); })
        .catch(() => { st.meLoading = false; });
    }
  }

  window.BioFutRetro = {
    page: () => pageHtml(),
    bind: () => { ensureData(); },
  };
})();
