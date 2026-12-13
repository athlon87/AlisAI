/* ======================= conversazioni salvate ======================= */
const CV = { id: 0, lista: null, chiuse: new Set(JSON.parse(store.get("cv_chiuse") || "[]")), lavoro: false, avviato: false, q: "", form: null, conf: 0, sposta: 0, tm: 0, undoT: 0 };
const cvUrl = p => "/api/conv" + p + (p.includes("?") ? "&" : "?") + authQ() + "&utente=" + encodeURIComponent(utente);
async function cvApi(p, body) {
  const r = await fetch(cvUrl(p), body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.detail || ("errore " + r.status)); return j;
}
const cvQuando = t => new Date(t * 1000).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(",", "");
const cvCanale = c => ({ telegram: "✈", discord: "🎧", pc: "🖥", web: "" }[c] || "");
const cvTok = n => n >= 1000 ? (n / 1000).toFixed(1).replace(".", ",") + "k" : String(n);
function cvToast(testo, azione, onAz, ms = 10000) {
  const t = $("cv-toast") || document.body.appendChild(Object.assign(document.createElement("div"), { id: "cv-toast" }));
  t.innerHTML = `<span>${esc(testo)}</span>`; t.style.display = "flex";
  if (azione) { const b = document.createElement("button"); b.textContent = azione; b.onclick = () => { clearTimeout(CV.undoT); t.style.display = "none"; onAz(); }; t.appendChild(b); }
  clearTimeout(CV.undoT); CV.undoT = setTimeout(() => { t.style.display = "none"; }, ms);
}
function cvBarra(c) {   // titolo, cartella, peso del contesto, pulsante Compatta
  const l = CV.lista, cur = l && l.conversazioni.find(x => x.id === CV.id);
  if (!$("cv-tit").querySelector("input")) $("cv-tit").textContent = cur ? cur.titolo : "Nuova conversazione";
  const f = cur && cur.cartella_id && l.cartelle.find(x => x.id === cur.cartella_id); $("cv-fold").textContent = f ? "📁 " + f.nome : "";
  const x = c || (l && l.contesto) || { token: 0 };
  $("cv-ctx").textContent = x.token ? "≈ " + cvTok(x.token) + " token" + (cur && cur.risparmio ? " · −" + cvTok(cur.risparmio) : "") : "";
  $("cv-ctx").classList.toggle("pieno", !!x.fuori); $("cv-ctx").title = (x.fuori ? "Ci sono messaggi vecchi che non entrano più nel prompt: compatta per tenerne il senso. " : "") + "Stima di ciò che Alisa legge in questa conversazione (riassunto + ultimi messaggi)";
  $("cv-comp").disabled = !x.compattabile;
}
async function cvAgg() {
  try { CV.lista = await cvApi(""); if (CV.lista.corrente) CV.id = CV.id || CV.lista.corrente; cvBarra(); if ($("cv-pan").classList.contains("open") || document.body.classList.contains("stile-basico")) cvDisegna(); } catch (_) {}
}
async function cvApri(id, mid) {
  CV.lavoro = true;
  try {
    const d = await cvApi("/" + id); CV.id = d.id; const lg = $("log"); lg.innerHTML = "";
    const vecchi = d.messaggi.filter(m => m.compattato).length;
    if (d.riassunto) { const b = document.createElement("div"); b.className = "msg system cv-ris";
      b.innerHTML = `<details><summary>📦 Conversazione compattata: ${vecchi} messaggi vecchi riassunti (contesto risparmiato ≈ ${cvTok(d.risparmio)} token)</summary><div style="white-space:pre-wrap;margin-top:6px">${esc(d.riassunto)}</div></details>`; lg.appendChild(b); }
    for (const m of d.messaggi) add(m.ruolo === "utente" ? "user" : "alisai", m.testo, m.compattato ? "cv-vec" : "", { quando: m.quando, mid: m.id, meta: m.canale && m.canale !== "web" ? ({ telegram: "TELEGRAM", discord: "DISCORD", pc: "DAL PC" }[m.canale] || "") : "" });
    lg.querySelectorAll(".msg").forEach(x => { x.style.animation = "none"; });
    lg.scrollTop = lg.scrollHeight;
    if (mid) { const el = lg.querySelector(`[data-mid="${mid}"]`); if (el) { el.scrollIntoView({ block: "center" }); el.classList.add("cv-trov"); setTimeout(() => el.classList.remove("cv-trov"), 3500); } }
    await cvAgg(); cvBarra(d.contesto);
  } catch (e) { add("system", "Non riesco ad aprire la conversazione: " + e.message); }
  setTimeout(() => { CV.lavoro = false; }, 400);
}
async function cvNuova(cartella) {
  CV.lavoro = true;
  try { const r = await cvApi("", { azione: "nuova", cartella_id: cartella || null }); CV.id = r.id; await cvApri(r.id); $("input").focus(); } catch (e) { add("system", e.message); }
  setTimeout(() => { CV.lavoro = false; }, 400);
}
async function cvAz(body, dopo) { CV.lavoro = true; try { const r = await cvApi("", body); if (dopo) await dopo(r); } catch (e) { cvToast("Errore: " + e.message); } setTimeout(() => { CV.lavoro = false; }, 400); await cvAgg(); }
function cvRinomina(id, titolo) { return cvAz({ azione: "rinomina", id, titolo }); }
function cvElimina(id) {
  const t = (CV.lista.conversazioni.find(x => x.id === id) || {}).titolo || "";
  cvAz({ azione: "elimina", id }, async r => {
    if (r.corrente) await cvApri(r.corrente);
    cvToast("Conversazione eliminata", "ANNULLA", async () => { await cvAz({ azione: "ripristina", id }, () => cvApri(id)); }, 10000);
  });
}
async function cvCompatta() {
  const b = $("cv-comp"); b.disabled = true; const t0 = b.innerHTML; b.textContent = "… sto riassumendo (in locale)";
  CV.lavoro = true;
  try { const r = await cvApi("", { azione: "compatta", id: CV.id }); await cvApri(CV.id);
    cvToast(`Compattata: ${r.messaggi} messaggi → riassunto. Contesto ${cvTok(r.prima)} → ${cvTok(r.dopo)} token (−${cvTok(r.risparmiati)}).`, null, null, 12000);
  } catch (e) { cvToast("Non riesco a compattare: " + e.message, null, null, 8000); }
  b.innerHTML = t0; setTimeout(() => { CV.lavoro = false; }, 400); cvAgg();
}
function cvVoce(c) {   // una riga dell'elenco
  const el = document.createElement("div"); el.className = "cv-i" + (c.id === CV.id ? " cur" : "");
  const sub = [cvQuando(c.aggiornato), cvCanale(c.canale), c.n + " msg", c.compattata ? "📦" : ""].filter(Boolean).join(" · ");
  el.innerHTML = `<b>${esc(c.titolo)}</b><small>${esc(sub)}</small>` + (c.brano ? `<em>${esc(c.brano)}</em>` : "");
  el.onclick = ev => { if (ev.target.closest("button,select,input,.cv-conf")) return; $("cv-pan").classList.remove("open"); cvApri(c.id, c.mid); };
  if (c.brano === undefined) {
    const az = document.createElement("div"); az.className = "cv-az";
    const mk = (txt, tit, fn) => { const b = document.createElement("button"); b.textContent = txt; b.title = tit; b.onclick = fn; az.appendChild(b); };
    mk("✎", "Rinomina", () => { const n = prompt("Nuovo titolo", c.titolo); if (n && n.trim()) cvRinomina(c.id, n.trim()); });
    mk("📁", "Sposta in una cartella", () => { CV.sposta = CV.sposta === c.id ? 0 : c.id; CV.conf = 0; cvDisegna(); });
    mk("🗑", "Elimina", () => { CV.conf = CV.conf === c.id ? 0 : c.id; CV.sposta = 0; cvDisegna(); });
    el.appendChild(az);
    if (CV.sposta === c.id) { const s = document.createElement("select"); s.style.marginTop = "6px";
      s.innerHTML = `<option value="">Nessuna cartella</option>` + CV.lista.cartelle.map(f => `<option value="${f.id}"${f.id === c.cartella_id ? " selected" : ""}>📁 ${esc(f.nome)}</option>`).join("");
      s.onchange = () => { CV.sposta = 0; cvAz({ azione: "sposta", id: c.id, cartella_id: s.value || null }); }; el.appendChild(s); }
    if (CV.conf === c.id) { const w = document.createElement("div"); w.className = "cv-conf";
      w.innerHTML = `Eliminare «${esc(c.titolo)}»? Spariscono solo i messaggi di questa conversazione: i ricordi di Alisa (Mente) restano. Potrai annullare per qualche secondo.<br>`;
      const si = document.createElement("button"); si.textContent = "Elimina"; si.style.color = "var(--bad)"; si.onclick = () => { CV.conf = 0; cvElimina(c.id); };
      const no = document.createElement("button"); no.textContent = "No"; no.onclick = () => { CV.conf = 0; cvDisegna(); }; w.append(si, no); el.appendChild(w); }
  }
  return el;
}
function cvFormCartella(f) {
  const w = document.createElement("div"); w.className = "cv-form";
  w.innerHTML = `<label>NOME DELLA CARTELLA / PROGETTO</label><input class="n" maxlength="60" value="${esc(f.nome || "")}">
    <label>ISTRUZIONI (valgono in tutte le conversazioni della cartella)</label><textarea class="i" rows="3" placeholder="Es.: rispondi in breve, dammi del tu, usa i prezzi in euro…">${esc(f.istruzioni || "")}</textarea>
    <label>NOTE FISSE (informazioni che Alisa deve sempre avere in questa cartella)</label><textarea class="o" rows="4" placeholder="Es.: il mutuo è al 3%, la casa è in via…">${esc(f.note || "")}</textarea>
    <div style="display:flex;gap:6px;flex-wrap:wrap"><button class="s">Salva</button><button class="a">Annulla</button>${f.id ? '<button class="d" style="color:var(--bad)">Elimina cartella</button>' : ""}</div>
    <div class="avhelp" style="font-size:11px;opacity:.7">Istruzioni e note restano sul tuo computer ed entrano nel prompt solo per le conversazioni di questa cartella.</div>`;
  w.querySelector(".s").onclick = () => { const nome = w.querySelector(".n").value.trim(); if (!nome) return w.querySelector(".n").focus();
    CV.form = null; cvAz({ azione: "cartella_salva", id: f.id || null, nome, istruzioni: w.querySelector(".i").value, note: w.querySelector(".o").value }); };
  w.querySelector(".a").onclick = () => { CV.form = null; cvDisegna(); };
  const d = w.querySelector(".d"); if (d) d.onclick = () => { if (confirm(`Eliminare la cartella «${f.nome}»? Le sue conversazioni NON vengono cancellate: restano senza cartella.`)) { CV.form = null; cvAz({ azione: "cartella_elimina", id: f.id }); } };
  return w;
}
function cvDisegna() {
  const box = $("cv-lista"), l = CV.lista; if (!l) return; box.innerHTML = "";
  const gruppo = (titolo, items, f) => {
    if (titolo) { const h = document.createElement("div"); h.className = "cv-f"; const ch = CV.chiuse.has(f.id);
      h.innerHTML = `<span>${ch ? "▸" : "▾"} 📁 ${esc(titolo)}</span><i>${items.length}</i>`;
      const ed = document.createElement("button"); ed.textContent = "✎"; ed.title = "Istruzioni e note della cartella"; ed.onclick = ev => { ev.stopPropagation(); CV.form = CV.form && CV.form.id === f.id ? null : f; cvDisegna(); }; h.appendChild(ed);
      const nu = document.createElement("button"); nu.textContent = "+"; nu.title = "Nuova conversazione in questa cartella"; nu.onclick = ev => { ev.stopPropagation(); $("cv-pan").classList.remove("open"); cvNuova(f.id); }; h.appendChild(nu);
      h.onclick = () => { ch ? CV.chiuse.delete(f.id) : CV.chiuse.add(f.id); try { store.set("cv_chiuse", JSON.stringify([...CV.chiuse])); } catch (_) {} cvDisegna(); }; box.appendChild(h);
      if (CV.form && CV.form.id === f.id) box.appendChild(cvFormCartella(f));
      if (ch) return; }
    items.forEach(c => box.appendChild(cvVoce(c)));
  };
  if (CV.form && !CV.form.id) box.appendChild(cvFormCartella(CV.form));
  for (const f of l.cartelle) gruppo(f.nome, l.conversazioni.filter(c => c.cartella_id === f.id), f);
  const libere = l.conversazioni.filter(c => !c.cartella_id || !l.cartelle.some(f => f.id === c.cartella_id));
  if (l.cartelle.length && libere.length) { const h = document.createElement("div"); h.className = "cv-f"; h.innerHTML = `<span style="color:var(--muted)">SENZA CARTELLA</span><i>${libere.length}</i>`; box.appendChild(h); }
  gruppo("", libere);
  if (!l.conversazioni.length) box.innerHTML += '<div class="avhelp" style="padding:12px">Nessuna conversazione salvata. Scrivi qualcosa a Alisa: la prima nasce da sola.</div>';
}
async function cvRicerca(q) {
  const box = $("cv-lista"); if (!q.trim()) { cvDisegna(); return; }
  try { const r = await cvApi("/cerca?q=" + encodeURIComponent(q)); box.innerHTML = "";
    if (!r.trovate.length) { box.innerHTML = '<div class="avhelp" style="padding:12px">Nessun risultato.</div>'; return; }
    r.trovate.forEach(c => box.appendChild(cvVoce({ ...c, aggiornato: c.quando, n: c.trovati ? c.trovati + " risultati" : "titolo", compattata: false, canale: "" })));
  } catch (e) { box.innerHTML = `<div class="avhelp" style="padding:12px">${esc(e.message)}</div>`; }
}
function cvInit() {
  const p = document.createElement("div"); p.id = "cv-pan";
  p.innerHTML = `<div class="cvh"><span>CONVERSAZIONI</span><button id="cv-x" title="Chiudi">✕</button></div>
    <div class="cvt"><button id="cv-n2">+ Nuova conversazione</button><button id="cv-nf">📁 Nuova cartella</button></div>
    <input id="cv-q" placeholder="Cerca nelle conversazioni…" autocomplete="off"><div id="cv-lista"></div>`;
  document.body.appendChild(p);
  const apri = () => { p.classList.add("open"); CV.q = ""; $("cv-q").value = ""; cvAgg(); };
  $("cv-menu").onclick = () => p.classList.contains("open") ? p.classList.remove("open") : apri();
  $("cv-x").onclick = () => p.classList.remove("open");
  $("cv-new").onclick = () => cvNuova(); $("cv-n2").onclick = () => { p.classList.remove("open"); cvNuova(); };
  $("cv-nf").onclick = () => { CV.form = { id: 0, nome: "", istruzioni: "", note: "" }; cvDisegna(); const n = p.querySelector(".cv-form .n"); if (n) n.focus(); };
  $("cv-comp").onclick = cvCompatta;
  $("cv-q").oninput = e => { clearTimeout(CV.tm); CV.tm = setTimeout(() => cvRicerca(e.target.value), 250); };
  document.addEventListener("keydown", e => { if (e.key === "Escape") p.classList.remove("open"); });
  $("log").addEventListener("click", () => p.classList.remove("open"));
  $("cv-tit").onclick = () => {
    if ($("cv-tit").querySelector("input") || !CV.lista) return; const cur = CV.lista.conversazioni.find(x => x.id === CV.id); if (!cur) return;
    const i = document.createElement("input"); i.value = cur.titolo; i.maxLength = 100; $("cv-tit").textContent = ""; $("cv-tit").appendChild(i); i.focus(); i.select();
    const fine = ok => { if ($("cv-tit").contains(i)) { $("cv-tit").textContent = cur.titolo; if (ok && i.value.trim() && i.value.trim() !== cur.titolo) cvRinomina(cur.id, i.value.trim()); } };
    i.onkeydown = e => { if (e.key === "Enter") fine(true); else if (e.key === "Escape") fine(false); }; i.onblur = () => fine(true);
  };
}
async function cvAvvia() {   // all'apertura: si riprende dove eri (conversazione corrente)
  if (CV.avviato) return; CV.avviato = true;
  try { await cvAgg(); if (CV.lista && CV.lista.corrente) await cvApri(CV.lista.corrente); } catch (_) { CV.avviato = false; }
}
cvInit();
