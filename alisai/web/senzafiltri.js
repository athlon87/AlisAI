/* ======================= Senza filtri =======================
   Si apre dal selettore dei modi. Backend: alisai/senza_filtri.py, POST /api/senzafiltri (solo proprietario).
   La chiave resta in sessionStorage e si presenta al websocket PRIMA di ogni invio: così un messaggio scritto credendo di essere
   «senza filtri» non finisce mai all'Alisa normale (il server lo rifiuta se la chiave è scaduta). */
(function () {
  if (window.sfPannello) return;
  const css = document.createElement("style");
  css.textContent = `
  #sf-barra { position: fixed; z-index: 79; top: 6px; left: 50%; transform: translateX(-50%); display: none; align-items: center; gap: 10px; max-width: calc(100vw - 16px);
    padding: 6px 8px 6px 14px; border-radius: 18px; background: #2a1500; border: 1px solid var(--warn); color: var(--warn); font: 600 13px var(--ui); white-space: nowrap; }
  #sf-barra.on { display: flex; } #sf-barra span { overflow: hidden; text-overflow: ellipsis; }
  #sf-barra button { flex: none; min-height: 28px; padding: 0 12px; border-radius: 14px; border: 1px solid var(--warn); background: transparent; color: var(--warn); cursor: pointer; font: 600 12px var(--ui); }
  body.mini #sf-barra { padding: 2px 4px 2px 8px; gap: 6px; font-size: 11px; }
  #sf-velo { position: fixed; inset: 0; z-index: 80; display: flex; align-items: center; justify-content: center; padding: 12px; background: rgba(0,0,0,.65); }
  #sf-box { width: min(420px, 100%); max-height: 90vh; overflow-y: auto; padding: 16px; border-radius: 14px; background: #04101a; border: 1px solid var(--c); color: var(--text); font: 14px/1.45 var(--ui); }
  #sf-box h3 { margin: 0 0 8px; } #sf-box select, #sf-box input { width: 100%; box-sizing: border-box; min-height: 42px; margin-top: 8px; padding: 8px 10px; background: #020a12; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px var(--ui); }
  #sf-box .az { display: flex; gap: 8px; justify-content: flex-end; margin-top: 12px; flex-wrap: wrap; }
  #sf-box button { min-height: 42px; padding: 0 16px; border-radius: 10px; border: 1px solid var(--line); background: rgba(var(--c-rgb), .08); color: var(--text); cursor: pointer; font: 600 14px var(--ui); }
  #sf-box button.pri { border-color: var(--c); background: rgba(var(--c-rgb), .2); } #sf-box small { display: block; margin-top: 8px; color: var(--muted); } #sf-box .err { color: var(--bad); margin-top: 8px; }`;
  document.head.appendChild(css);

  const barra = document.createElement("div"); barra.id = "sf-barra"; barra.setAttribute("role", "status"); document.body.appendChild(barra);
  const leggi = () => { try { return sessionStorage.getItem("sf_chiave") || ""; } catch (_) { return ""; } };
  let chiave = leggi(), fine = 0, nome = "", scaduta = false;
  const salva = v => { chiave = v; try { v ? sessionStorage.setItem("sf_chiave", v) : sessionStorage.removeItem("sf_chiave"); } catch (_) {} };

  const invia = WebSocket.prototype.send;
  const presenta = s => { s.__sf = chiave; invia.call(s, JSON.stringify({ type: "senza_filtri", chiave })); };
  WebSocket.prototype.send = function (dati) {
    if (chiave && this.__sf !== chiave && /\/ws(\?|$)/.test(this.url)) presenta(this);
    return invia.call(this, dati);
  };
  const subito = () => { if (typeof ws !== "undefined" && ws && ws.readyState === 1) presenta(ws); };

  const corto = m => m.split("/").pop().replace(/-?abliterated/i, "");
  function disegna() {
    barra.classList.toggle("on", !!chiave);
    if (!chiave) return;
    const min = Math.max(0, Math.ceil((fine - Date.now()) / 60000));
    barra.innerHTML = scaduta ? `<span>Senza filtri si è spento</span><button>Ok</button>`
      : `<span>🔓 SENZA FILTRI · ${esc(corto(nome))}${fine ? " · " + min + " min" : ""}</span><button>Spegni</button>`;
    barra.querySelector("button").onclick = chiudi;
    posiziona();
  }
  function posiziona() {   // appena sopra il campo di scrittura: in alto coprirebbe i pulsanti dell'intestazione
    const campo = document.getElementById("input"), r = campo && (campo.closest(".bar") || campo.parentElement).getBoundingClientRect();
    const visibile = !document.body.classList.contains("mini") && r && r.height && r.bottom <= innerHeight + 4 && r.top > barra.offsetHeight + 12;
    barra.style.top = (visibile ? r.top - barra.offsetHeight - 6 : document.body.classList.contains("mini") ? 50 : 6) + "px";
  }
  addEventListener("resize", () => { if (chiave) posiziona(); });

  async function chiama(corpo) {
    const r = await fetch("/api/senzafiltri?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(j.detail || "non riuscito"); e.codice = r.status; throw e; }
    return j;
  }

  async function chiudi() {
    const eraAccesa = !scaduta;
    if (eraAccesa) { try { await chiama({ azione: "spegni" }); } catch (_) { barra.querySelector("span").textContent = "Non riesco a spegnere: riprova"; return; } }
    salva(""); scaduta = false; subito(); disegna();
  }

  async function controlla() {
    if (!chiave || scaduta) return disegna();
    try {
      const s = await chiama({ azione: "stato", chiave });
      if (s.mio) { nome = s.modello; fine = Date.now() + s.resta_s * 1000; } else scaduta = true;
    } catch (_) {}
    disegna();
  }

  window.sfPannello = async function () {
    document.getElementById("sf-velo")?.remove();
    const velo = document.createElement("div"); velo.id = "sf-velo"; velo.innerHTML = `<div id="sf-box" role="dialog" aria-label="Senza filtri"></div>`;
    document.body.appendChild(velo);
    velo.onclick = ev => { if (ev.target === velo) velo.remove(); };
    const box = velo.firstElementChild;
    const testa = `<h3>🔓 Senza filtri</h3><div>Un modello locale con meno rifiuti, solo per conversare, solo in questa finestra, per un'ora. Niente comandi di casa, strumenti, cloud, microfono o allegati, e la conversazione non viene salvata. Può inventare più del solito.</div>`;
    const chiudiBox = `<button id="sf-no">Chiudi</button>`;
    let s;
    try { s = await chiama({ azione: "stato", chiave }); }
    catch (e) {
      box.innerHTML = testa + (e.codice === 401
        ? `<input type="password" id="sf-tk" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Token del proprietario" aria-label="Token del proprietario"><small>Serve il token del proprietario. Resta solo su questo dispositivo.</small><div class="az">${chiudiBox}<button class="pri" id="sf-ok">Continua</button></div>`
        : `<div class="err">${esc(e.message)}</div><div class="az">${chiudiBox}</div>`);
      box.querySelector("#sf-no").onclick = () => velo.remove();
      const ok = box.querySelector("#sf-ok");
      if (ok) ok.onclick = () => { const v = box.querySelector("#sf-tk").value.trim(); if (v) { store.set("admin", v); window.sfPannello(); } };
      return;
    }
    if (!s.modelli.length) { box.innerHTML = testa + `<div class="err">Sul motore principale non c'è nessun modello senza filtri installato.</div><div class="az">${chiudiBox}</div>`; box.querySelector("#sf-no").onclick = () => velo.remove(); return; }
    const scelto = store.get("sf_modello") || s.modelli[0];
    box.innerHTML = testa + `<select id="sf-mod" aria-label="Modello">${s.modelli.map(m => `<option value="${esc(m)}"${m === scelto ? " selected" : ""}>${esc(m)}</option>`).join("")}</select>
      <small>La scheda cambia modello: la prima risposta arriva dopo qualche secondo. Se in casa qualcuno chiede qualcosa ad Alisa, torna il modello normale per lui.</small>
      <div class="err" id="sf-err"></div><div class="az">${chiudiBox}<button class="pri" id="sf-ok">${s.mio ? "Cambia modello" : "Accendi"}</button></div>`;
    box.querySelector("#sf-no").onclick = () => velo.remove();
    box.querySelector("#sf-ok").onclick = async () => {
      const modello = box.querySelector("#sf-mod").value;
      try {
        const r = await chiama({ azione: "accendi", modello });
        store.set("sf_modello", modello); salva(r.chiave); nome = r.modello; fine = Date.now() + r.resta_s * 1000; scaduta = false; subito(); disegna(); velo.remove();
      } catch (e) { box.querySelector("#sf-err").textContent = e.message; }
    };
  };

  subito(); controlla();
  setInterval(controlla, 20000);
  setInterval(() => { if (chiave) posiziona(); }, 1000);   // il campo di scrittura cambia altezza (caricamento, modi, rotazione)
})();
