/* ======================= Dialogo con altre IA =======================
   Impostazioni → Memoria e Mente → «Dialogo con altre IA». Tre schede:
   1) SCUOLA: Alisa fa lezione con uno o più «maestri» (IA esterne, o a mano copiando e incollando), riassume cosa ha capito, fa la verifica e raccoglie
      le lezioni (proposte da approvare in Rebrain) e, se vuoi, proposte di modifica al suo codice. Backend: alisai/dialogo_ia.py, /api/dialogo.
   2) AUDIO-CHIAMATA: Alisa ascolta un'altra IA (microfono o audio di una scheda) e risponde a voce, a turni; tutto nel browser, con controlli passo passo.
   3) MIGLIORARE ALISA CON CLAUDE: rapporto da dare a Claude Code + come collegarlo (MCP).
   Usa $, esc, authQ, adminQ, store, audioEl, toggleMic, convCont/convUI, MO/moImposta, IMP, impDisegna (index.html, modi.js). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .dg-tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0 14px; } .dg-tabs button { min-height: 40px; padding: 0 16px; border-radius: 10px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 600 13px var(--ui); }
  .dg-tabs button.on { border-color: var(--c); background: rgba(var(--c-rgb), .16); color: var(--c); }
  .dg-grid { display: grid; grid-template-columns: minmax(300px, 400px) minmax(0, 1fr); gap: 18px; align-items: start; } @media (max-width: 980px) { .dg-grid { grid-template-columns: 1fr; } }
  .dg-col { min-width: 0; } .dg-sec { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; margin: 0 0 12px; background: rgba(var(--c-rgb), .03); }
  .dg-sec h5 { margin: 0 0 8px; font: 600 12px var(--mono); letter-spacing: .14em; color: var(--c); text-transform: uppercase; display: flex; gap: 8px; align-items: center; }
  .dg-sec h5 i { font-style: normal; display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; background: var(--c); color: var(--bg); font-size: 12px; letter-spacing: 0; }
  .dg-hint { color: var(--muted); font-size: 12px; line-height: 1.45; margin: 4px 0 0; }
  .dg-maestri { display: grid; gap: 8px; } .dg-m { display: grid; grid-template-columns: 24px 1fr; gap: 2px 10px; align-items: center; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; cursor: pointer; }
  .dg-m:hover { border-color: rgba(var(--c-rgb), .6); } .dg-m.on { border-color: var(--c); background: rgba(var(--c-rgb), .12); } .dg-m input { grid-row: 1 / 3; width: 18px; height: 18px; accent-color: var(--c); }
  .dg-m b { font-size: 14px; } .dg-m small { grid-column: 2; color: var(--muted); font-size: 12px; line-height: 1.35; } .dg-bd { display: inline-block; margin-left: 6px; padding: 1px 8px; border-radius: 10px; background: rgba(var(--c-rgb), .18); font: 600 10px var(--mono); letter-spacing: .06em; vertical-align: 1px; }
  .dg-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; } .dg-chip { padding: 5px 10px; border-radius: 14px; border: 1px solid var(--line); background: transparent; color: var(--muted); cursor: pointer; font: 12px var(--ui); text-align: left; } .dg-chip:hover { color: var(--c); border-color: var(--c); }
  .dg-sec textarea, .dg-sec input[type=text], .dg-sec select { width: 100%; box-sizing: border-box; padding: 9px 10px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px var(--ui); } .dg-sec textarea { min-height: 78px; resize: vertical; }
  .dg-seg { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; } .dg-seg button { padding: 8px 4px; border-radius: 10px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 600 12px var(--ui); line-height: 1.3; } .dg-seg button small { display: block; font-weight: 400; color: var(--muted); font-size: 11px; } .dg-seg button.on { border-color: var(--c); background: rgba(var(--c-rgb), .16); color: var(--c); }
  .dg-opt { display: grid; grid-template-columns: 22px 1fr; gap: 0 10px; padding: 9px 0; border-top: 1px solid var(--line); cursor: pointer; } .dg-opt:first-of-type { border-top: 0; } .dg-opt input { grid-row: 1 / 3; width: 18px; height: 18px; margin-top: 2px; accent-color: var(--c); } .dg-opt b { font-size: 13px; } .dg-opt small { color: var(--muted); font-size: 12px; line-height: 1.4; }
  .dg-cod { margin: 6px 0 2px 32px; display: grid; gap: 6px; }
  .dg-go { width: 100%; min-height: 48px; font: 700 15px var(--ui); border-radius: 12px; cursor: pointer; border: 1px solid var(--c); background: var(--c); color: var(--bg); } .dg-go:disabled { opacity: .45; cursor: not-allowed; }
  .dg-sum { margin: 8px 0 0; padding: 8px 10px; border-radius: 8px; background: rgba(var(--c-rgb), .08); font-size: 12px; line-height: 1.45; }
  .dg-msg { margin-top: 8px; font-size: 13px; color: #ff9a7a; }
  .dg-stato { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 8px; } .dg-badge { padding: 3px 12px; border-radius: 12px; font: 600 11px var(--mono); letter-spacing: .1em; border: 1px solid var(--line); text-transform: uppercase; } .dg-badge.corso { border-color: var(--c); color: var(--c); } .dg-badge.finito { border-color: #6fdc8c; color: #6fdc8c; } .dg-badge.errore, .dg-badge.fermato { border-color: #ff9a7a; color: #ff9a7a; }
  .dg-barra { height: 8px; border-radius: 4px; background: rgba(255,255,255,.08); overflow: hidden; margin: 6px 0 4px; } .dg-barra i { display: block; height: 100%; background: var(--c); transition: width .5s; }
  .dg-fase { font-size: 13px; color: var(--text); } .dg-fase .pun { display: inline-block; animation: dgp 1.2s infinite; } @keyframes dgp { 50% { opacity: .2; } }
  .dg-log { display: flex; flex-direction: column; gap: 8px; margin: 12px 0; max-height: 460px; overflow-y: auto; padding: 4px; }
  .dg-b { max-width: 86%; padding: 9px 12px; border-radius: 12px; font-size: 14px; line-height: 1.5; border: 1px solid var(--line); white-space: pre-wrap; } .dg-b.alisa { align-self: flex-start; background: rgba(var(--c-rgb), .12); border-color: rgba(var(--c-rgb), .45); } .dg-b.altra { align-self: flex-end; background: rgba(255, 255, 255, .06); } .dg-b.ver { border-style: dashed; }
  .dg-b b { display: block; font: 600 11px var(--mono); letter-spacing: .12em; color: var(--muted); margin-bottom: 3px; text-transform: uppercase; }
  .dg-card { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; margin: 0 0 12px; } .dg-card h5 { margin: 0 0 8px; font: 600 12px var(--mono); letter-spacing: .14em; color: var(--c); text-transform: uppercase; }
  .dg-card ul { margin: 6px 0 0 18px; padding: 0; } .dg-card li { margin: 4px 0; line-height: 1.45; font-size: 14px; }
  .dg-attesa { border: 2px solid var(--c); border-radius: 12px; padding: 12px 14px; margin: 0 0 12px; background: rgba(var(--c-rgb), .08); } .dg-attesa pre { margin: 8px 0; padding: 10px; max-height: 220px; overflow: auto; font: 12px/1.5 var(--mono); white-space: pre-wrap; background: #04101a; border-radius: 8px; } .dg-attesa textarea { width: 100%; box-sizing: border-box; min-height: 100px; padding: 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px var(--ui); }
  .dg-az { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; } .dg-az button { min-height: 36px; padding: 0 14px; border-radius: 9px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 600 13px var(--ui); } .dg-az .pri { background: var(--c); color: var(--bg); border-color: var(--c); } .dg-az .no { color: #ff9a7a; border-color: #ff9a7a; }
  .dg-diff { margin: 8px 0; max-height: 240px; overflow: auto; font: 11.5px/1.5 var(--mono); background: #04101a; border-radius: 8px; padding: 8px 10px; } .dg-diff div { white-space: pre-wrap; } .dg-diff .p { color: #6fdc8c; background: rgba(111, 220, 140, .08); } .dg-diff .m { color: #ff9a7a; background: rgba(255, 154, 122, .08); } .dg-diff .h { color: var(--muted); }
  .dg-tag { padding: 1px 9px; border-radius: 10px; background: rgba(var(--c-rgb), .16); font-size: 11px; margin-left: 6px; }
  .dg-vuoto { padding: 30px 14px; text-align: center; color: var(--muted); font-size: 14px; line-height: 1.6; border: 1px dashed var(--line); border-radius: 12px; }
  .dg-stor { display: grid; gap: 6px; } .dg-stor button { text-align: left; padding: 8px 10px; border-radius: 9px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 13px var(--ui); line-height: 1.4; } .dg-stor button:hover, .dg-stor button.on { border-color: var(--c); } .dg-stor small { color: var(--muted); display: block; }
  .dg-voti { display: flex; gap: 10px; flex-wrap: wrap; } .dg-voto { padding: 8px 14px; border-radius: 10px; border: 1px solid var(--line); text-align: center; } .dg-voto b { display: block; font-size: 22px; } .dg-voto small { color: var(--muted); }
  .dg-due { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; } @media (max-width: 700px) { .dg-due { grid-template-columns: 1fr; } }
  .dg-modo { padding: 12px; border: 1px solid var(--line); border-radius: 12px; cursor: pointer; } .dg-modo.on { border-color: var(--c); background: rgba(var(--c-rgb), .12); } .dg-modo b { display: block; margin-bottom: 4px; } .dg-modo small { color: var(--muted); line-height: 1.45; display: block; }
  .dg-livello { height: 10px; border-radius: 5px; background: rgba(255,255,255,.08); overflow: hidden; margin: 8px 0 4px; } .dg-livello i { display: block; height: 100%; width: 0; background: #6fdc8c; transition: width .08s; }
  .dg-esito { font-size: 13px; margin: 6px 0 0; } .dg-esito.ok { color: #6fdc8c; } .dg-esito.no { color: #ff9a7a; }
  .dg-pre { width: 100%; min-height: 240px; font: 12px var(--mono); padding: 10px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; box-sizing: border-box; }`;
  document.head.appendChild(css);
})();

const DG = { tab: "testo", t: null, scelti: null, ob: "", n: 4, imp: true, esa: true, cod: false, file: "", parola: "", vista: null, sorg: "mic", out: (typeof AUDIO !== "undefined" && AUDIO.cfg.uscita) || "", pre: null };
const DG_DURATE = [[2, "Breve", "2 scambi"], [4, "Normale", "4 scambi"], [6, "Lunga", "6 scambi"], [8, "Approfondita", "8 scambi"]];
const dgOra = t => t ? new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";

/* ---------- audio-chiamata (tutto nel browser) ---------- */
let chiamataPrima = null;
function chiamataAttiva() { return !!(window.__chiamataStream && window.__chiamataStream.active) || !!window.__chiamataMic; }
async function chiamataAvvia(opz) {
  if (chiamataAttiva()) return;
  window.__chiamataAI = (opz && opz.profilo) || store.get("chiamata_tasto") || "altra_ia";   // profilo SOLO per questa chiamata: l'audio lo manda al server; a fine chiamata si torna a «io»
  if (opz.sorgente === "schermo") {
    let s = DG.pre && DG.pre.active && DG.pre.getAudioTracks().length ? DG.pre : null;   // riuso l'ascolto già controllato
    if (!s) {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) throw new Error("Il browser non permette di condividere l'audio (serve Chrome o Edge).");
      s = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
      if (!s.getAudioTracks().length) { s.getTracks().forEach(t => t.stop()); throw new Error("Hai condiviso senza audio: scegli la scheda (o lo schermo) e spunta «Condividi audio»."); }
      s.getVideoTracks().forEach(t => { t.enabled = false; });
    }
    s.getAudioTracks()[0].onended = () => chiamataFerma();
    window.__chiamataStream = s; DG.pre = null;
  } else window.__chiamataMic = true;
  if (!opz.uscita) await CHDEV.applica();   // microfono e uscita scelti per la chiamata (es. un canale del RODECaster); se non ci sono, lo dice e usa il predefinito
  if (opz.uscita && audioEl.setSinkId) { try { await audioEl.setSinkId(opz.uscita); } catch (_) { throw new Error("Non riesco a usare quell'uscita audio."); } }
  chiamataPrima = MO.st ? MO.st.attivo : null;
  // il modo dell'utente NON si tocca: la chiamata usa solo il suo profilo (lato server, per la durata della chiamata)
  convCont = true; store.set("conv", "1"); convUI();
  add("system", "📞 Audio-chiamata attiva: Alisa ascolta e risponde da sola. Per chiudere usa «Termina la chiamata» nelle Impostazioni o il tasto ↻.");
  toggleMic();
}
function chiamataFerma() {
  const era = chiamataAttiva(), eraAI = window.__chiamataAI; window.__chiamataAI = ""; CHDEV.fine();
  if (window.__chiamataStream) { window.__chiamataStream.getTracks().forEach(t => t.stop()); window.__chiamataStream = null; }
  window.__chiamataMic = false;
  convCont = false; store.set("conv", "0"); convUI();
  try { if (rec && rec.state === "recording") rec.stop(); } catch (_) {}
  if (audioEl.setSinkId) audioEl.setSinkId(AUDIO.cfg.uscita || "").catch(() => {});
  if (era) { chiamataPrima = null; add("system", "📞 Chiamata terminata."); if (eraAI) webSend({ type: "chiamata_fine" }); }
}

/* ---------- pagina ---------- */
function impDialogoPag(c) {
  const lab = typeof labOn === "function" && labOn(); if (!lab) DG.tab = "testo";
  c.innerHTML = `<h3>🎓 Scuola</h3><div class="avhelp">Qui decidi tu: scegli un argomento e un'altra IA fa lezione ad Alisa, poi le dà un voto. Quello che impara arriva come <b>proposta da approvare</b>, niente cambia da solo. <b>Non è il Sogno REM:</b> quello è di notte, da sola, e lavora su ciò che sa già; la Scuola è quando vuoi tu e le insegna cose nuove.</div>
    <div class="dg-tabs">${(lab ? [["testo", "🎓 Scuola"], ["voce", "📞 Audio-chiamata"], ["claude", "🛠 Migliora Alisa con Claude"]] : []).map(([k, t]) => `<button data-t="${k}" class="${DG.tab === k ? "on" : ""}">${t}</button>`).join("")}</div><div id="dg-corpo"></div>`;
  c.querySelectorAll(".dg-tabs button").forEach(b => b.onclick = () => { DG.tab = b.dataset.t; clearTimeout(DG.t); impDialogoPag(c); });
  ({ testo: dgTesto, voce: dgVoce, claude: dgClaude })[DG.tab]($("dg-corpo"));
}

/* ---------- 1) Scuola ---------- */
function dgDiff(t) { return `<div class="dg-diff">${String(t || "").split("\n").map(r => `<div class="${r.startsWith("+") && !r.startsWith("+++") ? "p" : r.startsWith("-") && !r.startsWith("---") ? "m" : r.startsWith("@@") ? "h" : ""}">${esc(r)}</div>`).join("")}</div>`; }

function dgEsiti(d, lettura) {   // bolle, riassunto, voti, lezioni e modifiche di una lezione (in corso, finita o passata)
  const bolle = (d.trascrizione || []).map(t => `<div class="dg-b ${t.chi}${t.verifica ? " ver" : ""}"><b>${t.chi === "alisa" ? "Alisa" : esc(t.maestro || "Maestro")}${t.verifica ? " · verifica" : ""}</b>${esc(t.testo)}</div>`).join("");
  return (bolle ? `<div class="dg-card"><h5>💬 La lezione</h5><div class="dg-log" id="dg-log">${bolle}</div></div>` : "") +
    ((d.riassunti || []).length ? `<div class="dg-card"><h5>🧠 Cosa ha capito Alisa</h5>${d.riassunti.map(r => `<div style="margin:6px 0"><small style="color:var(--muted)">Da ${esc(r.maestro)}</small><div style="white-space:pre-wrap;font-size:14px;line-height:1.5">${esc(r.testo)}</div></div>`).join("")}</div>` : "") +
    ((d.voti || []).length ? `<div class="dg-card"><h5>📝 Voto alla verifica</h5><div class="dg-voti">${d.voti.map(v => `<div class="dg-voto"><b>${v.voto}/10</b><small>${esc(v.maestro)}</small></div>`).join("")}</div><p class="dg-hint">È il voto che il maestro ha dato quando Alisa ha provato ad applicare ciò che aveva imparato.</p></div>` : "") +
    ((d.lezioni || []).length ? `<div class="dg-card"><h5>📚 Lezioni imparate</h5><ul>${d.lezioni.map(l => `<li>${esc(l)}</li>`).join("")}</ul><p class="dg-hint">${d.proposte ? `${d.proposte} sono in coda in <a href="#" id="dg-rb">Rebrain</a>: le applichi solo se le approvi.` : "Nessuna nuova in coda (erano già note)."}</p></div>` : "") +
    ((d.modifiche || []).length ? `<div class="dg-card"><h5>🛠 Modifiche proposte al suo codice</h5>${d.modifiche.map(m => `<div class="dg-mod" data-id="${esc(m.id)}" style="margin:8px 0"><b>${esc(m.file)}</b><span class="dg-tag">${esc(m.stato)}</span><div class="dg-hint">${esc(m.motivo)}</div>${dgDiff(m.diff)}${!lettura && m.stato === "da approvare" ? `<div class="dg-az"><button class="pri" data-op="applica">✓ Applica (con copia di sicurezza)</button><button class="no" data-op="scarta">✕ Scarta</button></div>` : ""}${!lettura && m.stato === "applicata" ? `<div class="dg-hint">Applicata. Diventa attiva al prossimo riavvio; l'originale è in dati/backup_codice.</div>` : ""}</div>`).join("")}</div>` : "") +
    ((d.avvisi || []).length ? `<div class="dg-card"><h5>⚠ Avvisi</h5><ul>${d.avvisi.map(a => `<li>${esc(a)}</li>`).join("")}</ul></div>` : "");
}

async function dgTesto(c) {
  const q = "?" + authQ() + adminQ(), post = b => fetch("/api/dialogo" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(r => r.json());
  let d, st; try { [d, st] = await Promise.all([fetch("/api/dialogo" + q).then(r => r.json()), fetch("/api/dialogo/storico" + q).then(r => r.json()).catch(() => ({ lezioni: [] }))]); }
  catch (_) { c.innerHTML = '<div class="avhelp">Non riesco a leggere lo stato (serve l\'accesso da amministratore).</div>'; return; }
  const corso = d.stato === "in corso", maestri = d.maestri || [], storico = st.lezioni || [];
  if (!DG.scelti) DG.scelti = maestri.slice(0, 1).map(m => m.id);
  const stima = () => { const nm = Math.max(1, DG.scelti.length); const min = Math.round(nm * (DG.n * 0.7 + 1.5 + (DG.cod ? 1 : 0)) + (DG.imp ? 0.5 : 0)); return `Alisa farà <b>${DG.n} scambi</b> con <b>${nm} maestr${nm > 1 ? "i" : "o"}</b>${DG.esa ? ", poi la verifica" : ""}${DG.cod ? " e proporrà una modifica al codice" : ""}. Tempo indicativo: <b>circa ${min} minut${min === 1 ? "o" : "i"}</b>${DG.scelti.includes("manuale") ? " (più quello che ci metti a incollare le risposte)" : ""}.`; };

  /* colonna sinistra: la preparazione (o il riepilogo mentre la lezione è in corso) */
  const sinistra = corso ? `<div class="dg-sec"><h5>Lezione in corso</h5><div style="font-size:14px;line-height:1.5"><b>Argomento</b><br>${esc(d.obiettivo)}<br><br><b>Maestri</b><br>${esc((d.maestri_nomi || []).join(", ") || "…")}</div><div class="dg-az"><button class="no" id="dg-stop">■ Ferma la lezione</button></div><p class="dg-hint">Puoi anche lasciare questa pagina: la lezione continua da sola e la ritrovi qui.</p></div>` :
    `<div class="dg-sec"><h5><i>1</i> Chi insegna</h5><div class="dg-maestri" id="dg-mae">${maestri.map(m => `<label class="dg-m ${DG.scelti.includes(m.id) ? "on" : ""}"><input type="checkbox" value="${esc(m.id)}" ${DG.scelti.includes(m.id) ? "checked" : ""}><b>${esc(m.nome)}<span class="dg-bd">${({ configurata: "GIÀ COLLEGATA", chiave: "CHIAVE TROVATA", abbonamento: "ABBONAMENTO", "a mano": "A MANO" })[m.tipo] || ""}</span>${m.gratis && m.tipo !== "a mano" ? `<span class="dg-bd">GRATIS CON LIMITI</span>` : ""}</b><small>${esc(m.nota || "")}</small></label>`).join("")}</div><p class="dg-hint">Scegline fino a 3: ognuno fa la sua lezione. A chi non è «a mano» arriva solo ciò che dice Alisa, con i dati personali già oscurati. Per aggiungere altre IA: Impostazioni → Claude e servizi esterni.</p></div>
    <div class="dg-sec"><h5><i>2</i> Di cosa parlano</h5><textarea id="dg-ob" maxlength="300" placeholder="Scrivi l'argomento in una frase…">${esc(DG.ob)}</textarea><div class="dg-chips">${(d.argomenti || []).map((a, i) => `<button class="dg-chip" data-a="${i}">${esc(a.length > 70 ? a.slice(0, 68) + "…" : a)}</button>`).join("")}</div><p class="dg-hint">Tocca un suggerimento per usarlo, oppure scrivi il tuo.</p></div>
    <div class="dg-sec"><h5><i>3</i> Quanto dura e come studia</h5><div class="dg-seg" id="dg-dur">${DG_DURATE.map(([n, t, s]) => `<button data-n="${n}" class="${DG.n === n ? "on" : ""}">${t}<small>${s}</small></button>`).join("")}</div>
      <div style="margin-top:8px"><label class="dg-opt"><input type="checkbox" id="dg-imp" ${DG.imp ? "checked" : ""}><b>Impara</b><small>Alla fine estrae le lezioni utili e te le propone da approvare. Non cambia nulla finché non le approvi.</small></label>
      <label class="dg-opt"><input type="checkbox" id="dg-esa" ${DG.esa ? "checked" : ""}><b>Verifica finale</b><small>Alisa prova a usare ciò che ha imparato in un caso concreto e il maestro la corregge dandole un voto.</small></label>
      <label class="dg-opt"><input type="checkbox" id="dg-cod" ${DG.cod ? "checked" : ""}><b>Può migliorare il suo codice</b><small>Dà al maestro un pezzo del proprio sorgente (circa 100 righe) e riceve UNA modifica proposta. La applichi tu, con copia di sicurezza.</small></label>
      <div class="dg-cod" id="dg-codbox" style="display:${DG.cod ? "grid" : "none"}"><input type="text" id="dg-file" list="dg-files" placeholder="File da migliorare (es. alisai/brain.py)" value="${esc(DG.file)}"><datalist id="dg-files">${(d.file_consigliati || []).map(f => `<option value="${esc(f)}">`).join("")}</datalist><input type="text" id="dg-par" placeholder="Funzione o parola da cercare (facoltativo)" value="${esc(DG.parola)}"></div></div></div>
    <div class="dg-sec"><h5><i>4</i> Inizia</h5><button class="dg-go" id="dg-go" ${maestri.length ? "" : "disabled"}>🎓 Inizia la lezione</button><div class="dg-sum" id="dg-sum">${stima()}</div><div class="dg-msg" id="dg-msg"></div></div>`;

  /* colonna destra: cosa succede / l'esito / una lezione passata */
  let vista = d, lettura = false, intest = "";
  if (!corso && DG.vista) { try { vista = await (await fetch("/api/dialogo/storico" + q + "&id=" + encodeURIComponent(DG.vista))).json(); lettura = true; intest = `<div class="dg-az" style="margin:0 0 10px"><button id="dg-chiudi-v">← Torna alla lezione più recente</button><button class="pri" id="dg-riusa">Rifai questa lezione</button></div>`; } catch (_) { DG.vista = null; vista = d; } }
  const haDati = vista.stato && vista.stato !== "nessuno";
  const pct = vista.prog && vista.prog.tot ? Math.round(100 * vista.prog.fatto / vista.prog.tot) : (vista.stato === "finito" ? 100 : 0);
  const testa = haDati ? `<div class="dg-card"><div class="dg-stato"><span class="dg-badge ${esc(vista.stato)}">${({ "in corso": "in corso", finito: "finita", fermato: "fermata", errore: "errore" })[vista.stato] || esc(vista.stato)}</span><b>${esc(vista.obiettivo || "")}</b></div>
      <div class="dg-hint">Maestri: ${esc((vista.maestri_nomi || []).join(", ") || "—")} · ${dgOra(vista.inizio)}${vista.errore ? ` · <span style="color:#ff9a7a">${esc(vista.errore)}</span>` : ""}</div>
      ${vista.stato === "in corso" ? `<div class="dg-barra"><i style="width:${pct}%"></i></div><div class="dg-fase">${pct}% · ${esc(vista.fase || "…")} <span class="pun">●</span></div>` : ""}</div>` : "";
  const attesa = vista.attesa && corso ? `<div class="dg-attesa"><b>✋ Alisa aspetta la risposta del maestro</b><p class="dg-hint">1) Copia la domanda. 2) Portala all'IA che vuoi (chat, app…). 3) Incolla qui sotto la sua risposta e premi Invia. I dati personali sono già oscurati.</p><pre id="dg-dom">${esc(vista.attesa.domanda)}</pre><div class="dg-az"><button id="dg-copia-d">📋 Copia la domanda</button></div><textarea id="dg-risp" placeholder="Incolla qui la risposta dell'IA…"></textarea><div class="dg-az"><button class="pri" id="dg-invia">Invia la risposta</button></div></div>` : "";
  const vuoto = !haDati ? `<div class="dg-vuoto">🎓<br><b>Nessuna lezione ancora.</b><br>Scegli i maestri e l'argomento a sinistra e premi «Inizia la lezione»:<br>qui vedrai la conversazione, cosa ha capito Alisa, il voto, le lezioni e le eventuali modifiche al suo codice.</div>` : "";
  const stor = !corso && storico.length ? `<div class="dg-card"><h5>🕘 Lezioni passate</h5><div class="dg-stor">${storico.map(s => `<button data-id="${esc(s.id)}" class="${DG.vista === s.id ? "on" : ""}">${esc(s.obiettivo.length > 80 ? s.obiettivo.slice(0, 78) + "…" : s.obiettivo)}<small>${dgOra(s.quando)} · ${esc((s.maestri || []).join(", ") || "—")} · ${s.scambi} battute${(s.voti || []).length ? ` · voto ${s.voti.map(v => v.voto).join("/")}` : ""}${s.lezioni ? ` · ${s.lezioni} lezioni` : ""}${s.modifiche ? ` · ${s.modifiche} modifiche` : ""}</small></button>`).join("")}</div></div>` : "";
  c.innerHTML = `<div class="dg-grid"><div class="dg-col">${sinistra}</div><div class="dg-col">${intest}${attesa}${testa}${vuoto}${haDati ? dgEsiti(vista, lettura) : ""}${stor}</div></div>`;

  /* azioni */
  const log = $("dg-log"); if (log) log.scrollTop = log.scrollHeight;
  const agg = () => { const s = $("dg-sum"); if (s) s.innerHTML = stima(); };
  c.querySelectorAll("#dg-mae input").forEach(i => i.onchange = () => { DG.scelti = [...c.querySelectorAll("#dg-mae input:checked")].map(x => x.value).slice(0, 3); if (c.querySelectorAll("#dg-mae input:checked").length > 3) i.checked = false; c.querySelectorAll(".dg-m").forEach(l => l.classList.toggle("on", l.querySelector("input").checked)); agg(); });
  const ob = $("dg-ob"); if (ob) ob.oninput = () => { DG.ob = ob.value; };
  c.querySelectorAll(".dg-chip").forEach(b => b.onclick = () => { DG.ob = d.argomenti[+b.dataset.a]; $("dg-ob").value = DG.ob; });
  c.querySelectorAll("#dg-dur button").forEach(b => b.onclick = () => { DG.n = +b.dataset.n; c.querySelectorAll("#dg-dur button").forEach(x => x.classList.toggle("on", x === b)); agg(); });
  [["dg-imp", "imp"], ["dg-esa", "esa"], ["dg-cod", "cod"]].forEach(([id, k]) => { const e = $(id); if (e) e.onchange = () => { DG[k] = e.checked; if (k === "cod") $("dg-codbox").style.display = e.checked ? "grid" : "none"; agg(); }; });
  const fi = $("dg-file"); if (fi) { fi.oninput = () => { DG.file = fi.value; }; $("dg-par").oninput = e => { DG.parola = e.target.value; }; }
  const go = $("dg-go"); if (go) go.onclick = async () => {
    const msg = $("dg-msg"); msg.textContent = "";
    if (!DG.scelti.length) { msg.textContent = "Scegli almeno un maestro (punto 1)."; return; }
    if ((DG.ob || "").trim().length < 8) { msg.textContent = "Scrivi di cosa devono parlare, almeno una frase (punto 2)."; $("dg-ob").focus(); return; }
    if (DG.cod && !(DG.file || "").trim()) { msg.textContent = "Per migliorare il codice indica il file (punto 3)."; return; }
    go.disabled = true; go.textContent = "Avvio…";
    const r = await post({ azione: "avvia", maestri: DG.scelti, obiettivo: DG.ob, scambi: DG.n, impara: DG.imp, esame: DG.esa, codice: { attivo: DG.cod, file: DG.file, parola: DG.parola } });
    if (!r.ok) { msg.textContent = r.errore || "Non parte."; go.disabled = false; go.textContent = "🎓 Inizia la lezione"; return; }
    DG.vista = null; dgTesto(c); };
  const sp = $("dg-stop"); if (sp) sp.onclick = () => { sp.disabled = true; sp.textContent = "Fermo…"; post({ azione: "ferma" }); };
  const cd = $("dg-copia-d"); if (cd) cd.onclick = async () => { try { await navigator.clipboard.writeText($("dg-dom").textContent); cd.textContent = "✓ Copiata"; } catch (_) { cd.textContent = "Selezionala e premi Ctrl+C"; } };
  const iv = $("dg-invia"); if (iv) iv.onclick = async () => { const r = await post({ azione: "rispondi", testo: $("dg-risp").value }); if (!r.ok) { alert(r.errore || "Non inviata."); return; } dgTesto(c); };
  c.querySelectorAll(".dg-stor button").forEach(b => b.onclick = () => { DG.vista = b.dataset.id; dgTesto(c); });
  const cv = $("dg-chiudi-v"); if (cv) cv.onclick = () => { DG.vista = null; dgTesto(c); };
  const ru = $("dg-riusa"); if (ru) ru.onclick = () => { DG.ob = vista.obiettivo || ""; DG.vista = null; dgTesto(c); };
  c.querySelectorAll(".dg-mod [data-op]").forEach(b => b.onclick = async () => { const id = b.closest(".dg-mod").dataset.id;
    if (b.dataset.op === "applica" && !confirm("Applicare questa modifica al codice di Alisa? L'originale viene conservato e diventa attiva al prossimo riavvio.")) return;
    const r = await post({ azione: "codice", id, op: b.dataset.op }); if (r.msg) alert(r.msg); dgTesto(c); });
  const rb = $("dg-rb"); if (rb) rb.onclick = e => { e.preventDefault(); rvApri(); };
  if (corso) { const giro = () => { const ta = $("dg-risp"); if (ta && ta.value) { DG.t = setTimeout(giro, 2000); return; }   // sto scrivendo la risposta: non ridisegno
      if (IMP.sez === "Dialogo con altre IA" && DG.tab === "testo" && c.isConnected) dgTesto(c); }; DG.t = setTimeout(giro, 2000); }
}

/* ---------- 2) Audio-chiamata guidata ---------- */
function dgTono() {   // un breve «bip» per provare l'uscita audio
  const sr = 8000, n = Math.round(sr * 0.6), b = new Uint8Array(44 + n * 2), v = new DataView(b.buffer), w = (o, s) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.sin(2 * Math.PI * 660 * i / sr) * 9000 * Math.min(1, i / 400, (n - i) / 400), true);
  let bin = ""; b.forEach(x => bin += String.fromCharCode(x)); return "data:audio/wav;base64," + btoa(bin);
}
async function dgMisura(stream, barra, ms) {   // livello massimo che arriva da un flusso audio, con barra in diretta
  const ac = new AudioContext(), an = ac.createAnalyser(), buf = new Uint8Array(256); ac.createMediaStreamSource(new MediaStream(stream.getAudioTracks())).connect(an);
  let max = 0; const t0 = Date.now();
  await new Promise(res => { const i = setInterval(() => { an.getByteTimeDomainData(buf); const v = Math.max(...buf.map(x => Math.abs(x - 128))) / 128; max = Math.max(max, v); if (barra) barra.style.width = Math.min(100, v * 160) + "%"; if (Date.now() - t0 > ms) { clearInterval(i); res(); } }, 60); });
  ac.close(); return max;
}
async function dgVoce(c) {
  let uscite = []; try { uscite = (await navigator.mediaDevices.enumerateDevices()).filter(x => x.kind === "audiooutput"); } catch (_) {}
  const att = chiamataAttiva(), sp = !!audioEl.setSinkId, schermo = DG.sorg === "schermo";
  c.innerHTML = `<div class="dg-sec"><h5>${att ? "📞 Chiamata in corso" : "Come vuoi farla?"}</h5>
      ${att ? `<div class="dg-esito ok">Alisa ascolta e risponde da sola. Tutto quello che dite compare anche nella chat.</div><div class="dg-az"><button class="no" id="dg-fine">■ Termina la chiamata</button></div>` : `<div class="dg-due">
      <div class="dg-modo ${schermo ? "on" : ""}" data-m="schermo"><b>🎧 Con cavo virtuale (consigliata)</b><small>L'altra IA gira in una scheda del browser; Alisa ne ascolta l'audio e parla su un cavo virtuale (es. VB-Cable). Pulita, senza rumori né echi.</small></div>
      <div class="dg-modo ${schermo ? "" : "on"}" data-m="mic"><b>🔊 Acustica (senza cavi)</b><small>L'altra IA è su un telefono (o un altro dispositivo) vicino al PC: Alisa la sente dal microfono e parla dagli altoparlanti. Serve un ambiente silenzioso.</small></div></div>`}
      <p class="dg-hint">Durante la chiamata Alisa usa il profilo scelto (di partenza «Un'altra IA»): nessuno strumento, nessun comando eseguito, nessun dato di casa; il tuo modo non cambia. Risponde quando l'altra IA smette di parlare (circa 1 secondo di silenzio).</p></div>
    ${att ? "" : `<div class="dg-sec"><h5><i>1</i> Alisa ascolta</h5><div style="font-size:14px">${schermo ? "L'audio di una <b>scheda del browser</b> (o dello schermo)." : "Il <b>microfono</b> del computer."}</div><div class="dg-az"><button id="dg-chk">🎙 Controlla che sentiamo l'altra IA</button></div><div class="dg-livello"><i id="dg-liv"></i></div><div class="dg-esito" id="dg-chk-e"></div>
      <p class="dg-hint">${schermo ? "Il browser ti chiede quale scheda condividere: scegli quella dell'altra IA e spunta «Condividi audio». Poi fai parlare l'altra IA per un attimo: la barra deve muoversi." : "Fai parlare l'altra IA per qualche secondo: la barra deve muoversi."}</p></div>
    <div class="dg-sec"><h5><i>2</i> Alisa parla</h5><select id="dg-out" ${sp ? "" : "disabled"}><option value="">Altoparlanti predefiniti</option>${uscite.map(u => `<option value="${esc(u.deviceId)}" ${DG.out === u.deviceId ? "selected" : ""}>${esc(u.label || "Uscita audio")}</option>`).join("")}</select>
      <div class="dg-az"><button id="dg-tono" ${sp ? "" : "disabled"}>🔔 Prova l'uscita</button></div><div class="dg-esito" id="dg-tono-e"></div>
      <p class="dg-hint">${sp ? (schermo ? "Scegli «CABLE Input» (il cavo virtuale) e, nell'app dell'altra IA, scegli «CABLE Output» come microfono. Poi premi «Prova l'uscita»: l'altra IA deve sentire il bip." : "Lascia gli altoparlanti: l'altra IA ti sentirà dall'aria.") : "Questo browser non permette di scegliere l'uscita: la voce uscirà dagli altoparlanti."}</p></div>
    <div class="dg-sec"><h5><i>3</i> Avvia</h5><button class="dg-go" id="dg-via">📞 Avvia la chiamata</button><div class="dg-msg" id="dg-msg"></div></div>
    <details class="imp-det"><summary>Non funziona? Controlla qui</summary><ul style="margin:8px 0 8px 18px;line-height:1.6"><li>Se la barra non si muove: l'altra IA non sta parlando, oppure hai condiviso la scheda sbagliata o senza audio.</li><li>Se Alisa risponde a sé stessa: usa le cuffie o il cavo virtuale.</li><li>Se non riconosce le parole: abbassa il volume dell'altra IA o avvicina il microfono.</li><li>Il microfono funziona solo su indirizzi sicuri (HTTPS o localhost).</li></ul></details>`}`;
  const fine = $("dg-fine"); if (fine) fine.onclick = () => { chiamataFerma(); dgVoce(c); };
  c.querySelectorAll(".dg-modo").forEach(m => m.onclick = () => { DG.sorg = m.dataset.m; dgVoce(c); });
  const out = $("dg-out"); if (out) out.onchange = () => { DG.out = out.value; };
  const chk = $("dg-chk"); if (chk) chk.onclick = async () => { const e = $("dg-chk-e"); e.className = "dg-esito"; e.textContent = "Controllo… fai parlare l'altra IA."; chk.disabled = true;
    try { let s;
      if (schermo) { if (DG.pre) DG.pre.getTracks().forEach(t => t.stop()); s = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true }); if (!s.getAudioTracks().length) { s.getTracks().forEach(t => t.stop()); throw new Error("Hai condiviso senza audio: spunta «Condividi audio»."); } s.getVideoTracks().forEach(t => { t.enabled = false; }); DG.pre = s; }
      else s = await navigator.mediaDevices.getUserMedia({ audio: true });
      const m = await dgMisura(s, $("dg-liv"), 5000); if (!schermo) s.getTracks().forEach(t => t.stop());
      e.className = "dg-esito " + (m > 0.05 ? "ok" : "no"); e.textContent = m > 0.05 ? "✓ Sento l'audio: l'ascolto è pronto." : "✗ Non sento niente. Controlla che l'altra IA stia parlando e che la scheda o il microfono siano quelli giusti."; }
    catch (err) { e.className = "dg-esito no"; e.textContent = "✗ " + (err.message || "Non riesco ad ascoltare."); } chk.disabled = false; };
  const tono = $("dg-tono"); if (tono) tono.onclick = async () => { const e = $("dg-tono-e"); try { if (audioEl.setSinkId) await audioEl.setSinkId(DG.out || ""); audioEl.src = dgTono(); await audioEl.play(); e.className = "dg-esito ok"; e.textContent = "✓ Bip inviato a: " + ((out.options[out.selectedIndex] || {}).text || "uscita"); } catch (_) { e.className = "dg-esito no"; e.textContent = "✗ Non riesco a usare quell'uscita."; } };
  const via = $("dg-via"); if (via) via.onclick = async () => { const m = $("dg-msg"); m.textContent = "Avvio…"; try { await chiamataAvvia({ sorgente: DG.sorg, uscita: DG.out }); dgVoce(c); } catch (e) { m.textContent = e.message || "Non riuscito."; } };
}

/* ---------- 3) Migliorare Alisa con Claude ---------- */
async function dgClaude(c) {
  c.innerHTML = `<div class="avhelp">Per migliorare Alisa insieme a Claude (o a un'altra IA di sviluppo come Claude Code) servono due cose: un <b>rapporto</b> su come sta adesso e un <b>collegamento</b> perché possa guardare i suoi strumenti e il suo codice.</div>
    <div class="dg-sec"><h5><i>1</i> Il rapporto</h5><p class="dg-hint" style="margin:0 0 8px">Stato, schede, strumenti ed errori recenti. Senza segreti e con i dati personali oscurati: puoi incollarlo in una chat con Claude.</p><div class="dg-az"><button class="pri" id="dg-rap">📋 Prepara il rapporto</button><button id="dg-copia" disabled>Copia</button><button id="dg-scarica" disabled>Scarica .md</button></div><div class="dg-esito" id="dg-msg"></div><textarea class="dg-pre" id="dg-txt" readonly placeholder="Il rapporto apparirà qui."></textarea></div>
    <div class="dg-sec"><h5><i>2</i> Il collegamento (facoltativo)</h5><ol style="margin:0 0 0 18px;line-height:1.7;font-size:14px"><li>Impostazioni → Avanzate → <a href="#" id="dg-mcp">MCP</a>: accendi «Alisa come server».</li><li>Nel terminale di Claude Code: <code>claude mcp add --transport http alisai http://INDIRIZZO-DI-ALISA/mcp --header "Authorization: Bearer LA-TUA-CHIAVE"</code> (la chiave è quella di accesso ad AlisAI).</li><li>Chiedigli: «leggi il rapporto e migliora Alisa».</li></ol><p class="dg-hint">Vedrà gli strumenti <code>sorgente_*</code>: legge e propone modifiche al codice, ma ogni modifica resta una proposta che applichi tu.</p></div>`;
  const q = "?" + authQ() + adminQ();
  $("dg-rap").onclick = async () => { $("dg-msg").className = "dg-esito"; $("dg-msg").textContent = "Preparo…"; try { const r = await (await fetch("/api/rapporto" + q)).json(); $("dg-txt").value = r.testo; $("dg-copia").disabled = $("dg-scarica").disabled = false; $("dg-msg").className = "dg-esito ok"; $("dg-msg").textContent = "✓ Pronto"; } catch (_) { $("dg-msg").className = "dg-esito no"; $("dg-msg").textContent = "Non riuscito."; } };
  $("dg-copia").onclick = async () => { try { await navigator.clipboard.writeText($("dg-txt").value); $("dg-msg").className = "dg-esito ok"; $("dg-msg").textContent = "✓ Copiato"; } catch (_) { $("dg-txt").select(); $("dg-msg").textContent = "Selezionato: premi Ctrl+C"; } };
  $("dg-scarica").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([$("dg-txt").value], { type: "text/markdown" })); a.download = "rapporto_alisai.md"; a.click(); };
  $("dg-mcp").onclick = e => { e.preventDefault(); IMP.sez = "MCP"; impDisegna(); };
}

/* ---------- «Parla con un'altra IA»: un solo pulsante, già preimpostato (profilo altra IA, microfono e altoparlanti, Alisa risponde da sola) ---------- */
async function impParlaPag(c) {
  const att = chiamataAttiva(), val = (IMP.dati && IMP.dati.valori) || {}, prof = val["chiamata.tasto"] || store.get("chiamata_tasto") || "altra_ia";
  const nomi = { io: "Io (il proprietario)", altra_ia: "Un'altra IA", ospiti: "Persone ospiti" };
  c.innerHTML = `<h3>📞 Parla con un'altra IA</h3>
    <div class="avhelp" style="line-height:1.6">Metti l'altra IA (Gemini, ChatGPT…) su un telefono o su un altro dispositivo vicino al PC, premi il pulsante e falla parlare: Alisa la ascolta dal microfono e risponde a voce, da sola, finché non termini la chiamata.
      È già tutto impostato: profilo <b>${esc(nomi[prof] || prof)}</b>, risposte brevi, niente ragionamento lento, niente ripetizioni, solo strumenti di lettura, e quello che l'altra IA consiglia diventa una <b>proposta</b> da approvare (mai un ricordo da solo).</div>
<div class="dg-sec"><h5>Come funziona</h5><ol style="margin:4px 0 0 18px;line-height:1.6"><li><b>Scegli con chi parli in questa chiamata</b> (qui sotto: di solito «Un'altra IA»): il profilo regola da solo risposte, strumenti e apprendimento, <u>solo per la durata della chiamata</u>.</li><li><b>Premi il tasto 📞 AI</b> in alto nella barra (oppure «Avvia» qui sotto). Se invece premi solo l'auto-microfono e parli tu, Alisa sa che sei tu e usa il profilo «Io»: nessuna restrizione.</li><li><b>Metti l'altra IA</b> (telefono o altro dispositivo) vicino al microfono, oppure scegli sotto il microfono e l'uscita della chiamata. Con un mixer come il RODECaster manda ad Alisa un canale che porta <u>solo il telefono</u>, senza il tuo microfono: con il profilo «Un'altra IA» anche la tua voce verrebbe trattata come quella dell'altra IA.</li><li><b>Alisa risponde da sola, a voce.</b> Per finire premi di nuovo il tasto.</li></ol></div>
        <div class="dg-sec"><h5>Obiettivo e apprendimento</h5>
      <label>Obiettivo della chiamata: Alisa guida con una domanda per volta</label>
      <select id="pa-ob">${PA_OB.map(([k, n]) => `<option value="${k}" ${k === (val["chiamata.obiettivo"] || "rispondere_meglio") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
      <input id="pa-obl" type="text" maxlength="200" placeholder="Obiettivo libero (facoltativo)" value="${esc(val["chiamata.obiettivo_libero"] || "")}" style="width:100%;box-sizing:border-box;margin:6px 0">
      <label>Apprendimento in chiamata</label>
      <select id="pa-appr">${PA_APPR.map(([k, n]) => `<option value="${k}" ${k === (val["chiamata.apprendimento"] || "profilo") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
      <p class="dg-hint">«Automatico con prova»: un consiglio dell'altra IA su tono, stile o modo di conversare diventa una regola che Alisa applica da sola solo se è breve, non ha niente di sospetto e la Palestra dice che non peggiora nessuna prova (massimo 3 per chiamata, 6 al giorno). Ogni regola si può annullare qui sotto. Tutto il resto arriva come proposta in «Cosa aspetta te».</p></div>
    <div class="dg-sec"><h5>Imparato dalle chiamate</h5><div id="pa-imp" class="dg-hint">Carico…</div></div>
    <div class="dg-sec"><h5>Ascolto in chiamata</h5>
      <label>Pausa di silenzio prima che Alisa risponda: <b id="pa-pausa-v">${(AUDIO.cfg.pausaChiamata || 2.8).toFixed(1)} s</b></label>
      <input id="pa-pausa" type="range" min="1.2" max="6" step="0.2" value="${AUDIO.cfg.pausaChiamata || 2.8}" style="width:100%">
      <p class="dg-hint">In chiamata l'altra IA fa frasi lunghe e pause di riflessione: più alto è il valore, più Alisa aspetta prima di considerare finita la frase (e non la interrompe a metà). Fuori chiamata vale la pausa normale di Voce → Audio.</p></div>
    <div class="dg-sec"><h5>Dispositivi audio della chiamata</h5><div id="pa-dev"></div></div>
    <div class="dg-sec">${att ? `<div class="dg-esito ok">📞 Chiamata in corso: Alisa ascolta e risponde da sola. Tutto compare anche nella chat.</div><div class="dg-az"><button class="no" id="pa-fine">■ Termina la chiamata</button></div>`
      : `<div class="dg-az"><button class="dg-go" id="pa-via">📞 Avvia la conversazione con un'altra IA</button></div><div class="dg-msg" id="pa-msg"></div>`}
      <label style="display:block;margin-top:12px">Con chi parlo in questa chiamata: <select id="pa-con">${Object.entries(nomi).map(([k, n]) => `<option value="${k}" ${k === prof ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label>
      <p class="dg-hint">Le altre scelte (ragionamento, lunghezza delle risposte, strumenti, apprendimento, auto-modifica) sono in Voce → Chiamata, con «Sviluppatore» acceso. Per l'audio pulito con cavo virtuale usa Scuola → Audio-chiamata.</p></div>`;
  chDevPannello($("pa-dev"), true);
  const pz = $("pa-pausa"); if (pz) pz.oninput = () => { AUDIO.cfg.pausaChiamata = +pz.value; AUDIO.salva(); $("pa-pausa-v").textContent = (+pz.value).toFixed(1) + " s"; };
  for (const [id, k] of [["pa-ob", "chiamata.obiettivo"], ["pa-appr", "chiamata.apprendimento"]]) { const e = $(id); if (e) e.onchange = async () => { try { await CH_POST({ [k]: e.value }); if (IMP.dati && IMP.dati.valori) IMP.dati.valori[k] = e.value; } catch (_) {} }; }
  const obl = $("pa-obl"); if (obl) obl.onchange = async () => { try { await CH_POST({ "chiamata.obiettivo_libero": obl.value }); if (IMP.dati && IMP.dati.valori) IMP.dati.valori["chiamata.obiettivo_libero"] = obl.value; } catch (_) {} };
  paImparato($("pa-imp"));
  try { fetch("/api/attese?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "letto", tipo: "chiamata" }) }); } catch (_) {}   // il riepilogo l'hai visto
  const con = $("pa-con"); if (con) con.onchange = async () => {
    try { await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori: { "chiamata.tasto": con.value }, segreti: {} }) }); IMP.dati.valori["chiamata.con"] = con.value; } catch (_) {} impParlaPag(c); };
  const fine = $("pa-fine"); if (fine) fine.onclick = () => { chiamataFerma(); impParlaPag(c); };
  const via = $("pa-via"); if (via) via.onclick = async () => {
    const m = $("pa-msg"); m.textContent = "Avvio…";
    try { await chiamataAIAvvia(con ? con.value : undefined); impParlaPag(c); }
    catch (e) { m.className = "dg-msg no"; m.textContent = "✗ " + (e.message || "Non riesco ad avviare la chiamata (serve il permesso del microfono)."); } };
}

/* ---------- tasto «AI» (cornetta) in barra: un clic avvia/termina la chiamata con il profilo scelto in Impostazioni ---------- */
const CH_NOMI = { io: "Io", altra_ia: "Un'altra IA", ospiti: "Ospiti" };
const CH_POST = valori => fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori, segreti: {} }) });
const chProfilo = () => (window.IMP && IMP.dati && IMP.dati.valori && IMP.dati.valori["chiamata.tasto"]) || store.get("chiamata_tasto") || "altra_ia";   // profilo che il tasto applica alla chiamata che avvia
async function chProfiloSet(p) { store.set("chiamata_tasto", p); if (window.IMP && IMP.dati && IMP.dati.valori) IMP.dati.valori["chiamata.tasto"] = p; try { await CH_POST({ "chiamata.tasto": p }); } catch (_) {} aiSpia(); }
async function chiamataAIAvvia(profilo) {   // la stessa funzione per il tasto in barra, il menu del nome e la pagina «Parla con un'altra IA»
  const p = profilo || chProfilo(); store.set("chiamata_tasto", p);
  await chiamataAvvia({ sorgente: "mic", uscita: "", profilo: p }); aiSpia();
}
async function chiamataAI() {
  if (chiamataAttiva()) { chiamataFerma(); aiSpia(); return; }
  try { await chiamataAIAvvia(); } catch (e) { add("system", "📞 Non riesco ad avviare la chiamata: " + (e.message || "serve il permesso del microfono.")); }
  aiSpia();
}
function aiSpia() {
  { const a = $("ai-btn"); if (a && !a.dataset.t0) a.dataset.t0 = a.title; }
  const on = chiamataAttiva(), p = CH_NOMI[(on_ => on_ ? (window.__chiamataAI || chProfilo()) : chProfilo())(chiamataAttiva())] || "";
  for (const b of [$("ai-btn"), $("mini-ai")]) {
    if (!b) continue; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on ? "true" : "false");
    const sp = b.querySelector("span"); if (sp) sp.textContent = on ? "AI · IN CHIAMATA" : "AI"; const pp = b.querySelector(".ai-p"); if (pp) pp.textContent = on ? "· " + p.toUpperCase() : ""; if (b.id === "ai-btn") b.title = on ? "In chiamata con: " + p + ". Clic per terminare. Clic destro, tocco lungo o ▾ per cambiare con chi parli." : (b.dataset.t0 || (b.dataset.t0 = b.title)).replace("@P", p);
    if (b.id === "mini-ai") b.title = on ? "In chiamata (" + p + "): clic per terminare" : "Chiamata con un'altra IA: clic per avviare";
  }
}
function aiMenu(ev, ancora) {
  ev.preventDefault(); ev.stopPropagation();
  let m = $("ai-menu"); if (!m) { m = document.createElement("div"); m.id = "ai-menu"; document.body.appendChild(m); }
  const p = chProfilo(), on = chiamataAttiva();
  m.innerHTML = `<b>Con chi parlo in QUESTA chiamata</b>${Object.entries(CH_NOMI).map(([k, n]) => `<button data-p="${k}" class="${k === p ? "sel" : ""}">${k === p ? "● " : "○ "}${esc(n)}</button>`).join("")}
    <button data-a="${on ? "ferma" : "avvia"}">${on ? "■ Termina la chiamata" : "📞 Avvia la chiamata"}</button><button data-a="imp">⚙ Impostazioni chiamata</button>
    <label style="display:block;font-size:11px;opacity:.8;margin-top:8px">Obiettivo della chiamata</label><select id="ai-ob">${PA_OB.map(([k, n]) => `<option value="${k}" ${k === (((window.IMP && IMP.dati && IMP.dati.valori) || {})["chiamata.obiettivo"] || store.get("chiamata_ob") || "rispondere_meglio") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
    <label style="display:block;font-size:11px;opacity:.8;margin-top:6px">Apprendimento in chiamata</label><select id="ai-appr">${PA_APPR.map(([k, n]) => `<option value="${k}" ${k === (((window.IMP && IMP.dati && IMP.dati.valori) || {})["chiamata.apprendimento"] || store.get("chiamata_appr") || "profilo") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
    <label style="display:block;font-size:11px;opacity:.8;margin-top:6px">Pausa prima che Alisa risponda: <b id="ai-pz-v">${(AUDIO.cfg.pausaChiamata || 2.8).toFixed(1)} s</b></label><input id="ai-pz" type="range" min="1.2" max="6" step="0.2" value="${AUDIO.cfg.pausaChiamata || 2.8}" style="width:100%">
    <div class="ai-dev" id="ai-dev"></div>
    <small>Vale solo per le chiamate che avvii con questo tasto, poi si torna a «Io». Se premi solo l'auto-microfono e parli tu, Alisa sa che sei tu. Con «Un'altra IA»: risposte brevi, nessuna azione su PC o casa, impara solo ciò che approvi tu.</small>`;
  m.querySelectorAll("[data-p]").forEach(x => x.onclick = async () => { await chProfiloSet(x.dataset.p); m.classList.remove("open"); });
  m.querySelectorAll("[data-a]").forEach(x => x.onclick = () => { m.classList.remove("open"); const a = x.dataset.a; if (a === "imp") impApri("Parla con un'altra IA"); else chiamataAI(); });
  const r = (ancora || ev.currentTarget || $("ai-btn")).getBoundingClientRect(); m.classList.add("open");
  const pos = () => { m.style.left = Math.max(8, Math.min(r.left, innerWidth - m.offsetWidth - 8)) + "px"; m.style.top = Math.max(8, Math.min(r.bottom + 6, innerHeight - m.offsetHeight - 8)) + "px"; };
  const ap = $("ai-appr"); if (ap) ap.onchange = async () => { store.set("chiamata_appr", ap.value); try { await CH_POST({ "chiamata.apprendimento": ap.value }); if (window.IMP && IMP.dati && IMP.dati.valori) IMP.dati.valori["chiamata.apprendimento"] = ap.value; } catch (_) {} };
  const pz = $("ai-pz"); if (pz) pz.oninput = () => { AUDIO.cfg.pausaChiamata = +pz.value; AUDIO.salva(); $("ai-pz-v").textContent = (+pz.value).toFixed(1) + " s"; };
  const ob = $("ai-ob"); if (ob) ob.onchange = async () => { store.set("chiamata_ob", ob.value); try { await CH_POST({ "chiamata.obiettivo": ob.value }); if (window.IMP && IMP.dati && IMP.dati.valori) IMP.dati.valori["chiamata.obiettivo"] = ob.value; } catch (_) {} };
  pos(); chDevPannello($("ai-dev"), false).then(pos);
}
(function aiTasto() {
  const b = $("ai-btn"), mini = $("mini-ai"); if (!b) return;
  let lungo = false, t = null;
  b.onclick = ev => { if (lungo) { lungo = false; return; } if (ev.target.id === "ai-car") return aiMenu(ev, b); chiamataAI(); };
  b.oncontextmenu = ev => aiMenu(ev, b);
  b.addEventListener("pointerdown", ev => { if (ev.pointerType !== "touch") return; lungo = false; t = setTimeout(() => { lungo = true; aiMenu(ev, b); }, 550); });
  ["pointerup", "pointerleave", "pointercancel"].forEach(e => b.addEventListener(e, () => clearTimeout(t)));
  if (mini) mini.onclick = () => chiamataAI();
  document.addEventListener("click", e => { const m = $("ai-menu"); if (m && !m.contains(e.target)) m.classList.remove("open"); });
  setInterval(aiSpia, 1500); aiSpia();
})();

/* ---------- dispositivi audio della chiamata (es. un canale del RODECaster): solo durante la chiamata, poi tutto torna al predefinito ---------- */
const CHDEV = {
  K: "chiamata_dev_v1", attivo: {},
  leggi() { try { return JSON.parse(localStorage.getItem(this.K) || "{}") || {}; } catch (_) { return {}; } },
  scrivi(o) { try { localStorage.setItem(this.K, JSON.stringify(o)); } catch (_) {} },
  async elenco() {
    let l = []; try { l = await navigator.mediaDevices.enumerateDevices(); } catch (_) {}
    const ok = x => x.deviceId !== "default" && x.deviceId !== "communications";   // «Predefinito» lo offriamo noi
    return { ingressi: l.filter(x => x.kind === "audioinput" && ok(x)), uscite: l.filter(x => x.kind === "audiooutput" && ok(x)),
             senzaNomi: l.some(x => (x.kind === "audioinput" || x.kind === "audiooutput") && !x.label) };
  },
  async consenti() { const s = await navigator.mediaDevices.getUserMedia({ audio: true }); s.getTracks().forEach(t => t.stop()); },
  // null = «predefinito di sistema» scelto; undefined = scelto ma non c'è più (le etichette restano, gli id cambiano)
  trova(lista, s) {
    if (!s || !s.id) return null;
    return lista.find(d => d.deviceId === s.id) || lista.find(d => d.label && d.label === s.label) || lista.find(d => d.label && s.label && d.label.slice(0, 18) === s.label.slice(0, 18)) || undefined;
  },
  async applica() {   // all'avvio della chiamata: risolve i dispositivi scelti; se non ci sono lo dice e usa il predefinito
    let el = await this.elenco(); this.attivo = {};
    if (el.senzaNomi && (this.leggi().ingresso || this.leggi().uscita)) { try { await this.consenti(); el = await this.elenco(); } catch (_) {} }
    const s = this.leggi(), avvisi = [];
    for (const [k, lista, nome] of [["ingresso", el.ingressi, "microfono"], ["uscita", el.uscite, "uscita voce"]]) {
      const d = this.trova(lista, s[k]);
      if (d === undefined) avvisi.push(`Il ${nome} scelto («${s[k].label}») non è collegato: uso quello predefinito.`);
      else if (d) { this.attivo[k] = d.deviceId; if (s[k].id !== d.deviceId) { s[k].id = d.deviceId; this.scrivi(s); } }
    }
    if (this.attivo.uscita) {
      if (!audioEl.setSinkId) { avvisi.push("Questo browser non permette di scegliere l'uscita: uso quella predefinita."); delete this.attivo.uscita; }
      else { try { await audioEl.setSinkId(this.attivo.uscita); } catch (_) { avvisi.push("Non riesco a usare l'uscita scelta: uso quella predefinita."); delete this.attivo.uscita; } }
    }
    if (avvisi.length) add("system", "📞 " + avvisi.join(" "));
  },
  fine() { this.attivo = {}; if (audioEl.setSinkId) audioEl.setSinkId(AUDIO.cfg.uscita || "").catch(() => {}); },
};
async function chDevPannello(box, esteso) {
  if (!box) return;
  const el = await CHDEV.elenco(), s = CHDEV.leggi(), sp = !!audioEl.setSinkId;
  const sel = (id, lista, scelto, etich) => {
    const t = CHDEV.trova(lista, scelto), mancante = t === undefined;
    return `<select id="${id}"><option value="">Predefinito di sistema</option>${lista.map((d, i) => `<option value="${esc(d.deviceId)}" ${t && t.deviceId === d.deviceId ? "selected" : ""}>${esc(d.label || (etich + " " + (i + 1)))}</option>`).join("")}${mancante ? `<option value="__manca" selected>⚠ ${esc(scelto.label)} (non collegato)</option>` : ""}</select>`;
  };
  box.innerHTML = `${el.senzaNomi ? `<div class="dg-esito no" style="margin:0 0 6px">Per vedere i nomi dei dispositivi serve il permesso del microfono. <button type="button" id="chd-perm" style="margin-left:6px">Consenti</button></div>` : ""}
    <label>Microfono della chiamata</label>${sel("chd-in", el.ingressi, s.ingresso, "Microfono")}
    <label>Uscita voce della chiamata</label>${sel("chd-out", el.uscite, s.uscita, "Uscita")}${sp ? "" : `<div class="dg-hint">Questo browser non permette di scegliere l'uscita: userò quella predefinita.</div>`}
    <div class="dg-az"><button type="button" id="chd-prova" ${sp ? "" : "disabled"}>🔔 Prova l'uscita</button>${esteso ? `<button type="button" id="chd-liv">🎤 Controlla il segnale</button>` : ""}</div>
    ${esteso ? `<div class="au-liv"><i id="chd-barra"></i></div>` : ""}<div class="dg-esito" id="chd-msg"></div>
    ${esteso ? `<p class="dg-hint">Valgono solo durante la chiamata; finita, tutto torna al predefinito di Windows. Con un mixer come il RODECaster: manda ad Alisa un canale che porta SOLO il telefono, senza il tuo microfono. Con il profilo «Un'altra IA» altrimenti anche la tua voce verrebbe trattata come quella dell'altra IA.</p>` : ""}`;
  const msg = (t, ok) => { const m = box.querySelector("#chd-msg"); if (m) { m.className = "dg-esito " + (ok ? "ok" : "no"); m.textContent = t; } };
  const salva = (k, lista, ev) => { const o = CHDEV.leggi(), v = ev.target.value; if (v === "__manca") return; if (!v) delete o[k]; else { const d = lista.find(x => x.deviceId === v); if (d) o[k] = { id: d.deviceId, label: d.label || "" }; } CHDEV.scrivi(o); };
  box.querySelector("#chd-in").onchange = ev => salva("ingresso", el.ingressi, ev);
  box.querySelector("#chd-out").onchange = ev => salva("uscita", el.uscite, ev);
  const perm = box.querySelector("#chd-perm"); if (perm) perm.onclick = async () => { try { await CHDEV.consenti(); } catch (_) { return msg("Permesso negato: dal lucchetto del browser consenti il microfono per vedere i nomi.", false); } chDevPannello(box, esteso); };
  box.querySelector("#chd-prova").onclick = async () => {
    try { const a = new Audio(auTono()); a.volume = Math.max(0.2, AUDIO.cfg.volume / 100); const v = box.querySelector("#chd-out").value; if (v && v !== "__manca" && a.setSinkId) await a.setSinkId(v); await a.play(); msg("Hai sentito il suono dall'uscita scelta?", true); }
    catch (_) { msg("Non riesco a suonare su quell'uscita.", false); } };
  const liv = box.querySelector("#chd-liv"); if (liv) liv.onclick = async () => {
    liv.disabled = true; msg("Ascolto per 6 secondi… fai parlare l'altra IA.", true);
    try { const v = box.querySelector("#chd-in").value, ap = { echoCancellation: false, noiseSuppression: false, autoGainControl: false }; if (v && v !== "__manca") ap.deviceId = { exact: v };
      const st = await navigator.mediaDevices.getUserMedia({ audio: ap }); const m = await auLivello(st, box.querySelector("#chd-barra"), 6000); st.getTracks().forEach(t => t.stop());
      msg(m > 0.05 ? "✓ Il segnale arriva da questo ingresso." : "✗ Non arriva niente da questo ingresso: controlla il canale del mixer e che l'altra IA stia parlando.", m > 0.05);
    } catch (_) { msg("✗ Non riesco ad aprire quel microfono (permesso negato o dispositivo spento).", false); }
    liv.disabled = false; };
}

/* ---------- «Imparato dalle chiamate»: regole (Rebrain) e impostazioni cambiate dopo le chiamate con un'altra IA, con prova e Annulla ---------- */
const PA_OB = [["rispondere_meglio", "Rispondere meglio"], ["tono", "Rivedere il mio tono e il carattere"], ["ripetizioni", "Evitare ripetizioni e risposte vuote"], ["ragionamento", "Capire meglio come ragiono e come uso la memoria"], ["libero", "Libero (scrivo io)"]];
const PA_APPR = [["profilo", "Come il profilo (di partenza: automatico con prova)"], ["auto", "Automatico con prova"], ["proposte", "Solo proposte da approvare"], ["no", "Spento"]];
async function paImparato(box) {
  if (!box) return;
  let d; try { d = await (await fetch("/api/chiamate?" + authQ() + adminQ())).json(); } catch (_) { box.textContent = "Non riesco a leggere l'elenco (serve l'accesso del proprietario)."; return; }
  const q = "?" + authQ() + "&utente=" + encodeURIComponent(utente);
  const dt = t => t ? new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
  const stato = { applicata: "✓ applicata da sola", nuova: "⏳ da approvare", rifiutata: "✕ scartata", applicato: "✓ applicato", proposta: "⏳ da approvare", rifiutato: "✕ rifiutato", annullato: "↩ annullato" };
  const righe = [
    ...d.regole.map(r => `<div class="dg-esito" style="margin:4px 0"><b>${esc(r.testo)}</b><br><small>${esc(r.fonte)} · ${dt(r.t)} · ${stato[r.stato] || r.stato}${r.prova ? " · prova superata: " + esc(r.prova) : ""}</small>
        <div class="dg-az">${r.annullabile ? `<button data-rb="annulla" data-id="${r.id}">↩ Annulla</button>` : ""}${r.stato === "nuova" ? `<button data-rb="approva" data-id="${r.id}">✓ Approva</button><button data-rb="rifiuta" data-id="${r.id}">✕ Rifiuta</button>` : ""}</div></div>`),
    ...d.parametri.map(r => `<div class="dg-esito" style="margin:4px 0"><b>Impostazione ${esc(r.chiave)}: ${esc(r.prima)} → ${esc(r.dopo)}</b><br><small>${esc(r.fonte)} · ${dt(r.t)} · ${stato[r.stato] || r.stato}</small>
        <div class="dg-az">${r.stato === "applicato" ? `<button data-pa="annulla" data-id="${r.id}">↩ Annulla</button>` : ""}${r.stato === "proposta" ? `<button data-pa="approva" data-id="${r.id}">✓ Approva</button><button data-pa="rifiuta" data-id="${r.id}">✕ Rifiuta</button>` : ""}</div></div>`)];
  box.innerHTML = (d.riepiloghi.length ? `<div class="dg-esito ok"><b>Ultima chiamata</b> · ${dt(d.riepiloghi[0].t)}<br>${esc(d.riepiloghi[0].testo)}</div>` : "") + (righe.join("") || "Ancora niente: dopo una chiamata con un'altra IA qui compare ciò che Alisa ha imparato, con la prova superata e il pulsante Annulla.");
  box.querySelectorAll("[data-rb]").forEach(b => b.onclick = async () => { try { await fetch("/api/rebrain" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: b.dataset.rb, id: b.dataset.id }) }); } catch (_) {} paImparato(box); });
  box.querySelectorAll("[data-pa]").forEach(b => b.onclick = async () => { try { await fetch("/api/chiamate?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "param_" + b.dataset.pa, id: b.dataset.id }) }); } catch (_) {} paImparato(box); });
}
