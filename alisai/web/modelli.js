/* ======================= Impostazioni → Modelli =======================
   Pagina caricata da index.html (usa esc, authQ, adminQ, IMP, impDisegna definiti là). Backend: alisai/modelli.py, GET/POST /api/modelli. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .md-sub { margin: 18px 0 6px; font: 700 13px var(--ui); letter-spacing: .08em; color: var(--c); text-transform: uppercase; border-bottom: 1px solid var(--line); padding-bottom: 4px; }
  .md-sub small { color: var(--muted); font-weight: 400; text-transform: none; letter-spacing: 0; }
  .md-u { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; margin: 8px 0; background: rgba(var(--c-rgb), .04); }
  .md-uh { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; font-size: 14px; }
  .md-uh b { color: var(--c); } .md-uh span { font-size: 12px; color: var(--muted); }
  .md-off { color: var(--warn); font-size: 12px; margin-top: 4px; }
  .md-m { display: grid; grid-template-columns: 1fr auto; gap: 4px 10px; padding: 8px 0; border-top: 1px solid rgba(var(--c-rgb), .1); font-size: 13px; }
  .md-m:first-of-type { border-top: 0; }
  .md-mn { overflow-wrap: anywhere; } .md-mn .n { white-space: nowrap; } .md-mn b { font-family: var(--mono); font-weight: 400; }
  .md-mi { font-size: 12px; color: var(--muted); grid-column: 1 / -1; }
  .md-az { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .md-bd { display: inline-block; padding: 1px 7px; margin: 0 4px 2px 0; border-radius: 10px; font-size: 11px; border: 1px solid var(--line); }
  .md-bd.uso { border-color: var(--ok); color: var(--ok); } .md-bd.ram { border-color: var(--warn); color: var(--warn); }
  .md-bd.veloce { border-color: #5dd6ff; color: #5dd6ff; } .md-bd.intelligente { border-color: #c79bff; color: #c79bff; } .md-bd.visione { border-color: #ffd36b; color: #ffd36b; }
  .md-bar { height: 8px; border-radius: 4px; background: rgba(var(--c-rgb), .15); overflow: hidden; margin: 4px 0; } .md-bar i { display: block; height: 100%; background: var(--c); transition: width .6s; }
  .md-cur { padding: 10px 0; border-bottom: 1px solid rgba(var(--c-rgb), .08); }
  .md-cur label { display: flex; justify-content: space-between; gap: 10px; font-size: 14px; } .md-cur label output { font: 13px var(--mono); color: var(--c); text-align: right; }
  .md-cur input[type=range] { width: 100%; margin: 6px 0 2px; } .md-cur .ex { font-size: 12px; color: var(--muted); line-height: 1.45; }
  .md-cur select, .md-box input[type=text], .md-box select { width: 100%; padding: 7px 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 6px; margin-top: 4px; }
  .md-end { display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); }
  .md-riep { border: 1px solid var(--c); border-radius: 10px; padding: 10px 12px; margin: 12px 0; background: rgba(var(--c-rgb), .07); font-size: 13px; line-height: 1.5; }
  .md-riep h4 { margin: 0 0 6px; font-size: 14px; color: var(--c); } .md-riep ul { margin: 4px 0 0; padding-left: 18px; } .md-riep li { margin-bottom: 5px; }
  .md-riep .un { color: var(--text); font-weight: 600; } .md-riep .cb { color: var(--warn); }
  .md-pf { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; margin: 8px 0; }
  .md-pf button { text-align: left; padding: 10px; border-radius: 10px; border: 1px solid var(--line); background: rgba(var(--c-rgb), .05); color: var(--text); cursor: pointer; font: 13px var(--ui); }
  .md-pf button:hover { border-color: var(--c); } .md-pf button b { display: block; color: var(--c); font-size: 14px; letter-spacing: .06em; } .md-pf button span { font-size: 11px; color: var(--muted); line-height: 1.35; display: block; margin-top: 3px; }
  .md-cat { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 8px; margin-top: 8px; }
  .md-cat > div { border: 1px solid var(--line); border-radius: 10px; padding: 9px 11px; font-size: 13px; } .md-cat p { margin: 4px 0 6px; font-size: 12px; color: var(--muted); line-height: 1.4; }
  .md-rl { padding: 10px 0; border-bottom: 1px solid rgba(var(--c-rgb), .08); } .md-rl > b { font-size: 14px; } .md-rl > .ex { font-size: 12px; color: var(--muted); margin: 2px 0 6px; }
  .md-rl .md-az select { flex: 1 1 200px; min-width: 0; padding: 7px 9px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 6px; }
  .md-ris { font: 12px var(--mono); color: var(--ok); margin-top: 6px; } .md-ris.no { color: var(--bad); }
  .md-msg { margin: 8px 0; padding: 8px 10px; border-radius: 8px; font-size: 13px; border: 1px solid var(--line); } .md-msg.no { border-color: var(--bad); color: var(--bad); } .md-msg.ok { border-color: var(--ok); color: var(--ok); }
  .md-box { display: grid; grid-template-columns: 140px 1fr auto; gap: 8px; align-items: end; } .md-box label { font-size: 12px; color: var(--muted); }
  @media (max-width: 760px) { .md-box { grid-template-columns: 1fr; } }`;
  document.head.appendChild(css);
})();

const MD = { st: null, cur: null, timer: null, stima: null, poll: null, msg: null };
const mdNum = x => String(x).replace(".", ",");
const mdPost = body => fetch("/api/modelli?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
const MD_QUAL = ["il più veloce", "veloce", "equilibrato", "intelligente", "il più intelligente"];
const MD_KEEP = [["1m", "1 minuto"], ["3m", "3 minuti"], ["5m", "5 minuti"], ["10m", "10 minuti"], ["30m", "30 minuti"], ["60m", "1 ora"], ["-1", "Sempre in memoria"]];
const MD_ACC = [["auto", "Automatica (consigliata)"], ["gpu", "Tutto sulla scheda video"], ["cpu", "Tutto sul processore (schede libere per i giochi)"], ["misto", "Metà scheda e metà processore"]];

async function impModelliPag(c) {
  clearInterval(MD.poll); c.innerHTML = '<h3>Modelli</h3><div class="avhelp">Carico i modelli delle tre unità…</div>';
  try { const r = await fetch("/api/modelli?" + authQ() + adminQ()); if (!r.ok) throw 0; MD.st = await r.json(); }
  catch (_) { c.innerHTML = '<h3>Modelli</h3><div class="avhelp">Non riesco a leggere i modelli (serve l\'accesso da proprietario).</div>'; return; }
  if (!MD.cur) MD.cur = { ...MD.st.cursori };
  mdDisegna(c);
}

function mdMsg(t, ok) { MD.msg = { t, ok }; const e = document.getElementById("md-msg"); if (e) { e.className = "md-msg " + (ok ? "ok" : "no"); e.textContent = t; e.style.display = "block"; e.scrollIntoView({ block: "nearest" }); } }

// «ci sta / non ci sta»: STIMA prudente (regola pratica ~0,6 GB per miliardo di parametri a 4 bit + contesto), mai una certezza
function mdCiSta(lista, breve) {
  const L = Array.isArray(lista) ? lista : (lista ? [lista] : []);
  if (!L.length) return "";
  const t = { ci_sta: "ci sta", stretto: "ci sta stretto", no: "non ci sta" };
  return L.map(x => `<span class="md-bd ${x.esito === "ci_sta" ? "uso" : ""}" ${x.esito === "no" ? 'style="color:var(--bad)"' : ""} title="Stima: servono circa ${mdNum(x.stima_gb)} GB (modello + contesto) su ${mdNum(x.vram_gb)} GB di VRAM. Non è una misura: dipende dal contesto e dal modello.">${esc(x.scheda)}${x.in_arrivo ? " (in arrivo)" : ""}: ${t[x.esito] || x.esito}${breve ? "" : " · ~" + mdNum(x.stima_gb) + " GB"}</span>`).join(" ") + ' <span class="n">(stima)</span>';
}
function mdUnita(u) {
  const modelli = u.modelli.map(m => `<div class="md-m" data-u="${u.id}" data-m="${esc(m.nome)}">
      <div class="md-mn"><b>${esc(m.nome)}</b> <span class="n">${mdNum(m.gb)} GB</span></div>
      <div class="md-az"><button class="btn sm" data-a="misura" title="Prova quanto è veloce">⏱ Misura</button><button class="btn no sm" data-a="rimuovi">Togli</button></div>
      <div class="md-mi">${esc([m.famiglia && "famiglia " + m.famiglia, m.param, m.quant && "quantizzazione " + m.quant].filter(Boolean).join(" · "))}</div>
      <div class="md-mi">${m.usi.length ? m.usi.map(x => `<span class="md-bd uso">in uso: ${esc(x)}</span>`).join("") : '<span class="md-bd">non assegnato</span>'}${m.caricato ? `<span class="md-bd ram">acceso ora${m.vram_ora_gb ? " · " + mdNum(m.vram_ora_gb) + " GB nella scheda" : ""}</span>` : ""}${m.chat ? "" : '<span class="md-bd">non per la chat</span>'}${m.visione ? '<span class="md-bd visione">vede le foto</span>' : ""}<span class="md-ris" data-r></span></div>
      ${m.ci_sta ? `<div class="md-mi">${mdCiSta(m.ci_sta)}</div>` : ""}
    </div>`).join("");
  const sc = (u.scarichi || []).map(s => mdScarico(u.id, s)).join("");
  return `<div class="md-u" data-unita="${u.id}"><div class="md-uh"><b>${esc(u.nome)}</b><span>${u.cpu ? "processore · usa la RAM" : mdNum(u.vram_gb) + " GB di VRAM"}${u.occupato ? " · adesso occupata da un gioco o dallo schermo condiviso" : ""}</span>${u.disco ? `<span>disco: ${mdNum(u.disco.libero_gb)} GB liberi</span>` : ""}</div>
    ${u.errore ? `<div class="md-off">${esc(u.errore)}</div>` : ""}<div data-sc="${u.id}">${sc}</div>${modelli || (u.errore ? "" : '<div class="n">Nessun modello installato.</div>')}</div>`;
}
function mdScarico(uid, s) {
  const stato = s.errore ? `<span style="color:var(--bad)">errore: ${esc(s.errore)}</span>` : s.fine ? (s.fase === "pronto" ? "✓ scaricato" : esc(s.fase)) : `${s.pct || 0}% · ${esc(s.fase)}`;
  return `<div class="md-s" data-uid="${uid}" data-mod="${esc(s.modello)}"><div style="font-size:13px"><b style="font-family:var(--mono);font-weight:400">${esc(s.modello)}</b> ${s.gb ? `<span class="n">(${mdNum(s.gb)} GB)</span>` : ""} · ${stato} ${s.fine ? "" : '<button class="btn no sm" data-a="ferma">Ferma</button>'}</div><div class="md-bar"><i style="width:${s.pct || 0}%"></i></div></div>`;
}

function mdCursori() {
  const k = MD.cur;
  const riga = (id, et, val, ctl, spieg, estremi) => `<div class="md-cur"><label>${et}<output id="md-o-${id}">${val}</output></label>${ctl}${estremi ? `<div class="md-end"><span>${estremi[0]}</span><span>${estremi[1]}</span></div>` : ""}<div class="ex">${spieg}</div></div>`;
  return riga("qualita", "Velocità ↔ intelligenza", MD_QUAL[k.qualita], `<input type="range" data-c="qualita" min="0" max="4" step="1" value="${k.qualita}">`,
      "Sceglie, per ogni unità, il modello installato più adatto: a sinistra uno piccolo che risponde subito, a destra il più grande che entra nella scheda (più bravo, più lento). I modelli si aggiungono qui sotto.", ["⚡ più veloce", "più intelligente 🧠"]) +
    riga("contesto", "Memoria della conversazione", mdNum(k.contesto) + " token", `<input type="range" data-c="contesto" min="2048" max="32768" step="1024" value="${k.contesto}">`,
      "Quanto testo il modello tiene a mente in una volta (circa 3/4 di parola a token). Di più = ricorda conversazioni lunghe, ma occupa più VRAM e rallenta. Lo Xeon resta a 8192 al massimo.", ["breve e leggera", "lunga e pesante"]) +
    riga("ragionamento", "Ragionamento (pensa prima di rispondere)", "", `<select data-c="ragionamento"><option value="mai" ${k.ragionamento === "mai" ? "selected" : ""}>Mai: risposte immediate</option><option value="auto" ${k.ragionamento === "auto" ? "selected" : ""}>Solo per le domande difficili (consigliato)</option><option value="sempre" ${k.ragionamento === "sempre" ? "selected" : ""}>Sempre: più preciso, più lento</option></select>`,
      "Alcuni modelli (Qwen3 senza «instruct») ragionano a voce bassa prima di rispondere. Per «accendi la luce» non serve: con «Solo per le domande difficili» le richieste semplici vanno dritte.") +
    riga("temperatura", "Creatività", mdNum(k.temperatura), `<input type="range" data-c="temperatura" min="0" max="1.2" step="0.05" value="${k.temperatura}">`,
      "Bassa = risposte precise e sempre uguali (ottima per comandi e dati). Alta = più varie e fantasiose, ma può inventare.", ["precisa", "fantasiosa"]) +
    riga("keep_alive", "Quanto resta in memoria", "", `<select data-c="keep_alive">${MD_KEEP.map(([a, b]) => `<option value="${a}" ${k.keep_alive === a ? "selected" : ""}>${b}</option>`).join("")}</select>`,
      "Dopo l'ultima domanda il modello esce dalla scheda video e la libera (per i giochi). Più tempo = risposte pronte subito; meno tempo = scheda libera prima.") +
    riga("accelerazione", "Dove lavora (scheda o processore)", "", `<select data-c="accelerazione">${MD_ACC.map(([a, b]) => `<option value="${a}" ${k.accelerazione === a ? "selected" : ""}>${b}</option>`).join("")}</select>`,
      "Corrisponde ai «layer sulla GPU» di Ollama. Automatica va bene quasi sempre; «processore» libera la scheda ma è molto più lento.") +
    riga("max_strumenti", "Strumenti passati al modello", k.max_strumenti ? k.max_strumenti : "tutti i pertinenti", `<input type="range" data-c="max_strumenti" min="0" max="20" step="1" value="${k.max_strumenti}">`,
      "Ogni strumento (casa, ricordi, web…) allunga la richiesta. Meno strumenti = risposta più rapida, ma sa fare meno cose per volta. 0 = tutti quelli pertinenti.", ["tutti", "pochissimi"]);
}

function mdDisegna(c) {
  const st = MD.st, cat = st.catalogo;
  const installati = {}; st.unita.forEach(u => u.modelli.forEach(m => (installati[u.id] = installati[u.id] || new Set()).add(m.nome)));
  const unitaOk = st.unita.filter(u => u.online);
  const optU = unitaOk.map(u => `<option value="${u.id}">${esc(u.nome)}</option>`).join("");
  const mio = Object.keys(st.profili_utente || {});
  c.innerHTML = `<h3>Modelli</h3>
  <div class="avhelp">Qui scegli <b>quali modelli</b> (i «cervelli» di AlisAI) usare, <b>dove</b> e <b>come</b>, senza toccare Ollama. Tutto gira in casa tua. Le modifiche valgono subito, senza riavviare.</div>
  <div id="md-msg" class="md-msg" style="display:none"></div>
  <div class="md-sub">1 · Modelli installati <small>sulle tre unità</small></div>
  ${st.unita.map(mdUnita).join("")}
  <div class="md-sub">2 · Cursori <small>spiegati, con la stima di cosa cambia</small></div>
  ${mdCursori()}
  <div class="md-riep" id="md-riep"><h4>Cosa cambia</h4><div class="n">Calcolo…</div></div>
  <div class="imp-az"><label style="font-size:13px"><input type="checkbox" id="md-cambia" checked> cambia anche i modelli in base al cursore velocità ↔ intelligenza</label></div>
  <div class="imp-az"><button class="btn ok" id="md-applica">Applica questi cursori</button><span id="md-st"></span></div>
  <div class="cfg-r imp-r"><label>Usa la scheda video del PC anche mentre gioco o condivido lo schermo</label><input type="checkbox" id="md-pcsempre" ${st.scheda_pc_sempre ? "checked" : ""}><div class="n">Con il segno, il PC lavora per AlisAI anche con un gioco o Discord in corso (il gioco può rallentare un attimo). Senza, la scheda resta al gioco e rispondono le altre unità (server e processore).</div></div>
  <div class="md-sub">3 · Profili <small>tutti i cursori in un clic</small></div>
  <div class="md-pf">${Object.entries(st.profili).map(([n, p]) => `<button data-p="${esc(n)}"><b>${esc(n)}</b><span>${esc(p.info)}</span></button>`).join("")}${mio.map(n => `<button data-p="${esc(n)}"><b>${esc(n)}</b><span>Tuo profilo · <u data-del="${esc(n)}">elimina</u></span></button>`).join("")}</div>
  <div class="md-box"><div><label>Salva i cursori attuali come profilo</label><input type="text" id="md-pnome" maxlength="30" placeholder="Es. Serata film"></div><span></span><button class="btn sm" id="md-psalva">Salva profilo</button></div>
  <div class="md-sub">4 · Aggiungi un modello <small>scaricato da Ollama, resta in casa</small></div>
  <div class="n">«Ci sta / non ci sta» è una <b>stima prudente</b>: circa 0,6 GB di memoria per ogni miliardo di parametri (a 4 bit) più un margine per il contesto. Serve a orientarsi, non è una garanzia.</div>
  <div class="md-box"><div><label>Su quale unità</label><select id="md-su">${optU}</select></div><div><label>Nome del modello</label><input type="text" id="md-nome" list="md-sugg" placeholder="Es. qwen3:8b-q4_K_M oppure gemma3:4b" autocomplete="off"><datalist id="md-sugg">${cat.map(m => `<option value="${esc(m.nome)}">`).join("")}</datalist></div><button class="btn ok sm" id="md-scarica">Scarica</button></div>
  <div class="n" style="margin-top:4px">Il nome è quello della libreria di Ollama (ollama.com/library): famiglia, dimensione e, dopo il trattino, la compressione (q4_K_M = piccolo e veloce, q8_0 = più fedele ma più grande). Il download può pesare diversi GB e la barra mostra l'avanzamento.</div>
  <div class="md-cat">${cat.map(m => `<div><span class="md-bd ${m.tipo}">${m.tipo}</span> <b style="font-family:var(--mono);font-weight:400">${esc(m.nome)}</b> <span class="n">~${mdNum(m.gb)} GB${m.mld ? " · " + mdNum(m.mld) + " mld di parametri" : ""} · origine: ${esc(m.origine || "n/d")}</span><p>${esc(m.nota)}</p>
     <div class="md-mi">${mdCiSta(m.ci_sta, true)}</div>
     ${st.unita.filter(u => u.online).map(u => installati[u.id] && installati[u.id].has(m.nome) ? `<span class="md-bd uso">✓ su ${esc(u.id === "pc" ? "PC" : u.id === "cpu" ? "Xeon" : "server")}</span>` : `<button class="btn sm" data-sc="${u.id}|${esc(m.nome)}">⬇ ${esc(u.id === "pc" ? "PC" : u.id === "cpu" ? "Xeon" : "server")}</button>`).join(" ")}</div>`).join("")}</div>
  <div class="md-sub">5 · A cosa serve ogni modello <small>ruoli</small></div>
  ${st.ruoli.map(r => mdRuolo(r)).join("")}`;
  mdLega(c); mdAggiornaStima(); mdAvviaPoll(c);
  if (MD.msg) mdMsg(MD.msg.t, MD.msg.ok);
}

function mdRuolo(r) {
  const att = MD.st.ruoli_correnti[r.id] || {}, st = MD.st;
  const gruppi = [];
  r.unita.forEach(uid => {
    if (uid === "tutte") { const a = st.unita.find(u => u.id === "server"), b = st.unita.find(u => u.id === "cpu"); if (!a || !b) return;
      const nb = new Set(b.modelli.map(m => m.nome)); const com = a.modelli.filter(m => nb.has(m.nome) && m.chat);
      if (com.length) gruppi.push(`<optgroup label="Server e Xeon insieme">${com.map(m => `<option value="tutte::${esc(m.nome)}" ${att.unita === "tutte" && att.modello === m.nome ? "selected" : ""}>${esc(m.nome)}</option>`).join("")}</optgroup>`); return; }
    if (uid === "auto") { gruppi.push(`<optgroup label="Scegli">${[""].concat([...new Set(st.unita.flatMap(u => u.modelli.filter(m => m.chat).map(m => m.nome)))]).map(n => `<option value="auto::${esc(n)}" ${att.modello === n ? "selected" : ""}>${n ? esc(n) : "Automatico (quello della scheda che risponde)"}</option>`).join("")}</optgroup>`); return; }
    const u = st.unita.find(x => x.id === uid); if (!u || !u.online) return;
    const ms = u.modelli.filter(m => r.id === "visione" ? m.visione || !m.chat : m.chat);
    if (ms.length) gruppi.push(`<optgroup label="${esc(u.nome)}">${ms.map(m => `<option value="${uid}::${esc(m.nome)}" ${att.unita === uid && att.modello === m.nome ? "selected" : ""}>${esc(m.nome)} (${mdNum(m.gb)} GB)</option>`).join("")}</optgroup>`);
  });
  let consigli = "";   // modelli consigliati per il ruolo che non sono ancora installati: un tocco per scaricarli
  if (r.id === "ragionamento") {
    const pc = st.unita.find(x => x.id === "pc"), inst = new Set(((pc && pc.modelli) || []).map(m => m.nome));
    const da = st.catalogo.filter(m => m.ruolo === "ragionamento" && !inst.has(m.nome));
    consigli = da.length ? `<div class="ex"><b>Consigliati per la tua scheda${pc && pc.vram_gb ? " (" + mdNum(pc.vram_gb) + " GB)" : ""}:</b></div>` + da.map(m =>
      `<div class="ex">${m.consigliato ? "⭐ " : ""}<b>${esc(m.nome)}</b> · ${mdNum(m.gb)} GB — ${esc(m.nota)} <button class="btn ok sm" data-sc="pc|${esc(m.nome)}"${pc && pc.online ? "" : " disabled title='Il PC è spento o scollegato'"}>Scarica sul PC</button></div>`).join("") : "";
  }
  return `<div class="md-rl" data-ruolo="${r.id}"><b>${esc(r.nome)}</b><div class="ex">${esc(r.nota)}${r.collegato === false ? " <i>(la scelta viene salvata; Discord la userà dopo il prossimo aggiornamento.)</i>" : ""}</div>
    <div class="md-az"><select>${gruppi.join("") || `<option value="">${r.id === "ragionamento" ? "Nessun modello installato sul PC (o PC spento): scaricane uno dei consigliati qui sotto" : "Nessun modello adatto installato"}</option>`}</select><button class="btn ok sm" data-a="ruolo">Usa questo</button>${r.id === "discord" ? "" : '<button class="btn sm" data-a="misura-ruolo">⏱ Misura la velocità</button>'}</div>
    <div class="md-ris" data-r>${att.modello ? `Ora: ${esc(att.modello)}` : ""}</div>${consigli}</div>`;
}

function mdLega(c) {
  c.querySelectorAll("[data-c]").forEach(i => i.oninput = () => {
    const k = i.dataset.c; MD.cur[k] = i.tagName === "SELECT" ? i.value : +i.value;
    const o = document.getElementById("md-o-" + k);
    if (o) o.textContent = k === "qualita" ? MD_QUAL[MD.cur[k]] : k === "contesto" ? mdNum(MD.cur[k]) + " token" : k === "temperatura" ? mdNum(MD.cur[k]) : k === "max_strumenti" ? (MD.cur[k] || "tutti i pertinenti") : "";
    clearTimeout(MD.timer); MD.timer = setTimeout(mdAggiornaStima, 350);
  });
  const ap = document.getElementById("md-applica");
  ap.onclick = async () => { ap.disabled = true; document.getElementById("md-st").textContent = "Applico…";
    const r = await mdPost({ azione: "applica", cursori: MD.cur, modelli: document.getElementById("md-cambia").checked }).catch(() => ({ ok: false, errore: "Server non raggiungibile." }));
    ap.disabled = false; document.getElementById("md-st").textContent = ""; MD.msg = { t: r.ok ? r.msg : r.errore, ok: r.ok }; impModelliPag(c); };
  document.getElementById("md-pcsempre").onchange = e => mdPost({ azione: "scheda_pc", valore: e.target.checked });
  c.querySelectorAll("[data-p]").forEach(b => b.onclick = async ev => {
    if (ev.target.dataset.del) { ev.stopPropagation(); if (!confirm("Eliminare il profilo «" + ev.target.dataset.del + "»?")) return; const r = await mdPost({ azione: "profilo", che: "elimina", nome: ev.target.dataset.del }); MD.msg = { t: r.ok ? r.msg : r.errore, ok: r.ok }; return impModelliPag(c); }
    const r = await mdPost({ azione: "profilo", che: "applica", nome: b.dataset.p }); if (r.cursori) MD.cur = r.cursori; MD.msg = { t: r.ok ? "Profilo " + b.dataset.p + ": " + r.msg : r.errore, ok: r.ok }; impModelliPag(c); });
  document.getElementById("md-psalva").onclick = async () => { const r = await mdPost({ azione: "profilo", che: "salva", nome: document.getElementById("md-pnome").value, cursori: MD.cur }); MD.msg = { t: r.ok ? r.msg : r.errore, ok: r.ok }; impModelliPag(c); };
  const scarica = async (uid, nome) => { const r = await mdPost({ azione: "scarica", unita: uid, modello: nome }); MD.msg = { t: r.ok ? r.msg : r.errore, ok: r.ok }; impModelliPag(c); };
  document.getElementById("md-scarica").onclick = () => { const n = document.getElementById("md-nome").value.trim(); if (!n) return mdMsg("Scrivi il nome del modello, per esempio qwen3:8b.", false); scarica(document.getElementById("md-su").value, n); };
  c.querySelectorAll("[data-sc]").forEach(b => { if (b.tagName === "BUTTON") b.onclick = () => { const [u, n] = b.dataset.sc.split("|"); scarica(u, n); }; });
  c.querySelectorAll(".md-s [data-a=ferma]").forEach(b => b.onclick = async () => { const s = b.closest(".md-s"); await mdPost({ azione: "ferma", unita: s.dataset.uid, modello: s.dataset.mod }); setTimeout(() => impModelliPag(c), 800); });
  c.querySelectorAll(".md-m [data-a]").forEach(b => b.onclick = async () => {
    const row = b.closest(".md-m"), uid = row.dataset.u, mod = row.dataset.m, ris = row.querySelector("[data-r]");
    if (b.dataset.a === "rimuovi") { if (!confirm("Togliere «" + mod + "» da questa unità? Per riaverlo dovrai riscaricarlo.")) return;
      const r = await mdPost({ azione: "rimuovi", unita: uid, modello: mod }); MD.msg = { t: r.ok ? r.msg : r.errore, ok: r.ok }; return impModelliPag(c); }
    mdMisura(b, ris, uid, mod); });
  c.querySelectorAll(".md-rl").forEach(box => { const sel = box.querySelector("select"), ris = box.querySelector("[data-r]");
    box.querySelectorAll("[data-a]").forEach(b => b.onclick = async () => {
      const [uid, mod] = sel.value.split("::"); if (b.dataset.a === "ruolo") {
        const r = await mdPost({ azione: "ruolo", ruolo: box.dataset.ruolo, modello: mod || "", unita: uid }); ris.className = "md-ris" + (r.ok ? "" : " no"); ris.textContent = r.ok ? r.msg : r.errore;
        if (r.ok) { MD.msg = { t: r.msg, ok: true }; fetch("/api/modelli?" + authQ() + adminQ()).then(x => x.json()).then(s => { MD.st = s; }); } return; }
      mdMisura(b, ris, uid === "tutte" ? "server" : uid, mod); }); });
}

async function mdMisura(btn, ris, uid, mod) {
  btn.disabled = true; ris.className = "md-ris"; ris.textContent = "Provo… (può servire mezzo minuto se il modello va caricato)";
  const r = await mdPost({ azione: "misura", unita: uid, modello: mod }).catch(() => ({ ok: false, errore: "Nessuna risposta." }));
  btn.disabled = false;
  if (!r.ok) { ris.className = "md-ris no"; ris.textContent = r.errore; return; }
  ris.textContent = `${mod}: ${mdNum(r.tps)} token/s · primo testo dopo ${mdNum(r.primo_s)} s · caricamento ${mdNum(r.carico_s)} s → ${r.giudizio}`;
}

async function mdAggiornaStima() {
  const box = document.getElementById("md-riep"); if (!box) return;
  const r = await mdPost({ azione: "stima", cursori: MD.cur }).catch(() => null);
  if (!document.getElementById("md-riep")) return;
  if (!r || !r.righe) { box.innerHTML = '<h4>Cosa cambia</h4><div class="n">Stima non disponibile.</div>'; return; }
  box.innerHTML = `<h4>Cosa cambia</h4><ul>${r.righe.map(x => `<li><span class="un">${esc(x.unita)}</span> — ${esc(x.testo)}${x.cambia ? ' <span class="cb">(cambierebbe modello)</span>' : ""}</li>`).join("")}</ul><ul>${r.frasi.map(f => `<li>${esc(f)}</li>`).join("")}</ul>
    <div class="n">Le cifre sono stime (VRAM = modello + memoria della conversazione); dopo «⏱ Misura» usa i valori reali.</div>`;
}

function mdAvviaPoll(c) {
  const attivo = MD.st.unita.some(u => (u.scarichi || []).some(s => !s.fine));
  if (!attivo) return;
  MD.poll = setInterval(async () => {
    if (IMP.sez !== "Modelli" || !c.isConnected) return clearInterval(MD.poll);
    try { const s = await (await fetch("/api/modelli?cosa=scarichi&" + authQ() + adminQ())).json(); let aperti = false;
      Object.entries(s).forEach(([uid, lista]) => { const box = c.querySelector(`[data-sc="${uid}"]`); if (!box) return; box.innerHTML = lista.map(x => mdScarico(uid, x)).join(""); if (lista.some(x => !x.fine)) aperti = true; });
      c.querySelectorAll(".md-s [data-a=ferma]").forEach(b => b.onclick = async () => { const e = b.closest(".md-s"); await mdPost({ azione: "ferma", unita: e.dataset.uid, modello: e.dataset.mod }); });
      if (!aperti) { clearInterval(MD.poll); setTimeout(() => IMP.sez === "Modelli" && impModelliPag(c), 1200); } } catch (_) {}
  }, 1500);
}
