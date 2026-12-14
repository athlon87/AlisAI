/* ======================= Impostazioni → Memoria e Mente → Wiki (second brain) =======================
   Appunti → pagine in ordine, tutte modificabili. Cattura rapida, elabora, controlla, regole (agents.md), diario (log.md).
   Caricato da index.html (usa $, esc, authQ, adminQ, IMP). Backend: alisai/wiki.py, GET/POST /api/wiki. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .wk-c { padding: 10px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 8px 0; background: rgba(var(--c-rgb), .05); font: 13px/1.5 var(--ui); }
  .wk-r { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin: 6px 0; }
  .wk-m { font: 12px/1.4 var(--mono); opacity: .8; }
  .wk-t { width: 100%; min-height: 110px; box-sizing: border-box; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; padding: 8px; font: 13px/1.5 var(--mono); resize: vertical; }
  .wk-p { display: grid; grid-template-columns: 1fr auto; gap: 4px 10px; padding: 7px 0; border-bottom: 1px solid rgba(var(--c-rgb), .1); }
  .wk-arg { font: 700 11px var(--mono); letter-spacing: .12em; color: var(--c); margin-top: 10px; }`;
  document.head.appendChild(css);

  window.impWikiPag = async function (c) {
    const q = "?" + authQ() + adminQ();
    const post = body => fetch("/api/wiki" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
    let d;
    try { const r = await fetch("/api/wiki" + q); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { c.innerHTML = '<h3>Wiki</h3><div class="avhelp">Non riesco a leggere questa pagina (serve l\'accesso da proprietario).</div>'; return; }
    const lav = d.lavoro || {}, dt = t => new Date(t * 1000).toLocaleDateString("it-IT", { day: "2-digit", month: "2-digit", year: "2-digit" });
    const perArg = {}; d.pagine.forEach(p => (perArg[p.argomento] = perArg[p.argomento] || []).push(p));
    c.innerHTML = `<h3>Appunti · il tuo second brain</h3>
    <div class="avhelp">Una cartella di file di testo che puoi aprire anche con un editor (<code>dati/wiki</code> sul server). Tu (o Alisa, se le dici «annota…») metti gli appunti <b>così come sono</b>; ${d.impostazioni.attiva ? `ogni notte, nel giro che comincia alle ${esc(d.impostazioni.ora)},` : "quando premi «Ordina adesso»"} Alisa li legge, li riordina in pagine per argomento con un «in breve», e tiene gli indici e un diario. Per cercare parte dagli indici e apre solo le pagine giuste. Niente si perde: le pagine cambiate lasciano una copia, quelle tolte vanno nel cestino, e i dati riservati (IBAN, carte, password) non vengono mai salvati.</div>
    <div class="cfg-g">AGGIUNGI UN APPUNTO</div>
    <input type="text" id="wk-tit" placeholder="Titolo (facoltativo)" class="wk-t" style="min-height:0;margin-bottom:6px">
    <textarea id="wk-txt" class="wk-t" placeholder="Scrivi o incolla qui: un'idea, una trascrizione, appunti sconnessi…"></textarea>
    <div class="wk-r"><button class="btn ok sm" id="wk-cat">＋ Salva negli appunti</button><button class="btn sm" id="wk-eln" ${lav.attiva ? "disabled" : ""}>${lav.attiva ? "Sto ordinando…" : "⚙ Ordina adesso"} ${d.in_attesa ? `(${d.in_attesa} in attesa)` : ""}</button><button class="btn sm" id="wk-ctl">🔎 Controlla la coerenza</button><span class="wk-m" id="wk-s">${esc(lav.fase || "")}</span></div>
    <div class="cfg-g">PAGINE (${d.pagine.length}) · ${d.argomenti.length} argomenti</div>
    ${Object.keys(perArg).sort().map(a => `<div class="wk-arg">${esc(a.toUpperCase())}</div>${perArg[a].map(p => `<div class="wk-p"><div><b>${esc(p.titolo)}</b> <span class="wk-m">${dt(p.agg)}</span><div class="wk-m">${esc((p.in_breve || "").slice(0, 160))}</div></div><div class="wk-r"><button class="btn sm" data-ap="${esc(p.rel)}">Apri / modifica</button></div></div>`).join("")}`).join("") || '<div class="wk-m">Nessuna pagina ancora: aggiungi un appunto qui sopra e premi «Ordina adesso».</div>'}
    <div id="wk-ed"></div>
    <div class="cfg-g">REGOLE DI ALISA PER LA WIKI (agents.md) · modificabili</div>
    <textarea id="wk-ag" class="wk-t" style="min-height:200px">${esc(d.agents)}</textarea>
    <div class="wk-r"><button class="btn ok sm" id="wk-ags">Salva le regole</button><span class="wk-m" id="wk-ags-s"></span></div>
    <div class="cfg-g">DIARIO (log.md) · le ultime cose fatte</div>
    <div class="wk-c">${d.log.slice().reverse().map(r => esc(r.replace(/^- /, ""))).join("<br>") || "Ancora niente."}</div>
    ${d.rapporti.length ? `<div class="wk-m">Rapporti di controllo: ${d.rapporti.map(esc).join(", ")} (in <code>dati/wiki/output</code>)</div>` : ""}`;
    const ric = () => IMP.sez === "Wiki" && c.isConnected && impWikiPag(c);
    $("wk-cat").onclick = async () => { const t = $("wk-txt").value.trim(); if (t.length < 3) { $("wk-s").textContent = "Scrivi qualcosa."; return; }
      const r = await post({ azione: "cattura", testo: t, titolo: $("wk-tit").value.trim() }); $("wk-s").textContent = r.ok ? "Salvato ✓ (lo ordino alla prossima elaborazione)" : (r.errore || "Non riuscito"); if (r.ok) { $("wk-txt").value = ""; $("wk-tit").value = ""; setTimeout(ric, 900); } };
    $("wk-eln").onclick = async () => { const r = await post({ azione: "elabora" }); $("wk-s").textContent = r.ok ? "Avviato: ci vuole qualche minuto…" : (r.errore || "Non riuscito"); setTimeout(ric, 5000); };
    $("wk-ctl").onclick = async () => { $("wk-s").textContent = "Controllo…"; const r = await post({ azione: "controlla" });
      $("wk-s").textContent = r.ok ? (r.problemi.length ? `${r.problemi.length} segnalazioni: ` + r.problemi.slice(0, 3).join("; ") : "Tutto in ordine ✓") : (r.errore || "Non riuscito"); setTimeout(ric, 3000); };
    $("wk-ags").onclick = async () => { const r = await post({ azione: "salva_agents", testo: $("wk-ag").value }); $("wk-ags-s").textContent = r.ok ? "Salvate ✓ (le userà dalla prossima volta)" : (r.errore || "Non riuscito"); };
    c.querySelectorAll("[data-ap]").forEach(b => b.onclick = async () => {
      const rel = b.dataset.ap, r = await fetch("/api/wiki" + q + "&pagina=" + encodeURIComponent(rel)); if (!r.ok) return;
      const t = (await r.json()).testo;
      $("wk-ed").innerHTML = `<div class="cfg-g">${esc(rel)}</div><textarea id="wk-pt" class="wk-t" style="min-height:260px">${esc(t)}</textarea>
        <div class="wk-r"><button class="btn ok sm" id="wk-ps">Salva la pagina</button><button class="btn no sm" id="wk-pe">Togli (va nel cestino)</button><button class="btn sm" id="wk-px">Chiudi</button><span class="wk-m" id="wk-pst"></span></div>`;
      $("wk-ed").scrollIntoView({ block: "nearest" });
      $("wk-px").onclick = () => { $("wk-ed").innerHTML = ""; };
      $("wk-ps").onclick = async () => { const x = await post({ azione: "salva_pagina", pagina: rel, testo: $("wk-pt").value }); $("wk-pst").textContent = x.ok ? "Salvata ✓" : (x.errore || "Non riuscito"); if (x.ok) setTimeout(ric, 800); };
      $("wk-pe").onclick = async () => { if (!confirm("Togliere questa pagina? Resta una copia nel cestino.")) return; const x = await post({ azione: "elimina", pagina: rel }); if (x.ok) ric(); else $("wk-pst").textContent = x.errore || "Non riuscito"; };
    });
    if (lav.attiva) setTimeout(ric, 6000);
  };
})();
