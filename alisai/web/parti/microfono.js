/* ======================= microfono ======================= */
async function toggleMic() {
  if (dorme) return add("system", "💤 Sto dormendo: riaccendimi con il tasto STAND BY per usare il microfono.");
  if (muto) return add("system", "🎙 Il microfono è silenziato: premi MUTO per riattivarlo.");
  if (rec && rec.state === "recording") { rec.stop(); return; }
  if (!navigator.mediaDevices || !window.isSecureContext)
    return add("system", "Il microfono funziona solo in HTTPS (indirizzo di Tailscale) o aprendo Alisa dal suo file di avvio.");
  const dalVivo = VIVO.aperto;   // fotocamera dal vivo (vivo.js)
  try {
    const cond = window.__chiamataStream && window.__chiamataStream.active ? window.__chiamataStream : null;   // audio-chiamata: ascolto l'audio condiviso
    const stream = cond ? new MediaStream(cond.getAudioTracks()) : await navigator.mediaDevices.getUserMedia({ audio: AUDIO.vincoli(!!window.__chiamataMic) });
    if (dalVivo && !VIVO.aperto) { stream.getTracks().forEach(t => t.stop()); return; }   // chiusa mentre si accendeva il microfono
    const mime = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg"].find(m => MediaRecorder.isTypeSupported(m)) || "";
    const ac = new AudioContext(), an = ac.createAnalyser(), buf = new Uint8Array(256);
    const entrata = cond ? (ac.createMediaStreamSource(stream).connect(an), stream) : AUDIO.elabora(stream, ac, an);   // Impostazioni → Voce → Audio: guadagno, filtro anti-rumore
    rec = new MediaRecorder(entrata, mime ? { mimeType: mime } : {}); chunks = [];
    let silentSince = null, spoke = false, t0 = Date.now();
    const meter = setInterval(() => {   // si ferma da solo dopo 1,2 s di silenzio
      an.getByteTimeDomainData(buf); const v = Math.max(...buf.map(x => Math.abs(x - 128))) / 128;
      level = Math.max(level, v * 2.2);
      if (v > AUDIO.cfg.sensib) { spoke = true; silentSince = null; } else if (spoke) { silentSince ??= Date.now(); }
      if (((spoke && silentSince && Date.now() - silentSince > AUDIO.pausaEff() * 1000) || Date.now() - t0 > AUDIO.maxEff() * 1000) && rec.state === "recording") rec.stop();
    }, 80);
    rec.ondataavailable = e => e.data.size && chunks.push(e.data);
    rec.onstop = async () => {
      clearInterval(meter); clearInterval(ac.__gate); if (!cond) stream.getTracks().forEach(t => t.stop()); ac.close(); $("mic").classList.remove("rec");
      const blob = new Blob(chunks, { type: rec.mimeType });
      const butta = VIVO.butta; VIVO.butta = false;
      if (butta) { if (document.body.dataset.state === "listening") setState("idle", ""); return; }
      if (!spoke || blob.size < 2000) { setState("idle", "non ho sentito nulla"); if (VIVO.aperto) return void setTimeout(VIVO.ascolta, 300); const inCh = typeof chiamataAttiva === "function" && chiamataAttiva(); if (convCont && (inCh || ++convVuoti < 3)) setTimeout(toggleMic, inCh ? 1200 : 300); else convVuoti = 0; return; }   // in chiamata continua ad ascoltare anche dopo pause lunghe: a chiudere e' solo l'utente
      convVuoti = 0; const vista = VIVO.foto(); ws.send(JSON.stringify({ type: "audio", ...(vista ? { immagine: vista } : {}), data: await readB64(blob), mime: blob.type, conv: !!convCont, ai: window.__chiamataAI || "" })); setState("thinking", "invio audio");
    };
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "scalda" }));   // l'orecchio del server si prepara mentre parli
    rec.start(); stopVoice(); $("mic").classList.add("rec"); setState("listening", "parla pure"); if (!chiamataAttiva() && !dalVivo && AUDIO.cfg.chime) chime([880, 1320], .09, .14);
    if ("Notification" in window && Notification.permission === "default") Notification.requestPermission();
  } catch (err) {
    const perche = { NotAllowedError: "permesso negato dal browser o da Windows", NotFoundError: "nessun microfono trovato",
                     NotReadableError: "il microfono è occupato da un altro programma", OverconstrainedError: "il microfono scelto nelle impostazioni non c'è più" }[err.name];
    add("system", "Microfono non disponibile: " + (perche || err.message || err.name || "errore sconosciuto") + ".");
  }
}

/* comandi con «/»: lista che compare mentre scrivi, come in Claude Code */
let cmdAll = null, cmdSel = 0, cmdShown = [];
const cmdBox = document.createElement("div"); cmdBox.id = "cmdlist"; document.body.appendChild(cmdBox);
async function cmdLoad() { if (cmdAll) return;
  try { cmdAll = (await (await fetch("/api/comandi?" + authQ())).json()).comandi || []; } catch (_) { cmdAll = []; } }
function cmdHide() { cmdBox.style.display = "none"; cmdShown = []; }
function cmdPick(i) { const c = cmdShown[i]; if (!c) return; const inp = $("input");
  inp.value = "/" + c.nome + (c.arg ? " " : ""); cmdHide(); inp.focus(); if (!c.arg) inp.dispatchEvent(new Event("input")); }
async function cmdUpdate() { const v = $("input").value;
  if (!v.startsWith("/") || /\s/.test(v)) return cmdHide();
  await cmdLoad(); const q = v.slice(1).toLowerCase();
  cmdShown = cmdAll.filter(c => c.nome.startsWith(q)).concat(cmdAll.filter(c => !c.nome.startsWith(q) && (c.nome.includes(q) || c.desc.toLowerCase().includes(q))));
  if (!cmdShown.length) return cmdHide();
  cmdSel = Math.min(cmdSel, cmdShown.length - 1);
  cmdBox.innerHTML = cmdShown.map((c, i) => `<div class="cm${i === cmdSel ? " on" : ""}" data-i="${i}"><b>/${c.nome}</b>${c.arg ? `<i>${c.arg}</i>` : ""}<span>${c.desc}</span></div>`).join("");
  const r = $("input").getBoundingClientRect(); cmdBox.style.left = Math.max(8, r.left - 6) + "px";
  cmdBox.style.width = Math.min(560, innerWidth - 16) + "px"; cmdBox.style.bottom = (innerHeight - r.top + 12) + "px"; cmdBox.style.display = "block"; }
cmdBox.addEventListener("mousedown", e => { const el = e.target.closest(".cm"); if (el) { e.preventDefault(); cmdPick(+el.dataset.i); } });
$("input").addEventListener("input", () => { cmdSel = 0; cmdUpdate(); });
$("input").addEventListener("blur", () => setTimeout(cmdHide, 120));
$("input").addEventListener("keydown", e => {
  if (cmdShown.length && cmdBox.style.display === "block") {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); cmdSel = (cmdSel + (e.key === "ArrowDown" ? 1 : cmdShown.length - 1)) % cmdShown.length; cmdUpdate(); return; }
    if (e.key === "Tab" || (e.key === "Enter" && $("input").value.slice(1) !== cmdShown[cmdSel].nome)) { e.preventDefault(); cmdPick(cmdSel); return; }
    if (e.key === "Escape") { cmdHide(); return; }
  }
  if (e.key === "Enter") { cmdHide(); send(); } });
$("send").onclick = send;
$("mic").onclick = toggleMic;
/* conversazione continua: dopo ogni risposta parlata Alisa torna in ascolto da sola (utile in vivavoce o parlando con un'altra IA). Si spegne col tasto ↻ o col MUTO */
let convCont = store.get("conv") === "1", convVuoti = 0;
function convRiascolta() { if (!convCont || muto || dorme || (rec && rec.state === "recording") || document.body.classList.contains("mini") && false) return;
  setTimeout(() => { if (convCont && !muto && !dorme && document.body.dataset.state === "idle" && !(rec && rec.state === "recording") && audioQ.length === 0) toggleMic(); }, 600); }
const convUI = () => { const b = $("conv"); if (b) { b.classList.toggle("conv-on", convCont); b.title = convCont ? "Conversazione continua ACCESA: dopo ogni risposta torno ad ascoltare da sola (tocca per spegnere)" : "Conversazione continua spenta: tocca per farmi riascoltare da sola dopo ogni risposta"; } };
$("conv").onclick = () => { convCont = !convCont; convVuoti = 0; store.set("conv", convCont ? "1" : "0"); convUI(); if (convCont && document.body.dataset.state === "idle") toggleMic(); else if (!convCont && rec && rec.state === "recording") rec.stop(); }; convUI();
const spkUI = () => { $("spk").classList.toggle("off", !speak); const b = $("voce-btn"); if (!b) return;   // tasto VOCE in alto: la voce di Alisa (MUTO, accanto, spegne invece il microfono)
  b.style.color = speak ? "" : "#ff7a7a"; b.title = speak ? "Alisa parla: tocca per farla tacere" : "Alisa è muta: tocca per farla parlare"; b.querySelector("span").textContent = speak ? "VOCE" : "MUTA"; $("voce-on").style.display = speak ? "" : "none"; };
$("spk").onclick = () => { speak = !speak; store.set("speak", speak ? "1" : "0"); if (!speak) { try { stopVoice(); } catch (_) {} } spkUI(); }; spkUI();
$("voce-btn").onclick = () => $("spk").click();
(function sgFondoChat() {   // Sinapsi e Scena (HUD): il palco superiore finisce esattamente dove inizia il blocco chat (#cv-bar + #log + #dock), così niente si sovrappone
  const dock = $("dock"), log = $("log"), root = document.documentElement; if (!dock || !log) return;
  const f = () => {
    const mEl = document.querySelector("main"); if (!mEl) return;
    const m = mEl.getBoundingClientRect(); if (!m.height) return;
    const dRect = dock.getBoundingClientRect();
    root.style.setProperty("--dock-h", Math.max(76, Math.round(m.bottom - dRect.top)) + "px");
    const cvBar = $("cv-bar"), sgTools = $("sg-tools"), sgChips = $("sg-chips");
    const topEl = (cvBar && getComputedStyle(cvBar).display !== "none") ? cvBar : (getComputedStyle(log).display !== "none" ? log : dock);
    const raw = Math.round(m.bottom - topEl.getBoundingClientRect().top + 8);
    const maxFondo = Math.max(150, Math.round(m.height - 180));
    const clamped = Math.max(120, Math.min(maxFondo, raw));
    const b = document.body.classList;
    if (b.contains("layout-sinapsi")) {
      root.style.setProperty("--sg-fondo", clamped + "px");
      if (sgTools && sgTools.offsetHeight) {
        const ct = 8 + sgTools.offsetHeight + 6;
        root.style.setProperty("--sg-chips-top", ct + "px");
        const chH = (sgChips && sgChips.offsetHeight) ? sgChips.offsetHeight + 8 : 44;
        root.style.setProperty("--sg-chips-bottom", (ct + chH + 12) + "px");
      }
    }
    if (!b.contains("layout-dash") && !b.contains("layout-chat") && !b.contains("layout-sinapsi") && !b.contains("mini")) root.style.setProperty("--hud-fondo", b.contains("chat-full") ? "0px" : clamped + "px");   // chat grande: il cervello occupa tutto il centro, dietro la conversazione
  };
  window.aggiornaFondoMain = f;
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(f).observe(dock); new ResizeObserver(f).observe(log);
    if ($("cv-bar")) new ResizeObserver(f).observe($("cv-bar"));
    if ($("sg-tools")) new ResizeObserver(f).observe($("sg-tools"));
    if ($("sg-chips")) new ResizeObserver(f).observe($("sg-chips"));
  }
  addEventListener("resize", () => { f(); requestAnimationFrame(f); });
  new MutationObserver(() => { f(); requestAnimationFrame(f); }).observe(document.body, { attributes: true, attributeFilter: ["class", "data-avatar"] });
  new MutationObserver(f).observe(log, { childList: true }); f(); })();
$("reactor").onclick = () => { stopVoice(); setState("idle", ""); };
{ const apriGrande = on => { document.body.classList.toggle("chat-full", on); store.set("chatfull2", on ? "1" : "0"); if (window.aggiornaFondoMain) { window.aggiornaFondoMain(); requestAnimationFrame(window.aggiornaFondoMain); } if (typeof sgAdatta === "function") setTimeout(sgAdatta, 120); };
  (function fitGuard() {   // la barra di scrittura deve stare sempre dentro lo schermo: se esce, accende il paracadute
    const b = document.body, dock = $("dock"); if (!dock) return; let ultime = "", t = 0;
    const misura = () => { if (b.classList.contains("mini")) return; const r = dock.getBoundingClientRect(); if (r.height && r.bottom > innerHeight + 2) b.classList.add("fit-guard"); };
    const rivaluta = () => { clearTimeout(t); t = setTimeout(() => { b.classList.remove("fit-guard"); requestAnimationFrame(() => requestAnimationFrame(misura)); }, 250); };
    addEventListener("resize", rivaluta); addEventListener("load", () => { rivaluta(); setTimeout(rivaluta, 2500); });
    new MutationObserver(() => { const c = [...b.classList].filter(x => x !== "fit-guard").sort().join(" "); if (c !== ultime) { ultime = c; rivaluta(); } }).observe(b, { attributes: true, attributeFilter: ["class"] });
    setInterval(() => { if (b.classList.contains("mini")) return; const era = b.classList.contains("fit-guard"); if (era) b.classList.remove("fit-guard"); const r = dock.getBoundingClientRect(); if (r.height && r.bottom > innerHeight + 2) b.classList.add("fit-guard"); }, 3000); })();   // ogni 3 s si riprova senza paracadute: se non serve più, resta spento (la chat torna alla sua dimensione normale)
  apriGrande(store.get("chatfull2") !== "0"); $("cv-full").onclick = () => apriGrande(!document.body.classList.contains("chat-full")); }
/* ---------------- domande rapide: scorrevoli, modificabili, con il tasto + ---------------- */
const DOMANDE0 = ["Com'è la situazione in casa?", "Stato del server", "Che tempo fa domani?", "Cerca nei miei documenti…", "Cosa ho in calendario oggi?",
  "Ho mail nuove?", "Quanto stanno usando le schede?", "Raccontami una battuta"];
let domande; try { domande = JSON.parse(store.get("domande") || "null"); } catch (_) {} if (!Array.isArray(domande)) domande = [...DOMANDE0];
function salvaDomande() { store.set("domande", JSON.stringify(domande)); }
function disegnaDomande() {
  const box = $("chips"); box.querySelectorAll(".chip").forEach(x => x.remove());
  domande.forEach((q, i) => { const b = document.createElement("button"); b.className = "chip"; b.textContent = q; b.dataset.i = i;
    b.onclick = () => { if (box.dataset.moved === "1") return; if (q.endsWith("…")) { $("input").value = q.replace(/…$/, " "); $("input").focus(); } else sendText(q); };
    let lp = 0; b.onpointerdown = () => { lp = setTimeout(() => { lp = 0; modificaDomanda(i); }, 650); }; b.onpointerup = b.onpointerleave = () => clearTimeout(lp);
    b.oncontextmenu = e => { e.preventDefault(); modificaDomanda(i); }; box.appendChild(b); });
}
function modificaDomanda(i) {   // tieni premuto (o tasto destro) su una domanda per modificarla; vuota = elimina
  const nuova = prompt("Domanda rapida (lascia vuoto per eliminarla):", domande[i]); if (nuova === null) return;
  if (nuova.trim()) domande[i] = nuova.trim(); else domande.splice(i, 1); salvaDomande(); disegnaDomande();
}
$("chip-add").onclick = () => { const q = prompt("Nuova domanda rapida (se finisce con … la completi tu prima di inviarla):"); if (q && q.trim()) { domande.push(q.trim()); salvaDomande(); disegnaDomande();
  $("chips").scrollTo({ left: $("chips").scrollWidth, behavior: "smooth" }); } };
(function scorrimento() {   // scorri trascinando (mouse) o con la rotella, da destra a sinistra e viceversa
  const box = $("chips"); let down = false, x0 = 0, s0 = 0;
  box.addEventListener("pointerdown", e => { if (e.pointerType === "mouse" && e.target.closest(".plus")) return; down = true; x0 = e.clientX; s0 = box.scrollLeft; box.dataset.moved = "0"; });
  addEventListener("pointermove", e => { if (!down || e.pointerType !== "mouse") return; const dx = e.clientX - x0; if (Math.abs(dx) > 5) { box.dataset.moved = "1"; box.classList.add("drag"); } if (box.dataset.moved === "1") box.scrollLeft = s0 - dx; });
  addEventListener("pointerup", () => { down = false; box.classList.remove("drag"); setTimeout(() => box.dataset.moved = "0", 30); });
  box.addEventListener("wheel", e => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { box.scrollLeft += e.deltaY; e.preventDefault(); } }, { passive: false });
})();
disegnaDomande();