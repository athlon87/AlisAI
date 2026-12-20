/* ======================= layout: Scena (HUD), Plancia (Dash), Cervello (Sinapsi), Chat ======================= */
const LAY_NOMI = { hud: "SCENA", dash: "PLANCIA", sinapsi: "CERVELLO", chat: "CHAT" };
function aggiornaBtnLayout() {
  const b = $("lay-btn"); if (!b) return;
  const sp = b.querySelector("span"), k = T.layout || "hud", av = document.body.dataset.avatar || "alisa";
  if (T.stile === "basico") {   // Minimal: tre viste per lavorare, mai avatar con volto
    const v = (T.basicoVista || 0) % 3, nome = ["PULITA", "SFONDO", "ANGOLO"][v];
    if (sp) sp.textContent = "VISTA · " + nome;
    b.title = `Cambia vista (attuale: ${nome}): pulita senza avatar · avatar semplice (orbe, anello, cubo, rete) come sfondo dietro la chat · avatar semplice piccolo in un angolo (spostabile da DISPOSIZIONE)`;
    return;
  }
  const et = (k === "hud" && av === "sinapsi") ? "SCENA·CERVELLO" : (LAY_NOMI[k] || "SCENA");
  if (sp) sp.textContent = "LAYOUT · " + et;
  b.title = `Cambia layout (attuale: ${et}) — si adatta in modo logico all'avatar in uso`;
}
function ordineLayoutLogico() {
  const av = document.body.dataset.avatar || store.get("avatar") || "alisa";
  return av === "sinapsi" ? ["sinapsi", "hud", "dash", "chat"] : ["hud", "dash", "sinapsi", "chat"];
}
function cambiaLayout(v) {
  if (!["hud", "dash", "sinapsi", "chat"].includes(v)) v = "hud";
  T.layout = v;
  if ((v === "hud" || v === "sinapsi") && !T.showAvatar) T.showAvatar = true;
  if ((v === "hud" || v === "dash") && (!T.showL || !T.showR)) { T.showL = true; T.showR = true; }
  store.set("tema", JSON.stringify(T)); applicaTema();
  if (sgAttivo() && !SG.caricato && store.get("token")) sgCarica();
  if (v === "sinapsi") { if (innerWidth <= 1560 || innerHeight <= 880) $("sg-leg")?.removeAttribute("open"); setTimeout(sgAvatar, 120); }
  renderKpi();
  requestAnimationFrame(() => { if (typeof aggiornaFondoMain === "function") aggiornaFondoMain(); if (typeof sgAvatar === "function") sgAvatar(); placeAvatar(); posCiondolo(); hudPos(); if (sgAttivo() && SG.caricato) setTimeout(sgAdatta, 90); });
  if ($("cfg-win")?.classList.contains("open")) disegnaConfig();
}
$("lay-btn").onclick = () => {
  if (T.stile === "basico") { T.basicoVista = ((T.basicoVista || 0) + 1) % 3; store.set("tema", JSON.stringify(T)); applicaTema(); return; }
  const ord = ordineLayoutLogico(), i = ord.indexOf(T.layout || "hud");
  cambiaLayout(ord[(i + 1) % ord.length]);
};
function renderKpi() {
  const k = $("kpi"); if (!k || !/layout-(dash|chat)/.test(document.body.className)) return;
  const card = (t, v, sub, pct, cls = "") => `<div class="k ${cls}"><small>${esc(t)}</small><b>${v}</b>${sub ? `<i>${sub}</i>` : ""}${pct != null ? `<div class="b2"><u style="width:${Math.min(100, Math.max(0, pct))}%"></u></div>` : ""}</div>`;
  const out = [];
  const z = lastTel.sensori || {};
  for (const n of lastTel.ia || []) {
    if (n.nome === "Claude") { out.push(card(n.etichetta || "IA esterna", n.stato === "elabora" ? "ATTIVA" : n.stato === "pronta" ? "PRONTA" : "OFF", ((n.uso_oggi || {}).richieste || 0) + " oggi", null, n.stato === "offline" ? "off" : "")); continue; }
    const vr = n.vram_tot ? Math.round(100 * (n.vram_usata || 0) / n.vram_tot) : null, nome = (n.gpu || n.nome || "").replace("NVIDIA GeForce ", "");
    const vrSub = n.vram_tot ? `VRAM ${(n.vram_usata / 1024).toFixed(1)}/${(n.vram_tot / 1024).toFixed(0)}G (${vr}%)${n.temp != null ? " · " + n.temp + "°C" : ""}${n.watt != null ? " · " + n.watt + "W" : ""}` : (vr != null ? `VRAM ${vr}%${n.temp != null ? " · " + n.temp + "°" : ""}` : "");
    out.push(card(nome, n.uso != null ? n.uso + "%" : (n.stato === "pronta" ? "pronta" : n.stato === "elabora" ? "lavora" : n.stato), vrSub, n.uso, n.stato === "offline" || n.stato === "inuso" ? "off" : (n.temp >= 80 ? "warn" : "")));
    if (n.cpu_pc && n.cpu_pc.uso != null) {
      const cpc = n.cpu_pc;
      const pcSub = `${cpc.core_max != null ? `max ${cpc.core_max}% · ` : ""}${cpc.temp != null ? `${cpc.temp}°C · ` : ""}RAM ${cpc.ram_usata_gb != null && cpc.ram_tot_gb ? `${cpc.ram_usata_gb}/${cpc.ram_tot_gb}G (${cpc.ram}%)` : `${cpc.ram}%`}`;
      out.push(card("PC · CPU", cpc.uso + "%", pcSub, cpc.uso, cpc.temp >= 85 ? "warn" : ""));
    }
  }
  const s = lastTel.server;
  if (s && s.cpu != null) {
    const srvSub = `${z.temp_cpu ? `${z.temp_cpu}°C · ` : ""}RAM ${s.ram_usata_gb != null && s.ram_gb ? `${s.ram_usata_gb}/${s.ram_gb}G (${s.ram}%)` : `${s.ram}%`}`;
    out.push(card("CPU Server", s.cpu + "%", srvSub, s.cpu, z.temp_cpu >= 85 ? "warn" : ""));
  }
  if (lastTel.meteo) out.push(card("Meteo " + (lastTel.meteo.citta || ""), lastTel.meteo.temp + "°", lastTel.meteo.cielo || "", null));
  if (lastTel.casa) out.push(card("Casa", (lastTel.casa || []).filter(x => x.on && (x.tipo ? x.tipo === "luce" : x.id.startsWith("light."))).length, "luci accese", null));
  k.innerHTML = out.join("");
}

/* ---------------- personalizzazione: colori, dimensioni, posizioni ---------------- */
const TEMA0 = { accent: "#4fd8ff", bg: "#02060b", text: "#d6f3ff", ok: "#5dffb0", warn: "#ffb547", ui: 100, pw: 300, chat: 16, subs: 19, subb: 96, avaS: 100, avaX: 0, avaY: 0,
  glass: 52, bgfx: 100, showL: true, showR: true, showChips: true, showReactor: true, showClock: true, showSub: true, subMode: "auto",
  ct: 112, br: 108, pfsL: 105, pfsR: 105, chipS: 100, hudS: 100, showAvatar: true, leggera: false, layout: "hud", dashAngolo: "tr", dashAva: 150, perf: "auto", fps: 0, stile: "completo", showStats: true, showThink: true,
  dMeters: true, dModel: true, dJob: true, dServ: true, dWeather: true, dStats: true, dTiles: true, dEnergia: true, dTemps: true, dNovita: true, showLog: true, showHud: true, hudDet: true, hudEng: true };
var T = { ...TEMA0 }; try { Object.assign(T, JSON.parse(store.get("tema") || "{}")); } catch (_) {}
if (T.fps === 60 && !T.fpsScelto) { T.fps = 0; try { store.set("tema", JSON.stringify(T)); } catch (_) {} }   // rimuove il vecchio tetto predefinito a 60 che su schermi a 60 Hz tagliava fotogrammi per jitter di V-Sync
if (T.leggera && !T.leggeraScelta && T.leggeraV !== 3) { T.leggera = false; T.leggeraV = 3; try { store.set("tema", JSON.stringify(T)); } catch (_) {} }   // ripara il falso positivo a 1 fps misurato a finestra in secondo piano
if (T.subMode === "sempre" && T.subV !== 2) { T.subMode = "auto"; T.subV = 2; try { store.set("tema", JSON.stringify(T)); } catch (_) {} }   // una volta sola: i sottotitoli «sempre» duplicavano la chat; si possono riattivare da Impostazioni
if (T.visV !== 3) {   // garantisce che tutte le sezioni principali e gli avatar siano sempre visibili (ripara vecchi salvataggi dove lo stile nascondeva pannelli o sinapsi)
  T.showL = true; T.showR = true; T.showAvatar = true; T.showLog = true; T.showChips = true; T.showHud = true; T.showReactor = true; T.showClock = true;
  if (!["hud", "dash", "sinapsi", "chat"].includes(T.layout)) T.layout = "hud";
  if ((T.dashAva || 150) > 165) T.dashAva = 150;
  T.visV = 3; try { store.set("tema", JSON.stringify(T)); } catch (_) {}
}
if (T.avaV !== 16) {   // una volta sola (1.6b): la rotellina sul palco rimpiccioliva l'avatar a poco a poco e lo salvava; si riparte dalla grandezza intera
  T.avaS = 100; T.avaX = 0; T.avaY = 0; T.avaV = 16; try { store.set("tema", JSON.stringify(T)); } catch (_) {}
}
const hex2rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)).join(", ");
/* ---- stili dell'interfaccia: Basico (ufficio), Medio, Completo (tutto sbloccato). Tutti permettono tutti i 4 layout e mantengono le sezioni visibili ---- */
const STILI_UI = {
  basico: { nome: "Minimal (for work)", ico: "📄", desc: "Aspetto sobrio da ufficio (grigi neutri, bordi sottili, zero effetti pesanti). Tutte le viste e i layout restano disponibili.", layouts: ["hud", "dash", "sinapsi", "chat"],
    preset: { accent: "#4a90e2", bg: "#1b1c1f", text: "#d8dadf", raggio: 4, leggera: false, perf: "auto", ultraPerf: false, showAvatar: true, showReactor: false, showL: true, showR: true, showSub: true, showHud: true, showChips: true, showLog: true, bgfx: 0, glass: 92 },
    perm: null },
  medio: { nome: "Medio", ico: "✨", desc: "Vetro/acrilico moderno stile Windows 11 con angoli arrotondati, ombre morbide e consumi bilanciati.", layouts: ["hud", "dash", "sinapsi", "chat"],
    preset: { accent: "#60cdff", bg: "#12161d", text: "#eef3f8", raggio: 12, dashAngolo: "tr", dashAva: 150, leggera: false, perf: "auto", showAvatar: true, showReactor: true, showL: true, showR: true, showSub: true, showHud: true, showChips: true, showLog: true, bgfx: 35, glass: 70 },
    perm: null },
  completo: { nome: "Completo", ico: "🧠", desc: "Grafica olografica completa: avatar a grandezza intera, cervello 3D animato, Sinapsi, pannelli e HUD.", layouts: ["hud", "dash", "sinapsi", "chat"],
    preset: { accent: "#4fd8ff", bg: "#02060b", text: "#d6f3ff", raggio: 6, dashAva: 150, leggera: false, perf: "auto", showAvatar: true, showReactor: true, showL: true, showR: true, showSub: true, showHud: true, showChips: true, showLog: true, bgfx: 100, glass: 52 }, perm: null },
};
const stileCorr = () => STILI_UI[T.stile] ? T.stile : "completo";
function setStile(n, preset = true) {
  if (!STILI_UI[n]) n = "completo"; T.stile = n;
  const layCorr = T.layout || "hud";
  if (preset) Object.assign(T, STILI_UI[n].preset);
  T.layout = layCorr;   // cambiare lo stile grafico non distrugge né cambia il layout in uso (es. Cervello/Sinapsi resta attivo)
  store.set("tema", JSON.stringify(T)); applicaTema();
  if (sgAttivo() && !SG.caricato && store.get("token")) sgCarica();
  renderKpi(); requestAnimationFrame(() => { if (typeof aggiornaFondoMain === "function") aggiornaFondoMain(); if (typeof sgAvatar === "function") sgAvatar(); placeAvatar(); posCiondolo(); hudPos(); if (sgAttivo() && SG.caricato) setTimeout(sgAdatta, 90); });
  if ($("cfg-win").classList.contains("open")) disegnaConfig();
}
function htmlStili() {
  return `<div class="stili-ui" role="radiogroup" aria-label="Stile dell'interfaccia">` + Object.entries(STILI_UI).map(([id, s]) =>
    `<button type="button" class="stile-card ${stileCorr() === id ? "on" : ""}" data-stile="${id}" role="radio" aria-checked="${stileCorr() === id}"><i>${s.ico}</i><b>${s.nome}</b><span>${s.desc}</span></button>`).join("") + `</div>`;
}
function bindStili(root) { root.querySelectorAll(".stile-card").forEach(b => b.onclick = () => { setStile(b.dataset.stile); root.querySelectorAll(".stile-card").forEach(x => { const on = x.dataset.stile === stileCorr(); x.classList.toggle("on", on); x.setAttribute("aria-checked", on); }); }); }
function applicaTema() {
  const r = document.documentElement.style, S = (k, v) => r.setProperty(k, v);
  S("--c", T.accent); S("--c-rgb", hex2rgb(T.accent)); S("--bg", T.bg); S("--bg2", T.bg); S("--text", T.text);
  S("--ok", T.ok); S("--ok-rgb", hex2rgb(T.ok)); S("--warn", T.warn); S("--warn-rgb", hex2rgb(T.warn));
  S("--glass", `rgba(8, 28, 44, ${T.glass / 100})`); S("--pw", T.pw + "px"); S("--chat", T.chat + "px"); S("--subs", T.subs + "px"); S("--subb", T.subb + "px");
  S("--rd", (T.raggio ?? 6) + "px"); S("--avaS", T.avaS / 100); S("--avaX", T.avaX + "px"); S("--avaY", T.avaY + "px"); S("--bgfx", T.bgfx / 100); r.zoom = T.ui / 100;
  const b = document.body.classList; b.toggle("noL", !T.showL); b.toggle("noR", !T.showR); b.toggle("noChips", !T.showChips);
  b.toggle("noReactor", !T.showReactor); b.toggle("noClock", !T.showClock); b.toggle("noSub", !T.showSub);
  S("--ct", T.ct / 100); S("--br", T.br / 100); S("--pfsL", T.pfsL / 100); S("--pfsR", T.pfsR / 100); S("--chipS", T.chipS / 100); S("--hudS", T.hudS / 100);
  for (const [k, c] of [["dMeters", "noMeters"], ["dModel", "noModel"], ["dJob", "noJob"], ["dServ", "noServ"], ["dWeather", "noWeather"], ["dStats", "noStats"], ["dTiles", "noTiles"], ["dEnergia", "noEnergia"], ["dTemps", "noTemps"], ["dNovita", "noNovita"],
                        ["showLog", "noLog"], ["showHud", "noHud"], ["hudDet", "noHudDet"], ["hudEng", "noHudEng"], ["showAvatar", "noAva"]]) b.toggle(c, !T[k]);
  b.toggle("leggera", !!T.leggera);
  for (const s of Object.keys(STILI_UI)) b.toggle("stile-" + s, stileCorr() === s);
  const okLay = STILI_UI[stileCorr()].layouts, LAY = matchMedia("(max-width: 700px)").matches || b.contains("tel") ? "chat" : (okLay.includes(T.layout) ? T.layout : okLay[0]);
  const minimal = stileCorr() === "basico", bv = minimal ? (T.basicoVista || 0) % 3 : -1;
  b.toggle("layout-dash", minimal ? bv === 2 : LAY === "dash"); b.toggle("layout-chat", !minimal && LAY === "chat"); b.toggle("layout-sinapsi", !minimal && LAY === "sinapsi");
  for (let i = 0; i < 3; i++) b.toggle("bv" + i, bv === i);
  if (minimal) {   // niente avatar a meno che la vista lo preveda, e solo non umani (orbe, anello, cubo, rete): mai Alisa, manga o avatar personali
    b.toggle("noAva", bv === 0);
    if (bv !== 0) {
      if (bv === 1) b.add("chat-full");
      const NU = AVA_NU, pref = store.get("avatar_minimal") || store.get("avatar") || "alisa", corr = document.body.dataset.avatar;
      if (!NU.includes(corr) && typeof usaAvatar === "function") { window._avaPrimaMinimal = true; usaAvatar(NU.includes(pref) ? pref : "orbe", true); }
    }
  } else if (window._avaPrimaMinimal && typeof usaAvatar === "function") { window._avaPrimaMinimal = false; usaAvatar(store.get("avatar") || "alisa", true); }
  aggiornaBtnLayout();
  if (sgAttivo() && !SG.caricato && store.get("token")) setTimeout(sgCarica, 200);
  for (const a of ["tr", "tl", "br", "bl"]) b.toggle("ang-" + a, (T.dashAngolo || "tr") === a);
  S("--dash-ava", (T.dashAva || 150) + "px"); renderKpi();
  if (typeof l2dApp !== "undefined" && l2dApp) { if (!T.showAvatar || document.hidden) l2dApp.stop(); else if (document.body.classList.contains("l2d-on")) l2dApp.start(); }
  if (typeof aggiornaFondoMain === "function") aggiornaFondoMain();
  requestAnimationFrame(() => { if (typeof aggiornaFondoMain === "function") aggiornaFondoMain(); if (typeof sgAvatar === "function") sgAvatar(); if (typeof posCiondolo === "function") posCiondolo(); if (typeof placeAvatar === "function") placeAvatar(); if (typeof hudPos === "function") hudPos(); });
  if (stileCorr() === "basico") { setTimeout(() => { try { cvAgg(); sbarAgg(); } catch (_) {} }, 400); }
}
window.avaPos = () => { if (typeof sgAvatar === "function") sgAvatar(); if (typeof posCiondolo === "function") posCiondolo(); if (typeof placeAvatar === "function") placeAvatar(); if (typeof hudPos === "function") hudPos(); };
const SCHEMA = [
  ["COLORI", [["accent", "color", "Colore principale"], ["bg", "color", "Sfondo"], ["text", "color", "Testo"], ["ok", "color", "Colore «ok / ascolto»"], ["warn", "color", "Colore avvisi"]]],
  ["FORMA", [["raggio", "range", "Angoli arrotondati (px): 0 = squadrati", 0, 20]]],
  ["DIMENSIONI", [["ui", "range", "Scala dell'interfaccia %", 70, 140], ["pw", "range", "Larghezza dei pannelli", 220, 460], ["chat", "range", "Testo della chat", 12, 26],
                  ["subs", "range", "Testo dei sottotitoli", 12, 40], ["avaS", "range", "Dimensione avatar %", 50, 170]]],
  ["POSIZIONE", [["avaX", "range", "Avatar: sinistra ↔ destra", -320, 320], ["avaY", "range", "Avatar: su ↔ giù", -260, 260], ["subb", "range", "Sottotitoli: altezza dal basso", 20, 420]]],
  ["TRASPARENZE", [["glass", "range", "Pannelli (vetro) %", 0, 100], ["bgfx", "range", "Sfondo animato %", 0, 100]]],
  ["LAYOUT", [["layout", "select", "Layout", [["hud", "Classico (HUD)"], ["dash", "Dashboard (situazione + chat, avatar piccolo)"], ["sinapsi", "Sinapsi (il cervello di Alisa come rete)"], ["chat", "Chat (solo conversazione)"]]],
              ["dashAngolo", "select", "Avatar piccolo: angolo", [["tr", "alto a destra"], ["tl", "alto a sinistra"], ["br", "basso a destra"], ["bl", "basso a sinistra"]]],
              ["dashAva", "range", "Avatar piccolo: dimensione (px)", 90, 320]]],
  ["LEGGIBILITÀ", [["ct", "range", "Contrasto dei pannelli %", 100, 180], ["br", "range", "Luminosità dei testi %", 90, 160], ["pfsL", "range", "Testo pannello sinistro %", 80, 170],
                    ["pfsR", "range", "Testo pannello destro %", 80, 170], ["chipS", "range", "Testo domande rapide %", 80, 160], ["hudS", "range", "Testo pop-up di stato %", 80, 170]]],
  ["RIQUADRO SINISTRO · IA E SISTEMI", [["dMeters", "check", "Anelli GPU / VRAM e valori"], ["dModel", "check", "Modello caricato e dettagli"], ["dJob", "check", "Riga «sta rispondendo a…»"], ["dServ", "check", "Elenco servizi"]]],
  ["RIQUADRO DESTRO · CASA", [["dWeather", "check", "Meteo"], ["dStats", "check", "Temperatura casa e luci accese"], ["dTiles", "check", "Luci e prese"], ["dEnergia", "check", "Consumi"], ["dTemps", "check", "Temperature delle stanze"], ["dNovita", "check", "Dispositivi nuovi o non raggiungibili"]]],
  ["POP-UP DI STATO", [["showHud", "check", "Mostra il pop-up"], ["hudDet", "check", "Riga del dettaglio"], ["hudEng", "check", "Riga delle schede in uso"]]],
  ["CHAT E AVATAR", [["showLog", "check", "Cronologia dei messaggi"], ["showAvatar", "check", "Mostra l'avatar (spegni per solo chat)"],
                     ["showStats", "check", "Dati sotto le risposte (token, velocità, tempo, modello)"], ["showThink", "check", "Mostra il ragionamento (comprimibile)"]]],
  ["MOSTRA / NASCONDI", [["showL", "check", "Pannello sinistro (IA e sistemi)"], ["showR", "check", "Pannello destro (casa e telecamere)"], ["showChips", "check", "Domande rapide"],
                         ["showReactor", "check", "Reattore"], ["showClock", "check", "Orologio"], ["showSub", "check", "Sottotitoli"],
                         ["subMode", "select", "Sottotitoli: quando", [["auto", "Solo se la chat non si vede (consigliato)"], ["sempre", "Sempre"]]]]],
];
function disegnaConfig() {
  const perm = STILI_UI[stileCorr()].perm, okLay = STILI_UI[stileCorr()].layouts;   // ogni stile mostra solo le opzioni che hanno senso per lui
  const schema = perm ? SCHEMA.map(([g, items]) => [g, perm[g] === "*" ? items : items.filter(it => (perm[g] || []).includes(it[0]))]).filter(([, items]) => items.length) : SCHEMA;
  let aperti = ["COLORI"]; try { const a = JSON.parse(store.get("cfg_aperti")); if (Array.isArray(a)) aperti = a; } catch (_) {}   // gruppi chiusi di partenza: si apre solo ciò che serve, e si ricorda
  $("cfg-body").innerHTML = `<div class="cfg-g">STILE DELL'INTERFACCIA</div>` + htmlStili() + (perm ? `<div class="avhelp">Con lo stile ${STILI_UI[stileCorr()].nome} vedi solo le opzioni adatte. Passa a «Completo» per averle tutte.</div>` : "") + schema.map(([g, items]) => `<details class="cfg-sez" data-g="${g}" ${aperti.includes(g) ? "open" : ""}><summary class="cfg-g">${g}</summary>` + items.map(([k, tipo, et, mn, mx]) => tipo === "select" ?
    `<div class="cfg-r"><label>${et}</label><select data-k="${k}" style="flex:1;min-width:0;padding:6px;background:#04101a;color:var(--text);border:1px solid var(--line);border-radius:6px">${(k === "layout" ? mn.filter(([v]) => okLay.includes(v)) : mn).map(([v, n]) => `<option value="${v}" ${T[k] === v ? "selected" : ""}>${n}</option>`).join("")}</select></div>` : tipo === "color" ?
    `<div class="cfg-r"><label>${et}</label><input type="color" data-k="${k}" value="${T[k]}"></div>` : tipo === "check" ?
    `<div class="cfg-r"><label>${et}</label><input type="checkbox" data-k="${k}" ${T[k] ? "checked" : ""}></div>` :
    `<div class="cfg-r"><label>${et}</label><input type="range" data-k="${k}" min="${mn}" max="${mx}" value="${T[k]}"><output>${T[k]}</output></div>`).join("") + `</details>`).join("");
  if (["127.0.0.1", "localhost"].includes(location.hostname)) $("cfg-body").insertAdjacentHTML("beforeend", '<div class="cfg-g">CONFIGURAZIONE GUIDATA</div><div class="cfg-r"><a href="/wizard" style="color:var(--c)">Rifai la procedura guidata (cervello, voce, Home Assistant…)</a></div>');
  bindStili($("cfg-body"));
  $("cfg-body").querySelectorAll("details.cfg-sez").forEach(d => d.ontoggle = () => store.set("cfg_aperti", JSON.stringify([...$("cfg-body").querySelectorAll("details.cfg-sez[open]")].map(x => x.dataset.g))));
  $("cfg-body").querySelectorAll("input[data-k], select[data-k]").forEach(i => i.oninput = () => { const k = i.dataset.k; if (k === "layout") { cambiaLayout(i.value); return; }
    T[k] = i.type === "checkbox" ? i.checked : i.type === "range" ? +i.value : i.value; if (i.type === "range") i.nextElementSibling.textContent = i.value;
    store.set("tema", JSON.stringify(T)); applicaTema(); });
}
$("cfg-btn").onclick = () => { $("cfg-win").classList.toggle("open"); disegnaConfig(); };
function renderModelli(e) {
  if (e && e.lista) { RP.lista = e.lista; RP.attuale = e.attuale; if ($("rapide-menu")?.classList.contains("open") && RP.cur && !$("rp-mod")) rapideDisegna(); }
}