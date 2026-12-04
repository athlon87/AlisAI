/* ======================= Impostazioni → Avanzate → Centro permessi =======================
   Una pagina a carte con le integrazioni e i permessi sparsi nelle Impostazioni: ognuna ha icona, descrizione e interruttore Connesso / Non connesso
   che vale subito. Non mostra mai chiavi, token o indirizzi. Caricato da index.html (usa $, esc, authQ, adminQ, IMP).
   Backend: alisai/permessi.py, GET/POST /api/permessi (solo proprietario). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .pm-tl { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 10px 0; background: rgba(var(--c-rgb), .05); }
  .pm-tl.on { border-color: var(--ok); background: rgba(var(--c-rgb), .12); } .pm-tl > div { flex: 1 1 220px; min-width: 0; font: 13px/1.45 var(--ui); } .pm-tl b { font: 700 14px var(--ui); letter-spacing: .06em; }
  .pm-g { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr)); gap: 10px; margin: 6px 0 14px; }
  .pm-c { display: flex; flex-direction: column; gap: 6px; padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; background: rgba(var(--c-rgb), .05); font: 13px/1.45 var(--ui); min-width: 0; }
  .pm-c.on { border-color: var(--ok); } .pm-c.off { opacity: .85; }
  .pm-h { display: flex; align-items: center; gap: 10px; } .pm-i { font-size: 22px; flex: none; width: 28px; text-align: center; } .pm-n { flex: 1 1 auto; font-weight: 700; min-width: 0; overflow-wrap: anywhere; }
  .pm-d { opacity: .78; font-size: 12.5px; } .pm-s { font: 12px var(--mono); color: var(--muted); margin-top: auto; display: flex; justify-content: space-between; gap: 8px; align-items: center; }
  .pm-c.on .pm-st { color: var(--ok); }
  .pm-sw { flex: none; position: relative; width: 46px; height: 26px; min-width: 46px; border-radius: 13px; border: 1px solid var(--line); background: rgba(255,255,255,.08); cursor: pointer; padding: 0; transition: background .15s; }
  .pm-sw::after { content: ""; position: absolute; top: 2px; left: 2px; width: 20px; height: 20px; border-radius: 50%; background: var(--muted); transition: transform .15s, background .15s; }
  .pm-sw[aria-checked="true"] { background: rgba(var(--c-rgb), .35); border-color: var(--ok); } .pm-sw[aria-checked="true"]::after { transform: translateX(20px); background: var(--ok); }
  .pm-sw:disabled { cursor: not-allowed; opacity: .45; } .pm-sw:focus-visible { outline: 2px solid var(--c); outline-offset: 2px; }`;
  document.head.appendChild(css);

  window.impPermessiPag = async function (c) {
    const q = "?" + authQ() + adminQ();
    const post = body => fetch("/api/permessi" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
    let d;
    try { const r = await fetch("/api/permessi" + q); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { return adminBox(c, "Centro permessi", () => impApri()); }
    const CONF = "Riapro l'uscita dei dati: Claude, FREE, Hermes e la voce tornano come prima di «tutto locale» e le domande potranno di nuovo uscire dal computer. Confermi?";
    const cambia = async (id, on, conferma) => {
      const r = await post({ id, on, conferma: !!conferma });
      if (r.serve_conferma) { if (confirm(r.msg || CONF)) return cambia(id, on, true); return disegna(d); }
      if (!r.ok && r.msg) alert(r.msg);
      disegna(r.stato || d);
    };
    function disegna(x) {
      d = x;
      const tl = !!d.tutto_locale;
      c.innerHTML = `<h3>Centro permessi</h3>
      <div class="avhelp">Tutto quello a cui Alisa è collegata e quello che può fare, in un posto solo. <b>Connesso</b> = il permesso c'è; <b>Non connesso</b> = tolto subito. Chiavi, token e indirizzi non si vedono qui e restano nelle Impostazioni.</div>
      <div class="pm-tl ${tl ? "on" : ""}"><div><b>🔒 TUTTO LOCALE</b><br>${tl ? "Attivo: Claude, FREE, Hermes e voce online sono spenti; niente esce dal tuo computer. Per spegnerlo ti chiedo conferma." : "Spento: i servizi esterni seguono le tue regole. Accendendolo il cervello resta solo quello di casa."}</div>
        <button class="pm-sw" role="switch" aria-checked="${tl}" aria-label="Tutto locale" id="pm-tl" title="${tl ? "Tutto locale attivo" : "Tutto locale spento"}"></button></div>
      ${d.gruppi.map(g => `<div class="cfg-g">${esc(g.toUpperCase())}</div><div class="pm-g">${d.carte.filter(k => k.gruppo === g).map(k => {
        const dis = k.fisso || !!k.blocco && !k.stato && /Bloccato|Non configurato|Nessun/.test(k.blocco);
        const lab = k.stato ? "Connesso" : "Non connesso";
        return `<div class="pm-c ${k.stato ? "on" : "off"}" data-id="${esc(k.id)}"><div class="pm-h"><span class="pm-i">${k.icona}</span><span class="pm-n">${esc(k.nome)}</span>
          <button class="pm-sw" role="switch" aria-checked="${k.stato}" aria-label="${esc(k.nome)}: ${lab}" data-id="${esc(k.id)}" ${dis ? "disabled" : ""}></button></div>
          <div class="pm-d">${esc(k.desc)}</div><div class="pm-s"><span class="pm-st">${k.nota ? esc(k.nota) : lab}</span>${k.blocco ? `<span>${esc(k.blocco)}</span>` : ""}</div></div>`; }).join("")}</div>`).join("")}`;
      $("pm-tl").onclick = () => cambia("tutto_locale", !tl, false);
      c.querySelectorAll(".pm-c .pm-sw").forEach(b => b.onclick = () => { const k = d.carte.find(z => z.id === b.dataset.id); if (k) cambia(k.id, !k.stato, false); });
    }
    disegna(d);
  };
})();
