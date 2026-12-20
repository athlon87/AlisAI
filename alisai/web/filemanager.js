/* ======================= File manager di Alisa: cartelle, miniature, anteprima, selezione multipla da scaricare (anche cartelle intere, in uno zip), player; viste veloci, cestino, copia, sposta, carica (solo proprietario); NAS, Immich, Jellyfin =======================
   Caricato da index.html (usa authQ, store, add, webSend se ci sono). Backend: alisai/media.py e alisai/file_azioni.py (/api/media/*). Si apre dal player, dal Cervello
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
  const tratto = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const SEGNO = { audio: "M9 18V6l10-2v12M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0M19 16a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0", video: "M4 6h16v12H4zM10 9.5v5l4.5-2.5z", foto: "M4 5h16v14H4zM4 16l5-5 4 4 3-2 4 3M15.5 9h.01", lucchetto: "M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3" };
  const CARTELLA = '<svg viewBox="0 0 48 40" aria-hidden="true"><path fill="#c98a2c" d="M3 7a4 4 0 0 1 4-4h11l5 5h18a4 4 0 0 1 4 4v3H3z"/><path fill="#f0b95a" d="M3 14h42v19a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4z"/></svg>';
  const TINTE = { pdf: "#cf4a43", doc: "#2f6fc4", docx: "#2f6fc4", odt: "#2f6fc4", rtf: "#2f6fc4", xls: "#2b8f4c", xlsx: "#2b8f4c", ods: "#2b8f4c", csv: "#2b8f4c", ppt: "#d0682c", pptx: "#d0682c", zip: "#8a6a3f", rar: "#8a6a3f", "7z": "#8a6a3f", epub: "#7a5af0" };
  const est = n => (/\.([a-z0-9]{1,5})$/i.exec(n || "") || ["", ""])[1].toLowerCase();
  const simbolo = v => v.tipo === "cartella" ? CARTELLA : v.riservato ? tratto(SEGNO.lucchetto) : SEGNO[v.tipo] ? tratto(SEGNO[v.tipo]) : `<span class="fm-doc" style="--k:${TINTE[est(v.nome)] || "#5d6f80"}">${esc(est(v.nome).toUpperCase() || "FILE")}</span>`;
  const NOMI_S = { nas: "File di casa", immich: "Immich", jellyfin: "Jellyfin" }, TIPI = { cartella: "Cartella", audio: "Musica", video: "Video", foto: "Foto", documento: "Documento", altro: "File" };
  const VISTE = [["recenti", "Recenti", "M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18"], ["documento", "Documenti", "M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5"], ["foto", "Foto", SEGNO.foto], ["video", "Video", SEGNO.video], ["audio", "Musica", SEGNO.audio], ["grandi", "Più grandi", "M5 20V10M12 20V4M19 20v-7"]], CESTO = "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13";
  const SEGNI_S = { nas: "M4 4h16v7H4zM4 13h16v7H4zM8 7.5h.01M8 16.5h.01", immich: SEGNO.foto, jellyfin: SEGNO.video }, STELLA = "M12 4l2.5 5.2 5.5.8-4 4 1 5.700-5-2.700-5 2.700 1-5.700-4-4 5.500-.8z";
  const W = () => Q() + (typeof adminQ === "function" ? adminQ() : ""), TESTO = /\.(txt|md|csv|log|ini|ya?ml|json|xml|srt|py|js|css|html?|sh|ps1|conf)$/i;

  const css = document.createElement("style");
  css.textContent = `
  #fm { position: fixed; z-index: 82; inset: 4vh 4vw; display: none; flex-direction: column; border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 16px; background: var(--bg, #07121c); color: var(--text, #cfe9f5); font: 15px/1.4 var(--ui, system-ui); box-shadow: 0 20px 70px rgba(0,0,0,.65); overflow: hidden; container: fm / inline-size; }
  #fm.on { display: flex; } #fm button, #fm select { font: 600 14px var(--ui, system-ui); } #fm :focus-visible { outline: 2px solid var(--c, #4fd8ff); outline-offset: 1px; } #fm [hidden] { display: none !important; }
  .fm-hd { display: flex; align-items: center; gap: 6px; padding: 9px 12px; border-bottom: 1px solid var(--line, rgba(79,216,255,.2)); }
  .fm-b { min-height: 36px; padding: 0 13px; border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 10px; background: none; color: inherit; cursor: pointer; white-space: nowrap; } .fm-b:hover { background: rgba(var(--c-rgb, 79,216,255), .12); } .fm-b.on { background: rgba(var(--c-rgb, 79,216,255), .2); border-color: var(--c, #4fd8ff); } .fm-b.pieno { background: var(--c, #4fd8ff); border-color: var(--c, #4fd8ff); color: #03141d; } .fm-b:disabled { opacity: .4; cursor: default; }
  .fm-b.ic { width: 36px; padding: 8px; flex: none; } .fm-b.ic svg { display: block; width: 18px; height: 18px; } .fm-b.nudo { border-color: transparent; } .fm-b.con { display: inline-flex; align-items: center; gap: 7px; } .fm-b.con svg { width: 17px; height: 17px; } #fm select { height: 36px; padding: 0 8px; border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 10px; background: var(--bg2, #0b1a27); color: inherit; }
  #fm-crumbs { flex: 1; min-width: 90px; height: 36px; padding: 0 4px; border: 1px solid var(--line, rgba(79,216,255,.25)); border-radius: 10px; display: flex; gap: 1px; align-items: center; overflow-x: auto; white-space: nowrap; scrollbar-width: none; } #fm-crumbs button { min-height: 28px; padding: 0 8px; border: 0; border-radius: 7px; background: none; color: inherit; cursor: pointer; } #fm-crumbs button:hover { background: rgba(var(--c-rgb, 79,216,255), .14); } #fm-crumbs button:last-child { color: var(--c, #4fd8ff); } #fm-crumbs i { opacity: .45; font-style: normal; }
  #fm-q { width: 230px; min-width: 0; height: 36px; box-sizing: border-box; padding: 0 12px; border-radius: 10px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: rgba(var(--c-rgb, 79,216,255), .06); color: inherit; font: 15px var(--ui, system-ui); }
  .fm-vie { display: flex; align-items: center; gap: 6px; padding: 7px 12px; border-bottom: 1px solid var(--line, rgba(79,216,255,.14)); } .fm-sp { flex: 1; }
  .fm-body { flex: 1; min-height: 0; display: flex; position: relative; }
  #fm-lato { width: 196px; flex: none; box-sizing: border-box; padding: 10px 8px; overflow-y: auto; border-right: 1px solid var(--line, rgba(79,216,255,.16)); display: flex; flex-direction: column; gap: 1px; } #fm-lato h4 { margin: 12px 10px 4px; font-size: 13px; font-weight: 600; color: var(--muted, #8fb0c0); } #fm-lato h4:first-child { margin-top: 0; }
  #fm-lato button { display: flex; align-items: center; gap: 10px; width: 100%; min-height: 36px; padding: 0 10px; border: 0; border-radius: 9px; background: none; color: inherit; cursor: pointer; text-align: left; } #fm-lato button > span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } #fm-lato button svg { width: 18px; height: 18px; flex: none; color: var(--c, #4fd8ff); } #fm-lato button:hover { background: rgba(var(--c-rgb, 79,216,255), .1); } #fm-lato button.on { background: rgba(var(--c-rgb, 79,216,255), .2); }
  .fm-spa { margin-top: auto; padding: 14px 10px 4px; font-size: 13px; color: var(--muted, #8fb0c0); } .fm-spa i { display: block; height: 6px; margin-bottom: 6px; border-radius: 3px; background: rgba(127,127,127,.28); overflow: hidden; } .fm-spa i b { display: block; height: 100%; background: var(--c, #4fd8ff); }
  #fm-lista { flex: 1; min-width: 0; overflow-y: auto; padding: 12px; user-select: none; -webkit-user-select: none; } #fm-lista.griglia, #fm-lista.grandi { display: grid; grid-template-columns: repeat(auto-fill, minmax(116px, 1fr)); gap: 6px; align-content: start; } #fm-lista.grandi { grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 10px; }
  .fm-it { position: relative; cursor: pointer; border: 1px solid transparent; border-radius: 12px; padding: 8px; min-width: 0; -webkit-touch-callout: none; } .fm-it:hover { background: rgba(var(--c-rgb, 79,216,255), .09); } .fm-it.sel { border-color: var(--c, #4fd8ff); } .fm-it.scelto { background: rgba(var(--c-rgb, 79,216,255), .22); border-color: var(--c, #4fd8ff); } .fm-it.tagliato { opacity: .45; } #fm .sopra { outline: 2px dashed var(--c, #4fd8ff); outline-offset: -2px; background: rgba(var(--c-rgb, 79,216,255), .2); }
  .fm-th { position: relative; width: 100%; aspect-ratio: 4 / 3; border-radius: 9px; background: rgba(var(--c-rgb, 79,216,255), .07); display: grid; place-items: center; overflow: hidden; color: var(--c, #4fd8ff); } .fm-th > svg { width: 42%; max-height: 62%; } .fm-th img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; } .fm-it.car .fm-th { background: none; } .fm-it.car .fm-th > svg { width: 56%; max-height: 80%; }
  .fm-doc { display: grid; place-items: center; min-width: 46px; height: 58px; padding: 0 5px; box-sizing: border-box; border-radius: 5px 14px 5px 5px; background: var(--k); color: #fff; font: 700 13px var(--ui, system-ui); } .fm-nm { margin-top: 7px; font-size: 14px; line-height: 1.3; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; text-align: center; } .fm-meta, .fm-dv { font-size: 13px; color: var(--muted, #8fb0c0); text-align: center; } .fm-dv { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .fm-ck { position: absolute; z-index: 2; top: 12px; left: 12px; width: 26px; height: 26px; padding: 4px; border: 2px solid #fff !important; border-radius: 8px; background: rgba(4,14,22,.6); color: transparent; box-shadow: 0 1px 5px rgba(0,0,0,.5); cursor: pointer; opacity: 0; } .fm-ck svg { display: block; stroke-width: 3; } .fm-it:hover .fm-ck, .fm-ck:focus-visible, #fm.sceglie .fm-ck { opacity: 1; } .scelto .fm-ck { opacity: 1; background: var(--c, #4fd8ff); border-color: var(--c, #4fd8ff) !important; color: #03141d; }
  #fm-lista.elenco { padding-top: 0; } .fm-tit { position: sticky; top: 0; z-index: 3; display: flex; gap: 12px; padding: 0 10px 0 46px; border-bottom: 1px solid var(--line, rgba(79,216,255,.25)); background: var(--bg, #07121c); } .fm-tit button { min-height: 34px; padding: 0; border: 0; background: none; color: var(--muted, #8fb0c0); cursor: pointer; text-align: left; } .fm-tit button.on { color: var(--c, #4fd8ff); } .fm-tit [data-k=nome] { flex: 1; } .fm-c1 { width: 100px; flex: none; } .fm-c2 { width: 84px; flex: none; text-align: right !important; } .fm-c3 { width: 24%; flex: none; text-align: left !important; }
  #fm-lista.elenco .fm-it { display: flex; align-items: center; gap: 12px; min-height: 44px; padding: 3px 10px 3px 46px; border-radius: 9px; } #fm-lista.elenco .fm-ck { top: 50%; margin-top: -12px; left: 10px; width: 24px; height: 24px; opacity: 1; } #fm-lista.elenco .fm-it:not(.scelto) .fm-ck { border-color: var(--muted, #8fb0c0) !important; box-shadow: none; background: none; } #fm-lista.elenco .fm-th { width: 40px; height: 34px; aspect-ratio: auto; flex: none; } #fm-lista.elenco .fm-th > svg { width: 24px; max-height: none; } #fm-lista.elenco .fm-it.car .fm-th > svg { width: 32px; } #fm-lista.elenco .fm-doc { min-width: 32px; height: 32px; font-size: 10.5px; border-radius: 4px 9px 4px 4px; } #fm-lista.elenco .fm-nm { margin: 0; flex: 1; font-size: 15px; text-align: left; -webkit-line-clamp: 1; }
  #fm-prev { width: min(360px, 40%); flex: none; border-left: 1px solid var(--line, rgba(79,216,255,.2)); display: none; flex-direction: column; min-height: 0; overflow-y: auto; } #fm-prev.on { display: flex; } #fm-pv { flex: 1; min-height: 200px; display: grid; place-items: center; background: #02080e; overflow: hidden; color: var(--c, #4fd8ff); } #fm-pv img, #fm-pv video { max-width: 100%; max-height: 100%; object-fit: contain; } #fm-pv > svg { width: 96px; } #fm-pv iframe { width: 100%; height: 100%; min-height: 300px; border: 0; background: #fff; } #fm-pv pre { place-self: stretch; margin: 0; padding: 12px 14px; overflow: auto; font: 13px/1.5 var(--mono, monospace); white-space: pre-wrap; overflow-wrap: anywhere; color: var(--text, #cfe9f5); } #fm-pv audio { width: 92%; }
  #fm-info { padding: 12px 14px; color: var(--muted, #8fb0c0); font-size: 14px; } #fm-info b { display: block; font-size: 16px; overflow-wrap: anywhere; color: var(--text, #cfe9f5); } #fm-az { display: flex; flex-wrap: wrap; gap: 6px; padding: 0 14px 12px; } #fm-ris { padding: 0 14px 12px; line-height: 1.45; white-space: pre-wrap; } #fm-ris:empty { display: none; }
  #fm-bar { display: none; align-items: center; gap: 6px; padding: 8px 12px; border-top: 1px solid var(--c, #4fd8ff); background: rgba(var(--c-rgb, 79,216,255), .12); } #fm.sceglie #fm-bar { display: flex; } #fm-bar b { flex: 1; min-width: 0; } #fm-bar small { display: block; font-weight: 400; font-size: 13.5px; }
  #fm-sta { display: flex; align-items: center; gap: 12px; min-height: 32px; padding: 0 12px; border-top: 1px solid var(--line, rgba(79,216,255,.14)); font-size: 13.5px; color: var(--muted, #8fb0c0); } #fm.sceglie #fm-sta { display: none; } #fm-sta span { flex: 1; } #fm-sta button { min-height: 28px; padding: 0 10px; } #fm-sta i { width: 140px; height: 6px; border-radius: 3px; background: rgba(127,127,127,.28); overflow: hidden; } #fm-sta i b { display: block; height: 100%; background: var(--c, #4fd8ff); }
  #fm-vuoto { padding: 48px 10px; text-align: center; color: var(--muted, #8fb0c0); grid-column: 1 / -1; } #fm-set { display: none; padding: 12px; border-bottom: 1px solid var(--line, rgba(79,216,255,.3)); gap: 12px; flex-wrap: wrap; overflow: auto; } #fm-set.on { display: flex; } #fm-set fieldset { border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 12px; padding: 10px 12px; flex: 1; min-width: 240px; display: flex; flex-direction: column; gap: 7px; } #fm-set legend { padding: 0 6px; color: var(--c, #4fd8ff); font-weight: 700; }
  #fm-set input, #fm-dl input { height: 38px; padding: 0 10px; border-radius: 10px; border: 1px solid var(--line, rgba(79,216,255,.3)); background: rgba(var(--c-rgb, 79,216,255), .06); color: inherit; font: 15px var(--ui, system-ui); min-width: 0; } #fm-set small { color: var(--muted, #8fb0c0); font-size: 13.5px; } #fm-set .st { min-height: 1.2em; }
  #fm-mn { position: absolute; z-index: 20; display: none; min-width: 214px; max-height: 90%; overflow-y: auto; padding: 5px; border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 12px; background: var(--bg2, #0b1a27); box-shadow: 0 12px 40px rgba(0,0,0,.6); } #fm-mn.si { display: block; } #fm-mn button { display: block; width: 100%; min-height: 34px; padding: 0 12px; border: 0; border-radius: 8px; background: none; color: inherit; text-align: left; cursor: pointer; } #fm-mn button:hover, #fm-mn button:focus-visible { background: rgba(var(--c-rgb, 79,216,255), .18); outline: 0; } #fm-mn hr { margin: 4px 8px; border: 0; border-top: 1px solid var(--line, rgba(79,216,255,.2)); }
  #fm-dl { position: absolute; inset: 0; z-index: 30; display: none; place-items: center; padding: 16px; background: rgba(2,8,14,.66); } #fm-dl.si { display: grid; } #fm-dl form { width: min(400px, 100%); box-sizing: border-box; padding: 18px; border: 1px solid var(--line, rgba(79,216,255,.3)); border-radius: 14px; background: var(--bg2, #0b1a27); display: flex; flex-direction: column; gap: 12px; } #fm-dl b { font-size: 17px; overflow-wrap: anywhere; } #fm-dl div { display: flex; justify-content: flex-end; gap: 8px; }
  #fm-giu { position: absolute; inset: 0; z-index: 15; display: none; place-items: center; border: 3px dashed var(--c, #4fd8ff); border-radius: 14px; background: rgba(4,14,22,.8); font-size: 19px; font-weight: 600; pointer-events: none; text-align: center; } #fm.arriva #fm-giu { display: grid; } #fm-men { display: none; }
  @container fm (max-width: 860px) { .fm-c3 { display: none; } #fm-q { width: 160px; } #fm-prev.on { position: absolute; inset: 0 0 0 auto; z-index: 5; width: min(360px, 88%); background: var(--bg, #07121c); } .fm-b.con span { display: none; } .fm-b.con { width: 36px; padding: 8px; } }
  @container fm (max-width: 680px) { #fm-men { display: block; } #fm-lato { position: absolute; inset: 0 auto 0 0; z-index: 12; width: min(250px, 80%); background: var(--bg, #07121c); box-shadow: 10px 0 40px rgba(0,0,0,.6); transform: translateX(-110%); visibility: hidden; transition: transform .18s, visibility .18s; } #fm.lato #fm-lato { transform: none; visibility: visible; } #fm-lato button { min-height: 44px; } .fm-hd { flex-wrap: wrap; } #fm-crumbs { order: 8; flex: 1 1 100%; height: 40px; box-sizing: border-box; } #fm-q { flex: 1; font-size: 16px; height: 42px; } #fm-su, #fm-av { display: none; } .fm-vie { overflow-x: auto; scrollbar-width: none; } #fm-bar { flex-wrap: wrap; padding-right: 58px; } #fm-bar b { flex: 1 1 calc(100% - 60px); order: -2; } #fm-no { order: -1; }
    .fm-b.ic, .fm-b.con { width: 42px; min-height: 42px; padding: 11px; } #fm-prev.on { inset: 0; width: auto; border: 0; } .fm-ck { width: 30px; height: 30px; } #fm-lista { padding: 8px; } #fm-lista.griglia { grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 4px; } #fm-lista.grandi { grid-template-columns: repeat(2, 1fr); } .fm-c1 { display: none; } #fm-mn button { min-height: 42px; } }
  @media (max-width: 760px), (max-width: 1000px) and (max-height: 500px), (max-width: 1100px) and (max-height: 650px) and (pointer: coarse) { #fm { inset: 0; border-radius: 0; border: 0; padding-top: env(safe-area-inset-top, 0px); padding-bottom: env(safe-area-inset-bottom, 0px); } }
  @media (prefers-reduced-motion: reduce) { #fm-lato { transition: none !important; } }
  #fm.dentro { position: absolute; inset: 0; z-index: 0; border: 0; border-radius: 0; box-shadow: none; } #fm.dentro #fm-x { display: none; }   /* in una finestra del desktop */
  body.mini #fm { display: none !important; }`;
  document.head.appendChild(css);

  const root = document.createElement("div"), ic = (id, n, d, cl = "") => `<button type="button" class="fm-b ic ${cl}" id="${id}" title="${n}" aria-label="${n}">${tratto(d)}</button>`, con = (id, n, d, cl = "") => `<button type="button" class="fm-b con ${cl}" id="${id}" title="${n}" aria-label="${n}">${tratto(d)}<span>${n}</span></button>`;
  root.id = "fm"; root.setAttribute("role", "dialog"); root.setAttribute("aria-label", "File e foto");
  root.innerHTML = `
    <div class="fm-hd">${ic("fm-men", "Luoghi", "M4 7h16M4 12h16M4 17h16", "nudo")}${ic("fm-ind", "Indietro", "M15 5l-7 7 7 7", "nudo")}${ic("fm-av", "Avanti", "M9 5l7 7-7 7", "nudo")}${ic("fm-su", "Cartella sopra", "M12 19V6M6 12l6-6 6 6", "nudo")}<div id="fm-crumbs"></div>
      <input id="fm-q" type="search" placeholder="Cerca ovunque" aria-label="Cerca ovunque" autocomplete="off">${ic("fm-x", "Chiudi", "M6 6l12 12M18 6 6 18", "nudo")}</div>
    <div id="fm-set">
      <fieldset><legend>Immich (foto)</legend><input id="fm-iu" placeholder="http://indirizzo-del-server:2283"><input id="fm-ik" type="password" placeholder="Chiave API (Impostazioni di Immich → Chiavi API)" autocomplete="off">
        <small>Permessi minimi: asset.read, asset.download, album.read. La chiave resta sul server di Alisa. Le foto restano in casa.</small><div><button class="fm-b" data-s="immich" data-a="salva">Salva</button> <button class="fm-b" data-s="immich" data-a="prova">Prova</button> <button class="fm-b" data-s="immich" data-a="togli">Scollega</button></div><div class="st" id="fm-ist"></div></fieldset>
      <fieldset><legend>Jellyfin (musica, film, serie)</legend><input id="fm-ju" placeholder="http://indirizzo-del-server:8096"><input id="fm-jk" type="password" placeholder="Chiave API (Pannello → Chiavi API)" autocomplete="off"><input id="fm-jn" placeholder="Utente Jellyfin (facoltativo)">
        <small>I film in formati che il browser non legge (mkv/hevc) possono non partire: musica e mp4 vanno bene.</small><div><button class="fm-b" data-s="jellyfin" data-a="salva">Salva</button> <button class="fm-b" data-s="jellyfin" data-a="prova">Prova</button> <button class="fm-b" data-s="jellyfin" data-a="togli">Scollega</button></div><div class="st" id="fm-jst"></div></fieldset>
    </div>
    <div class="fm-vie">${con("fm-nu", "Nuova cartella", "M3 6h7l2 3h9v10H3zM12 12v5M9.500 14.500h5")}${con("fm-ca", "Carica", "M12 16V5M7 10l5-5 5 5M5 19h14")}${con("fm-in", "Incolla", "M8 4h8v4H8zM8 6H5v14h14V6h-3")}${con("fm-vu", "Svuota cestino", CESTO)}<span class="fm-sp"></span><button type="button" class="fm-b" id="fm-sc">Seleziona</button><select id="fm-ord" aria-label="Ordina per"><option value="nome">Nome</option><option value="data">Data</option><option value="size">Peso</option><option value="tipo">Tipo</option></select>${ic("fm-vista", "Cambia vista", "M4 5h7v6H4zM13 5h7v6h-7zM4 13h7v6H4zM13 13h7v6h-7z")}</div><input type="file" id="fm-fi" multiple hidden>
    <div class="fm-body"><nav id="fm-lato" aria-label="Luoghi"></nav><div id="fm-lista" class="griglia"></div>
      <div id="fm-prev"><div id="fm-pv"></div><div id="fm-info"></div><div id="fm-az"></div><div id="fm-ris"></div></div><div id="fm-giu">Lascia qui per caricare in questa cartella</div></div>
    <div id="fm-bar"><b role="status"></b><button type="button" class="fm-b" id="fm-tutti">Seleziona tutto</button><button type="button" class="fm-b" id="fm-uno">Uno per uno</button><button type="button" class="fm-b" id="fm-rip">Rimetti a posto</button><button type="button" class="fm-b" id="fm-altro">Altro</button><button type="button" class="fm-b pieno" id="fm-zip">Scarica</button>${ic("fm-no", "Annulla la selezione", "M6 6l12 12M18 6 6 18", "nudo")}</div>
    <div id="fm-sta" role="status"><span></span></div><div id="fm-mn" role="menu"></div><div id="fm-dl"></div>`;
  document.body.appendChild(root);
  const $ = id => root.querySelector("#" + id);

  let S = { stato: null, s: "nas", pila: [{ id: "", nome: "Radice" }], voci: [], sel: null, vista: lget("fm.vista", "griglia"), ord: lget("fm.ord", "nome"), giu: lget("fm.giu", "") === "1", q: "", v: "", seq: 0, scelti: new Map(), sceglie: false, perno: null, ind: [], av: [], mossa: null };
  let FAV = []; try { FAV = JSON.parse(lget("fm.preferiti", "[]")); if (!Array.isArray(FAV)) FAV = []; } catch (_) {}
  const scrivo = () => S.s === "nas" && !!(S.stato || {}).scrive, inCart = () => S.s === "nas" && !S.v && !S.q, qui = () => S.pila[S.pila.length - 1].id, padre = id => id.split("/").slice(0, -1).join("/"), desk = () => document.body.classList.contains("sc-su") && window.Scrivania;

  async function stato() { try { const r = await fetch("/api/media/stato?" + W()); if (r.ok) S.stato = await r.json(); } catch (_) {} return S.stato || {}; }
  function sorgenti() { const st = S.stato || {}; return [].concat(st.nas ? ["nas"] : [], st.immich ? ["immich"] : [], st.jellyfin ? ["jellyfin"] : []); }
  let spazio = null;
  function disegnaSorgenti() {
    const l = sorgenti(); if (!l.includes(S.s)) S.s = l[0] || "nas";
    const b = (d, n, s, on) => `<button type="button" ${d} class="${on ? "on" : ""}" title="${esc(n)}">${tratto(s)}<span>${esc(n)}</span></button>`, p = inCart() ? qui() : null;
    $("fm-lato").innerHTML = (l.includes("nas") ? `<h4>Vai a</h4>` + b('data-c=""', NOMI_S.nas, SEGNI_S.nas, p === "") + VISTE.map(([k, n, s]) => b(`data-v="${k}"`, n, s, S.s === "nas" && S.v === k)).join("") + (scrivo() || (S.stato || {}).scrive ? b('data-v="cestino"', "Cestino", CESTO, S.v === "cestino") : "") : "")
      + (FAV.length ? `<h4>Preferiti</h4>` + FAV.map(f => b(`data-c="${esc(f)}" data-f="1"`, f.split("/").pop(), STELLA, p === f)).join("") : "")
      + `<h4>Altre raccolte</h4>` + l.filter(s => s !== "nas").map(s => b(`data-s="${s}"`, NOMI_S[s], SEGNI_S[s], S.s === s)).join("") + b('data-cfg="1"', l.length > 2 ? "Collegamenti" : "Collega Immich o Jellyfin", "M12 5v14M5 12h14", false)
      + (spazio ? `<div class="fm-spa"><i><b style="width:${Math.round(100 - spazio.libero / spazio.totale * 100)}%"></b></i>${grande(spazio.libero)} liberi su ${grande(spazio.totale)}</div>` : "");
    $("fm-lato").querySelectorAll("button").forEach(t => { const d = t.dataset; t.onclick = () => { root.classList.remove("lato"); if (d.cfg) return collega(); vai(d.s ? { s: d.s } : d.v ? { v: d.v } : { p: d.c }); }; if (d.c != null) { accoglie(t, () => d.c); if (d.f) t.oncontextmenu = e => { e.preventDefault(); e.stopPropagation(); menu(e.clientX, e.clientY, [["Togli dai preferiti", () => preferito(d.c)]]); }; } else if (d.v === "cestino") accoglie(t, () => null); });
  }
  async function leggiSpazio() { try { const r = await fetch("/api/media/info?" + Q()); if (r.ok) { spazio = await r.json(); disegnaSorgenti(); } } catch (_) {} }
  function preferito(id) { FAV = FAV.includes(id) ? FAV.filter(x => x !== id) : [...FAV, id]; lset("fm.preferiti", JSON.stringify(FAV)); disegnaSorgenti(); }

  // ------------------------------------------------------------ dove siamo, con indietro e avanti
  const posto = () => ({ s: S.s, v: S.v, q: S.q, pila: S.pila }), pilaDi = p => { let a = ""; return [{ id: "", nome: NOMI_S.nas }, ...(p || "").split("/").filter(Boolean).map(x => ({ id: a += (a ? "/" : "") + x, nome: x }))]; };
  function metti(x) { svuota(); Object.assign(S, x); $("fm-q").value = S.q; return carica(); }
  function vai(o) { S.ind.push(posto()); if (S.ind.length > 60) S.ind.shift(); S.av = []; return metti({ s: o.s || "nas", v: o.v || "", q: o.q || "", pila: o.pila || (o.s && o.s !== "nas" ? [{ id: "", nome: NOMI_S[o.s] }] : pilaDi(o.p)) }); }
  function torna(da, a) { const x = da.pop(); if (!x) return; a.push(posto()); metti(x); }
  const sopra = () => { if (S.v || S.q) vai({ p: "" }); else if (S.pila.length > 1) vai({ s: S.s, pila: S.pila.slice(0, -1) }); };
  function disegnaCrumbs() {
    const t = S.q && S.s === "nas" ? [`Risultati per «${S.q}»`] : S.v === "cestino" ? ["Cestino"] : S.v ? [(VISTE.find(x => x[0] === S.v) || ["", ""])[1]] : null;
    $("fm-crumbs").innerHTML = t ? `<button type="button">${esc(t[0])}</button>` : S.pila.map((p, i) => `<button type="button" data-i="${i}">${esc(i === 0 ? NOMI_S[S.s] || "Radice" : p.nome)}</button>`).join("<i>›</i>");
    $("fm-crumbs").querySelectorAll("[data-i]").forEach(a => { const i = +a.dataset.i; a.onclick = () => vai({ s: S.s, pila: S.pila.slice(0, i + 1) }); if (S.s === "nas") accoglie(a, () => S.pila[i].id); }); $("fm-crumbs").scrollLeft = 9999;
    $("fm-su").disabled = !S.v && !S.q && S.pila.length < 2; $("fm-ind").disabled = !S.ind.length; $("fm-av").disabled = !S.av.length;
    const w = scrivo() && inCart(); $("fm-nu").hidden = $("fm-ca").hidden = !w; $("fm-in").hidden = !w || !S.mossa; $("fm-vu").hidden = S.v !== "cestino"; $("fm-q").placeholder = S.s === "nas" ? "Cerca ovunque" : "Cerca qui";
  }
  const MODI = ["griglia", "grandi", "elenco"], classe = () => { if (!MODI.includes(S.vista)) S.vista = "griglia"; $("fm-lista").className = S.vista; };
  const avviso = (t, azione, fa) => { const b = $("fm-sta"); b.innerHTML = "<span></span>"; b.firstChild.textContent = t; if (azione) { const x = document.createElement("button"); x.type = "button"; x.className = "fm-b"; x.textContent = azione; x.onclick = fa; b.appendChild(x); } };
  const conta = () => { const c = S.voci.filter(v => v.tipo === "cartella").length, f = S.voci.length - c, p = S.voci.reduce((t, v) => t + (v.tipo === "cartella" ? 0 : v.size || 0), 0); avviso([c ? `${c} ${c === 1 ? "cartella" : "cartelle"}` : "", f ? `${f} file` : "", S.s === "nas" && p ? grande(p) : ""].filter(Boolean).join(", ")); };
  async function carica(zitta) {
    const mio = ++S.seq, lista = $("fm-lista"), cur = S.pila[S.pila.length - 1], y = lista.scrollTop; disegnaCrumbs(); disegnaSorgenti(); if (!zitta) { chiudiPrev(); S.voci = []; S.perno = null; classe(); lista.innerHTML = '<div id="fm-vuoto">Carico…</div>'; avviso(""); }
    const u = S.s === "nas" && S.q ? "/api/media/vista?" + Q() + "&v=cerca&q=" + encodeURIComponent(S.q) : S.v === "cestino" ? "/api/media/cestino?" + W() : S.v ? "/api/media/vista?" + Q() + "&v=" + S.v : "/api/media/ls?" + Q() + "&s=" + S.s + "&p=" + encodeURIComponent(cur.id) + (S.q ? "&q=" + encodeURIComponent(S.q) : "");
    try { const r = await fetch(u); if (mio !== S.seq) return; if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || r.status); } S.voci = (await r.json()).voci; if (mio !== S.seq) return; }
    catch (e) { if (mio === S.seq) lista.innerHTML = `<div id="fm-vuoto">Non riesco a leggere: ${esc(e.message || e)}</div>`; return; }
    disegnaLista(); conta(); lista.scrollTop = zitta ? y : 0;
  }
  function ordina() { const g = S.giu ? -1 : 1, per = { nome: () => 0, data: (a, b) => (b.data || 0) - (a.data || 0), size: (a, b) => (b.size || 0) - (a.size || 0), tipo: (a, b) => (a.tipo + est(a.nome)).localeCompare(b.tipo + est(b.nome)) }[S.ord] || (() => 0); S.voci.sort((a, b) => (b.tipo === "cartella") - (a.tipo === "cartella") || g * (per(a, b) || String(a.nome).localeCompare(String(b.nome), "it", { numeric: true, sensitivity: "base" }))); }
  const conMini = v => S.v !== "cestino" && ((v.tipo === "foto" && !v.riservato) || ((v.tipo === "video" || v.tipo === "audio") && S.s !== "nas"));
  const scaricabile = v => v.tipo !== "cartella" || S.s === "nas";   // gli album di Immich e le raccolte di Jellyfin si aprono e si scelgono i file
  function disegnaLista() {
    const lista = $("fm-lista"), el = S.vista === "elenco"; if (inCart()) ordina(); $("fm-ord").hidden = !inCart() || el; lista.innerHTML = ""; aggiornaScelti();
    if (!S.voci.length) { lista.innerHTML = `<div id="fm-vuoto">${S.q ? "Nessun file con questo nome." : S.v === "cestino" ? "Il cestino è vuoto." : S.v ? "Ancora niente qui. L'elenco si aggiorna ogni notte." : "Questa cartella è vuota." + (scrivo() ? " Trascina qui i file per caricarli." : "")}</div>`; return; }
    const conDove = !inCart() && S.s === "nas";
    if (el) { const t = document.createElement("div"); t.className = "fm-tit"; t.innerHTML = [["nome", "Nome", ""], conDove ? ["", "Cartella", "fm-c3"] : null, ["data", S.v === "cestino" ? "Tolto il" : "Data", "fm-c1"], ["size", "Peso", "fm-c2"]].filter(Boolean).map(([k, n, c]) => `<button type="button" data-k="${k}" class="${c} ${inCart() && k === S.ord ? "on" : ""}">${n}${inCart() && k === S.ord ? (S.giu ? " ↑" : " ↓") : ""}</button>`).join(""); lista.appendChild(t); t.querySelectorAll("button").forEach(b => b.onclick = () => { if (!inCart() || !b.dataset.k) return; if (S.ord === b.dataset.k) S.giu = !S.giu; else { S.ord = b.dataset.k; S.giu = false; } lset("fm.ord", S.ord); lset("fm.giu", S.giu ? "1" : ""); $("fm-ord").value = S.ord; S.perno = null; chiudiPrev(); disegnaLista(); }); }
    const fr = document.createDocumentFragment(), tagliati = S.mossa && !S.mossa.copia ? new Set(S.mossa.ids) : new Set();
    S.voci.forEach((v, i) => {
      const d = document.createElement("div"), car = v.tipo === "cartella", dv = S.v === "cestino" ? v.da : v.dove; d.className = "fm-it" + (car ? " car" : "") + (tagliati.has(v.id) ? " tagliato" : ""); d.dataset.i = i; d.title = v.nome; d.tabIndex = 0; d.setAttribute("role", "button"); d.setAttribute("aria-label", `${TIPI[v.tipo] || "File"} ${v.nome}`);
      const peso = car ? (v.size ? v.size + " elementi" : "") : grande(v.size), luogo = conDove ? esc(dv || NOMI_S.nas) : "";
      d.innerHTML = `${scaricabile(v) ? `<button type="button" class="fm-ck" aria-label="Seleziona ${esc(v.nome)}">${tratto("M5 12l5 5 9-10")}</button>` : ""}<div class="fm-th">${simbolo(v)}${conMini(v) ? `<img loading="lazy" draggable="false" src="${mUrl(S.s, v.id)}" alt="" onerror="this.remove()">` : ""}</div><div class="fm-nm">${esc(v.nome)}</div>${el ? `${conDove ? `<div class="fm-dv fm-c3" title="${luogo}">${luogo}</div>` : ""}<div class="fm-meta fm-c1">${dataIt(v.data)}</div><div class="fm-meta fm-c2">${peso}</div>` : `<div class="fm-meta">${esc([peso, car ? "" : dataIt(v.data)].filter(Boolean).join(", "))}</div>${conDove ? `<div class="fm-dv" title="${luogo}">${luogo}</div>` : ""}`}`;
      const ck = d.querySelector(".fm-ck"); if (ck) ck.onclick = e => { e.stopPropagation(); e.shiftKey ? fino(i) : scambia(i); };
      let lungo = 0, fatto = false; d.onpointerdown = e => { fatto = false; if (e.pointerType !== "mouse" && scaricabile(v)) lungo = setTimeout(() => { fatto = true; if (!S.scelti.has(v.id)) scambia(i); if (navigator.vibrate) navigator.vibrate(15); }, 420); }; d.onpointermove = e => { if (Math.abs(e.movementX) + Math.abs(e.movementY) > 6) clearTimeout(lungo); }; d.onpointerup = d.onpointercancel = d.onpointerleave = () => clearTimeout(lungo);
      d.oncontextmenu = e => { e.preventDefault(); e.stopPropagation(); if (!fatto) menuVoce(e.clientX, e.clientY, v, i); };
      d.onclick = e => { if (fatto) { fatto = false; return; } if (e.shiftKey) fino(i); else if (e.ctrlKey || e.metaKey || (S.sceglie && !car)) scambia(i); else scegli(i); }; d.ondblclick = () => { if (!car) grandeVista(v); }; d.onkeydown = e => { if (e.target !== d) return; if (e.key === "Enter") { e.preventDefault(); scegli(i); } else if (e.key === " ") { e.preventDefault(); scambia(i); } };
      if (S.s === "nas" && S.v !== "cestino") { d.draggable = true; d.ondragstart = e => { if (!S.scelti.has(v.id)) { if (S.scelti.size) svuota(); } S.trasc = (S.scelti.has(v.id) ? [...S.scelti.values()] : [v]).map(x => ({ id: x.id, nome: x.nome, tipo: x.tipo, size: x.size })); e.dataTransfer.effectAllowed = "copyMove"; e.dataTransfer.setData("application/x-alisai-file", JSON.stringify(S.trasc)); }; d.ondragend = () => { S.trasc = null; }; if (car) accoglie(d, () => v.id); }
      fr.appendChild(d);
    });
    lista.appendChild(fr); segnaScelti();
  }
  // Una cartella (o il cestino) su cui si possono lasciare i file trascinati dalla lista
  function accoglie(t, dove) { t.addEventListener("dragover", e => { if (!S.trasc || !(S.stato || {}).scrive) return; e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = e.ctrlKey ? "copy" : "move"; t.classList.add("sopra"); }); t.addEventListener("dragleave", () => t.classList.remove("sopra")); t.addEventListener("drop", e => { t.classList.remove("sopra"); if (!S.trasc) return; e.preventDefault(); e.stopPropagation(); const l = S.trasc, d = dove(); S.trasc = null; if (d === null) cestina(l); else if (!l.some(x => x.id === d)) trasferisci(l.map(x => x.id), d, e.ctrlKey); }); }

  // ------------------------------------------------------------ menu e domande
  const mn = $("fm-mn"), dl = $("fm-dl");
  function menu(x, y, voci) { const r = root.getBoundingClientRect(); mn.innerHTML = ""; voci.forEach(v => { if (!v) { if (mn.lastChild && mn.lastChild.tagName !== "HR") mn.appendChild(document.createElement("hr")); return; } const b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "menuitem"); b.textContent = v[0]; b.onclick = () => { mn.classList.remove("si"); v[1](); }; mn.appendChild(b); }); if (mn.lastChild && mn.lastChild.tagName === "HR") mn.lastChild.remove(); mn.classList.add("si"); mn.style.left = Math.max(4, Math.min(x - r.left, r.width - mn.offsetWidth - 6)) + "px"; mn.style.top = Math.max(4, Math.min(y - r.top, r.height - mn.offsetHeight - 6)) + "px"; if (mn.firstChild) mn.firstChild.focus({ preventScroll: true }); }
  addEventListener("pointerdown", e => { if (!mn.contains(e.target)) mn.classList.remove("si"); if (root.classList.contains("lato") && !e.target.closest("#fm-lato, #fm-men")) root.classList.remove("lato"); }, true);
  mn.onkeydown = e => { const l = [...mn.querySelectorAll("button")], i = l.indexOf(document.activeElement); if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); l[(i + (e.key === "ArrowDown" ? 1 : -1) + l.length) % l.length].focus(); } };
  function chiedi(titolo, val, tasto) { return new Promise(ok => { dl.innerHTML = `<form><b>${esc(titolo)}</b>${val == null ? "" : `<input aria-label="${esc(titolo)}" maxlength="180" value="${esc(val)}" required>`}<div><button type="button" class="fm-b">Annulla</button><button class="fm-b pieno">${esc(tasto)}</button></div></form>`; const f = dl.firstChild, i = f.querySelector("input"), fine = v => { dl.classList.remove("si"); dl.innerHTML = ""; ok(v); }; dl.classList.add("si"); f.onsubmit = e => { e.preventDefault(); fine(i ? i.value.trim() : true); }; f.querySelector("[type=button]").onclick = () => fine(null); dl.onkeydown = e => { if (e.key === "Escape") { e.stopPropagation(); fine(null); } }; (i || f.querySelector(".pieno")).focus(); if (i) { const p = val.lastIndexOf("."); i.setSelectionRange(0, p > 0 ? p : val.length); } }); }

  // ------------------------------------------------------------ azioni sul NAS (solo proprietario)
  async function azione(corpo, dice) { if (dice) avviso(dice); try { const r = await fetch("/api/media/azione?" + W(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) }), j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "il server non ha accettato la richiesta (" + r.status + ")"); return j; } catch (e) { avviso("Non riuscito: " + (e.message || e)); return null; } }
  const nf = n => n === 1 ? "1 elemento" : n + " elementi", rifai = async (t, a, f) => { svuota(); chiudiPrev(); await carica(true); avviso(t, a, f); leggiSpazio(); };
  async function nuovaCartella() { const n = await chiedi("Nuova cartella", "Nuova cartella", "Crea"); if (!n) return; const r = await azione({ azione: "nuova", dove: qui(), nome: n }); if (r) rifai("Cartella creata.", "Apri", () => vai({ p: r.id })); }
  async function rinomina(v) { const n = await chiedi("Nuovo nome", v.nome, "Rinomina"); if (!n || n === v.nome) return; if (est(v.nome) && est(n) !== est(v.nome) && v.tipo !== "cartella" && !await chiedi(`Cambiare anche il tipo di file in «${est(n) || "nessuno"}»? Potrebbe non aprirsi più.`, null, "Cambia")) return; const r = await azione({ azione: "rinomina", id: v.id, nome: n }); if (r) { if (FAV.includes(v.id)) { FAV = FAV.map(x => x === v.id ? r.id : x); lset("fm.preferiti", JSON.stringify(FAV)); } rifai("Nome cambiato."); } }
  async function cestina(l) { const r = await azione({ azione: "cestina", ids: l.map(v => v.id) }, "Sposto nel cestino…"); if (r) rifai(`${nf(r.chiavi.length)} nel cestino.`, "Annulla", async () => { if (await azione({ azione: "ripristina", chiavi: r.chiavi })) rifai("Rimesso a posto."); }); }
  async function trasferisci(ids, dove, copia) { const da = new Map(ids.map(i => [padre(i), 1])).size === 1 ? padre(ids[0]) : null, r = await azione({ azione: copia ? "copia" : "sposta", ids, dove }, copia ? "Copio…" : "Sposto…"); if (!r) return; if (!copia) S.mossa = null; const n = dove.split("/").pop() || NOMI_S.nas; rifai(r.ids.length ? `${nf(r.ids.length)} ${copia ? "copiat" : "spostat"}${r.ids.length === 1 ? "o" : "i"} in «${n}».` : "Era già lì.", r.ids.length ? copia ? "Vai" : da != null ? "Annulla" : "" : "", copia ? () => vai({ p: dove }) : () => trasferisci(r.ids, da, false)); }
  function prendiPer(l, copia) { S.mossa = { ids: l.map(v => v.id), copia }; svuota(); disegnaLista(); disegnaCrumbs(); avviso(`${nf(l.length)} da ${copia ? "copiare" : "spostare"}: apri la cartella giusta e premi Incolla.`, "Annulla", () => { S.mossa = null; disegnaCrumbs(); disegnaLista(); conta(); }); }
  const incolla = () => { if (S.mossa && scrivo() && inCart()) trasferisci(S.mossa.ids, qui(), S.mossa.copia); };
  async function rimetti(l) { const r = await azione({ azione: "ripristina", chiavi: l.map(v => v.id) }); if (r) rifai(`${nf(r.ids.length)} ${r.ids.length === 1 ? "rimesso" : "rimessi"} a posto.`, "Vai", () => vai({ p: padre(r.ids[0]) })); }
  async function svuotaCestino() { if (!S.voci.length) return; if (!await chiedi(`Eliminare per sempre ${S.voci.length === 1 ? "l'elemento" : "i " + S.voci.length + " elementi"} nel cestino? Non si possono recuperare.`, null, "Elimina per sempre")) return; const r = await azione({ azione: "svuota" }, "Elimino…"); if (r) rifai(r.ok ? "Cestino svuotato." : r.errore); }
  let code = Promise.resolve(); function caricaFile(files, dove) { const l = [...files]; if (!l.length) return; const d = dove == null ? qui() : dove; code = code.then(async () => { let ok = 0, errore = ""; for (let k = 0; k < l.length; k++) { const f = l[k]; try { await new Promise((si, no) => { const x = new XMLHttpRequest(); x.open("POST", "/api/media/carica?" + W() + "&dove=" + encodeURIComponent(d) + "&nome=" + encodeURIComponent(f.name)); x.setRequestHeader("Content-Type", "application/octet-stream"); x.upload.onprogress = e => { const b = $("fm-sta"); b.innerHTML = `<span></span><i><b style="width:${Math.round(e.loaded / (e.total || 1) * 100)}%"></b></i>`; b.firstChild.textContent = `Carico ${k + 1} di ${l.length}: ${f.name}`; }; x.onload = () => { if (x.status < 300) si(); else { let m = x.status; try { m = JSON.parse(x.responseText).detail || m; } catch (_) {} no(new Error(m)); } }; x.onerror = () => no(new Error("collegamento interrotto, oppure è una cartella")); x.send(f); }); ok++; } catch (e) { errore = `${f.name}: ${e.message}`; } } if (inCart() && qui() === d) await carica(true); avviso((ok ? `${ok} file caricat${ok === 1 ? "o" : "i"}.` : "") + (errore ? ` Non riuscito ${errore}` : "")); leggiSpazio(); }); return code; }

  // ------------------------------------------------------------ menu del tasto destro, e ponti con il resto di Alisa
  const inoltra = async l => { avviso("Preparo per Alisa…"); try { const ff = []; for (const v of l.slice(0, 6)) { if (v.size > 60e6) throw new Error(`«${v.nome}» è troppo grande.`); const r = await fetch(fUrl(S.s, v.id)); if (!r.ok) throw new Error(r.status); const b = await r.blob(); ff.push(new File([b], v.nome, { type: b.type })); } if (desk()) await Scrivania.allega(ff); else { await addFiles(ff); if (!root.classList.contains("dentro")) chiudi(); const i = document.getElementById("input"); if (i) i.focus(); } conta(); } catch (e) { avviso("Non riuscito: " + (e.message || e)); } };
  function azioniDi(l, i) {
    const uno = l.length === 1 ? l[0] : null, v = uno, car = v && v.tipo === "cartella", w = scrivo(), file = l.every(x => x.tipo !== "cartella"), ris = l.some(x => x.riservato);
    if (S.v === "cestino") return [["Rimetti a posto", () => rimetti(l)]];
    return [uno ? [car ? "Apri" : "Apri a tutta grandezza", () => car ? apriCartella(v) : grandeVista(v)] : null, uno && !car && desk() ? ["Apri in una finestra del desktop", () => finestraPer(v)] : null, uno && !inCart() && S.s === "nas" ? ["Vai alla sua cartella", () => apri({ s: "nas", p: padre(v.id), sel: v.id })] : null, ["Scarica", () => scaricaZip(l)], null,
      file && !ris && S.s !== "jellyfin" ? ["Chiedi ad Alisa", () => inoltra(l)] : null, uno && S.s === "nas" && desk() ? ["Metti sul desktop", () => Scrivania.collega(v)] : null, uno && S.s === "nas" && desk() ? ["Appunta in un post-it", () => Scrivania.nota(v.nome + "\n" + v.id)] : null, uno && S.s === "nas" && desk() ? ["Fanne un'attività", () => Scrivania.attivita(v.nome)] : null, uno && car && S.s === "nas" ? [FAV.includes(v.id) ? "Togli dai preferiti" : "Aggiungi ai preferiti", () => preferito(v.id)] : null, null,
      w ? ["Copia", () => prendiPer(l, true)] : null, w ? ["Taglia", () => prendiPer(l, false)] : null, w && uno ? ["Rinomina", () => rinomina(v)] : null, w ? ["Sposta nel cestino", () => cestina(l)] : null].filter((x, k, t) => x || t[k] === null && k);
  }
  function menuVoce(x, y, v, i) { menu(x, y, azioniDi(S.scelti.has(v.id) ? [...S.scelti.values()] : [v], i)); }
  $("fm-lista").oncontextmenu = e => { e.preventDefault(); e.stopPropagation(); if (S.voci.length || inCart()) menu(e.clientX, e.clientY, [scrivo() && inCart() ? ["Nuova cartella", nuovaCartella] : null, scrivo() && inCart() ? ["Carica file", () => $("fm-fi").click()] : null, scrivo() && inCart() && S.mossa ? ["Incolla", incolla] : null, null, ["Seleziona tutto", tutti], ["Aggiorna", () => carica()]].filter(x => x !== null || true).filter((x, k, t) => x || k && t[k - 1])); };
  const finestraPer = v => Scrivania.visore({ nome: v.nome, tipo: v.tipo, url: fUrl(S.s, v.id), testo: TESTO.test(v.nome), pdf: est(v.nome) === "pdf" });
  function grandeVista(v) { if (v.tipo === "cartella" || S.v === "cestino") return; if (desk() && (v.tipo !== "altro" && v.tipo !== "documento" || est(v.nome) === "pdf" || TESTO.test(v.nome))) return finestraPer(v); window.open(fUrl(S.s, v.id), "_blank", "noopener"); }
  function apriCartella(v) { if (S.s === "nas") vai({ p: v.id }); else vai({ s: S.s, pila: [...S.pila, { id: v.id, nome: v.nome }] }); }

  // ------------------------------------------------------------ selezione e scaricamento
  function segnaScelti() { $("fm-lista").querySelectorAll(".fm-it").forEach(e => { const si = S.scelti.has(S.voci[+e.dataset.i].id); e.classList.toggle("scelto", si); const c = e.querySelector(".fm-ck"); if (c) c.setAttribute("aria-pressed", si); }); aggiornaScelti(); }
  function aggiornaScelti() {
    const l = [...S.scelti.values()], car = l.filter(v => v.tipo === "cartella").length, n = l.length, ce = S.v === "cestino", byte = l.reduce((t, v) => t + (v.tipo === "cartella" ? 0 : v.size || 0), 0); root.classList.toggle("sceglie", S.sceglie || n > 0); $("fm-sc").classList.toggle("on", S.sceglie || n > 0);
    $("fm-bar").querySelector("b").innerHTML = n ? `${n} ${n === 1 ? "selezionato" : "selezionati"}<small>${[grande(byte), car ? `${car} ${car === 1 ? "cartella intera" : "cartelle intere"}` : ""].filter(Boolean).join(" e ")}</small>` : "Tocca i file da scegliere";
    const q = S.voci.filter(scaricabile); $("fm-tutti").textContent = q.length && q.every(v => S.scelti.has(v.id)) ? "Deseleziona tutto" : "Seleziona tutto"; $("fm-zip").hidden = ce; $("fm-rip").hidden = !ce; $("fm-altro").hidden = ce; $("fm-zip").disabled = $("fm-rip").disabled = $("fm-altro").disabled = !n; $("fm-zip").textContent = n > 1 || car ? "Scarica in uno zip" : "Scarica"; $("fm-uno").hidden = ce || n < 2 || n > 30 || car > 0;
  }
  function scambia(i) { const v = S.voci[i]; if (!v || !scaricabile(v)) return; S.scelti.has(v.id) ? S.scelti.delete(v.id) : S.scelti.set(v.id, v); S.perno = i; segnaScelti(); }
  function fino(i) { const a = S.perno == null ? i : S.perno; for (let k = Math.min(a, i); k <= Math.max(a, i); k++) if (scaricabile(S.voci[k])) S.scelti.set(S.voci[k].id, S.voci[k]); segnaScelti(); }
  function svuota() { S.scelti.clear(); S.sceglie = false; S.perno = null; if (S.voci.length && $("fm-lista").querySelector(".fm-it")) segnaScelti(); else aggiornaScelti(); }
  function tutti() { const q = S.voci.filter(scaricabile), via = q.length && q.every(v => S.scelti.has(v.id)); q.forEach(v => via ? S.scelti.delete(v.id) : S.scelti.set(v.id, v)); segnaScelti(); }
  function prendi(url, nome) { const a = document.createElement("a"); a.href = url; a.download = nome || ""; a.rel = "noopener"; document.body.appendChild(a); a.click(); a.remove(); }
  const urlScarica = v => fUrl(S.s, v.id, "&scarica=1&orig=1"), dice = t => { $("fm-bar").querySelector("b").textContent = t; avviso(t); };
  async function scaricaZip(quali) {
    const l = Array.isArray(quali) ? quali : [...S.scelti.values()]; if (!l.length) return; if (l.length === 1 && l[0].tipo !== "cartella") { prendi(urlScarica(l[0]), l[0].nome); svuota(); return; } const b = $("fm-zip"); b.disabled = true; dice("Preparo i file…");
    try { const r = await fetch("/api/media/zip?" + Q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ s: S.s, voci: l.map(v => ({ id: v.id, tipo: v.tipo, nome: v.nome })) }) }), j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.detail || r.status); prendi("/api/media/zip?" + Q() + "&k=" + encodeURIComponent(j.chiave)); dice(`Scaricamento avviato: ${j.file} file${j.size ? ", " + grande(j.size) : ""}.`); setTimeout(() => { if (S.scelti.size === l.length) svuota(); }, 3500); }
    catch (e) { dice("Non riuscito: " + (e.message || e)); } b.disabled = false;
  }
  async function unoPerUno() { const l = [...S.scelti.values()]; for (let i = 0; i < l.length; i++) { dice(`Scarico ${i + 1} di ${l.length}. Se il browser lo chiede, consenti più scaricamenti.`); prendi(urlScarica(l[i]), l[i].nome); await new Promise(f => setTimeout(f, 900)); } svuota(); }
  $("fm-sc").onclick = () => { if (S.sceglie || S.scelti.size) svuota(); else { S.sceglie = true; aggiornaScelti(); } }; $("fm-no").onclick = svuota; $("fm-tutti").onclick = tutti; $("fm-zip").onclick = () => scaricaZip(); $("fm-uno").onclick = unoPerUno; $("fm-su").onclick = sopra; $("fm-ind").onclick = () => torna(S.ind, S.av); $("fm-av").onclick = () => torna(S.av, S.ind); $("fm-men").onclick = () => root.classList.toggle("lato");
  $("fm-rip").onclick = () => rimetti([...S.scelti.values()]); $("fm-altro").onclick = e => { const r = e.currentTarget.getBoundingClientRect(); menu(r.left, r.top - 300, azioniDi([...S.scelti.values()]).filter(x => !x || x[0] !== "Scarica")); mn.style.top = Math.max(4, r.top - root.getBoundingClientRect().top - mn.offsetHeight - 6) + "px"; };
  $("fm-nu").onclick = nuovaCartella; $("fm-ca").onclick = () => $("fm-fi").click(); $("fm-fi").onchange = e => { caricaFile(e.target.files); e.target.value = ""; }; $("fm-in").onclick = incolla; $("fm-vu").onclick = svuotaCestino;
  $("fm-ord").value = S.ord; $("fm-ord").onchange = e => { S.ord = e.target.value; S.giu = false; lset("fm.ord", S.ord); lset("fm.giu", ""); chiudiPrev(); S.perno = null; disegnaLista(); };
  const daFuori = e => [...((e.dataTransfer || {}).types || [])].includes("Files") && scrivo() && inCart(); let entrati = 0;
  root.addEventListener("dragenter", e => { if (daFuori(e)) { entrati++; root.classList.add("arriva"); } }); root.addEventListener("dragleave", e => { if (daFuori(e) && --entrati <= 0) { entrati = 0; root.classList.remove("arriva"); } }); root.addEventListener("dragover", e => { if (daFuori(e)) e.preventDefault(); });
  root.addEventListener("drop", e => { entrati = 0; root.classList.remove("arriva"); if (!daFuori(e)) return; e.preventDefault(); e.stopPropagation(); const c = [...e.dataTransfer.items].filter(x => x.kind === "file").map(x => [x.webkitGetAsEntry && x.webkitGetAsEntry(), x.getAsFile()]), ff = c.filter(x => !x[0] || !x[0].isDirectory).map(x => x[1]).filter(Boolean); if (ff.length) caricaFile(ff); if (ff.length < c.length) avviso("Le cartelle intere non si possono trascinare qui: crea la cartella e trascina i file."); });

  function scegli(i) {
    const v = S.voci[i]; if (!v) return; if (v.tipo === "cartella" && S.v !== "cestino") { apriCartella(v); return; } if (S.v === "cestino") return scambia(i);
    S.sel = i; $("fm-lista").querySelectorAll(".fm-it").forEach(e => e.classList.toggle("sel", +e.dataset.i === i)); anteprima(v, i);
  }
  function chiudiPrev() { S.sel = null; $("fm-prev").classList.remove("on"); $("fm-pv").innerHTML = ""; $("fm-lista").querySelectorAll(".sel").forEach(e => e.classList.remove("sel")); }
  function anteprima(v, i) {
    const p = $("fm-prev"), pv = $("fm-pv"), f = fUrl(S.s, v.id), ric = v.riservato, e = est(v.nome); p.classList.add("on"); pv.innerHTML = "";
    if (v.tipo === "foto" && !ric) { const im = new Image(); im.alt = v.nome; im.src = f; im.onerror = () => { im.onerror = null; im.src = mUrl(S.s, v.id); }; im.ondblclick = () => grandeVista(v); pv.appendChild(im); } else if (v.tipo === "video") pv.innerHTML = `<video src="${f}" controls preload="metadata" playsinline></video>`; else if (v.tipo === "audio") pv.innerHTML = `<audio src="${f}" controls preload="metadata"></audio>`; else if (e === "pdf" && !ric) pv.innerHTML = `<iframe title="${esc(v.nome)}" src="${f}#toolbar=0&navpanes=0"></iframe>`;
    else if (TESTO.test(v.nome) && !ric && v.size < 5e6) { const t = document.createElement("pre"); t.textContent = "Carico…"; pv.appendChild(t); fetch(f).then(r => r.ok ? r.text() : Promise.reject()).then(x => { t.textContent = x.slice(0, 60000) + (x.length > 60000 ? "\n…" : ""); }).catch(() => { t.textContent = "Non riesco a leggerlo."; }); } else pv.innerHTML = simbolo(v);
    $("fm-info").innerHTML = `<b>${esc(v.nome)}</b>${esc([TIPI[v.tipo] || "File", grande(v.size), dataIt(v.data)].filter(Boolean).join(", "))}${S.s === "nas" ? `<br>${esc(padre(v.id) || NOMI_S.nas)}` : ""}${ric ? "<br>Dal nome sembra un documento riservato: niente anteprima né analisi." : ""}`;
    const az = $("fm-az"), bt = (txt, fn, cls) => { const b = document.createElement("button"); b.type = "button"; b.className = "fm-b " + (cls || ""); b.textContent = txt; b.onclick = fn; az.appendChild(b); return b; }; az.innerHTML = "";
    bt("Apri", () => grandeVista(v), "pieno"); bt("Scarica", () => prendi(urlScarica(v), v.nome)); if (v.tipo === "audio" || v.tipo === "video") bt("Metti nel player", () => nelPlayer(i)); if (v.tipo === "foto" && !ric && S.s !== "jellyfin") bt("Descrivi", () => analizza(v)); if (v.tipo !== "foto" && v.tipo !== "video" && v.tipo !== "audio" && !ric) bt("Chiedi ad Alisa", () => inoltra([v])); const a = bt("Altro", () => { const r = a.getBoundingClientRect(); menu(r.left, r.top, azioniDi([v], i)); }); bt("Chiudi", chiudiPrev);
    $("fm-ris").textContent = ""; window._fmPrec = i;
  }
  function nelPlayer(i) {
    if (!window.AlisaPlayer) return;
    const v = S.voci[i], tipo = v.tipo, stessi = S.voci.map((x, k) => [x, k]).filter(([x]) => x.tipo === tipo);
    const items = stessi.map(([x]) => ({ s: S.s, id: x.id, nome: x.nome.replace(/\.[a-z0-9]{2,4}$/i, ""), tipo: x.tipo, sub: x.extra || NOMI_S[S.s] }));
    AlisaPlayer.coda(items, stessi.findIndex(([, k]) => k === i)); const vd = $("fm-pv").querySelector("video"); if (vd) vd.pause();
  }
  // L'analisi della foto la fa il server con il modello locale (mai cloud); qui si chiede e si mostra la risposta.
  async function analizza(v) {
    const out = $("fm-ris"); out.textContent = "Alisa guarda la foto con il modello locale…";
    try {
      const r = await fetch("/api/media/analizza?" + Q() + "&s=" + S.s + "&id=" + encodeURIComponent(v.id), { method: "POST" }), j = await r.json().catch(() => ({}));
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
  function collega() { const on = $("fm-set").classList.toggle("on"); if (on) { const st = S.stato || {}; $("fm-iu").value = st.immich_url || ""; $("fm-ju").value = st.jellyfin_url || ""; $("fm-jn").value = st.jellyfin_utente || ""; $("fm-ik").placeholder = st.immich ? "Chiave salvata (lascia vuoto per tenerla)" : "Chiave API (Impostazioni di Immich → Chiavi API)"; $("fm-jk").placeholder = st.jellyfin ? "Chiave salvata (lascia vuoto per tenerla)" : "Chiave API (Pannello → Chiavi API)"; } }

  $("fm-vista").onclick = () => { S.vista = MODI[(MODI.indexOf(S.vista) + 1) % MODI.length]; lset("fm.vista", S.vista); classe(); disegnaLista(); };
  let tq = 0; $("fm-q").addEventListener("input", () => { clearTimeout(tq); tq = setTimeout(() => { const q = $("fm-q").value.trim(); if (q === S.q) return; if (!S.q && q) { S.ind.push(posto()); S.av = []; } S.q = q; if (S.s === "nas") S.v = ""; svuota(); carica(); }, 350); });
  $("fm-x").onclick = chiudi;
  addEventListener("keydown", e => {
    if (!root.classList.contains("on") || root.classList.contains("dentro") && !root.contains(document.activeElement) && !(document.activeElement === document.body && root.closest(".sc-w.su"))) return;   // in finestra ascolta solo se è in uso
    if (e.key === "Escape") { if (dl.classList.contains("si")) return; if (mn.classList.contains("si")) mn.classList.remove("si"); else if (S.sceglie || S.scelti.size) svuota(); else if (S.sel != null) chiudiPrev(); else if (root.classList.contains("dentro")) return; else chiudi(); e.stopPropagation(); return; }
    if (dl.classList.contains("si") || /INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "")) return;
    const k = e.key.toLowerCase(), c = e.ctrlKey || e.metaKey, fer = () => { e.preventDefault(); e.stopPropagation(); }, sotto = document.activeElement && document.activeElement.closest && document.activeElement.closest(".fm-it"), l = S.scelti.size ? [...S.scelti.values()] : S.sel != null ? [S.voci[S.sel]] : sotto && root.contains(sotto) ? [S.voci[+sotto.dataset.i]] : [];
    if (c && k === "a") { fer(); tutti(); return; } if (c && k === "v" && S.mossa) { fer(); incolla(); return; } if (e.altKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { fer(); e.key === "ArrowLeft" ? torna(S.ind, S.av) : torna(S.av, S.ind); return; } if (e.key === "Backspace") { fer(); sopra(); return; }
    if (l.length && scrivo() && S.v !== "cestino") { if (c && (k === "c" || k === "x") && !String(getSelection())) { fer(); prendiPer(l, k === "c"); return; } if (e.key === "F2" && l.length === 1) { fer(); rinomina(l[0]); return; } if (e.key === "Delete") { fer(); cestina(l); return; } }
    if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && S.sel != null && !/INPUT|TEXTAREA/.test((document.activeElement || {}).tagName || "")) {
      let k = S.sel + (e.key === "ArrowRight" ? 1 : -1); while (S.voci[k] && S.voci[k].tipo === "cartella") k += e.key === "ArrowRight" ? 1 : -1;
      if (S.voci[k]) scegli(k);
    }
  }, true);

  async function apri(o) {
    o = o || {}; const primo = !S.stato; svuota(); root.classList.add("on"); await stato(); leggiSpazio();
    const s = o.s && sorgenti().includes(o.s) ? o.s : "nas"; if (!primo && !o.s && !o.v && !o.q && o.p == null) { await carica(); return; }   // riaperto senza chiedere altro: si ritrova dov'era
    if (primo) metti({ s, v: o.v || "", q: o.q || "", pila: s === "nas" ? pilaDi(o.p) : [{ id: "", nome: NOMI_S[s] }] }); else vai({ s, v: o.v, q: o.q, p: o.p }); await attesa();
    if (o.sel) { const i = S.voci.findIndex(v => v.id === o.sel); if (i >= 0) { scegli(i); const e = $("fm-lista").querySelector(`.fm-it[data-i="${i}"]`); if (e) e.scrollIntoView({ block: "center" }); } }
  }
  const attesa = async () => { for (let i = 0; i < 100 && $("fm-lista").textContent === "Carico…"; i++) await new Promise(f => setTimeout(f, 60)); };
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
      <div class="avhelp">Il player sta in basso a destra (icona a forma di nota). Il file manager si apre dal player (icona cartella) o dal Cervello. Le foto non lasciano mai casa: la descrizione con Alisa usa solo il modello locale. Alisa da sola non cambia i file del NAS: dal file manager li sposti, rinomini e cestini tu.</div>
      <h4>Player</h4>
      <label class="mi-r"><input type="checkbox" id="mi-on" ${P.get("nascosto") === "1" ? "" : "checked"}> Mostra il player</label>
      <label class="mi-r">Posizione <select id="mi-lato"><option value="dx">in basso a destra</option><option value="sx">in basso a sinistra</option></select></label>
      <label class="mi-r">Volume predefinito <input type="range" id="mi-vol" min="0" max="100" value="${esc(P.get("vol"))}"></label>
      <div><button class="fm-b" id="mi-apri">Apri il player</button> <button class="fm-b" id="mi-fm">Apri il file manager</button></div>
      <h4>NAS</h4><div class="avhelp">${st.nas ? "Collegato: si usa dal file manager. Niente si cancella subito, passa dal cestino." : "Non collegato: serve l'archivio attivo o <code>nas.radici</code> in configurazione."}</div>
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

  window.FileManager = { apri, apriFile, chiudi, inoltra };
})();
