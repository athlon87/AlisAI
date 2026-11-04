/* ======================= Player di Alisa: audio/video/radio, piccolo, in basso a destra, comprimibile =======================
   Caricato da index.html (usa authQ, store). Backend: alisai/media.py (/api/media/*). File manager: filemanager.js.
   Regole: niente rete finche' non si preme play; si ferma da solo alla chiusura dell'interfaccia; in `mini` resta nascosto (solo un tasto
   minuscolo se sta suonando); non copre la barra messaggi: si ancora sopra #dock e si sposta se c'e' un pannello a destra. */
(function () {
  if (window.AlisaPlayer) return;
  const Q = () => (typeof authQ === "function" ? authQ() : "token=" + encodeURIComponent((window.store && store.get("token")) || ""));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const lget = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : v; } catch (_) { return d; } };
  const lset = (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} };
  const fmt = t => { if (!isFinite(t) || t < 0) return "0:00"; const m = Math.floor(t / 60), s = Math.floor(t % 60); return m + ":" + String(s).padStart(2, "0"); };
  const url = (s, id, extra) => "/api/media/file?" + Q() + "&s=" + encodeURIComponent(s) + "&id=" + encodeURIComponent(id) + (extra || "");

  const css = document.createElement("style");
  css.textContent = `
  #mp { position: fixed; z-index: 19; right: 14px; bottom: 96px; font: 12px var(--mono, monospace); color: var(--text, #cfe9f5); display: none; }
  #mp.on { display: block; }
  #mp-fab { width: 40px; height: 40px; border-radius: 50%; border: 1px solid var(--line, rgba(79,216,255,.35)); background: rgba(5, 14, 23, .92); color: var(--c, #4fd8ff); cursor: pointer; display: grid; place-items: center; padding: 0; box-shadow: 0 2px 12px rgba(0,0,0,.45); }
  #mp-fab:hover { border-color: var(--c, #4fd8ff); } #mp-fab svg { width: 19px; height: 19px; }
  #mp.playing #mp-fab { border-color: var(--c, #4fd8ff); box-shadow: 0 0 0 0 rgba(var(--c-rgb, 79,216,255), .5); animation: mp-puls 2s infinite; }
  @keyframes mp-puls { 70% { box-shadow: 0 0 0 9px rgba(var(--c-rgb, 79,216,255), 0); } 100% { box-shadow: 0 0 0 0 rgba(var(--c-rgb, 79,216,255), 0); } }
  #mp-card { display: none; width: min(310px, calc(100vw - 28px)); box-sizing: border-box; border: 1px solid var(--line, rgba(79,216,255,.35)); border-radius: 12px; background: rgba(5, 14, 23, .96); box-shadow: 0 4px 20px rgba(0,0,0,.5); overflow: hidden; }
  #mp.open #mp-card { display: block; } #mp.open #mp-fab { display: none; }
  #mp-vid { display: none; width: 100%; max-height: 170px; background: #000; } #mp.video #mp-vid { display: block; }
  #mp-top { display: flex; align-items: center; gap: 6px; padding: 8px 8px 4px 10px; }
  #mp-tit { flex: 1; min-width: 0; } #mp-tit b { display: block; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--c, #4fd8ff); }
  #mp-tit span { display: block; font-size: 10px; opacity: .65; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .mp-b { width: 30px; height: 30px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: none; color: inherit; cursor: pointer; display: grid; place-items: center; padding: 0; flex: none; }
  .mp-b:hover { border-color: var(--c, #4fd8ff); color: var(--c, #4fd8ff); } .mp-b svg { width: 15px; height: 15px; } .mp-b.on { color: var(--c, #4fd8ff); border-color: var(--c, #4fd8ff); }
  #mp-play { width: 34px; height: 34px; border-radius: 50%; background: rgba(var(--c-rgb, 79,216,255), .16); }
  #mp-seekrow { display: flex; align-items: center; gap: 6px; padding: 0 10px 8px; font-size: 10px; opacity: .85; }
  #mp-seekrow input[type=range] { flex: 1; min-width: 0; accent-color: var(--c, #4fd8ff); height: 14px; } #mp.live #mp-seek, #mp.live #mp-t, #mp.live #mp-d { display: none; } #mp-live { display: none; color: #ff6b7a; letter-spacing: .15em; font-weight: 700; } #mp.live #mp-live { display: inline; }
  #mp-vol { width: 64px !important; flex: none !important; }
  #mp-list { display: none; position: absolute; right: 0; bottom: calc(100% + 8px); width: min(340px, calc(100vw - 28px)); max-height: min(60vh, 420px); flex-direction: column; border: 1px solid var(--line, rgba(79,216,255,.35)); border-radius: 12px; background: rgba(5, 14, 23, .98); box-shadow: 0 4px 20px rgba(0,0,0,.5); overflow: hidden; }
  #mp.list #mp-list { display: flex; }
  #mp-tabs { display: flex; border-bottom: 1px solid var(--line, rgba(79,216,255,.3)); } #mp-tabs button { flex: 1; padding: 8px 4px; background: none; border: 0; color: inherit; font: 700 10px var(--mono, monospace); letter-spacing: .12em; cursor: pointer; opacity: .6; }
  #mp-tabs button.on { opacity: 1; color: var(--c, #4fd8ff); box-shadow: inset 0 -2px var(--c, #4fd8ff); }
  #mp-ricerca { display: flex; gap: 5px; padding: 8px; } #mp-ricerca input, #mp-ricerca select { min-width: 0; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: #04101a; color: inherit; font: 11px var(--mono, monospace); } #mp-ricerca input { flex: 1; }
  #mp-elenco { overflow-y: auto; padding: 0 6px 8px; min-height: 60px; }
  .mp-r { display: flex; align-items: center; gap: 8px; padding: 6px; border-radius: 8px; cursor: pointer; } .mp-r:hover { background: rgba(var(--c-rgb, 79,216,255), .1); }
  .mp-r img, .mp-r .lg { width: 30px; height: 30px; border-radius: 6px; object-fit: cover; flex: none; background: #0a1a28; } .mp-r .nm { flex: 1; min-width: 0; } .mp-r .nm b { display: block; font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } .mp-r .nm span { font-size: 9px; opacity: .6; }
  .mp-r .st { background: none; border: 0; color: inherit; cursor: pointer; font-size: 16px; opacity: .55; padding: 2px 4px; } .mp-r .st.on { color: #ffd24f; opacity: 1; }
  .mp-vuoto { padding: 14px 10px; opacity: .6; font-size: 11px; text-align: center; }
  #mp-msg { padding: 0 10px 8px; font-size: 10px; color: #ff9aa5; display: none; }
  #mp-msg.on { display: block; }
  #mp.nascosto { display: none !important; }
  body.mini #mp-card, body.mini #mp-list { display: none !important; } body.mini #mp.open #mp-fab { display: grid; }
  body.mini #mp-fab { width: 28px; height: 28px; opacity: .8; } body.mini #mp-fab svg { width: 14px; height: 14px; } body.mini #mp:not(.playing) { display: none; }
  @media (max-width: 520px) { #mp-vol { display: none; } }
  `;
  document.head.appendChild(css);

  const ic = {
    nota: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/></svg>',
    play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>',
    pausa: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg>',
    prec: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 5h2v14H6zM20 5v14L9 12z"/></svg>',
    succ: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M16 5h2v14h-2zM4 5v14l11-7z"/></svg>',
    lista: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
    giu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 12h14"/></svg>',
    cart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  };

  const root = document.createElement("div");
  root.id = "mp";
  root.innerHTML = `
    <div id="mp-list">
      <div id="mp-tabs"><button data-t="pref" class="on">PREFERITE</button><button data-t="cerca">CERCA RADIO</button></div>
      <div id="mp-ricerca" style="display:none"><input id="mp-q" placeholder="Nome radio o genere…"><select id="mp-paese"><option value="IT">Italia</option><option value="">Tutto il mondo</option></select></div>
      <div id="mp-elenco"></div>
    </div>
    <button id="mp-fab" title="Player">${ic.nota}</button>
    <div id="mp-card">
      <video id="mp-vid" playsinline preload="none"></video>
      <div id="mp-top">
        <div id="mp-tit"><b id="mp-nome">Player</b><span id="mp-sub">Scegli una radio o un brano</span></div>
        <button class="mp-b" id="mp-prec" title="Precedente">${ic.prec}</button>
        <button class="mp-b" id="mp-play" title="Play / pausa">${ic.play}</button>
        <button class="mp-b" id="mp-succ" title="Successivo">${ic.succ}</button>
      </div>
      <div id="mp-seekrow"><span id="mp-live">● DIRETTA</span><span id="mp-t">0:00</span><input type="range" id="mp-seek" min="0" max="1000" value="0"><span id="mp-d">0:00</span>
        <input type="range" id="mp-vol" min="0" max="100" value="80" title="Volume">
        <button class="mp-b" id="mp-ls" title="Radio e preferite">${ic.lista}</button><button class="mp-b" id="mp-fm" title="Sfoglia i file (foto, musica, video)">${ic.cart}</button><button class="mp-b" id="mp-min" title="Riduci a icona">${ic.giu}</button></div>
      <div id="mp-msg"></div>
    </div>`;
  document.body.appendChild(root);
  const $ = id => root.querySelector("#" + id);
  const el = { vid: $("mp-vid"), nome: $("mp-nome"), sub: $("mp-sub"), play: $("mp-play"), seek: $("mp-seek"), t: $("mp-t"), d: $("mp-d"), vol: $("mp-vol"), msg: $("mp-msg"), elenco: $("mp-elenco"), q: $("mp-q"), paese: $("mp-paese") };
  el.vid.volume = Math.max(0, Math.min(1, (parseInt(lget("mp.vol", "80"), 10) || 0) / 100)); el.vol.value = Math.round(el.vid.volume * 100);

  let cur = null, coda = [], idx = -1, tab = "pref", stato = { preferiti: [] }, trascina = false;

  // ------------------------------------------------------------ posizione: sopra la barra messaggi, a destra
  function posiziona() {
    const dock = document.getElementById("dock"), r = dock && dock.getBoundingClientRect();
    const vis = r && r.height > 0 && r.top < innerHeight && r.top > innerHeight * 0.4;   // in `mini` la barra sta in alto: il player resta in basso a destra
    root.style.bottom = (vis ? Math.max(14, innerHeight - r.top + 8) : (document.body.classList.contains("mini") ? 28 : 14)) + "px";
    const b = document.body;
    let dx = 14;
    const tk = document.getElementById("tk-dock");   // pannello Toolkit a destra
    if (tk && tk.classList.contains("on") && tk.classList.contains("dx") && tk.getBoundingClientRect().width) dx = innerWidth - tk.getBoundingClientRect().left + 8;
    if (lget("mp.lato", "dx") === "sx") { root.style.left = "14px"; root.style.right = "auto"; } else { root.style.left = "auto"; root.style.right = dx + "px"; }
    root.classList.toggle("nascosto", lget("mp.nascosto", "0") === "1");
  }
  addEventListener("resize", posiziona);
  try { const d = document.getElementById("dock"); if (d && window.ResizeObserver) new ResizeObserver(posiziona).observe(d); new MutationObserver(posiziona).observe(document.body, { attributes: true, attributeFilter: ["class"] }); } catch (_) {}
  setInterval(() => { if (root.classList.contains("on")) posiziona(); }, 1500);

  function mostra(aperto) { root.classList.add("on"); root.classList.toggle("open", !!aperto); if (!aperto) root.classList.remove("list"); posiziona(); }
  function errore(t) { el.msg.textContent = t || ""; el.msg.classList.toggle("on", !!t); }
  function aggiorna() {
    const suona = !!cur && !el.vid.paused && !el.vid.ended;
    root.classList.toggle("playing", suona);
    el.play.innerHTML = suona ? ic.pausa : ic.play;
    root.classList.toggle("video", !!cur && cur.tipo === "video");
    root.classList.toggle("live", !!cur && !!cur.radio);
    el.nome.textContent = cur ? cur.nome : "Player";
    el.sub.textContent = cur ? (cur.radio ? "Radio · " + (cur.paese || "online") : (cur.sub || ({ nas: "NAS", immich: "Immich", jellyfin: "Jellyfin" }[cur.s] || ""))) : "Scegli una radio o un brano";
    $("mp-prec").style.display = $("mp-succ").style.display = coda.length > 1 ? "" : "none";
    try { if ("mediaSession" in navigator && cur) navigator.mediaSession.metadata = new MediaMetadata({ title: cur.nome, artist: cur.radio ? "Radio" : (cur.sub || "AlisAI") }); } catch (_) {}
  }

  // ------------------------------------------------------------ riproduzione
  function sorgente(it) {
    if (it.radio) {
      const misto = location.protocol === "https:" && /^http:/i.test(it.url || "");
      return misto ? "/api/media/radio/flusso?" + Q() + "&id=" + encodeURIComponent(it.id) : it.url;
    }
    return url(it.s || "nas", it.id);
  }
  function suona(it, nuovaCoda, i) {
    if (!it) return;
    errore("");
    cur = it;
    if (nuovaCoda) { coda = nuovaCoda; idx = i == null ? coda.indexOf(it) : i; } else if (!coda.includes(it)) { coda = [it]; idx = 0; }
    el.vid.src = sorgente(it);
    el.vid.load();
    const p = el.vid.play();
    if (p && p.catch) p.catch(e => { if (e && e.name === "NotAllowedError") errore("Il browser ha bloccato l'avvio: premi play."); });
    mostra(true); aggiorna();
    try { fetch("/api/media/ultima?" + Q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ s: it.s, id: it.id, nome: it.nome, tipo: it.tipo, radio: !!it.radio }) }); } catch (_) {}
  }
  function ferma() { try { el.vid.pause(); el.vid.removeAttribute("src"); el.vid.load(); } catch (_) {} cur = null; coda = []; idx = -1; el.seek.value = 0; el.t.textContent = el.d.textContent = "0:00"; aggiorna(); }
  function togli() { if (cur) { if (el.vid.paused) el.vid.play().catch(() => {}); else el.vid.pause(); } }
  function vai(d) { if (coda.length < 2) return; idx = (idx + d + coda.length) % coda.length; suona(coda[idx], null); }

  el.vid.addEventListener("play", aggiorna); el.vid.addEventListener("pause", aggiorna);
  el.vid.addEventListener("ended", () => { if (coda.length > 1 && idx < coda.length - 1) vai(1); else aggiorna(); });
  el.vid.addEventListener("error", () => {
    if (!cur) return;
    if (cur.radio && !cur._retry && /^http:/i.test(cur.url || "")) { cur._retry = 1; el.vid.src = "/api/media/radio/flusso?" + Q() + "&id=" + encodeURIComponent(cur.id); el.vid.play().catch(() => {}); return; }
    errore(cur.radio ? "Questa radio non e' raggiungibile o il formato non e' supportato: provane un'altra." : "Non riesco a riprodurre questo file (formato non supportato dal browser?).");
    aggiorna();
  });
  el.vid.addEventListener("timeupdate", () => {
    if (cur && cur.radio) return;
    const d = el.vid.duration; el.t.textContent = fmt(el.vid.currentTime); el.d.textContent = fmt(d);
    if (!trascina && isFinite(d) && d > 0) el.seek.value = Math.round(el.vid.currentTime / d * 1000);
  });
  el.seek.addEventListener("input", () => { trascina = true; const d = el.vid.duration; if (isFinite(d)) el.t.textContent = fmt(el.seek.value / 1000 * d); });
  el.seek.addEventListener("change", () => { const d = el.vid.duration; if (isFinite(d)) el.vid.currentTime = el.seek.value / 1000 * d; trascina = false; });
  el.vol.addEventListener("input", () => { el.vid.volume = el.vol.value / 100; lset("mp.vol", el.vol.value); });
  el.play.onclick = togli; $("mp-prec").onclick = () => vai(-1); $("mp-succ").onclick = () => vai(1);
  $("mp-fab").onclick = () => mostra(true);
  $("mp-min").onclick = () => mostra(false);
  $("mp-fm").onclick = () => { if (window.FileManager) FileManager.apri(); };
  $("mp-ls").onclick = () => { root.classList.toggle("list"); if (root.classList.contains("list")) { carica(); disegna(); } };
  try { if ("mediaSession" in navigator) { navigator.mediaSession.setActionHandler("play", togli); navigator.mediaSession.setActionHandler("pause", togli); navigator.mediaSession.setActionHandler("previoustrack", () => vai(-1)); navigator.mediaSession.setActionHandler("nexttrack", () => vai(1)); } } catch (_) {}

  // ------------------------------------------------------------ radio e preferiti
  async function carica() { try { const r = await fetch("/api/media/stato?" + Q()); if (r.ok) stato = await r.json(); } catch (_) {} }
  const sono = id => (stato.preferiti || []).some(p => p.id === id);
  async function stella(st) {
    const azione = sono(st.id) ? "del" : "add";
    try { const r = await fetch("/api/media/radio/pref?" + Q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione, id: st.id, url: st.url, nome: st.nome }) }); if (r.ok) stato.preferiti = (await r.json()).preferiti; } catch (_) {}
    disegna(window._mpUltimiRisultati);
  }
  function riga(st) {
    const d = document.createElement("div"); d.className = "mp-r";
    d.innerHTML = (st.logo ? `<img loading="lazy" referrerpolicy="no-referrer" src="${esc(st.logo)}" onerror="this.style.visibility='hidden'">` : '<div class="lg"></div>') +
      `<div class="nm"><b>${esc(st.nome)}</b><span>${esc([st.paese, st.codec, st.kbps ? st.kbps + " kbps" : ""].filter(Boolean).join(" · "))}</span></div><button class="st ${sono(st.id) ? "on" : ""}" title="Preferita">★</button>`;
    d.onclick = e => { if (e.target.classList.contains("st")) { stella(st); return; } suona({ radio: true, s: "radio", id: st.id, url: st.url, nome: st.nome, paese: st.paese, tipo: "audio" }, null); };
    return d;
  }
  function disegna(ris) {
    window._mpUltimiRisultati = ris;
    const lista = tab === "pref" ? (stato.preferiti || []) : (ris || []);
    el.elenco.innerHTML = "";
    if (!lista.length) { el.elenco.innerHTML = `<div class="mp-vuoto">${tab === "pref" ? "Nessuna radio preferita. Cerca una radio e tocca la stella." : "Scrivi il nome di una radio o un genere (jazz, rock…)."}</div>`; return; }
    lista.forEach(s => el.elenco.appendChild(riga(s)));
  }
  let tCerca = 0;
  async function cercaRadio() {
    const q = el.q.value.trim();
    el.elenco.innerHTML = '<div class="mp-vuoto">Cerco su Radio Browser…</div>';
    try {
      const gen = !q || /^(jazz|rock|pop|classica|classical|news|dance|house|metal|blues|reggae|lofi|chill|rap|hiphop|country|latina|italiana)$/i.test(q);
      const r = await fetch("/api/media/radio/cerca?" + Q() + "&paese=" + el.paese.value + (gen && q ? "&tag=" + encodeURIComponent(q) : "&q=" + encodeURIComponent(q)));
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
      const j = await r.json();
      disegna(j.radio);
      if (!j.radio.length) el.elenco.innerHTML = '<div class="mp-vuoto">Nessuna radio con flusso diretto trovata (le radio solo in HLS non si sentono qui).</div>';
    } catch (e) { el.elenco.innerHTML = `<div class="mp-vuoto">Ricerca non riuscita: ${esc(e.message || e)}</div>`; }
  }
  el.q.addEventListener("input", () => { clearTimeout(tCerca); tCerca = setTimeout(cercaRadio, 500); });
  el.paese.addEventListener("change", cercaRadio);
  root.querySelectorAll("#mp-tabs button").forEach(b => b.onclick = () => {
    tab = b.dataset.t; root.querySelectorAll("#mp-tabs button").forEach(x => x.classList.toggle("on", x === b));
    $("mp-ricerca").style.display = tab === "cerca" ? "flex" : "none";
    if (tab === "cerca") { el.q.focus(); if (!window._mpUltimiRisultati) cercaRadio(); else disegna(window._mpUltimiRisultati); } else disegna();
  });

  // ------------------------------------------------------------ si ferma con l'interfaccia
  addEventListener("pagehide", () => { try { el.vid.pause(); el.vid.removeAttribute("src"); el.vid.load(); } catch (_) {} });

  // ------------------------------------------------------------ API pubblica (file manager, Alisa)
  window.AlisaPlayer = {
    suona, ferma, togli, vai,
    pausa: () => { if (cur) el.vid.pause(); },
    riprendi: () => { if (cur) el.vid.play().catch(() => {}); },
    volume: v => { el.vid.volume = Math.max(0, Math.min(1, v)); el.vol.value = Math.round(el.vid.volume * 100); lset("mp.vol", el.vol.value); },
    coda: (items, i) => suona(items[i || 0], items, i || 0),
    radio: st => suona({ radio: true, s: "radio", id: st.id, url: st.url, nome: st.nome, paese: st.paese, tipo: "audio" }, null),
    stato: () => ({ in_riproduzione: !!cur && !el.vid.paused, titolo: cur ? cur.nome : "", radio: !!(cur && cur.radio) }),
    mostra: () => { lset("mp.nascosto", "0"); mostra(true); },
    // preferenze del player (Impostazioni -> Media)
    pref: { get: k => lget("mp." + k, k === "lato" ? "dx" : k === "nascosto" ? "0" : "80"), set: (k, v) => { lset("mp." + k, String(v)); if (k === "vol") { el.vid.volume = Math.max(0, Math.min(1, v / 100)); el.vol.value = v; } posiziona(); } },
    // comandi di Alisa (strumenti metti_radio, metti_musica, controllo_player) via WebSocket: {type:"player", azione, ...}
    comando: e => {
      switch (e.azione) {
        case "radio": if (e.stazione) suona({ radio: true, s: "radio", id: e.stazione.id, url: e.stazione.url, nome: e.stazione.nome, paese: e.stazione.paese, tipo: "audio" }, null); break;
        case "coda": if (e.coda && e.coda.length) suona(e.coda[e.indice || 0], e.coda, e.indice || 0); break;
        case "pausa": if (cur) el.vid.pause(); break;
        case "riprendi": if (cur) el.vid.play().catch(() => {}); break;
        case "stop": ferma(); break;
        case "successivo": vai(1); break;
        case "precedente": vai(-1); break;
        case "volume": if (e.volume >= 0) { el.vid.volume = Math.min(1, e.volume / 100); el.vol.value = e.volume; lset("mp.vol", String(e.volume)); } break;
      }
    },
  };
  mostra(false);
  carica();
})();
