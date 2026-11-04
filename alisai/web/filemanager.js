/* ======================= File manager di Alisa: cartelle, miniature, anteprima, player; NAS (sola lettura), Immich, Jellyfin =======================
   Caricato da index.html (usa authQ, store, add, webSend se ci sono). Backend: alisai/media.py (/api/media/*). Si apre dal player, dal Cervello
   (nodo con un file: tasto "Apri nel file manager") o con FileManager.apri(). Non si vede nel layout `mini`. Le foto non escono mai dal server di casa. */
(function () {
  if (window.FileManager) return;
  const Q = () => (typeof authQ === "function" ? authQ() : "token=" + encodeURIComponent((window.store && store.get("token")) || ""));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const lget = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : v; } catch (_) { return d; } };
  const lset = (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} };
  const grande = n => n >= 1073741824 ? (n / 1073741824).toFixed(1) + " GB" : n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : n >= 1024 ? Math.round(n / 1024) + " KB" : n ? n + " B" : "";
  const dataIt = t => t ? new Date(t * 1000).toLocaleDateString("it-IT", { day: "2-digit", month: "short", year: "numeric" }) : "";
  const fUrl = (s, id, extra) => "/api/media/file?" + Q() + "&s=" + encodeURIComponent(s) + "&id=" + encodeURIComponent(id) + (extra || "");
  const mUrl = (s, id) => "/api/media/mini?" + Q() + "&s=" + encodeURIComponent(s) + "&id=" + encodeURIComponent(id);
  const SIMB = { cartella: "📁", audio: "♪", video: "▶", documento: "📄", altro: "▫", foto: "▣" };
  const NOMI_S = { nas: "NAS", immich: "Immich", jellyfin: "Jellyfin" };

  const css = document.createElement("style");
  css.textContent = `
  #fm { position: fixed; z-index: 82; inset: 4vh 4vw; display: none; flex-direction: column; border: 1px solid var(--c, #4fd8ff); border-radius: 12px; background: rgba(3, 12, 20, .97); color: var(--text, #cfe9f5); font: 12px var(--mono, monospace); box-shadow: 0 10px 50px rgba(0,0,0,.65); overflow: hidden; }
  #fm.on { display: flex; }
  #fm button { font: inherit; }
  .fm-hd { display: flex; align-items: center; gap: 6px; padding: 8px 10px; border-bottom: 1px solid var(--line, rgba(79,216,255,.3)); flex-wrap: wrap; }
  .fm-hd b { font: 700 11px var(--mono, monospace); letter-spacing: .2em; color: var(--c, #4fd8ff); margin-right: 4px; }
  .fm-src button, .fm-b { padding: 5px 9px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: none; color: inherit; cursor: pointer; font-size: 11px; }
  .fm-src button.on, .fm-b.on { border-color: var(--c, #4fd8ff); color: var(--c, #4fd8ff); background: rgba(var(--c-rgb, 79,216,255), .14); } .fm-b:hover, .fm-src button:hover { border-color: var(--c, #4fd8ff); }
  .fm-src { display: flex; gap: 4px; } .fm-sp { flex: 1; }
  #fm-q { width: 150px; padding: 5px 8px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: #04101a; color: inherit; font: 11px var(--mono, monospace); }
  #fm-crumbs { display: flex; gap: 2px; align-items: center; padding: 6px 10px; font-size: 11px; overflow-x: auto; white-space: nowrap; border-bottom: 1px solid var(--line, rgba(79,216,255,.18)); }
  #fm-crumbs a { cursor: pointer; padding: 2px 5px; border-radius: 5px; opacity: .85; } #fm-crumbs a:hover { background: rgba(var(--c-rgb, 79,216,255), .14); } #fm-crumbs a:last-child { color: var(--c, #4fd8ff); opacity: 1; font-weight: 700; } #fm-crumbs i { opacity: .4; font-style: normal; }
  .fm-body { flex: 1; min-height: 0; display: flex; }
  #fm-lista { flex: 1; min-width: 0; overflow-y: auto; padding: 10px; }
  #fm-lista.griglia { display: grid; grid-template-columns: repeat(auto-fill, minmax(116px, 1fr)); gap: 8px; align-content: start; }
  .fm-it { position: relative; cursor: pointer; border: 1px solid transparent; border-radius: 10px; padding: 6px; text-align: center; min-width: 0; }
  .fm-it:hover { background: rgba(var(--c-rgb, 79,216,255), .09); } .fm-it.sel { border-color: var(--c, #4fd8ff); background: rgba(var(--c-rgb, 79,216,255), .16); }
  .fm-th { width: 100%; aspect-ratio: 1; border-radius: 8px; background: #0a1a28; display: grid; place-items: center; font-size: 34px; overflow: hidden; color: var(--c, #4fd8ff); }
  .fm-th img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .fm-nm { margin-top: 4px; font-size: 10px; line-height: 1.25; word-break: break-word; max-height: 2.6em; overflow: hidden; }
  .fm-lock { position: absolute; top: 8px; right: 8px; font-size: 11px; }
  #fm-lista.elenco .fm-it { display: flex; align-items: center; gap: 10px; text-align: left; padding: 4px 8px; } #fm-lista.elenco .fm-th { width: 34px; height: 34px; aspect-ratio: auto; font-size: 17px; flex: none; }
  #fm-lista.elenco .fm-nm { margin: 0; flex: 1; max-height: none; font-size: 12px; } #fm-lista.elenco .fm-meta { font-size: 10px; opacity: .6; white-space: nowrap; } #fm-lista:not(.elenco) .fm-meta { display: none; }
  #fm-prev { width: min(380px, 42%); flex: none; border-left: 1px solid var(--line, rgba(79,216,255,.3)); display: none; flex-direction: column; min-height: 0; } #fm-prev.on { display: flex; }
  #fm-pv { flex: 1; min-height: 120px; display: grid; place-items: center; background: #02080e; overflow: hidden; } #fm-pv img, #fm-pv video { max-width: 100%; max-height: 100%; object-fit: contain; } #fm-pv .gr { font-size: 60px; color: var(--c, #4fd8ff); }
  #fm-info { padding: 10px; font-size: 11px; line-height: 1.5; overflow-y: auto; max-height: 40%; } #fm-info b { display: block; font-size: 12px; word-break: break-word; color: var(--c, #4fd8ff); }
  #fm-az { display: flex; flex-wrap: wrap; gap: 5px; padding: 0 10px 8px; } #fm-ris { padding: 0 10px 10px; font-size: 11px; line-height: 1.45; white-space: pre-wrap; max-height: 28%; overflow-y: auto; }
  #fm-vuoto { padding: 30px 10px; text-align: center; opacity: .6; grid-column: 1 / -1; }
  #fm-set { display: none; padding: 12px; border-bottom: 1px solid var(--line, rgba(79,216,255,.3)); gap: 12px; flex-wrap: wrap; } #fm-set.on { display: flex; }
  #fm-set fieldset { border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 10px; padding: 8px 10px; flex: 1; min-width: 240px; display: flex; flex-direction: column; gap: 5px; } #fm-set legend { padding: 0 6px; color: var(--c, #4fd8ff); font-weight: 700; }
  #fm-set input { padding: 5px 8px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: #04101a; color: inherit; font: 11px var(--mono, monospace); min-width: 0; } #fm-set small { opacity: .6; line-height: 1.4; } #fm-set .st { font-size: 11px; min-height: 1.2em; }
  @media (max-width: 760px) { #fm { inset: 0; border-radius: 0; border: 0; } .fm-body { flex-direction: column; } #fm-prev { width: 100%; max-height: 55%; border-left: 0; border-top: 1px solid var(--line, rgba(79,216,255,.3)); } #fm-q { width: 100px; } #fm-lista.griglia { grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); } }
  body.mini #fm { display: none !important; }
  `;
  document.head.appendChild(css);

  const root = document.createElement("div");
  root.id = "fm";
  root.innerHTML = `
    <div class="fm-hd"><b>FILE</b><div class="fm-src" id="fm-src"></div><span class="fm-sp"></span>
      <input id="fm-q" placeholder="Cerca qui…" autocomplete="off"><button class="fm-b" id="fm-vista" title="Griglia / elenco">▦</button><button class="fm-b" id="fm-cfg" title="Collega Immich o Jellyfin">⚙</button><button class="fm-b" id="fm-x" title="Chiudi (Esc)">✕</button></div>
    <div id="fm-set">
      <fieldset><legend>Immich (foto)</legend><input id="fm-iu" placeholder="http://indirizzo-del-server:2283"><input id="fm-ik" type="password" placeholder="Chiave API (Impostazioni di Immich → Chiavi API)" autocomplete="off">
        <small>Permessi minimi: asset.read, album.read. La chiave resta sul server di Alisa. Le foto restano in casa.</small><div><button class="fm-b" data-s="immich" data-a="salva">Salva</button> <button class="fm-b" data-s="immich" data-a="prova">Prova</button> <button class="fm-b" data-s="immich" data-a="togli">Scollega</button></div><div class="st" id="fm-ist"></div></fieldset>
      <fieldset><legend>Jellyfin (musica, film, serie)</legend><input id="fm-ju" placeholder="http://indirizzo-del-server:8096"><input id="fm-jk" type="password" placeholder="Chiave API (Pannello → Chiavi API)" autocomplete="off"><input id="fm-jn" placeholder="Utente Jellyfin (facoltativo)">
        <small>I film in formati che il browser non legge (mkv/hevc) possono non partire: musica e mp4 vanno bene.</small><div><button class="fm-b" data-s="jellyfin" data-a="salva">Salva</button> <button class="fm-b" data-s="jellyfin" data-a="prova">Prova</button> <button class="fm-b" data-s="jellyfin" data-a="togli">Scollega</button></div><div class="st" id="fm-jst"></div></fieldset>
    </div>
    <div id="fm-crumbs"></div>
    <div class="fm-body"><div id="fm-lista" class="griglia"></div>
      <div id="fm-prev"><div id="fm-pv"></div><div id="fm-info"></div><div id="fm-az"></div><div id="fm-ris"></div></div></div>`;
  document.body.appendChild(root);
  const $ = id => root.querySelector("#" + id);

  let S = { stato: null, s: "nas", pila: [{ id: "", nome: "Radice" }], voci: [], sel: null, vista: lget("fm.vista", "griglia"), q: "", seq: 0 };

  async function stato() { try { const r = await fetch("/api/media/stato?" + Q()); if (r.ok) S.stato = await r.json(); } catch (_) {} return S.stato || {}; }
  function sorgenti() { const st = S.stato || {}; return [].concat(st.nas ? ["nas"] : [], st.immich ? ["immich"] : [], st.jellyfin ? ["jellyfin"] : []); }
  function disegnaSorgenti() {
    const l = sorgenti(); if (!l.includes(S.s)) S.s = l[0] || "nas";
    $("fm-src").innerHTML = l.map(s => `<button data-s="${s}" class="${s === S.s ? "on" : ""}">${NOMI_S[s]}</button>`).join("");
    $("fm-src").querySelectorAll("button").forEach(b => b.onclick = () => { S.s = b.dataset.s; S.pila = [{ id: "", nome: NOMI_S[S.s] }]; S.q = ""; $("fm-q").value = ""; carica(); disegnaSorgenti(); });
  }
  function disegnaCrumbs() {
    $("fm-crumbs").innerHTML = S.pila.map((p, i) => `<a data-i="${i}">${esc(i === 0 ? NOMI_S[S.s] || "Radice" : p.nome)}</a>`).join("<i> › </i>");
    $("fm-crumbs").querySelectorAll("a").forEach(a => a.onclick = () => { S.pila = S.pila.slice(0, +a.dataset.i + 1); S.q = ""; $("fm-q").value = ""; carica(); });
  }
  async function carica() {
    const mio = ++S.seq, lista = $("fm-lista"), cur = S.pila[S.pila.length - 1];
    disegnaCrumbs(); chiudiPrev();
    lista.className = S.vista === "griglia" ? "griglia" : "elenco"; lista.innerHTML = '<div id="fm-vuoto">Carico…</div>';
    try {
      const r = await fetch("/api/media/ls?" + Q() + "&s=" + S.s + "&p=" + encodeURIComponent(cur.id) + (S.q ? "&q=" + encodeURIComponent(S.q) : ""));
      if (mio !== S.seq) return;
      if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || r.status); }
      S.voci = (await r.json()).voci;
    } catch (e) { if (mio === S.seq) lista.innerHTML = `<div id="fm-vuoto">Non riesco a leggere: ${esc(e.message || e)}</div>`; return; }
    disegnaLista();
  }
  function miniatura(v) {
    if (v.tipo === "foto" && !v.riservato) return `<img loading="lazy" src="${mUrl(S.s, v.id)}" alt="" onerror="this.remove()">`;
    if ((v.tipo === "video" || v.tipo === "audio") && S.s !== "nas") return `<img loading="lazy" src="${mUrl(S.s, v.id)}" alt="" onerror="this.remove()">` + SIMB[v.tipo];
    return SIMB[v.tipo] || SIMB.altro;
  }
  function disegnaLista() {
    const lista = $("fm-lista"); lista.innerHTML = "";
    if (!S.voci.length) { lista.innerHTML = '<div id="fm-vuoto">Cartella vuota.</div>'; return; }
    S.voci.forEach((v, i) => {
      const d = document.createElement("div"); d.className = "fm-it" + (S.sel === i ? " sel" : ""); d.dataset.i = i; d.title = v.nome;
      d.innerHTML = `<div class="fm-th">${miniatura(v)}</div><div class="fm-nm">${esc(v.nome)}</div><div class="fm-meta">${esc(v.tipo === "cartella" ? (v.size ? v.size + " elementi" : "") : grande(v.size))} ${dataIt(v.data)}</div>` + (v.riservato ? '<span class="fm-lock" title="Nome che fa pensare a un documento riservato: nessuna anteprima ne analisi">🔒</span>' : "");
      d.onclick = () => scegli(i); d.ondblclick = () => apriVoce(i);
      lista.appendChild(d);
    });
  }
  function scegli(i) {
    const v = S.voci[i]; if (!v) return;
    if (v.tipo === "cartella") { apriVoce(i); return; }
    S.sel = i; $("fm-lista").querySelectorAll(".fm-it").forEach(e => e.classList.toggle("sel", +e.dataset.i === i));
    anteprima(v, i);
  }
  function apriVoce(i) {
    const v = S.voci[i]; if (!v) return;
    if (v.tipo === "cartella") { S.pila.push({ id: v.id, nome: v.nome }); S.q = ""; $("fm-q").value = ""; S.sel = null; carica(); }
    else scegli(i);
  }
  function chiudiPrev() { S.sel = null; $("fm-prev").classList.remove("on"); $("fm-pv").innerHTML = ""; }
  function anteprima(v, i) {
    const p = $("fm-prev"), pv = $("fm-pv"); p.classList.add("on");
    const f = fUrl(S.s, v.id), ric = v.riservato;
    pv.innerHTML = "";
    if (v.tipo === "foto" && !ric) { const im = new Image(); im.alt = v.nome; im.src = f; im.onerror = () => { im.onerror = null; im.src = mUrl(S.s, v.id); }; pv.appendChild(im); }
    else if (v.tipo === "video") pv.innerHTML = `<video src="${f}" controls preload="metadata" playsinline></video>`;
    else if (v.tipo === "audio") pv.innerHTML = '<div class="gr">♪</div>';
    else pv.innerHTML = `<div class="gr">${ric ? "🔒" : SIMB[v.tipo] || SIMB.altro}</div>`;
    $("fm-info").innerHTML = `<b>${esc(v.nome)}</b>${esc(v.tipo)}${v.size ? " · " + grande(v.size) : ""}${v.data ? " · " + dataIt(v.data) : ""}<br>${esc(NOMI_S[S.s])} · ${esc(S.pila.slice(1).map(x => x.nome).join(" / ") || "radice")}`;
    const az = $("fm-az"); az.innerHTML = "";
    const bt = (txt, fn, cls) => { const b = document.createElement("button"); b.className = "fm-b " + (cls || ""); b.textContent = txt; b.onclick = fn; az.appendChild(b); };
    if (v.tipo === "audio" || v.tipo === "video") bt("▶ Nel player", () => nelPlayer(i));
    bt("↗ Apri", () => window.open(f, "_blank", "noopener"));
    bt("⬇ Scarica", () => window.open(fUrl(S.s, v.id, "&scarica=1"), "_blank", "noopener"));
    if (v.tipo === "foto" && !ric && S.s !== "jellyfin") bt("✦ Descrivi con Alisa", () => analizza(v), "on");
    $("fm-ris").textContent = "";
    window._fmPrec = i;
  }
  function nelPlayer(i) {
    if (!window.AlisaPlayer) return;
    const v = S.voci[i], tipo = v.tipo;
    const stessi = S.voci.map((x, k) => [x, k]).filter(([x]) => x.tipo === tipo);
    const items = stessi.map(([x]) => ({ s: S.s, id: x.id, nome: x.nome.replace(/\.[a-z0-9]{2,4}$/i, ""), tipo: x.tipo, sub: x.extra || NOMI_S[S.s] }));
    AlisaPlayer.coda(items, stessi.findIndex(([, k]) => k === i));
    const vd = $("fm-pv").querySelector("video"); if (vd) vd.pause();
  }
  // L'analisi della foto la fa il server con il modello locale (mai cloud); qui si chiede e si mostra la risposta.
  async function analizza(v) {
    const out = $("fm-ris"); out.textContent = "Alisa guarda la foto con il modello locale…";
    try {
      const r = await fetch("/api/media/analizza?" + Q() + "&s=" + S.s + "&id=" + encodeURIComponent(v.id), { method: "POST" });
      const j = await r.json().catch(() => ({}));
      out.textContent = r.ok ? (j.testo || "Nessuna descrizione.") : (j.detail || "Non riesco ad analizzarla.");
    } catch (e) { out.textContent = "Non riesco ad analizzarla: " + (e.message || e); }
  }

  // ------------------------------------------------------------ collegamenti Immich / Jellyfin
  async function azioneSet(s, a) {
    const st = $(s === "immich" ? "fm-ist" : "fm-jst");
    const campi = s === "immich" ? { url: $("fm-iu").value.trim(), key: $("fm-ik").value.trim() } : { url: $("fm-ju").value.trim(), key: $("fm-jk").value.trim(), utente: $("fm-jn").value.trim() };
    try {
      if (a === "prova") { st.textContent = "Provo…"; const r = await (await fetch("/api/media/prova?" + Q() + "&s=" + s)).json(); st.textContent = r.msg; return; }
      const corpo = a === "togli" ? { [s]: { rimuovi: true } } : { [s]: campi };
      const r = await fetch("/api/media/config?" + Q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
      if (a === "togli") { $(s === "immich" ? "fm-iu" : "fm-ju").value = ""; }
      $(s === "immich" ? "fm-ik" : "fm-jk").value = "";
      await stato(); disegnaSorgenti(); st.textContent = a === "togli" ? "Scollegato." : "Salvato. Premi Prova per controllare.";
    } catch (e) { st.textContent = "Errore: " + (e.message || e); }
  }
  root.querySelectorAll("#fm-set button[data-a]").forEach(b => b.onclick = () => azioneSet(b.dataset.s, b.dataset.a));
  $("fm-cfg").onclick = () => { const on = $("fm-set").classList.toggle("on"); $("fm-cfg").classList.toggle("on", on); if (on) { const st = S.stato || {}; $("fm-iu").value = st.immich_url || ""; $("fm-ju").value = st.jellyfin_url || ""; $("fm-jn").value = st.jellyfin_utente || ""; $("fm-ik").placeholder = st.immich ? "Chiave salvata (lascia vuoto per tenerla)" : "Chiave API (Impostazioni di Immich → Chiavi API)"; $("fm-jk").placeholder = st.jellyfin ? "Chiave salvata (lascia vuoto per tenerla)" : "Chiave API (Pannello → Chiavi API)"; } };

  $("fm-vista").onclick = () => { S.vista = S.vista === "griglia" ? "elenco" : "griglia"; lset("fm.vista", S.vista); $("fm-lista").className = S.vista === "griglia" ? "griglia" : "elenco"; };
  let tq = 0; $("fm-q").addEventListener("input", () => { clearTimeout(tq); tq = setTimeout(() => { S.q = $("fm-q").value.trim(); carica(); }, 350); });
  $("fm-x").onclick = chiudi;
  addEventListener("keydown", e => {
    if (!root.classList.contains("on")) return;
    if (e.key === "Escape") { chiudi(); e.stopPropagation(); return; }
    if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && S.sel != null && !/INPUT|TEXTAREA/.test((document.activeElement || {}).tagName || "")) {
      let k = S.sel + (e.key === "ArrowRight" ? 1 : -1); while (S.voci[k] && S.voci[k].tipo === "cartella") k += e.key === "ArrowRight" ? 1 : -1;
      if (S.voci[k]) scegli(k);
    }
  }, true);

  async function apri(o) {
    o = o || {}; root.classList.add("on");
    await stato(); disegnaSorgenti();
    if (o.s && sorgenti().includes(o.s)) S.s = o.s;
    const segmenti = (o.p || "").split("/").filter(Boolean);
    S.pila = [{ id: "", nome: NOMI_S[S.s] }]; let acc = "";
    if (S.s === "nas") segmenti.forEach(sg => { acc += (acc ? "/" : "") + sg; S.pila.push({ id: acc, nome: sg }); });
    S.q = ""; $("fm-q").value = ""; disegnaSorgenti();
    await carica();
    if (o.sel) { const i = S.voci.findIndex(v => v.id === o.sel); if (i >= 0) { scegli(i); const e = $("fm-lista").querySelector(`.fm-it[data-i="${i}"]`); if (e) e.scrollIntoView({ block: "center" }); } }
  }
  function chiudi() { root.classList.remove("on"); const v = $("fm-pv").querySelector("video"); if (v) v.pause(); $("fm-pv").innerHTML = ""; }
  // Dal Cervello: percorso (assoluto nel container o relativo) -> cartella e file nel file manager
  async function apriFile(percorso) {
    try { const r = await fetch("/api/media/dove?" + Q() + "&p=" + encodeURIComponent(percorso)); if (!r.ok) throw 0; const d = await r.json(); apri({ s: "nas", p: d.cartella, sel: d.id }); }
    catch (_) { apri({ s: "nas" }); }
  }
  addEventListener("pagehide", chiudi);
  // ------------------------------------------------------------ Impostazioni -> Media
  const $i = (c, id) => c.querySelector("#" + id);
  window.impMediaPag = async function (c) {
    const st = await stato(), P = window.AlisaPlayer ? AlisaPlayer.pref : { get: () => "", set: () => {} };
    const form = (s, tit, hint, extra) => `<fieldset class="mi-f" data-s="${s}"><legend>${tit}</legend><input data-k="url" placeholder="http://indirizzo-del-server:${s === "immich" ? "2283" : "8096"}" value="${esc(st[s + "_url"] || "")}">
      <input data-k="key" type="password" autocomplete="off" placeholder="${st[s] ? "Chiave salvata (lascia vuoto per tenerla)" : "Chiave API"}">${extra || ""}<small>${hint}</small>
      <div><button class="fm-b" data-a="salva">Salva</button> <button class="fm-b" data-a="prova">Prova</button> <button class="fm-b" data-a="togli">Scollega</button> <span class="mi-st">${st[s] ? "Collegato." : "Non collegato."}</span></div></fieldset>`;
    const pref = st.preferiti || [];
    c.innerHTML = `<div class="mi-p"><h3>🎵 Media: player, radio, file</h3>
      <div class="avhelp">Il player sta in basso a destra (icona a forma di nota). Il file manager si apre dal player (icona cartella) o dal Cervello. Le foto non lasciano mai casa: la descrizione con Alisa usa solo il modello locale. Il NAS e' in sola lettura.</div>
      <h4>Player</h4>
      <label class="mi-r"><input type="checkbox" id="mi-on" ${P.get("nascosto") === "1" ? "" : "checked"}> Mostra il player</label>
      <label class="mi-r">Posizione <select id="mi-lato"><option value="dx">in basso a destra</option><option value="sx">in basso a sinistra</option></select></label>
      <label class="mi-r">Volume predefinito <input type="range" id="mi-vol" min="0" max="100" value="${esc(P.get("vol"))}"></label>
      <div><button class="fm-b" id="mi-apri">Apri il player</button> <button class="fm-b" id="mi-fm">Apri il file manager</button></div>
      <h4>NAS</h4><div class="avhelp">${st.nas ? "Collegato (sola lettura): si sfoglia dal file manager." : "Non collegato: serve l'archivio attivo o <code>nas.radici</code> in configurazione."}</div>
      <h4>Radio preferite</h4><div id="mi-pref">${pref.length ? pref.map(p => `<div class="mi-rr" data-id="${esc(p.id)}"><span>${esc(p.nome)} <small>${esc(p.paese || "")}</small></span><button class="fm-b" data-a="play">▶</button><button class="fm-b" data-a="del">✕</button></div>`).join("") : '<div class="avhelp">Nessuna. Apri il player, scheda «Cerca radio», e tocca la stella.</div>'}</div>
      <h4>Servizi di casa (facoltativi)</h4>
      ${form("immich", "Immich (foto)", "Chiave: Immich → Impostazioni → Chiavi API, permessi asset.read e album.read. La chiave resta sul server di Alisa.")}
      ${form("jellyfin", "Jellyfin (musica, film, serie)", "Chiave: Jellyfin → Pannello → Chiavi API. I film mkv/hevc possono non partire nel browser.", '<input data-k="utente" placeholder="Utente Jellyfin (facoltativo)" value="' + esc(st.jellyfin_utente || "") + '">')}
      <div class="avhelp">Spotify, YouTube e Apple Music non sono collegati: servirebbero le loro API ufficiali (fase 2, su tua conferma).</div></div>`;
    $i(c, "mi-lato").value = P.get("lato");
    $i(c, "mi-on").onchange = e => { P.set("nascosto", e.target.checked ? "0" : "1"); };
    $i(c, "mi-lato").onchange = e => P.set("lato", e.target.value);
    $i(c, "mi-vol").onchange = e => P.set("vol", e.target.value);
    $i(c, "mi-apri").onclick = () => { if (window.AlisaPlayer) AlisaPlayer.mostra(); $i(c, "mi-on").checked = true; };
    $i(c, "mi-fm").onclick = () => apri();
    c.querySelectorAll("#mi-pref .mi-rr button").forEach(b => b.onclick = async () => {
      const id = b.closest(".mi-rr").dataset.id, r = pref.find(x => x.id === id);
      if (b.dataset.a === "play" && window.AlisaPlayer) AlisaPlayer.radio(r);
      else { await fetch("/api/media/radio/pref?" + Q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "del", id }) }); window.impMediaPag(c); } });
    c.querySelectorAll("fieldset.mi-f").forEach(f => f.querySelectorAll("button[data-a]").forEach(b => b.onclick = async () => {
      const s = f.dataset.s, a = b.dataset.a, out = f.querySelector(".mi-st"), v = {};
      f.querySelectorAll("input[data-k]").forEach(i => { v[i.dataset.k] = i.value.trim(); });
      out.textContent = "…";
      try {
        if (a === "prova") { const r = await (await fetch("/api/media/prova?" + Q() + "&s=" + s)).json(); out.textContent = r.msg; return; }
        const r = await fetch("/api/media/config?" + Q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ [s]: a === "togli" ? { rimuovi: true } : v }) });
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
        await stato(); out.textContent = a === "togli" ? "Scollegato." : "Salvato. Premi Prova.";
        if (a === "togli") f.querySelectorAll("input").forEach(i => { i.value = ""; });
      } catch (e) { out.textContent = "Errore: " + (e.message || e); }
    }));
  };
  const css2 = document.createElement("style");
  css2.textContent = `.mi-p h4 { margin: 16px 0 6px; font: 700 11px var(--mono, monospace); letter-spacing: .14em; color: var(--c, #4fd8ff); } .mi-r { display: flex; align-items: center; gap: 10px; margin: 6px 0; font-size: 12px; }
  .mi-f { border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 10px; padding: 8px 10px; margin: 8px 0; display: flex; flex-direction: column; gap: 6px; max-width: 520px; } .mi-f legend { padding: 0 6px; color: var(--c, #4fd8ff); font-weight: 700; }
  .mi-f input, .mi-p select { padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: #04101a; color: inherit; font: 12px var(--mono, monospace); } .mi-f small { opacity: .6; line-height: 1.4; } .mi-st { font-size: 11px; opacity: .8; margin-left: 6px; }
  .mi-rr { display: flex; align-items: center; gap: 6px; padding: 4px 0; max-width: 520px; } .mi-rr span { flex: 1; font-size: 12px; } .mi-p .fm-b { padding: 5px 9px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: none; color: inherit; cursor: pointer; font-size: 11px; }`;
  document.head.appendChild(css2);

  window.FileManager = { apri, apriFile, chiudi };
})();
