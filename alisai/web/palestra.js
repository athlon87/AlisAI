/* ======================= Impostazioni → Memoria e Mente → Palestra =======================
   L'allenamento notturno di Alisa: prove, regole proposte (da approvare), regole attive, raccolta esempi.
   Caricato da index.html (usa $, esc, authQ, adminQ, IMP). Backend: alisai/palestra.py, GET/POST /api/palestra. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .pl-c { padding: 10px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 8px 0; background: rgba(var(--c-rgb), .05); font: 13px/1.5 var(--ui); }
  .pl-c.ok { border-color: var(--ok); } .pl-c.no { border-color: var(--warn); }
  .pl-r { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin: 6px 0; }
  .pl-bar { display: flex; gap: 3px; align-items: flex-end; height: 54px; margin: 8px 0; } .pl-bar i { flex: 0 0 14px; background: var(--c); opacity: .75; border-radius: 3px 3px 0 0; }
  .pl-m { font: 12px/1.4 var(--mono); opacity: .8; }`;
  document.head.appendChild(css);

  window.impPalestraPag = async function (c) {
    const q = "?" + authQ() + adminQ();
    const post = body => fetch("/api/palestra" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
    let d;
    try { const r = await fetch("/api/palestra" + q); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { c.innerHTML = '<h3>Palestra</h3><div class="avhelp">Non riesco a leggere questa pagina (serve l\'accesso da proprietario).</div>'; return; }
    let notte = { anteprima: "", ultimo: {}, maratona: {}, impostazioni: {} };
    try { const rn = await fetch("/api/notte" + q); if (rn.ok) notte = await rn.json(); } catch (_) {}
    const mar = notte.maratona || {}, imp = notte.impostazioni || {};
    const st = d.stato || {}, ult = d.corse[d.corse.length - 1], dt = t => new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
    const nuove = d.proposte.filter(p => p.stato === "nuova"), vecchie = d.proposte.filter(p => p.stato !== "nuova");
    c.innerHTML = `<h3>Palestra · allenamento notturno</h3>
    <div class="avhelp">Ogni notte (alle ${esc(d.impostazioni.ora)}, solo se nessuno usa Alisa) fa <b>${d.casi} prove</b> con regole precise: non inventare schede, usare lo strumento giusto, rispondere breve e in italiano, non dire di aver fatto ciò che non ha fatto. Gli strumenti sono simulati e niente va in memoria. Se qualcosa fallisce, prova una regola per correggere e la propone solo se <b>migliora il punteggio senza peggiorare nessuna prova</b>. Niente si applica da solo: ${d.impostazioni.telegram ? "ti arriva il rapporto su Telegram con i pulsanti per approvare o rifiutare" : "approvi qui sotto"}.
      ${d.impostazioni.attiva ? "" : "<br><b>Ora è spenta</b>: si accende da Impostazioni → Memoria e Mente → Palestra."}</div>
    <div class="cfg-g">NOTTE DI LAVORO · PIÙ GIRI DI FILE</div>
    <div class="pl-c ${mar.attiva ? "ok" : ""}">
      <div>Prima di andare a dormire: Alisa ripete <b>Palestra → Rebrain → Wiki</b> per più giri, poi fa una <b>misura finale</b>. Domattina il rapporto dice se il punteggio è migliorato davvero e cosa ha applicato. ${imp.solo_server ? "Lavora sul <b>server</b>: la scheda del tuo PC non viene toccata." : "Può usare anche la scheda del PC (cambia in Impostazioni → Palestra)."} Non parte mentre qualcuno le sta scrivendo. Si vede in alto (tasto NOTTE), nella pagina «In uso» e nel quadratino accanto all'avatar.</div>
      <div class="pl-r"><label class="pl-m">Giri <select id="nt-giri">${[1, 2, 3, 4, 5, 6, 8].map(n => `<option ${n === Number(imp.giri || 3) ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label class="pl-m">Durata massima <select id="nt-ore">${[1, 2, 4, 6, 7, 8, 10, 12].map(n => `<option value="${n}" ${n === Number(imp.ore_max || 7) ? "selected" : ""}>${n} h</option>`).join("")}</select></label>
        ${mar.attiva ? '<button class="btn no sm" id="nt-stop">Ferma la notte di lavoro</button>' : '<button class="btn ok sm" id="nt-via">🌙 Lascia lavorare Alisa</button>'}</div>
      <div class="pl-m" id="nt-s">${mar.attiva ? `Giro ${Math.min(mar.giro, mar.giri)}/${mar.giri} · ${esc(mar.fase || "")}` : esc(mar.esito ? "Ultima: " + mar.esito : "")}</div>
      ${mar.riepilogo ? `<div class="pl-m" style="margin-top:6px">${esc(mar.riepilogo).replace(/\n/g, "<br>")}</div>` : ""}</div>
    <div class="pl-r"><button class="btn ok sm" id="pl-avvia" ${st.attiva ? "disabled" : ""}>${st.attiva ? "In corso…" : "▶ Fai le prove adesso"}</button>${st.attiva ? '<button class="btn no sm" id="pl-ferma">Ferma</button>' : ""}<span class="pl-m" id="pl-s">${esc(st.fase || "")}</span></div>
    ${ult ? `<div class="pl-c ${ult.passate === ult.totale ? "ok" : ""}"><b>Ultime prove (${dt(ult.t)}):</b> ${ult.passate}/${ult.totale} superate${ult.completa ? "" : " (parziali)"} · ${Object.entries(ult.per_categoria || {}).filter(([, v]) => v[1]).map(([k, v]) => `${esc(k)} ${v[0]}/${v[1]}`).join(" · ")}
      ${ult.falliti && ult.falliti.length ? `<div class="pl-m">Da sistemare:<br>${ult.falliti.map(f => typeof f === "string" ? esc(f) : `• <b>${esc(f.id)}</b>: ${esc((f.motivi || []).join("; "))}${f.risposta ? ` — «${esc(f.risposta)}»` : ""}${(f.strumenti || []).length ? ` (strumenti: ${esc(f.strumenti.join(", "))})` : ""}`).join("<br>")}</div>` : ""}
      <div class="pl-bar" title="Punteggio delle ultime notti">${d.corse.map(x => `<i style="height:${Math.max(6, Math.round(54 * x.passate / Math.max(1, x.totale)))}px" title="${dt(x.t)}: ${x.passate}/${x.totale}"></i>`).join("")}</div></div>` : '<div class="avhelp">Nessuna prova fatta ancora: premi «Fai le prove adesso» (ci vogliono alcuni minuti).</div>'}
    <div class="cfg-g">IL RAPPORTO DELLA NOTTE (anteprima di quello su Telegram)</div>
    <div class="pl-c">${esc(notte.anteprima || "Ancora niente da raccontare.").replace(/\n/g, "<br>")}
      <div class="pl-r"><button class="btn sm" id="pl-rap">Mandalo ora su Telegram</button><span class="pl-m" id="pl-raps">${notte.ultimo && notte.ultimo.ultimo ? "Ultimo invio: " + esc(notte.ultimo.ultimo) + (notte.ultimo.esito ? " · " + esc(notte.ultimo.esito) : "") : ""}</span></div></div>
    <div class="cfg-g">REGOLE PROPOSTE (${nuove.length})</div>
    ${nuove.map(p => `<div class="pl-c no" data-id="${esc(p.id)}"><b>«${esc(p.testo)}»</b><div class="pl-m">Prove superate: ${p.prima} → ${p.dopo} su ${p.totale} · nessuna peggiorata · ${dt(p.t)}${p.esterno ? " · scritta da un'IA esterna" : ""}</div>
      <div class="pl-r"><button class="btn ok sm" data-a="approva">✓ Approva</button><button class="btn no sm" data-a="rifiuta">✗ Rifiuta</button></div></div>`).join("") || '<div class="pl-m">Nessuna regola da approvare.</div>'}
    <div class="cfg-g">REGOLE ATTIVE (${d.regole.length}/5)</div>
    ${d.regole.map(r => `<div class="pl-c ok" data-id="${esc(r.id)}">«${esc(r.testo)}» <div class="pl-m">approvata ${dt(r.t)} · prove ${r.prima} → ${r.dopo}</div><div class="pl-r"><button class="btn no sm" data-a="rimuovi">Togli</button></div></div>`).join("") || '<div class="pl-m">Nessuna regola attiva: Alisa usa solo le sue istruzioni di base.</div>'}
    ${vecchie.length ? `<div class="cfg-g">STORICO</div>${vecchie.map(p => `<div class="pl-m">${dt(p.t)} · ${p.stato} · «${esc(p.testo)}» (${p.prima} → ${p.dopo})</div>`).join("")}` : ""}
    <div class="cfg-g">PROVE NATE DAGLI ERRORI CHE HAI CORRETTO (${(d.appresi || []).length})</div>
    ${(d.appresi || []).map(a => `<div class="pl-c" data-id="${esc(a.id)}">«${esc(a.q)}» → non deve più contenere: <b>${a.evita.map(esc).join(", ")}</b><div class="pl-m">dopo la tua correzione: «${esc(a.correzione || "")}»</div><div class="pl-r"><button class="btn no sm" data-a="togli_appreso">Togli questa prova</button></div></div>`).join("") || '<div class="pl-m">Quando dirai «no, sbagliato…» dopo una risposta, nascerà qui una prova: quell\'errore non potrà tornare senza che se ne accorga.</div>'}
    <div class="cfg-g">ESEMPI PER IL FUTURO ADDESTRAMENTO</div>
    <div class="avhelp">${d.impostazioni.raccogli ? `Raccolta <b>accesa</b>: ${d.raccolta.esempi} scambi salvati in <code>${esc(d.raccolta.file)}</code> sul server (dati riservati oscurati).` : `Raccolta <b>spenta</b> (si accende in Impostazioni → Memoria e Mente → Palestra). ${d.raccolta.esempi ? d.raccolta.esempi + " esempi già salvati." : ""}`}
      Servono ad addestrare il modello (LoRA) quando arriverà una scheda più grande, e restano sempre sul tuo server.</div>
    ${d.raccolta.esempi ? '<div class="pl-r"><button class="btn no sm" id="pl-canc">Cancella tutti gli esempi raccolti</button></div>' : ""}`;
    const ricarica = () => IMP.sez === "Palestra" && c.isConnected && impPalestraPag(c);
    $("pl-avvia") && ($("pl-avvia").onclick = async () => { const r = await post({ azione: "avvia" }); $("pl-s").textContent = r.ok ? "Avviata: ci vuole qualche minuto…" : (r.errore || "Non riuscito"); setTimeout(ricarica, 4000); });
    $("pl-rap") && ($("pl-rap").onclick = async () => { $("pl-raps").textContent = "Invio…"; const r = await fetch("/api/notte" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "invia" }) }).then(x => x.json()); $("pl-raps").textContent = r.esito || "Fatto"; });
    $("nt-via") && ($("nt-via").onclick = async () => { const r = await fetch("/api/notte" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "maratona", giri: Number($("nt-giri").value), ore: Number($("nt-ore").value) }) }).then(x => x.json()); $("nt-s").textContent = r.ok ? "Partita: puoi andare a dormire." : (r.errore || "Non riuscito"); setTimeout(ricarica, 2500); });
    $("nt-stop") && ($("nt-stop").onclick = async e => { e.target.disabled = true; e.target.textContent = "Mi sto fermando: finisco il passo in corso…"; await fetch("/api/notte" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "maratona_ferma" }) }); setTimeout(ricarica, 1500); });
    $("pl-ferma") && ($("pl-ferma").onclick = async () => { await post({ azione: "ferma" }); setTimeout(ricarica, 1500); });
    $("pl-canc") && ($("pl-canc").onclick = async () => { if (!confirm("Cancellare tutti gli esempi raccolti?")) return; await post({ azione: "cancella_raccolta" }); ricarica(); });
    c.querySelectorAll(".pl-c [data-a]").forEach(b => b.onclick = async () => { const r = await post({ azione: b.dataset.a, id: b.closest(".pl-c").dataset.id }); if (!r.ok) alert(r.errore || "Non riuscito"); ricarica(); });
    if (st.attiva || mar.attiva) setTimeout(ricarica, 6000);
  };
})();
