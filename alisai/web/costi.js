/* ======================= «Budget e costi»: quanto spendi con i servizi esterni, i tetti e dove stanno i limiti =======================
   Caricato da index.html (usa $, esc, authQ, adminQ, impApri, lastTel, store). Backend: alisai/costi.py, GET /api/costi (solo proprietario).
   Si apre dalla voce «Budget e costi» del menu del nome (profilo()) o con Costi.apri(). Il chip vicino al nome compare solo quando un tetto è
   all'80 % o raggiunto (e solo al proprietario). Riquadro ancorato sotto il nome: lascia liberi HUD, barra dei messaggi e player; nel layout `mini` non c'è.
   Nei dati ci sono solo date, nomi di servizi e modelli, token e cifre stimate: mai chiavi, mai testi di conversazioni. */
(function () {
  if (window.Costi) return;
  const css = document.createElement("style");
  css.textContent = `
  #cst { position: fixed; z-index: 90; display: none; flex-direction: column; box-sizing: border-box; width: min(430px, calc(100vw - 16px)); background: #0b1722; border: 1px solid var(--line); border-radius: var(--rd, 10px);
    box-shadow: 0 12px 40px rgba(0, 0, 0, .55); color: var(--text); font: 13px/1.4 var(--ui); overflow: hidden; }
  #cst.open { display: flex; }
  #cst .cs-h { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-bottom: 1px solid var(--line); } #cst .cs-h b { flex: 1; font: 700 14px var(--ui); }
  #cst button { font: 600 12px var(--ui); color: var(--text); background: none; border: 1px solid var(--line); border-radius: 8px; padding: 5px 9px; cursor: pointer; min-height: 30px; }
  #cst button:hover { border-color: var(--c); color: var(--c); }
  #cst .cs-b { overflow-y: auto; padding: 8px 12px 6px; min-height: 0; }
  #cst .cs-s { margin: 0 0 12px; } #cst .cs-s h4 { margin: 0 0 5px; font: 700 11px var(--ui); letter-spacing: .06em; text-transform: uppercase; opacity: .72; }
  #cst .cs-s h4 small { font-weight: 500; letter-spacing: 0; text-transform: none; opacity: .8; }
  #cst .cs-r { display: flex; align-items: baseline; gap: 8px; padding: 4px 0; border-bottom: 1px solid rgba(255, 255, 255, .06); } #cst .cs-r:last-child { border-bottom: 0; }
  #cst .cs-r b { flex: 1; min-width: 0; font-weight: 600; overflow-wrap: anywhere; } #cst .cs-r span { font-variant-numeric: tabular-nums; white-space: nowrap; opacity: .9; }
  #cst .cs-r small { display: block; font-weight: 400; opacity: .62; font-size: 11px; }
  #cst .cs-t { margin: 5px 0 8px; } #cst .cs-t div { display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 2px; }
  #cst .cs-bar { height: 7px; border-radius: 4px; background: rgba(255, 255, 255, .1); overflow: hidden; } #cst .cs-bar i { display: block; height: 100%; background: var(--c); border-radius: 4px; }
  #cst .cs-t.attenzione .cs-bar i { background: #ffb454; } #cst .cs-t.esaurito .cs-bar i { background: var(--bad, #ff6b6b); }
  #cst .cs-t.attenzione > div b { color: #ffb454; } #cst .cs-t.esaurito > div b { color: var(--bad, #ff6b6b); }
  #cst .cs-g { display: flex; align-items: flex-end; gap: 2px; height: 38px; margin-top: 4px; } #cst .cs-g i { flex: 1; min-height: 2px; background: var(--c); opacity: .7; border-radius: 2px 2px 0 0; }
  #cst .cs-v { padding: 14px 4px; text-align: center; opacity: .8; }
  #cst .cs-f { display: flex; align-items: center; gap: 8px; padding: 7px 12px 9px; font-size: 11px; color: var(--muted); border-top: 1px solid var(--line); } #cst .cs-f span { flex: 1; }
  #cst-chip { display: none; margin: 4px 0 0 4px; padding: 0 7px; border: 0; border-radius: 9px; background: #ffb454; color: #04101a; font: 700 10.5px/16px var(--ui); cursor: pointer; vertical-align: middle; white-space: nowrap; }
  #cst-chip.on { display: inline-block; } #cst-chip.esaurito { background: var(--bad, #ff6b6b); }
  .cs-m { display: inline-block; min-width: 18px; padding: 0 5px; margin-left: 6px; border-radius: 9px; background: #ffb454; color: #04101a; font: 700 11px/18px var(--ui); text-align: center; font-style: normal; }
  body.mini #cst, body.mini #cst-chip { display: none !important; }
  @media (max-width: 700px) { #cst { left: 8px !important; right: 8px; width: auto; } }`;
  document.head.appendChild(css);

  const el = document.createElement("div"); el.id = "cst"; el.setAttribute("role", "dialog"); el.setAttribute("aria-label", "Budget e costi"); document.body.appendChild(el);
  let dati = null, errore = false, preso = 0, owner = false;   // owner: il server ha risposto all'elenco dei costi (solo proprietario)

  const q = () => "?" + authQ() + (typeof adminQ === "function" ? adminQ() : "");
  const chiudi = () => el.classList.remove("open");
  const eur = x => (+x || 0) < 0.005 && (+x || 0) > 0 ? "meno di 0,01 €" : (+x || 0).toLocaleString("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " €";
  const num = x => (+x || 0).toLocaleString("it-IT");
  const TIPO = { consumo: "a consumo", gratis: "gratis con limiti", abbonamento: "abbonamento", "n.d.": "non misurabile" };
  const PER = { giorno: "oggi", mese: "questo mese", richieste: "richieste di oggi" };

  function chip(l, p) {   // il chip vicino al nome: solo all'80 % o più, e solo al proprietario
    const who = $("who"); if (!who) return;
    let c = $("cst-chip");
    if (!c) { c = document.createElement("button"); c.id = "cst-chip"; c.type = "button"; c.onclick = apri; who.insertAdjacentElement("afterend", c); }
    const on = !!(l && l !== "ok" && owner);
    c.className = on ? "on " + l : ""; c.textContent = on ? "€ " + p + "%" : ""; c.title = on ? "Budget e costi: tetto all'" + p + "%" : "";
    const r = $("w-costi");
    if (r) { const e = r.querySelector(".cs-m"); if (e) e.remove(); if (l && l !== "ok") r.insertAdjacentHTML("beforeend", `<em class="cs-m">${p}%</em>`); }
  }

  async function carica() {
    try {
      const r = await fetch("/api/costi" + q(), { cache: "no-store" });
      if (r.status === 401) { owner = false; chip("ok", 0); throw new Error(401); }
      if (!r.ok) throw new Error(r.status);
      owner = true; dati = await r.json(); errore = false; preso = Date.now();
      chip(dati.livello, Math.round((dati.pct || 0) * 100));
    } catch (_) { errore = true; }
    if (el.classList.contains("open")) disegna();
    return dati;
  }

  function tetti(d) {
    const l = d.limiti || [];
    if (!l.length) return `<div class="cs-v" style="padding:6px 0">Nessun tetto impostato. Dimmi «metti un limite di 5 euro al mese» o usa le Impostazioni.</div>`;
    return l.map(x => {
      const p = Math.min(100, Math.round(x.pct * 100)), r = x.periodo === "richieste";
      return `<div class="cs-t ${esc(x.livello)}"><div><span>${esc(x.nome)} · ${esc(PER[x.periodo] || x.periodo)}</span><b>${r ? num(x.speso) + " / " + num(x.tetto) : eur(x.speso) + " / " + eur(x.tetto)} · ${Math.round(x.pct * 100)}%</b></div><div class="cs-bar"><i style="width:${p}%"></i></div></div>`;
    }).join("");
  }

  function riga(x) {
    const det = x.tipo === "consumo" ? `${eur(x.oggi_eur)} oggi · ${eur(x.mese_eur)} mese` : x.tipo === "abbonamento" ? "non a consumo: nessun costo da stimare" : x.tipo === "n.d." ? "il costo dipende dal modello scelto in Hermes" : "costo zero";
    return `<div class="cs-r"><b>${esc(x.nome)}<small>${esc(TIPO[x.tipo] || x.tipo)}${x.modello ? " · " + esc(x.modello) : ""} · ${num(x.mese_n)} richieste nel mese${x.tipo === "consumo" ? (x.reale ? " · token veri" : " · stima sui caratteri") : ""}</small></b><span>${esc(det)}</span></div>`;
  }

  function disegna() {
    const d = dati;
    let corpo;
    if (errore && !d) corpo = `<div class="cs-v">Non riesco a leggere i costi: riprova tra poco.</div>`;
    else if (!d) corpo = `<div class="cs-v">Un attimo…</div>`;
    else if (!d.attivo) corpo = `<div class="cs-v">Il controllo dei costi è spento: lo riaccendi in Impostazioni → Budget e costi.</div>`;
    else {
      const cons = (d.servizi || []).filter(x => x.tipo === "consumo"), extra = (d.servizi || []).filter(x => x.tipo !== "consumo");
      const mx = Math.max(0.0001, ...(d.giorni || []).map(g => g.eur));
      corpo = `<div class="cs-s"><h4>Uso quotidiano · locale <small>sempre gratis, non si conta</small></h4></div>` +
        `<div class="cs-s"><h4>Pensiero a consumo · cloud <small>stime</small></h4>` +
        `<div class="cs-r"><b>Oggi</b><span>${eur(d.oggi.eur)}</span></div><div class="cs-r"><b>Questo mese</b><span>${eur(d.mese.eur)}</span></div>` +
        tetti(d) + (cons.length ? cons.map(riga).join("") : `<div class="cs-v" style="padding:6px 0">Nessuna spesa a consumo registrata questo mese.</div>`) +
        `<div class="cs-g" title="Ultimi 30 giorni">${(d.giorni || []).map(g => `<i style="height:${Math.max(3, Math.round(g.eur / mx * 100))}%" title="${esc(g.d)}: ${eur(g.eur)}"></i>`).join("")}</div></div>` +
        ((d.azioni || []).length ? `<div class="cs-s"><h4>Dove va il denaro <small>questo mese, per tipo di azione</small></h4>${d.azioni.map(a => `<div class="cs-r"><b>${esc(a.nome)}<small>${num(a.n)} richieste</small></b><span>${eur(a.eur)}</span></div>`).join("")}</div>` : "") +
        `<div class="cs-s"><h4>Extra opzionali <small>gratuiti con limiti, abbonamenti, Hermes</small></h4>${extra.length ? extra.map(riga).join("") : `<div class="cs-v" style="padding:6px 0">Nessun uso registrato.</div>`}</div>`;
    }
    el.innerHTML = `<div class="cs-h"><span>💶</span><b>Budget e costi</b><button type="button" data-az="agg" title="Rileggi adesso">↻</button><button type="button" data-az="x" aria-label="Chiudi">✕</button></div>` +
      `<div class="cs-b">${corpo}</div>` +
      `<div class="cs-f"><span>Cifre stimate (token veri quando il servizio li dà). Nessuna chiave, nessun testo.${preso ? " Aggiornato alle " + new Date(preso).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" }) + "." : ""}</span><button type="button" data-az="imp">Tetti e prezzi</button></div>`;
    el.querySelector("[data-az=x]").onclick = chiudi;
    el.querySelector("[data-az=agg]").onclick = carica;
    el.querySelector("[data-az=imp]").onclick = () => { chiudi(); if (typeof impApri === "function") impApri("Budget e costi"); };
    posiziona();
  }

  function posiziona() {   // sotto il nome, a destra; lascia libera la barra dei messaggi in basso
    const who = $("who"), r = who ? who.getBoundingClientRect() : { bottom: 48, right: innerWidth - 8 };
    const alto = Math.max(8, Math.min(r.bottom + 6, innerHeight - 200));
    el.style.top = alto + "px"; el.style.maxHeight = Math.max(180, innerHeight - alto - 150) + "px";
    el.style.left = innerWidth <= 700 ? "8px" : Math.max(8, Math.min(r.right - el.offsetWidth, innerWidth - el.offsetWidth - 8)) + "px";
  }

  function apri() {
    if (el.classList.contains("open")) return chiudi();
    if (window.Attese && Attese.chiudi) Attese.chiudi();
    disegna(); el.classList.add("open"); posiziona(); carica();
  }

  document.addEventListener("click", e => { if (el.classList.contains("open") && !el.contains(e.target) && !(e.target.closest && e.target.closest("#who-menu, #who"))) chiudi(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") chiudi(); });
  addEventListener("resize", () => { if (el.classList.contains("open")) posiziona(); });
  const menu = () => { const m = $("who-menu"); if (m) new MutationObserver(() => chip(dati && dati.livello, Math.round(((dati && dati.pct) || 0) * 100))).observe(m, { childList: true }); return !!m; };
  if (!menu()) setTimeout(menu, 1500);

  // il proprietario riceve livello e percentuale con la telemetria (senza cifre); i dettagli si leggono solo aprendo la scheda
  let visto = "";
  setInterval(() => {
    if (document.hidden) return;
    const t = typeof lastTel !== "undefined" && lastTel ? lastTel.costi : null, k = t ? t.l + t.p : "";
    if (k !== visto) { visto = k; chip(t ? t.l : "ok", t ? t.p : 0); }
  }, 5000);
  setTimeout(carica, 1500);
  window.Costi = { apri, chiudi, aggiorna: carica, owner: () => owner };
})();
