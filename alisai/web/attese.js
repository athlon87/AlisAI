/* ======================= «Cosa aspetta te»: tutto ciò che chiede una tua decisione, in una sola scheda =======================
   Caricato da index.html (usa $, esc, authQ, adminQ, utente, impApri, lastTel, store). Backend: alisai/attese.py, GET /api/attese.
   Si apre dalla voce fissa «Cosa aspetta te» del menu del nome (profilo()) o con Attese.apri(). Il numero (badge) sta sul nome e nella voce del menu.
   È un riquadro ancorato sotto il nome: lascia liberi HUD, barra dei messaggi e player, e non si vede nel layout `mini`.
   Nei testi ci sono solo conteggi e nomi di componenti: mai nomi di persone né testi di conversazioni. */
(function () {
  if (window.Attese) return;
  const IC = { rebrain: "🔁", palestra: "🏋️", skill: "🧩", promemoria: "⏰", casa: "🏠", salute: "🚦", diario: "📖", costi: "💶" };
  const BTN = { rebrain: "Apri Rebrain", palestra: "Apri Palestra", skill: "Vai alle abilità", promemoria: "Vai alla chat", casa: "Chiedi a Alisa", salute: "Apri Diagnostica", diario: "Apri il Diario", costi: "Apri Budget e costi" };
  const css = document.createElement("style");
  css.textContent = `
  #att { position: fixed; z-index: 90; display: none; flex-direction: column; box-sizing: border-box; width: min(400px, calc(100vw - 16px)); background: #0b1722; border: 1px solid var(--line); border-radius: var(--rd, 10px);
    box-shadow: 0 12px 40px rgba(0, 0, 0, .55); color: var(--text); font: 13px/1.4 var(--ui); overflow: hidden; }
  #att.open { display: flex; }
  #att .at-h { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-bottom: 1px solid var(--line); } #att .at-h b { flex: 1; font: 700 14px var(--ui); }
  #att .at-h button, #att .at-v button { font: 600 12px var(--ui); color: var(--text); background: none; border: 1px solid var(--line); border-radius: 8px; padding: 5px 9px; cursor: pointer; min-height: 30px; }
  #att .at-h button:hover, #att .at-v button:hover { border-color: var(--c); color: var(--c); }
  #att .at-l { overflow-y: auto; padding: 6px 8px 8px; min-height: 0; }
  #att .at-v { display: flex; align-items: center; gap: 10px; padding: 9px 6px; border-bottom: 1px solid rgba(255, 255, 255, .06); } #att .at-v:last-child { border-bottom: 0; }
  #att .at-i { flex: none; width: 28px; text-align: center; font-size: 20px; } #att .at-t { flex: 1; min-width: 0; } #att .at-t b { display: block; font-weight: 600; overflow-wrap: anywhere; }
  #att .at-t small { display: block; opacity: .68; font-size: 11.5px; overflow-wrap: anywhere; } #att .at-v button { flex: none; max-width: 42%; }
  #att .at-v.alto .at-i { filter: drop-shadow(0 0 4px var(--bad, #ff6b6b)); }
  #att .at-vuoto { padding: 18px 12px; text-align: center; opacity: .8; } #att .at-f { padding: 6px 12px 9px; font-size: 11px; color: var(--muted); border-top: 1px solid var(--line); }
  .at-b { display: inline-block; min-width: 18px; padding: 0 5px; margin-left: 6px; border-radius: 9px; background: var(--c); color: #04101a; font: 700 11px/18px var(--ui); text-align: center; font-style: normal; }
  #who[data-att]::after { content: attr(data-att); display: inline-block; min-width: 16px; padding: 0 4px; margin-left: 6px; border-radius: 9px; background: var(--c); color: #04101a; font: 700 10.5px/16px var(--ui); text-align: center; vertical-align: middle; }
  body.mini #att, body.mini #who[data-att]::after { display: none !important; }
  @media (max-width: 700px) { #att { left: 8px !important; right: 8px; width: auto; } #att .at-v { flex-wrap: wrap; } #att .at-v button { max-width: none; margin-left: 38px; } }`;
  document.head.appendChild(css);

  const el = document.createElement("div"); el.id = "att"; el.setAttribute("role", "dialog"); el.setAttribute("aria-label", "Cosa aspetta te"); document.body.appendChild(el);
  let dati = { voci: [], conteggio: 0 }, ultimoErrore = false, vistoTel = null, preso = 0;

  const q = () => "?" + authQ() + (typeof adminQ === "function" ? adminQ() : "") + (typeof utente === "string" && utente ? "&utente=" + encodeURIComponent(utente) : "");
  const chiudi = () => el.classList.remove("open");

  function badge() {   // il numero sul nome e nella voce del menu
    const n = dati.conteggio || 0, who = $("who");
    if (who) { if (n > 0) who.dataset.att = n > 99 ? "99+" : n; else delete who.dataset.att; }
    const r = $("w-att");
    if (r) { const e = r.querySelector(".at-b"); if (e) e.remove(); if (n > 0) r.insertAdjacentHTML("beforeend", `<em class="at-b">${n > 99 ? "99+" : n}</em>`); }
  }

  async function carica(forza) {
    try {
      const r = await fetch("/api/attese" + q() + (forza ? "&forza=1" : ""), { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      dati = await r.json(); ultimoErrore = false; preso = Date.now();
    } catch (_) { ultimoErrore = true; }
    badge(); if (el.classList.contains("open")) disegna();
    return dati;
  }

  function posiziona() {   // sotto il nome, a destra; lascia libera la barra dei messaggi in basso
    const who = $("who"), r = who ? who.getBoundingClientRect() : { bottom: 48, right: innerWidth - 8 };
    const alto = Math.max(8, Math.min(r.bottom + 6, innerHeight - 200));
    el.style.top = alto + "px"; el.style.maxHeight = Math.max(180, innerHeight - alto - 150) + "px";
    el.style.left = innerWidth <= 700 ? "8px" : Math.max(8, Math.min(r.right - el.offsetWidth, innerWidth - el.offsetWidth - 8)) + "px";
  }

  function disegna() {
    const v = dati.voci || [];
    el.innerHTML = `<div class="at-h"><span>✅</span><b>Cosa aspetta te${v.length ? " · " + v.length : ""}</b><button type="button" data-az="agg" title="Rileggi adesso">↻</button><button type="button" data-az="x" aria-label="Chiudi">✕</button></div>` +
      `<div class="at-l">${ultimoErrore ? `<div class="at-vuoto">Non riesco a leggere l'elenco: riprova tra poco.</div>` : v.length ? v.map((x, i) =>
        `<div class="at-v ${x.peso >= 3 ? "alto" : ""}"><span class="at-i">${IC[x.tipo] || "•"}</span><div class="at-t"><b>${esc(x.titolo)}</b><small>${esc(x.dettaglio || "")}</small></div>` +
        `<button type="button" data-i="${i}">${esc(BTN[x.tipo] || "Apri")}</button></div>`).join("") : `<div class="at-vuoto">Niente da decidere: è tutto a posto.</div>`}</div>` +
      `<div class="at-f">Solo conteggi: nessun testo delle tue conversazioni.${preso ? " Aggiornato alle " + new Date(preso).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" }) + "." : ""}</div>`;
    el.querySelector("[data-az=x]").onclick = chiudi;
    el.querySelector("[data-az=agg]").onclick = () => carica(true);
    el.querySelectorAll("[data-i]").forEach(b => b.onclick = () => vai(v[+b.dataset.i]));
    posiziona();
  }

  function vai(x) {   // porta al posto giusto
    chiudi();
    const d = String(x.dove || "");
    if (d.startsWith("imp:") && typeof impApri === "function") {
      if (x.tipo === "diario") fetch("/api/attese" + q(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: "letto", tipo: "diario" }) }).then(() => carica(true)).catch(() => {});
      impApri(d.slice(4));
    } else if (d === "costi") {
      if (window.Costi) Costi.apri();
    } else if (d === "skill") {
      const p = $("pending"); if (p) { p.scrollIntoView({ block: "nearest" }); p.animate([{ outline: "2px solid var(--c)" }, { outline: "2px solid transparent" }], { duration: 1600 }); }
    } else if (d === "casa" || d === "chat") {
      const i = $("input"); if (i) { if (d === "casa" && !i.value) i.value = "Aiutami a configurare il dispositivo nuovo trovato da Home Assistant"; i.focus(); }
    }
  }

  function apri() {
    if (el.classList.contains("open")) return chiudi();
    disegna(); el.classList.add("open"); posiziona(); carica(true);
  }

  document.addEventListener("click", e => { if (el.classList.contains("open") && !el.contains(e.target) && !(e.target.closest && e.target.closest("#who-menu, #who"))) chiudi(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") chiudi(); });
  addEventListener("resize", () => { if (el.classList.contains("open")) posiziona(); });
  const menu = () => { const m = $("who-menu"); if (m) new MutationObserver(badge).observe(m, { childList: true }); return !!m; };
  if (!menu()) setTimeout(menu, 1500);

  // aggiornamento: il proprietario riceve il numero con la telemetria (ogni pochi secondi) e rilegge l'elenco solo se cambia; gli altri ogni minuto
  const admin = () => !!(window.store && store.get("admin"));
  setInterval(() => {
    if (document.hidden) return;
    const n = typeof lastTel !== "undefined" && lastTel ? lastTel.attese : undefined;
    if (admin() && typeof n === "number") { if (n !== vistoTel) { vistoTel = n; if (n !== dati.conteggio) carica(); } }
    else if (Date.now() - preso > 60000) carica();
  }, 5000);
  setTimeout(carica, 1500);
  window.Attese = { apri, chiudi, aggiorna: carica };
})();
