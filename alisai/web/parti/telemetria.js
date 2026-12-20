/* ======================= pannelli (telemetria) ======================= */
const ICON_BULB = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M9 18h6M10 21h4M12 3a6 6 0 00-3.5 10.9c.6.5 1 1.2 1 2V17h5v-1.1c0-.8.4-1.5 1-2A6 6 0 0012 3z"/></svg>';
const ICON_PLUG = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 01-12 0V8zM12 17v4"/></svg>';
function gauge(id, v) { $("g-" + id).style.strokeDashoffset = 264 - 264 * Math.min(100, v) / 100; $("v-" + id).textContent = v + "%"; }
function weatherIcon(code, day) {
  const sun = '<circle cx="32" cy="30" r="11" fill="none" stroke="#ffd166" stroke-width="3"/><g stroke="#ffd166" stroke-width="3" stroke-linecap="round">' +
    [0,45,90,135,180,225,270,315].map(a => { const r = a * Math.PI / 180; return `<line x1="${32+Math.cos(r)*16}" y1="${30+Math.sin(r)*16}" x2="${32+Math.cos(r)*21}" y2="${30+Math.sin(r)*21}"/>`; }).join("") + "</g>";
  const moon = '<path d="M38 14a16 16 0 1012 24A13 13 0 0138 14z" fill="none" stroke="#cfe3ff" stroke-width="3"/>';
  const cloud = '<path d="M20 46h26a9 9 0 000-18 13 13 0 00-25-3 10 10 0 00-1 21z" fill="rgba(15,40,60,.9)" stroke="var(--c)" stroke-width="2.5"/>';
  const rain = '<g stroke="var(--c)" stroke-width="2.5" stroke-linecap="round"><line x1="24" y1="52" x2="21" y2="59"/><line x1="33" y1="52" x2="30" y2="59"/><line x1="42" y1="52" x2="39" y2="59"/></g>';
  const bolt = '<path d="M33 48l-6 9h6l-3 7 9-11h-6l3-5z" fill="#ffd166"/>';
  if (code <= 1) return day ? sun : moon;
  if (code <= 3 || code === 45 || code === 48) return (day ? '<g transform="translate(-8,-8) scale(.8)">' + sun + "</g>" : "") + cloud;
  if (code >= 95) return cloud + bolt;
  return cloud + rain;
}
let lastTel = {};
// ogni singolo core della CPU: una barretta per core, alta quanto è occupato (colore più caldo oltre il 70% e il 90%)
function coreBarre(l) {
  if (!Array.isArray(l) || l.length < 2) return "";
  return `<div class="cores" title="Uso di ogni singolo core">` + l.map((v, i) => `<i class="${v >= 90 ? "alto" : v >= 70 ? "medio" : ""}" title="Core ${i}: ${v}%"><u style="height:${Math.max(4, Math.min(100, v))}%"></u></i>`).join("") + `</div>`;
}
// tipologie di luci e interruttori nel pannello CASA, nell'ordine del server: titolo del gruppo e nome corto del filtro
window.CASA_TIPI = { luce: "Luci", presa: "Prese e relè", elettrodomestico: "Elettrodomestici", telecamera: "Telecamere e citofono",
  animali: "Animali (cibo e lettiera)", robot: "Robot aspirapolvere", computer: "Luci del computer", altro: "Altri interruttori" };
window.CASA_TIPI_CORTI = { luce: "Luci", presa: "Prese", elettrodomestico: "Elettrodomestici", telecamera: "Telecamere", animali: "Animali", robot: "Robot", computer: "PC", altro: "Altro" };
function telemetry(e) {
  lastTel = { ...lastTel, ...e };
  if ("tutto_locale" in e) ttLocaleSet(e.tutto_locale);
  if ("notte" in e) { try { hudAgg(); notteSpia(); } catch (_) {} }
  if (e.server) { gauge("cpu", e.server.cpu); gauge("ram", e.server.ram); $("m-cpu").textContent = e.server.cpu + "%"; }
  if (e.ia) renderIA(e.ia); else if ((e.server || e.sensori) && lastNodes.length) renderIA(lastNodes);
  renderKpi();
  if (typeof dwAgg === "function") dwAgg();   // pannello destro a pagine (web/widget.js)
  if (e.servizi) $("services").innerHTML = e.servizi.map(s => `<div class="svc"><span>${esc(s.nome)}</span><span>${esc(s.dove)}<br>${esc(s.modello)}</span></div>`).join("");
  if (e.telecamere) renderCams(e.telecamere);
  if (e.sicurezza) $("secur").innerHTML = e.sicurezza.map(s => `<div class="row"><span class="n">${esc(s.nome)}</span>` +
    `<span class="pill ${s.on ? "busy" : "ok"}">${s.on ? ({ motion: "MOVIMENTO", occupancy: "PRESENZA", smoke: "FUMO", gas: "GAS" }[s.tipo] || "APERTO") : "OK"}</span></div>`).join("") ||
    '<div class="empty">Nessun sensore di porte o movimento in Home Assistant.</div>';
  if (e.dischi) $("disks").innerHTML = e.dischi.map(d => { const t = parseInt(d.temp); const ok = d.stato === "DISK_OK";
    return `<div class="row"><span class="n">${esc(d.nome)}</span><span class="s">${isNaN(t) ? "standby" : t + "°C"}</span>` +
      `<span class="barretta"><i style="width:${isNaN(t) ? 0 : Math.min(100, t / 60 * 100)}%;${t >= 50 ? "background:var(--warn)" : ""}"></i></span>` +
      `<span class="pill ${ok ? "ok" : "busy"}">${ok ? "OK" : esc(d.stato.replace("DISK_", ""))}</span></div>`; }).join("");
  if (e.archivio) { $("a-docs").textContent = e.archivio.documenti.toLocaleString("it-IT"); $("a-chunks").textContent = e.archivio.brani.toLocaleString("it-IT"); }
  if (e.meteo) { $("w-temp").innerHTML = e.meteo.temp + "<sup>°</sup>"; $("w-sky").textContent = e.meteo.cielo; $("w-city").textContent = e.meteo.citta;
    $("wicon").innerHTML = weatherIcon(e.meteo.codice, e.meteo.giorno); $("m-weather").textContent = e.meteo.temp + "°"; }
  $("h-temp").textContent = lastTel.temp_casa != null ? lastTel.temp_casa + "°" : "—";
  casaExtra(lastTel);
  if (e.casa) {
    $("l-ha").classList.toggle("on", e.casa.length > 0);
    $("l-ha").classList.toggle("off", !e.casa.length);
    $("l-ha").title = e.casa.length > 0 ? `Casa smart collegata (${e.casa.length} dispositivi)` : "Casa smart non configurata (facoltativa)";
    // «luci accese» = solo le luci vere della casa (non i LED del PC, non gli interruttori di telecamere, animali, robot)
    const on = e.casa.filter(x => x.on).length, luciOn = e.casa.filter(x => x.on && (x.tipo ? x.tipo === "luce" : /^light\./.test(x.id))).length;
    $("h-on").textContent = luciOn; $("m-lights").textContent = luciOn; $("home-sum").textContent = `${on}/${e.casa.length} ATTIVI`;
    const tiles = $("tiles");
    const TIPI = window.CASA_TIPI;   // l'ordine arriva già dal server (casa_pannello.comandi_per_tipo)
    const tipoDi = x => TIPI[x.tipo] ? x.tipo : (x.id.startsWith("light.") ? "luce" : "altro");
    let ultimo = "";
    tiles.innerHTML = e.casa.map(x => { const t = tipoDi(x); let h = "";
      if (t !== ultimo) { ultimo = t; const g = e.casa.filter(y => tipoDi(y) === t); h = `<div class="tile-g" data-tipo="${t}">${TIPI[t]}<span>${g.filter(y => y.on).length}/${g.length}</span></div>`; }
      return h + `<div class="tile ${x.on ? "on" : ""}" data-id="${esc(x.id)}" data-tipo="${t}">${x.id.startsWith("light.") ? ICON_BULB : ICON_PLUG}` +
      `<div class="nm">${esc(x.nome)}</div><div class="st">${x.on ? "ACCESO" : "SPENTO"}</div></div>`; }).join("") ||
      '<div class="s">Nessun dispositivo</div>';
    tiles.querySelectorAll(".tile").forEach(t => t.onclick = () => { t.classList.toggle("on"); blip(t.classList.contains("on") ? 1200 : 600);
      ws && ws.readyState === 1 && ws.send(JSON.stringify({ type: "toggle", entity_id: t.dataset.id })); });
  }
}
function casaExtra(e) {
  const riga = (n, v) => `<div class="row"><span class="n">${esc(n)}</span><span class="s">${esc(v)}</span></div>`;
  const metti = (id, html) => { $("s-" + id).hidden = !html; $("h-" + id).innerHTML = html; };
  const c = e.consumo || {}, est = e.esterno || {}, nv = e.novita || {}, it = v => v.toLocaleString("it-IT");
  metti("energia", (c.w != null ? riga("Casa adesso", it(c.w) + " W") : "") + (c.oggi != null ? riga("Oggi, da mezzanotte", it(c.oggi) + " kWh") : "") +
    (c.altri || []).map(x => riga(x.nome, it(x.w) + " W")).join(""));
  metti("temps", (est.temp != null ? riga("Fuori", it(est.temp) + "°" + (est.umidita != null ? " · " + est.umidita + "% um." : "")) : "") +
    (e.temps || []).map(x => riga(x.nome, it(x.v) + "°")).join(""));
  metti("novita", (nv.nuovi || []).map(n => riga(n, "nuovo")).join("") + (nv.da_configurare || []).map(n => riga(n, "da configurare in Home Assistant")).join("") +
    (nv.n_giu ? riga("Non raggiungibili: " + (nv.irraggiungibili || []).join(", "), String(nv.n_giu)) : ""));
}
function ring(v, cls, label, txt) {
  const p = Math.max(0, Math.min(100, v || 0)), off = 138 - 138 * p / 100;
  return `<div class="ring2"><svg viewBox="0 0 54 54"><circle class="tr" cx="27" cy="27" r="22"/>` +
    `<circle class="br ${cls}" cx="27" cy="27" r="22" stroke-dasharray="138" stroke-dashoffset="${off}"/></svg>` +
    `<i>${txt ?? (v == null ? "—" : p + "%")}</i><small>${label}</small></div>`;
}
const STATO = { elabora: ["run", "ELABORA"], pronta: ["ok", "PRONTA"], inuso: ["inuso", "IN USO"], occupata: ["inuso", "IN USO"],
                offline: ["off", "OFFLINE"] };
let lastNodes = [], usoPrima = {}, usoStoria = [], cardMin = (() => { try { return JSON.parse(store.get("cardmin") || "{}"); } catch (_) { return {}; } })();
const tipoNodo = n => n.nome === "Claude" ? "cloud" : (/xeon|cpu/i.test(n.gpu || "") ? "cpu" : "gpu");
const secTxt = s => { s = Math.max(0, Math.round(s)); return s >= 60 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${s} s`; };
function renderIA(nodes) {
  lastNodes = nodes;
  const s = lastTel.server || {}, z = lastTel.sensori || {};
  // storico degli usi: quando una scheda smette di lavorare si ricorda per chi e per quanto
  for (const n of nodes) { const prima = usoPrima[n.nome];
    if (n.stato === "elabora" && !prima) usoPrima[n.nome] = { da: n.da || Date.now() / 1000, per: (n.per || []).filter(Boolean).join(", ") };
    else if (n.stato !== "elabora" && prima) { usoStoria.unshift({ nome: n.nome, gpu: (n.gpu || n.nome).replace("NVIDIA GeForce ", ""), per: prima.per, dur: Date.now() / 1000 - prima.da, fine: new Date() }); usoStoria.length = Math.min(usoStoria.length, 8); delete usoPrima[n.nome]; } }
  const nome = n => esc((n.gpu || n.nome).replace("NVIDIA GeForce ", "") || n.nome);
  // ---- pagina SCHEDE: una scheda per ogni cervello (la CPU del server è la sua scheda, senza doppioni)
  const haCpu = nodes.some(n => tipoNodo(n) === "cpu");
  $("nodes").innerHTML = nodes.map(n => {
    const [cls, lbl] = STATO[n.stato] || STATO.offline, k = tipoNodo(n);
    const gpu = (n.gpu || "").replace("NVIDIA GeForce ", "") || (n.nome === "Claude" ? (n.etichetta && n.etichetta !== "Claude" ? n.etichetta : "Anthropic") : "");
    const vram = n.vram_tot ? Math.round(100 * n.vram_usata / n.vram_tot) : null;
    const m = (n.caricati || [])[0];
    const chips = n.nome === "Claude"
      ? `<span class="m">${esc(n.modello)}</span><span>cloud</span><span>ragionamento adattivo</span>`
      : (m ? `<span class="m">${esc(m.nome)}</span><span>${esc(m.peso)}</span><span>${esc(m.quant)}</span><span>${m.gb} GB</span><span>${m.in_gpu}% in VRAM</span>`
           : `<span class="m">${esc(n.modello)}</span><span>non caricato</span>`);
    let meters, mini;
    if (k === "cloud") {
      meters = `<div class="meters">${ring(n.stato === "elabora" ? 100 : 0, "", "CLOUD", n.stato === "elabora" ? "ON" : "—")}<div class="facts">` +
        `Oggi: <b>${(n.uso_oggi || {}).richieste || 0}</b> richieste<br><b>${(((n.uso_oggi || {}).in || 0) / 1000).toFixed(1)}k</b> token in · ` +
        `<b>${(((n.uso_oggi || {}).out || 0) / 1000).toFixed(1)}k</b> out<br>modalità <b>${esc((n.politica || "").toUpperCase())}</b></div></div>`;
      mini = `oggi <b>${(n.uso_oggi || {}).richieste || 0}</b> richieste<i><u style="width:${n.stato === "elabora" ? 100 : 0}%"></u></i>`;
    } else if (k === "cpu") {
      const ramTxt = s.ram_usata_gb != null && s.ram_gb ? `<b>${s.ram_usata_gb}</b> / ${s.ram_gb} GB RAM` : (s.ram_gb ? `${s.ram_gb} GB RAM` : "");
      const coreTxt = `${z.core_fisici ? `${z.core_fisici}C/` : ""}${z.core || "?"}T${z.freq_ghz ? ` · ${z.freq_ghz} GHz` : ""}`;
      meters = `<div class="meters">${ring(s.cpu, "", "CPU")}${ring(s.ram, "vram", "RAM")}<div class="facts">` +
        `${z.temp_cpu ? `CPU <b>${z.temp_cpu}°C</b>${z.temp_core_max ? ` · max <b>${z.temp_core_max}°C</b>` : ""}<br>` : ""}` +
        `${s.core_max != null ? `picco core <b>${s.core_max}%</b> · ` : ""}${(z.carico || []).length ? `carico <b>${z.carico.map(x => x.toFixed(1)).join(" ")}</b><br>` : ""}` +
        `${ramTxt ? ramTxt + " · " : ""}${coreTxt}<br>${esc(n.dove)}</div></div>${coreBarre(s.core)}`;
      mini = `CPU <b>${s.cpu ?? "—"}%</b> · RAM <b>${s.ram ?? "—"}%</b>${s.ram_usata_gb != null && s.ram_gb ? ` (${s.ram_usata_gb}/${s.ram_gb}G)` : ""}${z.temp_cpu ? ` · ${z.temp_cpu}°C` : ""}<i><u style="width:${s.cpu || 0}%"></u></i>`;
    } else {
      const cpc = n.cpu_pc || {};
      const vramGb = n.vram_tot ? `<b>${(n.vram_usata / 1024).toFixed(1)}</b> / ${(n.vram_tot / 1024).toFixed(1).replace(/\.0$/, "")} GB (${vram}%)` : "";
      const hwExtra = [n.temp != null ? `<b>${n.temp}°C</b>` : "", n.watt != null ? `<b>${n.watt} W</b>` : "", n.fan != null ? `ventola <b>${n.fan}%</b>` : "", n.clock_mhz ? `<b>${n.clock_mhz} MHz</b>` : ""].filter(Boolean).join(" · ");
      const pcCpuTxt = cpc.uso != null ? `CPU PC <b>${cpc.uso}%</b>${cpc.core_max != null ? ` (max <b>${cpc.core_max}%</b>)` : ""}${cpc.temp != null ? ` · <b>${cpc.temp}°C</b>` : ""}${cpc.core_fisici ? ` · ${cpc.core_fisici}C/${cpc.thread || cpc.core_fisici}T` : ""}${cpc.freq_ghz ? ` · ${cpc.freq_ghz} GHz` : ""}<br>` : "";
      const pcRamTxt = cpc.ram != null ? `RAM PC <b>${cpc.ram_usata_gb != null && cpc.ram_tot_gb ? `${cpc.ram_usata_gb} / ${cpc.ram_tot_gb} GB (${cpc.ram}%)` : `${cpc.ram}%`}</b><br>` : "";
      meters = `<div class="meters">${ring(n.uso, "", "GPU")}${ring(vram, "vram", "VRAM")}<div class="facts">` +
        `${vramGb ? `VRAM ${vramGb}<br>` : ""}` +
        `${hwExtra ? `${hwExtra}<br>` : ""}` +
        `${pcCpuTxt}${pcRamTxt}${esc(n.dove)}</div></div>`;
      mini = `GPU <b>${n.uso ?? "—"}%</b> · VRAM <b>${vram ?? "—"}%</b>${n.vram_tot ? ` (${(n.vram_usata / 1024).toFixed(1)}/${(n.vram_tot / 1024).toFixed(0)}G)` : ""}${n.temp != null ? ` · ${n.temp}°C` : ""}${n.watt != null ? ` · ${n.watt}W` : ""}<i><u style="width:${n.uso || 0}%"></u></i>`;
    }
    const job = n.stato === "elabora" ? `<div class="job">▶ sta rispondendo${n.per && n.per.filter(Boolean).length ? " a " + esc(n.per.filter(Boolean).join(", ")) : ""}` +
      `${n.da ? ` · <span class="el" data-da="${n.da}">${secTxt(Date.now() / 1000 - n.da)}</span>` : ""}</div>` : "";
    return `<div class="node ${n.stato} k-${k} ${cardMin[n.nome] ? "min" : ""}" data-n="${esc(n.nome)}"><div class="hd"><div class="t"><b>${esc(gpu || n.nome)}</b><span>${esc(n.nome)}</span></div>` +
      `<span class="pill ${cls}">${lbl}</span><span class="chev">▾</span></div><div class="mini">${mini}</div>${meters}<div class="model">${chips}</div>${job}` +
      `${n.nota && n.stato !== "elabora" ? `<div class="job" style="color:var(--warn)">⚠ ${esc(n.nota)}</div>` : ""}</div>`;
  }).join("") + (!haCpu && s.cpu != null ? `<div class="node ${(lastTel.archivio || {}).fase === "indicizzazione" ? "elabora" : "pronta"} k-cpu ${cardMin.__srv ? "min" : ""}" data-n="__srv">
    <div class="hd"><div class="t"><b>${esc(z.cpu_modello || "Server")}</b><span>CPU SERVER · ${z.core_fisici ? `${z.core_fisici}C/` : ""}${z.core || "?"} THREAD</span></div><span class="pill ok">ONLINE</span><span class="chev">▾</span></div>
    <div class="mini">CPU <b>${s.cpu}%</b> · RAM <b>${s.ram}%</b>${s.ram_usata_gb != null && s.ram_gb ? ` (${s.ram_usata_gb}/${s.ram_gb}G)` : ""}${z.temp_cpu ? ` · ${z.temp_cpu}°C` : ""}<i><u style="width:${s.cpu}%"></u></i></div>
    <div class="meters">${ring(s.cpu, "", "CPU")}${ring(s.ram, "vram", "RAM")}<div class="facts">
      ${z.temp_cpu ? `CPU <b>${z.temp_cpu}°C</b>${z.temp_core_max ? ` · core max <b>${z.temp_core_max}°C</b>` : ""}<br>` : ""}
      ${s.core_max != null ? `picco core <b>${s.core_max}%</b> · ` : ""}carico <b>${(z.carico || []).map(x => x.toFixed(1)).join(" ")}</b><br>${s.ram_usata_gb != null && s.ram_gb ? `<b>${s.ram_usata_gb}</b> / ${s.ram_gb} GB RAM` : `${s.ram_gb || "?"} GB RAM`}</div></div>${coreBarre(s.core)}</div>` : "");
  const srvHw = $("srv-hw");
  if (srvHw) {
    const pcNode = nodes.find(n => n.cpu_pc && n.cpu_pc.uso != null);
    const cpc = pcNode ? pcNode.cpu_pc : null;
    const tList = (z.temperature || []).slice(0, 6).map(t => `<span class="pill ${t.c >= 75 ? "busy" : "ok"}" style="margin:2px 4px 2px 0;display:inline-block">${esc(t.nome)}: ${t.c}°C</span>`).join("");
    srvHw.innerHTML = `<h4>Processore e Temperature</h4>` +
      `<div class="row"><span class="n">${esc(z.cpu_modello || "CPU Server")}</span><span class="s">${z.core_fisici ? `${z.core_fisici}C/` : ""}${z.core || "?"}T${z.freq_ghz ? ` · ${z.freq_ghz} GHz` : ""}</span></div>` +
      coreBarre(s.core) +
      `<div class="row"><span class="n">RAM Sistema</span><span class="s">${s.ram_usata_gb != null && s.ram_gb ? `${s.ram_usata_gb} / ${s.ram_gb} GB (${s.ram}%)` : `${s.ram ?? "—"}%`}</span></div>` +
      (z.temp_cpu ? `<div class="row"><span class="n">Temp. CPU</span><span class="s"><b>${z.temp_cpu}°C</b>${z.temp_core_max ? ` (max ${z.temp_core_max}°C)` : ""}</span></div>` : "") +
      (tList ? `<div style="margin-top:4px">${tList}</div>` : "") +
      (pcNode && cpc ? `<h4 style="margin-top:10px">PC Collegato (${esc(pcNode.dove)})</h4>` +
        `<div class="row"><span class="n">${esc(cpc.cpu_nome || "CPU PC")}</span><span class="s"><b>${cpc.uso}%</b>${cpc.core_max != null ? ` (max ${cpc.core_max}%)` : ""}${cpc.temp != null ? ` · ${cpc.temp}°C` : ""}</span></div>` +
        `<div class="row"><span class="n">Core / Frequenza PC</span><span class="s">${cpc.core_fisici || "?"}C/${cpc.thread || "?"}T${cpc.freq_ghz ? ` · ${cpc.freq_ghz} GHz` : ""}</span></div>` + coreBarre(cpc.core) +
        `<div class="row"><span class="n">RAM PC</span><span class="s">${cpc.ram_usata_gb != null && cpc.ram_tot_gb ? `<b>${cpc.ram_usata_gb}</b> / ${cpc.ram_tot_gb} GB (${cpc.ram}%)` : `${cpc.ram ?? "—"}%`}</span></div>` +
        `<div class="row"><span class="n">${esc((pcNode.gpu || pcNode.nome).replace("NVIDIA GeForce ", ""))}</span><span class="s">GPU <b>${pcNode.uso ?? 0}%</b> · VRAM <b>${pcNode.vram_tot ? `${(pcNode.vram_usata / 1024).toFixed(1)}/${(pcNode.vram_tot / 1024).toFixed(0)}G` : "—"}</b>${pcNode.temp != null ? ` · ${pcNode.temp}°C` : ""}${pcNode.watt != null ? ` · ${pcNode.watt}W` : ""}</span></div>` : "");
  }
  $("nodes").querySelectorAll(".node .hd").forEach(h => h.onclick = () => { const c = h.parentElement, k = c.dataset.n; cardMin[k] = !cardMin[k]; c.classList.toggle("min", !!cardMin[k]); store.set("cardmin", JSON.stringify(cardMin)); });
  document.body.classList.toggle("claude", nodes.some(n => n.nome === "Claude" && n.stato === "elabora"));
  // ---- pagina IN USO: solo chi lavora adesso, poi chi è pronto, poi lo storico
  const att = nodes.filter(n => n.stato === "elabora"), occ = nodes.filter(n => n.stato === "inuso" || n.stato === "occupata"), pro = nodes.filter(n => n.stato === "pronta"), off = nodes.filter(n => n.stato === "offline");
  const cosa = n => { const k = tipoNodo(n), per = (n.per || []).filter(Boolean).join(", ");
    return `${k === "cloud" ? "Ragiona nel cloud" : k === "cpu" ? "Elabora sul processore" : "Elabora sulla scheda video"}${per ? ` per <b>${esc(per)}</b>` : ""}`; };
  const attHtml = att.map(n => { const k = tipoNodo(n), vram = n.vram_tot ? Math.round(100 * n.vram_usata / n.vram_tot) : null;
    const num = k === "cloud" ? `<span>oggi <b>${(n.uso_oggi || {}).richieste || 0}</b> richieste</span>` : k === "cpu" ? `<span>CPU <b>${s.cpu ?? "—"}%</b></span><span>RAM <b>${s.ram ?? "—"}%</b></span>` :
      `<span>GPU <b>${n.uso ?? "—"}%</b></span><span>VRAM <b>${vram ?? "—"}%</b></span>${n.watt != null ? `<span><b>${n.watt}</b> W</span>` : ""}`;
    return `<div class="uso-card k-${k}"><div class="nm"><span class="dot"></span>${nome(n)}<em class="el" data-da="${n.da || ""}">${n.da ? secTxt(Date.now() / 1000 - n.da) : ""}</em></div>` +
      `<div class="sb">${esc(n.modello || "")} · ${esc(n.dove || "")}</div><div class="cosa">${cosa(n)}</div><div class="flow"></div><div class="num">${num}</div></div>`; }).join("");
  const riga = (n, cls, txt) => `<div class="uso-mini ${cls}"><span class="dot"></span>${nome(n)}<small>${txt}</small></div>`;
  const nt = lastTel.notte, ntHtml = nt ? `<div class="uso-card k-gpu notte-card"><div class="nm"><span class="dot"></span>🌙 ${esc(nt.nome)}${nt.giri ? ` · giro ${Math.min(nt.giro, nt.giri)}/${nt.giri}` : ""}<em class="el" data-da="${nt.da || ""}">${nt.da ? secTxt(Date.now() / 1000 - nt.da) : ""}</em></div><div class="cosa">${esc(nt.fase || "")}</div><div class="sb">Allenamento e ordine nei ricordi: lavora da sola, di notte o quando nessuno usa Alisa.</div></div>` : "";
  $("uso").innerHTML = `<div class="uso-h">Sta lavorando ora</div>` + ntHtml +
    (attHtml || (nt ? "" : `<div class="uso-riposo"><i></i>Nessun lavoro in corso.<br>Alisa è a riposo e ascolta.</div>`)) +
    (pro.length ? `<div class="uso-h">Pronte</div>` + pro.map(n => riga(n, "", n.caricati && n.caricati.length ? "modello in memoria" : "libera")).join("") : "") +
    (occ.length ? `<div class="uso-h">Occupate da altro</div>` + occ.map(n => riga(n, "grigia", "il PC la sta usando")).join("") : "") +
    (off.length ? `<div class="uso-h">Spente</div>` + off.map(n => riga(n, "spenta", "PC chiuso")).join("") : "") +
    (usoStoria.length ? `<div class="uso-h">Ultimi usi</div><div class="uso-storia">${usoStoria.map(u => `<div><b>${esc(u.gpu)}</b><span>${esc(u.per || "—")}</span><span>${secTxt(u.dur)}</span></div>`).join("")}</div>` : "");
  const act = att;
  $("engine").innerHTML = act.length ? act.map(n => `▶ <b>${esc((n.gpu || n.nome).replace("NVIDIA GeForce ", ""))}</b> · ${esc(n.modello)}`).join("  ·  ") : "";
}
setInterval(() => document.querySelectorAll(".el[data-da]").forEach(x => { const d = +x.dataset.da; if (d) x.textContent = secTxt(Date.now() / 1000 - d); }), 1000);
$("comp-btn").onclick = () => { const tutte = !$("comp-btn").classList.contains("on"); $("comp-btn").classList.toggle("on", tutte);
  for (const n of lastNodes) cardMin[n.nome] = tutte; cardMin.__srv = tutte; store.set("cardmin", JSON.stringify(cardMin)); renderIA(lastNodes); };
if (Object.values(cardMin).some(Boolean)) $("comp-btn").classList.add("on");let camTimer = null, cams = [];
function renderCams(list) {
  const ids = list.map(c => c.id).join();
  $("cam-sum").textContent = list.length ? `${list.length} ATTIVE` : "—";
  if (ids === cams.map(c => c.id).join()) return;
  cams = list;
  $("cams").innerHTML = list.map(c => `<div class="cam" data-id="${esc(c.id)}" data-n="${esc(c.nome)}"><img alt=""><div class="lbl">${esc(c.nome)}</div></div>`).join("") ||
    '<div class="empty">Nessuna telecamera in Home Assistant.<br>Aggiungi la Reolink (Impostazioni → Dispositivi → Reolink) e comparirà qui da sola.</div>';
  $("cams").querySelectorAll(".cam").forEach(el => el.onclick = () => {
    $("viewer-cap").textContent = "● LIVE · " + el.dataset.n; $("viewer").style.display = "grid";
    $("viewer-img").src = `/api/camera/${el.dataset.id}?live=1&token=${encodeURIComponent(store.get("token"))}`; });
  refreshCams(); clearInterval(camTimer); camTimer = setInterval(refreshCams, 4000);
}
function refreshCams() {   // aggiorna le anteprime solo se il pannello è visibile
  if (!$("t-video").classList.contains("on") || document.hidden) return;
  $("cams").querySelectorAll(".cam").forEach(el => { el.querySelector("img").src =
    `/api/camera/${el.dataset.id}?token=${encodeURIComponent(store.get("token"))}&t=${Date.now()}`; });
}
$("viewer-x").onclick = () => { $("viewer").style.display = "none"; $("viewer-img").src = ""; };
document.querySelectorAll(".tabs button").forEach(b => b.onclick = () => {
  const box = b.closest(".panel");
  box.querySelectorAll(".tabs button").forEach(x => x.classList.toggle("on", x === b));
  box.querySelectorAll(".tab").forEach(x => x.classList.toggle("on", x.id === b.dataset.t));
  if (b.dataset.t === "t-video") refreshCams(); });
/* ---------------- WEB ---------------- */
function webSend(o) { ws && ws.readyState === 1 && ws.send(JSON.stringify(o)); }
function openWeb(q) { $("web-win").classList.add("open"); if (q != null) $("web-q").value = q; setTimeout(() => $("web-q").focus(), 50); }
function webSearch() { const q = $("web-q").value.trim(); if (!q) return;
  $("web-list").innerHTML = '<div class="empty">Ricerca in corso…</div>'; webSend({ type: "cerca", q }); }
function renderWeb(e) {
  openWeb(e.q);
  $("web-list").innerHTML = (e.risultati || []).map((r, i) => `<div class="res" data-i="${i}"><b>${esc(r.titolo)}</b><div class="u">${esc(r.url)}</div>` +
    `<p>${esc(r.estratto)}</p><div class="acts"><button class="btn ok sm" data-a="leggi">LEGGI</button>` +
    `<button class="btn sm" style="color:var(--c);border-color:var(--line)" data-a="apri">APRI ↗</button>` +
    `<button class="btn sm" style="color:var(--warn);border-color:rgba(var(--warn-rgb),.5)" data-a="pc">SUL PC</button></div></div>`).join("") ||
    '<div class="empty">Nessun risultato.</div>';
  $("web-list").querySelectorAll(".res").forEach(el => {
    const r = e.risultati[+el.dataset.i];
    el.onclick = ev => { const a = ev.target.dataset.a;
      if (a === "apri") { window.open(r.url, "_blank", "noopener"); return; }
      if (a === "pc") { webSend({ type: "apri_pc", url: r.url }); return; }
      $("web-list").querySelectorAll(".res").forEach(x => x.classList.toggle("sel", x === el));
      $("web-read").innerHTML = '<div class="empty">Carico la pagina…</div>'; webSend({ type: "leggi", url: r.url }); };
  });
}
let webCur = null;
function webAI(azione, domanda) {   // l'IA lavora sulla pagina aperta; la risposta arriva in chat
  if (!webCur) return;
  const sel = String(getSelection() || "").trim().slice(0, 1500), nomi = { riassumi: "Riassumi la pagina", spiega: "Spiegami la pagina", punti: "Punti importanti della pagina", traduci: "Traduci la pagina", memoria: "Salva la pagina nelle mie note" };
  add("user", `${domanda || nomi[azione] || "Analizza la pagina"}${sel ? " (sul passaggio selezionato)" : ""} — ${webCur.titolo}`);
  webSend({ type: "web_ai", url: webCur.url, azione, domanda: domanda || "", selezione: sel });
  $("web-win").classList.remove("open");
}
function renderRead(e) {
  webCur = { url: e.url, titolo: e.titolo };
  $("web-read").innerHTML = `<div class="web-ai"><div class="web-ai-b">` +
    `<button data-a="riassumi">✦ RIASSUMI</button><button data-a="spiega">SPIEGA SEMPLICE</button><button data-a="punti">PUNTI CHIAVE</button><button data-a="traduci">TRADUCI</button><button data-a="memoria">SALVA NELLE NOTE</button>` +
    `<span class="web-sw"><button class="on" data-v="lett">LETTURA</button><button data-v="pag">PAGINA</button></span></div>` +
    `<div class="web-ai-q"><input id="web-dom" placeholder="Chiedi ad Alisa qualcosa su questa pagina… (se selezioni del testo, si riferisce a quello)" autocomplete="off"><button id="web-dom-go">CHIEDI</button></div></div>` +
    `<div id="web-corpo"><h2>${esc(e.titolo)}</h2><div class="src">${esc(e.url)}</div>` +
    (e.html || (e.paragrafi || []).map(p => p.h ? `<h3>${esc(p.t)}</h3>` : `<p>${esc(p.t)}</p>`).join("")) + `</div>`;
  const corpoLettura = $("web-corpo").innerHTML;
  $("web-read").querySelectorAll(".web-ai-b > button[data-a]").forEach(b => b.onclick = () => webAI(b.dataset.a));
  const chiedi = () => { const q = $("web-dom").value.trim(); if (q) webAI("domanda", q); };
  $("web-dom-go").onclick = chiedi; $("web-dom").addEventListener("keydown", ev => { if (ev.key === "Enter") chiedi(); });
  $("web-read").querySelectorAll(".web-sw button").forEach(b => b.onclick = () => {   // LETTURA = testo pulito, PAGINA = la pagina com'è (senza script)
    $("web-read").querySelectorAll(".web-sw button").forEach(x => x.classList.toggle("on", x === b));
    $("web-corpo").innerHTML = b.dataset.v === "pag"
      ? `<iframe class="web-frame" sandbox="allow-same-origin" referrerpolicy="no-referrer" src="/api/pagina?token=${encodeURIComponent(store.get("token"))}&url=${encodeURIComponent(e.url)}"></iframe>`
      : corpoLettura; });
  $("web-read").scrollTop = 0;
}
$("web-btn").onclick = () => openWeb();
$("web-x").onclick = () => $("web-win").classList.remove("open");
$("web-go").onclick = webSearch;
$("web-q").addEventListener("keydown", e => { if (e.key === "Enter") webSearch(); });

/* ---------------- ACCOUNT ---------------- */
let accEsito = {};
$("acc-btn").onclick = () => { $("acc-win").classList.add("open"); webSend({ type: "account_lista" }); };
$("acc-x").onclick = () => $("acc-win").classList.remove("open");
function renderAccount(e) {
  if (e.servizio && e.esito) accEsito[e.servizio] = e.esito;
  $("acc-list").innerHTML = e.servizi.map(s => `<div class="acc ${s.collegato ? "ok" : ""}" data-s="${s.id}">
    <div class="hd"><span class="i">${s.icona}</span><b>${esc(s.nome)}</b>
      <span class="pill ${s.collegato ? "ok" : "off"}">${s.collegato ? "COLLEGATO" : (s.campi.length ? "DA COLLEGARE" : "INFO")}</span></div>
    <p class="help">${esc(s.aiuto)}${s.link ? ` <a href="${esc(s.link)}" target="_blank" rel="noopener">apri ↗</a>` : ""}${s.personale ? " <i>(personale: ognuno collega il suo)</i>" : ""}</p>
    ${s.campi.map(f => `<label>${esc(f.etichetta)}</label><input data-f="${f.id}" type="${f.segreto ? "password" : "text"}" autocomplete="${f.segreto ? "new-password" : "off"}"
      placeholder="${f.impostato ? (f.segreto ? "••••••• impostato (lascia vuoto per non cambiarlo)" : "") : ""}" value="${esc(f.valore || "")}">`).join("")}
    ${s.extra && s.extra.codice_telegram ? `<div class="code">Scrivi al tuo bot su Telegram:<br><b>/collega ${esc(s.extra.codice_telegram)}</b></div>` : ""}
    ${s.campi.length ? `<div class="acts"><button class="btn ok sm" data-a="salva">SALVA</button><button class="btn sm" style="color:var(--c);border-color:var(--line)" data-a="prova">PROVA</button>
      ${s.collegato ? '<button class="btn no sm" data-a="rimuovi">RIMUOVI</button>' : ""}</div>` : `<div class="acts"><button class="btn sm" style="color:var(--c);border-color:var(--line)" data-a="prova">VERIFICA</button></div>`}
    <div class="esito">${esc(accEsito[s.id] || "")}</div></div>`).join("");
  $("acc-list").querySelectorAll(".acc").forEach(card => card.querySelectorAll("button[data-a]").forEach(b => b.onclick = () => {
    const campi = {}; card.querySelectorAll("input[data-f]").forEach(i => campi[i.dataset.f] = i.value);
    if (b.dataset.a === "rimuovi" && !confirm("Rimuovere questo account da Alisa?")) return;
    card.querySelector(".esito").textContent = "…";
    webSend({ type: "account_" + b.dataset.a, servizio: card.dataset.s, campi }); }));
}

/* ---------------- TERMINALE (solo con token riservato) ---------------- */
let term = null, termWs = null, fit = null;
if (store.get("admin")) $("term-btn").style.display = "";
async function openTerm() {
  $("term-win").classList.add("open");
  if (!window.Terminal) {
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "https://cdn.jsdelivr.net/npm/xterm@5.3.0/css/xterm.css"; document.head.appendChild(css);
    await loadScript("https://cdn.jsdelivr.net/npm/xterm@5.3.0/lib/xterm.js");
    await loadScript("https://cdn.jsdelivr.net/npm/xterm-addon-fit@0.8.0/lib/xterm-addon-fit.js");
  }
  if (!term) {
    term = new Terminal({ fontFamily: '"Share Tech Mono", Consolas, monospace', fontSize: 15, cursorBlink: true,
      theme: { background: "#010508", foreground: "#cfeeff", cursor: "#4fd8ff", selectionBackground: "#1a4d6b" } });
    fit = new FitAddon.FitAddon(); term.loadAddon(fit); term.open($("term-box"));
    term.onData(d => termWs && termWs.readyState === 1 && termWs.send(JSON.stringify({ t: "in", d })));
    addEventListener("resize", () => { if ($("term-win").classList.contains("open")) termFit(); });
  }
  termFit();
  if (!termWs || termWs.readyState > 1) {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    termWs = new WebSocket(`${proto}://${location.host}/term?token=${encodeURIComponent(store.get("admin"))}&cols=${term.cols}&rows=${term.rows}`);
    termWs.binaryType = "arraybuffer";
    termWs.onmessage = ev => term.write(new Uint8Array(ev.data));
    termWs.onclose = e => term.write(e.code === 4401 ? "\r\n\x1b[31m[accesso negato]\x1b[0m\r\n" : "\r\n\x1b[33m[sessione chiusa]\x1b[0m\r\n");
  }
  term.focus();
}
function termFit() { try { fit.fit(); termWs && termWs.readyState === 1 && termWs.send(JSON.stringify({ t: "size", cols: term.cols, rows: term.rows })); } catch (_) {} }
$("term-btn").onclick = openTerm;
$("term-x").onclick = () => { $("term-win").classList.remove("open"); };

$("legion-btn").onclick = () => { const on = !$("legion-btn").classList.contains("on");
  $("legion-btn").classList.toggle("on", on); document.body.classList.toggle("ultra", on);
  try { const sv = $("svg-filtri"); if (sv) on ? sv.unpauseAnimations() : sv.pauseAnimations(); } catch (_) {}
  if (on) ultraBoot(); on ? chime([523, 659, 784, 1047, 1319], .075, .15) : chime([784, 523], .1, .12); if (on) setTimeout(() => react("occhiolino", 1500), 1100);
  webSend({ type: "impostazioni", legion: on }); };
function ultraBoot() { document.body.classList.remove("ultraboot"); void document.body.offsetWidth; document.body.classList.add("ultraboot"); setTimeout(() => document.body.classList.remove("ultraboot"), 1400); }
function claudeSw(m) { if (!m) return; document.querySelectorAll("#claude-sw button").forEach(b => b.classList.toggle("on", b.dataset.m === m)); freeVedi(); }
// modalità FREE: il menu a tendina mostra SOLO i servizi gratuiti con la chiave configurata (li manda il server)
const FREE = { lista: [], scelto: "" };
function freeVedi() {
  const s = $("free-sel"), b = document.querySelector('#claude-sw button[data-m="free"]'); if (!s || !b) return;
  const on = b.classList.contains("on");
  b.classList.toggle("vuoto", !FREE.lista.length);
  b.textContent = FREE.lista.length ? "FREE ▾" : "FREE";   // stessa larghezza acceso o spento
  const scelto = (FREE.lista.find(x => x.id === FREE.scelto) || FREE.lista[0] || {}).nome || "";
  b.title = FREE.lista.length ? "FREE: in automatico solo con " + scelto.split(" (")[0] + " (gratuito), esce solo la domanda." + (FREE.lista.length > 1 ? " Con FREE acceso, tocca di nuovo per cambiare servizio." : "")
                              : "FREE: nessun servizio gratuito configurato (aggiungi una chiave in Impostazioni → Claude e servizi esterni)";
  s.hidden = true;   // la scelta del servizio ora sta nella tendina (iaMenu)
  if (!s.hidden) { s.style.left = b.offsetLeft + "px"; s.style.width = b.offsetWidth + "px"; s.title = b.title; }
  $("claude-sw").classList.toggle("nodisp", on ? !FREE.lista.length : !claudeOk);   // il «!» riguarda il servizio davvero in uso
}
function freeLista(lista, scelto) {
  FREE.lista = Array.isArray(lista) ? lista : []; FREE.scelto = scelto || (FREE.lista[0] || {}).id || "";
  const s = $("free-sel"); if (!s) return;
  s.innerHTML = FREE.lista.map(x => `<option value="${esc(x.id)}" ${x.id === FREE.scelto ? "selected" : ""}>${esc(x.nome.split(" (")[0])}</option>`).join("");
  freeVedi();
}
function freeScelto(id) { FREE.scelto = id || ""; const s = $("free-sel"); if (s && id) s.value = id; freeVedi(); }
addEventListener("resize", () => freeVedi());
let claudeOk = true, claudeMsg = "", iaCloud = "";
function iaMenu(forza) {   // tendina dell'IA esterna: servizi attivi, quello in uso, modo d'uso, aggiungi; rispetta «tutto locale»
  let m = $("ia-menu"); if (!m) { m = document.createElement("div"); m.id = "ia-menu"; document.body.appendChild(m); document.addEventListener("click", e => { if (!m.contains(e.target) && !$("claude-sw").contains(e.target)) m.classList.remove("open"); }); document.addEventListener("keydown", e => { if (e.key === "Escape") m.classList.remove("open"); }); }
  if (m.classList.contains("open") && !forza) { m.classList.remove("open"); return; }
  const modo = (document.querySelector("#claude-sw button.on") || {}).dataset?.m || "off", loc = !!ttLocale, att = id => !loc && ((id === "paga" && (modo === "chiedi" || modo === "auto")) || (modo === "free" && id === (FREE.scelto || (FREE.lista[0] || {}).id)));
  const riga = (id, nome, nota, ok) => `<button type="button" class="ia-s ${att(id) ? "on" : ""}" data-id="${esc(id)}" ${loc || !ok ? "disabled" : ""}><i></i><span><b>${esc(nome)}</b><small>${esc(nota)}</small></span>${att(id) ? "<em>IN USO</em>" : ""}</button>`;
  const nomeP = (iaCloud || "Claude").split(" (")[0];
  m.innerHTML = `<h6>IA esterna</h6>` +
    (loc ? `<div class="ia-avv"><b>🔒 Tutto locale</b> I servizi di IA esterni sono spenti: a ragionare è solo il cervello di casa. Ricerche su internet, meteo, Telegram e Discord restano aperti (vedi Impostazioni → Riservatezza). Per riaprirli dì «torna come prima» oppure usa il Centro permessi.<button type="button" class="ia-link" id="ia-perm">Apri il Centro permessi</button></div>` : "") +
    (claudeOk ? riga("paga", nomeP, "a pagamento: usa il modo qui sotto", true) : riga("paga", nomeP, "non collegato: " + (claudeMsg || "manca la chiave"), false)) +
    FREE.lista.map(x => riga(x.id, x.nome.split(" (")[0], "gratuito: esce solo la domanda, in automatico", true)).join("") +
    (FREE.lista.length ? "" : `<div class="ia-nota">Nessun servizio gratuito configurato.</div>`) +
    `<div class="ia-modi"><span>Quando usarla</span>${[["off", "Mai"], ["chiedi", "Chiedi"], ["auto", "Auto"]].map(([k, t]) => `<button type="button" data-modo="${k}" class="${modo === k ? "on" : ""}" ${loc && k !== "off" ? "disabled" : ""}>${t}</button>`).join("")}</div>` +
    `<button type="button" class="ia-link" id="ia-add">＋ Aggiungi servizio</button>`;
  const manda = o => { if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "impostazioni", ...o })); };
  m.querySelectorAll(".ia-s").forEach(b => b.onclick = () => { const id = b.dataset.id; if (id === "paga") { const k = modo === "auto" ? "auto" : "chiedi"; claudeSw(k); manda({ claude: k }); } else { FREE.scelto = id; claudeSw("free"); manda({ free: id, claude: "free" }); } m.classList.remove("open"); blip(900); });
  m.querySelectorAll("[data-modo]").forEach(b => b.onclick = () => { const k = b.dataset.modo; claudeSw(k); manda({ claude: k }); m.classList.remove("open"); blip(k === "off" ? 500 : 900); });
  $("ia-add").onclick = () => { m.classList.remove("open"); impApri("Claude e servizi esterni"); };
  if ($("ia-perm")) $("ia-perm").onclick = () => { m.classList.remove("open"); impApri("Centro permessi"); };
  m.classList.add("open"); const r = $("claude-sw").getBoundingClientRect(); m.style.left = Math.max(8, Math.min(r.left, innerWidth - m.offsetWidth - 8)) + "px"; m.style.top = Math.max(8, Math.min(r.bottom + 6, innerHeight - m.offsetHeight - 8)) + "px";
}
function claudeStato(ok, msg) { claudeOk = ok; claudeMsg = msg; const s = $("claude-sw"); s.classList.toggle("nodisp", !ok); if (!ok) s.title = "IA esterna NON disponibile: " + msg + " (OFF/CHIEDI/AUTO si possono comunque impostare)"; }
$("ia-apri").onclick = () => iaMenu(); $("cloud-lbl").onclick = () => iaMenu();
$("free-sel").onchange = e => { FREE.scelto = e.target.value; ws && ws.readyState === 1 && ws.send(JSON.stringify({ type: "impostazioni", free: e.target.value, claude: "free" })); };
document.querySelectorAll("#claude-sw button[data-m]").forEach(b => b.onclick = () => {
  if (b.dataset.m === "free" && !FREE.lista.length) return iaMenu(true);   // nessun servizio gratuito: la tendina dice come aggiungerne uno
  if (ttLocale && b.dataset.m !== "off") return iaMenu(true);   // «tutto locale»: niente scelta silenziosa, la tendina spiega come riaprire
  if (b.dataset.m === "free" && FREE.lista.length > 1 && b.classList.contains("on")) return iaMenu();
  claudeSw(b.dataset.m); blip(b.dataset.m === "off" ? 500 : 900);
  if (!claudeOk && b.dataset.m !== "off" && b.dataset.m !== "free") add("system", "ℹ L'IA esterna non è ancora utilizzabile: " + claudeMsg + " Ho salvato la scelta; funzionerà appena sarà collegata.");
  ws && ws.readyState === 1 && ws.send(JSON.stringify({ type: "impostazioni", claude: b.dataset.m })); });
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
document.querySelectorAll("#mtabs button").forEach(b => b.onclick = () => {
  const p = $(b.dataset.p), open = !p.classList.contains("open");
  document.querySelectorAll(".panel").forEach(x => x.classList.remove("open")); if (open) p.classList.add("open");
  const tb = p.querySelector(`.tabs button[data-t="${b.dataset.t || p.querySelector(".tabs button").dataset.t}"]`); if (open && tb) tb.click(); });
$("log").addEventListener("click", () => document.querySelectorAll(".panel").forEach(x => x.classList.remove("open")));
