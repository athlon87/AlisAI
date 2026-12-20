/* ---------------- impostazioni rapide (⚙ accanto alla barra di scrittura, come nei principali chatbot) ---------------- */
const RP = { cur: null, lista: [], attuale: "", err: "" };
function rapideBtn() {
  let b = $("rapide-btn"); if (b) return b; const inp = $("input"); if (!inp) return null;
  b = document.createElement("button"); b.id = "rapide-btn"; b.type = "button"; b.title = "Impostazioni rapide: ragionamento, creatività, contesto, modello"; b.setAttribute("aria-haspopup", "true"); b.innerHTML = '<span class="mi">⚙</span><span class="mn">Rapide</span>';
  b.onclick = ev => { ev.stopPropagation(); rapideMenu(); }; inp.parentNode.insertBefore(b, inp);
  const m = document.createElement("div"); m.id = "rapide-menu"; document.body.appendChild(m);
  document.addEventListener("click", e => { if (e.target.closest(".rg, .sb-rg")) { rapideMenu(true); return; } if (!m.contains(e.target) && !b.contains(e.target)) m.classList.remove("open"); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") m.classList.remove("open"); }); return b;
}
async function rapideCarica() {
  try { const r = await fetch("/api/modelli?" + authQ() + adminQ()); if (r.status === 401) { RP.err = "Solo il proprietario può cambiare queste opzioni."; return; } const d = await r.json(); RP.cur = d.cursori || null; RP.err = ""; } catch (_) { RP.err = "Non riesco a leggere le impostazioni."; }
}
async function rapideApplica(k, v) {
  if (!RP.cur) return; RP.cur = { ...RP.cur, [k]: v };
  try { const r = await (await fetch("/api/modelli?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "applica", cursori: RP.cur, modelli: false }) })).json(); rapideToast(r.ok ? "Applicato" : (r.errore || "Non riuscito")); } catch (_) { rapideToast("Non riuscito"); }
}
function rapideToast(t) { const s = $("rapide-st"); if (!s) return; s.textContent = t + " ✓".repeat(t === "Applicato"); clearTimeout(rapideToast.t); rapideToast.t = setTimeout(() => { s.textContent = ""; }, 1800); }
async function rapideMenu(forza) {
  const b = rapideBtn(), m = $("rapide-menu"); if (!b || !m) return; if (m.classList.contains("open") && !forza) { m.classList.remove("open"); return; }
  m.classList.add("open"); webSend({ type: "modelli" });
  if (RP.cur) rapideDisegna();   // subito con gli ultimi valori noti; la lettura dal server (può richiedere qualche secondo) li aggiorna dopo
  else { m.innerHTML = '<h6>Impostazioni rapide</h6><div class="rp-l">Carico…</div>'; const r = b.getBoundingClientRect(); m.style.left = Math.max(10, Math.min(r.left, innerWidth - m.offsetWidth - 10)) + "px"; m.style.top = Math.max(10, r.top - m.offsetHeight - 8) + "px"; }
  await rapideCarica(); if (m.classList.contains("open")) rapideDisegna();
}
function rapideDisegna() {
  const m = $("rapide-menu"), c = RP.cur, seg = (k, opts, val) => `<div class="rp-seg" data-k="${k}">` + opts.map(([v, n]) => `<button type="button" data-v="${v}" class="${String(val) === String(v) ? "on" : ""}">${n}</button>`).join("") + `</div>`;
  m.innerHTML = `<h6>Impostazioni rapide <span id="rapide-st"></span></h6>` +
    (c ? `<div class="rp-r"><label>Ragionamento <small>pensa prima di rispondere: più preciso, più lento</small></label>${seg("ragionamento", [["mai", "Mai"], ["auto", "Auto"], ["sempre", "Sempre"]], c.ragionamento)}</div>
      <div class="rp-r"><label>Creatività <small>bassa = precisa, alta = fantasiosa</small></label><div class="rp-rg"><input type="range" min="0" max="1.2" step=".1" value="${c.temperatura}" data-k="temperatura"><output>${c.temperatura}</output></div></div>
      <div class="rp-r"><label>Memoria di lavoro (contesto) <small>più grande = ricorda di più, usa più VRAM</small></label>${seg("contesto", [[4096, "4k"], [8192, "8k"], [16384, "16k"], [32768, "32k"]], c.contesto)}</div>` : `<div class="rp-l">${esc(RP.err || "Non disponibile.")}</div>`) +
    (RP.lista.length ? `<div class="rp-r"><label>Modello <small>quello che risponde ora</small></label><select id="rp-mod">${RP.lista.map(x => `<option ${x === RP.attuale ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></div>` : "") +
    `<div class="rp-r"><label>Mostra sotto le risposte</label><div class="rp-seg" id="rp-vis"><button type="button" data-t="showStats" class="${T.showStats !== false ? "on" : ""}">Dati</button><button type="button" data-t="showThink" class="${T.showThink !== false ? "on" : ""}">Ragionamento</button></div></div>
     <div class="rp-f"><button type="button" id="rp-tutte">⚙ Tutte le impostazioni…</button></div>`;
  const r = $("rapide-btn").getBoundingClientRect(), h = m.offsetHeight; m.style.left = Math.max(10, Math.min(r.left, innerWidth - m.offsetWidth - 10)) + "px"; m.style.top = Math.max(10, r.top - h - 8) + "px";
  m.querySelectorAll(".rp-seg[data-k] button").forEach(x => x.onclick = () => { const k = x.parentNode.dataset.k, v = x.dataset.v;
    rapideApplica(k, k === "contesto" ? +v : v);
    x.parentNode.querySelectorAll("button").forEach(y => y.classList.toggle("on", y === x)); });
  m.querySelectorAll('input[data-k="temperatura"]').forEach(i => { i.oninput = () => { i.nextElementSibling.textContent = i.value; }; i.onchange = () => rapideApplica("temperatura", +i.value); });
  if ($("rp-mod")) $("rp-mod").onchange = ev => { webSend({ type: "imposta_modello", modello: ev.target.value }); rapideToast("Applicato"); };
  $("rp-vis").querySelectorAll("button").forEach(x => x.onclick = () => { T[x.dataset.t] = T[x.dataset.t] === false; store.set("tema", JSON.stringify(T)); x.classList.toggle("on", T[x.dataset.t] !== false); });
  $("rp-tutte").onclick = () => { m.classList.remove("open"); impApri(); };
}
setTimeout(rapideBtn, 800);
/* ---- tasti dell'intestazione riordinabili uno per uno: apri il lucchetto DISPOSIZIONE, trascina un tasto e lascialo prima o dopo un altro; l'ordine resta salvato ---- */
(function ordineTasti() {
  const KEY = "ordine_intestazione", hdr = document.querySelector("header"); if (!hdr) return;
  const fisso = el => el.classList.contains("hline") || el.id === "mini-ctrl";
  const movibili = () => [...hdr.children].filter(el => el.id && !fisso(el)), edit = () => document.body.classList.contains("pn-edit");
  const leggi = () => { try { const a = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(a) ? a : []; } catch (_) { return []; } };
  const salva = a => { try { if (a) localStorage.setItem(KEY, JSON.stringify(a)); else localStorage.removeItem(KEY); } catch (_) {} };
  function sequenza() {   // l'ordine salvato, più i tasti nuovi inseriti dopo il loro vicino originale
    const pres = movibili().map(e => e.id), dom = [...["clock", "who", "leds"].filter(id => pres.includes(id)), ...pres.filter(id => !["clock", "who", "leds", "brand"].includes(id)), ...(pres.includes("brand") ? ["brand"] : [])], seq = leggi().filter(id => dom.includes(id));   // di partenza: orologio e nome a sinistra, logo a destra
    dom.forEach((id, i) => { if (!seq.includes(id)) seq.splice((i ? seq.indexOf(dom[i - 1]) : -1) + 1, 0, id); }); return seq;
  }
  function applica() {
    const who = document.getElementById("who"), clock = document.getElementById("clock");   // il nome utente sta sotto l'orologio, a meno che non lo si sia spostato tra i tasti
    if (who && clock) { const cl = document.body.classList, lib = leggi().includes("who") || cl.contains("noClock") || cl.contains("orologio-via"); if (lib && who.parentNode !== hdr) hdr.appendChild(who); else if (!lib && who.parentNode !== clock && !drag) clock.appendChild(who); }
    const seq = sequenza(); let ult = -1;
    for (const el of hdr.children) { if (el.classList.contains("hline")) el.style.order = -20; else if (el.id === "mini-ctrl") el.style.order = 9999;
      else if (el.id) { const i = seq.indexOf(el.id); if (i >= 0) { el.style.order = i; ult = i; } } else el.style.order = Math.max(ult, 0); }
  }
  const bers = e => { let n = e.target; while (n && n.parentNode !== hdr) n = n.parentNode; return n && movibili().includes(n) ? n : null; }, prima = (t, e) => { const r = t.getBoundingClientRect(); return e.clientX < r.left + r.width / 2; };
  let drag = null; const pulisci = () => { hdr.querySelectorAll(".ord-prima,.ord-dopo,.ord-drag").forEach(x => x.classList.remove("ord-prima", "ord-dopo", "ord-drag")); drag = null; };
  hdr.addEventListener("dragstart", e => { const el = e.target.id === "who" ? e.target : bers(e); if (!el || !edit()) return; drag = el.id; e.dataTransfer.setData("text/plain", drag); e.dataTransfer.effectAllowed = "move"; el.classList.add("ord-drag"); });
  hdr.addEventListener("dragover", e => { if (!drag) return; const t = bers(e); if (!t || t.id === drag) return; e.preventDefault(); const p = prima(t, e); hdr.querySelectorAll(".ord-prima,.ord-dopo").forEach(x => x.classList.remove("ord-prima", "ord-dopo")); t.classList.add(p ? "ord-prima" : "ord-dopo"); });
  hdr.addEventListener("drop", e => { if (!drag) return; const t = bers(e); e.preventDefault(); if (t && t.id !== drag) { if (drag === "who" && document.getElementById("who").parentNode !== hdr) hdr.appendChild(document.getElementById("who")); const seq = sequenza().filter(id => id !== drag); seq.splice(seq.indexOf(t.id) + (prima(t, e) ? 0 : 1), 0, drag); salva(seq); applica(); } pulisci(); });
  hdr.addEventListener("dragend", pulisci);
  hdr.addEventListener("click", e => { if (!edit()) return; const el = bers(e); if (el && el.id !== "pn-btn") { e.stopImmediatePropagation(); e.preventDefault(); } }, true);   // durante la disposizione i tasti si spostano, non si premono
  let tool = null;
  function stato() {
    movibili().forEach(el => { el.draggable = edit(); el.classList.toggle("ord-m", edit()); });
    { const w = document.getElementById("who"); if (w) { w.draggable = edit(); w.classList.toggle("ord-m", edit()); } }   // anche il nome utente (sotto l'orologio) si può trascinare tra i tasti
    if (edit()) { if (!tool) { tool = document.createElement("div"); tool.id = "ord-tool"; tool.innerHTML = '<span>↔ Trascina i tasti in alto per cambiarne l\'ordine</span><button type="button" id="ord-rip">↺ Ordine predefinito</button>'; document.body.appendChild(tool);
        tool.querySelector("#ord-rip").onclick = () => { salva(null); applica(); }; }
      const b = hdr.getBoundingClientRect().bottom, pt = document.getElementById("pn-tool"); if (pt) pt.style.top = (b + 6) + "px"; tool.style.display = "flex"; tool.style.top = (b + 6 + (pt ? pt.offsetHeight + 6 : 0)) + "px"; }
    else { if (tool) tool.style.display = "none"; const pt = document.getElementById("pn-tool"); if (pt) pt.style.top = ""; }
  }
  new MutationObserver(() => { applica(); stato(); }).observe(hdr, { childList: true });
  new MutationObserver(() => { applica(); stato(); }).observe(document.body, { attributes: true, attributeFilter: ["class"] }); setInterval(() => { if (edit()) stato(); }, 600); addEventListener("resize", stato);
  applica(); stato(); setTimeout(applica, 1500);
})();
/* ---- nome dell'utente sotto data e ora: clic = menu unico (profilo + tasti non fissati in barra). Con 📌 un tasto si fissa in barra o torna nel menu; finché è attivo resta comunque visibile ---- */
(function profilo() {
  const who = $("who"), clock = $("clock"), hdr = document.querySelector("header"); if (!who || !clock || !hdr) return; clock.appendChild(who); who.setAttribute("role", "button"); who.tabIndex = 0; who.title = "Stai parlando come " + who.textContent + " — clic per il menu";
  const m = document.createElement("div"); m.id = "who-menu"; document.body.appendChild(m);
  const KEY = "tasti_barra", BASE = ["scr-btn", "legion-btn", "lay-btn", "ava-sw", "voce-btn", "muto-btn", "pl-btn", "fm-btn", "power-btn"], FUORI = { "legion-btn": "sis", "ava-btn": "vista", "term-btn": "str", "acc-btn": "prof" }, NOMI = { "scr-btn": "Modalità desktop", "pl-btn": "Player e radio", "fm-btn": "File e foto", "legion-btn": "Ultra Istinto", "ava-btn": "Scegli avatar", "ava-sw": "Avatar successivo", "term-btn": "Terminale", "acc-btn": "Il mio account", "hey-btn": "Hey Alisa", "pn-btn": "Disposizione", "lay-btn": "Layout" };
  const PEZZI = [["brand", "AlisAI (logo)"], ["leds", "Spie Server, PC, Casa"], ["clock", "Data e ora"]], VIA = "pezzi_nascosti", nascosti = () => { try { const a = JSON.parse(localStorage.getItem(VIA)); return Array.isArray(a) ? a : []; } catch (_) { return []; } };
  const SEZ = [["prof", "Profilo"], ["vista", "Vista"], ["str", "Strumenti"], ["aud", "Audio"], ["sis", "Sistema"]];
  try { if (!localStorage.getItem("tasti_barra_v2")) { const a = JSON.parse(localStorage.getItem(KEY)); if (Array.isArray(a)) localStorage.setItem(KEY, JSON.stringify([...new Set([...a, "lay-btn", "ava-sw"])])); localStorage.setItem("tasti_barra_v2", "1"); } } catch (_) {}
  try { if (!localStorage.getItem("tasti_barra_v4")) { const a = JSON.parse(localStorage.getItem(KEY)); if (Array.isArray(a)) localStorage.setItem(KEY, JSON.stringify([...new Set([...a, "power-btn"])])); localStorage.setItem("tasti_barra_v4", "1"); } } catch (_) {}   // STAND BY sempre a portata: prima compariva solo mentre dormiva e spariva al risveglio
  try { if (!localStorage.getItem("tasti_barra_v3")) { const a = JSON.parse(localStorage.getItem(KEY)); if (Array.isArray(a)) localStorage.setItem(KEY, JSON.stringify([...new Set([...a, "pl-btn", "fm-btn"])])); localStorage.setItem("tasti_barra_v3", "1"); } } catch (_) {}
  try { if (!localStorage.getItem("tasti_barra_v5")) { const a = JSON.parse(localStorage.getItem(KEY)); if (Array.isArray(a)) localStorage.setItem(KEY, JSON.stringify([...new Set(["scr-btn", ...a])])); localStorage.setItem("tasti_barra_v5", "1"); } } catch (_) {}   // la Scrivania a portata anche per chi aveva già scelto i tasti
  const fissati = () => { try { const a = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(a) ? a : BASE; } catch (_) { return BASE; } };
  const gestiti = () => [...hdr.querySelectorAll(":scope > .hb:not(#ai-btn)"), ...Object.keys(FUORI).map(id => $(id))].filter((e, i, a) => e && a.indexOf(e) === i);
  const attivo = el => el.classList.contains("on") || el.classList.contains("attivo");
  function barra() { const p = fissati(); for (const el of gestiti()) el.classList.toggle("hb-via", !p.includes(el.id) && !attivo(el)); document.body.classList.toggle("voce-in-barra", p.includes("voce-btn")); const n = nascosti(); for (const [id] of PEZZI) if ($(id)) $(id).classList.toggle("hb-via", n.includes(id)); document.body.classList.toggle("orologio-via", n.includes("clock")); }   // VOCE in barra rende inutile il doppione accanto alla scrittura
  const usabile = el => { const via = el.classList.contains("hb-via"); el.classList.remove("hb-via"); const ok = getComputedStyle(el).display !== "none"; if (via) el.classList.add("hb-via"); return ok; };   // rispetta stile, schermo e permessi
  const nome = el => { if (NOMI[el.id]) return NOMI[el.id]; const s = ((el.querySelector("span") || el).textContent || "").trim(); return s ? s[0] + s.slice(1).toLowerCase() : el.id; };
  const icona = el => { const v = el.querySelector("svg"); return v ? v.outerHTML.replace(/\sid="[^"]*"/g, "") : "<i>✦</i>"; };
  const tasto = (el, p) => `<div class="wt ${attivo(el) ? "acceso" : ""}"><button type="button" class="wb" data-go="${el.id}">${icona(el)}<span>${esc(nome(el))}</span></button><button type="button" class="wp ${p.includes(el.id) ? "on" : ""}" data-pin="${el.id}" aria-pressed="${p.includes(el.id)}" title="${p.includes(el.id) ? "Togli dalla barra" : "Fissa in barra"}" aria-label="${p.includes(el.id) ? "Togli dalla barra" : "Fissa in barra"}: ${esc(nome(el))}">📌</button></div>`;
  const CLASSICHE = ["imp-btn", "cfg-btn", "pl-btn", "fm-btn", "acc-btn"], classica = (b, id, ico, t, p) => usabile($(b)) ? tasto($(b), p) : riga(id, ico, t);   // voci sempre presenti; dove il tasto non c'è (telefono) resta la voce semplice
  const riga = (id, ico, t) => `<div class="wt"><button type="button" class="wb" id="${id}"><i>${ico}</i><span>${t}</span></button></div>`;
  const chiudi = () => m.classList.remove("open"), tel = /Mobile/i.test(navigator.userAgent), ruolo = store.get("admin") ? "Proprietario" : (utente ? "Utente" : "Ospite");
  function disegna() {
    const p = fissati(), tutti = gestiti().filter(usabile), gr = el => FUORI[el.id] || el.dataset.g || "str";
    m.innerHTML = `<div class="wh"><span class="wa">👤</span><div><b>${esc(utente || "Ospite")}</b><small>${ruolo} · ${tel ? "telefono" : "computer"}</small></div></div>` +
      `<div class="wg wf">${classica("imp-btn", "w-imp", "⚙", "Impostazioni", p)}${usabile($("cfg-btn")) ? tasto($("cfg-btn"), p) : ""}${riga("w-ai", "📞", chiamataAttiva() ? "Termina la chiamata con l'altra IA" : "Chiamata con un'altra IA")}${riga("w-conv", "💬", "Conversazioni")}${riga("w-suite", "🖥️", "Modalità desktop: programmi e negozio")}${riga("w-mente", "🧠", "La mia memoria")}${riga("w-att", "✅", "Cosa aspetta te")}${window.Costi && Costi.owner() ? riga("w-costi", "💶", "Budget e costi") : ""}${tasto($("pl-btn"), p)}${tasto($("fm-btn"), p)}${innerWidth > 700 ? riga("w-cerv", "🕸", "Cervello") : ""}${classica("acc-btn", "w-acct", "🔑", "Il mio account", p)}</div>` +
      `<div class="ws"></div><div class="wnota">📌 = mostra anche in barra, in alto</div>` +
      SEZ.map(([g, t]) => { const qui = tutti.filter(el => gr(el) === g && !CLASSICHE.includes(el.id)).map(el => tasto(el, p)).join(""); return qui ? `<h6>${t}</h6><div class="wg">${qui}</div>` : ""; }).join("") +
      `<h6>In barra</h6><div class="wg">${PEZZI.map(([id, t]) => `<div class="wt"><span class="wb"><span>${t}</span></span><button type="button" class="wp ${nascosti().includes(id) ? "" : "on"}" data-vedi="${id}" aria-pressed="${!nascosti().includes(id)}" aria-label="Mostra o togli: ${t}" title="${nascosti().includes(id) ? "Rimetti in barra" : "Togli dalla barra"}">👁</button></div>`).join("")}</div>` +
      `<div class="ws"></div><div class="wg">${riga("w-cambia", "🔄", "Cambia utente")}${riga("w-esci", "🚪", "Esci da qui")}${riga("w-base", "↺", "Tasti predefiniti")}</div>`;
    m.querySelectorAll("[data-go]").forEach(b => b.onclick = () => { chiudi(); $(b.dataset.go).click(); });
    m.querySelectorAll("[data-pin]").forEach(b => b.onclick = () => { const a = fissati().filter(x => x !== b.dataset.pin); if (b.getAttribute("aria-pressed") !== "true") a.push(b.dataset.pin); try { localStorage.setItem(KEY, JSON.stringify(a)); } catch (_) {} barra(); disegna(); posiziona(); });
    m.querySelectorAll("[data-vedi]").forEach(b => b.onclick = () => { const a = nascosti().filter(x => x !== b.dataset.vedi); if (b.getAttribute("aria-pressed") === "true") a.push(b.dataset.vedi); try { localStorage.setItem(VIA, JSON.stringify(a)); } catch (_) {} barra(); disegna(); posiziona(); });
    const voci = { "w-imp": () => impApri(), "w-cerv": () => cambiaLayout("sinapsi"), "w-acct": () => $("acc-btn").click(), "w-att": () => window.Attese && Attese.apri(), "w-costi": () => window.Costi && Costi.apri() };
    for (const [id, fa] of Object.entries(voci)) if ($(id)) $(id).onclick = () => { chiudi(); fa(); };
    $("w-ai").onclick = () => { chiudi(); if (window.chiamataAI) chiamataAI(); };
    $("w-conv").onclick = () => { chiudi(); ($("cv-menu") || $("cv-bar")).click(); };
    $("w-suite").onclick = () => { chiudi(); Scrivania.apri(); };
    $("w-mente").onclick = () => { chiudi(); impApri("Mente"); };
    $("w-cambia").onclick = () => { const n = (prompt("Con quale nome vuoi usare AlisAI su questo dispositivo?", utente || "") || "").trim(); if (n && n !== utente) { store.set("utente", n); location.reload(); } else chiudi(); };
    $("w-esci").onclick = () => { if (confirm("Uscire da questo dispositivo? Servirà di nuovo l'accesso per rientrare.")) { store.set("token", ""); store.set("admin", ""); store.set("utente", ""); location.reload(); } };
    $("w-base").onclick = () => { try { localStorage.removeItem(KEY); localStorage.removeItem(VIA); } catch (_) {} barra(); disegna(); posiziona(); };
  }
  function posiziona() { const r = who.getBoundingClientRect(); m.style.left = Math.max(8, Math.min(r.right - m.offsetWidth, innerWidth - m.offsetWidth - 8)) + "px"; m.style.top = Math.max(8, Math.min(r.bottom + 6, innerHeight - m.offsetHeight - 8)) + "px"; }
  function apri() { if (m.classList.contains("open")) return chiudi(); disegna(); m.classList.add("open"); posiziona(); }
  who.onclick = ev => { ev.stopPropagation(); apri(); }; who.onkeydown = ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); apri(); } };
  document.addEventListener("click", e => { if (!m.contains(e.target) && !who.contains(e.target)) chiudi(); }); document.addEventListener("keydown", e => { if (e.key === "Escape") chiudi(); });
  new MutationObserver(barra).observe(hdr, { childList: true, subtree: true, attributes: true, attributeFilter: ["class"] }); barra();   // i tasti aggiunti dopo (Disposizione, Toolkit…) e quelli che si accendono
})();
{ const vai = (id, fa, t) => { const e = $(id); if (e) { e.style.cursor = "pointer"; e.title = t; e.onclick = fa; } };   // chi mostra uno stato porta dove si cambia
  vai("l-srv", () => $("it-btn").click(), "Stato del server: apre gli strumenti tecnici"); vai("l-pc", () => impApri("Computer di casa"), "Il computer di casa: apre le sue impostazioni"); vai("l-ha", () => impApri("Casa"), "La casa: apre le impostazioni di Home Assistant"); }
$("kpi").addEventListener("click", e => { const k = e.target.closest(".k"); if (!k) return; const t = (k.querySelector("small") || {}).textContent || "", c = /meteo/i.test(t) ? "meteo" : /^casa/i.test(t) ? "casa" : /cpu|rtx|gtx|xeon|scheda|gpu/i.test(t) ? "mod" : "ia"; if (c === "ia") iaMenu(true); else if (c === "mod") impApri("Modelli"); else if (c === "casa") impApri("Casa"); else { $("input").value = "Che tempo fa domani?"; $("input").focus(); } });
function apriPlayer() { if (!window.AlisaPlayer) return; AlisaPlayer.mostra(); if (!$("mp").classList.contains("list")) $("mp-ls").click(); }   // lo riapre anche se era nascosto o ridotto
if ($("cv-bar") && $("ava-tools")) $("cv-bar").appendChild($("ava-tools"));   // − + 💬 dentro la riga della conversazione: prima le stavano sopra e coprivano la scritta
$("pl-btn").onclick = apriPlayer; $("fm-btn").onclick = () => { if (window.FileManager) FileManager.apri(); };
$("cfg-x").onclick = () => $("cfg-win").classList.remove("open");
$("cfg-reset").onclick = () => { if (confirm("Ripristinare colori, dimensioni e posizioni originali?")) { T = { ...TEMA0 }; store.set("tema", "{}"); applicaTema(); disegnaConfig(); } };
applicaTema();
if (T.stileNuovo) { const lg = T.leggera; delete T.stileNuovo; setStile(T.stile, true); if (lg && T.stile !== "basico") { T.leggera = true; store.set("tema", JSON.stringify(T)); applicaTema(); } }   // scelto nella procedura guidata: applica i valori dello stile alla prima apertura
$("c-yes").onclick = () => { $("confirm").style.display = "none"; ws.send(JSON.stringify({ type: "confirm", id: confirmId, ok: true })); };
$("c-no").onclick = () => { $("confirm").style.display = "none"; ws.send(JSON.stringify({ type: "confirm", id: confirmId, ok: false })); };
$("tok-ok").onclick = () => { store.set("token", $("tok").value.trim()); $("login").style.display = "none"; connect(); };