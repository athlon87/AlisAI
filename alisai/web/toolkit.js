/* ======================= Toolkit IT: pannello a destra (layout Chat/Dashboard e stili semplici) + Impostazioni → Toolkit IT =======================
   Tasti personalizzabili (quali strumenti, ordine, nome, valori predefiniti), posizione (destra/sinistra), larghezza, compatto. Terminale PC / SSH con xterm locale.
   Caricato da index.html (usa $, esc, authQ, adminQ, store, IMP). Backend: alisai/toolkit.py, /api/toolkit, /termpc. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  body.tk-dx #app { box-sizing: border-box; padding-right: calc(var(--tkw, 340px) + 24px); } body.tk-sx #app { box-sizing: border-box; padding-left: calc(var(--tkw, 340px) + 24px); }
  body.tk-dx #app > header { margin-right: calc(-1 * (var(--tkw, 340px) + 10px)); } body:not(.stile-basico).tk-sx #app > header { margin-left: calc(-1 * (var(--tkw, 340px) + 10px)); }
  @media (min-width: 900px) { body.stile-basico #tk-dock.sx { left: 262px; } body.stile-basico.tk-sx #app { padding-left: calc(250px + var(--tkw, 340px) + 24px); } body.stile-basico.tk-sx #app > header { margin-left: calc(-1 * (var(--tkw, 340px) + 10px)); } }
  #tk-btn.on { color: var(--c); border-color: var(--c); background: rgba(var(--c-rgb), .14); }
  #tk-dock { position: fixed; top: 64px; bottom: 16px; width: var(--tkw, 340px); z-index: 18; display: none; flex-direction: column; border: 1px solid var(--line); border-radius: 14px; background: rgba(7, 17, 28, .94); box-shadow: 0 10px 30px -12px #000; font: 13px/1.4 var(--ui); color: var(--text); overflow: hidden; }
  #tk-dock.on { display: flex; } #tk-dock.dx { right: 12px; } #tk-dock.sx { left: 12px; }
  #tk-dock.min { bottom: auto; } #tk-dock.min #tk-corpo { display: none; }
  #tk-hd { display: flex; align-items: center; gap: 4px; padding: 8px 10px; border-bottom: 1px solid var(--line); cursor: default; }
  #tk-hd b { flex: 1; font: 700 11px var(--mono); letter-spacing: .2em; color: var(--c); } #tk-hd button { background: none; border: 0; color: var(--text); opacity: .7; cursor: pointer; font-size: 14px; padding: 2px 5px; } #tk-hd button:hover { opacity: 1; color: var(--c); }
  #tk-grip { position: absolute; top: 0; bottom: 0; width: 6px; cursor: ew-resize; } #tk-dock.dx #tk-grip { left: 0; } #tk-dock.sx #tk-grip { right: 0; } #tk-grip:hover { background: rgba(var(--c-rgb), .35); }
  #tk-corpo { display: flex; flex-direction: column; min-height: 0; flex: 1; padding: 8px 10px 10px; gap: 8px; }
  #tk-tasti { display: grid; grid-template-columns: repeat(auto-fill, minmax(var(--tkb, 96px), 1fr)); gap: 6px; }
  .tk-b { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 8px 4px; border: 1px solid var(--line); border-radius: 10px; background: rgba(var(--c-rgb), .06); color: var(--text); cursor: pointer; font: 600 11px var(--ui); text-align: center; }
  .tk-b:hover { border-color: var(--c); background: rgba(var(--c-rgb), .14); } .tk-b i { font-style: normal; font-size: 18px; } .tk-b.off { opacity: .4; }
  #tk-dock.cmp .tk-b { flex-direction: row; justify-content: flex-start; padding: 5px 8px; } #tk-dock.cmp .tk-b i { font-size: 14px; }
  #tk-form { display: none; gap: 6px; flex-direction: column; padding: 8px; border: 1px solid var(--line); border-radius: 10px; } #tk-form.on { display: flex; }
  #tk-form label { font: 700 9px var(--mono); letter-spacing: .14em; opacity: .7; } #tk-form input, #tk-form select, .tk-ed input, .tk-ed select { width: 100%; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line); background: #04101a; color: var(--text); font: 13px var(--mono); }
  #tk-out { flex: 1; min-height: 90px; margin: 0; padding: 8px; border: 1px solid var(--line); border-radius: 10px; background: #02080e; overflow: auto; white-space: pre-wrap; word-break: break-word; font: 12px/1.45 var(--mono); }
  .tk-r { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; } .tk-r .btn { flex: none; }
  .tk-ed { display: flex; flex-direction: column; gap: 6px; overflow-y: auto; } .tk-ed .riga { display: flex; gap: 5px; align-items: center; } .tk-ed .riga span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  #tk-term { position: fixed; inset: 4vh 4vw; z-index: 60; display: none; flex-direction: column; border: 1px solid var(--c); border-radius: 12px; background: #04080d; box-shadow: 0 20px 60px #000; }
  #tk-term.on { display: flex; } #tk-term .hd { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-bottom: 1px solid var(--line); } #tk-term .hd b { flex: 1; font: 700 12px var(--mono); letter-spacing: .15em; color: var(--c); } #tk-term #tk-tbox { flex: 1; min-height: 0; padding: 6px; }
  #tk-form textarea, #nt-txt { width: 100%; box-sizing: border-box; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line); background: #04101a; color: var(--text); font: 12px/1.45 var(--mono); resize: vertical; }
  #nt-txt { flex: 1; min-height: 160px; resize: none; background: #02080e; }
  .tk-chk { display: flex; gap: 8px; align-items: flex-start; font: 13px/1.4 var(--ui); } .tk-chk input[type=checkbox] { width: auto !important; margin-top: 3px; }
  .tk-p .grp { font: 700 10px var(--mono); letter-spacing: .18em; margin: 14px 0 6px; opacity: .7; } .tk-p table { border-collapse: collapse; width: 100%; font: 12px var(--mono); } .tk-p td { padding: 3px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
  .tk-p .av { padding: 10px 12px; border: 1px solid var(--warn); border-radius: 10px; font: 13px/1.45 var(--ui); margin: 8px 0; } .tk-p input[type=text] { padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line); background: #04101a; color: var(--text); font: 13px var(--mono); }`;
  document.head.appendChild(css);

  const PRED = { v: 3, on: false, sempre: false, side: "dx", w: 340, cmp: false, min: false, tasti: null, scelto: false };
  let S = { ...PRED };
  let vecchia = 3;   // versione salvata: le liste di tasti fatte prima del blocco note lo ricevono una volta sola; il pannello parte chiuso finché non lo apre l'utente
  try { const st = JSON.parse(localStorage.getItem("toolkit_v1") || "{}"); vecchia = st.v || (Object.keys(st).length ? 1 : 3); S = { ...PRED, ...st }; if (!st.scelto) { S.on = false; S.v = 3; } } catch (_) {}
  if (vecchia < 2) { if (S.tasti && !S.tasti.some(t => t.tool === "blocconote")) S.tasti.push({ k: "t9", tool: "blocconote", label: "Blocco note", params: {}, chiedi: false }); }
  if (S.v < 3) S.v = 3;
  const salva = () => { try { localStorage.setItem("toolkit_v1", JSON.stringify(S)); } catch (_) {} };
  let D = null, dock = null;
  const q = () => "?" + authQ() + adminQ();
  const post = body => fetch("/api/toolkit" + q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());

  const SPECIALI = { terminale: { nome: "Terminale", icona: "⌨", desc: "PowerShell del PC (o shell del server)" }, blocconote: { nome: "Blocco note", icona: "📝", desc: "Appunti, comandi e testi da copiare e incollare (li legge anche Alisa)" } };
  const base = () => [
    { k: "t1", tool: "ping", label: "Ping", params: {}, chiedi: true }, { k: "t2", tool: "traccia", label: "Traceroute", params: {}, chiedi: true },
    { k: "t3", tool: "dns", label: "DNS", params: {}, chiedi: true }, { k: "t4", tool: "scanrete", label: "Scansione rete", params: {}, chiedi: true },
    { k: "t5", tool: "scanporte", label: "Porte", params: {}, chiedi: true }, { k: "t6", tool: "rotte", label: "IP e rotte", params: {}, chiedi: false },
    { k: "t7", tool: "ippubblico", label: "IP pubblico", params: {}, chiedi: false }, { k: "t8", tool: "terminale", label: "Terminale", params: {}, chiedi: false },
    { k: "t9", tool: "blocconote", label: "Blocco note", params: {}, chiedi: false }];
  const tasti = () => S.tasti || (S.tasti = base());
  const toolDi = id => (D && D.strumenti.find(s => s.id === id)) || SPECIALI[id] && { id, ...SPECIALI[id], params: [] };

  // ------------------------------------------------------------------ esecuzione
  let polling = null;
  async function esegui(id, params) {
    const out = $("tk-out"); out.textContent = "";
    clearInterval(polling);
    const r = await post({ azione: "esegui", id, params });
    if (!r.ok) { out.textContent = "✖ " + (r.msg || "non riuscito"); return; }
    let da = 0;
    const giro = async () => {
      let j; try { j = await (await fetch("/api/toolkit/job" + q() + "&job=" + r.job + "&da=" + da)).json(); } catch (_) { return; }
      if (j.righe.length) { out.textContent += (out.textContent ? "\n" : "") + j.righe.join("\n"); out.scrollTop = out.scrollHeight; }
      da = j.n; if (j.finito) clearInterval(polling);
    };
    polling = setInterval(giro, 600); giro();
  }
  function clic(t) {
    if (t.tool === "blocconote") return apriNote();
    if (t.tool === "terminale" || t.tool.startsWith("ssh:")) return apriTerminale(t.tool.startsWith("ssh:") ? t.tool.slice(4) : "");
    const tool = toolDi(t.tool); if (!tool) return;
    const form = $("tk-form"), vals = { ...t.params };
    const mancano = tool.params.some(p => !(vals[p.id] || p.def));
    if (!tool.params.length || (!t.chiedi && !mancano)) { form.classList.remove("on"); return esegui(t.tool, vals); }
    form.innerHTML = `<b style="color:var(--c)">${esc(tool.icona || "")} ${esc(t.label || tool.nome)}</b><span style="opacity:.7">${esc(tool.desc || "")}</span>` + tool.params.map(p => `<label>${esc(p.etichetta.toUpperCase())}</label>` + (p.scelte
      ? `<select data-p="${p.id}">${p.scelte.map(s => `<option ${s === (vals[p.id] || p.def) ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>`
      : p.area ? `<textarea data-p="${p.id}" rows="4" placeholder="${esc(p.ph || "")}" autocomplete="off">${esc(vals[p.id] || p.def || "")}</textarea>`
      : `<input data-p="${p.id}" placeholder="${esc(p.ph || "")}" value="${esc(vals[p.id] || p.def || "")}" autocomplete="off">`)).join("") + `<div class="tk-r"><button class="btn ok sm" id="tk-go">ESEGUI</button><button class="btn sm" id="tk-no">chiudi</button></div>`;
    form.classList.add("on");
    const vai = () => { const v = {}; form.querySelectorAll("[data-p]").forEach(e => v[e.dataset.p] = e.value.trim()); form.classList.remove("on"); esegui(t.tool, v); };
    $("tk-go").onclick = vai; $("tk-no").onclick = () => form.classList.remove("on");
    form.querySelectorAll("input").forEach(e => e.onkeydown = ev => { if (ev.key === "Enter") vai(); });
    const primo = form.querySelector("input, textarea"); if (primo) primo.focus();
  }

  // ------------------------------------------------------------------ blocco note (salvato sul computer, lo legge e lo scrive anche Alisa)
  async function apriNote() {
    const c = $("tk-corpo"); let note = [], cur = 0, timer = null;
    try { note = (await (await fetch("/api/toolkit/note" + q())).json()).note || []; } catch (_) {}
    if (!note.length) note = [{ id: "n" + Date.now().toString(36), titolo: "Appunti", testo: "" }];
    const salvaNote = async () => { const s = $("nt-s"); if (s) s.textContent = "salvo…"; try { const r = await (await fetch("/api/toolkit/note" + q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) })).json(); if (s) { s.style.color = r.ok ? "var(--ok)" : "var(--warn)"; s.textContent = r.ok ? "salvato ✓" : r.msg; } } catch (_) { if (s) s.textContent = "non salvato"; } };
    const dopo = () => { clearTimeout(timer); timer = setTimeout(salvaNote, 700); };
    const disegna = () => {
      c.innerHTML = `<div class="tk-r"><button class="btn sm" id="nt-back">← Strumenti</button><select id="nt-sel" style="flex:1;min-width:0;padding:5px;border-radius:8px;border:1px solid var(--line);background:#04101a;color:var(--text)">${note.map((n, i) => `<option value="${i}" ${i === cur ? "selected" : ""}>${esc(n.titolo)}</option>`).join("")}</select><button class="btn sm" id="nt-new">+ Nuova</button><button class="btn no sm" id="nt-del" title="Elimina questa nota">🗑</button></div>
        <input id="nt-tit" value="${esc(note[cur].titolo)}" style="padding:6px 8px;border-radius:8px;border:1px solid var(--line);background:#04101a;color:var(--text);font:600 13px var(--ui)">
        <textarea id="nt-txt" spellcheck="false" placeholder="Scrivi, incolla comandi, indirizzi, appunti… (non metterci password: restano in chiaro sul computer)">${esc(note[cur].testo)}</textarea>
        <div class="tk-r"><button class="btn sm" id="nt-copia">Copia tutto</button><button class="btn sm" id="nt-incolla">Incolla</button><button class="btn sm" id="nt-txtf">Scarica .txt</button><span id="nt-s" style="font-size:12px"></span></div>`;
      $("nt-back").onclick = () => { clearTimeout(timer); salvaNote(); disegnaCorpo(); };
      $("nt-sel").onchange = e => { cur = +e.target.value; disegna(); };
      $("nt-new").onclick = () => { note.push({ id: "n" + Date.now().toString(36), titolo: "Nota " + (note.length + 1), testo: "" }); cur = note.length - 1; dopo(); disegna(); $("nt-txt").focus(); };
      $("nt-del").onclick = () => { if (!confirm("Eliminare la nota «" + note[cur].titolo + "»?")) return; note.splice(cur, 1); if (!note.length) note.push({ id: "n" + Date.now().toString(36), titolo: "Appunti", testo: "" }); cur = Math.max(0, cur - 1); dopo(); disegna(); };
      $("nt-tit").oninput = e => { note[cur].titolo = e.target.value.slice(0, 60) || "Nota"; $("nt-sel").options[cur].textContent = note[cur].titolo; dopo(); };
      $("nt-txt").oninput = e => { note[cur].testo = e.target.value; dopo(); };
      $("nt-copia").onclick = async () => { try { await navigator.clipboard.writeText(note[cur].testo); $("nt-s").textContent = "copiato ✓"; } catch (_) { $("nt-txt").select(); document.execCommand("copy"); } };
      $("nt-incolla").onclick = async () => { try { const t = await navigator.clipboard.readText(); const a = $("nt-txt"), i = a.selectionStart; a.value = a.value.slice(0, i) + t + a.value.slice(a.selectionEnd); note[cur].testo = a.value; dopo(); } catch (_) { $("nt-s").textContent = "usa Ctrl+V nel testo"; } };
      $("nt-txtf").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([note[cur].testo], { type: "text/plain" })); a.download = (note[cur].titolo || "nota") + ".txt"; a.click(); };
    };
    disegna();
  }

  // ------------------------------------------------------------------ terminale (xterm locale)
  let term = null, fit = null, tws = null;
  async function apriTerminale(host) {
    let m = $("tk-term");
    if (!m) {
      m = document.createElement("div"); m.id = "tk-term";
      m.innerHTML = `<div class="hd"><b>⌨ TERMINALE</b><span id="tk-tdesc" style="opacity:.7;font-size:12px"></span><button class="btn no sm" id="tk-tx">✕ chiudi</button></div><div id="tk-tbox"></div>`;
      document.body.appendChild(m); $("tk-tx").onclick = chiudiTerm;
      const c = document.createElement("link"); c.rel = "stylesheet"; c.href = "/vendor/xterm.css"; document.head.appendChild(c);
    }
    m.classList.add("on");
    if (!term) {
      if (!window.Terminal) { await loadScript("/vendor/xterm.js"); await loadScript("/vendor/xterm-addon-fit.js"); }
      term = new Terminal({ fontFamily: 'Consolas, "Share Tech Mono", monospace', fontSize: 15, cursorBlink: true, theme: { background: "#04080d", foreground: "#d6f3ff", cursor: "#4fd8ff" } });
      fit = new FitAddon.FitAddon(); term.loadAddon(fit); term.open($("tk-tbox"));
      term.onData(d => tws && tws.readyState === 1 && tws.send(JSON.stringify({ t: "in", d })));
      new ResizeObserver(() => { try { fit.fit(); tws && tws.readyState === 1 && tws.send(JSON.stringify({ t: "size", cols: term.cols, rows: term.rows })); } catch (_) {} }).observe($("tk-tbox"));
    }
    try { tws && tws.close(); } catch (_) {}
    term.reset(); fit.fit();
    const server = D && D.terminale.server, proto = location.protocol === "https:" ? "wss" : "ws";
    $("tk-tdesc").textContent = server ? "shell dell'host del server" : host ? "SSH · " + host : "PowerShell di questo PC";
    tws = new WebSocket(server ? `${proto}://${location.host}/term?token=${encodeURIComponent(store.get("admin") || "")}&cols=${term.cols}&rows=${term.rows}`
      : `${proto}://${location.host}/termpc?token=${encodeURIComponent(store.get("token") || "")}&cols=${term.cols}&rows=${term.rows}` + (host ? "&host=" + encodeURIComponent(host) : ""));
    tws.binaryType = "arraybuffer";
    tws.onmessage = ev => term.write(new Uint8Array(ev.data));
    tws.onclose = e => term.write(e.code === 4401 ? "\r\n\x1b[31m[accesso negato: il terminale del PC si apre solo da questo computer]\x1b[0m\r\n" : "\r\n\x1b[33m[sessione chiusa]\x1b[0m\r\n");
    tws.onopen = () => { if (server && host) { const h = ((D && D.ssh) || []).find(x => x.nome === host || x.host === host);
      if (h) setTimeout(() => tws.send(JSON.stringify({ t: "in", d: "ssh " + (h.utente ? h.utente + "@" : "") + h.host + (h.porta != 22 ? " -p " + h.porta : "") + "\r" })), 600); } term.focus(); };
  }
  function chiudiTerm() { try { tws && tws.close(); } catch (_) {} $("tk-term").classList.remove("on"); }

  // ------------------------------------------------------------------ pannello
  function costruisci() {
    dock = document.createElement("div"); dock.id = "tk-dock";
    dock.innerHTML = `<div id="tk-grip"></div><div id="tk-hd"><b>🧰 TOOLKIT IT</b><button id="tk-ed" title="Personalizza i tasti">⚙</button><button id="tk-lato" title="Sposta a destra / sinistra">⇄</button><button id="tk-min" title="Riduci">▭</button><button id="tk-x" title="Nascondi (si riapre dal tasto IT in alto)">✕</button></div>
      <div id="tk-corpo"><div id="tk-tasti"></div><div id="tk-form"></div><pre id="tk-out">Scegli uno strumento. Le scansioni funzionano solo sulle reti a cui sei collegato (le altre si dichiarano in Impostazioni → Toolkit IT).</pre>
      <div class="tk-r"><button class="btn sm" id="tk-copia">Copia</button><button class="btn sm" id="tk-pulisci">Pulisci</button><button class="btn sm" id="tk-imp">Impostazioni</button></div></div>`;
    document.body.appendChild(dock);
    $("tk-x").onclick = () => { S.on = false; S.scelto = true; salva(); applica(); };
    $("tk-min").onclick = () => { S.min = !S.min; salva(); applica(); };
    const bloc = () => { if (window.pannelliBloccato && pannelliBloccato()) { $("tk-out").textContent = "🔒 Lucchetto chiuso: per cambiare posizione, misura o tasti apri il lucchetto DISPOSIZIONE in alto."; return true; } return false; };
    $("tk-lato").onclick = () => { if (bloc()) return; S.side = S.side === "dx" ? "sx" : "dx"; salva(); applica(); };
    $("tk-ed").onclick = () => { if (!bloc()) editor(); };
    $("tk-copia").onclick = async () => { try { await navigator.clipboard.writeText($("tk-out").textContent); $("tk-copia").textContent = "Copiato ✓"; setTimeout(() => $("tk-copia").textContent = "Copia", 1200); } catch (_) {} };
    $("tk-pulisci").onclick = () => { $("tk-out").textContent = ""; };
    $("tk-imp").onclick = () => { if (typeof impApri === "function") impApri("Toolkit IT"); };
    const g = $("tk-grip");   // trascina il bordo per cambiare la larghezza
    g.onpointerdown = e => { if (bloc()) return; e.preventDefault(); g.setPointerCapture(e.pointerId); const x0 = e.clientX, w0 = S.w;
      g.onpointermove = ev => { S.w = Math.max(260, Math.min(680, w0 + (S.side === "dx" ? x0 - ev.clientX : ev.clientX - x0))); applica(); };
      g.onpointerup = () => { g.onpointermove = g.onpointerup = null; salva(); }; };
    disegnaTasti();
  }
  function disegnaTasti() {
    if (!dock) return;
    const ssh = (D && D.ssh) || [];
    const lista = [...tasti(), ...(S.ssh === false ? [] : ssh.map(h => ({ k: "ssh:" + h.nome, tool: "ssh:" + h.nome, label: "SSH " + h.nome, params: {}, chiedi: false })))];
    $("tk-tasti").innerHTML = lista.map((t, i) => { const tool = t.tool.startsWith("ssh:") ? { icona: "🔐", disponibile: true } : toolDi(t.tool) || {}; const off = tool.disponibile === false;
      return `<button class="tk-b ${off ? "off" : ""}" data-i="${i}" title="${esc((tool.desc || "") + (off ? " (non disponibile: vedi Impostazioni → Toolkit IT)" : ""))}"><i>${tool.icona || "•"}</i>${esc(t.label || tool.nome || t.tool)}</button>`; }).join("");
    $("tk-tasti").querySelectorAll(".tk-b").forEach(b => b.onclick = () => clic(lista[+b.dataset.i]));
  }
  function editor() {
    const c = $("tk-corpo"), g = (D ? [...new Set(D.strumenti.map(s => s.gruppo))] : []);
    c.innerHTML = `<div class="tk-ed"><div class="tk-r"><b style="color:var(--c)">PERSONALIZZA</b><button class="btn ok sm" id="te-ok">Fatto</button><button class="btn sm" id="te-rip">Ripristina</button></div>
      <label class="tk-chk"><input type="checkbox" id="te-cmp" ${S.cmp ? "checked" : ""}> Tasti compatti (a riga)</label>
      <label class="tk-chk"><input type="checkbox" id="te-sempre" ${S.sempre ? "checked" : ""}> Mostra il pannello in tutti i layout (se c'è spazio)</label>
      <div>Larghezza: <input type="range" id="te-w" min="260" max="680" value="${S.w}"> <span id="te-wv">${S.w}</span> px</div>
      <div style="opacity:.7">I tuoi tasti (▲▼ per spostare, ✎ per i valori predefiniti):</div>
      ${tasti().map((t, i) => `<div class="riga"><span>${esc(toolDi(t.tool) ? (toolDi(t.tool).icona || "") : "")} ${esc(t.label || t.tool)}${Object.keys(t.params).length ? " · " + esc(Object.values(t.params).join(", ")) : ""}</span><button class="btn sm" data-su="${i}">▲</button><button class="btn sm" data-giu="${i}">▼</button><button class="btn sm" data-mod="${i}">✎</button><button class="btn no sm" data-del="${i}">✕</button></div>`).join("")}
      <div class="tk-r"><select id="te-aggiungi"><option value="">+ Aggiungi un tasto…</option>${g.map(gr => `<optgroup label="${esc(gr)}">${D.strumenti.filter(s => s.gruppo === gr).map(s => `<option value="${s.id}">${esc(s.icona + " " + s.nome)}</option>`).join("")}</optgroup>`).join("")}<option value="terminale">⌨ Terminale</option><option value="blocconote">📝 Blocco note</option></select></div></div>`;
    const ok = () => { salva(); applica(); disegnaCorpo(); };
    $("te-ok").onclick = ok;
    $("te-rip").onclick = () => { S.tasti = null; S.cmp = false; S.w = 340; S.side = "dx"; ok(); };
    $("te-cmp").onchange = e => { S.cmp = e.target.checked; salva(); applica(); };
    $("te-sempre").onchange = e => { S.sempre = e.target.checked; salva(); applica(); };
    $("te-w").oninput = e => { S.w = +e.target.value; $("te-wv").textContent = S.w; applica(); };
    c.querySelectorAll("[data-su]").forEach(b => b.onclick = () => { const i = +b.dataset.su; if (i > 0) { [S.tasti[i - 1], S.tasti[i]] = [S.tasti[i], S.tasti[i - 1]]; salva(); editor(); } });
    c.querySelectorAll("[data-giu]").forEach(b => b.onclick = () => { const i = +b.dataset.giu; if (i < S.tasti.length - 1) { [S.tasti[i + 1], S.tasti[i]] = [S.tasti[i], S.tasti[i + 1]]; salva(); editor(); } });
    c.querySelectorAll("[data-del]").forEach(b => b.onclick = () => { S.tasti.splice(+b.dataset.del, 1); salva(); editor(); });
    c.querySelectorAll("[data-mod]").forEach(b => b.onclick = () => modifica(S.tasti[+b.dataset.mod]));
    $("te-aggiungi").onchange = e => { const id = e.target.value; if (!id) return; const t = toolDi(id); S.tasti.push({ k: "t" + Date.now(), tool: id, label: t.nome, params: {}, chiedi: !!(t.params || []).length }); salva(); editor(); };
  }
  function modifica(t) {
    const tool = toolDi(t.tool), c = $("tk-corpo");
    c.innerHTML = `<div class="tk-ed"><b style="color:var(--c)">${esc(tool.icona || "")} ${esc(tool.nome)}</b><label>NOME DEL TASTO</label><input id="tm-l" value="${esc(t.label || tool.nome)}">`
      + (tool.params || []).map(p => `<label>${esc(p.etichetta.toUpperCase())} (valore predefinito)</label>` + (p.scelte ? `<select data-p="${p.id}">${p.scelte.map(s => `<option ${s === (t.params[p.id] || p.def) ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>` : `<input data-p="${p.id}" placeholder="${esc(p.ph || "")}" value="${esc(t.params[p.id] || "")}">`)).join("")
      + ((tool.params || []).length ? `<label class="tk-chk"><input type="checkbox" id="tm-c" ${t.chiedi ? "checked" : ""}> Chiedimi i valori ogni volta (se spento parte subito con quelli scritti)</label>` : "")
      + `<div class="tk-r"><button class="btn ok sm" id="tm-ok">Salva</button><button class="btn sm" id="tm-no">Annulla</button></div></div>`;
    $("tm-no").onclick = editor;
    $("tm-ok").onclick = () => { t.label = $("tm-l").value.trim() || tool.nome; t.params = {}; c.querySelectorAll("[data-p]").forEach(e => { if (e.value.trim()) t.params[e.dataset.p] = e.value.trim(); }); if ($("tm-c")) t.chiedi = $("tm-c").checked; salva(); editor(); };
  }
  function disegnaCorpo() {
    $("tk-corpo").innerHTML = `<div id="tk-tasti"></div><div id="tk-form"></div><pre id="tk-out"></pre><div class="tk-r"><button class="btn sm" id="tk-copia">Copia</button><button class="btn sm" id="tk-pulisci">Pulisci</button><button class="btn sm" id="tk-imp">Impostazioni</button></div>`;
    $("tk-copia").onclick = async () => { try { await navigator.clipboard.writeText($("tk-out").textContent); } catch (_) {} }; $("tk-pulisci").onclick = () => { $("tk-out").textContent = ""; };
    $("tk-imp").onclick = () => { if (typeof impApri === "function") impApri("Toolkit IT"); };
    disegnaTasti();
  }
  function visibile() {
    const b = document.body; if (!S.on || innerWidth < 1000 || b.classList.contains("mini")) return false;
    return true;
  }
  function applica() {
    const tb = $("tk-btn"); if (tb) tb.classList.toggle("on", visibile());
    if (!dock) return;
    const pn = [...dock.classList].filter(c => c.startsWith("pn-"));   // le scelte di «Disposizione» (spostato, nascosto) restano
    const vis = visibile(), lib = !!(window.pannelliLibero && pannelliLibero("tk-dock"));
    dock.className = (vis ? "on " : "") + (S.side === "sx" ? "sx" : "dx") + (S.min ? " min" : "") + (S.cmp ? " cmp" : ""); pn.forEach(c => dock.classList.add(c));
    dock.style.setProperty("--tkw", S.w + "px"); document.body.style.setProperty("--tkw", S.w + "px");
    const on = vis && !S.min && !lib; document.body.classList.toggle("tk-dx", on && S.side !== "sx"); document.body.classList.toggle("tk-sx", on && S.side === "sx");
    if (!lib) { const hb = document.querySelector("header")?.getBoundingClientRect().bottom || 52; dock.style.top = Math.max(52, Math.round(hb + 8)) + "px"; }
    if (typeof window.sgAvatar === "function") requestAnimationFrame(window.sgAvatar);
  }
  window.tkApplica = applica;
  async function carica() {
    try { const r = await fetch("/api/toolkit" + q()); if (!r.ok) return; D = await r.json(); } catch (_) { return; }
    if (!dock) costruisci(); else disegnaTasti(); applica();
  }
  // il tasto «IT» nell'intestazione riapre il pannello nascosto
  function tastoIntestazione() {
    const rif = $("it-btn") || $("lay-btn"); if (!rif || $("tk-btn")) return;
    const b = document.createElement("button"); b.className = "ib hb"; b.dataset.g = "str"; b.id = "tk-btn"; b.title = "Toolkit IT: strumenti di rete, scansioni, terminale e SSH";
    b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/></svg><span>TOOLKIT</span>';
    b.onclick = () => { S.on = !S.on; S.scelto = true; if (S.on && !visibile()) S.sempre = true; salva(); applica(); if (!D) carica(); };
    rif.insertAdjacentElement("afterend", b);
    b.classList.toggle("on", visibile());
  }
  let tkAvviato = false;
  function avviaTk() {
    if (tkAvviato) return; tkAvviato = true;
    tastoIntestazione(); setTimeout(carica, 1500);
    window.addEventListener("resize", applica);
    const hd = document.querySelector("header"); if (hd && window.ResizeObserver) new ResizeObserver(applica).observe(hd);
    let ultK = "";
    new MutationObserver(() => {
      const b = document.body.classList;
      const k = [b.contains("mini"), b.contains("layout-sinapsi"), b.contains("layout-chat"), b.contains("layout-dash"), b.contains("stile-basico"), b.contains("stile-medio"), b.contains("pn-off-tk-dock")].join();
      if (k === ultK) return; ultK = k; applica();
    }).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  }
  window.addEventListener("load", avviaTk);
  if (document.readyState === "complete") avviaTk();

  // ------------------------------------------------------------------ Impostazioni → Toolkit IT
  window.impToolkitPag = async function (c) {
    let d; try { const r = await fetch("/api/toolkit" + q()); if (!r.ok) throw 0; d = await r.json(); D = d; } catch (_) { c.innerHTML = '<h3>Toolkit IT</h3><div class="avhelp">Serve l\'accesso da proprietario.</div>'; return; }
    let ssh = d.ssh.map(x => ({ ...x }));
    const t = d.terminale;
    c.innerHTML = `<div class="tk-p"><h3>🧰 Toolkit IT</h3><div class="avhelp">Banco di lavoro per chi fa informatica, reti e sicurezza: diagnostica, scansione della <b>tua</b> rete, utilità offline, terminale e SSH. Lo trovi anche come <b>pannello a destra</b> nell'app (layout Chat/Dashboard e stili semplici) con i tasti che scegli tu: tocca ⚙ nel pannello. Il tasto <b>IT</b> in alto lo mostra o lo nasconde.</div>
      <label class="tk-chk"><input type="checkbox" id="tp-on" ${S.on ? "checked" : ""}> Mostra il pannello Toolkit IT nell'app</label>
      <label class="tk-chk"><input type="checkbox" id="tp-sempre" ${S.sempre ? "checked" : ""}> Mostralo in tutti i layout (se c'è spazio)</label>
      <div class="grp">AMBITO DELLE SCANSIONI</div><div class="avhelp">Scansioni e nmap partono <b>solo</b> su queste reti. Le prime sono quelle a cui questo computer è collegato; altre le aggiungi tu, <b>solo se sei autorizzato</b> a scansionarle. Ogni esecuzione resta nel registro qui sotto.</div>
      <table>${d.ambito.locali.map(n => `<tr><td>${esc(n)}</td><td>rete locale (automatica)</td><td></td></tr>`).join("")}${d.ambito.extra.map(n => `<tr><td>${esc(n)}</td><td>aggiunta da te</td><td><button class="btn no sm" data-togli="${esc(n)}">togli</button></td></tr>`).join("")}</table>
      <div class="tk-r" style="margin-top:8px"><input type="text" id="tp-rete" placeholder="Rete da aggiungere, es. 10.20.0.0/24"><label class="tk-chk"><input type="checkbox" id="tp-conf"> Dichiaro di essere autorizzato a scansionarla</label><button class="btn sm" id="tp-add">Aggiungi</button><span id="tp-m"></span></div>
      <div class="grp">TERMINALE</div>${t.server ? '<div class="avhelp">Sul server il terminale è quello dell\'host (token di proprietario).</div>' : t.pc ? '<div class="avhelp">✓ Terminale del PC pronto: PowerShell vera dentro l\'app, aperta solo da questo computer.</div>' : (t.pc_installabile ? '<div class="av">Il terminale del PC non è installato: vai in <b>Impostazioni → Avanzate → Componenti</b> e scegli «Terminale del PC» (3 MB, pacchetto pywinpty).</div>' : '<div class="avhelp">Il terminale del PC è disponibile su Windows.</div>')}
      <div class="grp">HOST SSH (tasti nel pannello)</div><div id="tp-ssh"></div>
      <div class="grp">NMAP</div>${d.nmap ? '<div class="avhelp">✓ nmap è installato: lo trovi come strumento «nmap» (solo sulla tua rete, scansione di connessione).</div>' : `<div class="av">nmap non è installato (facoltativo: le scansioni del Toolkit funzionano anche senza). Per installarlo: <b>Windows</b> da una finestra amministratore <code>winget install -e --id Insecure.Nmap</code> (installa anche Npcap: leggi la licenza) oppure scarica da <b>nmap.org/download</b>; <b>Linux</b> <code>sudo apt install nmap</code>. Poi riapri questa pagina.</div>`}
      <div class="grp">REGISTRO (ultime azioni)</div><table>${d.registro.map(r => `<tr><td>${new Date(r.t * 1000).toLocaleString()}</td><td>${esc(r.strumento)}</td><td>${esc(r.bersaglio)}</td><td>${esc(r.esito)}</td></tr>`).join("") || "<tr><td>Ancora niente.</td></tr>"}</table></div>`;
    $("tp-on").onchange = e => { S.on = e.target.checked; S.scelto = true; salva(); if (S.on && !D) carica(); else applica(); }; $("tp-sempre").onchange = e => { S.sempre = e.target.checked; S.scelto = true; salva(); applica(); };
    c.querySelectorAll("[data-togli]").forEach(b => b.onclick = async () => { await post({ azione: "ambito_togli", rete: b.dataset.togli }); impToolkitPag(c); });
    $("tp-add").onclick = async () => { const r = await post({ azione: "ambito_aggiungi", rete: $("tp-rete").value, confermo: $("tp-conf").checked }); if (r.ok) impToolkitPag(c); else { $("tp-m").style.color = "var(--warn)"; $("tp-m").textContent = r.msg || "Non riuscito."; } };
    const dis = () => { $("tp-ssh").innerHTML = ssh.map((x, i) => `<div class="tk-r" style="margin:4px 0" data-i="${i}"><input type="text" class="s-n" placeholder="Nome" value="${esc(x.nome)}" style="width:130px"><input type="text" class="s-u" placeholder="utente" value="${esc(x.utente)}" style="width:110px"><input type="text" class="s-h" placeholder="host o IP" value="${esc(x.host)}" style="width:170px"><input type="text" class="s-p" placeholder="22" value="${x.porta || 22}" style="width:60px"><button class="btn no sm" data-rm="${i}">✕</button></div>`).join("") + `<div class="tk-r"><button class="btn sm" id="tp-sn">+ Aggiungi host</button><button class="btn ok sm" id="tp-ss">Salva host</button><span id="tp-sm"></span></div>`;
      const leggi = () => $("tp-ssh").querySelectorAll("[data-i]").forEach(r => { const x = ssh[+r.dataset.i]; x.nome = r.querySelector(".s-n").value; x.utente = r.querySelector(".s-u").value; x.host = r.querySelector(".s-h").value; x.porta = +r.querySelector(".s-p").value || 22; });
      $("tp-ssh").querySelectorAll("[data-rm]").forEach(b => b.onclick = () => { leggi(); ssh.splice(+b.dataset.rm, 1); dis(); });
      $("tp-sn").onclick = () => { leggi(); ssh.push({ nome: "", utente: "", host: "", porta: 22 }); dis(); };
      $("tp-ss").onclick = async () => { leggi(); const r = await post({ azione: "ssh_salva", host: ssh.filter(x => x.host) }); $("tp-sm").style.color = r.ok ? "var(--ok)" : "var(--warn)"; $("tp-sm").textContent = r.ok ? "Salvato ✓" : r.msg; if (r.ok) { D.ssh = r.ssh; disegnaTasti(); } }; };
    dis();
  };
})();
