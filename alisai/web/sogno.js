/* ======================= Impostazioni → Memoria e Mente → Sogno REM =======================
   Una sola pagina per ciò che Alisa fa di notte: un interruttore, quanto può decidere da sola, il rapporto del mattino, cosa decidere e cosa annullare.
   Sotto ci sono sempre Palestra, Rebrain e Wiki (con i loro orari): si vedono e si regolano una per una solo con «Sviluppatore» acceso.
   L'ora è una sola: Palestra all'ora scelta, Rebrain mezz'ora dopo, Wiki due ore dopo (gli stessi scarti degli orari di partenza).
   Usa $, esc, authQ, adminQ, IMP, impApri, labOn (index.html) e rvBanner, rvQ (revisione.js). Backend: /api/notte, /api/palestra, /api/rebrain, /api/impostazioni. */
window.impSognoPag = async function (c) {
  const q = "?" + authQ() + adminQ(), V = IMP.dati.valori;
  const leggi = u => fetch(u).then(r => { if (!r.ok) throw 0; return r.json(); });
  const salva = async valori => { await fetch("/api/impostazioni" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori, segreti: {} }) }); Object.assign(V, valori); };
  const ric = () => IMP.sez === "Sogno REM" && c.isConnected && impSognoPag(c);
  let nt = { anteprima: "" }, pal = { proposte: [] }, reb = { proposte: [] };
  try { nt = await leggi("/api/notte" + q); } catch (_) {}
  try { pal = await leggi("/api/palestra" + q); } catch (_) {}
  try { reb = await leggi("/api/rebrain" + rvQ()); } catch (_) {}
  if (!c.isConnected || IMP.sez !== "Sogno REM") return;

  const accesi = [V["palestra.attiva"], V["rebrain.notte"], V["wiki.attiva"]].filter(Boolean).length;
  const aut = String(V["rebrain.autonomia"] ?? "1");
  // un'ora sola per tutta la notte: i tre lavori partono in fila da lì
  const minuti = t => { const m = /^\s*(\d{1,2}):(\d{2})\s*$/.exec(String(t || "")); return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null; };
  const hhmm = n => { n = ((n % 1440) + 1440) % 1440; return String(Math.floor(n / 60)).padStart(2, "0") + ":" + String(n % 60).padStart(2, "0"); };
  const fila = t => ({ "palestra.ora": hhmm(t), "rebrain.ora_notte": hhmm(t + 30), "wiki.ora": hhmm(t + 120) });
  const inizio = minuti(V["palestra.ora"]) ?? 150, attesa = fila(inizio);
  const sparsi = Object.keys(attesa).some(k => minuti(V[k]) !== null && minuti(V[k]) !== minuti(attesa[k]));
  const regole = (pal.proposte || []).filter(p => p.stato === "nuova").slice(0, 5);
  const fatte = (reb.proposte || []).filter(p => p.stato === "applicata" && p.auto).sort((a, b) => (b.quando || 0) - (a.quando || 0)).slice(0, 5);
  const oltre = !["0", "1"].includes(aut) ? `<option value="${esc(aut)}" selected>Scelta da sviluppatore (livello ${esc(aut)})</option>` : "";
  c.innerHTML = `<h3>🌙 Sogno REM</h3>
    <div class="avhelp">Mentre dormiamo il cervello ripassa la giornata e fissa i ricordi: di notte Alisa fa lo stesso. Se nessuno la sta usando si mette alla prova, riordina ricordi e appunti e la mattina ti racconta cosa ha fatto.</div>
    <div class="cfg-r imp-r"><label>Sogna di notte${accesi && accesi < 3 ? ' <span class="cons">in parte acceso</span>' : ""}</label><label class="sw"><input type="checkbox" id="so-on" ${accesi ? "checked" : ""}><em></em><b>${accesi ? "ON" : "OFF"}</b></label><div class="n">Spento, di notte non parte nessuno di questi lavori. I ricordi e gli appunti restano dove sono.</div></div>
    <div class="cfg-r imp-r"><label>A che ora comincia${sparsi ? ' <span class="cons">orari scelti a mano</span>' : ""}</label><input type="text" id="so-inizio" value="${esc(hhmm(inizio))}"><div class="n">Formato 02:30. Da quell'ora fa tutto in fila, una cosa alla volta, e solo se nessuno la usa da mezz'ora.${sparsi ? " Adesso i tre lavori hanno orari scelti a mano: se cambi quest'ora tornano in fila." : ""}</div></div>
    <div class="cfg-r imp-r"><label>Cosa può decidere da sola</label><select id="so-aut"><option value="0" ${aut === "0" ? "selected" : ""}>Decido io: non applica nulla da sola</option><option value="1" ${aut === "1" ? "selected" : ""}>Normale: solo le cose tranquille o già provate</option>${oltre}</select><div class="n">Vale di giorno e di notte. Quello che applica da sola si può sempre annullare, e il resto aspetta il tuo parere.</div></div>
    <div class="cfg-r imp-r"><label>Racconto del mattino su Telegram</label><label class="sw"><input type="checkbox" id="so-tg" ${V["notte.telegram"] ? "checked" : ""}><em></em><b>${V["notte.telegram"] ? "ON" : "OFF"}</b></label><div class="n">Se non hai Telegram, lo trovi comunque qui sotto.</div></div>
    <div class="cfg-r imp-r"><label>A che ora arriva il racconto</label><input type="text" id="so-ora" value="${esc(V["notte.rapporto_ora"] || "07:30")}"><div class="n">Formato 07:30.</div></div>
    <div class="imp-sott">Questa notte</div>
    <div class="avhelp" style="white-space:pre-wrap">${esc(nt.anteprima || "Non c'è ancora niente da raccontare.")}</div>
    ${regole.length ? `<div class="imp-sott">Regole che aspettano il tuo parere</div>` + regole.map(p => `<div class="cfg-r imp-r"><label>${esc(p.testo)}</label><div><button class="btn sm ok" data-pal="approva" data-id="${esc(p.id)}">Approva</button> <button class="btn sm" data-pal="rifiuta" data-id="${esc(p.id)}">Rifiuta</button></div></div>`).join("") : ""}
    ${fatte.length ? `<div class="imp-sott">Fatte da sola di recente</div>` + fatte.map(p => `<div class="cfg-r imp-r"><label>${esc(p.testo)}</label><button class="btn sm" data-ann="${esc(p.id)}">↩ Annulla</button></div>`).join("") : ""}
    ${labOn() ? `<div class="imp-sott">🛠 Cosa c'è sotto (sviluppatore)</div><div class="avhelp" style="line-height:1.7">
      <b>Palestra:</b> l'esame. Alisa risponde a domande di prova con il risultato già noto, e il punteggio dice se sta migliorando. <a href="#" data-vai="Palestra">Apri</a><br>
      <b>Rebrain:</b> il riordino. Rilegge ricordi e conversazioni e propone cosa imparare, unire o correggere. <a href="#" data-vai="Rebrain">Apri</a><br>
      <b>Wiki:</b> il quaderno. Mette in ordine gli appunti in pagine per argomento. <a href="#" data-vai="Wiki">Apri</a><br>
      <b>Notte di lavoro:</b> Palestra, Rebrain e Wiki ripetute più volte di fila, per misurare se il punteggio sale. Si avvia dalla pagina Palestra.<br>
      <b>Scuola:</b> di giorno, Alisa fa lezione con altre IA. Sta in Dialogo con altre IA. <a href="#" data-vai="Dialogo con altre IA">Apri</a></div>` : ""}`;

  rvBanner(c);
  $("so-on").onchange = async e => { const on = e.target.checked; await salva({ "palestra.attiva": on, "rebrain.notte": on, "wiki.attiva": on, ...(on ? { "rebrain.attivo": true } : {}) }); ric(); };
  $("so-inizio").onchange = async e => { const t = minuti(e.target.value); if (t === null) { e.target.value = hhmm(inizio); return; } await salva(fila(t)); ric(); };
  $("so-aut").onchange = e => salva({ "rebrain.autonomia": e.target.value });
  $("so-tg").onchange = e => { e.target.parentElement.querySelector("b").textContent = e.target.checked ? "ON" : "OFF"; salva({ "notte.telegram": e.target.checked }); };
  $("so-ora").onchange = e => { if (/^\s*\d{1,2}:\d{2}\s*$/.test(e.target.value)) salva({ "notte.rapporto_ora": e.target.value.trim() }); else e.target.value = V["notte.rapporto_ora"] || "07:30"; };
  c.querySelectorAll("[data-pal]").forEach(b => b.onclick = async () => { b.disabled = true; await fetch("/api/palestra" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ azione: b.dataset.pal, id: b.dataset.id }) }); ric(); });
  c.querySelectorAll("[data-ann]").forEach(b => b.onclick = async () => { b.disabled = true; const r = await rvPost({ azione: "annulla", id: b.dataset.ann }); if (!r.ok) alert(r.errore || "Non riuscito."); ric(); });
  c.querySelectorAll("[data-vai]").forEach(a => a.onclick = e => { e.preventDefault(); impApri(a.dataset.vai); });
};
