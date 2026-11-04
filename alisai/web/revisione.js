/* ======================= Revisione rapida =======================
   Tutto ciò che Alisa chiede di decidere (proposte di Rebrain, ricordi che contraddicono la realtà…) in UNA finestra a schede: una alla volta, con il perché,
   cosa cambia se approvi o rifiuti, e tre scelte da fare con un clic o da tastiera (→ approva · ← rifiuta · ↓ pausa · E modifica · Z annulla l'ultima).
   Prima di aprirsi lancia da sola il controllo di coerenza (istantaneo, senza modello). In cima: quanto può fare da sola (mai nulla di irreversibile: tutto si annulla).
   Usa $, esc, authQ, adminQ, utente, IMP, impDisegna (index.html). Backend: /api/rebrain (azione coerenza | approva | rifiuta | pausa | annulla | massa). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  #rv-win { position: fixed; inset: 0; z-index: 90; display: none; place-items: center; background: rgba(2, 8, 14, .82); backdrop-filter: blur(3px); }
  #rv-win.open { display: grid; }
  .rv-box { width: min(720px, calc(100vw - 24px)); max-height: calc(100dvh - 24px); overflow-y: auto; padding: 18px 20px; border: 1px solid var(--c); border-radius: 16px; background: rgba(5, 15, 24, .98); box-shadow: 0 12px 60px rgba(0,0,0,.7), 0 0 30px rgba(var(--c-rgb), .2); }
  .rv-top { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; } .rv-top b { font: 600 12px var(--mono); letter-spacing: .14em; color: var(--c); }
  .rv-top .rv-x { margin-left: auto; background: transparent; border: 1px solid var(--line); color: var(--text); border-radius: 8px; width: 34px; height: 34px; cursor: pointer; }
  .rv-barra { height: 6px; border-radius: 3px; background: rgba(255,255,255,.08); overflow: hidden; margin: 0 0 14px; } .rv-barra i { display: block; height: 100%; background: var(--c); transition: width .3s; }
  .rv-card { border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; background: rgba(var(--c-rgb), .04); }
  .rv-chip { display: inline-block; margin: 0 6px 6px 0; padding: 2px 10px; border-radius: 12px; border: 1px solid var(--line); font: 600 11px var(--mono); letter-spacing: .06em; } .rv-s1 { border-color: #6fdc8c; color: #6fdc8c; } .rv-s2 { border-color: #ffd166; color: #ffd166; } .rv-s3 { border-color: #ff9a7a; color: #ff9a7a; }
  .rv-testo { width: 100%; box-sizing: border-box; margin: 6px 0; padding: 10px 12px; min-height: 64px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 10px; font: 16px/1.5 var(--ui); resize: vertical; }
  .rv-prima { margin: 6px 0; padding: 8px 12px; border-left: 3px solid #ff9a7a; background: rgba(255, 154, 122, .07); font-size: 13px; line-height: 1.5; color: var(--muted); } .rv-prima b { color: #ff9a7a; font: 600 10px var(--mono); letter-spacing: .12em; display: block; }
  .rv-perche { font-size: 13px; color: var(--muted); margin: 4px 0 10px; } .rv-eff { display: grid; gap: 4px; font-size: 13px; line-height: 1.5; margin: 10px 0 2px; } .rv-eff .s { color: #6fdc8c; } .rv-eff .n { color: #ff9a7a; }
  .rv-az { display: grid; grid-template-columns: 1.4fr 1fr 1fr; gap: 10px; margin-top: 14px; } .rv-az button { min-height: 52px; border-radius: 12px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 700 15px var(--ui); } .rv-az button small { display: block; font: 400 11px var(--mono); color: var(--muted); }
  .rv-az .si { background: #3aa56a; border-color: #3aa56a; color: #04120a; } .rv-az .si small { color: #0a2a18; } .rv-az .no:hover { border-color: #ff9a7a; color: #ff9a7a; } .rv-az .pa:hover { border-color: #ffd166; color: #ffd166; }
  .rv-sec { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-top: 14px; font-size: 12px; color: var(--muted); } .rv-sec button, .rv-sec select { min-height: 32px; padding: 0 10px; border-radius: 8px; border: 1px solid var(--line); background: #04101a; color: var(--text); cursor: pointer; font: 12px var(--ui); }
  .rv-fine { text-align: center; padding: 22px 8px; } .rv-fine h4 { margin: 6px 0; font-size: 20px; } .rv-banner { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; padding: 10px 14px; margin: 0 0 12px; border: 1px solid #ffd166; border-radius: 10px; background: rgba(255, 209, 102, .08); }
  .rv-banner button { min-height: 36px; padding: 0 16px; border-radius: 9px; border: 1px solid #ffd166; background: #ffd166; color: #1a1300; cursor: pointer; font: 700 13px var(--ui); } .rv-banner span { flex: 1; font-size: 14px; }
  @media (max-width: 600px) { .rv-az { grid-template-columns: 1fr; } }`;
  document.head.appendChild(css);
  const w = document.createElement("div"); w.id = "rv-win"; w.innerHTML = '<div class="rv-box" id="rv-box"></div>'; document.body.appendChild(w);
})();

const RV = { coda: [], i: 0, ok: 0, no: 0, pausa: 0, ultima: null, tot: 0, aperta: false, cfg: null, et: {} };
const rvQ = () => "?" + authQ() + "&utente=" + encodeURIComponent(utente);
const rvPost = b => fetch("/api/rebrain" + rvQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(r => r.json());
const RV_RISCHIO = { 1: ["🟢 tranquilla", "Aggiunge una cosa di contorno o una preferenza."], 2: ["🟡 da guardare", "Cambia come ti conosce o come risponde."], 3: ["🔴 delicata", "Tocca ricordi esistenti, regole di casa o scorciatoie."] };

async function rvApri() {
  const box = $("rv-box"); $("rv-win").classList.add("open"); RV.aperta = true; box.innerHTML = '<div class="rv-fine">Controllo i ricordi…</div>';
  try { await rvPost({ azione: "coerenza" }); const d = await (await fetch("/api/rebrain" + rvQ())).json(); RV.cfg = d.config; RV.et = d.etichette || {};
    RV.coda = d.proposte.filter(p => p.stato === "nuova").sort((a, b) => (a.rischio || 2) - (b.rischio || 2)); }
  catch (_) { box.innerHTML = '<div class="rv-fine">Non riesco a leggere le proposte.<br><button class="btn" onclick="rvChiudi()">Chiudi</button></div>'; return; }
  RV.i = 0; RV.ok = RV.no = RV.pausa = 0; RV.ultima = null; RV.tot = RV.coda.length; rvScheda();
}
function rvChiudi() { $("rv-win").classList.remove("open"); RV.aperta = false; if (typeof IMP !== "undefined" && (IMP.sez === "Mente" || IMP.sez === "Rebrain")) impDisegna(); }
async function rvAutonomia(v) { try { await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori: { "rebrain.autonomia": +v }, segreti: {} }) }); RV.cfg = { ...(RV.cfg || {}), autonomia: +v }; } catch (_) {} }

function rvScheda() {
  const box = $("rv-box"), p = RV.coda[RV.i];
  const testa = `<div class="rv-top"><b>⚡ REVISIONE RAPIDA</b><span style="color:var(--muted);font-size:13px">${Math.min(RV.i + 1, RV.tot)} di ${RV.tot}</span><button class="rv-x" onclick="rvChiudi()" title="Chiudi (Esc)">✕</button></div><div class="rv-barra"><i style="width:${RV.tot ? Math.round(100 * RV.i / RV.tot) : 100}%"></i></div>`;
  const autonomia = `<div class="rv-sec"><span>Quando sono sicura posso fare da sola:</span><select id="rv-aut"><option value="0" ${(RV.cfg || {}).autonomia == 0 ? "selected" : ""}>Niente: decidi tu ogni volta</option><option value="1" ${(RV.cfg || {}).autonomia == 1 ? "selected" : ""}>Le 🟢 tranquille</option><option value="2" ${(RV.cfg || {}).autonomia == 2 ? "selected" : ""}>Le 🟢 e le 🟡 verificate</option></select><span>(tutto resta annullabile)</span></div>`;
  if (!p) {
    box.innerHTML = testa + `<div class="rv-fine"><div style="font-size:42px">✅</div><h4>${RV.tot ? "Fatto!" : "Niente da decidere"}</h4><div style="color:var(--muted)">${RV.tot ? `${RV.ok} approvate · ${RV.no} rifiutate · ${RV.pausa} in pausa` : "Non ci sono proposte in attesa: la memoria di Alisa è in ordine."}</div></div>${autonomia}<div class="rv-az" style="grid-template-columns:1fr"><button class="si" onclick="rvChiudi()">Chiudi</button></div>`;
    $("rv-aut").onchange = e => rvAutonomia(e.target.value); return;
  }
  const r = RV_RISCHIO[p.rischio || 2] || RV_RISCHIO[2], bulk = RV.coda.slice(RV.i).filter(x => (x.rischio || 2) === 1).length, mod = !p.disattiva && p.tipo !== "fondi" && p.tipo !== "scorciatoia";
  box.innerHTML = testa + `<div class="rv-card"><span class="rv-chip rv-s${p.rischio || 2}" title="${esc(r[1])}">${r[0]}</span><span class="rv-chip">${esc(RV.et[p.tipo] || p.tipo)}</span>${p.fonte ? `<span class="rv-chip">${esc(p.fonte)}</span>` : ""}
    ${p.orig ? `<div class="rv-prima"><b>PRIMA</b>${esc(p.orig)}</div>` : ""}
    ${p.disattiva ? `<div style="font-size:16px;line-height:1.5;margin:6px 0">🗑 <b>Disattivare</b> questo ricordo:<br>«${esc(p.testo)}»</div>` : mod ? `<textarea class="rv-testo" id="rv-t">${esc(p.testo)}</textarea>` : `<div style="font-size:16px;line-height:1.5;margin:6px 0">${esc(p.testo)}</div>`}
    <div class="rv-perche">${esc(p.motivo || "")}</div>
    ${p.effetto ? `<div class="rv-eff"><div class="s">✓ <b>Se approvi:</b> ${esc(p.effetto.si)}</div><div class="n">✕ <b>Se rifiuti:</b> ${esc(p.effetto.no)}</div></div>` : ""}</div>
    <div class="rv-az"><button class="si" id="rv-si">✓ Approva<small>→ o Invio</small></button><button class="no" id="rv-no">✕ Rifiuta<small>←</small></button><button class="pa" id="rv-pa">⏸ Pausa<small>↓</small></button></div>
    <div class="rv-sec">${bulk > 1 ? `<button id="rv-blocco">Approva le ${bulk} 🟢 tranquille di fila</button>` : ""}${RV.ultima ? `<button id="rv-undo">↩ Annulla l'ultima (Z)</button>` : ""}<button id="rv-salta">Salta (spazio)</button></div>${autonomia}`;
  $("rv-si").onclick = () => rvDecidi("approva"); $("rv-no").onclick = () => rvDecidi("rifiuta"); $("rv-pa").onclick = () => rvDecidi("pausa");
  const bl = $("rv-blocco"); if (bl) bl.onclick = async () => { bl.disabled = true; const verdi = RV.coda.slice(RV.i).filter(x => (x.rischio || 2) === 1);
    for (const x of verdi) { await rvPost({ azione: "approva", id: x.id }); RV.ok++; } RV.coda = RV.coda.filter(x => !verdi.includes(x)); RV.tot = RV.i + RV.coda.length - RV.i + RV.i; rvScheda(); };
  const un = $("rv-undo"); if (un) un.onclick = rvAnnulla; $("rv-salta").onclick = () => { RV.coda.push(RV.coda.splice(RV.i, 1)[0]); rvScheda(); };
  $("rv-aut").onchange = e => rvAutonomia(e.target.value);
}
async function rvDecidi(az) {
  const p = RV.coda[RV.i]; if (!p) return; const t = $("rv-t");
  const r = await rvPost({ azione: az, id: p.id, testo: az === "approva" && t ? t.value : undefined });
  if (!r.ok) { alert(r.errore || "Non riuscito."); return; }
  RV[az === "approva" ? "ok" : az === "rifiuta" ? "no" : "pausa"]++; RV.ultima = { id: p.id, az }; RV.i++; rvScheda();
}
async function rvAnnulla() {
  const u = RV.ultima; if (!u) return; await rvPost({ azione: u.az === "approva" ? "annulla" : "riprendi", id: u.id });
  RV.i = Math.max(0, RV.i - 1); RV[u.az === "approva" ? "ok" : u.az === "rifiuta" ? "no" : "pausa"] = Math.max(0, RV[u.az === "approva" ? "ok" : u.az === "rifiuta" ? "no" : "pausa"] - 1); RV.ultima = null; rvScheda();
}
document.addEventListener("keydown", e => { if (!RV.aperta || e.target.closest("textarea,input,select")) { if (RV.aperta && e.key === "Escape") rvChiudi(); return; }
  const k = e.key; if (k === "Escape") rvChiudi(); else if (k === "ArrowRight" || k === "Enter") { e.preventDefault(); rvDecidi("approva"); } else if (k === "ArrowLeft") { e.preventDefault(); rvDecidi("rifiuta"); }
  else if (k === "ArrowDown") { e.preventDefault(); rvDecidi("pausa"); } else if (k === " ") { e.preventDefault(); const s = $("rv-salta"); if (s) s.click(); } else if (k.toLowerCase() === "z") rvAnnulla(); else if (k.toLowerCase() === "e") { const t = $("rv-t"); if (t) { e.preventDefault(); t.focus(); } } });

async function rvBanner(c) {   // avviso in cima a Mente / Rebrain: quante cose aspettano una decisione, con un solo tasto per risolverle
  try { const d = await (await fetch("/api/rebrain" + rvQ())).json(), n = d.proposte.filter(p => p.stato === "nuova").length;
    if (!c.isConnected || c.querySelector(".rv-banner")) return;
    const b = document.createElement("div"); b.className = "rv-banner";
    b.innerHTML = `<span>${n ? `⚡ <b>${n} cos${n === 1 ? "a" : "e"} aspett${n === 1 ? "a" : "ano"} la tua decisione.</b> In pochi secondi con la revisione rapida.` : "✅ Niente da decidere. Puoi comunque far controllare ora se qualche ricordo contraddice la realtà."}</span><button>${n ? "Decidi ora" : "Controlla ora"}</button>`;
    b.querySelector("button").onclick = rvApri; const h = c.querySelector("h3"); (h && h.nextSibling ? c.insertBefore(b, h.nextSibling) : c.prepend(b)); } catch (_) {} }
