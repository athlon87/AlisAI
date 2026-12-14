/* ======================= Impostazioni → Avanzate → Riservatezza =======================
   Sola lettura: cosa resta in casa e cosa esce, a chi e con quali dati, letto dallo stato vero del programma.
   Gli interruttori stanno nel Centro permessi; qui non si cambia niente e non si vedono chiavi, token o indirizzi.
   Caricato da index.html (usa $, esc, authQ, adminQ, adminBox, impApri). Backend: alisai/riservatezza.py, GET /api/riservatezza (solo proprietario). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .rs-top { padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 10px 0; background: rgba(var(--c-rgb), .05); font: 13px/1.5 var(--ui); }
  .rs-top b { font: 700 15px var(--ui); } .rs-top.ok { border-color: var(--ok); }
  .rs-casa { margin: 6px 0 14px; padding: 0 0 0 20px; font: 13px/1.6 var(--ui); } .rs-casa li { margin: 2px 0; }
  .rs-g { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 270px), 1fr)); gap: 10px; margin: 6px 0 14px; }
  .rs-c { display: flex; flex-direction: column; gap: 6px; padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; background: rgba(var(--c-rgb), .05); font: 13px/1.45 var(--ui); min-width: 0; }
  .rs-c.spento { opacity: .7; } .rs-c.esce { border-color: var(--warn, #e0a030); }
  .rs-h { display: flex; align-items: center; gap: 10px; } .rs-i { font-size: 22px; flex: none; width: 28px; text-align: center; } .rs-n { flex: 1 1 auto; font-weight: 700; min-width: 0; overflow-wrap: anywhere; }
  .rs-b { flex: none; font: 700 11px var(--mono); letter-spacing: .06em; padding: 3px 8px; border-radius: 9px; border: 1px solid var(--line); white-space: nowrap; }
  .rs-c.esce .rs-b { border-color: var(--warn, #e0a030); color: var(--warn, #e0a030); } .rs-c.chiede .rs-b { border-color: var(--c); color: var(--c); } .rs-c.spento .rs-b { color: var(--ok); border-color: var(--ok); }
  .rs-r { font-size: 12.5px; overflow-wrap: anywhere; } .rs-r span { opacity: .6; } .rs-nota { font: 12px var(--mono); color: var(--muted); margin-top: auto; }
  .rs-reg { font: 13px/1.6 var(--ui); margin: 6px 0 14px; } .rs-reg td { padding: 2px 14px 2px 0; }`;
  document.head.appendChild(css);

  const ETICHETTA = { esce: "ESCE", chiede: "SOLO SE LO CHIEDI", spento: "NON ESCE" };

  window.impRiservatezzaPag = async function (c) {
    let d;
    try { const r = await fetch("/api/riservatezza?" + authQ() + adminQ()); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { return adminBox(c, "Riservatezza", () => impApri("Riservatezza")); }
    const reg = d.registro || { giorni: 7, uscite: 0, verso: [] };
    const carta = k => `<div class="rs-c ${esc(k.stato)}"><div class="rs-h"><span class="rs-i">${k.icona}</span><span class="rs-n">${esc(k.nome)}</span><span class="rs-b">${ETICHETTA[k.stato] || ""}</span></div>
      <div class="rs-r"><span>A chi:</span> ${esc(k.a_chi || "—")}</div><div class="rs-r"><span>Cosa:</span> ${esc(k.cosa || "—")}</div>${k.nota ? `<div class="rs-nota">${esc(k.nota)}</div>` : ""}</div>`;
    c.innerHTML = `<h3>Riservatezza</h3>
      <div class="avhelp">Cosa resta in casa e cosa esce, letto adesso dallo stato vero di Alisa. Qui non si cambia niente: gli interruttori sono nel <a href="#" id="rs-perm">Centro permessi</a>.</div>
      <div class="rs-top ${d.aperte ? "" : "ok"}"><b>${d.aperte ? `Adesso ${d.aperte === 1 ? "è aperta 1 via" : "sono aperte " + d.aperte + " vie"} verso l'esterno` : "Adesso niente esce da solo"}</b><br>
        ${d.a_richiesta} ${d.a_richiesta === 1 ? "altra si apre" : "altre si aprono"} solo quando lo chiedi tu.${d.tutto_locale ? " <b>🔒 Tutto locale</b> è acceso: chiude i servizi di IA esterni, non le altre vie." : ""}</div>
      <div class="cfg-g">RESTA SEMPRE IN CASA</div><ul class="rs-casa">${(d.in_casa || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>
      ${d.gruppi.map(g => `<div class="cfg-g">${esc(g.toUpperCase())}</div><div class="rs-g">${d.vie.filter(k => k.gruppo === g).map(carta).join("")}</div>`).join("")}
      <div class="cfg-g">ULTIMI ${reg.giorni} GIORNI</div>
      <div class="rs-reg">${reg.verso.length ? `<table>${reg.verso.map(v => `<tr><td>${esc(v.a_chi)}</td><td>${v.uscite} ${v.uscite === 1 ? "richiesta" : "richieste"}</td><td>${v.nascosti} dati nascosti</td><td>${v.bloccate ? v.bloccate + " fermate" : ""}</td></tr>`).join("")}</table>` : "Nessuna richiesta registrata verso i servizi di IA e le ricerche."}
        <div class="rs-nota">Il registro segna le domande alle IA esterne e le ricerche. Voce, meteo, posta e canali non vengono contati.</div></div>`;
    $("rs-perm").onclick = e => { e.preventDefault(); impApri("Centro permessi"); };
  };
})();
