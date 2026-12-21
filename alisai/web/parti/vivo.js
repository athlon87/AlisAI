/* ---- «Parla con Alisa»: si parla e si ascolta a turno, senza toccare niente; la fotocamera si accende solo se serve e Alisa guarda ciò che è inquadrato in quel momento. L'immagine parte solo insieme a una domanda (campo «immagine», vedi alisai/videocamera.py),
   va soltanto al proprio server e non si salva. Chiusa la vista, fotocamera e microfono sono spenti. ---- */
const VIVO = { aperto: false, butta: false, foto: () => null, ascolta: () => {} };
(function vivo() {
  const top = $("tel-top"); if (!top) return;
  const ic = d => `<svg viewBox="0 0 24 24">${d}</svg>`, FERMA_MS = 5 * 60000, MAX = 560 * 1024;
  const live = document.createElement("button"); live.type = "button"; live.id = "tel-live"; live.className = "ib"; live.title = "Parla con Alisa"; live.setAttribute("aria-label", "Parla con Alisa a voce"); live.innerHTML = ic('<path d="M4 10v4M8 6.5v11M12 3.5v17M16 7.5v9M20 10v4"/>'); $("conv").after(live);
  // foto: apre la fotocamera del telefono e lo scatto diventa un allegato, da mandare con la domanda
  const foto = document.createElement("button"), scatto = document.createElement("input"); scatto.type = "file"; scatto.id = "scatto"; scatto.accept = "image/*"; scatto.setAttribute("capture", "environment"); scatto.hidden = true;
  foto.type = "button"; foto.id = "tel-foto"; foto.className = "ib"; foto.title = "Scatta una foto"; foto.setAttribute("aria-label", "Scatta una foto da mandare ad Alisa"); foto.innerHTML = ic('<path d="M4 8h3l2-3h6l2 3h3a1 1 0 011 1v9a1 1 0 01-1 1H4a1 1 0 01-1-1V9a1 1 0 011-1z"/><circle cx="12" cy="13" r="3.5"/>'); $("conv").after(foto, scatto);
  foto.onclick = () => scatto.click(); scatto.onchange = () => { addFiles([...scatto.files]); scatto.value = ""; };
  const v = document.createElement("div"); v.id = "vivo"; v.setAttribute("role", "dialog"); v.setAttribute("aria-label", "Parla con Alisa");
  v.innerHTML = `<video playsinline muted autoplay></video><button type="button" id="vv-alisa" aria-label="Ferma la risposta"><img alt=""></button><div class="vv-su"><div class="vv-st"><span></span><small>Le immagini vanno solo al tuo AlisAI e non si salvano</small></div>
      <button type="button" id="vv-luce" aria-label="Luce" hidden>${ic('<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>')}</button><button type="button" id="vv-lente" aria-label="Cambia lente" hidden></button><button type="button" id="vv-largo" aria-label="Inquadratura più larga o normale" hidden></button><button type="button" id="vv-gira" aria-label="Fotocamera davanti o dietro">${ic('<path d="M4 9a8 8 0 0114-3l2 2M20 15a8 8 0 01-14 3l-2-2M20 3v5h-5M4 21v-5h5"/>')}</button></div>
    <div class="vv-giu"><div class="vv-tx" aria-live="polite"></div><div class="vv-ta"><button type="button" id="vv-mic" aria-label="Microfono">${ic('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3"/>')}</button>
      <button type="button" id="vv-cam" aria-label="Accendi o spegni la fotocamera">${ic('<rect x="3" y="6" width="12.5" height="12" rx="2.5"/><path d="M15.5 10.5l5.5-3v9l-5.5-3z"/>')}</button>
      <button type="button" id="vv-cosa">Cosa vedi?</button><button type="button" id="vv-fine" aria-label="Chiudi">${ic('<path d="M6 6l12 12M18 6L6 18"/>')}</button></div></div>`;
  document.body.appendChild(v);
  const video = v.querySelector("video"), stato = v.querySelector(".vv-st span"), testo = v.querySelector(".vv-tx"), tela = document.createElement("canvas");
  let flusso = null, lato = "environment", prima = null, giro = 0, fermo = 0, vuoto = 0, falliti = 0, zitto = false, ultima = 0, tocca = false, sveglio = null, largo = 0, lenti = [], quale = 0, onda = 0;
  const STATI = { listening: "Ti ascolto", thinking: "Guardo e penso…", speaking: "Tocca lo schermo per fermarmi", offline: "Non collegata" };
  const registra = () => !!rec && rec.state === "recording";
  const mostra = () => { const s = document.body.dataset.state || "idle"; STATI.thinking = flusso ? "Guardo e penso…" : "Sto pensando…"; v.dataset.s = zitto && s === "listening" ? "idle" : s; const t = STATI[s] && !(zitto && s === "listening") ? STATI[s] : zitto ? "Microfono spento" : "Un attimo…"; if (stato.textContent !== t) stato.textContent = t; };
  const scrivi = (chi, t) => { testo.textContent = ""; if (chi) { const i = document.createElement("i"); i.textContent = chi; testo.appendChild(i); } testo.append(t || ""); testo.scrollTop = testo.scrollHeight; };
  const spegni = () => { if (flusso) flusso.getTracks().forEach(t => t.stop()); flusso = null; video.srcObject = null; };
  const smetti = () => { if (registra()) { VIVO.butta = true; rec.stop(); } };   // ciò che stava registrando non parte

  VIVO.foto = () => {   // l'inquadratura di adesso, sotto i 600 KB che accetta il server
    if (!VIVO.aperto || !flusso || !video.videoWidth) return null;
    const k = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight)); tela.width = Math.round(video.videoWidth * k); tela.height = Math.round(video.videoHeight * k);
    tela.getContext("2d").drawImage(video, 0, 0, tela.width, tela.height);
    for (const q of [.82, .65, .45]) { const d = tela.toDataURL("image/jpeg", q).split(",")[1] || ""; if (d && d.length * .75 < MAX) return { mime: "image/jpeg", data: d }; }
    return null;
  };
  /* le lenti dietro: il telefono ne ha più d'una e «environment» può prendere il teleobiettivo. Si parte dalla principale (numero più basso), il tasto passa alle altre e la scelta resta sul telefono */
  async function trovaLenti() {
    const d = (await navigator.mediaDevices.enumerateDevices()).filter(x => x.kind === "videoinput" && x.deviceId), n = x => +(/(\d+)\D*$/.exec(x.label.replace(/,.*$/, "")) || [0, 99])[1];
    return d.filter(x => /back|rear|environment|posterior|retro/i.test(x.label)).sort((x, y) => n(x) - n(y)).map(x => x.deviceId);
  }
  const prendi = id => navigator.mediaDevices.getUserMedia({ audio: false, video: { ...(id ? { deviceId: { exact: id } } : { facingMode: { ideal: lato } }), width: { ideal: 1600 }, height: { ideal: 1200 }, aspectRatio: { ideal: 4 / 3 } } });   // 4:3 è tutto il sensore: il 16:9 ne taglia un pezzo e sembra ingrandito
  async function accendi() {
    spegni(); const mio = ++giro, dietro = lato === "environment", ferma = s => s.getTracks().forEach(t => t.stop()), via = () => !VIVO.aperto || mio !== giro;
    let id = dietro ? store.get("vivo_lente") || "" : "", s;
    try { s = await prendi(id); } catch (e) { if (!id || e.name === "NotAllowedError") throw e; store.set("vivo_lente", ""); id = ""; s = await prendi(""); }   // la lente scelta non c'è più
    if (via()) { ferma(s); return false; }   // chiusa (o girata) mentre si accendeva
    flusso = s; lenti = dietro ? await trovaLenti().catch(() => []) : []; if (via()) { ferma(s); return false; }
    const usata = () => (s.getVideoTracks()[0].getSettings() || {}).deviceId;
    if (!id && lenti.length > 1 && usata() !== lenti[0]) { ferma(s); try { s = await prendi(lenti[0]); } catch (_) { s = await prendi(""); } if (via()) { ferma(s); return false; } }
    flusso = s; video.srcObject = s; video.play().catch(() => {}); v.classList.toggle("davanti", !dietro); v.classList.add("vede"); $("vv-cam").classList.add("on");
    quale = Math.max(0, lenti.indexOf(usata())); $("vv-lente").hidden = lenti.length < 2; $("vv-lente").textContent = `${quale + 1}/${lenti.length}`;
    const tr = s.getVideoTracks()[0], cap = tr.getCapabilities ? tr.getCapabilities() : {}, z = cap.zoom; $("vv-luce").hidden = !cap.torch; $("vv-luce").classList.remove("on");
    largo = z && z.min < 1 ? z.min : 0; $("vv-largo").hidden = !largo; if (z) zoom(largo && store.get("vivo_largo") === "1" ? largo : Math.max(1, z.min));
    tr.onended = () => { if (flusso === s) spegniCam(); }; mostra(); return true;
  }
  async function zoom(z) { try { await flusso.getVideoTracks()[0].applyConstraints({ advanced: [{ zoom: z }] }); } catch (_) { return; } const b = $("vv-largo"); b.classList.toggle("on", z < 1); b.textContent = z < 1 ? "1×" : largo.toFixed(1).replace(".", ",") + "×"; }   // grandangolo, se il telefono lo offre
  function spegniCam() { giro++; spegni(); v.classList.remove("vede", "davanti"); $("vv-cam").classList.remove("on"); ["vv-luce", "vv-largo", "vv-lente"].forEach(x => $(x).hidden = true); mostra(); }
  async function cam(si) {   // se la fotocamera non parte si continua a voce
    if (!si) return spegniCam(); try { await accendi(); } catch (e) { spegniCam(); scrivi("", "Fotocamera non disponibile: " + (ERR[e.name] || e.message || e.name) + ". Puoi continuare a voce."); }
  }
  const ERR = { NotAllowedError: "manca il permesso: abilita la fotocamera per AlisAI nelle impostazioni del telefono", NotFoundError: "non trovo una fotocamera", NotReadableError: "la sta usando un'altra app" };
  async function ascolta() {
    if (!VIVO.aperto || zitto || tocca || registra() || document.body.dataset.state !== "idle") return; tocca = true;
    try { await toggleMic(); } finally { tocca = false; }
    if (!VIVO.aperto) return;
    if (registra()) falliti = 0; else if (++falliti >= 2) { microfono(false); scrivi("", "Il microfono non parte: controlla il permesso, poi tocca il tasto del microfono."); }
  }
  VIVO.ascolta = ascolta;
  function microfono(si) { zitto = !si; convCont = si; if (!si) smetti(); $("vv-mic").classList.toggle("on", si); $("vv-mic").setAttribute("aria-label", si ? "Spegni il microfono" : "Accendi il microfono"); mostra(); }
  const lascia = () => { try { if (sveglio) sveglio.release(); } catch (_) {} sveglio = null; };
  function anima() {   // l'alone di Alisa segue la voce (la tua mentre ascolta, la sua mentre parla)
    if (!VIVO.aperto) return; requestAnimationFrame(anima); if (flusso) return; let l = 0;
    if (document.body.dataset.state === "speaking" && ttsAnalyser && !audioEl.paused) { ttsAnalyser.getByteTimeDomainData(ttsBuf); for (const x of ttsBuf) l = Math.max(l, Math.abs(x - 128) / 90); } else if (registra()) l = level;
    level *= .9; onda = Math.max(onda * .9, Math.min(1, l)); v.style.setProperty("--onda", onda.toFixed(3));
  }
  async function apri() {
    if (VIVO.aperto) return;
    if (dorme) return add("system", "💤 Sto dormendo: riaccendimi per parlare.");
    if (!navigator.mediaDevices || !window.isSecureContext) return add("system", "Microfono e fotocamera funzionano solo con l'indirizzo https di Tailscale.");
    if (!ws || ws.readyState !== 1) return add("system", "Non connesso al server.");
    smetti(); stopVoice(); prima = { speak, convCont }; VIVO.aperto = true; speak = true; falliti = 0; vuoto = 0; ultima = Date.now(); lato = "environment";
    const im = [...document.querySelectorAll("#vavatar img")].find(x => x.naturalWidth); v.querySelector("#vv-alisa img").src = im ? im.currentSrc || im.src : "/brand/icon-512.png";
    scrivi("", "Parla pure, ti ascolto."); v.classList.add("on"); microfono(!muto); if (muto) scrivi("", "Il microfono è in MUTO: riaccendilo da «Altro».");
    history.pushState({ vivo: 1 }, "");   // il tasto Indietro di Android chiude questa vista, non l'app
    anima();
    try { sveglio = await navigator.wakeLock.request("screen"); } catch (_) {}   // lo schermo non si spegne mentre si parla
    if (!VIVO.aperto) return lascia(); clearInterval(fermo); fermo = setInterval(battito, 1000); if (document.body.dataset.state !== "offline") setState("idle", ""); ascolta();
  }
  function chiudi(daIndietro) {
    if (!VIVO.aperto) return; VIVO.aperto = false; giro++; clearInterval(fermo); smetti(); spegniCam(); lascia(); stopVoice(); convCont = prima.convCont; speak = prima.speak; v.classList.remove("on");
    if (daIndietro !== true && history.state && history.state.vivo) history.back();
  }
  function battito() {   // se per qualunque motivo è rimasta ferma, torna ad ascoltare; dopo 5 minuti senza domande si chiude da sola
    if (Date.now() - ultima > FERMA_MS) { chiudi(); return add("system", "Ho smesso di ascoltare: da cinque minuti non mi chiedevi niente."); }
    if (dorme) return chiudi();
    if (muto && !zitto) microfono(false);
    vuoto = document.body.dataset.state === "idle" && !registra() && !audioQ.length && !zitto ? vuoto + 1 : 0; if (vuoto >= 4) { vuoto = 0; ascolta(); }
  }
  live.onclick = apri; $("vv-cam").onclick = () => cam(!flusso);
  $("vv-lente").onclick = async () => { if (lenti.length < 2) return; const n = (quale + 1) % lenti.length; store.set("vivo_lente", lenti[n]); await cam(true); if (flusso) scrivi("", `Lente ${quale + 1} di ${lenti.length}. Quando vedi bene fermati qui: me la ricordo.`); }; $("vv-fine").onclick = () => chiudi();
  $("vv-mic").onclick = () => { if (zitto && muto) return scrivi("", "Il microfono è in MUTO: riaccendilo da «Altro»."); falliti = 0; microfono(zitto); if (!zitto && document.body.dataset.state === "idle") ascolta(); };
  $("vv-gira").onclick = async () => { lato = lato === "user" ? "environment" : "user"; await cam(true); };
  $("vv-largo").onclick = () => { const w = !$("vv-largo").classList.contains("on"); store.set("vivo_largo", w ? "1" : ""); zoom(w ? largo : 1); };
  $("vv-luce").onclick = async () => { const b = $("vv-luce"), on = !b.classList.contains("on"); try { await flusso.getVideoTracks()[0].applyConstraints({ advanced: [{ torch: on }] }); b.classList.toggle("on", on); } catch (_) { b.hidden = true; } };
  $("vv-cosa").onclick = () => { const im = VIVO.foto(); if (!im) return scrivi("", "L'immagine non è ancora pronta: riprova."); if (!ws || ws.readyState !== 1) return scrivi("", "Non connesso al server."); smetti(); stopVoice(); ultima = Date.now(); ws.send(JSON.stringify({ type: "text", text: "Cosa vedi?", speak: true, immagine: im })); setState("thinking", ""); };
  $("vv-alisa").onclick = video.onclick = () => { if (document.body.dataset.state === "speaking") { stopVoice(); ascolta(); } };
  document.addEventListener("alisa-evento", e => { const d = e.detail || {}; if (!VIVO.aperto || d.type !== "message" || !d.text) return; ultima = Date.now(); if (d.role === "user") scrivi("Tu", d.text); else scrivi(d.role === "alisai" ? "Alisa" : "", d.text); });
  addEventListener("popstate", () => chiudi(true)); document.addEventListener("visibilitychange", () => { if (document.hidden) chiudi(); });
  new MutationObserver(() => VIVO.aperto && mostra()).observe(document.body, { attributes: true, attributeFilter: ["data-state"] });
})();
