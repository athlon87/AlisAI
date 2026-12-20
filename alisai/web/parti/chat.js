/* ======================= chat ======================= */
function ricco(body, text) {   // blocchi di codice ``` con il linguaggio e il tasto «Copia» (il testo fuori dai blocchi resta com'è)
  if (!/```/.test(text || "")) return; body.textContent = "";
  text.split("```").forEach((p, i) => {
    if (i % 2 === 0) { if (p) body.append(document.createTextNode(p.replace(/^\n/, ""))); return; }
    const nl = p.indexOf("\n"), lang = nl > -1 && nl < 24 ? p.slice(0, nl).trim() : "", code = (nl > -1 && nl < 24 ? p.slice(nl + 1) : p).replace(/\n$/, "");
    const w = document.createElement("div"), h = document.createElement("div"), l = document.createElement("span"), bt = document.createElement("button"), pre = document.createElement("pre"), cd = document.createElement("code");
    w.className = "code"; h.className = "ch"; l.textContent = lang || "codice"; bt.textContent = "Copia"; bt.type = "button";
    bt.onclick = () => { (navigator.clipboard ? navigator.clipboard.writeText(code) : Promise.reject()).then(() => { bt.textContent = "Copiato ✓"; setTimeout(() => bt.textContent = "Copia", 1500); }).catch(() => { bt.textContent = "Non riesco"; }); };
    cd.textContent = code; pre.append(cd); h.append(l, bt); w.append(h, pre); body.append(w); });
}
const SB = { st: null, tin: 0, tout: 0, n: 0 };
function sbarAgg() {   // riga di stato in basso (stile Basico): come sta lavorando, con i numeri dell'ultima risposta e della sessione
  const el = $("sbar"); if (!el) return; const s = SB.st, stt = document.body.dataset.state || "offline", f = n => n >= 1000 ? (n / 1000).toFixed(1) + "k" : String(n || 0);
  const lab = { thinking: "ragiona", speaking: "parla", listening: "ascolta", idle: "pronta", offline: "offline" }[stt] || stt;
  el.innerHTML = `<span class="sb-st ${stt}"><i></i>${lab}</span>` + (s ? `<span title="${esc(s.unita || "")}">${esc(s.modello || "")}</span><span title="Velocità">⚡ ${s.tps || 0} tok/s</span><span title="Token letti / scritti">↑ ${f(s.tin)} ↓ ${f(s.tout)}</span>` +
    (s.ctx ? `<span title="Contesto usato">▤ ${Math.min(100, Math.round(100 * ((s.tin || 0) + (s.tout || 0)) / s.ctx))}%</span>` : "") + (s.t ? `<span title="Tempo">⏱ ${s.t} s</span>` : "") + `<span class="sb-rg" title="Clic: impostazioni rapide" style="cursor:pointer">ragiona ${s.ragiona ? "ON" : "OFF"}</span>` :`<span>nessuna risposta ancora</span>`) +
    `<span class="sb-r" title="Totale di questa sessione">sessione: ↑ ${f(SB.tin)} ↓ ${f(SB.tout)} · ${SB.n} risposte</span>`;
}
function add(role, text, extra = "", opts = {}) {
  const d = document.createElement("div");
  d.className = `msg ${role} ${extra}`; if (opts.mid) d.dataset.mid = opts.mid;
  if (opts.thumbs && opts.thumbs.length) { const th = document.createElement("div"); th.className = "thumbs";
    for (const u of opts.thumbs) { const im = new Image(); im.src = u; th.appendChild(im); } d.appendChild(th); }
  if (opts.docs && opts.docs.length) { const th = document.createElement("div"); th.className = "thumbs";
    for (const n of opts.docs) { const s = document.createElement("span"); s.className = "doc"; s.textContent = "📄 " + n; th.appendChild(s); } d.appendChild(th); }
  const body = document.createElement("div"); d.appendChild(body);
  if (opts.files && opts.files.length) {   // file del NAS mandati nella chat: anteprima per le foto, scheda scaricabile per il resto
    const fx = document.createElement("div"); fx.className = "fcards";
    for (const f of opts.files) { const u = "/api/nas/file?" + authQ() + "&p=" + encodeURIComponent(f.rel), a = document.createElement("a");
      a.className = "fcard"; a.href = u; a.target = "_blank"; a.rel = "noopener";
      if (f.tipo === "foto" && /\.(jpe?g|png|webp|gif)$/i.test(f.nome)) { const im = new Image(); im.src = u; im.loading = "lazy"; a.appendChild(im); }
      const t = document.createElement("span"); t.textContent = (f.tipo === "video" ? "🎞 " : f.tipo === "foto" ? "📷 " : "📄 ") + f.nome + " · " + f.data + " · " + (f.kb > 1024 ? (f.kb / 1024).toFixed(1) + " MB" : f.kb + " KB");
      a.appendChild(t); const dl = document.createElement("a"); dl.className = "fdl"; dl.href = u + "&scarica=1"; dl.textContent = "⬇ Scarica"; dl.onclick = ev => ev.stopPropagation();
      const w = document.createElement("div"); w.className = "fw"; w.appendChild(a); w.appendChild(dl); fx.appendChild(w); }
    d.appendChild(fx); }
  if (role === "alisai" && opts.type) { body.className = "cur"; let i = 0; const step = Math.max(1, Math.round(text.length / 40));
    const tick = () => { i = Math.min(text.length, i + step); body.textContent = text.slice(0, i); $("log").scrollTop = $("log").scrollHeight;
      if (i < text.length) setTimeout(tick, 14); else { body.className = ""; ricco(body, text); } }; tick(); }
  else { body.textContent = text; ricco(body, text); }
  if (opts.stats && role === "alisai") {   // dati utili: velocità, token, contesto, tempo, modello e (se c'è) il ragionamento, come nei principali chatbot
    const s = opts.stats, f = n => n >= 1000 ? (n / 1000).toFixed(1) + "k" : String(n || 0);
    if (s.pensiero && T.showThink !== false && !(typeof RAG !== "undefined" && RAG.map.get(RAG.cur)?.pensiero)) { const det = document.createElement("details"); det.className = "pens"; const sm = document.createElement("summary"), pre = document.createElement("pre");
      sm.textContent = `🧠 Ragionamento · ${s.pensiero.split(/\s+/).length} parole`; pre.textContent = s.pensiero; det.append(sm, pre); d.insertBefore(det, body); }
    if (T.showStats !== false) { const dv = document.createElement("div"); dv.className = "dati";
      dv.innerHTML = [s.tps ? `<span title="Velocità di scrittura del modello">⚡ ${s.tps} tok/s</span>` : "", `<span title="Token letti: domanda, istruzioni e cronologia">↑ ${f(s.tin)}</span>`, `<span title="Token scritti dal modello">↓ ${f(s.tout)}</span>`,
        s.ctx ? `<span title="Quanta della memoria di lavoro (contesto) è stata usata">▤ ${Math.min(100, Math.round(100 * ((s.tin || 0) + (s.tout || 0)) / s.ctx))}% contesto</span>` : "", s.t ? `<span title="Tempo totale della risposta">⏱ ${s.t} s</span>` : "",
        s.modello ? `<span title="${esc(s.unita || "")}">${esc(s.modello)}${s.unita ? " · " + esc(s.unita) : ""}</span>` : "", s.giri > 1 ? `<span title="Giri col modello, per usare gli strumenti">${s.giri} passaggi</span>` : "",
        `<span class="rg ${s.ragiona ? "on" : ""}" title="Ragionamento del modello (thinking)">${s.ragiona ? "ragiona ON" : "ragiona OFF"}</span>`].filter(Boolean).join(""); d.appendChild(dv); } }
  if (opts.meta) { const m = document.createElement("div"); m.className = "meta"; m.textContent = opts.meta; d.appendChild(m); }
  { const o = document.createElement("div"); o.className = "ora";   // data e ora (con i secondi) del messaggio: serve a capire quando ha risposto
    o.textContent = new Date(opts.quando ? opts.quando * 1000 : Date.now()).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", second: "2-digit", minute: "2-digit" }).replace(",", ""); d.appendChild(o); }
  $("log").appendChild(d);
  if (role === "user" && !opts.quando) ragCrea(opts.rid || ("r" + Date.now()), text, d);
  $("log").scrollTop = $("log").scrollHeight;
}
/* risposta che si scrive in diretta: una bozza provvisoria nella chat, sostituita dal messaggio definitivo (che è passato dai controlli) */
let BOZZA = null;
function bozza(e) {
  if (!BOZZA || BOZZA.rid !== e.rid) { bozzaVia(); const d = document.createElement("div"), b = document.createElement("div"); d.className = "msg alisai bozza"; b.className = "cur"; d.appendChild(b); $("log").appendChild(d); BOZZA = { rid: e.rid, el: d, b }; }
  BOZZA.b.textContent = (e.text || "").replace(/\*\*|^#+ /gm, ""); $("log").scrollTop = $("log").scrollHeight;
}
function bozzaVia() { if (!BOZZA) return false; BOZZA.el.remove(); BOZZA = null; return true; }   // true se c'era: il definitivo appare subito, senza riscriversi da capo
/* ---------------- traccia ragionamenti in tempo reale (triangolino ▸ sotto la richiesta + pannello laterale Dx/Sx) ---------------- */
const RAG = { map: new Map(), cur: null, sideRid: null, lato: store.get("rag_lato") || "" };
function ragLatoDefault() {
  if (RAG.lato === "sx" || RAG.lato === "dx") return RAG.lato;
  const b = document.body.classList;
  if (b.contains("layout-sinapsi") || ($("tk-pan") && $("tk-pan").classList.contains("open"))) return "sx";
  return "dx";
}
function ragAssicuraSide() {
  let p = $("rag-side"); if (p) return p;
  p = document.createElement("aside"); p.id = "rag-side";
  p.innerHTML = `<div class="rsh"><i class="rag-dot" id="rs-dot"></i><span id="rs-tit">🧠 RAGIONAMENTO IN TEMPO REALE</span><button type="button" id="rs-flip" title="Sposta il pannello sull'altro lato (Sinistra / Destra)">⇄ Lato</button><button type="button" id="rs-close" title="Chiudi pannello laterale">✕</button></div><div class="rsq" id="rs-q"></div><div class="rsb" id="rs-body"></div>`;
  document.body.appendChild(p);
  $("rs-flip").onclick = () => { const nuovo = p.classList.contains("sx") ? "dx" : "sx"; RAG.lato = nuovo; store.set("rag_lato", nuovo); p.classList.toggle("sx", nuovo === "sx"); $("rs-flip").textContent = nuovo === "sx" ? "⇄ Destra" : "⇄ Sinistra"; };
  $("rs-close").onclick = () => ragChiudiLato();
  return p;
}
function ragChiudiLato() {
  const p = $("rag-side"); if (p) p.classList.remove("open");
  if (RAG.sideRid && RAG.map.has(RAG.sideRid)) { const it = RAG.map.get(RAG.sideRid); if (it.stato === 2) it.stato = 0; it.el.classList.remove("side", "open"); }
  RAG.sideRid = null;
}
function ragApriLato(rid, cambiaLato) {
  const it = RAG.map.get(rid); if (!it) return;
  const p = ragAssicuraSide();
  let l = ragLatoDefault();
  if (cambiaLato && p.classList.contains("open") && RAG.sideRid === rid) { l = p.classList.contains("sx") ? "dx" : "sx"; RAG.lato = l; store.set("rag_lato", l); }
  p.classList.toggle("sx", l === "sx");
  $("rs-flip").textContent = l === "sx" ? "⇄ Destra" : "⇄ Sinistra";
  for (const [, o] of RAG.map) o.el.classList.remove("side");
  it.stato = 2; it.el.classList.remove("open"); it.el.classList.add("side");
  RAG.sideRid = rid; p.classList.add("open");
  ragRender(it);
}
function ragCicla(rid) {   // 1° clic sul triangolino: apre sotto la richiesta; 2° clic: apre a lato (destra/sinistra); 3° clic: chiude
  const it = RAG.map.get(rid); if (!it) return;
  const noLog = document.body.classList.contains("noLog");
  if (it.stato === 0) {
    if (noLog) { ragApriLato(rid, false); return; }
    it.stato = 1; it.el.classList.add("open"); it.el.classList.remove("side");
    if (RAG.sideRid === rid) ragChiudiLato();
    ragRender(it);
    setTimeout(() => { it.el.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, 40);
  } else if (it.stato === 1) {
    ragApriLato(rid, false);
  } else {
    ragChiudiLato();
    it.stato = 0; it.el.classList.remove("open", "side");
  }
}
function ragCrea(rid, domanda, msgEl) {
  if (RAG.map.has(rid)) return RAG.map.get(rid); if (T.showThink === false) return null;   // spento da Personalizza o dalle Rapide
  const w = document.createElement("div"); w.className = "rag-wrap"; w.dataset.rid = rid;
  w.innerHTML = `<div class="rag-bar" title="1° clic: mostra ragionamento qui sotto · 2° clic: apri nel pannello laterale (Destra/Sinistra) · 3° clic: chiudi"><span class="rag-tri">▸</span><i class="rag-dot"></i><span class="rag-lbl">Avvio ragionamento in tempo reale…</span><button type="button" class="rag-side-btn" title="Apri o sposta a Destra / Sinistra">◫ Lato</button></div><div class="rag-inline"></div>`;
  const bar = w.querySelector(".rag-bar"), btnLato = w.querySelector(".rag-side-btn");
  bar.onclick = ev => { if (ev.target === btnLato) return; ragCicla(rid); };
  btnLato.onclick = ev => { ev.stopPropagation(); if (RAG.sideRid === rid && $("rag-side")?.classList.contains("open")) ragApriLato(rid, true); else ragApriLato(rid, false); };
  if (msgEl && msgEl.nextSibling) msgEl.parentNode.insertBefore(w, msgEl.nextSibling); else $("log").appendChild(w);
  const it = { rid, domanda, el: w, lbl: w.querySelector(".rag-lbl"), box: w.querySelector(".rag-inline"), t0: performance.now(), stato: 0, done: false, passi: [], pensiero: "", stats: null, motore: "" };
  it.passi.push({ ic: "🧭", tx: "Ricevuta richiesta: analisi del contesto e della memoria…", tm: "0.0s" });
  RAG.map.set(rid, it); RAG.cur = rid;
  if ($("rag-side") && $("rag-side").classList.contains("open")) ragApriLato(rid, false);   // se il pannello laterale è già aperto, segue in automatico la nuova domanda
  ragRender(it);
  return it;
}
function ragPasso(e) {
  const rid = e.rid || RAG.cur; if (!rid) return;
  let it = RAG.map.get(rid); if (!it && RAG.cur) it = RAG.map.get(RAG.cur); if (!it) return;
  const dt = ((performance.now() - it.t0) / 1000).toFixed(1) + "s";
  if (e.fase === "pensiero") {
    it.pensiero = e.testo || "";
    const parole = it.pensiero.trim().split(/\s+/).filter(Boolean).length;
    if (!it.done) it.lbl.textContent = `💭 Ragiona in tempo reale… (${parole} parole)`;
  } else {
    const icMap = { avvio: "🧭", ricordi: "🧠", motore: "⚡", giro: "🔄", strumento: "🔧", risultato: "📥", veloce: "⚡" };
    const ic = icMap[e.fase] || "▸", tx = e.testo || e.fase || "";
    if (e.fase === "motore") it.motore = `${e.unita || ""} · ${e.modello || ""}`.replace(/^ · | · $/g, "");
    if (!it.passi.length || it.passi[it.passi.length - 1].tx !== tx) it.passi.push({ ic, tx, tm: "+" + dt, fase: e.fase });
    if (!it.done && tx) it.lbl.textContent = tx;
  }
  ragRender(it);
}
function ragStato(detail, rid) {
  if (!detail) return;
  const id = rid || RAG.cur; if (!id) return;
  const it = RAG.map.get(id); if (!it || it.done) return;
  it.lbl.textContent = detail.charAt(0).toUpperCase() + detail.slice(1) + "…";
}
function ragFine(rid, stats, claude) {
  const id = rid || RAG.cur; if (!id) return;
  const it = RAG.map.get(id); if (!it) return;
  it.done = true; it.el.classList.add("done");
  if (stats) {
    it.stats = stats;
    if (stats.pensiero && !it.pensiero) it.pensiero = stats.pensiero;
    if (stats.modello && !it.motore) it.motore = `${stats.unita ? stats.unita + " · " : ""}${stats.modello}`;
  }
  const totS = stats && stats.t ? stats.t : ((performance.now() - it.t0) / 1000).toFixed(1);
  const nPassi = it.passi.length + (it.pensiero ? 1 : 0);
  it.lbl.textContent = `Ragionamento · ${it.motore || (claude ? "IA esterna" : "locale")} · ${nPassi} passaggi · ${totS} s`;
  ragRender(it);
}
function ragHtmlContenuto(it, perLato) {
  const passiHtml = it.passi.map(p => `<div class="rag-step"><span class="rs-ic">${p.ic}</span><span class="rs-tx">${esc(p.tx)}</span><span class="rs-tm">${esc(p.tm)}</span></div>`).join("");
  const pensHtml = it.pensiero ? `<div class="rag-think-box">${esc(it.pensiero)}</div>` : (!it.done ? `<div class="rag-think-box" style="opacity:.75">Flusso decisionale attivo: in attesa dei token dal modello…</div>` : "");
  const s = it.stats, f = n => n >= 1000 ? (n / 1000).toFixed(1) + "k" : String(n || 0);
  const statHtml = s ? `<span>⚡ ${s.tps || 0} tok/s · ↑ ${f(s.tin)} ↓ ${f(s.tout)}${s.t ? " · ⏱ " + s.t + " s" : ""}</span>` : `<span>${it.done ? "Completato" : "In elaborazione in tempo reale…"}</span>`;
  const btn = !perLato ? `<button type="button" class="rag-side-btn" onclick="ragApriLato('${esc(it.rid)}', false)">◫ Apri a lato (Dx/Sx)</button>` : "";
  return `${passiHtml}${pensHtml}<div class="rag-foot">${statHtml}${btn}</div>`;
}
function ragRender(it) {
  if (it.stato === 1 && it.box) {
    it.box.innerHTML = ragHtmlContenuto(it, false);
    const tb = it.box.querySelector(".rag-think-box"); if (tb && !it.done) tb.scrollTop = tb.scrollHeight;
    if (!it.done) it.box.scrollTop = it.box.scrollHeight;
  }
  if (RAG.sideRid === it.rid && $("rag-side") && $("rag-side").classList.contains("open")) {
    const dot = $("rs-dot"); if (dot) dot.style.background = it.done ? "var(--ok)" : "var(--c)";
    const q = $("rs-q"); if (q) q.innerHTML = `<small>${esc(it.motore || (it.done ? "Completato" : "In corso…"))}</small>«${esc((it.domanda || "").slice(0, 140))}»`;
    const b = $("rs-body"); if (b) {
      b.innerHTML = ragHtmlContenuto(it, true);
      const tb = b.querySelector(".rag-think-box"); if (tb && !it.done) tb.scrollTop = tb.scrollHeight;
      if (!it.done) b.scrollTop = b.scrollHeight;
    }
  }
}
let hudCache = { l: -1, t: -1 };
function hudPos() {   // alla base del quadrato dell'immagine di Alisa, a destra (mai sotto la barra di scrittura né sopra la chat)
  const b = document.body.classList;
  if (document.hidden || b.contains("mini") || b.contains("layout-sinapsi") || b.contains("stile-basico") || b.contains("noHud")) return;
  const h = $("hud"), bar = $("input") && $("input").parentElement;
  if (!h || !h.offsetWidth) return;
  const isDash = b.contains("layout-dash") || b.contains("layout-chat");
  const bt = bar ? bar.getBoundingClientRect().top : innerHeight;
  let L, T, dock = false;
  if (isDash) {   // sotto (o sopra, se l'avatar è in basso) l'avatar tondo attivo, dentro il suo corridoio laterale riservato
    const avEl = ["#vavatar", "#cavatar", "#orbcanvas", "#sinapsicanvas", "#geomcanvas", "#avatar"].map(q => document.querySelector(q)).find(x => x && getComputedStyle(x).display !== "none" && x.getBoundingClientRect().width > 0);
    if (avEl && innerWidth > 700) {
      const av = avEl.getBoundingClientRect(), w = h.offsetWidth, inBasso = b.contains("ang-br") || b.contains("ang-bl");
      L = Math.min(innerWidth - w - 8, Math.max(8, av.left + av.width / 2 - w / 2));
      T = inBasso ? Math.max(60, av.top - h.offsetHeight - 8) : Math.min(bt - h.offsetHeight - 8, av.bottom + 8);
    } else {
      const mn = document.querySelector("main")?.getBoundingClientRect(); if (!mn || !mn.width) return;
      L = Math.max(8, mn.right - h.offsetWidth - 12); T = Math.max(60, mn.top + 38);
    }
  } else {
    const im = ["#vavatar img.on", "#vavatar img", "#cavatar img", "#cavatar video", "#orbcanvas", "#sinapsicanvas", "#geomcanvas", "#avatar", "#grafo", "main"].map(q => document.querySelector(q)).find(x => x && getComputedStyle(x).display !== "none" && x.getBoundingClientRect().width > 0);
    if (!im) return;
    const r = im.getBoundingClientRect(); if (!r.width) return;
    const mn = document.querySelector("main")?.getBoundingClientRect();
    const cb = $("cv-bar"), cbr = cb && getComputedStyle(cb).display !== "none" ? cb.getBoundingClientRect() : null;
    if (cbr && cbr.width && mn) {   // Scena: la chat copre l'avatar, quindi il quadratino sta DENTRO la riga della conversazione, nello spazio vuoto tra il titolo e i numeri (mai sopra i tasti)
      const tit = $("cv-tit"), rg = document.createRange(); rg.selectNodeContents(tit); const tr = rg.getBoundingClientRect();
      const dx = ($("cv-ctx") || $("cv-full"))?.getBoundingClientRect().left || cbr.right, libero = dx - 10 - (tr.right + 14);
      if (libero >= 170) { dock = true; h.classList.add("dock"); h.style.width = Math.round(Math.min(380, libero)) + "px"; L = dx - 10 - h.offsetWidth; T = cbr.top + (cbr.height - h.offsetHeight) / 2; }
      else { h.classList.remove("dock"); h.style.width = ""; L = Math.max(8, mn.right - h.offsetWidth - 12); T = cbr.bottom + 6; dock = null; }
    }
    const topChat = ($("cv-bar") && getComputedStyle($("cv-bar")).display !== "none" ? $("cv-bar") : $("log") && getComputedStyle($("log")).display !== "none" ? $("log") : bar)?.getBoundingClientRect().top || bt;
    if (L === undefined) {
      const base = Math.min(r.bottom, topChat - 8);
      const rightLim = mn ? mn.right - 8 : innerWidth - 8;
      L = Math.max(8, rightLim - h.offsetWidth);
      T = Math.max(60, base - h.offsetHeight);
    }
  }
  if (dock !== true) { h.classList.remove("dock"); if (h.style.width && !dock && dock !== null) h.style.width = ""; }
  L = Math.round(L); T = Math.round(T);
  if (L === hudCache.l && T === hudCache.t) return;
  hudCache = { l: L, t: T }; h.style.left = L + "px"; h.style.top = T + "px";
}
setInterval(hudPos, 800); addEventListener("resize", () => requestAnimationFrame(hudPos));
let ttLocale = false, hudUsa = "", hudT = 0;   // ultimo motore indicato dal server: resta scritto anche mentre risponde
function hudAgg() {
  const h = $("hud"), s = document.body.dataset.state || "idle", q = s === "idle" || s === "offline", det = $("detail").textContent || "";
  if (/ULTRA|PC \(|server \(|Claude|Xeon|RTX|1050|3080|4070/.test(det)) { hudUsa = det; clearTimeout(hudT); }
  if (q) { clearTimeout(hudT); hudT = setTimeout(() => { hudUsa = ""; hudAgg(); }, 9000); }
  const eng = ($("engine").textContent || "").trim();
  h.firstElementChild.textContent = (STATES[s] || s).toUpperCase(); h.children[1].textContent = det;
  h.children[2].textContent = eng || (hudUsa && hudUsa !== det ? "usa: " + hudUsa : "");
  if (window.__chTesto) h.children[2].textContent = window.__chTesto;   // «CHIAMATA · altra IA»
  const nt = lastTel.notte;   // lavoro notturno in corso (Palestra, Rebrain, Wiki, notte di lavoro): si vede chi lavora, su cosa e con quale scheda
  if (nt && q) {
    const sch = (lastNodes || []).find(n => n.stato === "elabora" && (n.per || []).some(x => /Palestra|Rebrain|Wiki/.test(x)));
    h.firstElementChild.textContent = "LAVORO NOTTURNO"; h.children[1].textContent = nt.nome + (nt.giri ? ` · giro ${Math.min(nt.giro, nt.giri)}/${nt.giri}` : "");
    h.children[2].textContent = (nt.fase || "") + (sch ? ` · ${(sch.gpu || sch.nome || "").replace("NVIDIA GeForce ", "")}${sch.modello ? " · " + sch.modello : ""}` : "");
  }
  h.classList.toggle("loc", ttLocale);   // «tutto locale»: nessun dato esce dal PC/server di casa
  h.classList.toggle("quiet", q && !h.children[2].textContent && !nt && !ttLocale);
}
function ttLocaleSet(v) { v = !!v; if (v === ttLocale) return; ttLocale = v; try { hudAgg(); } catch (_) {} }
new MutationObserver(() => hudAgg()).observe($("engine"), { childList: true, subtree: true, characterData: true });
function setState(s, detail = "") { document.body.dataset.state = s; { const m = /^uso:\s*(\S+)/.exec(detail || ""); if (m) sgUso(m[1]); else if (s === "thinking" && !detail) sgFonte = ""; if (s === "thinking") sgPensa(); } $("reactor").title = (STATES[s] || s) + (detail ? " · " + detail : ""); $("state").textContent = STATES[s] || s; $("detail").textContent = detail; hudAgg(); penInd(s, detail); sbarAgg(); }
let penT0 = 0, penTick = 0;
function penInd(s, detail) {   // «Sta ragionando… 5 s»: come i principali chatbot, si vede che sta lavorando e da quanto
  const old = $("pen-ind"), txt = detail && !/^uso:/.test(detail) ? detail : detail ? "Usa lo strumento: " + detail.replace(/^uso:\s*/, "").replace(/_/g, " ") : "Sta ragionando…";
  if (s === "thinking" && T.showStats !== false && T.showThink === false) {   // con il ragionamento acceso lo stato si legge già nella sua barra
   
    if (!old) { const d = document.createElement("div"); d.id = "pen-ind"; d.className = "pen-ind"; d.innerHTML = "<i></i><span></span><b>0 s</b>"; $("log").appendChild(d); $("log").scrollTop = $("log").scrollHeight; penT0 = Date.now(); clearInterval(penTick);
      penTick = setInterval(() => { const b = document.querySelector("#pen-ind b"); if (b) b.textContent = Math.round((Date.now() - penT0) / 1000) + " s"; }, 500); }
    document.querySelector("#pen-ind span").textContent = txt;
  } else if (old) { old.remove(); clearInterval(penTick); }
}
function renderPending(list) {
  $("pending").style.display = list.length ? "block" : "none"; $("pending-list").innerHTML = "";
  for (const name of list) { const row = document.createElement("div"); row.className = "skill";
    row.innerHTML = `<span></span><button class="btn ok sm">Approva</button><button class="btn no sm">Rifiuta</button>`;
    row.querySelector("span").textContent = name;
    row.querySelector(".ok").onclick = () => sendText("/approva " + name);
    row.querySelector(".no").onclick = () => sendText("/rifiuta " + name);
    $("pending-list").appendChild(row); }
}
function notify(text) { if ("Notification" in window && Notification.permission === "granted" && document.hidden) {
  try { new Notification("AlisAI", { body: text, icon: "icon.svg" }); } catch (_) {} } }
/* voce a frasi: il server manda l'audio un pezzo alla volta (la prima frase parte subito); la bocca e i sottotitoli seguono l'audio vero */
let audioQ = [], audioBusy = false, subT = 0;
function chatVisibile() {   // c'è una chat sullo schermo? Nel mini no (lì servono i sottotitoli); nella Sinapsi sì (la cronologia sta sotto il grafico); altrove sì se il log non è nascosto
  const l = $("log"), b = document.body; if (!l || b.classList.contains("mini")) return false; if (b.classList.contains("layout-sinapsi")) return true;
  return getComputedStyle(l).display !== "none" && l.offsetParent !== null; }
function subtitle(t, fine) { const s = $("sub"); if (!s) return; clearTimeout(subT);
  if (T.subMode !== "sempre" && !document.body.classList.contains("mini")) { s.classList.remove("on"); return; }   // fuori dal mini la risposta si legge nella chat: niente doppioni (i sottotitoli servono solo dove la chat non c'è)
  if (t) { s.textContent = t; s.classList.add("on"); } if (fine || !t) subT = setTimeout(() => s.classList.remove("on"), fine ? 2600 : 0); }
function stopVoice() { audioQ = []; audioBusy = false; audioEl.pause(); talkUntil = 0; subtitle("", true); if (document.body.dataset.state === "speaking") setState("idle", ""); }   // senza questo restava «in risposta» per sempre: gli idle del server vengono ignorati mentre parla
/* rete di sicurezza: se l'audio è finito o fermo ma lo stato è rimasto «in risposta» (evento ended perso, finestra nascosta, audio interrotto), si torna online da soli */
setInterval(() => { try { if (document.body.dataset.state === "speaking" && (audioEl.paused || audioEl.ended) && Date.now() > talkUntil + 3000) { audioQ = []; audioBusy = false; talkUntil = 0; setState("idle", ""); subtitle("", true); } } catch (_) {} }, 2000);
function playChunk(b64, testo) { audioQ.push({ b64, testo }); if (!audioBusy) nextChunk(); }
function nextChunk() {
  const c = audioQ.shift();
  if (!c) { audioBusy = false; talkUntil = 0; setState("idle", ""); subtitle("", true); convRiascolta(); return; }
  audioBusy = true; if (!c.b64) { subtitle(c.testo); nextChunk(); return; }
  ctx(); audioEl.src = "data:audio/wav;base64," + c.b64; setState("speaking"); subtitle(c.testo);
  audioEl.onended = nextChunk; audioEl.onerror = nextChunk;
  audioEl.onplaying = () => { talkUntil = Math.max(talkUntil, Date.now() + (audioEl.duration || 0) * 1000 + 350); };
  audioEl.play().catch(err => { if (err && err.name === "NotAllowedError" && !window.__avvisoAudio) { window.__avvisoAudio = 1; add("system", "🔇 Il browser ha bloccato l'audio: tocca una volta la pagina e riprova. (Se succede spesso, lascia il suono sempre consentito per questo indirizzo.)"); } nextChunk(); });
}
function play(b64, testo) { if (b64) playChunk(b64, testo || ""); }
