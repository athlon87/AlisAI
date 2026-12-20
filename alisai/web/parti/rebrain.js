/* ---- REBRAIN: sessione di auto-miglioramento (modello locale), proposte da approvare ---- */
let RB_T = null;
async function impRebrain(c) {
  clearTimeout(RB_T);
  const q = "?" + authQ() + "&utente=" + encodeURIComponent(utente);
  const post = body => fetch("/api/rebrain" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
  const leggi = () => fetch("/api/rebrain" + q).then(r => r.json());
  let d; try { d = await leggi(); } catch (_) { c.innerHTML = '<h3>Rebrain</h3><div class="avhelp">Non riesco a leggere Rebrain (serve l\'accesso al server).</div>'; return; }
  const tm = t => t ? new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "mai";
  const corsa = d.stato === "in corso", nuove = d.proposte.filter(p => p.stato === "nuova"), pausa = d.proposte.filter(p => p.stato === "pausa"), fatte = d.proposte.filter(p => p.stato !== "nuova" && p.stato !== "pausa").slice(0, 15);
  const riga = p => `<div class="rb-p" data-id="${esc(p.id)}"><div class="rb-h"><span class="rb-sem s${p.rischio}" title="${["", "Tranquilla: aggiunge una cosa di contorno o una preferenza", "Da guardare: cambia come ti conosce o come risponde", "Delicata: tocca ricordi esistenti, regole di casa o scorciatoie"][p.rischio] || ""}">${["", "🟢 tranquilla", "🟡 da guardare", "🔴 delicata"][p.rischio] || ""}</span>${p.auto ? '<span class="rb-c">🤖 fatta da sola</span>' : ""}<span class="rb-c">${esc(d.etichette[p.tipo] || p.tipo)}</span>${p.chi ? `<span class="rb-c">${esc(p.chi)}</span>` : ""}${p.mem ? `<span class="rb-c">${esc(d.tipi[p.mem] || p.mem)}</span>` : ""}<span class="rb-m">${esc(p.fonte || "")}</span></div>
    ${p.frase ? `<div class="rb-m">Quando chiedi: «${esc(p.frase)}»</div>` : ""}${p.tipo === "fondi" ? `<div class="rb-m">Unisce ${p.ids.length} ricordi in uno (gli altri vengono solo disattivati, non cancellati)</div>` : ""}
    ${p.stato === "nuova" || p.stato === "pausa" ? `<input type="text" value="${esc(p.testo)}" data-k="t">` : `<div>${esc(p.testo)}</div>`}<div class="rb-m">${esc(p.motivo || "")}</div>
    ${(p.stato === "nuova" || p.stato === "pausa") && p.effetto ? `<div class="rb-e"><div>✓ <b>Se approvi:</b> ${esc(p.effetto.si)}</div><div>✕ <b>Se rifiuti:</b> ${esc(p.effetto.no)}</div><div>⏸ <b>In pausa:</b> resta qui, non cambia niente e non ti viene riproposta.</div></div>` : ""}
    ${p.stato === "nuova" || p.stato === "pausa" ? `<div class="rb-b"><button class="btn ok sm" data-a="approva">✓ Approva</button>${p.stato === "pausa" ? '<button class="btn sm pz" data-a="riprendi">↩ Riprendi</button>' : '<button class="btn sm pz" data-a="pausa">⏸ Tieni in pausa</button>'}<button class="btn no sm" data-a="rifiuta">✕ Rifiuta</button></div>` :
      `<div class="rb-m">${p.stato === "applicata" ? "✓ applicata" : "✕ rifiutata"} · ${tm(p.quando)} ${p.stato === "applicata" && (p.prima || p.nuovo) ? '<button class="btn sm pz" data-a="annulla">annulla</button>' : ""}</div>`}</div>`;
  const ri = d.riepilogo ? `<div class="rb-r"><b>Cosa ho imparato</b><ul>${d.riepilogo.imparato.map(x => `<li>${esc(x)}</li>`).join("")}</ul><b>Cosa propongo</b>${d.riepilogo.propongo.length ? `<ul>${d.riepilogo.propongo.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "<div class='rb-m'>Niente da proporre questa volta.</div>"}</div>` : "";
  c.innerHTML = `<h3>Rebrain</h3><div class="avhelp">AlisAI rilegge in locale (modello del server, niente servizi esterni) ricordi, conversazioni, ricerche, log, NAS (solo nomi) e dispositivi, e <b>propone</b> come migliorare: ricordare meglio, rispondere meno da robot, più in fretta, capire meglio te e chi vive con te. <b>Non cambia niente senza il tuo ok</b> e non cancella nulla.</div>
    <div class="imp-az"><button class="btn ok" id="rb-go" ${corsa || !d.config.attivo ? "disabled" : ""}>🔁 REBRAIN</button><select id="rb-liv" title="Quanto può decidere da sola in questa sessione">${Object.entries(d.livelli).map(([k, v]) => `<option value="${k}" ${String(d.config.autonomia) === k ? "selected" : ""}>${esc(v)}</option>`).join("")}</select><button class="btn no" id="rb-stop" ${corsa ? "" : "disabled"}>■ Ferma</button><button class="btn sm" id="rb-opz">⚙ Opzioni e frequenza</button></div>
    <div class="avhelp" id="rb-prog"></div>
    <div class="avhelp">Automatico: ${d.config.auto && d.config.attivo ? `ogni ${d.config.ogni_ore} ore, solo con l'app aperta` : "spento"} · ultima sessione: ${tm((d.sessioni[0] || {}).inizio)} · Telegram: ${d.config.telegram ? "incluso" : "escluso"}</div>
    ${ri ? `<details class="imp-det" ${nuove.length ? "" : "open"}><summary>📋 Ultima sessione: cosa ho imparato</summary>${ri}</details>` : ""}
    <div class="imp-cols"><div class="imp-col"><div class="cfg-g">DA APPROVARE (${nuove.length})</div>${nuove.length > 2 ? `<div class="rb-b rb-massa"><span class="rb-m">In blocco:</span>
      ${nuove.some(p => p.rischio === 1) ? '<button class="btn ok sm" data-m="approva" data-r="1">✓ Approva tutte le 🟢</button>' : ""}
      ${nuove.some(p => p.rischio === 2) ? '<button class="btn no sm" data-m="rifiuta" data-r="2">✕ Rifiuta tutte le 🟡</button><button class="btn sm pz" data-m="pausa" data-r="2">⏸ 🟡 in pausa</button>' : ""}
      ${nuove.some(p => p.rischio === 3) ? '<button class="btn no sm" data-m="rifiuta" data-r="3">✕ Rifiuta tutte le 🔴</button>' : ""}
      ${nuove.some(p => !p.v && p.tipo !== "fondi") ? '<button class="btn no sm" data-m="rifiuta" data-v="1">✕ Rifiuta le vecchie (senza citazione)</button>' : ""}</div>` : ""}${nuove.map(riga).join("") || '<div class="avhelp">Nessuna proposta in attesa.</div>'}</div>
    <div class="imp-col">${pausa.length ? `<details class="imp-det"><summary>⏸ In pausa <span class="n">${pausa.length}</span></summary>${pausa.map(riga).join("")}</details>` : ""}
    <details class="imp-det" ${fatte.length && !nuove.length ? "open" : ""}><summary>Decise di recente <span class="n">${fatte.length}</span></summary>${fatte.map(riga).join("") || '<div class="avhelp">Ancora nessuna.</div>'}</details></div></div>`;
  const prog = x => { const el = $("rb-prog"); if (!el) return;
    el.innerHTML = x.stato === "in corso" ? `<div class="rb-bar"><i style="width:${x.pct}%"></i></div><b>${esc(x.fase)}</b> · sto studiando il blocco ${Math.min(x.fatto + 1, x.totale)} di ${x.totale} (${x.fatto} finiti) · circa 40 s a blocco sulla CPU del server, quindi ${Math.max(1, Math.round((x.totale - x.fatto) * 40 / 60))} min ancora<br>` + x.log.slice(-6).map(l => `<span class="rb-m">${esc(l.m)}</span>`).join("<br>") :
      (x.log.length ? x.log.slice(-4).map(l => `<span class="rb-m">${esc(l.m)}</span>`).join("<br>") : "Pronto."); };
  prog(d);
  $("rb-opz").onclick = () => { IMP.sez = "Memoria e Mente"; impDisegna(); };
  if (typeof rvBanner === "function") rvBanner(c);   // web/revisione.js
  $("rb-go").onclick = async () => { const r = await post({ azione: "avvia", autonomia: +$("rb-liv").value }); if (!r.ok) alert(r.errore || "Non parte."); impRebrain(c); };
  $("rb-stop").onclick = async () => { await post({ azione: "ferma" }); };
  c.querySelectorAll("[data-m]").forEach(b => b.onclick = async () => { if (b.dataset.m !== "pausa" && !confirm("Applicare questa scelta a tutte le proposte di questo gruppo?")) return;
    const res = await post({ azione: "massa", scelta: b.dataset.m, rischio: +(b.dataset.r || 0), vecchie: !!b.dataset.v }); if (!res.ok) alert(res.errore || "Non riuscito."); impRebrain(c); });
  c.querySelectorAll(".rb-p").forEach(r => { const id = r.dataset.id;
    r.querySelectorAll("[data-a]").forEach(b => b.onclick = async () => { const a = b.dataset.a, t = r.querySelector("[data-k=t]");
      const res = await post({ azione: a, id, testo: a === "approva" && t ? t.value : undefined }); if (!res.ok) alert(res.errore || "Non riuscito."); impRebrain(c); }); });
  if (corsa) { const giro = async () => { if (IMP.sez !== "Rebrain" || !c.isConnected) return;
      try { const x = await leggi(); if (x.stato !== "in corso") return impRebrain(c); prog(x); } catch (_) {} RB_T = setTimeout(giro, 2500); }; RB_T = setTimeout(giro, 2500); }
}
function impSpeciale(c) {
  if (IMP.sez === "Mente") return impMente(c);
  if (IMP.sez === "Sogno REM") return impSognoPag(c);   // alisai/web/sogno.js
  if (IMP.sez === "Rebrain") return impRebrain(c);
  if (IMP.sez === "Centro permessi") return impPermessiPag(c);   // alisai/web/permessi.js
  if (IMP.sez === "Suite") return impSuitePag(c);   // alisai/web/suite.js
  if (IMP.sez === "Riservatezza") return impRiservatezzaPag(c);   // alisai/web/riservatezza.js
  if (IMP.sez === "Palestra") return impPalestraPag(c);   // alisai/web/palestra.js
  if (IMP.sez === "Media" && window.impMediaPag) return impMediaPag(c);   // alisai/web/filemanager.js
  if (IMP.sez === "Wiki") return impWikiPag(c);   // alisai/web/wiki.js
  if (IMP.sez === "Audio") return impAudioPag(c);   // alisai/web/audio.js
  if (IMP.sez === "Parla con un'altra IA") return impParlaPag(c);   // alisai/web/dialogo.js
  if (IMP.sez === "Dialogo con altre IA") return impDialogoPag(c);   // alisai/web/dialogo.js
  if (IMP.sez === "Modi") return impModiPag(c);   // alisai/web/modi.js
  if (IMP.sez === "Modelli") return impModelliPag(c);   // alisai/web/modelli.js
  if (IMP.sez === "Voice Studio") return impVoce(c);
  if (IMP.sez === "Prestazioni") return impPrestazioni(c);
  if (IMP.sez === "Strumenti") return impStrumenti(c);
  if (IMP.sez === "Diagnostica") return impDiagnostica(c);
  if (IMP.sez === "Diario") return impDiarioPag(c);   // alisai/web/diario.js
  if (IMP.sez === "Segnalazioni") return impSegnalaPag(c);
  if (IMP.sez === "Collega un telefono") return impCollegaPag(c);   // alisai/web/collega.js
  if (IMP.sez === "Accesso da fuori") return impAccessoPag(c);   // alisai/web/accesso.js
  if (IMP.sez === "Computer di casa") return impRisorsePag(c);   // alisai/web/risorse.js
  if (IMP.sez === "MCP") return impMcpPag(c);   // alisai/web/mcp.js
  if (IMP.sez === "Toolkit IT") return impToolkitPag(c);   // alisai/web/toolkit.js
  if (IMP.sez === "Componenti") return impComponentiPag(c);   // alisai/web/componenti.js
  if (IMP.sez === "Il progetto") return impProgetto(c);
}
function impProgetto(c) {
  c.innerHTML = `<h3>Il progetto AlisAI</h3>
  <div class="avhelp" style="line-height:1.6">
    <p><b>Cos'è AlisAI.</b> Un'assistente personale avanzata che risiede fisicamente sul tuo computer o sul tuo server domestico. Comprende testo e voce sfruttando modelli di intelligenza artificiale eseguiti in locale: questo garantisce l'assenza di abbonamenti e una privacy assoluta, mantenendo i dati strettamente dentro casa. Solo per richieste di altissima complessità, e previo tuo consenso esplicito, si appoggia a servizi esterni come «motore di scorta».</p>
    <p><b>Perché esiste.</b> Nasce dall'esigenza pratica di avere un'IA reattiva, sicura e senza segreti. Al contrario degli assistenti cloud commerciali, che elaborano i dati su server di terzi, AlisAI rifiuta il concetto di «scatola nera»: l'intero sistema è trasparente, aperto, leggibile e modificabile dal proprietario.</p>
    <p><b>Cosa sa fare oggi.</b></p>
    <ul style="margin:4px 0 10px 18px;padding:0">
      <li><b>Interazione naturale:</b> ascolta i comandi vocali, parla e chatta per iscritto mantenendo il filo del discorso, con tempi di risposta immediati.</li>
      <li><b>Memoria persistente e gestibile:</b> memorizza informazioni, preferenze e abitudini in un database locale, e puoi in ogni momento ispezionare, correggere o cancellare i suoi ricordi.</li>
      <li><b>Controllo domotico:</b> si interfaccia direttamente con Home Assistant per gestire luci, termostati e automazioni della casa.</li>
      <li><b>Integrazione social:</b> gestisce bot e comunica sui tuoi server Discord e gruppi Telegram.</li>
      <li><b>Analisi e strumenti:</b> naviga sul web per cercare notizie aggiornate e legge documenti o file personali.</li>
      <li><b>Scalabilità hardware:</b> riconosce la macchina su cui gira e si adatta: funziona sul solo processore, con schede video consumer o con GPU enterprise dedicate.</li>
      <li><b>Modalità «Scuola» e auto-miglioramento:</b> comunica con altre intelligenze artificiali per studiare, affinare le proprie logiche e analizzare il proprio codice per migliorarsi, sempre con il tuo controllo.</li>
    </ul>
    <p><b>Dove vorrebbe arrivare.</b> La visione futura prevede i «nodi di cluster»: più dispositivi in casa che si dividono il carico di lavoro. Il percorso include un'interfaccia sempre più pulita, che nasconde i tecnicismi (senza costringere a configurare parametri o gestire container), e una Scuola più ricca per rendere l'aggiornamento automatico e la correzione degli errori sempre più indipendenti.</p>
    <p><b>Chi la fa.</b> Ideata, diretta e messa insieme da DannyDanno, con l'aiuto determinante di diverse intelligenze artificiali. Va detto chiaramente: il codice non l'ha scritto un programmatore di professione. Le idee, le scelte, la direzione e il collaudo sono suoi; la scrittura del codice è in gran parte opera delle IA.</p>
    <p>Pensala come un'orchestra. Un direttore d'orchestra non sa suonare tutti gli strumenti, e forse nessuno bene come i suoi musicisti: ma sa che musica vuole, sente quando uno strumento stona, chiede di rifare un passaggio, decide quando le parti suonano insieme e quando è ora di fermarsi. Senza di lui ci sarebbero ottimi strumentisti e nessuna sinfonia; senza di loro, un direttore e nessun suono. Qui è uguale: le IA suonano, DannyDanno dirige, ascolta e corregge, finché il risultato somiglia a quello che aveva in testa.</p>
    <p>Per questo AlisAI è in fase <b>Beta</b>: un software vivo e in rapida espansione, dove la sperimentazione e qualche stecca fanno parte del percorso. Se ne senti una, scrivimi: è così che si accordano gli strumenti.</p>
  </div>
  <div class="imp-az" style="margin-top:14px"><a class="btn ok sm" href="https://github.com/athlon87/AlisAI/issues" target="_blank" rel="noopener" style="text-decoration:none;display:inline-block">✉ Scrivimi un consiglio o una segnalazione</a></div>`;
}
function impVoce(c) {
  const att = (IMP.dati.valori["voce.tts"] || "kokoro"), vel = IMP.dati.valori["voce.velocita"] || 1;
  c.innerHTML = `<h3>Voice Studio</h3><div class="avhelp">Ascolta le voci disponibili e scegli quella di Alisa. Le voci «internet» sono neurali e molto naturali; le locali funzionano anche senza connessione.</div>
    <div class="cfg-r imp-r"><label>Frase di prova</label><input type="text" id="vs-testo" value="Ciao, sono Alisa. Oggi ci sono diciotto gradi e nessun impegno: che fortuna." ></div>
    <div class="cfg-r imp-r"><label>Velocità</label><input type="range" id="vs-vel" min="0.7" max="1.4" step="0.05" value="${vel}"><output>${vel}</output></div>
    <div class="avg">${VOCI_STUDIO.filter(x => x[0] !== "clone").map(([id, n, m, t]) => { const sel = att === m && (IMP.dati.valori["voce." + ({ kokoro: "kokoro_voce", piper: "piper_voce", edge: "edge_voce", sapi: "sapi_voce" }[m])] || "").toString().toLowerCase().includes(id === "windows" ? "" : id.slice(0, 4));
      return `<div class="avc ${sel ? "sel" : ""}" data-v="${id}"><b>${n}</b><span class="tg">${m}</span><p>${t}</p><button class="btn ok sm" data-p="${id}">▶ Ascolta</button> <button class="btn sm usa ${sel ? "in-uso" : ""}" data-u="${id}">${sel ? "✓ IN USO" : "USA QUESTA"}</button></div>`; }).join("")}</div>
    <div class="cfg-g">🎙 CLONA LA TUA VOCE</div><div class="avc clone ${att === "clone" ? "sel" : ""}"><b>La tua voce</b><span class="tg" id="vs-tg">…</span>
      <p>Dai ad Alisa un campione della tua voce: <b>registrane uno</b> (leggi ad alta voce per 18 secondi) oppure <b>carica un file audio</b> (mp3, wav, m4a, ogg, anche da un video). Bastano 15-25 secondi di una sola voce, pulita e senza musica. Il campione resta sul server e lo puoi cancellare quando vuoi.</p>
      <div class="imp-az"><button class="btn ok sm" id="vs-rec">● Registra</button><button class="btn sm" id="vs-file">📁 Carica un file audio</button><input type="file" id="vs-in" accept="audio/*,video/*,.mp3,.wav,.m4a,.ogg,.opus,.webm,.flac,.aac,.mp4" hidden><span id="vs-st"></span></div><div id="vs-camp"></div></div>`;
  const statoClone = () => fetch("/api/voce/campione?" + authQ()).then(r => r.json()).then(d => {
    $("vs-tg").textContent = d.presente ? (d.motore ? (d.attiva ? "in uso" : "pronta") : "motore mancante") : "nessun campione";
    $("vs-camp").innerHTML = (d.presente ? `<p>Campione pronto (${d.durata} s): <audio controls src="/api/voce/campione?${authQ()}&audio=1" style="vertical-align:middle;height:32px"></audio></p>` : "") +
      (d.presente && d.motore ? `<div class="imp-az"><button class="btn ok sm" data-p="clone">▶ Ascolta con la mia voce</button> <button class="btn sm usa ${att === "clone" ? "in-uso" : ""}" data-u="clone">${att === "clone" ? "✓ IN USO" : "USA QUESTA"}</button></div><p style="opacity:.7">La prima frase impiega circa un minuto (il motore si accende), poi è più veloce. Si spegne da solo quando non serve.</p>` : "") +
      (d.presente && !d.motore ? `<p>Il motore di clonazione non è ancora installato su questo computer.</p>` : "") +
      (d.presente ? `<div class="imp-az"><button class="btn no sm" id="vs-del">Elimina il campione</button></div>` : "");
    lega($("vs-camp"));
    if ($("vs-del")) $("vs-del").onclick = async () => { if (!confirm("Eliminare il campione della tua voce?")) return; await fetch("/api/voce/campione?" + authQ(), { method: "DELETE" }); statoClone(); };
  }).catch(() => {});
  const inviaCampione = async (blob, mime) => { $("vs-st").textContent = "Preparo il campione…";
    const r = await fetch("/api/voce/campione?" + authQ(), { method: "POST", headers: { "Content-Type": mime || "application/octet-stream" }, body: blob });
    if (r.ok) { $("vs-st").textContent = `Campione salvato ✓ (${(await r.json()).durata} s)`; statoClone(); } else $("vs-st").textContent = (await r.json().catch(() => ({}))).detail || "Non riuscito"; };
  $("vs-file").onclick = () => $("vs-in").click();
  $("vs-in").onchange = e => { const f = e.target.files[0]; if (f) inviaCampione(f, f.type); e.target.value = ""; };
  $("vs-vel").oninput = e => e.target.nextElementSibling.textContent = e.target.value;
  const lega = root => { root.querySelectorAll("[data-p]").forEach(b => b.onclick = async () => { const t0 = b.textContent; b.textContent = "…";
    try { const r = await fetch("/api/voce/prova?" + authQ() + "&id=" + b.dataset.p + "&velocita=" + $("vs-vel").value + "&testo=" + encodeURIComponent($("vs-testo").value)); if (!r.ok) throw new Error((await r.json()).detail);
      const a = new Audio(URL.createObjectURL(await r.blob())); a.play(); } catch (e) { alert(e.message || "Voce non disponibile"); } b.textContent = t0; });
  root.querySelectorAll("[data-u]").forEach(b => b.onclick = async () => { const [id, , m] = VOCI_STUDIO.find(x => x[0] === b.dataset.u);
    const chiave = { kokoro: "voce.kokoro_voce", piper: "voce.piper_voce", edge: "voce.edge_voce", sapi: "voce.sapi_voce" }[m];
    const valore = { sara: "if_sara", nicola: "im_nicola", paola: "voci/it_IT-paola-medium.onnx", riccardo: "voci/it_IT-riccardo-x_low.onnx", elsa: "it-IT-ElsaNeural", isabella: "it-IT-IsabellaNeural", diego: "it-IT-DiegoNeural", windows: "", clone: "" }[id];
    const v = { "voce.tts": m, "voce.velocita": $("vs-vel").value }; if (valore) v[chiave] = valore;
    const r = await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori: v }) });
    if (!r.ok) { alert("Non sono riuscita a salvare la voce: serve l'accesso da proprietario."); return; }
    Object.assign(IMP.dati.valori, v); impVoce(c);
    c.insertAdjacentHTML("beforeend", '<div class="avhelp">Voce scelta ✓ (attiva da subito).</div>'); }); };
  lega(c); statoClone();
  $("vs-rec").onclick = async () => { try { const st = await navigator.mediaDevices.getUserMedia({ audio: true }), rec = new MediaRecorder(st), ch = []; rec.ondataavailable = e => ch.push(e.data);
    rec.onstop = () => { st.getTracks().forEach(t => t.stop()); inviaCampione(new Blob(ch, { type: rec.mimeType }), rec.mimeType); };
    rec.start(); let s = 18; $("vs-st").textContent = "Registro… " + s + " s"; const t = setInterval(() => { s--; $("vs-st").textContent = "Registro… " + s + " s"; if (s <= 0) { clearInterval(t); rec.stop(); } }, 1000);
  } catch (_) { $("vs-st").textContent = "Microfono non disponibile."; } };
}
function impPrestazioni(c) {
  let gl = "non rilevata"; try { const g = document.createElement("canvas").getContext("webgl"); const x = g.getExtension("WEBGL_debug_renderer_info"); gl = x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : "WebGL attivo"; } catch (_) {}
  const sw = /swiftshader|llvmpipe|software/i.test(gl);
  c.innerHTML = `<h3>Prestazioni e accelerazione</h3>
    <div class="cfg-r imp-r"><label>Grafica dell'interfaccia</label><select id="pf-modo"><option value="auto">AUTO (misura e sceglie)</option><option value="normale">Normale (tutti gli effetti)</option><option value="leggera">Leggera (meno effetti)</option></select>
      <div class="n">Browser: scheda grafica rilevata «${esc(gl)}» — ${sw ? "⚠ accelerazione hardware del browser SPENTA: attivala nelle impostazioni del browser (Sistema → «Usa l'accelerazione hardware»)" : "accelerazione hardware attiva ✓"}.</div></div>
    <div class="cfg-r imp-r"><label>Ultra performance <span class="cons">sblocca i fotogrammi</span></label><label class="sw"><input type="checkbox" id="pf-ultra" ${T.ultraPerf ? "checked" : ""}><em></em><b>${T.ultraPerf ? "ON" : "OFF"}</b></label>
      <div class="n">Toglie ogni limite: l'interfaccia gira alla frequenza massima del monitor (con V-Sync o G-Sync attivi nel driver della scheda, quella del monitor: 120, 144, 240 Hz…), senza ridurre gli effetti. Usa più scheda grafica e più batteria. <span id="pf-hz"></span></div></div>
    <div class="cfg-r imp-r"><label>Limite di fotogrammi al secondo</label><select id="pf-fps"><option value="0">Nessun limite (massimo del monitor)</option><option value="60">60 (fluido)</option><option value="30">30 (risparmia energia)</option></select><div class="n">Ignorato se «Ultra performance» è acceso.</div></div>
    <div class="imp-az"><button class="btn sm" id="pf-gfx">Test grafica</button><button class="btn sm" id="pf-llm">Test velocità del cervello</button></div><div id="pf-ris" class="avhelp"></div>
    <div class="avhelp">L'accelerazione del cervello, del riconoscimento vocale e della voce si sceglie in <b>Cervello e modelli</b> e in <b>Voce</b> (AUTO, scheda video o processore).</div>`;
  $("pf-modo").value = T.perf || "auto"; $("pf-fps").value = String(T.fps === 30 || T.fps === 60 ? T.fps : 0);
  $("pf-ultra").onchange = e => { T.ultraPerf = e.target.checked; if (T.ultraPerf) { T.fps = 0; T.perf = "normale"; T.leggera = false; T.leggeraScelta = true; } store.set("tema", JSON.stringify(T)); applicaTema(); impPrestazioni(c); };
  misuraFps(900).then(f => { const s = $("pf-hz"); if (s && c.isConnected && f > 0) s.textContent = `Ora l'interfaccia gira a circa ${Math.round(f)} fps.`; });
  $("pf-modo").onchange = e => { T.perf = e.target.value; T.ultraPerf = false; if (T.perf !== "auto") { T.leggera = T.perf === "leggera"; T.leggeraScelta = true; } else delete T.leggeraScelta; store.set("tema", JSON.stringify(T)); applicaTema(); if (T.perf === "auto") perfAuto(true); };
  $("pf-fps").onchange = e => { T.fps = +e.target.value; T.fpsScelto = true; store.set("tema", JSON.stringify(T)); };
  $("pf-gfx").onclick = async () => { $("pf-ris").textContent = "Misuro per 3 secondi…"; const f = await misuraFps(); $("pf-ris").textContent = `Grafica: ${f.toFixed(0)} fotogrammi al secondo → ${f >= 50 ? "ottima" : f >= 35 ? "buona" : "debole: meglio la modalità leggera"}.`; };
  $("pf-llm").onclick = async () => { $("pf-ris").textContent = "Test del cervello in corso (può caricare il modello)…"; try { const r = await (await fetch("/api/bench?" + authQ() + adminQ())).json();
    $("pf-ris").textContent = r.ok ? `Cervello «${r.modello}»: ${r.tps} parole-pezzo al secondo (caricamento ${r.carico_s} s) → ${r.giudizio}.` : r.msg; } catch (_) { $("pf-ris").textContent = "Test non riuscito."; } };
}
function misuraFps(ms = 3000, soloAttiva = false) { return new Promise(ok => { let n = 0, nascosta = false; const t0 = performance.now(); (function f(t) { if (soloAttiva && (document.hidden || !document.hasFocus())) nascosta = true; n++; if (t - t0 < ms) requestAnimationFrame(f); else ok(nascosta ? -1 : n / ((t - t0) / 1000)); })(t0); }); }
let _perfAttesa = false;
async function perfAuto(forza) {   // AUTO: misura la fluidità solo a finestra attiva e visibile; se il browser è in secondo piano rimanda
  if ((T.perf || "auto") !== "auto" || (!forza && sessionStorage.getItem("perfAuto"))) return;
  if (document.hidden || !document.hasFocus()) {
    if (!_perfAttesa) {
      _perfAttesa = true;
      const riprova = () => { if (!document.hidden && document.hasFocus()) { _perfAttesa = false; removeEventListener("focus", riprova); document.removeEventListener("visibilitychange", riprova); setTimeout(() => perfAuto(forza), 1200); } };
      addEventListener("focus", riprova); document.addEventListener("visibilitychange", riprova);
    }
    return;
  }
  const f = await misuraFps(2500, true);
  if (f < 8 || document.hidden || !document.hasFocus()) return;   // < 8 fps = compositore in pausa / finestra coperta: ignora
  try { sessionStorage.setItem("perfAuto", "1"); } catch (_) {}
  const lenta = f < 34; if (!!T.leggera !== lenta) { T.leggera = lenta; T.leggeraV = 2; delete T.leggeraScelta; store.set("tema", JSON.stringify(T)); applicaTema(); if (lenta) add("system", `Modalità AUTO: l'interfaccia girava a ${f.toFixed(0)} fps, ho attivato la modalità leggera (si cambia da Impostazioni → Prestazioni).`); }
}
function impStrumenti(c) {
  const sa = IMP.dati.info.standalone;
  c.innerHTML = `<h3>Strumenti</h3><div class="avg">
    ${sa ? `<div class="avc add"><b>Procedura guidata</b><p>Rifai la configurazione iniziale: cervello, voce, volto, servizio esterno, Home Assistant.</p><a class="btn ok sm" href="/wizard">Apri la procedura guidata</a></div>` : ""}
    <div class="avc add"><b>Riavvia il servizio</b><p>Applica le modifiche che lo richiedono (↻).</p><button class="btn sm" id="st-riav">Riavvia ora</button></div>
    <div class="avc add"><b>Esporta le impostazioni</b><p>Scarica un file con le tue scelte (senza chiavi).</p><a class="btn sm" href="/api/esporta?${authQ()}${adminQ()}">Scarica</a></div>
    <div class="avc add"><b>Importa impostazioni</b><p>Carica un file esportato da un'altra installazione.</p><input type="file" id="st-imp" accept=".yaml,.yml"></div>
    <div class="avc add"><b>Copia di sicurezza dei dati</b><p>Ricordi, impostazioni, avatar e account in un file ZIP. Contiene dati privati.</p><a class="btn sm" href="/api/backup?${authQ()}${adminQ()}">Scarica lo ZIP</a></div>
    <div class="avc add"><b>Pulisci la cache</b><p>Libera le copie temporanee (modelli Live2D scaricati, istantanee dei teardown, miniature, cache del browser). Non tocca ricordi, note, documenti, impostazioni né avatar tuoi: quello che serve si riscarica da solo.</p><button class="btn sm" id="st-cache-v">Vedi cosa occupa</button> <button class="btn ok sm" id="st-cache" style="display:none">Pulisci ora</button><div id="st-cache-r" class="avhelp"></div></div>
    <div class="avc add"><b>Aspetto e avatar</b><p>Colori e dimensioni, scelta dell'avatar, layout.</p><button class="btn sm" id="st-cfg">PERSONALIZZA</button> <button class="btn sm" id="st-ava">AVATAR</button></div></div><div id="st-ris" class="avhelp"></div>`;
  const mb = b => (b / 1048576).toFixed(1) + " MB";
  $("st-cache-v").onclick = async () => { const r = await (await fetch("/api/cache?" + authQ() + adminQ())).json(); let br = 0; try { const st = await navigator.storage.estimate(); br = st.usage || 0; } catch (_) {}
    $("st-cache-r").innerHTML = r.voci.map(v => `${esc(v.nome)}: <b>${mb(v.byte)}</b>`).join("<br>") + `<br>Cache del browser: <b>${mb(br)}</b><br>Totale: <b>${mb(r.totale + br)}</b>`; $("st-cache").style.display = ""; };
  $("st-cache").onclick = async () => { $("st-cache-r").textContent = "Pulisco…";
    const r = await (await fetch("/api/cache?" + authQ() + adminQ(), { method: "POST" })).json(); let n = 0;
    try { for (const k of await caches.keys()) { await caches.delete(k); n++; } } catch (_) {}
    try { sessionStorage.clear(); } catch (_) {}
    $("st-cache-r").innerHTML = `Fatto: liberati <b>${mb(r.liberati)}</b> sul server${n ? ` e ${n} cache del browser` : ""}. Se un avatar Live2D non si vede subito, aspetta qualche secondo: si riscarica da solo.`; $("st-cache").style.display = "none"; };
  $("st-riav").onclick = impRiavvia; $("st-cfg").onclick = () => { $("imp-win").classList.remove("open"); $("cfg-btn").click(); }; $("st-ava").onclick = () => { $("imp-win").classList.remove("open"); $("ava-btn").click(); };
  $("st-imp").onchange = async e => { const f = e.target.files[0]; if (!f) return; const r = await fetch("/api/importa?" + authQ() + adminQ(), { method: "POST", body: await f.text() });
    $("st-ris").textContent = r.ok ? "Impostazioni importate: riavvia il servizio per applicarle." : "File non valido."; };
}
async function impDiagnostica(c) {
  c.innerHTML = '<h3>Diagnostica</h3><div class="avhelp">Raccolgo i dati…</div>';
  try { const d = await (await fetch("/api/diagnostica?" + authQ() + adminQ())).json();
    c.innerHTML = `<h3>Diagnostica</h3><div class="avhelp">${["versione", "sistema", "cpu", "ram", "gpu", "ollama", "modello_in_uso", "servizio_esterno"].map(k => `<b>${esc(k.replace("_", " "))}:</b> ${esc(d[k] || "")}`).join("<br>")}<br><b>spazio libero:</b> ${d.disco_libero_gb} GB</div>
      <div class="cfg-g">ULTIMI MESSAGGI DEL REGISTRO</div><pre id="dg-log" style="max-height:340px;overflow:auto;font-size:11px;background:#04101a;padding:10px;border-radius:8px;white-space:pre-wrap">${esc(d.log)}</pre>`;
  } catch (_) { c.innerHTML = '<h3>Diagnostica</h3><div class="avhelp">Non riesco a leggere i dati.</div>'; }
}
$("imp-btn").onclick = () => impApri();
if (store.get("admin")) $("dr-btn").style.display = "";   // il Diario lo vede solo chi ha il token amministratore
$("dr-btn").onclick = () => impApri("Diario");
(async function versioneEAggiornamenti() {   // «1.0 BETA» accanto al nome, data della build in un angolo, avviso se c'è una versione nuova
  try {
    const v = await (await fetch("/api/versione?" + authQ())).json(), b = $("ver");
    b.hidden = false; b.textContent = v.etichetta + (v.build ? " · " + v.build : ""); b.title = v.versione;
    if (!$("ver-ang")) document.body.insertAdjacentHTML("beforeend", `<div id="ver-ang">AlisAI ${esc(v.etichetta)}${v.build ? " · build " + esc(v.build) : ""}${v.autore ? " · di " + esc(v.autore) + " © " + esc(v.anno || "") : ""}${v.email ? ` · <a href="mailto:${esc(v.email)}?subject=${encodeURIComponent("AlisAI " + v.etichetta)}" style="color:inherit;text-decoration:underline" title="Consigli, segnalazioni o errori">${esc(v.email)}</a>` : ""}</div>`);
    if (v.aggiornamento && v.aggiornamento.nuova) {
      b.classList.add("agg"); b.textContent = "AGGIORNAMENTO " + (v.aggiornamento.etichetta || v.aggiornamento.build);
      b.title = (v.aggiornamento.nota || "È uscita una nuova versione.") + (v.aggiornamento.url ? " Clic per scaricarla." : "");
      b.onclick = () => { if (v.aggiornamento.url) window.open(v.aggiornamento.url, "_blank", "noopener"); };
    }
  } catch (_) {}
  setTimeout(versioneEAggiornamenti, 6 * 3600 * 1000);
})(); $("imp-x").onclick = () => $("imp-win").classList.remove("open");
setTimeout(() => perfAuto(false), 9000);
if (APRI_IMP) setTimeout(() => impApri(), 1500);   // dal wizard: "apri subito le impostazioni avanzate"