/* ======================= Impostazioni → Diario =======================
   Pagina caricata da index.html (usa esc, authQ, adminQ, IMP). Backend: alisai/diario.py + alisai/salute.py,
   GET /api/salute, GET /api/diario, GET /api/diario/scarica. Solo proprietario. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .dr-sem { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; margin: 8px 0 4px; }
  .dr-c { border: 1px solid var(--line); border-left-width: 5px; border-radius: 10px; padding: 8px 10px; background: rgba(var(--c-rgb), .04); font-size: 13px; line-height: 1.4; }
  .dr-c.ok { border-left-color: var(--ok); } .dr-c.attenzione { border-left-color: var(--warn); } .dr-c.errore { border-left-color: var(--bad); } .dr-c.spento { border-left-color: var(--muted); opacity: .8; }
  .dr-c b { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; font-size: 14px; color: var(--text); }
  .dr-s { font-size: 12px; font-weight: 700; white-space: nowrap; } .ok > b .dr-s { color: var(--ok); } .attenzione > b .dr-s { color: var(--warn); } .errore > b .dr-s { color: var(--bad); } .spento > b .dr-s { color: var(--muted); }
  .dr-c .m { color: var(--text); margin-top: 3px; } .dr-c .r { color: var(--muted); margin-top: 3px; font-size: 12px; }
  .dr-c button { margin-top: 6px; padding: 4px 10px; font-size: 12px; border-radius: 6px; border: 1px solid var(--line); background: transparent; color: var(--c); cursor: pointer; min-height: 30px; }
  .dr-c button:hover { border-color: var(--c); }
  .dr-barra { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 10px 0; }
  .dr-barra select, .dr-barra input[type=search] { padding: 7px 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 6px; min-height: 36px; font: 13px var(--ui); }
  .dr-barra input[type=search] { flex: 1 1 160px; min-width: 0; }
  .dr-chip { padding: 5px 10px; border-radius: 14px; border: 1px solid var(--line); background: transparent; color: var(--text); font: 12px var(--ui); cursor: pointer; min-height: 32px; }
  .dr-chip.on { background: var(--c); color: var(--bg); border-color: var(--c); font-weight: 700; }
  .dr-az { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; align-items: center; }
  .dr-az .btn, .dr-az a.btn { color: var(--c); border: 1px solid var(--c); background: rgba(var(--c-rgb), .08); padding: 7px 12px; min-height: 36px; border-radius: 6px; font: 600 13px var(--ui); cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; margin: 0; }
  .dr-e { border: 1px solid var(--line); border-left-width: 5px; border-radius: 8px; margin: 6px 0; background: rgba(var(--c-rgb), .03); }
  .dr-e.info { border-left-color: var(--muted); } .dr-e.attenzione { border-left-color: var(--warn); } .dr-e.errore { border-left-color: var(--bad); } .dr-e.grave { border-left-color: var(--bad); background: rgba(255, 93, 108, .08); }
  .dr-e summary { cursor: pointer; padding: 9px 10px; list-style: none; display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; font-size: 13px; line-height: 1.4; }
  .dr-e summary::-webkit-details-marker { display: none; }
  .dr-e .o { color: var(--muted); font: 12px var(--mono); white-space: nowrap; } .dr-e .t { color: var(--text); overflow-wrap: anywhere; }
  .dr-e .g { display: inline-block; font-size: 11px; font-weight: 700; padding: 0 6px; margin-right: 6px; border-radius: 8px; border: 1px solid currentColor; }
  .dr-e.info .g { color: var(--muted); } .dr-e.attenzione .g { color: var(--warn); } .dr-e.errore .g, .dr-e.grave .g { color: var(--bad); }
  .dr-e .rp { color: var(--warn); font-size: 12px; }
  .dr-d { padding: 0 10px 10px; font-size: 13px; line-height: 1.5; } .dr-d p { margin: 4px 0; } .dr-d .k { color: var(--c); font-weight: 700; }
  .dr-d details summary { display: block; padding: 4px 0; color: var(--muted); font-size: 12px; }
  .dr-d pre { margin: 4px 0 0; padding: 8px; background: #04101a; border-radius: 6px; overflow-x: auto; font: 11px var(--mono); color: var(--muted); white-space: pre-wrap; overflow-wrap: anywhere; }
  .dr-c.neutro { border-left-color: var(--c); } .dr-c .pic { color: var(--muted); font-size: 12px; margin-top: 2px; overflow-wrap: anywhere; }
  .dr-tab { width: 100%; border-collapse: collapse; font-size: 13px; margin: 6px 0; } .dr-tab th { color: var(--muted); font-size: 12px; font-weight: 600; text-align: right; padding: 4px 6px; border-bottom: 1px solid var(--line); }
  .dr-tab th:first-child, .dr-tab td:first-child { text-align: left; padding-left: 0; overflow-wrap: anywhere; } .dr-tab td { text-align: right; padding: 5px 6px; border-bottom: 1px solid var(--line); font-variant-numeric: tabular-nums; vertical-align: top; }
  .dr-tab .g { display: inline-block; font-size: 11px; font-weight: 700; padding: 0 6px; margin-right: 6px; border-radius: 8px; border: 1px solid currentColor; } .dr-tab .g.info { color: var(--muted); } .dr-tab .g.attenzione { color: var(--warn); } .dr-tab .g.errore, .dr-tab .g.grave { color: var(--bad); }
  .dr-vuoto { padding: 14px; border: 1px dashed var(--line); border-radius: 10px; color: var(--muted); font-size: 13px; }
  @media (max-width: 560px) { .dr-e summary { grid-template-columns: 1fr; } .dr-sem { grid-template-columns: 1fr; } }`;
  document.head.appendChild(css);

  const DR = { gr: "", comp: "", giorni: 1, q: "", salute: null, ev: null, risorse: null, esiti: null, storico: null };
  const SIMB = { ok: "● A POSTO", attenzione: "▲ ATTENZIONE", errore: "✖ NON VA", spento: "○ SPENTO" };
  const GR_NOME = { info: "INFO", attenzione: "ATTENZIONE", errore: "ERRORE", grave: "GRAVE" };
  const qs = () => authQ() + adminQ();
  const ora = t => new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const hm = t => new Date(t * 1000).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });

  function copia(testo) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(testo).then(() => true, () => false);
    const ta = document.createElement("textarea"); ta.value = testo; ta.style.cssText = "position:fixed;opacity:0"; document.body.appendChild(ta); ta.select();
    let ok = false; try { ok = document.execCommand("copy"); } catch (_) {} ta.remove(); return Promise.resolve(ok);
  }

  function semafori() {
    const s = DR.salute;
    if (!s) return '<div class="dr-vuoto">Controllo in corso…</div>';
    return `<div class="dr-sem">` + s.map(x => `<div class="dr-c ${esc(x.stato)}" data-id="${esc(x.id)}"><b>${esc(x.nome)}<span class="dr-s">${SIMB[x.stato] || ""}</span></b>
      <div class="m">${esc(x.motivo)}</div>${x.rimedio && x.stato !== "ok" ? `<div class="r">Cosa fare: ${esc(x.rimedio)}</div>` : ""}
      <button data-ri="${esc(x.id)}">↻ Riprova</button></div>`).join("") + `</div>`;
  }

  function lista() {
    const d = DR.ev;
    if (!d) return '<div class="dr-vuoto">Carico gli eventi…</div>';
    if (!d.eventi.length) return '<div class="dr-vuoto">Nessun evento con questi filtri. Buon segno. 👍</div>';
    return d.eventi.map(e => `<details class="dr-e ${esc(e.gr)}"><summary><span class="o">${ora(e.ultima)}</span>
      <span class="t"><span class="g">${GR_NOME[e.gr]}</span><b>${esc(e.comp)}</b> — ${esc(e.cosa)}${e.n > 1 ? ` <span class="rp">ripetuto ${e.n} volte, ultima ${hm(e.ultima)}</span>` : ""}</span></summary>
      <div class="dr-d">${e.perche ? `<p><span class="k">Perché:</span> ${esc(e.perche)}</p>` : ""}${e.rimedio ? `<p><span class="k">Cosa fare:</span> ${esc(e.rimedio)}</p>` : ""}
      ${e.n > 1 ? `<p><span class="k">Prima volta:</span> ${ora(e.t)}</p>` : ""}${e.tec ? `<details><summary>Dettaglio tecnico</summary><pre>${esc(e.tec)}</pre></details>` : ""}</div></details>`).join("");
  }

  function schedina(nome, testo, pic, spento) {
    return `<div class="dr-c ${spento ? "spento" : "neutro"}"><b>${esc(nome)}</b><div class="m">${esc(testo)}</div>${pic ? `<div class="pic">${esc(pic)}</div>` : ""}</div>`;
  }
  function risorse() {
    const r = DR.risorse, e = DR.esiti;
    if (!r && !e) return "";
    const v = [];
    if (r) {
      v.push(r.ram ? schedina("Memoria RAM", `${r.ram.libera_gb} GB liberi su ${r.ram.totale_gb}`, `${r.ram.libera_perc}% libera`) : schedina("Memoria RAM", "Non disponibile.", "", true));
      v.push(r.spazio ? schedina("Spazio su disco", `${r.spazio.libero_gb} GB liberi su ${r.spazio.totale_gb}`, `${r.spazio.libero_perc}% libero`) : schedina("Spazio su disco", "Non disponibile.", "", true));
      if (r.gpu && r.gpu.length) r.gpu.forEach(g => {
        const numeri = [g.uso_perc != null ? `in uso ${g.uso_perc}%` : "", g.vram_tot_mb ? `memoria ${g.vram_usata_mb ?? "?"} di ${g.vram_tot_mb} MB` : "", g.temp_c != null ? `${g.temp_c} °C` : ""].filter(Boolean).join(" · ");
        v.push(schedina(`Scheda video (${g.dove})`, g.nome, numeri));
      }); else v.push(schedina("Scheda video", "Nessuna scheda letta.", "Senza una scheda NVIDIA o con il computer a riposo non ci sono dati.", true));
    }
    if (e) {
      const p = e.palestra, n = e.notte;
      v.push(p ? schedina("Ultima Palestra", `${p.passate ?? "?"} prove superate su ${p.totale ?? "?"}${p.completa ? "" : " (parziali)"}`, (p.t ? ora(p.t) : "") + (p.falliti && p.falliti.length ? ` · non superate: ${p.falliti.join(", ")}` : "")) : schedina("Ultima Palestra", "Non ha ancora girato.", "", true));
      const parti = n ? [n.palestra ? `Palestra ${n.palestra.passate}/${n.palestra.totale}` : "", n.rebrain ? `Rebrain: ${n.rebrain.applicate} applicate, ${n.rebrain.scartate} scartate, ${n.rebrain.da_decidere} da decidere` : ""].filter(Boolean).join(" · ") : "";
      v.push(n ? schedina("Ultima Notte", n.ultimo ? n.ultimo.split("-").reverse().join("/") : "Data non nota", parti) : schedina("Ultima Notte", "Non ha ancora girato.", "", true));
    }
    return `<div class="dr-sem">${v.join("")}</div>`;
  }
  function andamento() {
    const s = DR.storico;
    if (!s) return '<div class="dr-vuoto">Carico i conteggi…</div>';
    const adesso = Date.now() / 1000, somma = (righe, da) => { const t = {}; righe.filter(b => b.t >= da).forEach(b => Object.entries(b.n).forEach(([k, n]) => { t[k] = (t[k] || 0) + n; })); return t; };
    const g1 = somma(s.ore, adesso - 86400), g7 = somma(s.giorni, adesso - 7 * 86400), g30 = somma(s.giorni, 0);
    const tipi = Object.keys(g30).sort((a, b) => (g7[b] || 0) - (g7[a] || 0) || g30[b] - g30[a]).slice(0, 15);
    if (!tipi.length) return '<div class="dr-vuoto">Ancora nessun conteggio: si riempie man mano che AlisAI lavora.</div>';
    return `<table class="dr-tab"><thead><tr><th>Tipo di evento</th><th>24 ore</th><th>7 giorni</th><th>30 giorni</th></tr></thead><tbody>` + tipi.map(k => {
      const m = s.tipi[k] || {};
      return `<tr><td>${m.gr ? `<span class="g ${esc(m.gr)}">${GR_NOME[m.gr] || ""}</span>` : ""}${esc(m.nome || "Altri eventi")}</td><td>${g1[k] || 0}</td><td>${g7[k] || 0}</td><td>${g30[k] || 0}</td></tr>`;
    }).join("") + `</tbody></table>`;
  }
  function disegnaServizio(c) {
    const a = c.querySelector("#dr-ris"), b = c.querySelector("#dr-and");
    if (a) a.innerHTML = risorse();
    if (b) b.innerHTML = andamento();
  }
  async function leggiStorico() {   // i conteggi non devono impedire di vedere il resto del Diario
    try { const r = await fetch("/api/diario?" + qs() + "&cosa=storico"); DR.storico = r.ok ? await r.json() : { ore: [], giorni: [], tipi: {} }; }
    catch (_) { DR.storico = { ore: [], giorni: [], tipi: {} }; }
  }

  async function leggiSalute(id, forza) {
    const r = await fetch("/api/salute?" + qs() + (id ? "&id=" + encodeURIComponent(id) : "") + (forza ? "&forza=1" : ""));
    if (!r.ok) throw new Error("salute");
    const d = await r.json(), j = d.componenti;
    if (!id) { DR.risorse = d.risorse || null; DR.esiti = d.esiti || null; }
    if (id && DR.salute) DR.salute = DR.salute.map(x => j.find(y => y.id === x.id) || x); else DR.salute = j;
  }
  async function leggiEventi() {
    const p = new URLSearchParams({ gr: DR.gr, comp: DR.comp, giorni: DR.giorni, q: DR.q });
    const r = await fetch("/api/diario?" + qs() + "&" + p.toString());
    if (!r.ok) throw new Error("diario");
    DR.ev = await r.json();
  }

  function disegnaEventi(c) {
    c.querySelector("#dr-lista").innerHTML = lista();
    const n = DR.ev ? DR.ev.ultime24h : null;
    if (n) c.querySelector("#dr-conta").textContent = `Ultime 24 ore: ${n.grave} gravi · ${n.errore} errori · ${n.attenzione} attenzioni`;
  }
  function disegnaSemafori(c) {
    c.querySelector("#dr-sem").innerHTML = semafori();
    c.querySelectorAll("[data-ri]").forEach(b => b.onclick = async () => {
      b.disabled = true; b.textContent = "Controllo…";
      try { await leggiSalute(b.dataset.ri, true); } catch (_) {}
      disegnaSemafori(c);
    });
  }

  /* ---- Impostazioni → Segnalazioni: invio anonimo di log e problemi al server di chi ha dato AlisAI ---- */
  const SG = { st: null, msg: null, anteprima: null, commento: "" };
  const CONSENSI = [["no", "Spento: non invio niente", "Non parte mai nulla dal tuo computer."],
    ["manuale", "Solo quando lo decido io", "Parte qualcosa solo se premi «Invia la segnalazione»."],
    ["crash", "Anche quando AlisAI si blocca", "In caso di arresto anomalo o problema grave parte da sola una segnalazione (al massimo una all'ora)."],
    ["auto", "Automatico (consigliato per la beta)", "Come sopra, più gli errori che si ripetono. Aiuta molto a sistemare i difetti."]];
  const sgPost = body => fetch("/api/segnala?" + qs(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());

  window.impSegnalaPag = async function (c) {
    if (!SG.st) { try { SG.st = await (await fetch("/api/segnala?" + qs())).json(); } catch (_) { c.innerHTML = '<div class="avhelp">Non riesco a leggere le segnalazioni.</div>'; return; } }
    const s = SG.st, ric = s.ricevute || [];
    c.innerHTML = `<h3>Segnalazioni anonime</h3>
      <div class="avhelp">Se vuoi, AlisAI può mandare a chi la sta migliorando un riepilogo dei problemi, <b>già oscurato</b>: versione, sistema, stato dei componenti, errori con la loro causa e il tuo commento. <b>Mai</b> le tue conversazioni, i ricordi, i promemoria, i documenti, nomi, numeri o password. Si aggiungono solo numeri e codici fissi: RAM, spazio, scheda video, quante volte è successo ogni tipo di evento, esito delle prove della Palestra e della Notte. Il testo dei promemoria non parte mai. Il codice che ti identifica è casuale (<code>${esc(s.id)}</code>) e non è legato a te né al tuo computer. Puoi vedere il pacchetto esatto prima di ogni invio.</div>
      <div class="md-sub">Quando inviare</div>
      ${CONSENSI.map(([v, n, d]) => `<label class="dr-opz"><input type="radio" name="sg-cons" value="${v}" ${s.consenso === v ? "checked" : ""}><span><b>${esc(n)}</b><br><small>${esc(d)}</small></span></label>`).join("")}
      <div class="md-sub">Segnala un problema</div>
      <textarea id="sg-com" class="dr-ta" rows="4" maxlength="1500" placeholder="Cosa è successo? Cosa stavi facendo? (facoltativo, scrivi senza dati personali)">${esc(SG.commento)}</textarea>
      <div class="dr-az"><button class="btn sm" id="sg-ant">Vedi cosa verrebbe inviato</button><button class="btn sm" id="sg-invia">Invia la segnalazione</button><span id="sg-st" class="n"></span></div>
      ${SG.msg ? `<div class="md-msg ${SG.msg.ok ? "ok" : "no"}">${esc(SG.msg.t)}</div>` : ""}
      ${SG.anteprima ? `<details open class="dr-d"><summary>Pacchetto esatto (${SG.anteprima.eventi.length} eventi)</summary><pre>${esc(JSON.stringify(SG.anteprima, null, 1))}</pre></details>` : ""}
      <div class="md-sub">Server che riceve</div>
      <div class="dr-barra"><input type="search" id="sg-url" placeholder="https://… (indirizzo del server di segnalazione)" value="${esc(s.url)}" aria-label="Indirizzo del server"><input type="password" id="sg-key" placeholder="${s.chiave ? "•••• chiave impostata" : "chiave"}" autocomplete="off" aria-label="Chiave"><button class="btn sm" id="sg-salva">Salva</button></div>
      <div class="n" style="font-size:12px;color:var(--muted)">${esc(s.versione)}${s.stato && s.stato.ultimo ? " · ultima segnalazione inviata " + ora(s.stato.ultimo) : ""}</div>
      ${ric.length ? `<div class="md-sub">Segnalazioni ricevute <small>(solo su questo server)</small></div>` + ric.map(r => `<details class="dr-e attenzione"><summary><span class="o">${ora(r.ora)}</span><span class="t"><b>${esc(r.motivo)}</b> · ${esc(r.id)} · ${esc(r.versione)} · ${r.eventi} eventi${r.commento ? " — " + esc(r.commento) : ""}</span></summary><div class="dr-d"><pre data-f="${esc(r.file)}">Apri per leggere…</pre></div></details>`).join("") : ""}`;
    const st = t => { const e = c.querySelector("#sg-st"); if (e) e.textContent = t; };
    c.querySelectorAll("[name=sg-cons]").forEach(r => r.onchange = async () => { await sgPost({ azione: "consenso", valore: r.value }); SG.st.consenso = r.value; st("Salvato."); });
    c.querySelector("#sg-com").oninput = e => { SG.commento = e.target.value; };
    c.querySelector("#sg-ant").onclick = async () => { st("Preparo…"); const r = await sgPost({ azione: "anteprima", commento: SG.commento }); SG.anteprima = r.pacchetto; SG.msg = null; impSegnalaPag(c); };
    c.querySelector("#sg-invia").onclick = async () => { st("Invio…"); const r = await sgPost({ azione: "invia", commento: SG.commento }); SG.msg = { ok: r.ok, t: r.msg || r.errore || "Non riuscito." }; if (r.ok) { SG.commento = ""; SG.anteprima = null; SG.st = null; } impSegnalaPag(c); };
    c.querySelector("#sg-salva").onclick = async () => { const r = await sgPost({ azione: "server", url: c.querySelector("#sg-url").value, chiave: c.querySelector("#sg-key").value }); st(r.ok ? "Salvato." : r.errore); SG.st = null; };
    c.querySelectorAll("details.dr-e").forEach(d => d.addEventListener("toggle", async () => {
      const pre = d.querySelector("pre[data-f]"); if (!d.open || !pre || pre.dataset.ok) return;
      try { pre.textContent = JSON.stringify(await (await fetch("/api/segnala?" + qs() + "&file=" + encodeURIComponent(pre.dataset.f))).json(), null, 1); pre.dataset.ok = 1; } catch (_) { pre.textContent = "Non riesco a leggerla."; } }));
  };
  const css2 = document.createElement("style");
  css2.textContent = `.dr-opz { display: flex; gap: 10px; align-items: flex-start; padding: 9px 10px; margin: 5px 0; border: 1px solid var(--line); border-radius: 8px; cursor: pointer; font-size: 13px; line-height: 1.4; }
  .dr-opz input { margin-top: 4px; width: 18px; height: 18px; flex: none; } .dr-opz small { color: var(--muted); font-size: 12px; }
  .dr-ta { width: 100%; box-sizing: border-box; padding: 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 13px var(--ui); resize: vertical; }`;
  document.head.appendChild(css2);

  window.impDiarioPag = async function (c) {
    const comps = DR.ev ? DR.ev.componenti : [];
    c.innerHTML = `<h3>Diario di AlisAI</h3>
      <div class="avhelp">Qui vedi cosa funziona e cosa no, e perché. Niente token, password né contenuto dei messaggi: solo che cosa è successo. Resta sul tuo server.</div>
      <div class="md-sub" style="margin-top:8px">Cosa funziona ora</div><div id="dr-sem"></div>
      <div class="md-sub">Risorse e ultime prove</div><div id="dr-ris"></div>
      <div class="md-sub">Quante volte è successo <small>(solo conteggi, restano 30 giorni)</small></div><div id="dr-and"></div>
      <div class="md-sub">Eventi <small id="dr-conta"></small></div>
      <div class="dr-barra">
        ${[["", "Tutti"], ["grave", "Gravi"], ["errore", "Errori"], ["attenzione", "Attenzioni"], ["info", "Info"]].map(([v, n]) => `<button class="dr-chip ${DR.gr === v ? "on" : ""}" data-gr="${v}">${n}</button>`).join("")}
      </div>
      <div class="dr-barra">
        <select id="dr-comp" aria-label="Componente"><option value="">Tutti i componenti</option>${comps.map(x => `<option ${DR.comp === x ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>
        <select id="dr-per" aria-label="Periodo">${[[1, "Ultime 24 ore"], [7, "Ultimi 7 giorni"], [30, "Ultimi 30 giorni"], [0, "Tutto"]].map(([v, n]) => `<option value="${v}" ${DR.giorni == v ? "selected" : ""}>${n}</option>`).join("")}</select>
        <input type="search" id="dr-q" placeholder="Cerca nel diario…" value="${esc(DR.q)}" aria-label="Cerca nel diario">
      </div>
      <div class="dr-az"><button class="btn sm" id="dr-copia">Copia per assistenza</button><button class="btn sm" id="dr-segnala">Segnala un problema…</button><a class="btn sm" id="dr-scarica"href="/api/diario/scarica?${qs()}" download="diario-alisai.jsonl">Scarica il diario</a><button class="btn sm" id="dr-agg">↻ Aggiorna</button><span id="dr-st" class="n"></span></div>
      <div id="dr-lista"></div>`;
    disegnaSemafori(c); disegnaEventi(c); disegnaServizio(c);
    const st = t => { const e = c.querySelector("#dr-st"); if (e) { e.textContent = t; setTimeout(() => { if (e.isConnected) e.textContent = ""; }, 4000); } };
    const aggiorna = async tutto => {
      try { if (tutto) await leggiSalute(); await leggiEventi(); } catch (_) { st("Non riesco a leggere il diario."); }
      if (IMP.sez !== "Diario" || !c.isConnected) return;
      if (tutto || DR._comps !== (DR.ev ? DR.ev.componenti.join() : "")) { DR._comps = DR.ev ? DR.ev.componenti.join() : ""; return impDiarioPag(c); }
      disegnaSemafori(c); disegnaEventi(c);
    };
    c.querySelectorAll("[data-gr]").forEach(b => b.onclick = () => { DR.gr = b.dataset.gr; c.querySelectorAll("[data-gr]").forEach(x => x.classList.toggle("on", x === b)); aggiorna(false); });
    c.querySelector("#dr-comp").onchange = e => { DR.comp = e.target.value; aggiorna(false); };
    c.querySelector("#dr-per").onchange = e => { DR.giorni = +e.target.value; aggiorna(false); };
    let tq; c.querySelector("#dr-q").oninput = e => { DR.q = e.target.value; clearTimeout(tq); tq = setTimeout(() => aggiorna(false), 250); };
    c.querySelector("#dr-segnala").onclick = () => { IMP.sez = "Segnalazioni"; impDisegna(); };
    c.querySelector("#dr-agg").onclick = () => { DR.salute = null; DR.ev = null; DR.storico = null; impDiarioPag(c); };
    c.querySelector("#dr-copia").onclick = async () => {
      try { const r = await (await fetch("/api/diario?" + qs() + "&cosa=riepilogo&giorni=3")).json(); st((await copia(r.testo)) ? "Copiato (già oscurato)." : "Copia non riuscita."); }
      catch (_) { st("Copia non riuscita."); }
    };
    if (!DR.salute || !DR.ev || !DR.storico) {
      try { await Promise.all([DR.salute ? 0 : leggiSalute(), DR.ev ? 0 : leggiEventi(), DR.storico ? 0 : leggiStorico()]); } catch (_) { c.insertAdjacentHTML("afterbegin", '<div class="avhelp">Non riesco a leggere il diario: serve il permesso di amministratore.</div>'); return; }
      if (IMP.sez !== "Diario" || !c.isConnected) return;
      DR._comps = DR.ev.componenti.join(); impDiarioPag(c);
    }
  };
})();
