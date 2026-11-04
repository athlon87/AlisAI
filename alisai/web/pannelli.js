/* ======================= Disposizione Magnetica Non-Distruttiva dei Pannelli (v3) =======================
   Un solo tasto in alto: il LUCCHETTO (DISPOSIZIONE).
   - Chiuso = tutto resta bloccato e pulito.
   - Aperto = ogni sezione mostra la sua barra magnetica e la sua maniglia di ridimensionamento:
     * I pannelli NON vengono mai staccati in "position: fixed" né nascosti: tutto resta sempre visibile dentro la griglia CSS e nulla può mai sovrapporsi.
     * Colonne laterali (Sistema / Casa o Sinapsi sinistra / destra): trascina la barra verso il lato opposto per scambiarle magneticamente di posto; trascina la maniglia per allargarle o stringerle (il centro si adatta da solo).
     * Blocco Chat (Conversazioni + Messaggi + Scrittura + Domande rapide uniti): trascina la maniglia superiore per alzare o abbassare la chat (l'Avatar o il Cervello sopra si ridimensiona in automatico).
     * Indicatori (KPI): trascina in alto o in basso per agganciarli sotto l'intestazione o in fondo alla pagina.
     * Avatar: in Plancia/Chat si aggancia magneticamente ai 4 angoli (spostando il margine della chat così non copre mai il testo); in Scena si centra magneticamente e si ridimensiona.
     * Toolkit IT: si aggancia magneticamente a destra o a sinistra. */
(function () {
  // Pulizia immediata di eventuali vecchi stati "pannelli_v2" che staccavano o nascondevano parti dell'interfaccia
  try { localStorage.removeItem("pannelli_v2"); } catch (_) {}

  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const SOGLIA = 14;
  const css = document.createElement("style");
  css.textContent = `
  body.pn-swap:not(.layout-chat):not(.layout-sinapsi):not(.mini) #p-sys { grid-column: 3 !important; }
  body.pn-swap:not(.layout-chat):not(.layout-sinapsi):not(.mini) #p-home { grid-column: 1 !important; }
  body.pn-swap.layout-sinapsi:not(.mini) #sg-left { grid-column: 3 !important; }
  body.pn-swap.layout-sinapsi:not(.mini) #sg-right { grid-column: 1 !important; }
  body:not(.layout-chat):not(.layout-sinapsi):not(.mini):not(.noL):not(.noR) #app {
    grid-template-columns: minmax(0, min(var(--pw-l, var(--pw, 300px)), 28vw)) minmax(0, 1fr) minmax(0, min(var(--pw-r, var(--pw, 300px)), 28vw)) !important;
  }
  body.layout-sinapsi:not(.mini) #app {
    grid-template-columns: minmax(0, min(var(--sg-w-l, 280px), 27vw)) minmax(0, 1fr) minmax(0, min(var(--sg-w-r, 270px), 27vw)) !important;
  }
  @media (max-width: 1199px) and (min-width: 881px) {   /* finestre strette: il pannello destro si nasconde, altrimenti i tasti di scrittura finiscono fuori dalla colonna della chat */
    body:not(.layout-chat):not(.layout-sinapsi):not(.mini):not(.noL):not(.noR) #app { grid-template-columns: minmax(0, min(var(--pw-l, var(--pw, 300px)), 28vw)) minmax(0, 1fr) 0 !important; }
    body:not(.layout-chat):not(.layout-sinapsi):not(.mini) #p-home { display: none !important; }
    body.layout-sinapsi:not(.mini) #app { grid-template-columns: minmax(0, min(var(--sg-w-l, 280px), 27vw)) minmax(0, 1fr) 0 !important; }
  }
  @media (max-width: 880px) {   /* tablet e telefono: una sola colonna (le regole a tre colonne qui sopra la facevano larga un terzo e i tasti uscivano dalla chat) */
    body:not(.layout-chat):not(.layout-sinapsi):not(.mini):not(.noL):not(.noR) #app, body.layout-sinapsi:not(.mini) #app { grid-template-columns: minmax(0, 1fr) !important; }
  }
  body.pn-kpi-bot:is(.layout-dash, .layout-chat):not(.mini) #app { grid-template-rows: auto minmax(0, 1fr) auto !important; }
  body.pn-kpi-bot:is(.layout-dash, .layout-chat):not(.mini) #app > main,
  body.pn-kpi-bot:is(.layout-dash, .layout-chat):not(.mini) #app > aside { grid-row: 2 !important; }
  body.pn-kpi-bot:is(.layout-dash, .layout-chat):not(.mini) #kpi { grid-row: 3 !important; }

  body.mini #pn-btn, body.mini #tk-btn, body.mini #pn-tool, body.mini #pn-ov { display: none !important; }
  @media (max-width: 999px) { #pn-btn { display: none !important; } }
  body:has(.win.open) #pn-ov, body:has(.win.open) #pn-tool { display: none !important; }
  #pn-btn { display: inline-flex; align-items: center; gap: 6px; padding: 0 10px; }
  #pn-btn svg { width: 15px; height: 15px; flex: none; }
  #pn-btn .lbl { font: 700 11px/1 Rajdhani, sans-serif; letter-spacing: .12em; }
  #pn-btn.aperto { border-color: var(--warn); color: var(--warn); box-shadow: 0 0 12px rgba(255, 181, 71, .45); animation: pnPuls 1.8s ease-in-out infinite; }
  @keyframes pnPuls { 50% { box-shadow: 0 0 20px rgba(255, 181, 71, .8); } }
  #pn-ov { position: fixed; inset: 0; z-index: 40; pointer-events: none; display: none; }
  body.pn-edit #pn-ov { display: block; }
  .pn-cornice { position: fixed; border: 1.5px dashed rgba(var(--c-rgb), .65); border-radius: 10px; pointer-events: none; box-sizing: border-box; transition: border-color .15s, background .15s; }
  .pn-cornice.attiva { border-color: var(--warn); background: rgba(255, 181, 71, .06); }
  .pn-bar { position: fixed; display: flex; align-items: center; gap: 6px; height: 26px; padding: 0 8px; border: 1px solid var(--c); border-radius: 8px 8px 0 0; background: rgba(5, 16, 28, .94); color: var(--text); font: 700 10.5px var(--mono); letter-spacing: .12em; cursor: grab; pointer-events: auto; box-sizing: border-box; touch-action: none; user-select: none; box-shadow: 0 4px 14px rgba(0,0,0,.55); }
  .pn-bar:active { cursor: grabbing; }
  .pn-bar b { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--c); }
  .pn-bar small { font: 600 9.5px var(--ui); opacity: .75; letter-spacing: .04em; white-space: nowrap; }
  .pn-bar button { background: rgba(var(--c-rgb), .12); border: 1px solid var(--line); border-radius: 5px; color: var(--text); cursor: pointer; font: 700 11px var(--mono); padding: 1px 6px; opacity: .9; }
  .pn-bar button:hover { border-color: var(--c); color: var(--c); opacity: 1; }
  .pn-grip { position: fixed; display: grid; place-items: center; width: 22px; height: 22px; border: 1px solid var(--c); border-radius: 6px; background: rgba(5, 16, 28, .95); color: var(--c); font: 700 12px/1 var(--mono); pointer-events: auto; touch-action: none; user-select: none; box-shadow: 0 2px 10px #000; }
  .pn-grip:hover { background: var(--c); color: #04101a; }
  .pn-grip.ew { cursor: ew-resize; width: 18px; height: 44px; border-radius: 8px; }
  .pn-grip.ns { cursor: ns-resize; width: 54px; height: 18px; border-radius: 8px; }
  .pn-grip.nwse { cursor: nwse-resize; }
  .pn-guida { position: fixed; background: #ff4fd8; pointer-events: none; z-index: 42; box-shadow: 0 0 8px #ff4fd8; }
  .pn-guida.v { width: 2px; top: 0; bottom: 0; }
  .pn-guida.o { height: 2px; left: 0; right: 0; }
  .pn-drop { position: fixed; border: 2px dashed var(--ok); border-radius: 12px; background: rgba(93, 255, 176, .12); pointer-events: none; z-index: 41; display: grid; place-items: center; font: 700 13px var(--mono); letter-spacing: .16em; color: var(--ok); text-shadow: 0 2px 8px #000; }
  #pn-toast { position: fixed; left: 50%; bottom: 22px; transform: translateX(-50%); z-index: 45; display: none; padding: 9px 16px; border: 1px solid var(--c); border-radius: 10px; background: rgba(5, 14, 24, .97); color: var(--text); font: 600 13px var(--ui); box-shadow: 0 6px 20px #000; }
  #pn-tool { position: fixed; left: 50%; top: 8px; transform: translateX(-50%); z-index: 44; display: none; gap: 8px 12px; align-items: center; padding: 8px 14px; border: 1px solid var(--warn); border-radius: 12px; background: rgba(5, 14, 24, .97); font: 13px var(--ui); color: var(--text); box-shadow: 0 8px 24px #000; flex-wrap: wrap; max-width: 96vw; }
  body.pn-edit #pn-tool { display: flex; }
  #pn-tool b { color: var(--warn); font: 700 11px var(--mono); letter-spacing: .16em; }
  #pn-tool .hint { font-size: 12px; opacity: .82; }`;
  document.head.appendChild(css);

  const stile = () => (document.body.className.match(/stile-(\w+)/) || [])[1] || "completo";
  const lay = () => {
    const b = document.body.classList;
    if (b.contains("layout-sinapsi")) return "sinapsi";
    if (b.contains("layout-dash")) return "dash";
    if (b.contains("layout-chat")) return "chat";
    return "hud";
  };
  const chiave = () => stile() + "/" + lay();
  const leggi = (k, d) => { try { return JSON.parse(localStorage.getItem(k) || "") || d; } catch (_) { return d; } };
  const scrivi = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
  let CFG = leggi("pannelli_v3", {});
  const salva = () => scrivi("pannelli_v3", CFG);
  const cfgCorr = () => { const k = chiave(); return CFG[k] || (CFG[k] = {}); };
  const inEdit = () => document.body.classList.contains("pn-edit");
  const attivo = () => !document.body.classList.contains("mini") && innerWidth >= 1000;

  window.pannelliBloccato = () => !inEdit();
  window.pannelliSblocca = () => sblocca();
  window.pannelliBlocca = () => blocca();
  window.pannelliLibero = () => false;   // nessun pannello viene mai staccato fuori dalla griglia

  const snapVal = (v, targets) => {
    for (const t of targets) if (Math.abs(v - t) <= SOGLIA) return { v: t, snap: t };
    return { v: Math.round(v), snap: null };
  };

  function pulisciLegacy() {
    document.querySelectorAll(".pn-free, .pn-hid, [data-pn-free]").forEach(e => {
      delete e.dataset.pnFree;
      e.classList.remove("pn-free", "pn-hid");
      ["left", "top", "width", "height", "right", "bottom"].forEach(k => e.style.removeProperty(k));
    });
    [...document.body.classList].filter(c => c.startsWith("pn-off-")).forEach(c => document.body.classList.remove(c));
  }

  function applica(senzaOv) {
    pulisciLegacy();
    if (!attivo() && inEdit()) blocca();
    const c = attivo() ? (CFG[chiave()] || {}) : {};
    const root = document.documentElement.style, b = document.body.classList;
    const L = lay();

    // 1) Scambio magnetico Sinistra <-> Destra
    b.toggle("pn-swap", !!c.swapLR);

    // 2) Larghezze magnetiche delle colonne laterali
    if (L === "sinapsi") {
      if (c.wL) root.setProperty("--sg-w-l", Math.max(220, Math.min(440, c.wL)) + "px"); else root.removeProperty("--sg-w-l");
      if (c.wR) root.setProperty("--sg-w-r", Math.max(220, Math.min(440, c.wR)) + "px"); else root.removeProperty("--sg-w-r");
      root.removeProperty("--pw-l"); root.removeProperty("--pw-r");
    } else {
      if (c.wL) root.setProperty("--pw-l", Math.max(220, Math.min(440, c.wL)) + "px"); else root.removeProperty("--pw-l");
      if (c.wR) root.setProperty("--pw-r", Math.max(220, Math.min(440, c.wR)) + "px"); else root.removeProperty("--pw-r");
      root.removeProperty("--sg-w-l"); root.removeProperty("--sg-w-r");
    }

    // 3) Altezza magnetica del blocco Chat (in Scena e Cervello)
    if (L === "sinapsi") {
      if (c.hChat) root.setProperty("--sg-log", Math.max(95, Math.min(360, c.hChat)) + "px"); else root.removeProperty("--sg-log");
      root.removeProperty("--hud-log");
    } else if (L === "hud") {
      if (c.hChat) root.setProperty("--hud-log", Math.max(100, Math.min(380, c.hChat)) + "px"); else root.removeProperty("--hud-log");
      root.removeProperty("--sg-log");
    } else {
      root.removeProperty("--sg-log"); root.removeProperty("--hud-log");
    }

    // 4) Posizione magnetica barra Indicatori (KPI: in alto o in basso)
    b.toggle("pn-kpi-bot", !!c.kpiBot && (L === "dash" || L === "chat"));

    // 5) Aggiorna calcoli dipendenti (Avatar, Ciondolo, Sinapsi)
    if (typeof window.aggiornaFondoMain === "function") window.aggiornaFondoMain();
    requestAnimationFrame(() => {
      if (typeof window.aggiornaFondoMain === "function") window.aggiornaFondoMain();
      if (typeof window.sgAvatar === "function") window.sgAvatar();
      if (typeof window.placeAvatar === "function") window.placeAvatar();
      if (typeof window.posCiondolo === "function") window.posCiondolo();
      if (typeof window.hudPos === "function") window.hudPos();
    });
    if (!senzaOv && !trascina && inEdit()) disegna();
  }
  window.pnApplica = applica;

  // ------------------------------------------------------------------ Interfaccia di Disposizione Magnetica
  let ov = null, tool = null, raf = 0, trascina = false, storia = [];
  const istantanea = () => { storia.push(JSON.stringify(CFG[chiave()] || {})); if (storia.length > 30) storia.shift(); };
  function scheletro() {
    if (ov) return;
    ov = document.createElement("div"); ov.id = "pn-ov"; document.body.appendChild(ov);
    tool = document.createElement("div"); tool.id = "pn-tool"; document.body.appendChild(tool);
  }
  function toast(t) {
    scheletro();
    let m = $("pn-toast");
    if (!m) { m = document.createElement("div"); m.id = "pn-toast"; document.body.appendChild(m); }
    m.textContent = "🧲 " + t; m.style.display = "block";
    clearTimeout(toast.t); toast.t = setTimeout(() => { m.style.display = "none"; }, 2600);
  }
  function mostraGuida(gx, gy, dropRect, dropTxt) {
    ov.querySelectorAll(".pn-guida, .pn-drop").forEach(g => g.remove());
    if (gx != null) { const g = document.createElement("div"); g.className = "pn-guida v"; g.style.left = Math.round(gx) + "px"; ov.appendChild(g); }
    if (gy != null) { const g = document.createElement("div"); g.className = "pn-guida o"; g.style.top = Math.round(gy) + "px"; ov.appendChild(g); }
    if (dropRect) {
      const d = document.createElement("div"); d.className = "pn-drop";
      d.style.cssText = `left:${Math.round(dropRect.left)}px;top:${Math.round(dropRect.top)}px;width:${Math.round(dropRect.width)}px;height:${Math.round(dropRect.height)}px`;
      d.textContent = dropTxt || "🧲 AGGANCIA QUI";
      ov.appendChild(d);
    }
  }

  const visibile = e => { if (!e) return false; const r = e.getBoundingClientRect(); return getComputedStyle(e).display !== "none" && r.width > 36 && r.height > 20; };
  function elAvatar() {
    const sel = ["#vavatar", "#cavatar", "#orbcanvas", "#sinapsicanvas", "#geomcanvas", "#avatar"];
    for (const s of sel) { const e = document.querySelector(s); if (e && visibile(e)) return e; }
    return null;
  }

  function creaBox(r, titolo, info, onReset) {
    const cor = document.createElement("div"); cor.className = "pn-cornice";
    cor.style.cssText = `left:${Math.round(r.left)}px;top:${Math.round(r.top)}px;width:${Math.round(r.width)}px;height:${Math.round(r.height)}px`;
    const bar = document.createElement("div"); bar.className = "pn-bar";
    bar.style.cssText = `left:${Math.round(r.left)}px;top:${Math.max(0, Math.round(r.top))}px;width:${Math.min(Math.round(r.width), innerWidth - Math.round(r.left))}px`;
    bar.innerHTML = `<b>⠿ ${esc(titolo)}</b>${info ? `<small>${esc(info)}</small>` : ""}<button title="Riporta alla posizione e misura predefinita" data-k="reset">⚓</button>`;
    bar.querySelector('[data-k="reset"]').onclick = ev => { ev.stopPropagation(); istantanea(); onReset(); salva(); applica(); toast(titolo + " riportato al posto predefinito."); };
    bar.ondblclick = ev => { if (ev.target.tagName !== "BUTTON") { istantanea(); onReset(); salva(); applica(); toast(titolo + " riportato al posto predefinito."); } };
    ov.append(cor, bar);
    return { cor, bar };
  }

  function disegna() {
    scheletro();
    ov.innerHTML = "";
    const L = lay(), c = cfgCorr();

    // 1) PANNELLI LATERALI (Sistema/Casa oppure Sinapsi Sinistra/Destra)
    const sxEl = L === "sinapsi" ? $("sg-left") : $("p-sys");
    const dxEl = L === "sinapsi" ? $("sg-right") : $("p-home");
    const sxNome = L === "sinapsi" ? "Cervello · Viste e Ispettore" : "Sistema e Schede IA";
    const dxNome = L === "sinapsi" ? "Cervello · Avatar e Controlli" : "Casa e Videosorveglianza";

    const bindLaterale = (el, altroEl, nome, isLeftOrig) => {
      if (!visibile(el)) return;
      const r = el.getBoundingClientRect();
      const sulLatoSx = r.left < innerWidth / 2;
      const propW = sulLatoSx ? "wL" : "wR";
      const defW = L === "sinapsi" ? (sulLatoSx ? 280 : 270) : (typeof T !== "undefined" && T.pw ? T.pw : 300);
      const { cor, bar } = creaBox(r, nome, `${Math.round(r.width)} px · trascina per scambiare lato`, () => {
        delete c[propW];
        if ((isLeftOrig && !sulLatoSx) || (!isLeftOrig && sulLatoSx)) delete c.swapLR;
      });
      // Trascinamento barra: scambio magnetico Sinistra <-> Destra
      if (visibile(altroEl)) {
        bar.onpointerdown = ev => {
          if (ev.target.tagName === "BUTTON") return;
          ev.preventDefault(); bar.setPointerCapture(ev.pointerId); trascina = true; cor.classList.add("attiva");
          const rAltro = altroEl.getBoundingClientRect();
          let vuoleSwap = false;
          bar.onpointermove = m => {
            vuoleSwap = sulLatoSx ? (m.clientX > innerWidth * 0.52) : (m.clientX < innerWidth * 0.48);
            mostraGuida(innerWidth / 2, null, vuoleSwap ? rAltro : null, vuoleSwap ? "🧲 SCAMBIA CON L'ALTRO LATO" : "");
          };
          bar.onpointerup = () => {
            bar.onpointermove = bar.onpointerup = null; trascina = false; cor.classList.remove("attiva"); mostraGuida(null, null);
            if (vuoleSwap) { istantanea(); c.swapLR = !c.swapLR; salva(); applica(); toast("Pannelli laterali scambiati magneticamente."); }
            else disegna();
          };
        };
      }
      // Maniglia laterale interna per la larghezza
      const gr = document.createElement("div"); gr.className = "pn-grip ew"; gr.title = "Trascina per stringere o allargare la colonna";
      gr.textContent = "↔";
      const gx = sulLatoSx ? (r.right - 10) : (r.left - 8);
      gr.style.cssText = `left:${Math.round(gx)}px;top:${Math.round(r.top + r.height / 2 - 22)}px`;
      ov.appendChild(gr);
      gr.onpointerdown = ev => {
        ev.preventDefault(); gr.setPointerCapture(ev.pointerId); trascina = true; istantanea(); cor.classList.add("attiva");
        const x0 = ev.clientX, w0 = r.width, wAltro = visibile(altroEl) ? Math.round(altroEl.getBoundingClientRect().width) : defW;
        gr.onpointermove = m => {
          const raw = w0 + (sulLatoSx ? (m.clientX - x0) : (x0 - m.clientX));
          const lim = Math.max(220, Math.min(440, raw));
          const sn = snapVal(lim, [defW, 260, 300, 340, wAltro]);
          c[propW] = sn.v;
          applica(true);
          const nr = el.getBoundingClientRect();
          cor.style.left = Math.round(nr.left) + "px"; cor.style.width = Math.round(nr.width) + "px";
          bar.style.left = Math.round(nr.left) + "px"; bar.style.width = Math.round(nr.width) + "px";
          const sm = bar.querySelector("small"); if (sm) sm.textContent = `${Math.round(nr.width)} px`;
          gr.style.left = Math.round(sulLatoSx ? (nr.right - 10) : (nr.left - 8)) + "px";
          mostraGuida(sn.snap ? (sulLatoSx ? nr.right : nr.left) : null, null);
        };
        gr.onpointerup = () => { gr.onpointermove = gr.onpointerup = null; trascina = false; mostraGuida(null, null); salva(); disegna(); };
      };
    };
    bindLaterale(sxEl, dxEl, sxNome, true);
    bindLaterale(dxEl, sxEl, dxNome, false);

    // 2) BARRA INDICATORI (#kpi in Plancia / Chat)
    const kpi = $("kpi");
    if (visibile(kpi) && (L === "dash" || L === "chat")) {
      const r = kpi.getBoundingClientRect();
      const { cor, bar } = creaBox(r, "Barra Indicatori (KPI)", c.kpiBot ? "In basso · trascina in alto" : "In alto · trascina in basso", () => { delete c.kpiBot; });
      bar.onpointerdown = ev => {
        if (ev.target.tagName === "BUTTON") return;
        ev.preventDefault(); bar.setPointerCapture(ev.pointerId); trascina = true; cor.classList.add("attiva");
        let destBot = !!c.kpiBot;
        bar.onpointermove = m => {
          destBot = m.clientY > innerHeight * 0.55;
          const dr = destBot ? { left: r.left, top: innerHeight - 76, width: r.width, height: 62 } : { left: r.left, top: 54, width: r.width, height: 62 };
          mostraGuida(null, innerHeight / 2, destBot !== !!c.kpiBot ? dr : null, destBot ? "🧲 AGGANCIA IN BASSO" : "🧲 AGGANCIA IN ALTO");
        };
        bar.onpointerup = () => {
          bar.onpointermove = bar.onpointerup = null; trascina = false; cor.classList.remove("attiva"); mostraGuida(null, null);
          if (destBot !== !!c.kpiBot) { istantanea(); c.kpiBot = destBot; salva(); applica(); toast(destBot ? "Indicatori agganciati in basso." : "Indicatori agganciati in alto."); }
          else disegna();
        };
      };
    }

    // 3) BLOCCO CHAT COESO (#cv-bar + #log + #dock + #chips)
    const log = $("log"), dock = $("dock"), cvBar = $("cv-bar");
    if (visibile(log) && visibile(dock)) {
      const rl = log.getBoundingClientRect(), rd = dock.getBoundingClientRect(), rc = visibile(cvBar) ? cvBar.getBoundingClientRect() : rl;
      const topY = Math.min(rc.top, rl.top), botY = rd.bottom, leftX = Math.min(rl.left, rd.left), rightX = Math.max(rl.right, rd.right);
      const rChat = { left: leftX, top: topY, width: rightX - leftX, height: botY - topY };
      const regolabileH = L === "sinapsi" || L === "hud";
      const { cor, bar } = creaBox(rChat, "Blocco Chat e Scrittura", regolabileH ? `Altezza ${Math.round(rl.height)} px · usa ↕ per regolare` : "Conversazione e barra comandi", () => { delete c.hChat; });
      if (regolabileH) {
        const gr = document.createElement("div"); gr.className = "pn-grip ns"; gr.title = "Trascina su o giù per alzare o abbassare la chat";
        gr.textContent = "↕";
        gr.style.cssText = `left:${Math.round(rChat.left + rChat.width / 2 - 27)}px;top:${Math.max(4, Math.round(rChat.top - 10))}px`;
        ov.appendChild(gr);
        const startResizeChat = ev => {
          if (ev.target.tagName === "BUTTON") return;
          ev.preventDefault(); (ev.currentTarget || gr).setPointerCapture(ev.pointerId); trascina = true; istantanea(); cor.classList.add("attiva");
          const y0 = ev.clientY, h0 = rl.height, defH = L === "sinapsi" ? 150 : 170;
          const move = m => {
            const raw = h0 + (y0 - m.clientY);
            const lim = Math.max(95, Math.min(360, raw));
            const sn = snapVal(lim, [defH, 130, 180, 230, 280]);
            c.hChat = sn.v;
            applica(true);
            const nrl = log.getBoundingClientRect(), nrd = dock.getBoundingClientRect(), nrc = visibile(cvBar) ? cvBar.getBoundingClientRect() : nrl;
            const nt = Math.min(nrc.top, nrl.top), nh = nrd.bottom - nt;
            cor.style.top = Math.round(nt) + "px"; cor.style.height = Math.round(nh) + "px";
            bar.style.top = Math.max(0, Math.round(nt)) + "px";
            const sm = bar.querySelector("small"); if (sm) sm.textContent = `Altezza ${Math.round(nrl.height)} px`;
            gr.style.top = Math.max(4, Math.round(nt - 10)) + "px";
            mostraGuida(null, sn.snap ? nt : null);
          };
          const up = () => {
            bar.onpointermove = bar.onpointerup = gr.onpointermove = gr.onpointerup = null;
            trascina = false; mostraGuida(null, null); salva(); disegna();
          };
          ev.currentTarget.onpointermove = move;
          ev.currentTarget.onpointerup = up;
        };
        gr.onpointerdown = startResizeChat;
        bar.onpointerdown = startResizeChat;
      }
    }

    // 4) AVATAR (in Plancia/Chat si aggancia ai 4 angoli; in Scena si centra e ridimensiona)
    if (L !== "sinapsi") {
      const av = elAvatar(), mn = document.querySelector("main");
      if (av && mn && visibile(mn)) {
        const r = av.getBoundingClientRect(), rm = mn.getBoundingClientRect();
        if (L === "dash" || L === "chat") {
          const angNomi = { tr: "Alto a destra", tl: "Alto a sinistra", br: "Basso a destra", bl: "Basso a sinistra" };
          const curAng = (typeof T !== "undefined" && T.dashAngolo) || "tr";
          const { cor, bar } = creaBox(r, "Avatar", `${angNomi[curAng] || "Angolo"} · ${Math.round(r.width)} px`, () => {
            if (typeof T !== "undefined") { T.dashAngolo = "tr"; T.dashAva = 150; store.set("tema", JSON.stringify(T)); applicaTema(); }
          });
          bar.onpointerdown = ev => {
            if (ev.target.tagName === "BUTTON") return;
            ev.preventDefault(); bar.setPointerCapture(ev.pointerId); trascina = true; cor.classList.add("attiva");
            let scelto = curAng;
            bar.onpointermove = m => {
              const dx = m.clientX >= rm.left + rm.width / 2;
              const giu = m.clientY >= rm.top + rm.height / 2;
              scelto = (giu ? "b" : "t") + (dx ? "r" : "l");
              const sz = (typeof T !== "undefined" && T.dashAva) || 150;
              const dr = {
                left: dx ? (rm.right - sz - 10) : (rm.left + 10),
                top: giu ? (rm.bottom - sz - 106) : (rm.top + 8),
                width: sz, height: sz
              };
              mostraGuida(rm.left + rm.width / 2, rm.top + rm.height / 2, dr, "🧲 " + angNomi[scelto].toUpperCase());
            };
            bar.onpointerup = () => {
              bar.onpointermove = bar.onpointerup = null; trascina = false; cor.classList.remove("attiva"); mostraGuida(null, null);
              if (typeof T !== "undefined" && scelto !== T.dashAngolo) {
                istantanea(); T.dashAngolo = scelto; store.set("tema", JSON.stringify(T)); applicaTema();
                toast("Avatar agganciato in " + angNomi[scelto].toLowerCase() + ".");
              }
              setTimeout(disegna, 60);
            };
          };
          const gr = document.createElement("div"); gr.className = "pn-grip nwse"; gr.title = "Trascina per cambiare la dimensione dell'avatar";
          gr.textContent = "⤡";
          gr.style.cssText = `left:${Math.round(r.right - 22)}px;top:${Math.round(r.bottom - 22)}px`;
          ov.appendChild(gr);
          gr.onpointerdown = ev => {
            ev.preventDefault(); gr.setPointerCapture(ev.pointerId); trascina = true; istantanea(); cor.classList.add("attiva");
            const x0 = ev.clientX, y0 = ev.clientY, d0 = (typeof T !== "undefined" && T.dashAva) || 150;
            gr.onpointermove = m => {
              const delta = Math.max(m.clientX - x0, m.clientY - y0);
              const sn = snapVal(Math.max(105, Math.min(230, d0 + delta)), [130, 150, 170, 200]);
              if (typeof T !== "undefined") { T.dashAva = sn.v; store.set("tema", JSON.stringify(T)); applicaTema(); }
              const nr = av.getBoundingClientRect();
              cor.style.cssText = `left:${Math.round(nr.left)}px;top:${Math.round(nr.top)}px;width:${Math.round(nr.width)}px;height:${Math.round(nr.height)}px`;
              bar.style.left = Math.round(nr.left) + "px"; bar.style.top = Math.max(0, Math.round(nr.top)) + "px"; bar.style.width = Math.round(nr.width) + "px";
              gr.style.left = Math.round(nr.right - 22) + "px"; gr.style.top = Math.round(nr.bottom - 22) + "px";
            };
            gr.onpointerup = () => { gr.onpointermove = gr.onpointerup = null; trascina = false; disegna(); };
          };
        } else if (L === "hud") {
          const rStage = { left: rm.left + 8, top: rm.top + 6, width: rm.width - 16, height: Math.max(160, (log ? log.getBoundingClientRect().top : rm.bottom) - rm.top - 16) };
          const { cor, bar } = creaBox(rStage, "Palcoscenico Avatar", `Scala ${(typeof T !== "undefined" && T.avaS) || 100}% · trascina per centrare`, () => {
            if (typeof T !== "undefined") { T.avaX = 0; T.avaY = 0; T.avaS = 100; store.set("tema", JSON.stringify(T)); applicaTema(); }
          });
          bar.onpointerdown = ev => {
            if (ev.target.tagName === "BUTTON") return;
            ev.preventDefault(); bar.setPointerCapture(ev.pointerId); trascina = true; istantanea(); cor.classList.add("attiva");
            const x0 = ev.clientX, y0 = ev.clientY, ax0 = (typeof T !== "undefined" && T.avaX) || 0, ay0 = (typeof T !== "undefined" && T.avaY) || 0;
            bar.onpointermove = m => {
              const sx = snapVal(Math.max(-260, Math.min(260, ax0 + m.clientX - x0)), [0]);
              const sy = snapVal(Math.max(-180, Math.min(180, ay0 + m.clientY - y0)), [0]);
              if (typeof T !== "undefined") { T.avaX = sx.v; T.avaY = sy.v; applicaTema(); }
              mostraGuida(sx.snap === 0 ? rm.left + rm.width / 2 : null, sy.snap === 0 ? rStage.top + rStage.height / 2 : null);
            };
            bar.onpointerup = () => {
              bar.onpointermove = bar.onpointerup = null; trascina = false; mostraGuida(null, null);
              if (typeof T !== "undefined") store.set("tema", JSON.stringify(T));
              disegna();
            };
          };
          const gr = document.createElement("div"); gr.className = "pn-grip nwse"; gr.title = "Trascina per ingrandire o rimpicciolire l'avatar";
          gr.textContent = "⤡";
          gr.style.cssText = `left:${Math.round(rStage.left + rStage.width - 24)}px;top:${Math.round(rStage.top + rStage.height - 24)}px`;
          ov.appendChild(gr);
          gr.onpointerdown = ev => {
            ev.preventDefault(); gr.setPointerCapture(ev.pointerId); trascina = true; istantanea(); cor.classList.add("attiva");
            const y0 = ev.clientY, s0 = (typeof T !== "undefined" && T.avaS) || 100;
            gr.onpointermove = m => {
              const sn = snapVal(Math.max(55, Math.min(165, s0 + Math.round((m.clientY - y0) * 0.4))), [100, 85, 115, 130]);
              if (typeof T !== "undefined") { T.avaS = sn.v; applicaTema(); }
              const sm = bar.querySelector("small"); if (sm) sm.textContent = `Scala ${sn.v}%`;
            };
            gr.onpointerup = () => {
              gr.onpointermove = gr.onpointerup = null; trascina = false;
              if (typeof T !== "undefined") store.set("tema", JSON.stringify(T));
              disegna();
            };
          };
        }
      }
    }

    // 5) TOOLKIT IT (#tk-dock)
    const tk = $("tk-dock");
    if (visibile(tk)) {
      const r = tk.getBoundingClientRect();
      creaBox(r, "Toolkit IT", "Usa ⇄ o il bordo per spostare/allargare", () => {
        try {
          const st = JSON.parse(localStorage.getItem("toolkit_v1") || "{}");
          st.side = "dx"; st.w = 340; localStorage.setItem("toolkit_v1", JSON.stringify(st));
          if (typeof window.tkApplica === "function") location.reload();
        } catch (_) {}
      });
    }

    // Barra di controllo superiore
    const k = chiave();
    tool.innerHTML = `<b>🔓 DISPOSIZIONE MAGNETICA · ${esc(k.replace("/", " · ").toUpperCase())}</b>
      <span class="hint">Trascina le barre ⠿ per scambiare i lati o gli angoli · Trascina ↔ ↕ ⤡ per ridimensionare senza sovrapposizioni</span>
      ${L !== "chat" ? '<button class="btn sm" id="pn-swap">⇄ Scambia lati</button>' : ""}
      <button class="btn sm" id="pn-und" ${storia.length ? "" : "disabled"}>↶ Annulla</button>
      <button class="btn sm" id="pn-rip">⚓ Ripristina predefiniti</button>
      <button class="btn ok sm" id="pn-blocca">🔒 Blocca</button>`;
    if ($("pn-swap")) $("pn-swap").onclick = () => { istantanea(); const c = cfgCorr(); c.swapLR = !c.swapLR; salva(); applica(); toast("Colonne laterali scambiate magneticamente."); };
    $("pn-und").onclick = () => { const u = storia.pop(); if (u === undefined) return; CFG[chiave()] = JSON.parse(u); salva(); applica(); };
    $("pn-rip").onclick = () => {
      istantanea(); delete CFG[chiave()]; salva();
      if (typeof T !== "undefined") {
        T.showL = true; T.showR = true; T.showLog = true; T.showAvatar = true; T.showChips = true;
        T.avaX = 0; T.avaY = 0; T.avaS = 100; T.dashAngolo = "tr"; T.dashAva = 150;
        store.set("tema", JSON.stringify(T)); applicaTema();
      }
      applica(); toast("Disposizione riportata ai valori predefiniti.");
    };
    $("pn-blocca").onclick = () => blocca();
  }

  function sblocca() {
    if (!attivo() || inEdit()) return;
    storia = []; document.body.classList.add("pn-edit"); aggiornaTasto(); disegna();
    raf = setInterval(() => { if (inEdit() && !trascina) disegna(); }, 800);
  }
  function blocca() {
    document.body.classList.remove("pn-edit"); clearInterval(raf);
    if (ov) ov.innerHTML = "";
    aggiornaTasto();
  }
  document.addEventListener("keydown", ev => { if (ev.key === "Escape" && inEdit() && !document.querySelector(".win.open")) blocca(); });

  const LUC_CHIUSO = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';
  const LUC_APERTO = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.5-2"/></svg>';
  function aggiornaTasto() {
    const b = $("pn-btn"); if (!b) return;
    const a = inEdit();
    b.classList.toggle("aperto", a);
    b.innerHTML = (a ? LUC_APERTO : LUC_CHIUSO) + '<span class="lbl">' + (a ? "SBLOCCATA" : "DISPOSIZIONE") + "</span>";
    b.title = a ? "Lucchetto APERTO: trascina le sezioni magnetiche o ridimensionale. Clic per bloccare." : "Lucchetto CHIUSO: tutto è fisso al suo posto. Clic per sbloccare e regolare le sezioni.";
  }
  function tasto() {
    if ($("pn-btn")) return;
    const ref = $("lay-btn"); if (!ref) return;
    const b = document.createElement("button"); b.className = "ib hb"; b.dataset.g = "vista"; b.id = "pn-btn";
    b.onclick = () => inEdit() ? blocca() : sblocca();
    ref.insertAdjacentElement("afterend", b); aggiornaTasto();
  }

  let pnAvviato = false;
  const avvia = () => {
    if (pnAvviato) return; pnAvviato = true;
    tasto(); if (!$("pn-btn")) setTimeout(tasto, 500);
    applica();
    let t = 0, ultK = attivo() + "|" + chiave();
    new MutationObserver(() => {
      const k = attivo() + "|" + chiave();
      if (k === ultK) return; ultK = k;
      cancelAnimationFrame(t); t = requestAnimationFrame(() => applica(true));
    }).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  };
  if (document.readyState === "loading") window.addEventListener("DOMContentLoaded", avvia); else avvia();
  window.addEventListener("load", () => { tasto(); applica(true); });
  let rzRaf = 0;
  window.addEventListener("resize", () => { cancelAnimationFrame(rzRaf); rzRaf = requestAnimationFrame(() => { applica(true); if (inEdit()) disegna(); }); });
})();
