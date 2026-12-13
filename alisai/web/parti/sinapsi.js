/* ======================= layout SINAPSI: il cervello di Alisa come rete di nodi ======================= */
const sgLsInit = () => { try { return localStorage.getItem('sg_forma') !== '0'; } catch (_) { return true; } };
const SG = { vista: "cervello", vistaCar: "", stat: null, nodi: [], archi: [], map: new Map(), vic: new Map(), conteggi: {}, nasc: new Set(), sel: null, sel2: null, path: null, cerca: "", cam: { x: 0, y: 0, k: 1 },
  rep: 50, len: 50, etichette: true, flusso: true, focus: true, alpha: 1, imp: [], hover: null, caldo: new Map(), caricato: false, drag: null, w: 0, h: 0, ultimo: 0, tot: 0, d3: false, giu3: false, c3: { yaw: .6, pitch: .28, dist: 1450, tx: 0, ty: 0, tz: 0, auto: true }, forma: sgLsInit(), fi: 1, fulmini: [], tips: null, fasci: null, stile: (() => { try { return localStorage.getItem('sg_stile') || 'aurora'; } catch (_) { return 'aurora'; } })(), apri: 1, onde: [], passi: [], solo: new Set(), solo2: new Set(), storia: [], dentro: false, segui: false, ult: null, testa: null };
const sgHash = s => { let h = 0; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return Math.abs(h); };
const SG_COL = { router: "#5dffb0", suite: "#ffd24a", strumento: "#ec4899", competenza: "#8b5cf6", nota: "#fde047", ricordo: "#38bdf8", cartella: "#f59e0b", documento: "#3b82f6", servizio: "#2dd4bf", scheda: "#fb7185", consultazione: "#f97316", promemoria: "#d8b4fe", cronologia: "#2dd4bf", dispositivo: "#4ade80", carattere: "#ff4d94", foto: "#a3e635", video: "#fb923c", audio: "#c084fc", mese: "#84cc16", sentinella: "#22d3ee", flusso: "#67e8f9", sintesi: "#f5b301", db: "#38bdf8", tabella: "#93c5fd", processo: "#34d399", persona: "#ff8fb1", wiki: "#f0abfc", prova: "#fdba74", altro: "#94a3b8" };
const SG_NOMI = { router: "Alisa", suite: "Area", strumento: "Strumenti · Corteccia motoria", competenza: "Routine · Cervelletto", nota: "Note · Lobo parietale", ricordo: "Ricordi · Ippocampo", cartella: "Cartelle", documento: "Documenti · Area di Wernicke", servizio: "Servizi", scheda: "Schede video", consultazione: "Ricerche · Associativa", promemoria: "Promemoria", cronologia: "Conversazioni · Area di Broca", dispositivo: "Dispositivi · Tronco encefalico", carattere: "Carattere · Corteccia prefrontale", foto: "Foto · Corteccia visiva", video: "Video · Area temporo-occipitale", audio: "Audio · Corteccia uditiva", mese: "Epoca (mese)", sentinella: "Sentinelle · Talamo sensoriale", flusso: "Flussi n8n", sintesi: "Memoria (sintesi)", db: "Database / file di stato", tabella: "Tabella", processo: "Chi legge / scrive", persona: "Persona · Sistema limbico" };
const SG_SIMB = { router: "❂", suite: "◉", carattere: "✦", ricordo: "⬡", persona: "◎", foto: "▣", video: "▶", audio: "◉", mese: "▣", documento: "▯", cartella: "▯", nota: "◆", consultazione: "◆", competenza: "✶", promemoria: "✶", strumento: "✶", cronologia: "●", dispositivo: "◈", servizio: "◈", scheda: "◈", sentinella: "◈", flusso: "◈", db: "⬭", tabella: "⬭", processo: "⟳", sintesi: "⟳", wiki: "▤", prova: "✔" };
const sgAttivo = () => {
  const b = document.body;
  return b.classList.contains("layout-sinapsi") || (b.dataset.avatar === "sinapsi" && !b.classList.contains("layout-dash") && !b.classList.contains("layout-chat") && !b.classList.contains("mini") && !b.classList.contains("noAva"));
};
async function sgCarica(forza) {
  const vista = SG.vista;
  try { const r = await fetch("/api/grafo?" + authQ() + (forza ? "&forza=1" : "") + "&vista=" + vista + (vista === "dati" && SG.nomi ? "&nomi=1" : "") + "&utente=" + encodeURIComponent(utente)); if (!r.ok) throw 0; const d = await r.json();
    if (vista !== SG.vista) return;   // nel frattempo hai cambiato vista
    const prima = SG.vistaCar === vista ? SG.map : new Map();   // aggiornando la stessa vista i nodi restano dov'erano
    SG.vistaCar = vista; SG.stat = d.stat || null;
    SG.nodi = d.nodi; SG.archi = d.archi; SG.conteggi = d.conteggi; SG.tot = d.documenti || 0; SG.map = new Map(); SG.vic = new Map();
    const n = SG.nodi.length; let nuovi = 0; const nuoviQ = [];
    SG.nodi.forEach((o, i) => { SG.map.set(o.id, o); SG.vic.set(o.id, []); const a = i * 2.399963, r2 = 40 + Math.sqrt(i) * 38; o.x = Math.cos(a) * r2; o.y = Math.sin(a) * r2; o.vx = o.vy = 0; o.z = ((sgHash(o.id) % 1000) / 1000 - .5) * 460; o.vz = 0; o.px = o.x; o.py = o.y; o.ps = 1; o.pz = 0; o.vis = true;
      const v = prima.get(o.id); if (v) { o.x = v.x; o.y = v.y; o.z = v.z; o.px = v.px; o.py = v.py; } else { nuovi++; if (prima.size) { SG.caldo.set(o.id, .95); if (o.t === "consultazione") nuoviQ.push(o.id); } }   // dopo un aggiornamento i nodi nuovi si accendono
      o.r = 2.6 + Math.sqrt(o.g || 1) * 1.15 + (o.t === "router" ? 14 : 0) + (o.u ? Math.min(5, o.u * 1.1) : 0) + (o.c ? 1.4 : 0) + (o.t === "carattere" ? 1.5 : 0); o.h = false; o.nf = 1;   // i documenti più consultati sono più grandi
    });
    if (prima.size && nuovi) sgPasso(nuovi + (nuovi === 1 ? " nodo nuovo" : " nodi nuovi"), true);
    SG.archi = SG.archi.filter(([a, b]) => SG.map.has(a) && SG.map.has(b)); SG.archi.forEach(([a, b]) => { SG.vic.get(a).push(b); SG.vic.get(b).push(a); });
    if (SG.forma) sgForma(prima); sgSoloCarica(); sgFiltra(false);
    let kq = 0; for (const q of nuoviQ.slice(0, 3)) for (const d of (SG.vic.get(q) || []).filter(v => v.startsWith("d:")).slice(0, 4)) sgCatena(["r:alisa", "m:cons", q, d], "#ff9f43", 150 * kq++);
    if (kq) sgPasso("Documenti trovati (" + kq + ")");
    SG.caricato = true; if (!prima.size) SG.nasce = performance.now(); SG.alpha = prima.size ? .35 : SG.forma ? .45 : 1; if (!prima.size) SG.sel = SG.sel2 = SG.path = null; else if (SG.sel && !SG.map.has(SG.sel)) SG.sel = null; sgPannelli(); if (!prima.size) { setTimeout(sgAdatta, 80); setTimeout(sgAdatta, 1200); }
  } catch (_) { $("sg-insp").textContent = "Non riesco a leggere il cervello (serve l'accesso al server)."; }
}
const SG_VISTE = {   // tre viste, tre domande: com'è fatta (CERVELLO), cosa sa (SECOND BRAIN), dove lo tiene (MEMORIA & DB)
  cervello: { b: "sg-v-cerv", titolo: "ALISA · CERVELLO", cerca: "Cerca nel cervello…", leg: "TUTTO insieme, come un cervello vivo: la macchina (modelli, strumenti, servizi, sentinelle, dispositivi) e ciò che sa (ricordi, carattere, persone, conversazioni, foto, video, audio, documenti del NAS). Clicca un chip (Ricordi, Carattere, Persone, Conversazioni) e compaiono i filtri di dettaglio. Clicca un nodo per aprirlo, modificarlo o farlo analizzare ad Alisa.",
    insp: "Clicca un nodo per metterlo a fuoco: si illuminano solo lui e le sue connessioni, e leggi qui la sua nota. Maiusc+clic su un secondo nodo per tracciare il percorso. Questa è la vista completa; i chip in alto filtrano per tipo." },
  ricordi: { b: "sg-v-ric", titolo: "ALISA · RICORDI", cerca: "Cerca tra i ricordi…", leg: "Solo i ricordi: raggruppati per tipo (carattere, regole, profilo, persone, preferenze, obiettivi, fatti), collegati a chi li ha (persone, ospiti, casa). ● sempre in mente · ○ solo se serve.",
    insp: "Qui ci sono solo i RICORDI. Filtra per tipo, di chi sono e fonte (detti da te, imparati da sola, Rebrain, Discord). Ognuno vede i propri e quelli di casa; il proprietario vede quelli di tutti." },
  second: { b: "sg-v-sec", titolo: "ALISA · CONOSCENZA", cerca: "Cerca tra ricordi, note, documenti…", leg: "Solo conoscenza: ricordi (per tipo, di chi, da dove), note, routine, promemoria, conversazioni per canale, documenti e foto, ricerche, persone. ● sempre in mente · ○ solo se serve · arancione = ricerche recenti.",
    insp: "Qui c'è tutto ciò che Alisa SA. Usa i chip in alto per filtrare (tipo di ricordo, di chi è, fonte, canale): righe diverse si combinano. Ogni persona vede i propri ricordi e quelli di casa. Un ricordo con ● è sempre nella sua mente; con ○ lo trova solo cercando." },
  dati: { b: "sg-v-dat", titolo: "ALISA · DATI", cerca: "Cerca tra i dati (tipo, mese)…", leg: "Solo i dati, per fonte (NAS, archivio) e tipo di file (foto, documenti, video, audio, altro), con i conteggi veri. Etichette anonime: niente nomi di file né di cartelle. Nessuna memoria personale di Alisa.",
    insp: "Qui ci sono solo i DATI: ogni fonte configurata, i suoi tipi di file e i mesi, con quanti file sono. Le etichette sono anonime; il proprietario può attivare «Mostra i nomi» per le sole cartelle." },
  memoria: { b: "sg-v-mem", titolo: "ALISA · DB", cerca: "Cerca database e tabelle…", leg: "Solo la parte tecnica: database, tabelle (con quante righe), file di stato, chi scrive e chi legge. Nessun contenuto.",
    insp: "Qui vedi DOVE e COME è conservata la memoria: i database (memoria.db, archivio.db, nas.db), le tabelle con il numero di righe, e quali parti di Alisa le leggono o le scrivono. Il contenuto è in CONOSCENZA." } };
function sgVista(v) {
  if (v === "ricordi") v = "second";   // «Ricordi» è stato unito a CONOSCENZA
  if (SG.vista === v || !SG_VISTE[v]) return; const V = SG_VISTE[v], prev = SG.vista; SG.vista = v; SG.nasc = new Set(); SG.solo2 = new Set(); SG.sel = SG.sel2 = SG.path = null; SG.cerca = ""; $("sg-q").value = ""; $("sg-res").innerHTML = "";
  if (v === "memoria" && prev !== "memoria") { SG._formaPrima = SG.forma; SG.forma = false; SG.forma3 = null; }   // lo schema tecnico dei DB non sta dentro la sagoma del cervello
  else if (prev === "memoria" && v !== "memoria") { SG.forma = SG._formaPrima !== undefined ? SG._formaPrima : sgLsInit(); }
  if ($("sg-t-forma")) { $("sg-t-forma").classList.toggle("on", SG.forma); $("sg-t-forma").lastElementChild.textContent = SG.forma ? "sì" : "no"; }
  for (const k in SG_VISTE) $(SG_VISTE[k].b).classList.toggle("on", k === v || (v === "second" && k === "ricordi"));
  if ($("sg-nomi")) $("sg-nomi").hidden = v !== "dati"; if ($("sg-fm")) { $("sg-fm").hidden = v !== "dati"; $("sg-fm").onclick = () => { if (window.FileManager) FileManager.apri(); }; } if ($("sg-nuovo")) $("sg-nuovo").style.display = v === "dati" ? "none" : "";
  $("sg-titolo").textContent = V.titolo; $("sg-q").placeholder = V.cerca; $("sg-insp").textContent = V.insp; if ($("sg-leg-v")) $("sg-leg-v").textContent = V.leg;
  $("sg-sub").textContent = "Carico…"; sgCarica();
}
function sgPannelli() {
  const s = SG.stat;
  $("sg-sub").textContent = sgSB() && s ? [`${s.ricordi || 0} ricordi (${s.nel_prompt || 0} sempre in mente)`, s.persone ? `${s.persone} persone` : "", s.note != null ? `${s.note} note · ${s.routine || 0} routine` : "",
      `${s.conversazioni || 0} messaggi`, s.documenti != null ? `${s.documenti} documenti (${s.pezzi || 0} brani)` : "", s.foto ? `${s.foto} foto` : "", s.video ? `${s.video} video` : "", s.audio ? `${s.audio} audio` : "", s.consultazioni ? `${s.consultazioni} consultazioni` : ""].filter(Boolean).join(" · ") :
    SG.vista === "memoria" && s ? `${SG.conteggi.db || 0} archivi · ${s.tabelle || 0} tabelle · ${(s.righe || 0).toLocaleString("it-IT")} righe` :
    `${SG.nodi.length} nodi · ${SG.archi.length} connessioni`;
  const hubs = [...SG.nodi].sort((a, b) => b.g - a.g).slice(0, 9);
  $("sg-hubs").innerHTML = hubs.map(h => `<div class="sg-hub" data-id="${esc(h.id)}"><i style="background:${SG_COL[h.t]}"></i><span>${esc(h.n)}</span><em>${h.g}</em></div>`).join("");
  $("sg-hubs").querySelectorAll(".sg-hub").forEach(e => e.onclick = () => sgSeleziona(e.dataset.id, false, true));
}
function sgAdatta() {
  const v = SG.nodi.filter(n => !n.h); if (!v.length || !SG.w) return;
  const isSin = document.body.classList.contains("layout-sinapsi");
  const topPad = isSin ? (($("sg-tools")?.offsetHeight || 32) + ($("sg-chips")?.offsetHeight || 36) + 32) : 48, botPad = 36;
  const availW = Math.max(220, SG.w - 56), availH = Math.max(160, SG.h - topPad - botPad);
  const S = (SG.S || 1) * (SG.apri || 1);
  if (SG.d3) { const c = SG.c3, m = k => v.reduce((s, n) => s + n[k], 0) / v.length, cx = SG.forma ? 0 : m("x"), cy = SG.forma ? 35 * S : m("y"), cz = SG.forma ? 0 : m("z");
    const rNodi = Math.max(80, ...v.map(n => Math.hypot(n.x - cx, n.y - cy, n.z - cz))), R = SG.forma ? Math.max(rNodi, 365 * S) : rNodi;
    SG.vola = { tx: cx, ty: cy - (topPad - botPad) * .28, tz: cz, dist: Math.max(280, Math.min(4000, R * 1950 / Math.min(availW, availH) * 1.14)) }; c.pausa = performance.now(); return; }
  let x0 = Math.min(...v.map(n => n.x)), x1 = Math.max(...v.map(n => n.x)), y0 = Math.min(...v.map(n => n.y)), y1 = Math.max(...v.map(n => n.y));
  if (SG.forma) { x0 = Math.min(x0, -395 * S); x1 = Math.max(x1, 385 * S); y0 = Math.min(y0, -305 * S); y1 = Math.max(y1, 405 * S); }
  const k = Math.min(availW / (x1 - x0 + 96), availH / (y1 - y0 + 92), 2.0);
  SG.cam = { k, x: -(x0 + x1) / 2 * k, y: (topPad - botPad) / 2 - (y0 + y1) / 2 * k };
}
function sgSeleziona(id, secondo, centra) {
  if (!SG.map.has(id)) return;
  if (secondo && SG.sel && SG.sel !== id) { SG.sel2 = id; SG.path = sgPercorso(SG.sel, id); sgIspettore(id, SG.path); return; }
  SG.sel = id; SG.sel2 = null; SG.path = null; sgIspettore(id);
  if (centra) { const n = SG.map.get(id); if (SG.d3) { sgPush(); SG.vola = { tx: n.x, ty: n.y, tz: n.z, dist: Math.min(SG.c3.dist, 380) }; } else { SG.cam.x = -n.x * SG.cam.k; SG.cam.y = -n.y * SG.cam.k; } }
}
function sgPercorso(a, b) {   // percorso più corto tra due nodi (ricerca in ampiezza)
  const prec = new Map([[a, null]]), coda = [a];
  while (coda.length) { const c = coda.shift(); if (c === b) break; for (const v of SG.vic.get(c) || []) if (!prec.has(v) && !SG.map.get(v).h) { prec.set(v, c); coda.push(v); } }
  if (!prec.has(b)) return null; const p = []; for (let c = b; c; c = prec.get(c)) p.push(c); return p.reverse();
}
async function sgIspettore(id, percorso) {
  const n = SG.map.get(id), box = $("sg-insp"), sb = SG_SIMB[n.t] ? `<span style="color:${SG_COL[n.t]}">${SG_SIMB[n.t]}</span> ` : "";
  box.innerHTML = `<b>${sb}${esc(n.n)}</b>${SG_NOMI[n.t] || n.t} · ${n.g} connessioni` + (percorso ? `\nPercorso: ` + percorso.map(p => esc(SG.map.get(p).n)).join(" → ") : "") + "\nCarico…";
  try { const d = await (await fetch("/api/grafo/nodo?" + authQ() + "&vista=" + SG.vista + (SG.vista === "dati" && SG.nomi ? "&nomi=1" : "") + "&utente=" + encodeURIComponent(utente) + "&id=" + encodeURIComponent(id))).json();
    // azioni sul nodo trovato, in cima (sotto c'è il testo, anche lungo): aprirlo o farlo analizzare ad Alisa
    const apribile = ["documento", "foto", "video", "audio"].includes(d.tipo) && (d.p || n.p || id.startsWith("d:")) && !String(d.p || n.p || "").startsWith("alisai:");
    const gUrl = sc => "/api/grafo/file?" + authQ() + "&vista=" + SG.vista + "&utente=" + encodeURIComponent(utente) + "&id=" + encodeURIComponent(id) + (sc ? "&scarica=1" : "");
    const fileUrl = apribile ? gUrl(false) : "";
    const prev = d.tipo === "foto" && fileUrl ? `<img class="sg-prev" src="${fileUrl}" alt="">` :
      d.tipo === "video" && fileUrl ? `<video class="sg-prev" src="${fileUrl}" controls preload="metadata"></video>` :
      d.tipo === "audio" && fileUrl ? `<audio class="sg-prev" src="${fileUrl}" controls preload="metadata" style="height:38px"></audio>` :
      d.tipo === "documento" && d.estratto ? `<div class="sg-estr">${esc(d.estratto)}…</div>` : "";
    const memoria = d.fid !== undefined, nota = d.nid_db !== undefined, routine = !!d.routine_frase;
    const gestione = (memoria || nota || routine) ? `<div class="sg-az2">${memoria || nota ? '<button data-a="mod">✎ Modifica</button>' : ""}<button class="no" data-a="del">🗑 ${memoria ? "Dimentica" : "Elimina"}</button></div><div id="sg-ed"></div>` : "";
    const fileAz = apribile ? `<div class="sg-az2"><button data-a="apri">↗ Apri file</button><button data-a="scarica">⬇ Scarica</button>${window.FileManager && d.tipo !== "documento" || (window.FileManager && d.p) ? '<button data-a="fm">▤ File manager</button>' : ""}</div>` : (SG.vista === "dati" && window.FileManager && n.t !== "router" && !String(id).endsWith(":riservati") ? `<div class="sg-az2"><button data-a="fmdati">📁 Apri nel File manager</button></div>${n.t === "cartella" && !n.cart ? '<div class="sg-estr">Si apre dall\'inizio: con «Mostra i nomi» va dritto a questa cartella.</div>' : ""}` : "");
    box.innerHTML = `<b>${sb}${esc(d.titolo)}</b>${SG_NOMI[d.tipo] || d.tipo} · ${n.g} connessioni` +
      prev + fileAz + gestione + `<div class="sg-az"><button data-a="ai">✦ Analizza e impara con Alisa</button></div><label class="sg-imp"><input type="checkbox" id="sg-impara" checked> Impara da questa analisi (salva ciò che serve nella sua memoria)</label>` +
      `<div class="sg-az"><input id="sg-dom" placeholder="Chiedi ad Alisa su questo…" autocomplete="off"><button data-a="chiedi">CHIEDI</button></div>` +
      (percorso ? `<br>Percorso: ` + percorso.map(p => esc(SG.map.get(p).n)).join(" → ") : "") +
      (d.testo ? `<br><br>${esc(d.testo)}` : "") + `<br><br>` + d.vicini.map(v => `<span class="vic" data-id="${esc(v.id)}" style="border-color:${SG_COL[v.t]}">${SG_SIMB[v.t] || "•"} ${esc(v.n)}</span>`).join("");
    box.querySelectorAll(".vic").forEach(e => e.onclick = () => sgSeleziona(e.dataset.id, false, true));
    box.scrollTop = 0;
    const chiedi = dom => { add("user", `${dom || "Analizza"}: ${d.titolo}`); webSend({ type: "grafo_ai", id, vista: SG.vista, utente, domanda: dom || "", impara: !$("sg-impara") || $("sg-impara").checked }); };
    const post = async (url, corpo) => { const r = await fetch(url + "?" + authQ() + "&utente=" + encodeURIComponent(utente), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) }); if (!r.ok) throw new Error(await r.text()); return r; };
    const dopo = () => { sgCarica(true); $("sg-insp").textContent = "Fatto. Il cervello si sta aggiornando…"; };
    box.querySelectorAll("button[data-a]").forEach(b => b.onclick = async () => { const a = b.dataset.a;
      if (a === "apri") window.open(gUrl(false), "_blank", "noopener");
      else if (a === "scarica") window.open(gUrl(true), "_blank", "noopener");
      else if (a === "fm") window.FileManager.apriFile(String(d.p || n.p || "")); else if (a === "fmdati") window.FileManager.apri(String(id).startsWith("nas:") || id === "m:nas" ? { s: "nas", p: n.cart || "" } : {});
      else if (a === "ai") chiedi("");
      else if (a === "chiedi") { const q = $("sg-dom").value.trim(); if (q) chiedi(q); }
      else if (a === "del") { if (!confirm(memoria ? "Dimenticare questo ricordo?" : nota ? "Eliminare questa nota?" : "Eliminare questa routine?")) return;
        try { if (memoria) await post("/api/mente", { azione: "elimina", id: d.fid }); else if (nota) await post("/api/grafo/azione", { azione: "nota_elimina", id: d.nid_db }); else await post("/api/grafo/azione", { azione: "routine_elimina", frase: d.routine_frase }); dopo(); } catch (e) { alert("Non riesco: " + (e.message || e)); } }
      else if (a === "mod") sgEditor(d, memoria, nota, post, dopo); });
    $("sg-dom").addEventListener("keydown", ev => { if (ev.key === "Enter") { const q = $("sg-dom").value.trim(); if (q) chiedi(q); } });
  } catch (_) {}
}
const SG_TIPI_RIC = [["fatto", "Fatto"], ["profilo", "Profilo"], ["persona", "Persona"], ["preferenza", "Preferenza"], ["obiettivo", "Obiettivo"], ["regola", "Regola"], ["carattere", "Carattere"]];
function sgEditor(d, memoria, nota, post, dopo) {   // modifica sul posto di un ricordo o di una nota, dall'ispettore
  const box = $("sg-ed"); if (!box) return;
  box.innerHTML = (nota ? `<input class="sg-ed" id="sg-ed-t" value="${esc(d.raw_titolo || "")}" placeholder="Titolo">` : `<select class="sg-ed" id="sg-ed-k">${SG_TIPI_RIC.map(([v, n]) => `<option value="${v}" ${v === d.k ? "selected" : ""}>${n}</option>`).join("")}</select>`) +
    `<textarea class="sg-ed" id="sg-ed-x">${esc(d.raw_testo || "")}</textarea><div class="sg-az2"><button data-ed="ok">💾 Salva</button><button data-ed="no">Annulla</button></div>`;
  box.querySelector("[data-ed=no]").onclick = () => { box.innerHTML = ""; };
  box.querySelector("[data-ed=ok]").onclick = async () => { const x = $("sg-ed-x").value.trim(); if (x.length < 3) return;
    try { if (nota) await post("/api/grafo/azione", { azione: "nota_modifica", id: d.nid_db, titolo: $("sg-ed-t").value, testo: x }); else await post("/api/mente", { azione: "modifica", id: d.fid, testo: x, tipo: $("sg-ed-k").value }); dopo(); } catch (e) { alert("Non riesco a salvare: " + (e.message || e)); } };
}
function sgNuovo() {   // aggiunge un ricordo/regola a mano, senza uscire dal cervello
  const box = $("sg-insp");
  box.innerHTML = `<b>＋ Nuovo ricordo</b>Scrivi cosa Alisa deve tenere a mente. Scegli il tipo: «Regola» e «Carattere» valgono per tutti, gli altri sono tuoi.<select class="sg-ed" id="sg-nu-k">${SG_TIPI_RIC.map(([v, n]) => `<option value="${v}">${n}</option>`).join("")}</select><textarea class="sg-ed" id="sg-nu-x" placeholder="Es. Giada preferisce il caffè senza zucchero"></textarea><div class="sg-az2"><button id="sg-nu-ok">💾 Ricorda</button></div>`;
  $("sg-nu-ok").onclick = async () => { const x = $("sg-nu-x").value.trim(); if (x.length < 3) return;
    try { const r = await fetch("/api/mente?" + authQ() + "&utente=" + encodeURIComponent(utente), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "aggiungi", tipo: $("sg-nu-k").value, testo: x }) });
      if (!r.ok) throw new Error(await r.text()); box.textContent = "Ricordato. Il cervello si sta aggiornando…"; sgCarica(true); } catch (e) { alert("Non riesco a salvare: " + (e.message || e)); } };
}
function sgTick() {
  const nodi = SG.nodi.filter(n => !n.h), a = SG.alpha; if (a < .004 || !nodi.length) return;
  const D3 = SG.d3, rep = (1 + SG.rep * .16) * (SG.forma ? .45 : 1), len = 22 + SG.len * 1.1, celle = new Map(), C = 70, kz = n => D3 ? Math.floor(n.z / C) : 0;
  for (const n of nodi) { const k = Math.floor(n.x / C) + "," + Math.floor(n.y / C) + "," + kz(n); (celle.get(k) || celle.set(k, []).get(k)).push(n); }
  for (const n of nodi) {
    const cx = Math.floor(n.x / C), cy = Math.floor(n.y / C), cz = kz(n);
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (let l = D3 ? -1 : 0; l <= (D3 ? 1 : 0); l++) for (const m of celle.get((cx + i) + "," + (cy + j) + "," + (cz + l)) || []) {
      if (m === n) continue; const dx = n.x - m.x, dy = n.y - m.y, dz = D3 ? n.z - m.z : 0, d2 = dx * dx + dy * dy + dz * dz + .01; if (d2 > C * C * 4) continue;
      const f = rep * 26 / d2 * (D3 ? 1.4 : 1); n.vx += dx * f * a; n.vy += dy * f * a; if (D3) n.vz += dz * f * a; }
    if (SG.forma && n.ax !== undefined) { const ks = .07 * a; n.vx += (n.ax - n.x) * ks; n.vy += (n.ay - n.y) * ks; if (D3) n.vz += (n.az - n.z) * ks; }
    else { n.vx -= n.x * .0012 * a; n.vy -= n.y * .0012 * a; if (D3) n.vz -= n.z * .0014 * a; } }
  for (const [x, y] of SG.archi) { const p = SG.map.get(x), q = SG.map.get(y); if (p.h || q.h) continue;
    const dx = q.x - p.x, dy = q.y - p.y, dz = D3 ? q.z - p.z : 0, d = Math.hypot(dx, dy, dz) || 1, f = (d - len) * (SG.forma ? .006 : .018) * a;
    p.vx += dx / d * f; p.vy += dy / d * f; q.vx -= dx / d * f; q.vy -= dy / d * f; if (D3) { p.vz += dz / d * f; q.vz -= dz / d * f; } }
  for (const n of nodi) { if (SG.drag && SG.drag.nodo === n) continue; n.vx *= .82; n.vy *= .82; n.x += n.vx; n.y += n.vy;
    if (D3) { n.vz *= .82; n.z += n.vz; } else n.z *= .93;
    if (SG.forma && n.ax !== undefined) { const R = 24 * (SG.S || 1) * SG.apri, dx = n.x - n.ax, dy = n.y - n.ay, dz = D3 ? n.z - n.az : 0, d = Math.hypot(dx, dy, dz); if (d > R) { const f = R / d; n.x = n.ax + dx * f; n.y = n.ay + dy * f; if (D3) n.z = n.az + dz * f; } } }
  SG.alpha *= nodi.length > 1500 ? .965 : .992;
}
// ---- vista 3D navigabile: camera orbitale (trascina), zoom (rotella), sposta (tasto destro / Maiusc), vola sul nodo (doppio clic)
const SG_SPR = {};
function sgSprite(hex) {
  if (SG_SPR[hex]) return SG_SPR[hex];
  const c = document.createElement("canvas"); c.width = c.height = 64; const x = c.getContext("2d"), gr = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(.16, hex); gr.addColorStop(.45, hex + "55"); gr.addColorStop(1, hex + "00"); x.fillStyle = gr; x.fillRect(0, 0, 64, 64); return SG_SPR[hex] = c;
}
const SG_STELLE = Array.from({ length: 170 }, () => { const u = Math.random() * 2 - 1, a = Math.random() * 6.2832, r = Math.sqrt(1 - u * u); return { x: r * Math.cos(a), y: u, z: r * Math.sin(a), b: .2 + Math.random() * .8 }; });
function sgRuota(c, x, y, z) {   // dal mondo alla camera (prima la rotazione attorno a Y, poi quella attorno a X)
  const cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch), x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
  return [x1, y * cp - z1 * sp, y * sp + z1 * cp];
}
/* ---- filtri per tipo (chip), forma del cervello umano (lobi anatomici), impulsi del pensiero ---- */
const SG_GRUPPI = [["carattere", "✦ Carattere", ["carattere"]], ["ricordo", "⬡ Ricordi", ["ricordo"]], ["persona", "◎ Persone", ["persona"]],
  ["foto", "▣ Foto", ["foto", "mese"]], ["video", "▶ Video", ["video"]], ["audio", "◉ Audio", ["audio"]], ["documento", "▯ Documenti", ["documento", "cartella"]], ["altro", "◇ Altro", ["altro"]],
  ["nota", "◆ Note", ["nota"]], ["ricerca", "◆ Ricerche", ["consultazione"]], ["conv", "● Conversazioni", ["cronologia"]],
  ["comando", "✶ Routine e promemoria", ["competenza", "promemoria"]], ["strumento", "✶ Strumenti", ["strumento"]],
  ["dispositivo", "◈ Dispositivi", ["dispositivo", "servizio", "scheda"]], ["sentinella", "◈ Sentinelle e flussi", ["sentinella", "flusso"]],
  ["archivi", "⬭ Database e tabelle", ["db", "tabella"]], ["processo", "⟳ Chi legge e scrive", ["processo", "sintesi"]],
  ["wiki", "▤ Wiki (second brain)", ["wiki"]], ["prova", "✔ Palestra e verifiche", ["prova"]]];
const SG_GR_DI = {}; for (const [id, , tipi] of SG_GRUPPI) for (const t of tipi) SG_GR_DI[t] = id;
// Aree anatomiche del cervello umano (x avanti=frontale / dietro=occipitale, y alto=parietale-motorio / basso=temporale-cervelletto, z emisferi)
const SG_CENTRI = {
  carattere: [.78, .18, 0],        // Corteccia Prefrontale (identità, carattere, regole, scelte)
  conv: [.54, -.18, .22],          // Area di Broca (produzione del linguaggio e dialogo)
  strumento: [.22, .76, -.15],     // Corteccia Motoria Primaria (azioni e strumenti)
  nota: [-.14, .68, .15],          // Lobo Parietale Superiore (memoria di lavoro, appunti)
  ricerca: [-.28, .44, -.15],      // Corteccia Associativa (ricerche e nessi)
  ricordo: [.18, .08, -.22],       // Ippocampo (memoria autobiografica ed episodica)
  persona: [.36, -.06, .22],       // Sistema Limbico / Amigdala (persone e legami affettivi)
  documento: [-.48, .22, -.24],    // Area di Wernicke (comprensione testi e documenti)
  audio: [.04, -.44, .34],         // Corteccia Uditiva Temporale (musica, voce, audio del NAS)
  video: [-.56, -.16, .28],        // Area Temporo-Occipitale MT/V5 (video e ricordi in movimento del NAS)
  foto: [-.86, .06, 0],            // Corteccia Visiva Primaria V1 (Lobo Occipitale: foto del NAS)
  comando: [-.58, -.58, 0],        // Cervelletto (memoria procedurale, routine, automatismi)
  archivi: [-.36, -.12, -.32],     // Nuclei profondi (database e tabelle)
  processo: [.02, -.22, 0],        // Corpo Calloso (flussi di lettura/scrittura)
  dispositivo: [-.18, -.82, 0],    // Tronco Encefalico (dispositivi, rete, casa)
  sentinella: [.65, -.42, 0],      // Talamo Sensoriale (sentinelle ed eventi esterni)
  wiki: [-.30, .32, .30],          // Corteccia temporale anteriore (conoscenza strutturata, concetti collegati)
  prova: [.58, .40, -.10]          // Corteccia cingolata anteriore (controllo degli errori e autovalutazione)
};
const SG_LOBI = [
  ["carattere", "CORTECCIA PREFRONTALE", "✦ Carattere e regole", "#ff4d94"],
  ["conv", "AREA DI BROCA", "● Conversazioni", "#2dd4bf"],
  ["strumento", "CORTECCIA MOTORIA", "✶ Strumenti e azioni", "#ec4899"],
  ["nota", "LOBO PARIETALE", "◆ Note e pensiero", "#fde047"],
  ["ricordo", "IPPOCAMPO", "⬡ Ricordi", "#38bdf8"],
  ["persona", "SISTEMA LIMBICO", "◎ Persone", "#ff8fb1"],
  ["documento", "AREA DI WERNICKE", "▯ Documenti", "#3b82f6"],
  ["audio", "CORTECCIA UDITIVA", "◉ Audio e musica", "#c084fc"],
  ["video", "TEMPORO-OCCIPITALE", "▶ Video", "#fb923c"],
  ["foto", "LOBO OCCIPITALE", "▣ Foto", "#a3e635"],
  ["comando", "CERVELLETTO", "✶ Routine", "#8b5cf6"],
  ["wiki", "LOBO TEMPORALE ANTERIORE", "▤ Wiki (second brain)", "#f0abfc"],
  ["prova", "CORTECCIA CINGOLATA", "✔ Palestra e verifiche", "#fdba74"]
];
const SG_RGB = {}, sgRgb = t => SG_RGB[t] || (SG_RGB[t] = (h => `${parseInt(h.slice(1, 3), 16)},${parseInt(h.slice(3, 5), 16)},${parseInt(h.slice(5, 7), 16)}`)(SG_COL[t] || "#78c8ff"));
const sgLs = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (_) {} return null; };
function sgSoloCarica() { try { SG.solo = new Set(JSON.parse(sgLs("sg_solo_" + SG.vista) || "[]")); } catch (_) { SG.solo = new Set(); } }
/* SECOND BRAIN: i chip sono su più righe (cosa, tipo di ricordo, di chi, fonte, canale). Dentro una riga le scelte si sommano, tra righe si incrociano:
   «Preferenze» + «Giada» = solo le preferenze di Giada. Id dei chip: «attributo:valore». */
const SG_SB_CAT = { ricordo: "ricordi", carattere: "ricordi", nota: "note", competenza: "routine", promemoria: "routine", cronologia: "conv", documento: "doc", cartella: "doc", foto: "foto", video: "video", audio: "audio", mese: "foto", consultazione: "ric", wiki: "wiki", prova: "prova" };
const SG_SB_RIGHE = [["cat", "AREE DELLA MEMORIA", [["ricordi", "⬡ Ricordi e carattere", "#38bdf8"], ["foto", "▣ Foto (Occipitale)", "#a3e635"], ["video", "▶ Video (Temp-Occip.)", "#fb923c"], ["audio", "◉ Audio (Uditiva)", "#c084fc"], ["doc", "▯ Documenti (Wernicke)", "#3b82f6"], ["note", "◆ Note (Parietale)", "#fde047"], ["routine", "✶ Routine (Cervelletto)", "#8b5cf6"], ["conv", "● Conversazioni (Broca)", "#2dd4bf"], ["ric", "◆ Ricerche", "#f97316"]]],
  ["k", "TIPO DI RICORDO", [["carattere", "✦ Carattere", "#ff4d94"], ["regola", "✦ Regole", "#ff8a5d"], ["profilo", "⬡ Profilo", "#38bdf8"], ["persona", "◎ Persone", "#ff8fb1"], ["preferenza", "⬡ Preferenze", "#ffd24a"], ["obiettivo", "✦ Obiettivi", "#5dffb0"], ["fatto", "⬡ Fatti", "#cbd5e1"]]],
  ["o", "DI CHI", null],
  ["f", "FONTE DEL RICORDO", [["utente", "Detti da te", "#38bdf8"], ["auto", "Imparati da sola", "#f97316"], ["rebrain", "Rebrain", "#8b5cf6"], ["palestra", "Palestra", "#fdba74"], ["discord", "Discord", "#5865f2"]]],
  ["ch", "CANALE", [["web", "Web", "#2dd4bf"], ["pc", "Computer", "#3b82f6"], ["telegram", "Telegram", "#38bdf8"], ["discord", "Discord", "#5865f2"]]]];
const sgSB = () => SG.vista === "second" || SG.vista === "ricordi";   // viste con i chip a più righe
const sgSbVal = (n, a) => a === "cat" ? SG_SB_CAT[n.t] : (n.t === "persona" || n.t === "suite") ? undefined : n[a];
function sgSbRighe() {   // le righe con i loro chip e il conteggio (solo i chip che hanno qualcosa)
  return SG_SB_RIGHE.filter(r => !(SG.vista === "ricordi" && (r[0] === "cat" || r[0] === "ch"))).map(([a, titolo, voci]) => {
    const cont = new Map(); for (const n of SG.nodi) { const v = sgSbVal(n, a); if (v !== undefined && v !== "") cont.set(v, (cont.get(v) || 0) + 1); }
    const lista = voci ? voci.filter(([v]) => cont.has(v)).map(([v, nome, col]) => [v, nome, col, cont.get(v)]) : [...cont].sort((x, y) => y[1] - x[1]).map(([v, c]) => [v, v, SG_COL.persona, c]);
    return [a, titolo, lista]; }).filter(r => r[2].length > (r[0] === "o" || r[0] === "ch" || r[0] === "f" ? 0 : 0));
}
function sgFiltraSB(salva) {
  const righe = sgSbRighe(), esiste = new Set(righe.flatMap(([a, , l]) => l.map(([v]) => a + ":" + v)));
  for (const g of [...SG.solo]) if (!esiste.has(g)) SG.solo.delete(g);
  const sel = {}; for (const g of SG.solo) { const i = g.indexOf(":"); (sel[g.slice(0, i)] = sel[g.slice(0, i)] || new Set()).add(g.slice(i + 1)); }
  SG.nasc = new Set(); const eHub = n => n.t === "suite" || n.t === "persona";
  for (const n of SG.nodi) n.h = n.t === "router" ? false : eHub(n) ? !!SG.solo.size : Object.entries(sel).some(([a, s]) => !s.has(sgSbVal(n, a)));
  const rango = n => !eHub(n) ? 0 : n.t === "persona" || /^(t|ch):/.test(n.id) ? 1 : 2;   // foglie < raccolte (persona, tipo, canale) < raccolte principali
  if (SG.solo.size) for (const r of [1, 2]) for (const n of SG.nodi) if (rango(n) === r) {   // una raccolta resta finché ha un figlio visibile
    n.h = !(SG.vic.get(n.id) || []).some(v => { const m = SG.map.get(v); return m && m.t !== "router" && rango(m) < r && !m.h; }); }
  SG.alpha = Math.max(SG.alpha, .5); if (salva) sgLs("sg_solo_" + SG.vista, JSON.stringify([...SG.solo])); sgChips();
}
function sgChipsSB(box) {
  box.classList.add("sb");
  box.innerHTML = sgSbRighe().map(([a, titolo, lista], i) => `<div class="sg-chr"><span class="sg-chl">${titolo}</span>` + (i === 0 ? `<button class="sg-ch ${SG.solo.size ? "" : "on"}" data-g="">TUTTO</button>` : "") +
    lista.map(([v, nome, col, c]) => `<button class="sg-ch ${SG.solo.has(a + ":" + v) ? "on" : ""}" data-g="${esc(a + ":" + v)}" style="--k:${col}"><i></i>${esc(nome)}<em>${c}</em></button>`).join("") + "</div>").join("");
  box.querySelectorAll(".sg-ch").forEach(b => b.onclick = () => { const g = b.dataset.g; if (!g) SG.solo.clear(); else SG.solo.has(g) ? SG.solo.delete(g) : SG.solo.add(g); sgFiltra(true); });
}
function sgFiltra(salva) {   // mostra solo i gruppi scelti (nessuno scelto = tutto); le suite restano finché hanno un figlio visibile
  if (sgSB()) return sgFiltraSB(salva);
  for (const g of [...SG.solo]) { const gr = SG_GRUPPI.find(x => x[0] === g); if (!gr || !SG.conteggi[gr[2][0]]) SG.solo.delete(g); }
  const nasc = new Set(); if (SG.solo.size) for (const [id, , tipi] of SG_GRUPPI) if (!SG.solo.has(id)) tipi.forEach(t => nasc.add(t));
  SG.nasc = nasc; for (const n of SG.nodi) n.h = nasc.has(n.t); sgSub2Applica();
  if (SG.solo.size) {   // le raccolte (persona, tipo, canale, poi le suite) restano finché hanno un figlio visibile
    const rango = n => n.t === "persona" || /^(t|ch):/.test(n.id) ? 1 : n.t === "suite" ? 2 : 0;
    for (const r of [1, 2]) for (const n of SG.nodi) if (rango(n) === r) n.h = !(SG.vic.get(n.id) || []).some(v => { const m = SG.map.get(v); return m && m.t !== "router" && rango(m) < r && !m.h; }); }
  SG.alpha = Math.max(SG.alpha, .5); if (salva) sgLs("sg_solo_" + SG.vista, JSON.stringify([...SG.solo])); sgChips();
}
function sgSub2Righe() {   // nel CERVELLO, scegliendo Ricordi/Carattere/Conversazioni compaiono gli stessi filtri di dettaglio di CONOSCENZA
  const ric = SG.solo.has("ricordo") || SG.solo.has("carattere"), conv = SG.solo.has("conv"), out = [];
  const riga = (a, tipi) => { const r = SG_SB_RIGHE.find(x => x[0] === a), cont = new Map(); for (const n of SG.nodi) if (tipi.includes(n.t)) { const v = n[a]; if (v !== undefined && v !== "") cont.set(v, (cont.get(v) || 0) + 1); }
    const lista = r[2] ? r[2].filter(([v]) => cont.has(v)).map(([v, nm, col]) => [v, nm, col, cont.get(v)]) : [...cont].sort((x, y) => y[1] - x[1]).map(([v, c]) => [v, v, SG_COL.persona, c]); if (lista.length) out.push([a, r[1], lista]); };
  if (ric) for (const a of ["k", "o", "f"]) riga(a, ["ricordo", "carattere"]);
  if (conv) riga("ch", ["cronologia"]);
  return out;
}
function sgSub2Applica() {
  const ric = SG.solo.has("ricordo") || SG.solo.has("carattere"), conv = SG.solo.has("conv");
  for (const g of [...SG.solo2]) { const a = g.slice(0, g.indexOf(":")); if ((a === "ch" && !conv) || (a !== "ch" && !ric)) SG.solo2.delete(g); }
  const sel = {}; for (const g of SG.solo2) { const i = g.indexOf(":"); (sel[g.slice(0, i)] = sel[g.slice(0, i)] || new Set()).add(g.slice(i + 1)); }
  for (const n of SG.nodi) { if (n.h) continue;
    if ((n.t === "ricordo" || n.t === "carattere") && ric) { for (const a of ["k", "o", "f"]) if (sel[a] && !sel[a].has(n[a])) { n.h = true; break; } }
    else if (n.t === "cronologia" && conv && sel.ch && !sel.ch.has(n.ch)) n.h = true; }
}
function sgChips() {
  const box = $("sg-chips"); if (!box) return;
  if (sgSB()) return sgChipsSB(box); box.classList.remove("sb");
  box.innerHTML = `<button class="sg-ch ${SG.solo.size ? "" : "on"}" data-g="">TUTTO</button>` + SG_GRUPPI.filter(([, , tp]) => SG.conteggi[tp[0]]).map(([id, nome, tp]) =>
    `<button class="sg-ch ${SG.solo.has(id) ? "on" : ""}" data-g="${id}" style="--k:${SG_COL[tp[0]]}"><i></i>${nome}<em>${SG.conteggi[tp[0]]}</em></button>`).join("");
  box.querySelectorAll(".sg-ch").forEach(b => b.onclick = () => { const g = b.dataset.g; if (!g) SG.solo.clear(); else SG.solo.has(g) ? SG.solo.delete(g) : SG.solo.add(g); sgFiltra(true); });
  const sub2 = sgSub2Righe();
  if (sub2.length) { box.classList.add("sb");
    box.insertAdjacentHTML("beforeend", sub2.map(([a, t, l]) => `<div class="sg-chr"><span class="sg-chl">${t}</span>` + l.map(([v, nome, col, c]) => `<button class="sg-ch ${SG.solo2.has(a + ":" + v) ? "on" : ""}" data-g2="${esc(a + ":" + v)}" style="--k:${col}"><i></i>${esc(nome)}<em>${c}</em></button>`).join("") + "</div>").join(""));
    box.querySelectorAll("[data-g2]").forEach(b => b.onclick = () => { const g = b.dataset.g2; SG.solo2.has(g) ? SG.solo2.delete(g) : SG.solo2.add(g); sgFiltra(true); }); }
}
// sagoma: due emisferi, lobi temporali, cervelletto e tronco. x avanti-dietro, y alto-basso (qui positivo = su, poi si inverte), z sinistra-destra
const SG_PROF = [[330, 5], [318, 80], [280, 150], [220, 205], [135, 238], [30, 250], [-80, 240], [-185, 208], [-262, 150], [-315, 75], [-335, 0], [-322, -70], [-290, -120], [-262, -170], [-210, -205], [-140, -215],
  [-95, -200], [-80, -230], [-62, -330], [-14, -338], [4, -240], [10, -190], [40, -182], [100, -178], [160, -168], [225, -135], [252, -95], [240, -58], [290, -50], [322, -30]];   // profilo del cervello (y verso l'alto): lobo frontale, occipitale, cervelletto, tronco, lobo temporale
function sgProfilo() {   // poligono liscio (Catmull-Rom chiuso)
  const P = SG_PROF, n = P.length, out = [];
  for (let i = 0; i < n; i++) { const p0 = P[(i + n - 1) % n], p1 = P[i], p2 = P[(i + 1) % n], p3 = P[(i + 2) % n];
    for (let k = 0; k < 6; k++) { const t = k / 6, t2 = t * t, t3 = t2 * t; out.push([0, 1].map(c => .5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3))); } }
  return out;
}
function sgDentroPoly(poly, x, y) { let d = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) d = !d; } return d; }
function sgDistPoly(poly, x, y) { let m = 1e9; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [ax, ay] = poly[j], [bx, by] = poly[i], dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1))); m = Math.min(m, Math.hypot(x - ax - dx * t, y - ay - dy * t)); } return m; }
function sgRuore(seed) {   // rumore liscio (con deformazione) per disegnare le circonvoluzioni
  const h = (x, y) => { let n = Math.imul(x, 374761393) + Math.imul(y, 668265263) + seed; n = Math.imul(n ^ n >>> 13, 1274126177); return ((n ^ n >>> 16) >>> 0) / 4294967296; }, sm = t => t * t * (3 - 2 * t);
  const vn = (x, y) => { const xi = Math.floor(x), yi = Math.floor(y), fx = sm(x - xi), fy = sm(y - yi); return (h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx) * (1 - fy) + (h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx) * fy; };
  return (x, y) => { const wx = vn(x * .6 + 5, y * .6) * 2 - 1, wy = vn(x * .6, y * .6 + 9) * 2 - 1; x += wx * .9; y += wy * .9; return vn(x, y) * .6 + vn(x * 2.1, y * 2.1) * .3 + vn(x * 4.3, y * 4.3) * .1 - .5; };
}
function sgGriglia(f, x0, y0, nx, ny, st) { const v = new Float32Array((nx + 1) * (ny + 1)); for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) v[j * (nx + 1) + i] = f(x0 + i * st, y0 + j * st); return v; }
function sgContorni(v, nx, ny, st, x0, y0, lv, cb) {   // curve di livello (marching squares)
  const W = nx + 1, ip = (a, b, xa, ya, xb, yb) => { const t = a / (a - b); return [xa + (xb - xa) * t, ya + (yb - ya) * t]; };
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const a = v[j * W + i] - lv, b = v[j * W + i + 1] - lv, c = v[(j + 1) * W + i + 1] - lv, d = v[(j + 1) * W + i] - lv, k = (a > 0) | (b > 0) << 1 | (c > 0) << 2 | (d > 0) << 3; if (k === 0 || k === 15) continue;
    const X = x0 + i * st, Y = y0 + j * st, T = () => ip(a, b, X, Y, X + st, Y), R = () => ip(b, c, X + st, Y, X + st, Y + st), B = () => ip(d, c, X, Y + st, X + st, Y + st), L = () => ip(a, d, X, Y, X, Y + st), seg = (p, q) => cb(p[0], p[1], q[0], q[1]);
    switch (k) { case 1: case 14: seg(L(), T()); break; case 2: case 13: seg(T(), R()); break; case 3: case 12: seg(L(), R()); break; case 4: case 11: seg(R(), B()); break; case 6: case 9: seg(T(), B()); break;
      case 7: case 8: seg(L(), B()); break; case 5: seg(L(), T()); seg(R(), B()); break; case 10: seg(T(), R()); seg(L(), B()); } }
}
function sgFormaGeom(S, M) {   // volume: il profilo ispessito (più spesso al centro, sottile ai bordi); sulla superficie i solchi delle circonvoluzioni
  const poly = SG.poly = sgProfilo(), ZF = 1.32, hf = (x, y) => sgDentroPoly(poly, x, y) ? 175 * Math.sqrt(Math.min(1, sgDistPoly(poly, x, y) / 150)) : 0;
  let sd = 12345; const rnd = () => { let t = sd += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }, pool = new Float32Array(M * 3); let n = 0, t = 0;
  while (n < M && t++ < M * 80) { const x = (rnd() * 2 - 1) * 340, y = -340 + rnd() * 595, z = (rnd() * 2 - 1) * 180; if (!sgDentroPoly(poly, x, y)) continue; const h = hf(x, y);
    if (Math.abs(z) < h && Math.abs(z) > 6) { pool[n * 3] = x * S; pool[n * 3 + 1] = -y * S; pool[n * 3 + 2] = z * S * ZF; n++; } }
  const x0 = -345, y0 = -345, nx = 138, ny = 120, st = 5, gh = sgGriglia(hf, x0, y0, nx, ny, st), nz = sgRuore(91), gn = sgGriglia((x, y) => hf(x, y) > 6 ? nz(x / 34, y / 34) : -1, x0, y0, nx, ny, st);
  const sup = [], A = [], B = [], nest = [], prof = [];
  for (const [lv, arr] of [[-.045, A], [.05, B]]) sgContorni(gn, nx, ny, st, x0, y0, lv, (xa, ya, xb, yb) => { arr.push(xa, ya, xb, yb); sup.push(xa * S, -ya * S, hf(xa, ya) * S * ZF, xb * S, -yb * S, hf(xb, yb) * S * ZF); });
  for (const lv of [35, 70, 105, 140, 165]) sgContorni(gh, nx, ny, st, x0, y0, lv, (xa, ya, xb, yb) => nest.push(xa * S, -ya * S, lv * S * ZF, xb * S, -yb * S, lv * S * ZF));
  for (let i = 0; i < poly.length; i++) { const [xa, ya] = poly[i], [xb, yb] = poly[(i + 1) % poly.length]; prof.push(xa * S, -ya * S, 18 * S * ZF, xb * S, -yb * S, 18 * S * ZF); }
  for (const pts of [[[-70, -118], [-170, -124], [-300, -100]], [[240, -58], [150, -30], [40, 0], [-60, 50]], [[40, 246], [20, 160], [-20, 90], [-60, 50]]]) {
    for (let i = 0; i < pts.length - 1; i++) { const [xa, ya] = pts[i], [xb, yb] = pts[i + 1]; prof.push(xa * S, -ya * S, Math.max(24, hf(xa, ya)) * S * ZF, xb * S, -yb * S, Math.max(24, hf(xb, yb)) * S * ZF); }
  }
  SG.solchi = { a: A, b: B };
  return { pool: pool.subarray(0, n * 3), linee: { sup: Float32Array.from(sup), nest: Float32Array.from(nest), prof: Float32Array.from(prof) } };
}
/* ---- cervello di Alisa come sfondo: stessa sagoma e stile Aurora della Sinapsi (CERVELLO, RICORDI, SECOND BRAIN, MEMORIA & DB), 3D, gira lentamente e si agita quando lei ragiona o risponde ---- */
const CB = { cv: null, g: null, N: null, L: null, A: null, S: null, Q: null, imp: [], arc: [], bur: [], sp: [], t: 0, last: 0, act: 0, spr: {}, op: -1 };
const CB_PAL = [[0, [255, 150, 60]], [.35, [255, 70, 170]], [.65, [150, 90, 255]], [1, [70, 200, 255]]];
function cbCol(t) { t = Math.max(0, Math.min(1, t)); for (let i = 1; i < CB_PAL.length; i++) if (t <= CB_PAL[i][0]) { const [a, c0] = CB_PAL[i - 1], [b, c1] = CB_PAL[i], u = (t - a) / (b - a); return c0.map((v, k) => Math.round(v + (c1[k] - v) * u)).join(","); } return CB_PAL[3][1].join(","); }
function cbInit() {
  let s = 7; const r = () => { s = Math.imul(s ^ s >>> 15, s | 1); s ^= s + Math.imul(s ^ s >>> 7, s | 61); return ((s ^ s >>> 14) >>> 0) / 4294967296; };
  const geo = sgFormaGeom(1, 340), p = geo.pool, n = p.length / 3, N = [], ZF = 1.3;   // il profilo è disegnato su una faccia sola: lo specchio sull'altra e lo ingrosso, così il cervello è intero da ogni lato
  const spec = a => { const o = new Float32Array(a.length * 2); o.set(a); for (let i = 0; i < a.length; i += 3) { o[a.length + i] = a[i]; o[a.length + i + 1] = a[i + 1]; o[a.length + i + 2] = -a[i + 2]; } for (let i = 2; i < o.length; i += 3) o[i] *= ZF; return o; };
  geo.linee.sup = spec(geo.linee.sup); geo.linee.nest = spec(geo.linee.nest);
  const pick = (x, y) => x > 140 ? "255,77,148" : x > 40 && y > 30 ? "45,212,191" : y < -90 ? (x > 0 ? "236,72,153" : "253,224,71") : x < -180 ? (y > 20 ? "251,146,60" : "163,230,53") : y > 80 ? (x < -40 ? "139,92,246" : "192,132,252") : x < -30 ? "59,130,246" : (r() < .35 ? "255,143,177" : "56,189,248");
  for (let i = 0; i < n; i++) { const nx = p[i * 3], ny = p[i * 3 + 1]; N.push({ x: nx, y: ny, z: p[i * 3 + 2] * ZF, ph: r() * 6.28, s: .6 + r() * .9, fl: 0, c: pick(nx, ny) }); }
  const sup = geo.linee.sup; for (let i = 0; i < 90 && sup.length; i++) { const k = Math.floor(r() * (sup.length / 6)) * 6; N.push({ x: sup[k], y: sup[k + 1], z: sup[k + 2], ph: r() * 6.28, s: .5 + r() * .5, fl: 0, c: pick(sup[k], sup[k + 1]), sf: 1 }); }   // terminali luminosi sulla corteccia
  const L = [], A = N.map(() => []), has = new Set(), link = (i, j, ox = 18, oy = 18, w = 0) => { const k = i < j ? i * 8192 + j : j * 8192 + i; if (has.has(k)) return; has.add(k); L.push({ i, j, ox: (r() - .5) * ox, oy: (r() - .5) * oy, w }); A[i] = A[i] || []; A[j] = A[j] || []; A[i].push(L.length - 1); A[j].push(L.length - 1); };
  const nb = N.length;
  for (let i = 0; i < nb; i++) { const a = N[i], d = []; for (let j = 0; j < nb; j++) if (j !== i) { const b = N[j]; d.push([(a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2, j]); } d.sort((u, v) => u[0] - v[0]); d.slice(0, 2).forEach(([dd, j]) => { if (dd < 6500) link(i, j); }); }
  for (let i = 0; i < nb; i++) if (!N[i].sf && r() < .32) {   // filamenti lunghi che escono dal cervello, con un punto luminoso in cima
    const a = N[i], m = Math.hypot(a.x, a.y, a.z) || 1, len = 50 + r() * 110, dx = a.x / m + (r() - .5) * .9, dy = a.y / m + (r() - .5) * .9, dz = a.z / m + (r() - .5) * .9;
    N.push({ x: a.x + dx * len, y: a.y + dy * len, z: a.z + dz * len, ph: r() * 6.28, s: .4 + r() * .4, fl: 0, c: a.c, sf: 1 }); link(i, N.length - 1, 70, 70); }
  const FAN = ["255,130,200", "175,130,255", "130,255,190", "255,130,200", "130,200,255", "175,130,255", "255,170,120", "130,255,190"];   // nodi esterni (servizi, dispositivi…) a ventaglio fuori dal cervello
  for (let k = 0; k < 8; k++) { const ang = k / 8 * 6.2832 + .3, R0 = 420 + r() * 90, hx = Math.cos(ang) * R0 * 1.15, hy = Math.sin(ang) * R0 * .85, hz = (r() - .5) * 300; N.push({ x: hx, y: hy, z: hz, ph: r() * 6.28, s: 1.7, fl: 0, c: "255,205,130" }); const h = N.length - 1, nt = 6 + Math.floor(r() * 5);
    for (let t = 0; t < nt; t++) { const aa = ang + (r() - .5) * 2.2, ll = 60 + r() * 100; N.push({ x: hx + Math.cos(aa) * ll, y: hy + Math.sin(aa) * ll, z: hz + (r() - .5) * 120, ph: r() * 6.28, s: .45, fl: 0, c: FAN[k], sf: 1 }); link(h, N.length - 1, 90, 90, FAN[k]); } }
  CB.N = N; CB.L = L; CB.A = A; CB.S = geo.linee.sup; CB.Q = geo.linee.nest;
}
function cbSprite(rgb) { if (CB.spr[rgb]) return CB.spr[rgb]; const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d"), q = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  q.addColorStop(0, "rgba(255,255,255,1)"); q.addColorStop(.18, `rgba(${rgb},.85)`); q.addColorStop(.5, `rgba(${rgb},.18)`); q.addColorStop(1, `rgba(${rgb},0)`); g.fillStyle = q; g.fillRect(0, 0, 64, 64); return CB.spr[rgb] = c; }
function cbOn() { const b = document.body; return b.classList.contains("stile-completo") && !b.classList.contains("layout-sinapsi") && !b.classList.contains("layout-dash") && !b.classList.contains("layout-chat") && b.dataset.avatar !== "sinapsi" && !b.classList.contains("mini") && (typeof T === "undefined" || +T.bgfx > 0) && !document.hidden; }
function cbFrame(now) {
  requestAnimationFrame(cbFrame);
  if (!CB.cv) { CB.cv = document.createElement("canvas"); CB.cv.id = "brainbg"; document.body.insertBefore(CB.cv, $("bg").nextSibling); CB.g = CB.cv.getContext("2d"); }
  const on = cbOn() && !document.body.classList.contains("sleep"); CB.cv.style.display = on ? "" : "none"; if (!on || $("imp-win").classList.contains("open")) return;
  const lg = document.body.classList.contains("leggera"), calmo = CB.act < .05, gap = T.ultraPerf ? 0 : (calmo ? 66 : 40) * (lg ? 1.5 : 1); if (now - CB.last < gap) return; CB.last = now;   // a riposo 15 fps, mentre lavora 25: non appesantisce il resto dell'interfaccia
  if (!CB.N) { try { cbInit(); } catch (e) { console.warn("brainbg", e); CB.N = []; CB.L = []; CB.A = []; CB.S = []; CB.Q = []; } }
  const N = CB.N, L = CB.L, A = CB.A, d = T.ultraPerf ? Math.min(devicePixelRatio, 1.5) : Math.min(devicePixelRatio, 1) * .75, W = Math.round(innerWidth * d), H = Math.round(innerHeight * d), g = CB.g, rnd = Math.random;
  if (CB.cv.width !== W || CB.cv.height !== H) { CB.cv.width = W; CB.cv.height = H; }
  const st = document.body.dataset.state, lv = typeof level === "number" ? level : 0, tgt = st === "thinking" ? 1 : st === "speaking" ? .8 + Math.min(.2, lv) : st === "listening" ? .45 : 0;
  CB.act += (tgt - CB.act) * .07; const a = CB.act; CB.t += Math.min(.1, (now - (CB.pt || now)) / 1000); CB.pt = now;
  const op = (document.body.classList.contains("leggera") ? .2 : .27) + .17 * a; if (Math.abs(op - CB.op) > .01) { CB.cv.style.opacity = op.toFixed(2); CB.op = op; }
  g.clearRect(0, 0, W, H); if (!N.length) return;
  const ang = CB.t * (.008 + .006 * a), ca = Math.cos(ang), sa = Math.sin(ang), pit = .12, cp = Math.cos(pit), sp = Math.sin(pit), sc = Math.min(W * .5, H * .95) * .0012, cx = W / 2, cy = H * .5, F = 900, amp = .4 + 1.6 * a;
  const pr = (x, y, z) => { const X = x * ca + z * sa, Z1 = -x * sa + z * ca, Y = y * cp - Z1 * sp, Z = y * sp + Z1 * cp, k = F / (F + Z); return [cx + X * sc * k, cy + Y * sc * k, Z, k]; };
  const P = N.map(n => { const w = CB.t * (1.1 + 1.0 * a); return pr(n.x + Math.sin(w + n.ph) * amp, n.y + Math.cos(w * 1.1 + n.ph * 1.3) * amp, n.z + Math.sin(w * .9 + n.ph * .7) * amp); });
  g.globalCompositeOperation = "lighter"; g.lineCap = "round";
  // corpo: alone morbido nei colori Aurora, più intenso quando lavora
  const R = 420 * sc, bg = g.createRadialGradient(cx - R * .1, cy + R * .15, 0, cx - R * .1, cy + R * .15, R); bg.addColorStop(0, `rgba(110,80,255,${(.14 + .1 * a).toFixed(2)})`); bg.addColorStop(.6, `rgba(80,110,255,${(.06 + .06 * a).toFixed(2)})`); bg.addColorStop(1, "rgba(70,150,255,0)"); g.fillStyle = bg; g.fillRect(0, 0, W, H);
  // curve di livello del volume (profondità) e solchi della corteccia
  const Q = CB.Q; g.lineWidth = d; g.strokeStyle = `rgba(190,150,255,${(.1 + .1 * a).toFixed(2)})`; g.beginPath(); for (let i = 0; i < Q.length; i += 6) { const u = pr(Q[i], Q[i + 1], Q[i + 2]), v = pr(Q[i + 3], Q[i + 4], Q[i + 5]); g.moveTo(u[0], u[1]); g.lineTo(v[0], v[1]); } g.stroke();
  const S = CB.S; g.lineWidth = d * (1 + .8 * a); g.strokeStyle = `rgba(160,200,255,${(.5 + .25 * a).toFixed(2)})`; g.beginPath(); for (let i = 0; i < S.length; i += 6) { const u = pr(S[i], S[i + 1], S[i + 2]), v = pr(S[i + 3], S[i + 4], S[i + 5]); g.moveTo(u[0], u[1]); g.lineTo(v[0], v[1]); } g.stroke();
  // sinapsi: fili curvi tra i neuroni
  g.lineWidth = d * (.8 + .5 * a); const grp = CB.G || (CB.G = (() => { const m = new Map(); for (const l of L) { const k = l.w || "130,175,255", b = m.get(k) || m.set(k, []).get(k); b.push(l); } return m; })());
  for (const [k, ls] of grp) { g.strokeStyle = `rgba(${k},${((l0 => l0 ? .13 : .1)(k !== "130,175,255") + .16 * a).toFixed(2)})`; g.beginPath();
    for (const l of ls) { const u = P[l.i], v = P[l.j]; g.moveTo(u[0], u[1]); g.quadraticCurveTo((u[0] + v[0]) / 2 + l.ox * sc * (1 + a), (u[1] + v[1]) / 2 + l.oy * sc * (1 + a), v[0], v[1]); } g.stroke(); }
  // impulsi a catena, più fitti quando ragiona
  const maxI = 24 + Math.round(110 * a), rate = .25 + 3.2 * a, white = cbSprite("255,255,255"); if (rnd() * 1.6 < rate && CB.imp.length < maxI && L.length) {   // due impulsi partono insieme verso lo stesso neurone: dove si incontrano nasce una scarica di energia
    const x = Math.floor(rnd() * N.length), ax = A[x]; if (ax && ax.length) { const l1 = ax[Math.floor(rnd() * ax.length)]; CB.imp.push({ l: l1, p: 0, dir: L[l1].i === x ? 1 : 0 }); if (ax.length > 1 && rnd() < .7) { const l2 = ax[Math.floor(rnd() * ax.length)]; if (l2 !== l1) CB.imp.push({ l: l2, p: 0, dir: L[l2].i === x ? 1 : 0 }); } } }
  CB.imp = CB.imp.filter(m => { m.p += .035 + .03 * a; const l = L[m.l], from = m.dir ? l.j : l.i, to = m.dir ? l.i : l.j;
    if (m.p >= 1) { const tt = N[to], urto = tt.fl > .85; tt.fl = 1; CB.bur.push({ i: to, v: 0, big: urto }); if (urto) { for (let k = 0; k < 6; k++) CB.sp.push({ i: to, a: rnd() * 6.28, v: 0, s: .5 + rnd() }); } if (rnd() < .55 + .3 * a && A[to].length) { const nl = A[to][Math.floor(rnd() * A[to].length)]; CB.imp.push({ l: nl, p: 0, dir: L[nl].i === to ? 0 : 1 }); } return false; }
    const u = P[from], v = P[to], x = u[0] + (v[0] - u[0]) * m.p, y = u[1] + (v[1] - u[1]) * m.p, sz = (16 + 10 * a) * d; g.globalAlpha = .95; g.drawImage(white, x - sz / 2, y - sz / 2, sz, sz); return true; });
  // scariche elettriche mentre pensa o parla
  if (a > .25 && rnd() < a * .35 && CB.arc.length < 6) { const i = Math.floor(rnd() * N.length), q0 = N[i]; let j = i; for (let t = 0; t < 30; t++) { const c = Math.floor(rnd() * N.length), q = N[c]; if (c !== i && (q0.x - q.x) ** 2 + (q0.y - q.y) ** 2 + (q0.z - q.z) ** 2 < 14000) { j = c; break; } } if (j !== i) { CB.arc.push({ i, j, v: 7 }); N[i].fl = N[j].fl = 1; } }
  g.strokeStyle = "rgba(255,255,255,.9)"; g.lineWidth = 1.4 * d; g.globalAlpha = 1;
  CB.arc = CB.arc.filter(z => { if (--z.v <= 0) return false; const u = P[z.i], v = P[z.j]; g.beginPath(); g.moveTo(u[0], u[1]); for (let k = 1; k < 7; k++) { const t = k / 7; g.lineTo(u[0] + (v[0] - u[0]) * t + (rnd() - .5) * 26 * d, u[1] + (v[1] - u[1]) * t + (rnd() - .5) * 26 * d); } g.lineTo(v[0], v[1]); g.stroke(); return true; });
  // neuroni colorati: alone, più grandi quando si accendono; i terminali sulla corteccia sfarfallano
  const nf = Math.round(a * 8); for (let k = 0; k < nf; k++) N[Math.floor(rnd() * N.length)].fl = 1;
  const ur = Math.min(W, H) / 800, nodo = i => { const n = N[i], p = P[i], br = n.sf ? .5 + .5 * Math.sin(CB.t * 4 + n.ph * 3) : .5 + .5 * Math.sin(CB.t * 1.3 + n.ph), sz = (6 + 5 * n.s + 6 * br * (1 + a) + 22 * n.fl) * d * p[3] * ur * .6;
    g.globalAlpha = Math.min(1, (.55 + .3 * br + .5 * n.fl + .2 * a) * (.45 + .55 * p[3] * p[3])); g.drawImage(cbSprite(n.c), p[0] - sz / 2, p[1] - sz / 2, sz, sz); };
  for (let i = 0; i < N.length; i++) if (P[i][2] > 0) nodo(i);   // prima i neuroni dietro, poi l'anima di Alisa al centro, poi quelli davanti
  { const c0 = pr(0, -10, 0), dorme = document.body.classList.contains("sleep"), col = dorme ? "120,140,210" : st === "thinking" ? "255,255,255" : st === "speaking" ? "140,255,205" : "255,222,140", bt = Math.exp(-((((CB.t * (.9 + a)) % 1) / .12) ** 2)), z = (26 + 22 * bt + 18 * a) * d * ur;   // l'anima di Alisa: un piccolo nucleo che batte, con il suo colore per stato
    g.globalAlpha = .75; g.drawImage(cbSprite(col), c0[0] - z, c0[1] - z, z * 2, z * 2); g.globalAlpha = .9; const z2 = z * .35; g.drawImage(white, c0[0] - z2, c0[1] - z2, z2 * 2, z2 * 2); }
  for (let i = 0; i < N.length; i++) if (P[i][2] <= 0) nodo(i);
  // incontri: anello di energia dove arriva un impulso; se ne arrivano due insieme, scintille
  g.strokeStyle = "rgba(255,255,255,1)"; CB.bur = CB.bur.filter(b => { b.v += .06; if (b.v >= 1) return false; const p = P[b.i], r0 = (b.big ? 46 : 24) * b.v * d * ur * p[3]; g.globalAlpha = (1 - b.v) * (b.big ? .95 : .55); g.lineWidth = (b.big ? 2.4 : 1.4) * d; g.beginPath(); g.arc(p[0], p[1], r0, 0, 7); g.stroke(); if (b.big && b.v < .5) { const q = cbSprite("255,255,255"), z = 60 * d * ur * p[3] * (1 - b.v); g.globalAlpha = (1 - b.v * 2) * .9; g.drawImage(q, p[0] - z / 2, p[1] - z / 2, z, z); } return true; });
  g.globalAlpha = 1; CB.sp = CB.sp.filter(s => { s.v += .05; if (s.v >= 1) return false; const p = P[s.i], r1 = 34 * s.v * s.s * d * ur, r0 = r1 * .5; g.globalAlpha = 1 - s.v; g.lineWidth = 1.6 * d; g.beginPath(); g.moveTo(p[0] + Math.cos(s.a) * r0, p[1] + Math.sin(s.a) * r0); g.lineTo(p[0] + Math.cos(s.a) * r1, p[1] + Math.sin(s.a) * r1); g.stroke(); return true; });
  for (const n of N) n.fl *= .84;
  g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
}
requestAnimationFrame(cbFrame);
function sgForma(prima) {   // assegna a ogni nodo un punto dentro la sagoma, nell'area del suo gruppo: niente ricalcoli pesanti, il layout si assesta subito
  const N = SG.nodi.length, S = Math.max(.9, Math.min(2.6, Math.cbrt(N / 260))), geom = sgFormaGeom(S, Math.max(3000, N * 3)), pool = geom.pool, M = pool.length / 3;
  SG.forma3 = geom.linee; SG.S = S; SG.corpo = sgCorpo(S, SG.stile); const per = {};
  for (const n of SG.nodi) { n.ax = n.ay = n.az = undefined; const gr = SG_GR_DI[n.t]; if (n.e) continue; if (gr) (per[gr] = per[gr] || []).push(n); else if (n.t === "router") n.ax = n.ay = n.az = 0; }
  let sd = 777; const rnd = () => { let t = sd += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const tutti = []; for (const [gr, lista] of Object.entries(per)) for (const n of lista) tutti.push([gr, n]);
  for (let a = tutti.length - 1; a > 0; a--) { const b = Math.floor(rnd() * (a + 1)); [tutti[a], tutti[b]] = [tutti[b], tutti[a]]; }
  const rest = Uint32Array.from({ length: M }, (_, k) => k); let nr = M;
  for (const [gr, n] of tutti) {   // ogni nodo sceglie tra alcuni punti liberi a caso quello più vicino alla sua zona, con rumore: lobi morbidi e mescolati
    if (nr <= 0) break; const c = SG_CENTRI[gr], cx = c[0] * 330 * S, cy = -c[1] * 235 * S, cz = c[2] * 195 * S; let best = 0, bs = 1e9;
    for (let t = 0; t < 14; t++) { const p = Math.floor(rnd() * nr), k = rest[p], d = Math.hypot(pool[3 * k] - cx, pool[3 * k + 1] - cy, pool[3 * k + 2] - cz) / (330 * S) + rnd() * .6; if (d < bs) { bs = d; best = p; } }
    const k = rest[best]; rest[best] = rest[--nr]; n.ax = pool[3 * k]; n.ay = pool[3 * k + 1]; n.az = pool[3 * k + 2];
  }
  const ext = SG.nodi.filter(n => n.e), chiave = n => n.t === "suite" ? n.id : ((SG.vic.get(n.id) || []).map(i => SG.map.get(i)).find(m => m && m.t === "suite" && m.e) || {}).id || n.t, gruppi = {};
  for (const n of ext) (gruppi[chiave(n)] = gruppi[chiave(n)] || []).push(n);
  Object.keys(gruppi).sort().forEach((k, i, ks) => { const th = .35 + i / ks.length * 6.2832;   // ogni servizio ha la sua direzione: i suoi nodi si aprono a ventaglio attorno alla corteccia
    for (const n of gruppi[k]) { const hub = n.t === "suite", r = hub ? .92 : .98 + rnd() * .16, a = th + (hub ? 0 : (rnd() - .5) * .38); n.ax = Math.cos(a) * r * 335 * S; n.ay = Math.sin(a) * r * 245 * S; n.az = (rnd() - .5) * 185 * S; } });
  let hubIdx = 0;
  for (const n of SG.nodi) if (n.ax === undefined) {   // suite e hub: nel baricentro dei loro figli con distribuzione a spirale aurea per evitare sovrapposizioni al centro
    const v = (SG.vic.get(n.id) || []).map(i => SG.map.get(i)).filter(m => m && m.ax !== undefined && m.t !== "router");
    const idx = hubIdx++, ang = idx * 2.399963, rad = (30 + (idx % 5) * 14) * S, dz = ((idx % 7) - 3) * 18 * S;
    if (v.length) {
      n.ax = v.reduce((s, m) => s + m.ax, 0) / v.length + Math.cos(ang) * rad;
      n.ay = v.reduce((s, m) => s + m.ay, 0) / v.length + Math.sin(ang) * rad * .82;
      n.az = v.reduce((s, m) => s + m.az, 0) / v.length + dz;
    } else { n.ax = Math.cos(ang) * rad; n.ay = Math.sin(ang) * rad; n.az = dz; } }
  for (const n of SG.nodi) { n.bx = n.ax; n.by = n.ay; n.bz = n.az; n.ax *= SG.apri; n.ay *= SG.apri; n.az *= SG.apri; }
  for (const n of SG.nodi) if (!prima || !prima.has(n.id)) { const j = sgHash(n.id); n.x = n.ax + (j % 17 - 8); n.y = n.ay + (j % 13 - 6); n.z = n.az + (j % 11 - 5); n.vx = n.vy = n.vz = 0; }
}
const SG_STILI = {   // stili ispirati alle immagini di riferimento: corpo traslucido, fili, collegamenti, alone, sfondo, terminali luminosi (tips), rete lontana, fasci di fibre
  neon: { nome: "Neon", corpo: 1, fili: .34, arco: .15, glow: .92, w: "90,220,255", w2: "150,90,255", bg: ["70,38,140", "18,34,90"], tips: ["120,255,170", "255,200,90", "190,120,255", "110,210,255", "255,120,200"], rete: "120,150,255", fasci: 1 },
  corteccia: { nome: "Corteccia", corpo: 1.35, fili: .36, arco: .12, glow: .8, fill: ["40,110,255", "15,50,150"], gc: ["140,215,255", "210,240,255"], bg: ["20,60,130", "4,12,40"], tips: ["140,215,255", "210,240,255"], rete: "90,170,255", fasci: 1 },
  vene: { nome: "Vene", corpo: 1.3, fili: .32, arco: .2, glow: .88, fill: ["20,40,120", "8,16,60"], gc: ["255,170,80", "110,220,255"], bg: ["40,20,90", "6,8,30"], tips: ["255,170,80", "120,220,255"], rete: "255,150,90", fasci: 1 },
  aurora: { nome: "Aurora", corpo: 1.15, fili: .30, arco: .16, glow: .90, fillGrad: [[0, "255,150,60"], [.35, "255,70,170"], [.65, "150,90,255"], [1, "70,200,255"]], gc: ["165,215,255", "220,180,255"], bg: ["50,20,100", "8,6,30"], tips: ["255,200,120", "255,120,200", "140,200,255"], rete: "220,140,255", fasci: 1 },
  scintille: { nome: "Scintille", corpo: 1.2, fili: .32, arco: .32, glow: .95, calore: 1, arcoCol: "255,150,60", fill: ["50,90,150", "20,40,90"], gc: ["120,180,240", "200,230,255"], bg: ["20,60,90", "4,14,30"], tips: ["255,150,60", "255,210,120"], fasci: 1 },
  fili: { nome: "Fili", corpo: .85, fili: .45, arco: .28, glow: .7, largo: 1.4, w: "80,230,200", w2: "90,120,255", bg: ["10,50,80", "4,16,40"], tips: ["80,230,200", "90,120,255"], fasci: 1 },
  nebulosa: { nome: "Nebulosa", corpo: 1.05, fili: .34, arco: .12, glow: 1.05, nebbia: 1, w: "185,140,255", gc: ["200,165,255", "120,210,255"], bg: ["110,50,170", "40,20,110"], tips: ["195,140,255", "110,215,255", "255,130,210"], rete: "170,130,255", fasci: 1 },
  neurone: { nome: "Neurone", corpo: .95, fili: .32, arco: .28, glow: .95, calore: 1, w: "255,180,95", gc: ["255,195,120", "130,210,255"], bg: ["130,70,20", "10,28,70"], tips: ["255,175,90", "120,210,255"], fasci: 1 },
  testa: { nome: "Testa", corpo: .95, fili: .34, arco: .18, glow: .92, testa: 1, w: "90,200,255", w2: "40,110,255", bg: ["20,50,130", "6,14,50"], tips: ["90,200,255"], rete: "90,170,255", fasci: 1 } };
const sgSt = () => SG_STILI[SG.stile] || SG_STILI.neon;
function sgStile(id) { if (!SG_STILI[id]) id = "neon"; SG.stile = id; sgLs("sg_stile", id); $("sg-stile").textContent = "✦ " + SG_STILI[id].nome.toUpperCase(); if (SG.forma3) SG.corpo = sgCorpo(SG.S || 1, id); }
const SG_SOFT = {};
function sgSoft(hex, a) { const k = hex + a; if (SG_SOFT[k]) return SG_SOFT[k]; const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), gr = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, hex + a); gr.addColorStop(.6, hex + "18"); gr.addColorStop(1, hex + "00"); x.fillStyle = gr; x.fillRect(0, 0, 128, 128); return SG_SOFT[k] = c; }
function sgCorpo(S, stile) {   // il cervello fisico in 2D (profilo anatomico): corpo traslucido, solchi luminosi, cervelletto a lamelle; per lo stile «testa» anche il profilo con i circuiti. Disegnato una volta sola
  const st = SG_STILI[stile] || SG_STILI.neon, sc = Math.min(1.4, 2000 / (1300 * S)), W = Math.ceil(1300 * S * sc), H = Math.ceil(900 * S * sc), cv = document.createElement("canvas"), x0 = -100, y0 = 40;
  cv.width = W; cv.height = H; const g = cv.getContext("2d");
  g.setTransform(sc, 0, 0, sc, W / 2 - x0 * S * sc, H / 2 - y0 * S * sc); g.lineJoin = g.lineCap = "round";
  let sd = 4242; const rnd = () => { let t = sd += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  if (st.testa) {   // profilo della testa (rivolta a destra) e circuiti che partono dalla nuca
    const B = (a, b, c, d, e, f) => g.bezierCurveTo(a * S, b * S, c * S, d * S, e * S, f * S), L = (x, y) => g.lineTo(x * S, y * S);
    g.beginPath(); g.moveTo(-170 * S, 430 * S); B(-170, 330, -330, 300, -380, 120); B(-430, -60, -330, -330, -20, -350); B(250, -370, 420, -230, 440, -60); L(445, 0); B(470, 50, 480, 90, 440, 120); L(430, 140);
    B(440, 170, 440, 185, 420, 195); B(430, 230, 410, 270, 360, 300); L(240, 330); B(220, 380, 220, 400, 230, 430);
    g.shadowColor = "rgba(80,170,255,.9)"; g.shadowBlur = 12 * S; g.strokeStyle = "rgba(110,190,255,.7)"; g.lineWidth = 2 * S; g.stroke(); g.shadowBlur = 0;
    g.lineTo(-170 * S, 430 * S); g.fillStyle = "rgba(40,110,255,.07)"; g.fill();
    for (let i = 0; i < 18; i++) { let x = (-370 - rnd() * 20) * S, y = (-250 + rnd() * 480) * S; g.beginPath(); g.moveTo(x, y);
      for (let k = 0; k < 5; k++) { x -= (40 + rnd() * 80) * S; g.lineTo(x, y); const dy = (rnd() < .5 ? -1 : 1) * (20 + rnd() * 50) * S; x -= Math.abs(dy) * .6; y += dy; g.lineTo(x, y); }
      g.strokeStyle = "rgba(90,200,255,.55)"; g.lineWidth = 1.3 * S; g.stroke(); g.fillStyle = "rgba(160,230,255,.9)"; g.beginPath(); g.arc(x, y, 3 * S, 0, 7); g.fill(); } }
  const poly = SG.poly || sgProfilo(), F = st.fill || ["120,80,230", "60,70,200"], GC = st.gc || ["190,150,255", "110,190,255"], sol = SG.solchi || { a: [], b: [] };
  const traccia = () => { g.beginPath(); poly.forEach(([x, y], i) => i ? g.lineTo(x * S, -y * S) : g.moveTo(x * S, -y * S)); g.closePath(); };
  const tr = (arr, col, w) => { g.beginPath(); for (let i = 0; i < arr.length; i += 4) { g.moveTo(arr[i] * S, -arr[i + 1] * S); g.lineTo(arr[i + 2] * S, -arr[i + 3] * S); } g.strokeStyle = col; g.lineWidth = w * S; g.stroke(); };
  const linea = (pts, col, w) => { g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(x * S, -y * S) : g.moveTo(x * S, -y * S)); g.strokeStyle = col; g.lineWidth = w * S; g.stroke(); };
  traccia(); let gr; if (st.fillGrad) { gr = g.createLinearGradient(330 * S, 0, -330 * S, 0); st.fillGrad.forEach(([o, c]) => gr.addColorStop(o, `rgba(${c},.32)`)); } else { gr = g.createRadialGradient(0, 0, 0, 0, 0, 340 * S); gr.addColorStop(0, `rgba(${F[0]},.28)`); gr.addColorStop(1, `rgba(${F[1]},.14)`); } g.fillStyle = gr; g.fill();
  g.save(); traccia(); g.clip();
  tr(sol.a, "rgba(4,2,26,.55)", 4.4); tr(sol.a, `rgba(${GC[0]},.55)`, 1.4); tr(sol.b, `rgba(${GC[1]},.38)`, 1.05);
  for (let k = 0; k < 16; k++) { g.beginPath(); for (let x = -310; x <= -60; x += 10) { const y = -112 - k * 6.5 - Math.sin((x + k * 13) / 38) * 3; x === -310 ? g.moveTo(x * S, -y * S) : g.lineTo(x * S, -y * S); } g.strokeStyle = `rgba(${GC[1]},.38)`; g.lineWidth = 1.05 * S; g.stroke(); }   // lamelle del cervelletto
  for (const pts of [[[-70, -118], [-170, -124], [-300, -100]], [[240, -58], [150, -30], [40, 0], [-60, 50]], [[40, 246], [20, 160], [-20, 90], [-60, 50]]]) { linea(pts, "rgba(4,2,26,.65)", 4.5); linea(pts, `rgba(${GC[0]},.48)`, 1.25); }   // tentorio, solco laterale e centrale
  g.restore(); g.shadowColor = `rgba(${GC[0]},.85)`; g.shadowBlur = 12 * S; traccia(); g.strokeStyle = `rgba(${GC[0]},.62)`; g.lineWidth = 2 * S; g.stroke();
  return { cv, x: x0 * S - W / 2 / sc, y: y0 * S - H / 2 / sc, w: W / sc, h: H / sc };
}
const sgCurva = (p, r) => { if (!(p.e || r.e)) return null; const dx = r.px - p.px, dy = r.py - p.py, k = ((sgHash(p.id + r.id) % 100) / 100 - .5) * .6; return [(p.px + r.px) / 2 - dy * k, (p.py + r.py) / 2 + dx * k]; };   // i collegamenti verso l'esterno sono filamenti curvi
function sgAlisa(g, n, ms, u, D, vis) {   // Alisa: l'anima del cervello. Disco scuro (stacca dal resto), loto di petali che ruota, alone sopra la testa, nucleo bianco-oro, dendriti e particelle; colore SUO (oro/bianco), mai mescolato al cervello: cambia solo con lo stato
  if (!Number.isFinite(n.px) || !Number.isFinite(n.py)) return;
  const stt = document.body.dataset.state || "idle", dorme = document.body.classList.contains("sleep"),
    C = dorme ? ["120,140,210", "#7888d0", "170,185,235"] : stt === "thinking" ? ["255,255,255", "#ffffff", "255,214,120"] : stt === "speaking" ? ["140,255,205", "#8cffcd", "230,255,245"] : ["255,222,140", "#ffde8c", "255,246,215"],   // [colore, hex, bagliore del nucleo]
    t = ms / 1000 * (stt === "thinking" ? 2.4 : stt === "speaking" ? 1.5 : dorme ? .3 : 1), R = (D ? Math.min(34, Math.max(7, n.r * n.ps * .65)) : n.r * .68),
    bpm = dorme ? 36 : stt === "thinking" ? 104 : stt === "speaking" ? 80 : stt === "listening" ? 68 : 58, ph = (ms / 1000 * bpm / 60) % 1,   // battito: «lub-dub» (due colpi ravvicinati, poi pausa)
    batti = Math.exp(-(((ph < .5 ? ph : ph - 1) / .05) ** 2)) + .6 * Math.exp(-(((ph - .27) / .06) ** 2)), resp = 1 + .14 * batti + (SG.caldo.get(n.id) || 0) * .22;
  g.save(); g.globalAlpha = vis;
  g.fillStyle = "rgba(6,4,22,.85)"; g.beginPath(); g.arc(n.px, n.py, R * 1.55, 0, 7); g.fill();   // disco scuro dietro: il colore di Alisa non si confonde con il cervello
  g.strokeStyle = `rgba(${C[0]},.55)`; g.lineWidth = 1.3 * u; g.beginPath(); g.arc(n.px, n.py, R * 1.55, 0, 7); g.stroke();
  g.globalCompositeOperation = "lighter";
  const Hh = R * 2.2 * resp; g.globalAlpha = vis * .24; g.drawImage(sgSoft(C[1], "77"), n.px - Hh, n.py - Hh, Hh * 2, Hh * 2); g.globalAlpha = vis;
  { const a = ph; g.globalAlpha = vis * (1 - a) * (1 - a) * .55; g.strokeStyle = `rgb(${C[2]})`; g.lineWidth = 1.6 * u * (1 - a * .6); g.beginPath(); g.arc(n.px, n.py, R * (1.0 + a * 2.4), 0, 7); g.stroke(); }   // onda che parte a ogni battito
  for (let k = 0; k < 2; k++) { const a = (t * .45 + k / 2) % 1; g.globalAlpha = vis * (1 - a) * .24; g.strokeStyle = `rgb(${C[0]})`; g.lineWidth = 1.2 * u; g.beginPath(); g.arc(n.px, n.py, R * (1.1 + a * 2.0), 0, 7); g.stroke(); }
  g.globalAlpha = vis;
  for (let k = 0; k < 10; k++) { const a0 = k / 10 * 6.2832 + Math.sin(t * .4 + k) * .15, L = R * (1.6 + (k % 4) * .35 + .22 * Math.sin(t * 1.3 + k * 2)), bend = Math.sin(t * .9 + k * 1.7) * R * .45, ex = n.px + Math.cos(a0) * L, ey = n.py + Math.sin(a0) * L,
      cx = n.px + Math.cos(a0 + .5) * L * .55 + Math.cos(a0 + 1.57) * bend, cy = n.py + Math.sin(a0 + .5) * L * .55 + Math.sin(a0 + 1.57) * bend;   // dendriti che escono dal disco
    g.strokeStyle = `rgba(${C[0]},.58)`; g.lineWidth = (1.35 - (k % 3) * .25) * u * (D ? Math.max(.6, n.ps) : 1); g.beginPath(); g.moveTo(n.px + Math.cos(a0) * R * 1.45, n.py + Math.sin(a0) * R * 1.45); g.quadraticCurveTo(cx, cy, ex, ey); g.stroke();
    g.fillStyle = `rgba(${C[2]},.88)`; g.beginPath(); g.arc(ex, ey, R * .07 + 1.1 * u, 0, 7); g.fill(); }
  // loto: due giri di petali che ruotano in senso opposto
  for (const [N, rot, len, w, al] of [[12, t * .35, 1.42, .32, .42], [8, -t * .5 + .4, 1.08, .28, .6]]) for (let k = 0; k < N; k++) {
    const a = rot + k / N * 6.2832, L = R * len * (1 + .06 * Math.sin(t * 2 + k)), bx = n.px + Math.cos(a) * R * .38, by = n.py + Math.sin(a) * R * .38, tx = n.px + Math.cos(a) * L, ty = n.py + Math.sin(a) * L, px = -Math.sin(a) * R * w, py = Math.cos(a) * R * w;
    g.beginPath(); g.moveTo(bx, by); g.quadraticCurveTo(n.px + Math.cos(a) * L * .6 + px * 2, n.py + Math.sin(a) * L * .6 + py * 2, tx, ty); g.quadraticCurveTo(n.px + Math.cos(a) * L * .6 - px * 2, n.py + Math.sin(a) * L * .6 - py * 2, bx, by);
    g.fillStyle = `rgba(${C[0]},${al * .24})`; g.fill(); g.strokeStyle = `rgba(${C[2]},${al})`; g.lineWidth = 1 * u; g.stroke(); }
  // alone sopra: l'anima «pensa» (ellisse inclinata che oscilla)
  g.save(); g.translate(n.px, n.py - R * 1.85); g.rotate(Math.sin(t * .7) * .08); g.strokeStyle = `rgba(${C[2]},.85)`; g.lineWidth = 1.6 * u; g.shadowColor = `rgb(${C[0]})`; g.shadowBlur = 6 * u; g.beginPath(); g.ellipse(0, 0, R * .75, R * .2, 0, 0, 7); g.stroke(); g.restore();
  g.beginPath(); for (let k = 0; k <= 48; k++) { const a = k / 48 * 6.2832, rr = R * .68 * resp * (1 + .08 * Math.sin(6 * a + t * 1.4) + .04 * Math.sin(3 * a - t * .8)), x = n.px + Math.cos(a) * rr, y = n.py + Math.sin(a) * rr; k ? g.lineTo(x, y) : g.moveTo(x, y); }
  const gr = g.createRadialGradient(n.px, n.py, 0, n.px, n.py, R * .78 * resp); gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(.45, `rgba(${C[2]},.9)`); gr.addColorStop(1, `rgba(${C[0]},.38)`); g.fillStyle = gr; g.fill();
  for (let k = 0; k < 6; k++) { const a = t * (.5 + k * .13) + k * 1.9, rr = R * (1.32 + (k % 3) * .32); g.fillStyle = `rgba(${C[2]},.88)`; g.beginPath(); g.arc(n.px + Math.cos(a) * rr, n.py + Math.sin(a * 1.1) * rr * .85, 1.3 * u + R * .04, 0, 7); g.fill(); }
  g.restore();
}
function sgSagoma(g, D, u, sopra) {   // corpo e fili luminosi della sagoma esterna del cervello (sempre visibile quando FORMA = sì, in 2D e 3D, e scala con Apertura)
  const st = sgSt(), ap = SG.apri || 1, corpoVal = Math.max(.85, st.corpo || 1);
  if (!sopra && !D && SG.corpo) { const c = SG.corpo; g.globalAlpha = Math.min(.95, corpoVal * .85) * SG.fi; g.drawImage(c.cv, c.x * ap, c.y * ap, c.w * ap, c.h * ap); g.globalAlpha = 1; }
  if (!sopra && D) { const c = SG.c3, S = (SG.S || 1) * ap;
    for (const [x, y, z, r, col, a] of [[20, -10, 95, 290, "#7a5cff", "24"], [20, -10, -95, 290, "#7a5cff", "24"], [-190, 185, 0, 125, "#3a7bff", "22"], [130, 150, 0, 165, "#9a5cff", "18"]]) {
      const [rx, ry, rz] = sgRuota(c, x * S - c.tx, y * S - c.ty, z * S - c.tz), d = c.dist + rz; if (d < 60) continue; const s = 900 / d, R = r * S * s * 1.08; g.drawImage(sgSoft(col, a), rx * s - R, ry * s - R, R * 2, R * 2); } }
  if (!SG.forma3) return;
  const fili = (sopra ? (D ? .14 : .24) : Math.max(st.fili || .30, D ? .28 : .24)) * SG.fi;
  const colFili = st.w || (st.gc ? st.gc[0] : "170,205,255");
  const Gm = SG.forma3; g.beginPath();
  if (D) { const c = SG.c3, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch); let PX = 0, PY = 0, PZ = 0;
    const P = (x, y, z) => { x = x * ap - c.tx; y = y * ap - c.ty; z = z * ap - c.tz; const x1 = x * cy + z * sy, z1 = -x * sy + z * cy, zc = y * sp + z1 * cp, d = c.dist + zc; if (d < 40) return false; const s = 900 / d; PX = x1 * s; PY = (y * cp - z1 * sp) * s; PZ = zc; return true; };
    const liste = sopra ? [Gm.sup] : [Gm.sup, Gm.nest];
    for (const arr of liste) for (const sg of [1, -1]) for (let i = 0; i < arr.length; i += 6) { if (!P(arr[i], arr[i + 1], arr[i + 2] * sg)) continue; if (sopra && PZ > 0) continue; const ax = PX, ay = PY; if (!P(arr[i + 3], arr[i + 4], arr[i + 5] * sg)) continue; g.moveTo(ax, ay); g.lineTo(PX, PY); } }
  else {
    for (const arr of (sopra ? [Gm.prof || []] : [Gm.sup, Gm.prof || []])) for (let i = 0; i < arr.length; i += 6) { g.moveTo(arr[i] * ap, arr[i + 1] * ap); g.lineTo(arr[i + 3] * ap, arr[i + 4] * ap); }
  }
  g.lineJoin = "round"; g.strokeStyle = `rgba(${colFili},${fili.toFixed(2)})`; g.lineWidth = (st.largo || 1.05) * (sopra && !D ? 1.15 : 1) * u; g.stroke();
}
function sgArchi(g, focusSet, pathSet, u) {   // un tratto per colore e profondità, non uno per collegamento
  const st = sgSt(), fascio = new Map(), evid = [], hub = t => t === "suite" || t === "router" || t === "cartella" || t === "mese";
  for (const [a, b] of SG.archi) { const p = SG.map.get(a), r = SG.map.get(b); if (p.h || r.h || !p.vis || !r.vis) continue;
    if ((focusSet && (a === SG.sel || b === SG.sel)) || (pathSet && pathSet.has(a) && pathSet.has(b) && Math.abs(SG.path.indexOf(a) - SG.path.indexOf(b)) === 1)) { evid.push([p, r, a, b]); continue; }
    const t = hub(p.t) ? r.t : p.t, vic = SG.d3 && p.pz + r.pz < 0 ? 1 : 0, key = t + "|" + vic; let P = fascio.get(key); if (!P) fascio.set(key, P = new Path2D()); P.moveTo(p.px, p.py); const K = sgCurva(p, r); if (K) P.quadraticCurveTo(K[0], K[1], r.px, r.py); else P.lineTo(r.px, r.py); }
  for (const [key, P] of fascio) { const [t, v] = key.split("|"); g.strokeStyle = `rgba(${st.arcoCol || sgRgb(t)},${(focusSet ? .04 : v === "1" ? st.arco * 2 : st.arco) * SG.fi})`; g.lineWidth = u * (st.largo || 1) * (v === "1" ? 1.2 : .9); g.stroke(P); }
  for (const [p, r, a, b] of evid) { const inPath = pathSet && pathSet.has(a) && pathSet.has(b) && Math.abs(SG.path.indexOf(a) - SG.path.indexOf(b)) === 1;
    g.strokeStyle = inPath ? "rgba(255,255,255,.95)" : `rgba(${sgRgb(hub(p.t) ? r.t : p.t)},.9)`; g.lineWidth = u * (inPath ? 2.6 : 1.6); g.beginPath(); g.moveTo(p.px, p.py); g.lineTo(r.px, r.py); g.stroke(); }
}
// ---- l'ordine in cui Alisa pensa: domanda → ricordi → strumenti → risposta, come impulsi che corrono lungo i collegamenti
function sgVia(id) {   // i collegamenti da percorrere dal centro (Alisa) fino al nodo
  const a = "r:alisa", prec = new Map([[a, null]]), coda = [a];
  while (coda.length) { const c = coda.shift(); if (c === id) break; for (const v of SG.vic.get(c) || []) if (!prec.has(v)) { prec.set(v, c); coda.push(v); } }
  if (!prec.has(id)) return null; const p = []; for (let c = id; c; c = prec.get(c)) p.push(c); return p.reverse();
}
function sgPulsa(id, col, ritardo, indietro, silenzio) {
  if (!SG.caricato || !SG.flusso || !SG.map.has(id)) return; const via = sgVia(id); if (!via || via.length < 2 || SG.imp.length > 60) return;
  SG.imp.push({ ch: indietro ? via.slice().reverse() : via, seg: 0, p: 0, v: .035, col, t0: performance.now() + (ritardo || 0) }); if (!indietro && !silenzio) SG.ult = id; SG.alpha = Math.max(SG.alpha, .1);
}
function sgPt(x, y, z) {   // punto del mondo -> schermo (3D)
  const c = SG.c3, X = x - c.tx, Y = y - c.ty, Z = z - c.tz, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch), x1 = X * cy + Z * sy, z1 = -X * sy + Z * cy, d = c.dist + Y * sp + z1 * cp;
  if (d < 40) return null; const s = 900 / d; return [x1 * s, (Y * cp - z1 * sp) * s, s];
}
function sgRnd(seed) { let sd = seed; return () => { let t = sd += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function sgTerminali(g, D, u, ms) {   // filamenti che escono dalla corteccia e finiscono in un punto luminoso che sfarfalla (come nelle immagini di riferimento)
  const st = sgSt(), S = SG.S || 1, ap = SG.apri || 1; if (!SG.forma3) return;
  if (!SG.tips || SG.tipsS !== S + st.nome) { const sup = SG.forma3.sup, n = sup.length / 6, rnd = sgRnd(99), T = []; let guard = 0;
    while (T.length < 185 && guard++ < 4000) { const i = Math.floor(rnd() * n) * 6, x = sup[i], y = sup[i + 1], zz = sup[i + 2], edge = zz < 42 * S; if (!edge && T.length < 115) continue; const z = zz * (rnd() < .5 ? 1 : -1), l = Math.hypot(x, y, z) || 1;
      T.push({ x, y, z, dx: x / l, dy: y / l, dz: z / l, L: (32 + rnd() * 68) * S, b: (rnd() - .5) * 48 * S, ph: rnd() * 6.28, c: T.length % 7 }); }
    SG.tips = T; SG.tipsS = S + st.nome; }
  const cols = st.tips || ["140,215,255", "190,140,255", "255,170,110"], A = SG.fi, pr = (x, y, z) => D ? sgPt(x * ap, y * ap, z * ap) : [x * ap, y * ap, 1];
  for (const o of SG.tips) { const sw = Math.sin(ms / 1100 + o.ph) * 9 * S, k = o.c % cols.length, e = pr(o.x + o.dx * o.L, o.y + o.dy * o.L, o.z + o.dz * o.L), m = pr(o.x + o.dx * o.L * .5 - o.dy * (o.b + sw), o.y + o.dy * o.L * .5 + o.dx * (o.b + sw), o.z + o.dz * o.L * .5), b = pr(o.x, o.y, o.z);
    if (!e || !m || !b) continue; const tw = .55 + .45 * Math.sin(ms / (380 + k * 110) + o.ph);
    g.globalAlpha = .52 * A; g.strokeStyle = `rgb(${cols[k]})`; g.lineWidth = 1.05 * u; g.beginPath(); g.moveTo(b[0], b[1]); g.quadraticCurveTo(m[0], m[1], e[0], e[1]); g.stroke();
    const sz = (D ? Math.min(1.9, Math.max(.55, e[2])) : 1) * (5.5 + 3.2 * tw) * u; g.globalAlpha = tw * A; g.drawImage(sgSprite(sgHex(cols[k])), e[0] - sz, e[1] - sz, sz * 2, sz * 2); }
  g.globalAlpha = 1;
}
const sgHex = c => "#" + c.split(",").map(v => (+v).toString(16).padStart(2, "0")).join("");
function sgFasci(g, D, u, ms) {   // fasci di fibre colorate che collegano le aree del cervello (come i tratti nelle immagini di riferimento)
  const st = sgSt(), S = SG.S || 1, ap = SG.apri || 1; if (!st.fasci) return;
  if (!SG.fasci || SG.fasciS !== S) { const rnd = sgRnd(5), chiavi = Object.keys(SG_CENTRI).filter(k => k !== "dispositivo" && k !== "sentinella"), pal = ["255,150,70", "255,90,180", "160,100,255", "80,210,255", "120,255,170"], out = [];
    const pos = k => { const c = SG_CENTRI[k]; return [c[0] * 300 * S, -c[1] * 215 * S, c[2] * 185 * S]; };
    for (let i = 0; i < 18; i++) { const a = chiavi[i % chiavi.length], b = chiavi[(i * 3 + 2) % chiavi.length]; if (a === b) continue; const A = pos(a), B = pos(b);
      out.push({ A, B, M: [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 - 70 * S * rnd(), (A[2] + B[2]) / 2 + (rnd() - .5) * 160 * S], col: pal[i % 5] }); }
    SG.fasci = out; SG.fasciS = S; }
  const pr = (x, y, z) => D ? sgPt(x * ap, y * ap, z * ap) : [x * ap, y * ap, 1];
  for (const f of SG.fasci) for (let k = 0; k < 3; k++) { const d = (k - 1) * 9 * S, a = pr(f.A[0], f.A[1] + d, f.A[2] + d), m = pr(f.M[0], f.M[1] + d * 2, f.M[2] - d), b = pr(f.B[0], f.B[1] + d, f.B[2] - d); if (!a || !m || !b) continue;
    g.beginPath(); g.moveTo(a[0], a[1]); g.quadraticCurveTo(m[0], m[1], b[0], b[1]); g.strokeStyle = `rgba(${f.col},${.2 * SG.fi})`; g.lineWidth = 1.25 * u; g.setLineDash([]); g.stroke();
    if (k === 1) { g.setLineDash([6 * u, 30 * u]); g.lineDashOffset = -ms * .04 * u; g.strokeStyle = `rgba(${f.col},${.75 * SG.fi})`; g.lineWidth = 1.85 * u; g.stroke(); g.setLineDash([]); } }
}
function sgFulmine(a, b, col) {   // una scarica tra due nodi
  if (!SG.flusso || SG.fulmini.length > 3 || !SG.map.has(a) || !SG.map.has(b)) return; const j = []; for (let i = 0; i < 9; i++) j.push(Math.random() - .5); SG.fulmini.push({ a, b, col, t: performance.now(), j });
}
function sgFulmini(g, ms, u, D) {
  g.lineCap = "round";
  for (let i = SG.fulmini.length - 1; i >= 0; i--) { const f = SG.fulmini[i], age = (ms - f.t) / 1600; if (age > 1) { SG.fulmini.splice(i, 1); continue; }
    const p = SG.map.get(f.a), r = SG.map.get(f.b); if (!p || !r || p.h || r.h || !p.vis || !r.vis) continue;
    const dx = r.px - p.px, dy = r.py - p.py, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, N = f.j.length, flick = age < .15 || Math.sin(age * 60) > -.3 ? 1 : .35;
    g.beginPath(); g.moveTo(p.px, p.py); for (let k = 1; k <= N; k++) { const t = k / (N + 1), w = Math.sin(t * 3.1416) * L * .09 * (1 - age * .4); g.lineTo(p.px + dx * t + nx * f.j[k - 1] * 2 * w, p.py + dy * t + ny * f.j[k - 1] * 2 * w); } g.lineTo(r.px, r.py);
    g.globalAlpha = (1 - age) * flick; g.strokeStyle = f.col; g.lineWidth = 3.4 * u; g.stroke(); g.strokeStyle = "#fff"; g.lineWidth = 1.1 * u; g.stroke(); }
  g.globalAlpha = 1;
}
function sgRicordo() {   // a riposo Alisa ogni tanto «ripensa» a qualcosa: un ricordo si accende e lo stimolo arriva dal centro
  const c = SG.nodi.filter(n => !n.h && ["ricordo", "carattere", "nota", "documento", "foto", "video", "audio"].includes(n.t)); if (!c.length) return; const n = c[Math.floor(Math.random() * c.length)];
  sgPulsa(n.id, SG_COL[n.t] || "#a9c4ff", 0, false, true); SG.caldo.set(n.id, .75);
}
function sgOnda(id, col) { if (SG.onde.length < 40) SG.onde.push({ id, col, t: performance.now() }); }
function sgCatena(ch, col, ritardo) { if (!SG.flusso || ch.some(i => !SG.map.has(i))) return; SG.imp.push({ ch, seg: 0, p: 0, v: .03, col, t0: performance.now() + (ritardo || 0) }); }
function sgPasso(txt, nuovo) {   // la traccia di cosa sta facendo Alisa: Domanda › Ricordi › Strumento › Risposta
  const b = $("sg-passi"); if (!b) return; if (nuovo) SG.passi = []; if (txt && SG.passi[SG.passi.length - 1] !== txt) SG.passi.push(txt); SG.passi = SG.passi.slice(-6);
  b.innerHTML = SG.passi.map((p, i) => `<span class="${i === SG.passi.length - 1 ? "ora" : ""}">${esc(p)}</span>`).join("<b>›</b>"); b.classList.add("on"); clearTimeout(SG.tPassi); SG.tPassi = setTimeout(() => b.classList.remove("on"), 9000);
}
function sgPensa() {   // è arrivata una domanda: Alisa si accende e lo stimolo va al modello che ragiona
  if (!SG.caricato || !sgAttivo()) return; const t = performance.now(); if (t - (SG.tPensa || 0) < 1500) return; SG.tPensa = t; SG.ult = null; sgPasso("Domanda", true); sgOnda("r:alisa", "#4fd8ff"); sgPasso("Ragiona");
  const ia = (typeof lastTel !== "undefined" && lastTel.ia || []).find(x => x.stato === "elabora"), m = ia && SG.map.has("g:" + ia.nome) ? "g:" + ia.nome : (SG.nodi.find(n => n.t === "scheda") || {}).id;
  SG.caldo.set("r:alisa", 1); if (m) sgPulsa(m, "#4fd8ff", 0);
}
function sgRisposta(claude) {   // la risposta torna indietro dall'ultima cosa usata fino ad Alisa
  if (!SG.caricato || !sgAttivo()) return; SG.caldo.set("r:alisa", 1);
  if (claude && SG.map.has("v:Claude / IA esterna") && !SG.map.get("v:Claude / IA esterna").h) {   // la domanda è uscita su internet verso Claude e la risposta è tornata
    const c = "v:Claude / IA esterna"; sgPasso("Esce su internet › Claude"); SG.caldo.set(c, 1); sgPulsa(c, "#c084fc", 0); sgPulsa(c, "#c084fc", 700, true); sgFulmine("r:alisa", c, "#c084fc"); }
  sgPasso("Risposta"); sgOnda("r:alisa", "#5dffb0");
  if (SG.ult && SG.map.has(SG.ult)) { sgPulsa(SG.ult, "#5dffb0", 200, true); SG.ult = null; }
}
function sgImpulsi(g, ms, u, D) {
  if (!SG.flusso) { SG.imp.length = 0; return; }
  const st = document.body.dataset.state;
  if (SG.archi.length && SG.imp.length < 8 && Math.random() < (st === "thinking" ? .2 : .025)) { const e = SG.archi[Math.floor(Math.random() * SG.archi.length)]; SG.imp.push({ ch: Math.random() < .5 ? e : [e[1], e[0]], seg: 0, p: 0, v: .03, col: "#cfe8ff", amb: 1, t0: 0 }); }
  if (st === "thinking" && Math.random() < .07) { const nb = SG.vic.get("r:alisa") || [], a = nb[Math.floor(Math.random() * nb.length)], vb = SG.vic.get(a) || [], b = vb[Math.floor(Math.random() * vb.length)]; if (a && b) { sgFulmine("r:alisa", a, "#ffc070"); sgFulmine(a, b, "#ffc070"); } }   // mentre pensa, scariche
  if (st !== "thinking" && st !== "speaking" && !document.body.classList.contains("sleep") && Math.random() < .004) sgRicordo();
  for (let i = SG.imp.length - 1; i >= 0; i--) { const o = SG.imp[i]; if (o.t0 > ms) continue;
    o.p += o.v; if (o.p >= 1) { o.p = 0; o.seg++; const f = SG.map.get(o.ch[o.seg]); if (f && !o.amb) { SG.caldo.set(f.id, Math.max(SG.caldo.get(f.id) || 0, .95)); sgOnda(f.id, o.col); sgFulmine(o.ch[o.seg - 1], f.id, o.col); } if (o.seg >= o.ch.length - 1) { SG.imp.splice(i, 1); continue; } }
    const p = SG.map.get(o.ch[o.seg]), r = SG.map.get(o.ch[o.seg + 1]); if (!p || !r) { SG.imp.splice(i, 1); continue; }
    if (!o.amb) SG.testa = { x: p.x + (r.x - p.x) * o.p, y: p.y + (r.y - p.y) * o.p, z: p.z + (r.z - p.z) * o.p, t: ms };
    if (p.h || r.h || !p.vis || !r.vis) continue;
    const sz = (o.amb ? 7 : 12) * u;
    const K = sgCurva(p, r); for (let j = 0; j < (o.amb ? 2 : 4); j++) { const q = Math.max(0, o.p - j * .07), w = 1 - q, X = K ? w * w * p.px + 2 * w * q * K[0] + q * q * r.px : p.px + (r.px - p.px) * q, Y = K ? w * w * p.py + 2 * w * q * K[1] + q * q * r.py : p.py + (r.py - p.py) * q;
      g.globalAlpha = (o.amb ? .55 : 1) * (1 - j * .24); g.drawImage(sgSprite(o.col), X - sz, Y - sz, sz * 2, sz * 2); } }
  g.globalAlpha = 1;
}
function sgSfondo(g, W, H) {   // sfondo scuro con nebulosa e, in alcuni stili, una rete lontana che si muove piano
  const st = sgSt(), bas = document.body.classList.contains("stile-basico");
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = bas ? "#070b12" : "#03070e"; g.fillRect(0, 0, W, H);
  const R = Math.max(W, H) * .62, bg = g.createRadialGradient(W / 2, H / 2, 0, W / 2, H / 2, R);
  bg.addColorStop(0, `rgba(${st.bg[0]},${bas ? .20 : .26})`); bg.addColorStop(.48, `rgba(${st.bg[1]},${bas ? .10 : .14})`); bg.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = bg; g.fillRect(0, 0, W, H);
  if (st.nebbia) for (let i = 0; i < 9; i++) { const a = i * 2.4, x = W / 2 + Math.cos(a) * W * .3 * (.4 + i % 3 * .3), y = H / 2 + Math.sin(a * 1.3) * H * .3, r = Math.max(W, H) * (.18 + .05 * (i % 4)), cl = ["150,80,255", "90,100,255", "255,110,200"][i % 3], gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, `rgba(${cl},.14)`); gr.addColorStop(1, `rgba(${cl},0)`); g.fillStyle = gr; g.fillRect(0, 0, W, H); }
  if (st.rete) { const t = performance.now() / 6000, pts = [], M = Math.min(W, H) * .3; g.beginPath();
    for (let i = 0; i < 36; i++) pts.push([Math.abs((Math.sin(i * 12.9898) * 43758.5453) % 1) * W + Math.sin(t + i) * 14, Math.abs((Math.sin(i * 78.233) * 12543.131) % 1) * H + Math.cos(t * .8 + i * 1.3) * 14]);
    for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) if (Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]) < M) { g.moveTo(pts[i][0], pts[i][1]); g.lineTo(pts[j][0], pts[j][1]); }
    g.strokeStyle = `rgba(${st.rete},.07)`; g.lineWidth = 1; g.stroke(); g.fillStyle = `rgba(${st.rete},.28)`; for (const p of pts) g.fillRect(p[0] - 1, p[1] - 1, 2.4, 2.4); }
}
function sgDisegnaForma(g, t, x, y, r, u, col) {
  g.beginPath();
  if (t === "carattere") {   // ✦ Stella a 4 punte (Corteccia prefrontale: carattere e regole)
    for (let k = 0; k < 8; k++) { const a = k * .7854, rr = k & 1 ? r * .42 : r * 1.45; k ? g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr) : g.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
    g.closePath(); g.fill();
  } else if (t === "ricordo") {   // ⬡ Esagono cristallino (Ippocampo: ricordi)
    for (let k = 0; k < 6; k++) { const a = k * 1.0472; k ? g.lineTo(x + Math.cos(a) * r * 1.18, y + Math.sin(a) * r * 1.18) : g.moveTo(x + Math.cos(a) * r * 1.18, y + Math.sin(a) * r * 1.18); }
    g.closePath(); g.fill();
  } else if (t === "persona") {   // ◎ Doppio anello con cuore (Sistema limbico: persone)
    g.arc(x, y, r * .62, 0, 7); g.fill(); g.beginPath(); g.arc(x, y, r * 1.32, 0, 7); g.lineWidth = Math.max(1 * u, r * .28); g.strokeStyle = col; g.stroke();
  } else if (t === "foto" || t === "mese") {   // ▣ Cornice fotografica (Corteccia visiva occipitale: foto)
    g.rect(x - r * 1.12, y - r * .9, r * 2.24, r * 1.8); g.lineWidth = Math.max(1.1 * u, r * .3); g.strokeStyle = col; g.stroke(); g.beginPath(); g.arc(x, y, r * .46, 0, 7); g.fill();
  } else if (t === "video") {   // ▶ Triangolo Play (Area temporo-occipitale: video)
    g.moveTo(x - r * .82, y - r * 1.08); g.lineTo(x + r * 1.28, y); g.lineTo(x - r * .82, y + r * 1.08); g.closePath(); g.fill();
  } else if (t === "audio") {   // ◉ Onda sonora concentrica (Corteccia uditiva temporale: audio)
    g.arc(x, y, r * .55, 0, 7); g.fill(); g.beginPath(); g.arc(x, y, r * 1.32, -.95, .95); g.moveTo(x - Math.cos(.95) * r * 1.32, y + Math.sin(.95) * r * 1.32); g.arc(x, y, r * 1.32, 2.19, 4.09); g.lineWidth = Math.max(1.1 * u, r * .28); g.strokeStyle = col; g.stroke();
  } else if (t === "documento" || t === "cartella") {   // ▯ Pagina / libro (Area di Wernicke: documenti)
    g.rect(x - r * .82, y - r * 1.12, r * 1.64, r * 2.24); g.fill();
  } else if (t === "nota" || t === "consultazione") {   // ◆ Rombo (Lobo parietale: note e ricerche)
    g.moveTo(x, y - r * 1.32); g.lineTo(x + r * 1.12, y); g.lineTo(x, y + r * 1.32); g.lineTo(x - r * 1.12, y); g.closePath(); g.fill();
  } else if (t === "competenza" || t === "promemoria" || t === "strumento") {   // ✶ Stella tecnica a 6 punte (Cervelletto / Corteccia motoria)
    for (let k = 0; k < 12; k++) { const a = k * .5236, rr = k & 1 ? r * .62 : r * 1.28; k ? g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr) : g.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
    g.closePath(); g.fill();
  } else if (t === "db" || t === "tabella") {   // ⬭ Cilindro / capsula DB
    g.ellipse(x, y, r * 1.25, r * .82, 0, 0, 7); g.fill();
  } else if (t === "suite") {   // ◉ Hub corticale con orbita
    g.arc(x, y, r * .68, 0, 7); g.fill(); g.beginPath(); g.arc(x, y, r * 1.35, 0, 7); g.lineWidth = Math.max(1.1 * u, r * .24); g.strokeStyle = col; g.stroke();
  } else {
    g.arc(x, y, r, 0, 7); g.fill();
  }
}
function sgScena(g, ms, u, D) {   // u = lunghezza di un pixel dello schermo nel disegno; D = vista 3D
  const focusSet = SG.focus && SG.sel ? new Set([SG.sel, ...(SG.vic.get(SG.sel) || [])]) : null, pathSet = SG.path ? new Set(SG.path) : null;
  const q = SG.cerca.trim().toLowerCase(), trovati = q ? new Set(SG.nodi.filter(n => (n.nl || (n.nl = n.n.toLowerCase())).includes(q)).map(n => n.id)) : null;
  g.globalCompositeOperation = "lighter";
  const st = sgSt(); SG.fi = Math.min(1, (ms - (SG.nasce || 0)) / 2400); SG.fi = SG.fi * SG.fi * (3 - 2 * SG.fi);   // la sinapsi «nasce» con una dissolvenza
  if (SG.forma && SG.forma3) { sgSagoma(g, D, u, false); sgFasci(g, D, u, ms); sgTerminali(g, D, u, ms); }
  sgArchi(g, focusSet, pathSet, u); sgImpulsi(g, ms, u, D); sgFulmini(g, ms, u, D);
  const prof = D ? (n => Math.max(.16, Math.min(1, 1 - (n.pz + 350) / 1500))) : () => 1;
  const ordine = SG.nodi.filter(n => n.vis && !n.h); if (D) ordine.sort((a, b) => b.pz - a.pz);
  const dens = ordine.length > 80 ? Math.max(.20, Math.sqrt(75 / ordine.length)) : .85;   // con tanti nodi attenua il bagliore additivo dei singoli punti così il centro non diventa mai bianco e le forme/colori restano nitidi
  const rDens = ordine.length > 120 ? Math.max(.58, Math.pow(120 / ordine.length, .20)) : .92;
  const ia = typeof lastTel !== "undefined" && (lastTel.ia || []).find(x => x.stato === "elabora"), pens = document.body.dataset.state === "thinking";
  for (const n of ordine) {
    if (n.t === "router") { sgAlisa(g, n, ms, u, D, prof(n) * (n.nf == null ? 1 : n.nf)); continue; }
    const spento = (focusSet && !focusSet.has(n.id)) || (trovati && !trovati.has(n.id)), caldo = SG.caldo.get(n.id) || 0, pr = prof(n) * (n.nf == null ? 1 : n.nf), rr = D ? Math.min(34, Math.max(1.2, n.r * n.ps)) : n.r;
    if (caldo > 0) SG.caldo.set(n.id, caldo - .012);
    const luce = Math.max(caldo, pens && ia && n.id === "g:" + ia.nome ? .8 : 0), respiro = n.t === "consultazione" ? .22 + .18 * Math.sin(ms / 420 + n.x) : 0;
    const al = (spento ? .1 : 1) * pr * (n.c === 0 ? .55 : 1) * SG.fi, glow = rr * (2.3 * rDens + luce * 4.5 + respiro * 2.0 + (n.t === "router" || n.t === "suite" ? 1.6 : 0)) * st.glow;
    const colN = st.calore && (n.t === "router" || n.t === "suite") ? "#ffa447" : SG_COL[n.t] || "#78c8ff";
    g.globalAlpha = Math.min(1, al * (.30 * (n.t === "suite" ? Math.max(.48, dens) : dens) + luce * .48 + respiro)); g.drawImage(sgSprite(colN), n.px - glow, n.py - glow, glow * 2, glow * 2);
    g.globalAlpha = Math.min(1, al); g.fillStyle = "#fff"; sgDisegnaForma(g, n.t, n.px, n.py, Math.max(1.1 * u, rr * .5), u, colN); }
  if (SG.forma && SG.forma3) sgSagoma(g, D, u, true);   // velo corticale esterno sopra i nodi: garantisce che il profilo anatomico e le circonvoluzioni siano sempre visibili
  g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
  for (let i = SG.onde.length - 1; i >= 0; i--) { const w = SG.onde[i], n = SG.map.get(w.id), a = (ms - w.t) / 1000; if (a > 1 || !n) { SG.onde.splice(i, 1); continue; } if (n.h || !n.vis) continue;
    g.globalAlpha = (1 - a) * .85; g.strokeStyle = w.col; g.lineWidth = 2 * u; g.beginPath(); g.arc(n.px, n.py, (10 + a * 60) * u * (D ? Math.min(1.6, Math.max(.4, n.ps)) : 1), 0, 7); g.stroke(); }
  g.globalAlpha = 1;
  for (const n of ordine) if (n.id === SG.sel || n.id === SG.sel2 || (pathSet && pathSet.has(n.id))) { const rr = (D ? Math.max(3, n.r * n.ps) : n.r) + 5 * u; g.strokeStyle = "#fff"; g.lineWidth = 1.6 * u; g.setLineDash([6 * u, 5 * u]); g.lineDashOffset = -ms * .02 * u; g.beginPath(); g.arc(n.px, n.py, rr, 0, 7); g.stroke(); g.setLineDash([]); }
  g.textAlign = "center";
  const occ = [];
  const puoEt = (x, y, w, h, forza) => {
    const b0 = [x - w / 2, y - h, x + w / 2, y + 2 * u];
    if (!forza) for (const o of occ) if (!(b0[2] < o[0] || b0[0] > o[2] || b0[3] < o[1] || b0[1] > o[3])) return false;
    occ.push(b0); return true;
  };
  // Filigrana anatomica dei lobi del cervello umano (sullo sfondo delle etichette: non blocca gli hub)
  if (SG.forma && SG.etichette && !focusSet && SG.vista !== "memoria") {
    const S = (SG.S || 1) * SG.apri;
    for (const [id, lobo, desc, col] of SG_LOBI) {
      if (SG.solo.size && !SG.solo.has(id) && ![...SG.solo].some(s => s.endsWith(":" + id))) continue;
      const c = SG_CENTRI[id]; if (!c) continue;
      const wx = c[0] * 315 * S, wy = -c[1] * 225 * S, wz = c[2] * 140 * S, p = D ? sgPt(wx, wy, wz) : [wx, wy, 1];
      if (!p) continue; const sc = D ? Math.max(.65, Math.min(1.18, p[2])) : 1;
      g.globalAlpha = .34 * SG.fi; g.font = `700 ${Math.round(9 * u * sc)}px monospace`; g.fillStyle = col; g.fillText(lobo, p[0], p[1] - 10 * u * sc);
      g.globalAlpha = .25 * SG.fi; g.font = `600 ${Math.round(8 * u * sc)}px sans-serif`; g.fillStyle = "#e2f1ff"; g.fillText(desc, p[0], p[1] + 1 * u * sc);
    }
    g.globalAlpha = 1;
  }
  const etNodi = ordine.filter(n => {
    if (focusSet && !focusSet.has(n.id)) return false;
    const pr = prof(n);
    return n.id === SG.hover || n.id === SG.sel || (SG.etichette && (!D || pr > .45) && (n.t === "router" || n.t === "suite" || (D ? ((n.g >= 9 && n.ps > .82) || n.ps > 1.7) : ((n.g >= 9 && u < 1.8) || u < .62))));
  }).sort((a, b) => ((b.id === SG.hover || b.id === SG.sel) - (a.id === SG.hover || a.id === SG.sel)) || ((b.t === "router") - (a.t === "router")) || ((b.t === "suite") - (a.t === "suite")) || ((b.g || 0) - (a.g || 0)));
  for (const n of etNodi) {
    const pr = prof(n), forza = n.id === SG.hover || n.id === SG.sel || n.t === "router";
    const fs = D ? Math.max(9.5, Math.min(13.5, 10.5 * n.ps)) : 10.5 * u;
    const lx = n.px, ly = n.py - (D ? n.r * n.ps + 5 : n.r + 4 * u);
    const tw = (n.n.length * 5.6 + 8) * (D ? Math.max(.82, Math.min(1.15, n.ps)) : u), th = 13 * (D ? 1 : u);
    if (!puoEt(lx, ly, tw, th, forza)) continue;
    g.font = `600 ${fs.toFixed(1)}px sans-serif`;
    g.fillStyle = `rgba(5,9,18,${(.62 + .25 * pr) * SG.fi})`;
    g.fillRect(lx - tw / 2, ly - th * .8, tw, th * .94);
    g.fillStyle = n.t === "router" ? "#ffde8c" : `rgba(235,245,255,${(.72 + .28 * pr) * SG.fi})`;
    g.fillText(n.n, lx, ly);
  }
}
function sgProietta() {
  const c = SG.c3;
  for (const n of SG.nodi) { const [x, y, z] = sgRuota(c, n.x - c.tx, n.y - c.ty, n.z - c.tz), d = c.dist + z; n.vis = d > 14; const s = n.vis ? 900 / d : 0; n.px = x * s; n.py = y * s; n.ps = s; n.pz = z; n.nf = Math.min(1, (d - 14) / 90); }
}
function sgPush() { const c = SG.c3; SG.storia.push({ tx: c.tx, ty: c.ty, tz: c.tz, dist: c.dist, yaw: c.yaw, pitch: c.pitch }); if (SG.storia.length > 30) SG.storia.shift(); }
function sgIndietro() { const s = SG.storia.pop(); if (s) { SG.vola = s; SG.dentro = s.dist < 150; $("sg-in").textContent = SG.dentro ? "⌖ ESCI" : "⌖ DENTRO"; } }
function sgDentro() {   // entra nel cervello: la camera va al centro e si guarda Alisa pensare dall'interno
  const c = SG.c3; if (!SG.d3) $("sg-3d").click();
  if (SG.dentro) { SG.dentro = false; $("sg-in").textContent = "⌖ DENTRO"; SG.storia.length ? sgIndietro() : sgAdatta(); SG.dentro = false; return; }
  sgPush(); SG.dentro = true; $("sg-in").textContent = "⌖ ESCI"; const v = SG.nodi.filter(n => !n.h), m = k => v.length ? v.reduce((s, n) => s + n[k], 0) / v.length : 0;
  SG.vola = { tx: m("x"), ty: m("y"), tz: m("z"), dist: 70 }; c.auto = true;
}
function sgDisegna3(g, W, H, dpr, ms) {
  const c = SG.c3;
  if (SG.vola) { for (const k in SG.vola) c[k] += (SG.vola[k] - c[k]) * .045; if (Math.abs(SG.vola.dist - c.dist) < 3 && Math.abs(SG.vola.tx - c.tx) < 2) SG.vola = null; }
  else if (SG.segui && SG.testa && ms - SG.testa.t < 500 && !SG.giu3) { const t = SG.testa; c.tx += (t.x - c.tx) * .012; c.ty += (t.y - c.ty) * .012; c.tz += (t.z - c.tz) * .012; c.dist += (Math.min(c.dist, 340) - c.dist) * .004; c.yaw += .0005; }
  else if (c.auto && !SG.giu3 && ms - (c.pausa || 0) > 3500) c.yaw += SG.dentro ? .0003 : .0005;   // lenta (circa 2°/s): niente effetto vortice
  sgProietta();
  sgSfondo(g, W, H); g.setTransform(dpr, 0, 0, dpr, W / 2, H / 2);
  const w2 = SG.w / 2, h2 = SG.h / 2, M = Math.min(SG.w, SG.h);
  g.globalCompositeOperation = "lighter";
  for (const s of SG_STELLE) { const [x, y, z] = sgRuota(c, s.x, s.y, s.z); const f = .55 + .45 * (z > 0 ? 0 : 1); g.fillStyle = `rgba(200,225,255,${.35 * s.b * f})`; g.fillRect(x * M * .9, y * M * .9, 1.4, 1.4); }
  sgScena(g, ms, 1, true);
  g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
  // bussola degli assi in basso a sinistra: aiuta a capire come è ruotata la rete
  const gx = -w2 + 52, gy = h2 - 70; g.lineWidth = 1.6; g.font = "10px monospace"; g.textAlign = "left";
  for (const [v, cl, nm] of [[[1, 0, 0], "#ff6b6b", "X"], [[0, -1, 0], "#6bff9c", "Y"], [[0, 0, 1], "#6bb8ff", "Z"]]) { const [x, y] = sgRuota(c, v[0], v[1], v[2]); g.strokeStyle = cl; g.beginPath(); g.moveTo(gx, gy); g.lineTo(gx + x * 30, gy + y * 30); g.stroke(); g.fillStyle = cl; g.fillText(nm, gx + x * 38, gy + y * 38 + 3); }
  g.fillStyle = "rgba(180,210,230,.55)"; g.fillText(SG.w < 700 ? "3D · trascina: orbita · pizzica/rotella: zoom · tocca: vola" : `3D · trascina: orbita · rotella: zoom · clic su un nodo: ci vola · ↩ indietro · tasto destro/Maiusc: sposta · spazio: ${c.auto ? "ferma" : "ruota"}`, -w2 + 14, h2 - 12);
}
function sgDisegna(ms) {
  requestAnimationFrame(sgDisegna);
  if (!sgAttivo()) return; const cv = $("grafo"), g = cv.getContext("2d"), dpr = devicePixelRatio;
  const W = cv.clientWidth * dpr, H = cv.clientHeight * dpr; if (!W || !H) return;
  const ridim = Math.abs(SG.w - cv.clientWidth) > 24 || Math.abs(SG.h - cv.clientHeight) > 24;
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  SG.w = cv.clientWidth; SG.h = cv.clientHeight;
  if (ridim && SG.caricato && !SG.giu3 && !SG.drag) sgAdatta();
  sgTick(); if (!document.body.classList.contains("leggera")) sgTick();
  ms = ms || performance.now();
  if (SG.d3) return sgDisegna3(g, W, H, dpr, ms);
  const { x: cx, y: cy, k } = SG.cam;
  for (const n of SG.nodi) { n.px = n.x; n.py = n.y; n.ps = 1; n.pz = 0; n.vis = true; n.nf = 1; }
  sgSfondo(g, W, H); g.setTransform(dpr * k, 0, 0, dpr * k, W / 2 + cx * dpr, H / 2 + cy * dpr);
  sgScena(g, ms, 1 / k, false);
}
function sgNodoSotto(px, py) {
  let best = null, bd = 1e9;
  if (SG.d3) { const x = px - SG.w / 2, y = py - SG.h / 2;
    for (const n of SG.nodi) { if (!n.vis || n.h) continue; const d = Math.hypot(n.px - x, n.py - y), r = Math.max(n.r * n.ps + 3, 8); if (d < r && d - n.pz * .002 < bd) { best = n; bd = d - n.pz * .002; } } return best; }
  const { x: cx, y: cy, k } = SG.cam, x = (px - SG.w / 2 - cx) / k, y = (py - SG.h / 2 - cy) / k;
  for (const n of SG.nodi) { if (n.h) continue; const d = Math.hypot(n.px - x, n.py - y); if (d < Math.max(n.r * n.ps + 3 / k, 7 / k) && d < bd) { best = n; bd = d; } } return best;
}
(function sgEventi() {
  const cv = $("grafo"), tip = $("sg-tip"); let giu = null;
  const c3 = () => SG.c3, pausa = () => { SG.c3.pausa = performance.now(); };
  cv.addEventListener("contextmenu", e => e.preventDefault());
  cv.addEventListener("wheel", e => { e.preventDefault();
    if (SG.d3) { const c = c3(); c.dist = Math.max(40, Math.min(4500, c.dist * (e.deltaY > 0 ? 1.1 : 1 / 1.1))); SG.vola = null; pausa(); return; }
    const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, f = e.deltaY < 0 ? 1.12 : 1 / 1.12, k0 = SG.cam.k, k1 = Math.max(.1, Math.min(6, k0 * f));
    const wx = (px - SG.w / 2 - SG.cam.x) / k0, wy = (py - SG.h / 2 - SG.cam.y) / k0; SG.cam.k = k1; SG.cam.x = px - SG.w / 2 - wx * k1; SG.cam.y = py - SG.h / 2 - wy * k1; }, { passive: false });
  cv.addEventListener("pointerdown", e => { const r = cv.getBoundingClientRect(), n = sgNodoSotto(e.clientX - r.left, e.clientY - r.top); cv.setPointerCapture(e.pointerId);
    const c = SG.c3; giu = { x: e.clientX, y: e.clientY, cx: SG.cam.x, cy: SG.cam.y, nodo: n, mosso: false, shift: e.shiftKey, pan: e.button === 2 || e.button === 1 || e.shiftKey && SG.d3 && !n, yaw: c.yaw, pitch: c.pitch, tx: c.tx, ty: c.ty, tz: c.tz };
    if (n && !SG.d3) SG.drag = { nodo: n }; SG.giu3 = true; SG.vola = null; });
  cv.addEventListener("pointermove", e => { const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
    if (giu) { const dx = e.clientX - giu.x, dy = e.clientY - giu.y; if (Math.abs(dx) + Math.abs(dy) > 3) giu.mosso = true;
      if (SG.d3 && giu.mosso) { const c = SG.c3; pausa();
        if (giu.pan) { const f = c.dist / 900, a = -dx * f, b = -dy * f, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch), y1 = b * cp, z1 = -b * sp;   // dal piano dello schermo al mondo
          c.tx = giu.tx + (a * cy - z1 * sy); c.ty = giu.ty + y1; c.tz = giu.tz + (a * sy + z1 * cy); }
        else { c.yaw = giu.yaw + dx * .006; c.pitch = Math.max(-1.45, Math.min(1.45, giu.pitch + dy * .005)); } }
      else if (giu.nodo && giu.mosso && !SG.d3) { giu.nodo.x = (px - SG.w / 2 - SG.cam.x) / SG.cam.k; giu.nodo.y = (py - SG.h / 2 - SG.cam.y) / SG.cam.k; giu.nodo.vx = giu.nodo.vy = 0; SG.alpha = Math.max(SG.alpha, .25); }
      else if (!giu.nodo && !SG.d3) { SG.cam.x = giu.cx + dx; SG.cam.y = giu.cy + dy; } return; }
    const n = sgNodoSotto(px, py); SG.hover = n ? n.id : null; cv.style.cursor = n ? "pointer" : (SG.d3 ? "move" : "grab");
    if (n) { tip.style.display = "block"; tip.style.left = px + 14 + "px"; tip.style.top = py + 10 + "px"; tip.textContent = `${n.n} · ${SG_NOMI[n.t]}`; } else tip.style.display = "none"; });
  cv.addEventListener("pointerup", e => { SG.drag = null; SG.giu3 = false; if (giu && !giu.mosso && e.button === 0) { if (giu.nodo) sgSeleziona(giu.nodo.id, giu.shift, SG.d3 && !giu.shift); else { SG.sel = SG.sel2 = SG.path = null; $("sg-insp").textContent = "Clicca un nodo per metterlo a fuoco: si illuminano solo lui e le sue connessioni, e leggi qui la sua nota. Maiusc+clic su un secondo nodo per tracciare il percorso."; } } giu = null; });
  cv.addEventListener("dblclick", e => { if (!SG.d3) return; const r = cv.getBoundingClientRect(), n = sgNodoSotto(e.clientX - r.left, e.clientY - r.top); if (n) SG.vola = { tx: n.x, ty: n.y, tz: n.z, dist: Math.min(SG.c3.dist, 420) }; });
  addEventListener("keydown", e => { if (!sgAttivo() || !SG.d3 || /INPUT|TEXTAREA/.test((e.target || {}).tagName || "")) return; const c = SG.c3; let ok = true;
    if (e.key === "ArrowLeft") c.yaw -= .12; else if (e.key === "ArrowRight") c.yaw += .12; else if (e.key === "ArrowUp") c.pitch = Math.min(1.45, c.pitch + .1); else if (e.key === "ArrowDown") c.pitch = Math.max(-1.45, c.pitch - .1);
    else if (e.key === "+" || e.key === "=") c.dist = Math.max(40, c.dist / 1.15); else if (e.key === "-") c.dist = Math.min(4500, c.dist * 1.15);
    else if (e.key === " ") c.auto = !c.auto; else if (e.key.toLowerCase() === "f") sgAdatta(); else ok = false;
    if (ok) { e.preventDefault(); pausa(); } });
  // la ricerca mostra l'elenco dei risultati: si sceglie quello giusto (documenti per primi)
  const sgRis = () => { const q = SG.cerca.trim().toLowerCase(), box = $("sg-res");
    if (!q) { box.innerHTML = ""; return; }
    const tutti = SG.nodi.filter(x => x.n.toLowerCase().includes(q)).sort((a, b) => (b.t === "documento") - (a.t === "documento")), tr = tutti.slice(0, 10);
    box.innerHTML = tr.map(x => `<div class="sg-r" data-id="${esc(x.id)}"><i style="background:${SG_COL[x.t]}"></i><span>${esc(x.n)}</span><em>${SG_NOMI[x.t] || x.t}</em></div>`).join("") +
      (tutti.length > tr.length ? `<div class="sg-r-più">+ altri ${tutti.length - tr.length}: affina la ricerca</div>` : "") || '<div class="sg-r-più">Nessun risultato</div>';
    box.querySelectorAll(".sg-r").forEach(e => e.onclick = () => sgSeleziona(e.dataset.id, false, true)); };
  $("sg-q").oninput = e => { SG.cerca = e.target.value; sgRis(); };
  $("sg-q").onkeydown = e => { if (e.key === "Enter") { const r = $("sg-res").querySelector(".sg-r"); if (r) sgSeleziona(r.dataset.id, false, true); } };
  $("sg-rep").oninput = e => { SG.rep = +e.target.value; SG.alpha = .6; }; $("sg-len").oninput = e => { SG.len = +e.target.value; SG.alpha = .6; };
  $("sg-3d").onclick = () => { SG.d3 = !SG.d3; $("sg-3d").textContent = SG.d3 ? "▭ 2D" : "◈ 3D"; document.body.classList.toggle("sg3d", SG.d3);
    if (SG.d3) { SG.cam2 = { ...SG.cam }; SG.cam = { x: 0, y: 0, k: 1 }; for (const n of SG.nodi) { n.z = SG.forma && n.az !== undefined ? n.az : ((sgHash(n.id) % 1000) / 1000 - .5) * 420; n.vz = 0; } SG.alpha = 1; sgAdatta(); if (SG.vola) { Object.assign(SG.c3, SG.vola); SG.vola = null; } setTimeout(sgAdatta, 600); }
    else { SG.cam = SG.cam2 || SG.cam; SG.alpha = Math.max(SG.alpha, .2); sgAdatta(); } };
  $("sg-t-holo").onclick = () => { const on = document.body.classList.toggle("holo"); $("sg-t-holo").classList.toggle("on", on); $("sg-t-holo").lastElementChild.textContent = on ? "sì" : "no"; };
  $("sg-fit").onclick = sgAdatta; $("sg-stile").onclick = () => { const k = Object.keys(SG_STILI); sgStile(k[(k.indexOf(SG.stile) + 1) % k.length]); SG.alpha = Math.max(SG.alpha, .1); }; sgStile(SG.stile); $("sg-apri").oninput = e => { SG.apri = e.target.value / 100; if ($("sg-apri-v")) $("sg-apri-v").textContent = e.target.value + "%"; for (const n of SG.nodi) if (n.bx !== undefined) { n.ax = n.bx * SG.apri; n.ay = n.by * SG.apri; n.az = n.bz * SG.apri; } SG.alpha = .6; }; $("sg-in").onclick = sgDentro; $("sg-ind").onclick = sgIndietro;
  $("sg-seg").onclick = () => { SG.segui = !SG.segui; $("sg-seg").classList.toggle("on", SG.segui); };
  $("sg-t-forma").onclick = () => { SG.forma = !SG.forma; $("sg-t-forma").classList.toggle("on", SG.forma); $("sg-t-forma").lastElementChild.textContent = SG.forma ? "sì" : "no"; sgLs("sg_forma", SG.forma ? "1" : "0");
    if (SG.forma && SG.nodi.length) { sgForma(null); } else SG.forma3 = null; SG.alpha = 1; sgAdatta(); };
  $("sg-t-forma").classList.toggle("on", SG.forma); $("sg-t-forma").lastElementChild.textContent = SG.forma ? "sì" : "no";
  if (innerWidth <= 1560 || innerHeight <= 880) $("sg-leg").removeAttribute("open"); $("sg-agg").onclick = () => sgCarica(true);
  $("sg-v-cerv").onclick = () => sgVista("cervello"); $("sg-leg-v").textContent = SG_VISTE.cervello.leg; $("sg-v-sec").onclick = () => sgVista("second"); $("sg-v-ric").onclick = () => sgVista("ricordi"); $("sg-v-mem").onclick = () => sgVista("memoria"); $("sg-v-dat").onclick = () => sgVista("dati"); $("sg-nomi").onclick = () => { SG.nomi = !SG.nomi; $("sg-nomi").textContent = "👁 Mostra i nomi: " + (SG.nomi ? "sì" : "no"); sgCarica(true); }; if ($("sg-nuovo")) $("sg-nuovo").onclick = sgNuovo;
  for (const [id, chiave] of [["sg-t-focus", "focus"], ["sg-t-flusso", "flusso"], ["sg-t-et", "etichette"]]) $(id).onclick = () => { SG[chiave] = !SG[chiave]; $(id).classList.toggle("on", SG[chiave]); $(id).lastElementChild.textContent = SG[chiave] ? "sì" : "no"; };
  for (const [id, av] of [["sg-m-anello", "anello"], ["sg-m-cubo", "cubo"], ["sg-m-rete", "sinapsi"], ["sg-m-orbe", "orbe"], ["sg-m-volto", "alisa"]]) if ($(id)) $(id).onclick = () => usaAvatar(av, false, true);
  if ($("sg-m-altri")) $("sg-m-altri").onclick = () => { $("ava-win").classList.add("open"); disegnaAvatar(); };
})();
function sgAvatar() {   // il cerchio di Alisa sta nel riquadro a destra (ritagliato entro i bordi del pannello se si scorre)
  if (!document.body.classList.contains("layout-sinapsi")) {
    document.body.classList.remove("sg-no-slot");
    document.documentElement.style.removeProperty("--sg-clip");
    document.documentElement.style.removeProperty("--sg-x");
    document.documentElement.style.removeProperty("--sg-y");
    return;
  }
  const sl = $("sg-slot"), rg = $("sg-right");
  const cz = (sl && sl.currentCSSZoom) || ((typeof T !== "undefined" && T.ui ? T.ui : 100) / 100) || 1;
  const s = sl ? sl.getBoundingClientRect() : { width: 0 }, rr = rg ? rg.getBoundingClientRect() : s;
  const ct = s.width ? Math.max(0, Math.round((rr.top + 2 - s.top) / cz)) : 0;
  const cb = s.width ? Math.max(0, Math.round((s.bottom - (rr.bottom - 2)) / cz)) : 0;
  const cl = s.width ? Math.max(0, Math.round((rr.left + 2 - s.left) / cz)) : 0;
  const cr = s.width ? Math.max(0, Math.round((s.right - (rr.right - 2)) / cz)) : 0;
  const fuori = !s.width || !rr.width || ct + cb >= 156 || cl + cr >= 156;
  const cambiato = document.body.classList.contains("sg-no-slot") !== fuori;
  document.body.classList.toggle("sg-no-slot", fuori);
  const a = document.body.dataset.avatar || store.get("avatar") || "alisa";
  const noti = [["sg-m-anello", "anello"], ["sg-m-cubo", "cubo"], ["sg-m-rete", "sinapsi"], ["sg-m-orbe", "orbe"], ["sg-m-volto", "alisa"]];
  for (const [id, av] of noti) if ($(id)) $(id).classList.toggle("on", a === av);
  if ($("sg-m-altri")) $("sg-m-altri").classList.toggle("on", !noti.some(([, av]) => av === a));
  const off = document.body.dataset.state === "offline", mod = (lastTel.ia || []).find(n => n.stato === "pronta" || n.stato === "elabora")?.modello || "";
  const stHtml = `<span class="sg-chip" style="color:var(${off ? "--bad" : "--ok"})">● ${off ? "OFFLINE" : "ONLINE"}</span>` + (mod ? ` <span class="sg-chip" style="color:var(--c)" title="${esc(mod)}">${esc(mod)}</span>` : "");
  if ($("sg-stato") && $("sg-stato").innerHTML !== stHtml) $("sg-stato").innerHTML = stHtml;
  if (fuori) return;
  document.documentElement.style.setProperty("--sg-x", Math.round(s.left / cz) + "px");
  document.documentElement.style.setProperty("--sg-y", Math.round(s.top / cz) + "px");
  document.documentElement.style.setProperty("--sg-clip", (ct || cb || cl || cr) ? `inset(${ct}px ${cr}px ${cb}px ${cl}px)` : "none");
  if (cambiato && document.body.classList.contains("l2d-on")) requestAnimationFrame(placeAvatar);
}
window.sgAvatar = sgAvatar;
$("sg-right")?.addEventListener("scroll", sgAvatar, { passive: true });
setInterval(sgAvatar, 1200); addEventListener("resize", sgAvatar);
function sgBolla(testo, fonte) {   // l'ultima risposta di Alisa, in un fumetto sotto la rete
  const b = $("sg-bolla"); if (!b) return; if (testo != null) b.innerHTML = esc(testo) + `<small id="sg-fonte2"></small>`; if (fonte != null && $("sg-fonte2")) $("sg-fonte2").textContent = fonte;
}
function sgUso(nome) {   // Alisa sta usando uno strumento: il suo nodo si illumina
  const d = sgDest(nome);
  if (d.tipo === "db") { clearTimeout(SG.rl); SG.rl = setTimeout(() => sgCarica(true), 3000); }   // consulta o scrive nel DB: la vista si aggiorna
  sgFonte = nome; sgPasso("Strumento: " + nome.replace(/_/g, " ")); const n = SG.map.get("s:" + nome); if (n) { SG.caldo.set(n.id, 1); SG.alpha = Math.max(SG.alpha, .15);
    for (const v of SG.vic.get(n.id) || []) SG.caldo.set(v, .7); }
  sgVai(d, nome, n);
}
/* Logica visiva: la scarica va dove Alisa agisce davvero. Casa → Home Assistant e dispositivi (ambra); internet → nodo Web (azzurro); archivi e ricordi → database/hub (blu);
   rete e server → nodi del server (verde acqua); PC → computer. Ogni tipo ha il suo colore e la sua riga nella traccia «Domanda › … › Risposta». */
const SG_TIPI = { casa: ["Casa · Home Assistant", "#ffb547"], web: ["Esce su internet", "#4fd8ff"], db: ["Database", "#4f8cff"], server: ["Server", "#34d399"], rete: ["Rete di casa", "#86efac"], pc: ["Computer", "#c4b5fd"], altro: ["Strumento", "#ff7ad9"] };
function sgDest(nome) {
  const t = /^casa_|luce|luci|scena|tapparell|clima|termostat|automazion|presa|prese|^ha_|domotic/.test(nome) ? "casa"
    : /^leggi_pagina|wikipedia|cerca_web|ricerca_web|notizie|meteo|apri_sito|n8n|flusso|telegram|ip_pubblico|velocita/.test(nome) ? "web"
    : /ricord|dimentica|nota|note|promemoria|routine|cronologia|archivio|document|cerca_file|invia_file|salva_allegato|abilit|apprend/.test(nome) ? "db"
    : /^server_|^docker_|^vm_/.test(nome) ? "server" : /^rete_/.test(nome) ? "rete" : /^(chiudi_app|media|screenshot|apri_file|info_sistema|leggi_appunti|scrivi_appunti|blocca_pc|digita_testo|teardown_pc)$/.test(nome) ? "pc" : "altro";
  return { tipo: t, nome: SG_TIPI[t][0], col: SG_TIPI[t][1] };
}
function sgDbTarget(nome) {   // dove sta il dato che lo strumento tocca, nella vista che stai guardando
  const m = SG.vista === "memoria", k = [[/ricord|dimentica/, "m:ricordi", "a:memoria.fatti"], [/promemoria/, "m:prom", "a:memoria.promemoria"], [/nota|note/, "m:note", "a:memoria.note"], [/routine|abilit|apprend/, "m:routine", "a:memoria.routine"],
    [/cronologia/, "m:cron", "a:memoria.cronologia"], [/archivio|document/, "m:archivio", "a:archivio.pezzi"], [/file|allegato/, "m:foto", "a:nas.f"]].find(x => x[0].test(nome));
  return k ? [m ? k[2] : k[1]] : [];
}
function sgVai(d, nome, s) {   // dopo lo strumento: la scarica prosegue verso la destinazione (e poi torna con la risposta)
  if (!SG.caricato || !SG.flusso) return; const ok = id => SG.map.has(id) && !SG.map.get(id).h; let mete = [];
  if (d.tipo === "casa") { const ha = ["v:Home Assistant"].filter(ok), dev = SG.nodi.filter(n => n.t === "dispositivo" && !n.h).slice(0, 3).map(n => n.id); mete = [...ha, ...dev]; }
  else if (d.tipo === "web") mete = ["v:Web"].filter(ok);
  else if (d.tipo === "db") mete = sgDbTarget(nome).filter(ok);   // una sola scarica fino al dato (in MEMORIA & DB passa da database e tabella)
  else if (d.tipo === "server") mete = ["m:unraid", "m:servizi"].filter(ok).slice(0, 1);
  else if (d.tipo === "rete") mete = ["m:disp"].filter(ok);
  else if (d.tipo === "pc") mete = ["m:pc"].filter(ok);
  if (SG.vista === "memoria" && d.tipo !== "db") mete = [];
  const nomi = mete.map(i => SG.map.get(i).n).filter(x => !d.nome.includes(x)).slice(0, 2); sgPasso(d.nome + (nomi.length ? " › " + nomi.join(", ") : ""));
  if (!mete.length) { if (s) sgPulsa(s.id, d.col, 250); return; }
  const base = s && SG.vic.get(s.id) ? s.id : "r:alisa";
  mete.forEach((m, i) => { const via = (base !== "r:alisa" ? [...(sgVia(base) || ["r:alisa", base]), m] : [...(sgVia(m) || ["r:alisa", m])]);   // Alisa › strumento › destinazione
    sgCatena(via, d.col, 250 + i * 160); SG.caldo.set(m, 1); setTimeout(() => { sgOnda(m, d.col); sgFulmine(base, m, d.col); }, 600 + i * 160); });
  SG.ult = mete[mete.length - 1]; SG.alpha = Math.max(SG.alpha, .15);
}
let sgFonte = "";
setInterval(() => { if (sgAttivo() && SG.caricato && !document.hidden) sgCarica(true); }, 60000);   // ogni minuto la Sinapsi si aggiorna da sola: i nodi nuovi compaiono e si accendono
requestAnimationFrame(sgDisegna);
