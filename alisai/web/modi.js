/* ======================= Modi di AlisAI =======================
   Selettore (pillola) accanto al campo di scrittura + Impostazioni → Modi. Caricato da index.html (usa $, esc, authQ, adminQ, utente, IMP, impDisegna).
   Backend: alisai/modi.py, GET/POST /api/modi. Lo stato è per persona: app, Telegram e Discord condividono lo stesso modo (evento "modo" dal server). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  #modo-btn { flex: none; display: flex; align-items: center; gap: 6px; height: 36px; padding: 0 12px 0 9px; border-radius: 18px; cursor: pointer;
    border: 1px solid var(--line); background: rgba(var(--c-rgb), .08); color: var(--text); font: 600 14px var(--ui); letter-spacing: .04em; white-space: nowrap; }
  #modo-btn:hover, #modo-btn.on { border-color: var(--c); background: rgba(var(--c-rgb), .16); }
  #modo-btn .mi { font-size: 17px; line-height: 1; } #modo-btn .mn { max-width: 120px; overflow: hidden; text-overflow: ellipsis; } #modo-btn .mv { font-size: 9px; color: var(--muted); }
  #modo-menu { position: fixed; z-index: 60; width: min(340px, calc(100vw - 20px)); max-height: min(70vh, 520px); overflow-y: auto; display: none; padding: 6px;
    background: rgba(4, 16, 26, .97); border: 1px solid var(--c); border-radius: 14px; box-shadow: 0 8px 40px rgba(0,0,0,.6), 0 0 24px rgba(var(--c-rgb), .25); }
  #modo-menu.open { display: block; } #modo-menu h6 { margin: 6px 8px 4px; font: 600 11px var(--ui); letter-spacing: .14em; color: var(--muted); text-transform: uppercase; }
  #modo-menu button.mo-i { display: grid; grid-template-columns: 30px 1fr auto; gap: 2px 8px; align-items: center; width: 100%; text-align: left; padding: 9px 10px; min-height: 48px;
    border: 1px solid transparent; border-radius: 10px; background: transparent; color: var(--text); cursor: pointer; font: 15px var(--ui); }
  #modo-menu button.mo-i:hover { background: rgba(var(--c-rgb), .1); } #modo-menu button.mo-i.sel { border-color: var(--c); background: rgba(var(--c-rgb), .14); }
  #modo-menu .mo-i .mi { font-size: 22px; text-align: center; grid-row: 1 / 3; } #modo-menu .mo-i b { font-weight: 600; letter-spacing: .03em; }
  #modo-menu .mo-i small { grid-column: 2 / 4; color: var(--muted); font-size: 12px; line-height: 1.3; } #modo-menu .mo-i .ck { color: var(--c); }
  #modo-menu .mo-gest { width: 100%; margin-top: 4px; padding: 10px; min-height: 44px; border: 0; border-top: 1px solid var(--line); background: transparent; color: var(--muted); cursor: pointer; font: 13px var(--ui); }
  #modo-menu .mo-gest:hover { color: var(--c); }
  #modo-sug { position: fixed; z-index: 61; left: 50%; bottom: 96px; transform: translateX(-50%); display: none; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: center;
    max-width: calc(100vw - 24px); padding: 10px 14px; background: rgba(4, 16, 26, .96); border: 1px solid var(--c); border-radius: 14px; box-shadow: 0 6px 30px rgba(0,0,0,.6); font: 15px var(--ui); color: var(--text); }
  #modo-sug.open { display: flex; } #modo-sug button { min-height: 38px; padding: 0 14px; border-radius: 10px; border: 1px solid var(--c); background: rgba(var(--c-rgb), .14); color: var(--text); cursor: pointer; font: 600 14px var(--ui); }
  #modo-sug button.no { border-color: var(--line); background: transparent; color: var(--muted); }
  @media (max-width: 700px) {   /* telefono: la pillola sta in una riga sua sopra il campo di testo (il campo resta largo) */
    .bar { flex-wrap: wrap; row-gap: 4px; } .bar #input { flex: 1 1 0; min-width: 70px; } #modo-btn { order: -1; flex: 1 0 100%; height: 38px; justify-content: flex-start; padding: 0 12px; background: transparent; border-color: transparent; border-bottom: 1px solid var(--line); border-radius: 12px 12px 0 0; }
    #modo-btn .mn { max-width: none; } #modo-btn .mv { margin-left: auto; } #modo-menu { left: 10px !important; right: 10px; width: auto; } }
  body.mini #modo-btn { display: none; }
  .mo-mods { display: flex; flex-direction: column; gap: 6px; } .mo-mods select { width: 100%; max-width: 420px; }
  /* pagina Impostazioni → Modi */
  .mo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 8px; margin: 10px 0; }
  .mo-card { text-align: left; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); background: rgba(var(--c-rgb), .05); color: var(--text); cursor: pointer; font: 14px var(--ui); min-height: 64px; }
  .mo-card:hover { border-color: var(--c); } .mo-card.sel { border-color: var(--c); background: rgba(var(--c-rgb), .13); } .mo-card .mi { font-size: 20px; margin-right: 6px; }
  .mo-card b { color: var(--c); } .mo-card small { display: block; color: var(--muted); font-size: 12px; line-height: 1.35; margin-top: 3px; } .mo-card .tag { float: right; font-size: 10px; color: var(--ok); }
  .mo-f { display: grid; grid-template-columns: 150px 1fr; gap: 6px 12px; align-items: start; margin-top: 12px; padding: 12px; border: 1px solid var(--line); border-radius: 12px; }
  .mo-f > label { font-size: 13px; color: var(--muted); padding-top: 9px; } .mo-f small { display: block; font-size: 11px; color: var(--muted); margin-top: 3px; line-height: 1.35; }
  .mo-f input[type=text], .mo-f input[type=number], .mo-f select, .mo-f textarea { width: 100%; box-sizing: border-box; min-height: 40px; padding: 8px 10px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px var(--ui); }
  .mo-f textarea { min-height: 190px; resize: vertical; font: 13px/1.45 var(--mono); }
  .mo-gr { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 6px; } .mo-gr div { display: flex; align-items: center; gap: 6px; font-size: 13px; } .mo-gr select { min-height: 34px; width: auto; flex: none; }
  .mo-az { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; } .mo-az button { min-height: 42px; padding: 0 16px; border-radius: 10px; border: 1px solid var(--line); background: rgba(var(--c-rgb), .08); color: var(--text); cursor: pointer; font: 600 13px var(--ui); letter-spacing: .06em; }
  .mo-az button:hover { border-color: var(--c); } .mo-az button.pri { border-color: var(--c); background: rgba(var(--c-rgb), .2); } .mo-az button.red:hover { border-color: var(--bad); color: var(--bad); }
  .mo-nota { margin-top: 10px; font-size: 12px; color: var(--muted); line-height: 1.5; } .mo-msg { margin: 8px 0; font-size: 13px; color: var(--ok); } .mo-msg.no { color: var(--bad); }
  @media (max-width: 700px) { .mo-f { grid-template-columns: 1fr; } .mo-f > label { padding-top: 4px; } }`;
  document.head.appendChild(css);
})();

(function () { const s = document.createElement("script"); s.src = "/senzafiltri.js?v=" + Date.now(); document.body.appendChild(s); })();
const MO = { st: null, sel: null, nuovo: false, msg: null };
const moUrl = () => "/api/modi?" + authQ() + "&utente=" + encodeURIComponent(utente || "") + adminQ();
const moPost = body => fetch(moUrl(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
  .then(async r => { const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.detail || "non riuscito"); return j; });
const moAttivo = () => (MO.st && MO.st.modi.find(m => m.id === MO.st.attivo)) || null;

/* ---------- selettore in prima pagina ---------- */
function moPillola() {
  let b = document.getElementById("modo-btn");
  if (!b) {
    const inp = document.getElementById("input"); if (!inp) return null;
    b = document.createElement("button"); b.id = "modo-btn"; b.type = "button"; b.title = "Modo di Alisa: come si comporta";
    b.setAttribute("aria-haspopup", "true"); b.onclick = ev => { ev.stopPropagation(); moMenu(); };
    inp.parentNode.insertBefore(b, inp);
    const m = document.createElement("div"); m.id = "modo-menu"; document.body.appendChild(m);
    const s = document.createElement("div"); s.id = "modo-sug"; document.body.appendChild(s);
    document.addEventListener("click", e => { if (!m.contains(e.target) && e.target !== b && !b.contains(e.target)) m.classList.remove("open"); });
    document.addEventListener("keydown", e => { if (e.key === "Escape") m.classList.remove("open"); });
  }
  return b;
}

// con «Sviluppatore» spento pochi modi chiari; quello attivo si vede sempre, e con /modo nome funzionano tutti
const MO_LAB = ["casa", "segretaria", "voce", "dialogo_ia"];
const moVisibili = () => MO.st.modi.filter(p => !MO_LAB.includes(p.id) || p.id === MO.st.attivo || (typeof labOn === "function" && labOn()));

function moDisegnaPillola() {
  const b = moPillola(), a = moAttivo(); if (!b || !a) return;
  b.innerHTML = `<span class="mi">${esc(a.icona)}</span><span class="mn">${esc(a.nome)}</span><span class="mv">▾</span>`;
  b.title = `Modo: ${a.nome}. ${a.desc || ""} (clic per cambiare)`;
}

function moMenu() {
  const m = document.getElementById("modo-menu"), b = document.getElementById("modo-btn"); if (!m || !MO.st) return;
  if (m.classList.contains("open")) { m.classList.remove("open"); return; }
  m.innerHTML = `<h6>Come deve comportarsi Alisa?</h6>` + moVisibili().map(p =>
    `<button class="mo-i ${p.id === MO.st.attivo ? "sel" : ""}" data-id="${esc(p.id)}"><span class="mi">${esc(p.icona)}</span><b>${esc(p.nome)}</b><span class="ck">${p.id === MO.st.attivo ? "✓" : ""}</span><small>${esc(p.desc || "")}</small></button>`).join("")
    + `<button class="mo-gest" id="mo-sf">🔓 Senza filtri…</button>`
    + `<button class="mo-gest" id="mo-gest">⚙ Gestisci i modi…</button>`;
  m.classList.add("open");
  const r = b.getBoundingClientRect(), h = m.offsetHeight;
  m.style.left = Math.max(10, Math.min(r.left, innerWidth - m.offsetWidth - 10)) + "px";
  m.style.top = Math.max(10, r.top - h - 8) + "px";
  m.querySelectorAll(".mo-i").forEach(x => x.onclick = () => { m.classList.remove("open"); moImposta(x.dataset.id); });
  document.getElementById("mo-sf").onclick = () => { m.classList.remove("open"); if (window.sfPannello) window.sfPannello(); };
  document.getElementById("mo-gest").onclick = () => { m.classList.remove("open"); MO.sel = MO.st.attivo; MO.nuovo = false; impApri("Modi"); };
}

async function moImposta(id) {
  try { MO.st = await moPost({ azione: "imposta", id }); moDisegnaPillola(); moToast(`Modo ${moAttivo().icona} ${moAttivo().nome}`); if (IMP && IMP.sez === "Modi") moPagRidisegna(); }
  catch (e) { moToast("Non riesco a cambiare modo: " + e.message); }
}

function moToast(t) {
  const s = document.getElementById("modo-sug"); if (!s) return;
  s.innerHTML = `<span>${esc(t)}</span>`; s.classList.add("open"); clearTimeout(moToast.t); moToast.t = setTimeout(() => s.classList.remove("open"), 2200);
}

function modiSugg(e) {   // «sembra codice, passo a Programmatore?»: mai un cambio silenzioso
  const s = document.getElementById("modo-sug"); if (!s || !MO.st) return;
  clearTimeout(moToast.t);
  s.innerHTML = `<span>${esc(e.testo)}</span><button class="si">Sì, passa</button><button class="no">No, grazie</button>`; s.classList.add("open");
  s.querySelector(".si").onclick = () => { s.classList.remove("open"); moImposta(e.id); };
  s.querySelector(".no").onclick = () => s.classList.remove("open");
  moToast.t = setTimeout(() => s.classList.remove("open"), 20000);
}

function modiAgg(e) {   // evento "modo": un altro schermo, Telegram o Discord hanno cambiato il modo di questa persona
  if (!MO.st) return moCarica();
  if (MO.st.attivo !== e.id) { MO.st.attivo = e.id; moDisegnaPillola(); if (IMP && IMP.sez === "Modi") moPagRidisegna(); }
}

async function moCarica() {
  try { const r = await fetch(moUrl()); if (!r.ok) return; MO.st = await r.json(); moDisegnaPillola(); } catch (_) { /* senza server la pillola resta com'è */ }
}
moCarica(); setInterval(() => { if (!document.hidden) moCarica(); }, 45000);

/* ---------- Impostazioni → Modi ---------- */
async function impModiPag(c) {
  c.innerHTML = '<h3>Modi</h3><div class="avhelp">Carico i modi…</div>'; MO.cont = c;
  await moCarica();
  if (!MO.st) { c.innerHTML = '<h3>Modi</h3><div class="avhelp">Non riesco a leggere i modi.</div>'; return; }
  if (!MO.sel || (!MO.nuovo && !MO.st.modi.find(m => m.id === MO.sel))) MO.sel = MO.st.attivo;
  moPagRidisegna();
}

function moPagRidisegna() {
  if (MO.cont && MO.cont.isConnected) moPag(MO.cont);
}

const SCHEDA_NOME = { pc: "PC", server: "server", cpu: "CPU" };
function modelliTendine(scelti, elenco) {
  const nomi = new Set(elenco.map(m => m.nome));
  return [0, 1, 2].map(i => {
    const v = scelti[i] || "", extra = v && !nomi.has(v) ? `<option value="${esc(v)}" selected>${esc(v)} (non installato ora)</option>` : "";
    return `<select class="mo-mod"><option value="">${i ? "— nessun'altra scelta" : "Nessuna preferenza (quello della scheda)"}</option>${extra}` +
      elenco.map(m => `<option value="${esc(m.nome)}" ${m.nome === v ? "selected" : ""}>${esc(m.nome)} · ${m.schede.map(s => SCHEDA_NOME[s] || s).join(", ")}</option>`).join("") + `</select>`;
  }).join("");
}

function moPag(c) {
  const st = MO.st, p = MO.nuovo ? { id: "", nome: "", icona: "✨", desc: "", istruzioni: "", modello: [], unita: "", ragiona: "auto", temperatura: null, gruppi_si: [], gruppi_no: [], filtro: "standard", predefinito: false }
    : st.modi.find(m => m.id === MO.sel) || st.modi[0];
  const opt = (obj, v) => Object.entries(obj).map(([k, t]) => `<option value="${esc(k)}" ${k === v ? "selected" : ""}>${esc(t)}</option>`).join("");
  const grp = Object.entries(st.gruppi).map(([g, t]) => {
    const v = p.gruppi_si.includes(g) ? "si" : p.gruppi_no.includes(g) ? "no" : "";
    return `<div><select data-g="${esc(g)}"><option value="" ${v === "" ? "selected" : ""}>normale</option><option value="si" ${v === "si" ? "selected" : ""}>sempre a portata</option><option value="no" ${v === "no" ? "selected" : ""}>escluso</option></select>${esc(t)}</div>`;
  }).join("");
  c.innerHTML = `<h3>Modi di Alisa</h3>
  <div class="avhelp">Un modo cambia <b>come</b> Alisa parla e lavora (tono, formato, modello, ragionamento, strumenti a portata). Non cambia mai la privacy: scudo, conferme e paletti restano uguali in tutti i modi. Il modo attivo vale per te su app, Telegram e Discord (<code>/modo nome</code>). Ora: <b>${esc(moAttivo().icona)} ${esc(moAttivo().nome)}</b>.</div>
  <div class="mo-grid">${moVisibili().map(m => `<button class="mo-card ${!MO.nuovo && m.id === p.id ? "sel" : ""}" data-id="${esc(m.id)}">${m.id === st.attivo ? '<span class="tag">● ATTIVO</span>' : ""}<span class="mi">${esc(m.icona)}</span><b>${esc(m.nome)}</b><small>${esc(m.desc || "")}</small></button>`).join("")}
    <button class="mo-card" id="mo-nuovo"><span class="mi">＋</span><b>Nuovo modo</b><small>Crea un profilo tutto tuo</small></button></div>
  ${MO.msg ? `<div class="mo-msg ${MO.msg.ok ? "" : "no"}">${esc(MO.msg.t)}</div>` : ""}
  <div class="mo-f">
    <label>Nome</label><div><input type="text" id="mo-nome" maxlength="40" value="${esc(p.nome)}"></div>
    <label>Icona</label><div><input type="text" id="mo-icona" maxlength="4" value="${esc(p.icona)}" style="max-width:90px"><small>Una emoji, mostrata nella pillola accanto alla chat.</small></div>
    <label>Descrizione</label><div><input type="text" id="mo-desc" maxlength="160" value="${esc(p.desc)}"></div>
    <label>Istruzioni</label><div><textarea id="mo-istr" maxlength="3000" placeholder="Come deve comportarsi: tono, formato, lunghezza, cosa evitare…">${esc(p.istruzioni)}</textarea><small>Vengono aggiunte al prompt di Alisa. Vuote = comportamento di sempre.</small></div>
    <label>Modello preferito</label><div class="mo-mods">${modelliTendine(p.modello || [], st.modelli || [])}<small>Scegli fino a 3 modelli in ordine di preferenza: vince il primo installato sulla scheda che risponde (PC, server o CPU). Se nessuno c'è, Alisa usa il modello di sempre. «Nessuna preferenza» = quello della scheda.</small></div>
    <label>Scheda</label><div><select id="mo-unita"><option value="" ${p.unita === "" ? "selected" : ""}>Come al solito (la più libera)</option><option value="pc" ${p.unita === "pc" ? "selected" : ""}>Prima il PC (scheda grande)</option><option value="server" ${p.unita === "server" ? "selected" : ""}>Prima il server (il PC solo di riserva)</option></select></div>
    <label>Ragionamento</label><div><select id="mo-ragiona">${opt(st.ragiona, p.ragiona)}</select><small>«Sempre» è più lento ma più accurato (solo sui modelli che ragionano).</small></div>
    <label>Temperatura</label><div><input type="number" id="mo-temp" step="0.1" min="0" max="1.5" value="${p.temperatura == null ? "" : p.temperatura}" placeholder="vuoto = quella di Impostazioni → Modelli"><small>Bassa = precisa e ripetibile (codice), alta = più libera e varia (chiacchiere).</small></div>
    <label>Filtro risposta</label><div><select id="mo-filtro">${opt(st.filtri, p.filtro)}</select></div>
    <label>Strumenti</label><div class="mo-gr">${grp}</div>
  </div>
  <div class="mo-az">
    ${MO.nuovo ? '<button class="pri" id="mo-salva">CREA IL MODO</button><button id="mo-annulla">ANNULLA</button>' :
      `<button class="pri" id="mo-salva">SALVA</button>${p.id !== st.attivo ? '<button id="mo-attiva">USA ORA</button>' : ""}<button id="mo-dup">DUPLICA</button>
       ${!p.predefinito ? '<button class="red" id="mo-del">ELIMINA</button>' : ""}${p.predefinito && p.modificato ? '<button id="mo-rip">RIPRISTINA ORIGINALE</button>' : ""}`}
  </div>
  <div class="mo-nota"><label><input type="checkbox" id="mo-sugg" ${st.suggerimenti ? "checked" : ""}> Suggeriscimi il modo giusto (es. «sembra codice, passo a Programmatore?»). Chiede sempre conferma, non cambia mai da solo.</label></div>`;
  const raccogli = () => ({
    nome: c.querySelector("#mo-nome").value, icona: c.querySelector("#mo-icona").value, desc: c.querySelector("#mo-desc").value, istruzioni: c.querySelector("#mo-istr").value,
    modello: [...c.querySelectorAll(".mo-mod")].map(s => s.value).filter(Boolean), unita: c.querySelector("#mo-unita").value,
    ragiona: c.querySelector("#mo-ragiona").value, temperatura: c.querySelector("#mo-temp").value === "" ? null : parseFloat(c.querySelector("#mo-temp").value),
    filtro: c.querySelector("#mo-filtro").value,
    gruppi_si: [...c.querySelectorAll("[data-g]")].filter(s => s.value === "si").map(s => s.dataset.g), gruppi_no: [...c.querySelectorAll("[data-g]")].filter(s => s.value === "no").map(s => s.dataset.g) });
  const fai = async (body, ok) => { try { const r = await moPost(body); MO.st = r; if (r.id) { MO.sel = r.id; } MO.nuovo = false; MO.msg = { t: ok, ok: true }; moDisegnaPillola(); }
    catch (e) { MO.msg = { t: "Non riuscito: " + e.message, ok: false }; } moPag(c); };
  c.querySelectorAll(".mo-card[data-id]").forEach(b => b.onclick = () => { MO.sel = b.dataset.id; MO.nuovo = false; MO.msg = null; moPag(c); });
  c.querySelector("#mo-nuovo").onclick = () => { MO.nuovo = true; MO.msg = null; moPag(c); };
  c.querySelector("#mo-salva").onclick = () => { const pr = raccogli(); if (!pr.nome.trim()) { MO.msg = { t: "Dai un nome al modo.", ok: false }; return moPag(c); } fai({ azione: "salva", id: MO.nuovo ? "" : p.id, profilo: pr }, MO.nuovo ? "Modo creato." : "Salvato."); };
  const an = c.querySelector("#mo-annulla"); if (an) an.onclick = () => { MO.nuovo = false; moPag(c); };
  const at = c.querySelector("#mo-attiva"); if (at) at.onclick = () => fai({ azione: "imposta", id: p.id }, `Ora Alisa è in modo ${p.nome}.`);
  const du = c.querySelector("#mo-dup"); if (du) du.onclick = () => fai({ azione: "duplica", id: p.id }, "Copia creata: modificala e salvala.");
  const de = c.querySelector("#mo-del"); if (de) de.onclick = () => { if (confirm(`Eliminare il modo «${p.nome}»?`)) { MO.sel = null; fai({ azione: "elimina", id: p.id }, "Modo eliminato."); } };
  const ri = c.querySelector("#mo-rip"); if (ri) ri.onclick = () => fai({ azione: "ripristina", id: p.id }, "Ripristinato com'era all'inizio.");
  c.querySelector("#mo-sugg").onchange = e => fai({ azione: "suggerimenti", valore: e.target.checked }, e.target.checked ? "Suggerimenti accesi." : "Suggerimenti spenti.");
  MO.cont = c;
}
