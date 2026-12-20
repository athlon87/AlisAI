/* ======================= Pannello destro a pagine =======================
   #p-home non è più fisso su «Casa» e «Videosorveglianza»: ogni pagina si può togliere, riordinare, rinominare e se ne aggiungono altre
   (server, sicurezza, scorciatoie, note, orologio, collegamento a una pagina tua, immagine da indirizzo). Casa e Videosorveglianza restano
   quelle di sempre (stessi elementi, quindi tutto il resto dell'app continua a funzionare) ma più complete: filtri sui dispositivi, riepilogo,
   telecamere con colonne, aggiornamento e indirizzi di immagine tuoi (utile anche senza Home Assistant).
   Le scelte restano in questo browser (localStorage «destra_v1»). Usa $, esc, store, lastTel, send, refreshCams, renderCams (index.html). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  #p-home .tabs { flex-wrap: nowrap; overflow-x: auto; align-items: center; gap: 4px; padding-bottom: 4px; scrollbar-width: thin; scroll-snap-type: x proximity; }
  #p-home .tabs button { flex: 1 0 auto; min-height: 34px; padding-left: 10px; padding-right: 10px; white-space: nowrap; scroll-snap-align: start; }
  #p-home .tabs .dw-b { flex: 0 0 34px; padding: 0; font-size: 15px; letter-spacing: 0; }
  #dw-menu { position: fixed; z-index: 70; width: min(320px, calc(100vw - 20px)); max-height: 70vh; overflow-y: auto; padding: 6px; background: rgba(4, 16, 26, .97); border: 1px solid var(--c); border-radius: 12px; box-shadow: 0 8px 40px rgba(0,0,0,.6); display: none; }
  #dw-menu.open { display: block; } #dw-menu button { display: grid; grid-template-columns: 28px 1fr; gap: 0 8px; width: 100%; text-align: left; padding: 8px 10px; border: 0; border-radius: 8px; background: transparent; color: var(--text); cursor: pointer; font: 14px var(--ui); }
  #dw-menu button:hover { background: rgba(var(--c-rgb), .12); } #dw-menu button i { grid-row: 1 / 3; font-style: normal; font-size: 20px; text-align: center; } #dw-menu button small { color: var(--muted); font-size: 12px; line-height: 1.3; } #dw-menu h6 { margin: 6px 8px 2px; font: 600 10px var(--mono); letter-spacing: .16em; color: var(--muted); text-transform: uppercase; }
  .dw-edit { margin: 0 0 12px; padding: 10px; border: 1px dashed var(--c); border-radius: 8px; background: rgba(var(--c-rgb), .05); font-size: 13px; }
  .dw-edit label { display: block; margin: 8px 0 3px; font: 600 10px var(--mono); letter-spacing: .14em; color: var(--muted); text-transform: uppercase; }
  .dw-edit input, .dw-edit select, .dw-edit textarea { width: 100%; box-sizing: border-box; padding: 7px 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 6px; font: 13px var(--ui); } .dw-edit textarea { min-height: 70px; }
  .dw-edit .az { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 10px; } .dw-edit .az button { min-height: 32px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 600 12px var(--ui); } .dw-edit .az .no { color: #ff7a7a; border-color: #ff7a7a; }
  .dw-vuoto { padding: 24px 12px; text-align: center; color: var(--muted); font-size: 13px; line-height: 1.5; }
  .dw-filtri { display: flex; flex-wrap: wrap; gap: 5px; margin: 0 0 8px; } .dw-filtri input { flex: 1 1 100%; padding: 7px 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 6px; font: 13px var(--ui); }
  .dw-filtri button { padding: 4px 10px; border-radius: 12px; border: 1px solid var(--line); background: transparent; color: var(--muted); cursor: pointer; font: 600 11px var(--mono); } .dw-filtri button.on { color: var(--c); border-color: var(--c); background: rgba(var(--c-rgb), .12); }
  .dw-riep { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 10px; } .dw-riep span { padding: 3px 9px; border-radius: 12px; border: 1px solid var(--line); font: 11px var(--mono); color: var(--muted); } .dw-riep b { color: var(--text); }
  .dw-cb { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin: 0 0 8px; } .dw-cb select { padding: 4px 6px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 6px; font: 12px var(--ui); } .dw-cb button { min-height: 28px; padding: 0 10px; border-radius: 8px; border: 1px solid var(--line); background: transparent; color: var(--c); cursor: pointer; font: 600 11px var(--mono); }
  .cam .ts { position: absolute; right: 6px; bottom: 5px; padding: 1px 6px; border-radius: 8px; background: rgba(0,0,0,.6); color: #cfe; font: 10px var(--mono); }
  .dw-sc { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 8px; } .dw-sc button { min-height: 52px; padding: 8px; border-radius: 10px; border: 1px solid var(--line); background: rgba(var(--c-rgb), .07); color: var(--text); cursor: pointer; font: 600 13px var(--ui); } .dw-sc button:hover { border-color: var(--c); }
  .dw-ora { text-align: center; padding: 12px 0; } .dw-ora b { display: block; font: 600 44px/1.1 var(--ui); letter-spacing: .04em; } .dw-ora span { color: var(--muted); font-size: 14px; }
  .dw-note { width: 100%; box-sizing: border-box; min-height: 240px; padding: 10px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px/1.5 var(--ui); resize: vertical; }
  .dw-frame { width: 100%; border: 1px solid var(--line); border-radius: 8px; background: #fff; } .dw-img { width: 100%; border-radius: 8px; border: 1px solid var(--line); display: block; }
  .dw-bar { height: 8px; border-radius: 4px; background: rgba(255,255,255,.08); overflow: hidden; margin: 3px 0 9px; } .dw-bar i { display: block; height: 100%; background: var(--c); }
  .dw-sicur .row { margin: 6px 0; }`;
  document.head.appendChild(css);
})();

const DW_TIPI = {
  casa: { nome: "Casa", icona: "🏠", fisso: true, desc: "Meteo, temperatura, luci e prese (Home Assistant e altri sistemi collegati)." },
  video: { nome: "Videosorveglianza", icona: "📹", fisso: true, desc: "Telecamere di Home Assistant e indirizzi di immagini tuoi." },
  server: { nome: "Server", icona: "🖥", desc: "CPU, RAM, dischi e servizi di AlisAI." },
  sicurezza: { nome: "Sicurezza", icona: "🛡", desc: "Porte, finestre, movimento, fumo: un colpo d'occhio." },
  scorciatoie: { nome: "Scorciatoie", icona: "⚡", desc: "Pulsanti tuoi: ognuno manda una frase ad Alisa." },
  note: { nome: "Note", icona: "📝", desc: "Un blocco appunti sempre a portata (resta in questo browser)." },
  orologio: { nome: "Orologio", icona: "🕒", desc: "Ora e data grandi e leggibili." },
  link: { nome: "Pagina web", icona: "🌐", desc: "Mostra una pagina tua (Grafana, Frigate, un pannello di casa…)." },
  immagine: { nome: "Immagine", icona: "🖼", desc: "Un'immagine da indirizzo che si aggiorna da sola (radar meteo, webcam…)." },
};
const DW = { pagine: null, attiva: null, edit: false, filtro: "tutti", q: "" };
const dwSalva = () => { try { localStorage.setItem("destra_v1", JSON.stringify({ pagine: DW.pagine, attiva: DW.attiva })); } catch (_) {} };
const dwCamCfg = () => { try { return { colonne: 1, ogni: 4, extra: [], ...JSON.parse(localStorage.getItem("destra_cam_v1") || "{}") }; } catch (_) { return { colonne: 1, ogni: 4, extra: [] }; } };
const dwCamSalva = c => { try { localStorage.setItem("destra_cam_v1", JSON.stringify(c)); } catch (_) {} };
const dwId = p => p.tipo === "casa" ? "t-casa" : p.tipo === "video" ? "t-video" : "dw-" + p.id;

function dwCarica() {
  try { const s = JSON.parse(localStorage.getItem("destra_v1") || "null"); if (s && Array.isArray(s.pagine)) { DW.pagine = s.pagine.filter(p => DW_TIPI[p.tipo]); DW.pagine.forEach(p => { if (p.titolo === "VIDEOSORVEGLIANZA") p.titolo = "TELECAMERE"; }); DW.attiva = s.attiva; } } catch (_) {}
  if (!DW.pagine) { DW.pagine = [{ id: "casa", tipo: "casa", titolo: "CASA" }, { id: "video", tipo: "video", titolo: "TELECAMERE" }]; DW.attiva = "casa"; }
}

function dwStruttura() {   // crea i contenitori delle pagine nuove e rimette in ordine quelle esistenti
  const panel = $("p-home");
  DW.pagine.forEach(p => { if (p.tipo !== "casa" && p.tipo !== "video" && !$("dw-" + p.id)) { const d = document.createElement("div"); d.className = "tab"; d.id = "dw-" + p.id; panel.appendChild(d); } });
  document.querySelectorAll("#p-home > .tab[id^=dw-]").forEach(d => { if (!DW.pagine.some(p => "dw-" + p.id === d.id)) d.remove(); });
  let vuoto = $("dw-vuoto"); if (!vuoto) { vuoto = document.createElement("div"); vuoto.id = "dw-vuoto"; vuoto.className = "dw-vuoto"; vuoto.innerHTML = "Pannello vuoto.<br>Tocca <b>＋</b> per aggiungere ciò che ti serve: casa, telecamere, server, scorciatoie, note…"; panel.appendChild(vuoto); }
  vuoto.style.display = DW.pagine.length ? "none" : "block";
}

function dwTabs() {
  const bar = document.querySelector("#p-home .tabs"); if (!bar) return;
  if (!DW.pagine.some(p => dwId(p) === DW.attiva || p.id === DW.attiva)) DW.attiva = DW.pagine[0] ? DW.pagine[0].id : null;
  bar.innerHTML = DW.pagine.map(p => `<button data-t="${dwId(p)}" data-id="${esc(p.id)}" class="${p.id === DW.attiva ? "on" : ""}" title="${esc(DW_TIPI[p.tipo].desc)}">${esc(p.titolo || DW_TIPI[p.tipo].nome)}</button>`).join("") +
    (DW.pagine.length ? `<button class="dw-b" id="dw-mod" title="Modifica questa pagina (nome, ordine, rimuovi)">✎</button>` : "") + `<button class="dw-b" id="dw-add" title="Aggiungi una pagina">＋</button>`;
  const on = bar.querySelector("button.on"); if (on && on.scrollIntoView) on.scrollIntoView({ inline: "nearest", block: "nearest" });
  bar.querySelectorAll("button[data-id]").forEach(b => b.onclick = () => { DW.attiva = b.dataset.id; DW.edit = false; dwSalva(); dwMostra(); if (b.dataset.t === "t-video" && typeof refreshCams === "function") refreshCams(); });
  const mod = $("dw-mod"); if (mod) mod.onclick = () => { DW.edit = !DW.edit; dwMostra(); };
  $("dw-add").onclick = e => { e.stopPropagation(); dwMenu($("dw-add")); };
}

function dwMostra() {
  dwStruttura(); dwTabs();
  const att = DW.pagine.find(p => p.id === DW.attiva);
  document.querySelectorAll("#p-home > .tab").forEach(t => t.classList.toggle("on", !!att && t.id === dwId(att)));
  document.querySelectorAll("#p-home .dw-edit").forEach(x => x.remove());
  if (att) { dwDisegna(att); if (DW.edit) dwForm(att); }
}

function dwMenu(ancora) {
  let m = $("dw-menu"); if (!m) { m = document.createElement("div"); m.id = "dw-menu"; document.body.appendChild(m); document.addEventListener("click", e => { if (!e.target.closest("#dw-menu")) m.classList.remove("open"); }); }
  const presenti = new Set(DW.pagine.filter(p => DW_TIPI[p.tipo].fisso).map(p => p.tipo));
  m.innerHTML = `<h6>Aggiungi una pagina</h6>` + Object.entries(DW_TIPI).filter(([k, t]) => !t.fisso || !presenti.has(k)).map(([k, t]) => `<button data-k="${k}"><i>${t.icona}</i><b>${esc(t.nome)}</b><small>${esc(t.desc)}</small></button>`).join("");
  m.classList.add("open"); const r = ancora.getBoundingClientRect(); m.style.left = Math.max(10, Math.min(r.right - m.offsetWidth, innerWidth - m.offsetWidth - 10)) + "px"; m.style.top = Math.min(r.bottom + 6, innerHeight - m.offsetHeight - 10) + "px";
  m.querySelectorAll("button").forEach(b => b.onclick = () => { const k = b.dataset.k, id = DW_TIPI[k].fisso ? k : k + "_" + Date.now().toString(36);
    DW.pagine.push({ id, tipo: k, titolo: DW_TIPI[k].nome.toUpperCase(), cfg: {} }); DW.attiva = id; DW.edit = !DW_TIPI[k].fisso && ["scorciatoie", "link", "immagine"].includes(k); dwSalva(); m.classList.remove("open"); dwMostra(); });
}

const DW_CAMPI = {   // moduli di modifica per tipo
  scorciatoie: [["voci", "textarea", "Pulsanti (uno per riga: Etichetta | frase da mandare ad Alisa)"]],
  orologio: [["h24", "select", "Formato", [["1", "24 ore"], ["0", "12 ore"]]], ["sec", "select", "Secondi", [["1", "Mostra"], ["0", "Nascondi"]]]],
  link: [["url", "text", "Indirizzo della pagina (http o https)"], ["altezza", "text", "Altezza in pixel (es. 420)"]],
  immagine: [["url", "text", "Indirizzo dell'immagine (http o https)"], ["ogni", "text", "Aggiorna ogni… secondi (0 = mai)"]],
};
function dwForm(p) {
  const pag = $(dwId(p)), f = document.createElement("div"); f.className = "dw-edit"; p.cfg = p.cfg || {};
  const campi = DW_CAMPI[p.tipo] || [], i = DW.pagine.indexOf(p);
  f.innerHTML = `<label>Nome della pagina</label><input type="text" id="dw-n" maxlength="24" value="${esc(p.titolo || "")}">` +
    campi.map(([k, tipo, et, opz]) => `<label>${esc(et)}</label>` + (tipo === "textarea" ? `<textarea data-k="${k}">${esc(p.cfg[k] || "")}</textarea>` :
      tipo === "select" ? `<select data-k="${k}">${opz.map(([v, t]) => `<option value="${v}" ${String(p.cfg[k] ?? opz[0][0]) === v ? "selected" : ""}>${t}</option>`).join("")}</select>` : `<input type="text" data-k="${k}" value="${esc(p.cfg[k] || "")}">`)).join("") +
    `<div class="az"><button id="dw-ok">Salva</button><button id="dw-sx" ${i === 0 ? "disabled" : ""}>◀ Sposta</button><button id="dw-dx" ${i === DW.pagine.length - 1 ? "disabled" : ""}>Sposta ▶</button><button class="no" id="dw-rm">${DW_TIPI[p.tipo].fisso ? "Togli dal pannello" : "Elimina"}</button></div>`;
  pag.prepend(f);
  const chiudi = () => { DW.edit = false; dwSalva(); dwMostra(); };
  $("dw-ok").onclick = () => { p.titolo = $("dw-n").value.trim().toUpperCase() || DW_TIPI[p.tipo].nome.toUpperCase(); f.querySelectorAll("[data-k]").forEach(x => { p.cfg[x.dataset.k] = x.value; }); chiudi(); };
  $("dw-sx").onclick = () => { DW.pagine.splice(i - 1, 0, DW.pagine.splice(i, 1)[0]); dwSalva(); dwMostra(); DW.edit = true; dwMostra(); };
  $("dw-dx").onclick = () => { DW.pagine.splice(i + 1, 0, DW.pagine.splice(i, 1)[0]); dwSalva(); dwMostra(); DW.edit = true; dwMostra(); };
  $("dw-rm").onclick = () => { if (!confirm(DW_TIPI[p.tipo].fisso ? "Togliere questa pagina dal pannello? Potrai rimetterla con ＋." : "Eliminare questa pagina?")) return; DW.pagine.splice(i, 1); DW.edit = false; dwSalva(); dwMostra(); };
}

/* ---------- contenuto delle pagine ---------- */
const dwOk = u => /^https?:\/\//i.test(String(u || "").trim());
function dwDisegna(p) {
  const T = typeof lastTel === "object" ? lastTel : {}, el = $(dwId(p)); if (!el) return;
  if (p.tipo === "casa") return dwCasa(el);
  if (p.tipo === "video") return dwVideo(el);
  const corpo = (el.querySelector(".dw-corpo") || (() => { const d = document.createElement("div"); d.className = "dw-corpo"; el.appendChild(d); return d; })());
  const cfg = p.cfg || {};
  if (p.tipo === "server") {
    const s = T.server || {}, dischi = T.dischi || [], serv = T.servizi || [], bar = (n, v) => `<div>${n} <b>${v ?? "—"}%</b></div><div class="dw-bar"><i style="width:${Math.min(100, v || 0)}%"></i></div>`;
    corpo.innerHTML = bar("CPU", s.cpu) + bar("RAM", s.ram) + (dischi.length ? `<div class="sect"><h4>Dischi</h4>${dischi.map(d => { const t = parseInt(d.temp), ok = d.stato === "DISK_OK";
      return `<div class="row"><span class="n">${esc(d.nome)}</span><span class="s">${isNaN(t) ? "standby" : t + "°C"}</span><span class="pill ${ok ? "ok" : "busy"}">${ok ? "OK" : esc(String(d.stato).replace("DISK_", ""))}</span></div>`; }).join("")}</div>` : "") +
      (serv.length ? `<div class="sect"><h4>Servizi</h4>${serv.map(x => `<div class="row"><span class="n">${esc(x.nome)}</span><span class="s">${esc(x.dove || "")}</span></div>`).join("")}</div>` : "");
  } else if (p.tipo === "sicurezza") {
    const sic = T.sicurezza || [], att = sic.filter(s => s.on).length;
    corpo.innerHTML = `<div class="dw-riep"><span>Sensori <b>${sic.length}</b></span><span>In allarme <b style="color:${att ? "#ff7a7a" : "inherit"}">${att}</b></span></div><div class="dw-sicur">` + (sic.map(s => `<div class="row"><span class="n">${esc(s.nome)}</span><span class="pill ${s.on ? "busy" : "ok"}">${s.on ? ({ motion: "MOVIMENTO", occupancy: "PRESENZA", smoke: "FUMO", gas: "GAS" }[s.tipo] || "APERTO") : "OK"}</span></div>`).join("") || '<div class="empty">Nessun sensore collegato. Se usi Home Assistant compariranno qui da soli.</div>') + "</div>";
  } else if (p.tipo === "scorciatoie") {
    if (corpo.dataset.fatto === JSON.stringify(cfg.voci || "")) return;
    corpo.dataset.fatto = JSON.stringify(cfg.voci || "");
    const voci = String(cfg.voci || "").split("\n").map(r => r.split("|").map(x => x.trim())).filter(r => r[0]);
    corpo.innerHTML = voci.length ? `<div class="dw-sc">${voci.map((v, i) => `<button data-i="${i}">${esc(v[0])}</button>`).join("")}</div>` : `<div class="dw-vuoto">Nessun pulsante. Tocca ✎ e scrivi una riga per pulsante:<br><code>Buonanotte | spegni le luci e dimmi cosa c'è domani</code></div>`;
    corpo.querySelectorAll("button").forEach(b => b.onclick = () => { const v = voci[+b.dataset.i]; $("input").value = v[1] || v[0]; $("input").dispatchEvent(new Event("input")); send(); });
  } else if (p.tipo === "note") {
    if (corpo.querySelector("textarea")) return;
    corpo.innerHTML = `<textarea class="dw-note" placeholder="Scrivi qui i tuoi appunti: restano in questo browser."></textarea>`;
    const ta = corpo.querySelector("textarea"); ta.value = cfg.testo || ""; let t; ta.oninput = () => { clearTimeout(t); t = setTimeout(() => { p.cfg.testo = ta.value; dwSalva(); }, 400); };
  } else if (p.tipo === "orologio") {
    const n = new Date(), h24 = cfg.h24 !== "0", sec = cfg.sec !== "0";
    corpo.innerHTML = `<div class="dw-ora"><b>${n.toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit", ...(sec ? { second: "2-digit" } : {}), hour12: !h24 })}</b><span>${n.toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</span></div>`;
  } else if (p.tipo === "link") {
    const u = String(cfg.url || "").trim(); if (corpo.dataset.u === u) return; corpo.dataset.u = u;
    corpo.innerHTML = dwOk(u) ? `<iframe class="dw-frame" style="height:${parseInt(cfg.altezza) || 420}px" src="${esc(u)}" sandbox="allow-scripts allow-same-origin allow-forms allow-popups" referrerpolicy="no-referrer"></iframe><div class="dw-riep" style="margin-top:6px"><a href="${esc(u)}" target="_blank" rel="noopener">Apri in una scheda ↗</a><span>Se resta bianca, quel sito non permette di essere incorporato: usa il link.</span></div>` : `<div class="dw-vuoto">Tocca ✎ e scrivi l'indirizzo della pagina (http o https).</div>`;
  } else if (p.tipo === "immagine") {
    const u = String(cfg.url || "").trim(); if (!dwOk(u)) { corpo.innerHTML = `<div class="dw-vuoto">Tocca ✎ e scrivi l'indirizzo dell'immagine (http o https).</div>`; return; }
    let img = corpo.querySelector("img"); if (!img) { corpo.innerHTML = `<img class="dw-img" alt=""><div class="dw-riep" style="margin-top:6px"><span id="dw-ts-${p.id}"></span></div>`; img = corpo.querySelector("img"); }
    const ogni = Math.max(0, parseInt(cfg.ogni) || 0), ora = Date.now();
    if (!img.dataset.t || (ogni && ora - +img.dataset.t > ogni * 1000)) { img.dataset.t = ora; img.src = u + (ogni ? (u.includes("?") ? "&" : "?") + "_t=" + ora : ""); $("dw-ts-" + p.id).textContent = "aggiornata " + new Date().toLocaleTimeString("it-IT"); }
  }
}

/* ---------- Casa: filtri e riepilogo ---------- */
function dwCasa(el) {
  const T = typeof lastTel === "object" ? lastTel : {}, casa = T.casa || [];
  const sez = el.querySelector(".sect:has(#tiles)"); if (!sez) return;
  if (!sez.querySelector(".dw-filtri")) {
    const f = document.createElement("div"); f.className = "dw-filtri";
    f.innerHTML = `<input type="text" placeholder="Cerca un dispositivo…" id="dw-q">` + [["tutti", "Tutti"], ["on", "Accesi"], ...Object.entries(window.CASA_TIPI_CORTI || {})].map(([k, t]) => `<button data-f="${k}" class="${DW.filtro === k ? "on" : ""}">${t}</button>`).join("");
    sez.insertBefore(f, $("tiles")); const r = document.createElement("div"); r.className = "dw-riep"; r.id = "dw-riep"; sez.insertBefore(r, f);
    f.querySelector("input").oninput = e => { DW.q = e.target.value.toLowerCase(); dwFiltra(); };
    f.querySelectorAll("button").forEach(b => b.onclick = () => { DW.filtro = b.dataset.f; f.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b)); dwFiltra(); });
  }
  const di = t => casa.filter(x => (x.tipo || (x.id.startsWith("light.") ? "luce" : "altro")) === t), conta = (t, nome) => { const g = di(t); return g.length ? `<span>${nome} <b>${g.filter(x => x.on).length}/${g.length}</b></span>` : ""; };   // le tipologie le decide il server (casa_pannello.comandi_per_tipo)
  sez.querySelectorAll(".dw-filtri button[data-f]").forEach(b => { if (!["tutti", "on"].includes(b.dataset.f)) b.hidden = !di(b.dataset.f).length; });   // solo i filtri delle tipologie che ci sono
  const riep = $("dw-riep"); if (riep) riep.innerHTML = casa.length ? Object.entries(window.CASA_TIPI_CORTI || {}).map(([t, n]) => conta(t, n)).join("") + `<span>Allarmi <b>${(T.sicurezza || []).filter(s => s.on).length}</b></span>` : "";
  dwFiltra();
}
function dwFiltra() {
  document.querySelectorAll("#tiles .tile").forEach(t => { const nm = (t.querySelector(".nm") || {}).textContent || "", ok = (!DW.q || nm.toLowerCase().includes(DW.q)) && (DW.filtro === "tutti" || (DW.filtro === "on" ? t.classList.contains("on") : t.dataset.tipo === DW.filtro)); t.style.display = ok ? "" : "none"; });
  document.querySelectorAll("#tiles .tile-g").forEach(g => { g.style.display = [...document.querySelectorAll(`#tiles .tile[data-tipo="${g.dataset.tipo}"]`)].some(t => t.style.display !== "none") ? "" : "none"; });   // un titolo senza tessere visibili non serve
}

/* ---------- Videosorveglianza: colonne, aggiornamento, indirizzi tuoi ---------- */
function dwVideo(el) {
  const c = dwCamCfg(), grid = $("cams"); if (!grid) return;
  grid.style.gridTemplateColumns = `repeat(${c.colonne}, 1fr)`;
  if (!el.querySelector(".dw-cb")) {
    const bar = document.createElement("div"); bar.className = "dw-cb";
    bar.innerHTML = `<select id="dw-col" title="Colonne"><option value="1">1 colonna</option><option value="2">2 colonne</option><option value="3">3 colonne</option></select>
      <select id="dw-ogni" title="Aggiornamento"><option value="2">ogni 2 s</option><option value="4">ogni 4 s</option><option value="10">ogni 10 s</option><option value="30">ogni 30 s</option></select><button id="dw-url" title="Aggiungi una telecamera o un'immagine da indirizzo">＋ Indirizzo</button><button id="dw-gest" title="Gestisci gli indirizzi aggiunti">Gestisci</button>`;
    el.insertBefore(bar, el.querySelector(".ptitle").nextSibling);
    $("dw-col").value = String(c.colonne); $("dw-ogni").value = String(c.ogni);
    $("dw-col").onchange = e => { const k = dwCamCfg(); k.colonne = +e.target.value; dwCamSalva(k); grid.style.gridTemplateColumns = `repeat(${k.colonne}, 1fr)`; };
    $("dw-ogni").onchange = e => { const k = dwCamCfg(); k.ogni = +e.target.value; dwCamSalva(k); dwCamTimer(); };
    $("dw-url").onclick = () => { const nome = prompt("Nome della telecamera (es. Giardino):"); if (!nome) return; const url = prompt("Indirizzo dell'immagine o dello snapshot (http o https).\nNon scrivere password se non è una rete tua:"); if (!dwOk(url)) { alert("Serve un indirizzo che inizi con http:// o https://"); return; }
      const k = dwCamCfg(); k.extra.push({ nome: nome.trim().slice(0, 30), url: url.trim() }); dwCamSalva(k); dwCamExtra(); };
    $("dw-gest").onclick = () => { const k = dwCamCfg(); if (!k.extra.length) { alert("Non hai aggiunto indirizzi."); return; } const n = prompt("Indirizzi aggiunti:\n" + k.extra.map((x, i) => `${i + 1}. ${x.nome}`).join("\n") + "\n\nScrivi il numero da eliminare (vuoto = niente):"); const i = parseInt(n) - 1;
      if (k.extra[i] && confirm(`Eliminare «${k.extra[i].nome}»?`)) { k.extra.splice(i, 1); dwCamSalva(k); dwCamExtra(); } };
  }
  if (grid.querySelectorAll(".cam[data-extra]").length !== c.extra.length) dwCamExtra();   // solo se è cambiato qualcosa: niente sfarfallio
}
function dwCamExtra() {
  const grid = $("cams"); if (!grid) return; const k = dwCamCfg();
  grid.querySelectorAll(".cam[data-extra]").forEach(x => x.remove());
  if (k.extra.length) { grid.querySelectorAll(".empty").forEach(x => x.remove()); }
  k.extra.forEach((x, i) => { const d = document.createElement("div"); d.className = "cam"; d.dataset.extra = i; d.dataset.n = x.nome; d.innerHTML = `<img alt=""><div class="lbl">${esc(x.nome)}</div><div class="ts"></div>`; grid.appendChild(d);
    d.onclick = () => { $("viewer-cap").textContent = "● " + x.nome; $("viewer").style.display = "grid"; $("viewer-img").src = x.url + (x.url.includes("?") ? "&" : "?") + "_t=" + Date.now(); }; });
  dwCamAgg();
}
function dwCamAgg() {   // aggiorna le anteprime (di Home Assistant e tue) solo se la pagina è visibile
  const v = $("t-video"); if (!v || !v.classList.contains("on") || document.hidden) return;
  const tok = encodeURIComponent(store.get("token") || ""), k = dwCamCfg(), ora = new Date().toLocaleTimeString("it-IT");
  document.querySelectorAll("#cams .cam").forEach(el => { const img = el.querySelector("img"); if (!img) return;
    const src = el.dataset.extra !== undefined ? (u => u + (u.includes("?") ? "&" : "?") + "_t=" + Date.now())(k.extra[+el.dataset.extra].url) : `/api/camera/${el.dataset.id}?token=${tok}&t=${Date.now()}`;
    img.onload = () => { let t = el.querySelector(".ts"); if (!t) { t = document.createElement("div"); t.className = "ts"; el.appendChild(t); } t.textContent = new Date().toLocaleTimeString("it-IT"); };
    img.src = src; });
}
let dwCamT = null;
function dwCamTimer() { clearInterval(dwCamT); dwCamT = setInterval(dwCamAgg, Math.max(2, dwCamCfg().ogni) * 1000); }

/* ---------- aggancio all'app ---------- */
function dwAgg() {   // a ogni telemetria e ogni secondo: ridisegna le pagine che dipendono dai dati
  const att = DW.pagine && DW.pagine.find(p => p.id === DW.attiva);
  if (!att || DW.edit) return;
  dwDisegna(att);
}
(function dwAvvio() {
  if (!$("p-home")) return;
  dwCarica(); dwMostra();
  if (typeof window.refreshCams === "function") window.refreshCams = dwCamAgg;   // le anteprime seguono l'intervallo scelto
  const rc = window.renderCams; if (typeof rc === "function") window.renderCams = function (l) { rc(l); if (typeof camTimer !== "undefined") { clearInterval(camTimer); } dwCamTimer(); dwCamExtra(); };
  dwCamTimer(); setInterval(() => { if (DW.attiva && ["orologio"].includes((DW.pagine.find(p => p.id === DW.attiva) || {}).tipo)) dwAgg(); }, 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) dwCamAgg(); });
})();
