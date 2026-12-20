/* ======================= impostazioni avanzate ======================= */
const IMP = { dati: null, sez: "Generale", q: "", mod: {}, seg: {}, modelli: null };
const adminQ = () => "&admin=" + encodeURIComponent(store.get("admin") || "");
/* pagine riservate al proprietario: se manca (o non è accettato) il token, invece del messaggio secco un riquadro dove incollarlo; resta solo sul dispositivo (store), mai in indirizzo o log */
function adminBox(c, tit, riapri) {
  const ha = !!store.get("admin");
  c.innerHTML = `<h3>${esc(tit)}</h3><div class="adm-box"><p>${ha ? "Token non accettato: quello salvato su questo dispositivo è sbagliato o scaduto. Incolla quello giusto (per intero), oppure toglilo." : "Questa pagina serve il token del proprietario. Incollalo qui: resta solo su questo dispositivo."}</p><input type="password" id="adm-tk" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="Incolla qui il token del proprietario" aria-label="Token del proprietario"><button class="btn ok" id="adm-ok">Salva sul telefono</button><button class="btn" onclick="location.href = collegaDove()">Usa il codice QR</button>${ha ? '<button class="btn no" id="adm-no">Togli dal telefono</button>' : ""}<div class="avhelp" id="adm-msg" role="status"></div></div>`;
  $("adm-ok").onclick = () => { const v = $("adm-tk").value.trim(); if (!v) { $("adm-msg").textContent = "Incolla prima il token."; return; } store.set("admin", v); $("adm-tk").value = ""; $("adm-msg").textContent = "Salvato: ricarico le impostazioni…"; setTimeout(riapri || (() => impApri()), 250); };
  if ($("adm-no")) $("adm-no").onclick = () => { store.set("admin", ""); (riapri || (() => impApri()))(); };
}
const VOCI_STUDIO = [
  ["sara", "Sara", "kokoro", "Femminile, calda e naturale (locale)"], ["nicola", "Nicola", "kokoro", "Maschile, posata (locale)"],
  ["paola", "Paola", "piper", "Femminile, semplice e velocissima (locale)"], ["riccardo", "Riccardo", "piper", "Maschile, leggerissima (locale)"],
  ["elsa", "Elsa", "edge", "Neurale Microsoft, molto naturale (internet)"], ["isabella", "Isabella", "edge", "Neurale Microsoft, espressiva (internet)"],
  ["diego", "Diego", "edge", "Neurale Microsoft, maschile (internet)"], ["windows", "Voce di Windows", "sapi", "La voce italiana di sistema (locale)"],
  ["clone", "La tua voce", "clone", "Clonata dal tuo campione"],
];
// Modalità Lab: spenta, Alisa mostra solo l'essenziale; accesa, si vede tutto. Non cambia il comportamento, e i collegamenti diretti alle pagine continuano a funzionare.
function labOn() { return document.body.classList.contains("lab"); }
function minOn() { return document.body.classList.contains("minimo"); }
function livelloSet(v) { v = v || {}; labSet(v["interfaccia.lab"]); document.body.classList.toggle("minimo", !!v["interfaccia.minimal"] && !v["interfaccia.lab"]); }
async function livelloCambia(valori) {   // { "interfaccia.lab": vero/falso } e/o { "interfaccia.minimal": … }: si applica subito e vale su tutti i dispositivi
  try { const r = await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori, segreti: {} }) }); if (!r.ok) throw 0; Object.assign(IMP.dati.valori, valori); livelloSet(IMP.dati.valori); }
  catch (_) { alert("Non riesco a cambiare la modalità sviluppatore."); }
  impDisegna();
}
function labSet(on) { document.body.classList.toggle("lab", !!on); document.querySelectorAll('[data-lab="1"]').forEach(b => b.classList.add("solo-lab")); }
labSet(false);
const LAB_PAG = ["Rebrain", "Palestra", "Prestazioni", "Strumenti", "Diagnostica", "Diario", "Toolkit IT", "MCP"];
const IMP_NOMI = { "Wiki": "Appunti", "Dialogo con altre IA": "Scuola" };
const impVoceVis = v => labOn() || (minOn() ? v.base : (!v.lab || (v.se_accesa && IMP.dati.valori[v.k])));
const TAB_FISSE = ["Mente", "Rebrain", "Modi", "Modelli", "Voice Studio", "Prestazioni", "Strumenti", "Diagnostica"];
async function impApri(sez) {
  $("imp-win").classList.add("open"); if (sez) IMP.sez = sez;
  $("imp-corpo").innerHTML = '<div class="avhelp">Carico…</div>'; IMP.mod = {}; IMP.seg = {};
  try { const r = await fetch("/api/impostazioni?" + authQ() + adminQ()); if (r.status === 401) throw new Error("Solo il proprietario può cambiare le impostazioni."); IMP.dati = await r.json(); }
  catch (e) { if (/proprietario/.test(e.message || "")) adminBox($("imp-corpo"), "Impostazioni", () => impApri(sez)); else $("imp-corpo").innerHTML = `<div class="avhelp">${esc(e.message || "Non riesco a leggere le impostazioni.")}</div>`; return; }
  livelloSet(IMP.dati.valori); webSend({ type: "modelli" }); impDisegna();
}
const SPEC = { "Cervello e modelli": ["Modi", "Modelli", "Computer di casa"], "Voce": ["Voice Studio", "Audio", "Parla con un'altra IA"], "Memoria e Mente": ["Mente", "Sogno REM", "Rebrain", "Palestra", "Wiki", "Dialogo con altre IA"], "Avanzate": ["Centro permessi", "Riservatezza", "Prestazioni", "Strumenti", "Diagnostica", "Diario", "Segnalazioni", "Componenti", "Toolkit IT", "Media", "MCP", "Accesso da fuori", "Il progetto"] };
const impGrp = n => Object.keys(SPEC).find(g => SPEC[g].includes(n)) || n;
const IMP_ICONE = { "Generale": "⚙", "Cervello e modelli": "🧠", "Claude e servizi esterni": "☁", "Voce": "🎙", "Memoria e Mente": "💭", "Casa": "🏠", "Canali": "💬", "Automazioni e avvisi": "🔔", "Collega un telefono": "📱", "Suite": "🧰", "Avanzate": "🛠" };
function impDisegna() {
  const gr = [...IMP.dati.sezioni.map(s => s.nome), "Collega un telefono", "Suite", "Avanzate"], cur = impGrp(IMP.sez);
  $("imp-nav").innerHTML = `<input type="search" id="imp-cerca" placeholder="Cerca un'opzione…" value="${esc(IMP.q || "")}" aria-label="Cerca nelle impostazioni">` + gr.map(n => {
    const sub = n === cur && SPEC[n] && !IMP.q ? `<div class="subs">` + (n === "Avanzate" ? "" : `<button class="sub ${IMP.sez === n ? "on" : ""}" data-s="${esc(n)}">Opzioni</button>`) + SPEC[n].filter(x => labOn() || !LAB_PAG.includes(x)).map(x => `<button class="sub ${IMP.sez === x ? "on" : ""}" data-s="${esc(x)}">${esc(IMP_NOMI[x] || x)}</button>`).join("") + `</div>` : "";
    return `<button class="${n === cur && !IMP.q ? "on" : ""}" data-s="${esc(n)}"><i>${IMP_ICONE[n] || "•"}</i>${esc(n)}</button>${sub}`; }).join("");
  $("imp-nav").insertAdjacentHTML("beforeend", '<div style="margin-top:auto;padding:12px 4px 2px;font:11px/1.5 var(--ui);text-align:center"><div class="liv" title="Spento: Alisa è semplice, con le scelte importanti già fatte. Acceso: vedi tutto, anche gli strumenti tecnici e i moduli sperimentali (a tuo rischio). Cambia ciò che vedi, non ciò che Alisa fa."><button id="imp-svil" role="switch" aria-checked="' + labOn() + '" class="' + (labOn() ? "on" : "") + '">Sviluppatore</button></div></div><div style="padding:0 4px 2px;font:11px/1.5 var(--ui);opacity:.55;text-align:center">AlisAI · sviluppata da <b>DannyDanno</b><br>© 2026<br><a href="https://github.com/athlon87/AlisAI/issues" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline" title="Consigli, segnalazioni o errori">segnalazioni su GitHub</a></div>');
  $("imp-svil").onclick = () => livelloCambia({ "interfaccia.lab": !labOn() });
  { const nv = $("imp-nav"), on = nv.querySelector("button.sub.on, button.on"); if (on && nv.scrollWidth > nv.clientWidth) nv.scrollLeft = Math.max(0, on.offsetLeft - 20); }   /* telefono: la barra scorre di lato e la voce attiva resta in vista */
  $("imp-nav").querySelectorAll("button[data-s]").forEach(b => b.onclick = () => { IMP.q = ""; IMP.sez = b.dataset.s === "Avanzate" ? (labOn() ? "Prestazioni" : "Centro permessi") : b.dataset.s; impDisegna(); });
  $("imp-cerca").oninput = e => { IMP.q = e.target.value; impCorpo(); const n = $("imp-nav").querySelector("button.on"); if (n) n.classList.remove("on"); };
  impCorpo();
}
function impConsTxt(v) { const c = v.cons; if (c === null || c === undefined) return ""; if (v.tipo === "bool") return c ? "ON" : "OFF"; if (v.tipo === "scelta") { const o = (v.opz || []).find(x => String(x[0]) === String(c)); return o ? o[1] : String(c); } return String(c); }
function impRiga(v, extra = "") {
  const val = IMP.dati.valori[v.k], k = esc(v.k); let ctl = "", cons = "";
  if (v.cons !== null && v.cons !== undefined && v.tipo !== "segreto") { const ok = v.tipo === "bool" ? !!val === !!v.cons : String(val) === String(v.cons); cons = ok ? '<span class="cons ok" title="Questa è la scelta consigliata">consigliato ✓</span>' : `<span class="cons" title="Scelta consigliata">consigliato: ${esc(impConsTxt(v))}</span>`; }
  if (v.tipo === "testo") ctl = `<input type="text" data-k="${k}" value="${esc(val ?? "")}">`;
  else if (v.tipo === "bool") ctl = `<label class="sw"><input type="checkbox" data-k="${k}" ${val ? "checked" : ""}><em></em><b>${val ? "ON" : "OFF"}</b></label>`;
  else if (v.tipo === "scelta") ctl = `<select data-k="${k}">${v.opz.map(([a, b]) => `<option value="${esc(a)}" ${String(val) === String(a) ? "selected" : ""}>${esc(b)}${v.cons !== null && v.cons !== undefined && String(v.cons) === String(a) ? "  ★ consigliato" : ""}</option>`).join("")}</select>`;
  else if (v.tipo === "numero") ctl = `<input type="range" data-k="${k}" min="${v.opz[0]}" max="${v.opz[1]}" step="${v.opz[2] || 1}" value="${val ?? v.opz[0]}"><output>${val ?? v.opz[0]}</output>`;
  else if (v.tipo === "segreto") ctl = `<input type="password" data-s="${k}" name="segreto-${k}" readonly onfocus="this.removeAttribute('readonly')" placeholder="${IMP.dati.segreti[v.k] ? "•••• impostata (scrivi per cambiarla)" : "non impostata"}" autocomplete="new-password" data-lpignore="true" data-1p-ignore><span class="chip ${IMP.dati.segreti[v.k] ? "ok" : ""}">${IMP.dati.segreti[v.k] ? "🔒 impostata" : "non impostata"}</span>`;
  return `<div class="cfg-r imp-r"><label>${esc(v.et)}${v.riavvio ? ' <span class="rv" title="Richiede il riavvio">↻ riavvio</span>' : ""}${cons}${extra}</label>${ctl}${v.nota ? `<div class="n corta${v.k === "interfaccia.lab" ? " aperta" : ""}" title="Clic per leggere tutto">${esc(v.nota)}</div>` : ""}</div>`;
}
function impCorpo() {
  const c = $("imp-corpo"), q = (IMP.q || "").trim().toLowerCase();
  let html;
  if (q) {
    const tutte = IMP.dati.sezioni.flatMap(s => s.voci.map(v => [s.nome, v])).filter(([, v]) => impVoceVis(v) && (v.et + " " + (v.nota || "") + " " + v.k + " " + v.sotto).toLowerCase().includes(q));
    html = `<h3>Risultati per «${esc(IMP.q)}»</h3>` + (tutte.length ? tutte.map(([g, v]) => impRiga(v, ` <span class="dove">${esc(g)} › ${esc(v.sotto)}</span>`)).join("") : `<div class="avhelp">Nessuna opzione trovata. Prova con una parola più corta${labOn() ? "" : ", oppure accendi «Sviluppatore» (in fondo al menu) per vederle tutte"}.</div>`);
  } else {
    const sez = IMP.dati.sezioni.find(s => s.nome === IMP.sez);
    if (!sez) return impSpeciale(c);
    let ult = "";
    html = `<h3>${esc(sez.nome)}</h3>` + (sez.nome === "Generale" ? `<div class="imp-sott">Stile dell'interfaccia</div>` + htmlStili() + `<div class="avhelp">Si cambia al volo e vale solo su questo dispositivo. I dettagli sono in <b>PERSONALIZZA</b>.</div>` : "") + (sez.nome === "Cervello e modelli" ? `<div class="imp-sott">Auto-configura</div><div id="imp-auto" class="avhelp">Scansiono il computer…</div><div class="imp-sott">Modello principale</div><div class="cfg-r imp-r"><label>Modello (Ollama)</label><select id="imp-modsel"><option>carico…</option></select><div class="n">Il modello che risponde. Si cambia subito e resta al prossimo avvio. Più grande = più bravo ma più lento. Per profili, cursori e scarico dei modelli apri «Modelli» nel menu a sinistra.</div></div>` : "") +
      sez.voci.filter(impVoceVis).filter(v => labOn() || !v.raccolta || IMP.dati.segreti[v.k]).map(v => { let h = ""; if (v.sotto !== ult) { ult = v.sotto; h = `<div class="imp-sott">${esc(v.sotto)}</div>`; } return h + impRiga(v); }).join("");
    const racc = labOn() ? [] : sez.voci.filter(v => v.raccolta && !IMP.dati.segreti[v.k]);
    if (racc.length) html += `<details class="imp-chiavi"><summary>＋ Aggiungi la chiave di un altro servizio (${racc.length})</summary>${racc.map(v => impRiga(v)).join("")}</details>`;
  }
  c.innerHTML = html + `<div class="imp-az" id="imp-az-salva"><button class="btn ok" id="imp-salva">Salva le modifiche</button><span id="imp-st"></span></div><div id="imp-riavvio" style="display:none" class="avhelp">Alcune modifiche si applicano al riavvio. <button class="btn sm" id="imp-riav">Riavvia ora</button></div>`;
  bindStili(c);
  const azSalva = () => $("imp-az-salva").classList.toggle("vis", Object.keys(IMP.mod).length + Object.values(IMP.seg).filter(Boolean).length > 0); azSalva();   // il tasto compare solo se c'è qualcosa da salvare (anche da un'altra pagina)
  c.querySelectorAll(".n.corta").forEach(n => n.onclick = () => n.classList.toggle("aperta"));
  c.querySelectorAll("[data-k]").forEach(i => i.oninput = () => { if (i.dataset.k === "interfaccia.lab" || i.dataset.k === "interfaccia.minimal") return livelloCambia({ [i.dataset.k]: i.checked }); IMP.mod[i.dataset.k] = i.type === "checkbox" ? i.checked : i.value; azSalva(); if (i.type === "range") i.nextElementSibling.textContent = i.value; if (i.type === "checkbox") i.parentElement.querySelector("b").textContent = i.checked ? "ON" : "OFF"; });
  c.querySelectorAll("[data-s]").forEach(i => i.oninput = () => { IMP.seg[i.dataset.s] = i.value; azSalva(); });
  if (IMP.modelli) impModelli(IMP.modelli);
  if ($("imp-auto")) impAutoconf();
  $("imp-salva").onclick = async () => { $("imp-st").textContent = "Salvo…";
    try { const r = await (await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori: IMP.mod, segreti: IMP.seg }) })).json();
      $("imp-st").textContent = "Salvato ✓"; Object.assign(IMP.dati.valori, IMP.mod); IMP.mod = {}; IMP.seg = {}; if (r.riavvio) $("imp-riavvio").style.display = "block"; setTimeout(() => { if ($("imp-st")) { $("imp-st").textContent = ""; azSalva(); } }, 2500);
    } catch (_) { $("imp-st").textContent = "Non riuscito."; } };
  if ($("imp-riav")) $("imp-riav").onclick = impRiavvia;
}
async function labCambia(on) {   // si applica subito: l'interruttore cambia la pagina che stai guardando
  try { const r = await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori: { "interfaccia.lab": on }, segreti: {} }) }); if (!r.ok) throw 0; IMP.dati.valori["interfaccia.lab"] = on; labSet(on); }
  catch (_) { alert("Non riesco a cambiare la modalità sviluppatore."); }
  impDisegna();
}
async function impAutoconf() {   // scansiona il computer su cui gira AlisAI (server, PC o Mac) e propone modelli e impostazioni; la scheda si può scegliere a mano
  const box = $("imp-auto"), q = "?" + authQ() + adminQ();
  let d; try { d = await (await fetch("/api/autoconfig" + q)).json(); } catch (_) { box.textContent = "Non riesco a scansionare il computer."; return; }
  if (!box || !box.isConnected) return;
  const hw = d.hw || {};
  const mostra = p => `<b>${esc(p.classe)}</b> · modello <b>${esc(p.modello)}</b> (${p.modello_gb} GB), contesto ${p.contesto}, ${p.ragionamento ? "con" : "senza"} ragionamento, Whisper «${esc(p.whisper)}»<ul>${p.perche.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
  const grp = (d.taglie || []).map(x => `<label class="chk"><input type="radio" name="ia-taglia" value="${x.id}"> ${esc(x.nome)}</label>`).join("<br>");
  const rilevata = (hw.gpu || []).length || (hw.gpu_altre || []).length;
  box.innerHTML = `<b>${esc(hw.piattaforma || "Computer")}</b>: ${(hw.gpu || []).map(g => esc(g.nome) + " · " + Math.round(g.vram_mb / 1024) + " GB").concat((hw.gpu_altre || []).filter(n => !(hw.gpu || []).length)).join(", ") || "nessuna scheda video dedicata"} · ${hw.ram_gb} GB RAM · ${hw.cpu_thread} thread
    <div id="ia-piano" style="margin-top:8px">${mostra(d.rilevato)}</div>
    <div class="cfg-r imp-r" id="ia-sel"><label>Potenza del computer</label><div><label class="chk"><input type="radio" name="ia-taglia" value="auto" checked> ${rilevata ? "Quella rilevata (consigliato)" : "Rilevala da solo (consigliato)"}</label><br>${grp}</div><div class="n">Cambia la scelta solo se la scansione non è giusta: per esempio se AlisAI gira in un contenitore e non vede la scheda video.</div></div>
    <div class="imp-az"><button class="btn ok" id="ia-ok">Applica il consiglio</button><span id="ia-st"></span></div>`;
  const taglia = () => (document.querySelector('input[name="ia-taglia"]:checked') || {}).value || "auto";
  $("ia-sel").onchange = async () => { const v = taglia(); if (v === "auto") return void ($("ia-piano").innerHTML = mostra(d.rilevato));
    try { $("ia-piano").innerHTML = mostra((await (await fetch("/api/autoconfig" + q + "&scheda=" + v + "&ram=" + (hw.ram_gb || 16))).json()).piano); } catch (_) {} };
  $("ia-ok").onclick = async () => { $("ia-st").textContent = "Applico…";
    try { const r = await (await fetch("/api/autoconfig" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ scheda: taglia(), ram: hw.ram_gb || 16 }) })).json();
      if (!r.ok) throw 0; $("ia-st").innerHTML = `Applicato ✓ — ora scarica <b>${esc(r.piano.modello)}</b> da «Modelli» (se non c'è già).`; if (r.riavvio) $("imp-riavvio") && ($("imp-riavvio").style.display = "block");
    } catch (_) { $("ia-st").textContent = "Non riuscito."; } };
}
function impModelli(e) {
  IMP.modelli = e; const s = $("imp-modsel"); if (!s || !e.lista) return;
  s.innerHTML = e.lista.map(m => `<option ${m === e.attuale ? "selected" : ""}>${esc(m)}</option>`).join(""); s.onchange = ev => webSend({ type: "imposta_modello", modello: ev.target.value });
}
async function impRiavvia() {
  try { const r = await fetch("/api/riavvia?" + authQ() + adminQ(), { method: "POST" }); if (!r.ok) throw new Error((await r.json()).detail); } catch (e) { alert(e.message || "Riavvio non disponibile qui."); return; }
  $("imp-corpo").innerHTML = '<div class="avhelp">Riavvio in corso… la pagina si ricarica da sola.</div>'; setTimeout(() => location.reload(), 14000);
}
const MENTE_ORD = ["carattere", "regola", "profilo", "persona", "preferenza", "obiettivo", "fatto"];
async function impMente(c) {
  c.innerHTML = '<h3>Mente</h3><div class="avhelp">Carico…</div>';
  const post = body => fetch("/api/mente?" + authQ() + "&utente=" + encodeURIComponent(utente), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  let d; try { d = await (await fetch("/api/mente?" + authQ() + "&utente=" + encodeURIComponent(utente))).json(); } catch (_) { c.innerHTML = '<h3>Mente</h3><div class="avhelp">Non riesco a leggere la mente (serve l\'accesso al server).</div>'; return; }
  const tm = t => new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const opz = sel => MENTE_ORD.map(t => `<option value="${t}" ${t === sel ? "selected" : ""}>${esc(d.etichette[t])}</option>`).join("");
  const voce = v => `<div class="mn-v" data-id="${v.id}"><span class="mn-b ${v.fonte === "auto" || v.fonte === "rebrain" ? "auto" : ""}" title="${v.fonte === "rebrain" ? "Proposto da Rebrain e approvato da te" : v.fonte === "auto" ? "L'ha capito lei dai tuoi discorsi" : "L'hai detto o scritto tu"}">${v.fonte === "rebrain" ? "🔁" : v.fonte === "auto" ? "🧠" : "✎"}</span>
      <input type="text" value="${esc(v.testo)}" data-k="t"><select data-k="p">${opz(v.tipo)}</select><span class="mn-u" title="Quante volte l'ha usato per risponderti">${v.usi || 0}×</span><button class="mn-x" title="Dimentica">✕</button></div>`;
  const nAuto = d.voci.filter(v => v.fonte === "auto").length;
  const gruppi = MENTE_ORD.map(t => { const vs = d.voci.filter(v => v.tipo === t); return vs.length ? `<details class="imp-det" ${vs.length <= 8 ? "open" : ""}><summary>${esc(d.etichette[t])} <span class="n">${vs.length}</span></summary>${vs.map(voce).join("")}</details>` : ""; }).join("") || '<div class="avhelp">Ancora niente: dille chi sei o come vuoi che si comporti.</div>';
  const uscite = d.uscite.length ? d.uscite.map(u => `<div class="mn-us"><b>${tm(u.t)}</b> · ${esc(u.dest)}${Object.keys(u.oscurati || {}).length ? ` · 🛡 nascosti: ${Object.entries(u.oscurati).map(([k, n]) => n + " " + esc(k.replace(/_/g, " "))).join(", ")}` : ""}<br><span>${esc(u.anteprima || "")}${u.nota ? " — " + esc(u.nota) : ""}</span></div>`).join("") : '<div class="avhelp">Nessuna uscita registrata: finora non è uscito niente.</div>';
  c.innerHTML = `<h3>Mente</h3><div class="avhelp">Tutto ciò che AlisAI sa di te e come deve comportarsi: memoria, carattere, regole. Puoi leggere, correggere, aggiungere e dimenticare ogni cosa. <b>Resta su questo server</b>: ai servizi esterni non esce mai.</div>
    <div class="imp-cols">
      <div class="imp-col">
        <div class="imp-az"><button class="btn ok solo-lab" id="mn-rb">🔁 REBRAIN · auto-miglioramento</button></div>
        <div class="cfg-r imp-r"><label>Impara da sola</label><input type="checkbox" id="mn-auto" ${d.impara_auto ? "checked" : ""}><div class="n">Ricorda in locale ciò che dici di durevole e ti avvisa in chat. Finora ha imparato: ${nAuto}.</div></div>
        <div class="cfg-g">AGGIUNGI</div>
        <div class="mn-add"><select id="mn-tipo">${opz("regola")}</select><input type="text" id="mn-testo" placeholder="Es.: Con Tommaso rispondi in modo breve e diretto"><button class="btn ok sm" id="mn-agg">Aggiungi</button></div>
        <details class="imp-det"><summary>🛡 Registro delle uscite <span class="n">${d.uscite.length}</span></summary><div class="avhelp">Ciò che è uscito verso servizi esterni, con i dati personali già oscurati ([PERSONA_1], [EMAIL_1]…). Ricordi, carattere e documenti non escono mai.</div>${uscite}</details>
      </div>
      <div class="imp-col">
        <div class="mn-filtri"><button class="btn sm on" data-f="tutti">Tutto (${d.voci.length})</button><button class="btn sm" data-f="auto">🧠 Imparato da lei (${nAuto})</button></div>
        ${gruppi}
      </div>
    </div>`;
  $("mn-rb").onclick = () => { IMP.sez = "Rebrain"; impDisegna(); };
  if (typeof rvBanner === "function") rvBanner(c);   // web/revisione.js
  $("mn-auto").onchange = async e => { await post({ azione: "impara_auto", valore: e.target.checked }); };
  $("mn-agg").onclick = async () => { const t = $("mn-testo").value.trim(); if (t.length < 3) return; const r = await post({ azione: "aggiungi", testo: t, tipo: $("mn-tipo").value }); if (r.ok) impMente(c); };
  $("mn-testo").addEventListener("keydown", e => { if (e.key === "Enter") $("mn-agg").click(); });
  c.querySelectorAll(".mn-v").forEach(r => { const id = +r.dataset.id;
    r.querySelector("[data-k=t]").onchange = e => post({ azione: "modifica", id, testo: e.target.value });
    r.querySelector("[data-k=p]").onchange = async e => { await post({ azione: "modifica", id, tipo: e.target.value }); impMente(c); };
    r.querySelector(".mn-x").onclick = async () => { if (confirm("Dimenticare questa cosa?")) { await post({ azione: "elimina", id }); impMente(c); } }; });
  c.querySelectorAll(".mn-filtri button").forEach(b => b.onclick = () => { c.querySelectorAll(".mn-filtri button").forEach(x => x.classList.toggle("on", x === b));
    c.querySelectorAll(".mn-v").forEach(r => r.style.display = b.dataset.f === "auto" && !r.querySelector(".mn-b.auto") ? "none" : ""); });
}