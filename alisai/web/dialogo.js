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
  if (opz.uscita && audioEl.setSinkId) { try { await audioEl.setSinkId(opz.uscita); } catch (_) { throw new Error("Non riesco a usare quell'uscita audio."); } }
  chiamataPrima = MO.st ? MO.st.attivo : null;
  if (MO.st) await moImposta("dialogo_ia");   // niente strumenti, niente comandi eseguiti, risposte brevi
  convCont = true; store.set("conv", "1"); convUI();
  add("system", "📞 Audio-chiamata attiva: Alisa ascolta e risponde da sola. Per chiudere usa «Termina la chiamata» nelle Impostazioni o il tasto ↻.");
  toggleMic();
}
function chiamataFerma() {
  const era = chiamataAttiva();
  if (window.__chiamataStream) { window.__chiamataStream.getTracks().forEach(t => t.stop()); window.__chiamataStream = null; }
  window.__chiamataMic = false;
  convCont = false; store.set("conv", "0"); convUI();
  try { if (rec && rec.state === "recording") rec.stop(); } catch (_) {}
  if (audioEl.setSinkId) audioEl.setSinkId(AUDIO.cfg.uscita || "").catch(() => {});
  if (era) { if (chiamataPrima && MO.st) moImposta(chiamataPrima); chiamataPrima = null; add("system", "📞 Chiamata terminata."); }
}

/* ---------- pagina ---------- */
function impDialogoPag(c) {
  c.innerHTML = `<h3>Dialogo con altre IA</h3><div class="avhelp">Fai parlare Alisa con altre intelligenze artificiali. Tre modi: la <b>scuola</b> (scritto: Alisa studia con uno o più maestri), l'<b>audio-chiamata</b> (a voce, con un'altra IA) e il <b>rapporto per Claude</b>. In questi dialoghi Alisa non ha strumenti e niente cambia da solo: ciò che impara arriva come <b>proposta da approvare</b>.</div>
    <div class="dg-tabs">${[["testo", "🎓 Scuola"], ["voce", "📞 Audio-chiamata"], ["claude", "🛠 Migliora Alisa con Claude"]].map(([k, t]) => `<button data-t="${k}" class="${DG.tab === k ? "on" : ""}">${t}</button>`).join("")}</div><div id="dg-corpo"></div>`;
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
      <div style="margin-top:8px"><label class="dg-opt"><input type="checkbox" id="dg-imp" ${DG.imp ? "checked" : ""}><b>Impara</b><small>Alla fine estrae le lezioni utili e le mette in Rebrain come proposte. Non cambia nulla finché non le approvi.</small></label>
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
  const rb = $("dg-rb"); if (rb) rb.onclick = e => { e.preventDefault(); IMP.sez = "Rebrain"; impDisegna(); };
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
      <p class="dg-hint">Durante la chiamata Alisa è nel modo «📞 Chiamata con un'altra IA»: nessuno strumento, nessun comando eseguito, nessun dato di casa. Risponde quando l'altra IA smette di parlare (circa 1 secondo di silenzio).</p></div>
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
