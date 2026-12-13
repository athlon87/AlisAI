/* ======================= sezione TECNICO: comandi di rete e test completo ======================= */
const IT_CMD = [
  ["DIAGNOSI", [["test", "TEST COMPLETO", "rete, casa, PC in uso, server Unraid, Alisa", [], "big"], ["test_sp", "Test completo + speedtest", "come sopra, con la misura di velocità", []],
    ["sez:rete", "Solo rete e Internet", "router, DNS, ping, MTU", []], ["sez:casa", "Solo domotica", "Home Assistant, dispositivi, batterie", []], ["sez:pc", "Solo PC in uso", "CPU, RAM, scheda video", []], ["sez:server", "Solo server Unraid", "dischi, Docker, schede, notifiche", []], ["sez:alisa", "Solo Alisa", "cervelli, memoria, IA esterna", []]]],
  ["VELOCITÀ", [["velocita", "Speedtest Ookla (Italia)", "sceglie un server italiano vicino · ~1 minuto", []]]],
  ["RETE", [["ping", "Ping", "perdita e tempi", [["host", "google.com"], ["pacchetti", "5"]]], ["traccia", "Traceroute", "dove rallenta il percorso", [["host", "google.com"]]], ["rotte", "Indirizzi e rotte (ip route)", "IP, gateway, DNS", []],
    ["dns", "Prova DNS", "sistema, router, 1.1.1.1, 8.8.8.8", [["nome", "google.com"]]], ["porta", "Porta TCP", "è raggiungibile?", [["host", "192.168.1.10"], ["porta", "8765"]]], ["http", "Sito web e certificato SSL", "stato, tempo, scadenza", [["url", "https://www.google.com"]]],
    ["mtu", "MTU massima", "frammentazione, VPN", [["host", "1.1.1.1"]]], ["ascolto", "Porte in ascolto", "servizi attivi su questa macchina", []], ["vicini", "Dispositivi vicini (ARP)", "IP e MAC già visti", []], ["ippub", "IP pubblico e provider", "da dove esci", []], ["wifi", "Wi-Fi del PC", "segnale e velocità di collegamento", []]]],
];
const IT_ICO = { ok: "✓", warn: "⚠", ko: "✗", info: "·" };
let itTesto = "", itBusy = false;
function itDisegnaNav() {
  $("it-nav").innerHTML = IT_CMD.map(([cat, cmds]) => `<h5>${cat}</h5>` + cmds.map(([id, nome, sub, args, big]) =>
    `<button class="cmd ${big || ""}" data-id="${id}">${esc(nome)}<small>${esc(sub)}</small></button>` +
    (args.length ? `<div class="it-arg" data-for="${id}" style="display:none">${args.map(([k, v]) => `<input data-k="${k}" value="${esc(v)}" placeholder="${k}">`).join("")}<button class="cmd" style="width:auto;margin:0" data-go="${id}">▶</button></div>` : "")).join("")).join("");
  $("it-nav").querySelectorAll("button.cmd[data-id]").forEach(b => b.onclick = () => {
    const id = b.dataset.id, box = $("it-nav").querySelector(`.it-arg[data-for="${id}"]`);
    $("it-nav").querySelectorAll("button.cmd").forEach(x => x.classList.toggle("on", x === b));
    if (box) { $("it-nav").querySelectorAll(".it-arg").forEach(x => x.style.display = x === box ? "flex" : "none"); box.querySelector("input").focus(); return; }
    itEsegui(id, {}); });
  $("it-nav").querySelectorAll("[data-go]").forEach(b => b.onclick = () => { const a = {}; b.parentElement.querySelectorAll("input").forEach(i => a[i.dataset.k] = i.value.trim()); itEsegui(b.dataset.go, a); });
  $("it-nav").querySelectorAll(".it-arg input").forEach(i => i.addEventListener("keydown", e => { if (e.key === "Enter") i.parentElement.querySelector("[data-go]").click(); }));
}
function itEsegui(id, args) {
  if (itBusy) return; itBusy = true; itTesto = "";
  const out = $("it-out");
  if (id === "test" || id === "test_sp") { out.innerHTML = '<div class="it-p" id="it-prog">Test completo in corso…</div><div id="it-secs"></div>'; webSend({ type: "it_test", speedtest: id === "test_sp" }); }
  else if (id.startsWith("sez:")) { out.innerHTML = '<div class="it-p" id="it-prog">Controllo…</div><div id="it-secs"></div>'; webSend({ type: "it_sez", id: id.slice(4) }); }
  else { out.innerHTML = `<div class="it-t">${esc(id.toUpperCase())}</div><div class="it-p" id="it-prog">In esecuzione…</div><pre id="it-pre"></pre>`; webSend({ type: "it_cmd", cmd: id, args }); }
}
function itSezione(e) {
  const box = $("it-secs"); if (!box) return;
  itTesto += `\n== ${e.titolo} ==\n` + e.voci.map(v => ` ${IT_ICO[v.s]} ${v.t}: ${v.d}`).join("\n");
  box.insertAdjacentHTML("beforeend", `<div class="it-sez"><h4>${esc(e.titolo.toUpperCase())}</h4>${e.voci.map(v => `<div class="it-v ${v.s}"><i>${IT_ICO[v.s]}</i><b>${esc(v.t)}</b><span>${esc(v.d)}</span></div>`).join("")}</div>`);
}
function itFine(e) {
  itBusy = false; const p = $("it-prog"); if (p) p.remove();
  const secs = $("it-secs"); if (!secs) return;
  const ko = secs.querySelectorAll(".it-v.ko").length, w = secs.querySelectorAll(".it-v.warn").length;
  secs.insertAdjacentHTML("afterbegin", `<div class="it-res ${ko ? "ko" : w ? "warn" : "ok"}">${ko ? `✗ ${ko} problemi` : w ? "⚠ nessun problema grave" : "✓ tutto a posto"}${ko || w ? ` · ${w} avvisi` : ""}</div>`);
  secs.insertAdjacentHTML("beforeend", `<div class="it-az"><button id="it-ai">CHIEDI AD ALISA COSA NON VA</button><button id="it-copia">COPIA IL REPORT</button></div>`);
  $("it-ai").onclick = () => { add("user", "Spiegami il risultato del test di rete e sistemi"); webSend({ type: "it_ai", testo: itTesto.trim() }); $("it-win").classList.remove("open"); };
  $("it-copia").onclick = () => { try { navigator.clipboard.writeText(itTesto.trim()); $("it-copia").textContent = "COPIATO ✓"; } catch (_) {} };
}
function itOut(e) {
  itBusy = false; const p = $("it-prog"); if (p) p.remove(); const pre = $("it-pre");
  if (pre) pre.textContent = e.testo + `\n\n— ${e.s} s`;
}
$("it-btn").onclick = () => { $("it-win").classList.add("open"); if (!$("it-nav").children.length) itDisegnaNav(); };
// ---- Flussi: sentinelle attive, ultimo esito, avvisi recenti, flussi n8n collegati
const GRAV_COL = { grave: "var(--bad,#ff5470)", attenzione: "var(--warn,#ffb400)", info: "var(--dim,#8aa)" };
const flQuando = t => { if (!t) return "mai"; const m = Math.round((Date.now() / 1000 - t) / 60); return m < 1 ? "ora" : m < 90 ? m + " min fa" : m < 2880 ? Math.round(m / 60) + " h fa" : Math.round(m / 1440) + " giorni fa"; };
async function flCarica() {
  const c = $("fl-corpo");
  try {
    const r = await fetch("/api/flussi?" + authQ() + adminQ()); if (!r.ok) throw new Error(r.status === 503 ? "le sentinelle si stanno avviando…" : "non disponibile");
    const q = await r.json();
    c.innerHTML = `<h3>Sentinelle ${q.attive ? "attive" : "<span style='color:var(--warn)'>spente</span>"}</h3>
      <div class="n">Orario silenzioso ${esc(q.silenzio)}${q.in_silenzio ? " (adesso)" : ""} · riepilogo alle ${esc(q.riepilogo_ora)} · ${q.in_coda} novità in attesa del riepilogo. Solo gli avvisi <b>gravi</b> possono svegliarti.</div>
      <div style="margin:10px 0">` + q.fonti.map(f => `<div class="cfg-r imp-r"><label>${f.icona} ${esc(f.nome)} ${f.attiva ? "" : "<i>(spenta)</i>"}</label>
        <div>${esc(f.esito)} · ultimo controllo: ${flQuando(f.ultimo)}${f.ogni_min ? " · ogni " + f.ogni_min + " min" : ""} · avvisi: ${f.avvisi}${f.automatica ? ` <button class="btn sm" data-fl="${f.id}">PROVA ORA</button>` : ""}</div></div>`).join("") +
      `</div><button class="btn sm" data-fl="grave">AVVISO GRAVE DI PROVA</button> <span class="n">arriva anche su Telegram, con suono</span>
      <h3 style="margin-top:18px">Ultimi avvisi</h3>` + (q.avvisi.length ? q.avvisi.map(a => `<div style="margin:5px 0;border-left:3px solid ${GRAV_COL[a.gravita] || "#888"};padding-left:9px"><b>${esc(a.gravita)}</b> · ${esc(a.fonte)} · ${flQuando(a.t)} · <span class="n">${esc(a.consegna || "")}</span><br>${esc(a.testo)}</div>`).join("") : `<div class="n">Ancora nessun avviso.</div>`) +
      `<h3 style="margin-top:18px">Flussi n8n</h3><div class="n">${q.n8n.url ? "Indirizzo: " + esc(q.n8n.url) : "n8n non configurato (Impostazioni → n8n)."} · webhook in ingresso: <code>${esc(q.n8n.webhook)}</code> (intestazione X-AlisAI-Token${q.n8n.token ? ": <code>" + esc(q.n8n.token) + "</code>" : ", visibile al proprietario"})</div>` +
      (q.n8n.flussi.length ? q.n8n.flussi.map(f => `<div style="margin:4px 0">🔗 <b>${esc(f.nome)}</b> ${f.locale ? "" : "<span style='color:var(--bad,#ff5470)'>— indirizzo fuori dalla rete di casa: non verrà lanciato</span>"}</div>`).join("") : `<div class="n">Nessun flusso collegato.</div>`);
    c.querySelectorAll("[data-fl]").forEach(b => b.onclick = async () => { b.disabled = true; b.textContent = "…"; try { await fetch("/api/flussi/prova?" + authQ() + "&fonte=" + b.dataset.fl, { method: "POST" }); } catch (e) { } flCarica(); });
  } catch (e) { c.textContent = e.message || "Non riesco a leggere le sentinelle."; }
}
$("fl-btn").onclick = () => { $("fl-win").classList.add("open"); flCarica(); }; $("fl-x").onclick = () => $("fl-win").classList.remove("open"); $("fl-rf").onclick = flCarica;
$("it-x").onclick = () => $("it-win").classList.remove("open");
/* ======================= teardown di un sito ======================= */
const TD_PASSI = ["Apro il sito in un browser pulito", "Aspetto che si carichi", "Osservo mentre scorro la pagina", "Leggo il codice", "Scatto un'istantanea", "Elenco tutto ciò che ha caricato", "Riconosco lo stack tecnologico", "Scrivo il report"];
let tdRis = null;
function tdApri(url) { $("td-win").classList.add("open"); if (url) $("td-url").value = url; if (!tdRis) $("td-corpo").innerHTML = '<div class="avhelp" style="text-align:center;margin-top:40px">Scrivi l\'indirizzo di un sito pubblico e premi ANALIZZA: Alisa lo apre in un browser vero, osserva cosa carica, scatta un\'istantanea e ti dice com\'è fatto (librerie, framework, 3D e animazioni, risorse, domini, API). Il report resta nelle tue note.</div>'; setTimeout(() => $("td-url").focus(), 50); }
function tdPassi(i) { $("td-corpo").innerHTML = TD_PASSI.map((t, k) => `<div class="passo ${k < i ? "fatto" : k === i ? "corso" : ""}"><i>${k < i ? "✓" : k === i ? "●" : "○"}</i><span>${esc(t)}</span></div>`).join(""); }
function tdAvvia() { const u = $("td-url").value.trim(); if (!u) return; tdRis = null; tdPassi(0); webSend({ type: "teardown_avvia", url: u }); }
function tdFine(r) {
  tdRis = r; const mb = r.kb_totali / 1024, sk = r.script_kb / 1024;
  $("td-corpo").innerHTML = `<div class="td-card"><h4>TEARDOWN <span>${esc(r.titolo)}</span></h4><div class="avhelp">✓ Smontato in ${r.durata_s} s · ${r.passi} passi · <span style="opacity:.7">${esc(r.url)}</span></div>` +
    (r.schermata ? `<img src="/${esc(r.schermata)}" alt="">` : "") + `<div class="sg-h">STACK</div>${(r.stack.length ? r.stack : ["nessuna tecnologia riconosciuta"]).map(s => `<span class="td-chip">${esc(s)}</span>`).join("")}` +
    `<div style="margin-top:14px;font:13px var(--mono)"><b>${r.richieste}</b> richieste · <b>${mb.toFixed(1)} MB</b> · <b>${r.script_n}</b> script · <b>${sk.toFixed(1)} MB</b>${r.salvato ? ' <span style="color:var(--ok)">✓ salvato nelle tue note</span>' : ""}</div>` +
    `<button class="td-big" id="td-leggi">Leggi il report completo</button></div>`;
  $("td-leggi").onclick = () => { $("td-corpo").innerHTML = `<div id="td-rep">${tdMd(r.report)}</div>`; };
}
function tdMd(t) { return t.split("\n").map(l => l.startsWith("# ") ? `<h1>${esc(l.slice(2))}</h1>` : l.startsWith("## ") ? `<h2>${esc(l.slice(3))}</h2>` : l.startsWith("- ") ? `<li>${esc(l.slice(2))}</li>` : l.trim() ? `<p>${esc(l)}</p>` : "").join(""); }
$("td-btn").onclick = () => { $("web-win").classList.remove("open"); tdApri(); }; $("td-x").onclick = () => $("td-win").classList.remove("open"); $("td-go").onclick = tdAvvia;
$("td-url").addEventListener("keydown", e => { if (e.key === "Enter") tdAvvia(); });