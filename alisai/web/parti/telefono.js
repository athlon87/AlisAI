/* ---- vista da telefono: barra sottile, chat, cinque tasti in basso. Lo stile è in stile_mobile.css; sul computer e nella mini non fa nulla ---- */
(function telefono() {
  const b = document.body, mq = matchMedia("(max-width: 700px)"), main = document.querySelector("#app > main"), ic = d => `<svg viewBox="0 0 24 24">${d}</svg>`;
  const el = (id, tag, html) => { const x = document.createElement(tag); x.id = id; x.innerHTML = html; main.appendChild(x); return x; };
  const top = el("tel-top", "div", `<button type="button" id="tel-cv" aria-label="Conversazioni">${ic('<path d="M4 7h16M4 12h16M4 17h10"/>')}</button><div class="tt"><b></b><small></small></div>
    <button type="button" id="tel-voce" aria-label="Voce di Alisa">${ic('<path d="M4 9v6h4l5 4V5L8 9H4z"/><path class="si" d="M16.5 8.5a5 5 0 010 7M19 6a9 9 0 010 12"/><path class="no" d="M17 9.5l5 5M22 9.5l-5 5"/>')}</button>
    <button type="button" id="tel-nuova" aria-label="Nuova conversazione">${ic('<path d="M12 5v14M5 12h14"/>')}</button>`);
  const ciao = el("tel-ciao", "div", "<b></b><span>Scrivi o premi il microfono per parlare.</span>");
  const nav = el("tel-nav", "nav", [["alisa", "Alisa", '<path d="M20 12a8 8 0 01-11.6 7.1L4 20l1-4.2A8 8 0 1120 12z"/>'], ["p-home", "Casa", '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>'], ["desktop", "Desktop", '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>'],
    ["p-sys", "Sistemi", '<rect x="4" y="4" width="16" height="6" rx="1.5"/><rect x="4" y="14" width="16" height="6" rx="1.5"/><path d="M8 7h.01M8 17h.01"/>'], ["altro", "Altro", '<path d="M5 12h.01M12 12h.01M19 12h.01" stroke-width="3"/>']].map(([v, t, d]) => `<button type="button" data-v="${v}">${ic(d)}<span>${t}</span></button>`).join(""));
  const tit = top.querySelector("b"), sotto = top.querySelector("small"), menu = $("who-menu"), pannelli = () => [...document.querySelectorAll("#app > .panel")];
  const metti = (x, t) => { if (x.textContent !== t) x.textContent = t; };
  const STATI = { listening: "Ti ascolto…", thinking: "Sto pensando…", speaking: "Sto parlando…", offline: "Non collegata" };
  function segna() {
    const p = pannelli().find(x => x.classList.contains("open")), v = menu.classList.contains("open") ? "altro" : p ? p.id : "alisa";
    b.classList.toggle("tel-pan", !!p && b.classList.contains("tel")); nav.querySelectorAll("button").forEach(x => x.classList.toggle("on", x.dataset.v === v));
  }
  function testi() {
    const vuota = !$("log").querySelector(".msg"); b.classList.toggle("tel-vuota", vuota); b.classList.toggle("tel-chat", !vuota);
    const ia = document.querySelector("#claude-sw button.on"), est = ia && ia.dataset.m !== "off" ? " · IA esterna " + ia.textContent.trim().toLowerCase() : "";
    const t = ($("cv-tit").textContent || "").trim(); metti(tit, vuota || !t ? "Alisa" : t); metti(sotto, (STATI[b.dataset.state] || "Pronta") + est);
    const n = typeof utente !== "undefined" && utente ? utente : ""; metti(ciao.firstChild, n ? `Ciao ${n}` : "Ciao"); voce();
  }
  const voce = () => $("tel-voce").classList.toggle("zitta", !$("spk").classList.contains("on"));
  const girato = () => /Mobile/i.test(navigator.userAgent) && innerWidth <= 1000 && innerHeight <= 500;
  let alto = 0, largo = 0;
  function misura() {
    const si = (mq.matches || girato()) && !b.classList.contains("mini"), era = b.classList.contains("tel"); b.classList.toggle("tel", si); if (si !== era) applicaTema();   // la disposizione a chat segue lo schermo girato
    document.documentElement.classList.toggle("tel", si);
    if (innerWidth !== largo) { largo = innerWidth; alto = 0; } alto = Math.max(alto, innerHeight);   // tastiera aperta: la pagina si accorcia a parità di larghezza
    b.classList.toggle("tel-kb", si && (b.classList.contains("kb-open") || alto - innerHeight > 140)); segna();
  }
  const chiudi = () => { pannelli().forEach(x => x.classList.remove("open")); menu.classList.remove("open"); $("cv-pan") && $("cv-pan").classList.remove("open"); };
  nav.onclick = e => {
    const x = e.target.closest("button"); if (!x) return; e.stopPropagation(); const v = x.dataset.v, era = x.classList.contains("on"); chiudi();
    if (v === "desktop") Scrivania.apri(); else if (v === "altro") { if (!era) $("who").click(); } else if (v !== "alisa") { const p = $(v); p.classList.add("open"); p.scrollTop = 0; }
    segna();
  };
  $("tel-cv").onclick = () => $("cv-menu").click(); $("tel-nuova").onclick = () => $("cv-new").click(); $("tel-voce").onclick = () => { $("spk").click(); voce(); };
  // la scelta dell'IA esterna sta in alto sul computer: qui è la prima voce di «Altro»
  function ia() {
    if (!b.classList.contains("tel") || menu.querySelector(".tel-ia") || !menu.firstElementChild) return; const d = document.createElement("div"); d.className = "tel-ia"; d.innerHTML = "<span>IA esterna</span><div></div>";
    const NOMI = { off: "Spenta", chiedi: "Chiedi", auto: "Auto", free: "Gratis" };
    document.querySelectorAll("#claude-sw button[data-m]").forEach(o => { const x = document.createElement("button"); x.type = "button"; x.textContent = NOMI[o.dataset.m] || o.textContent; x.classList.toggle("on", o.classList.contains("on"));
      x.onclick = ev => { ev.stopPropagation(); o.click(); d.querySelectorAll("button").forEach((y, i) => y.classList.toggle("on", document.querySelectorAll("#claude-sw button[data-m]")[i].classList.contains("on"))); testi(); }; d.lastChild.appendChild(x); });
    menu.firstElementChild.after(d);
    menu.querySelectorAll("h6").forEach(h => { const g = h.nextElementSibling; if (g && ![...g.children].some(x => getComputedStyle(x).display !== "none")) h.style.display = "none"; });   // titoli rimasti senza voci
  }
  const guarda = (n, fa, o) => n && new MutationObserver(fa).observe(n, o), classe = { attributes: true, attributeFilter: ["class"] };
  guarda(menu, () => { ia(); segna(); }, { childList: true, ...classe }); pannelli().forEach(p => guarda(p, segna, classe)); guarda($("log"), testi, { childList: true }); guarda($("spk"), voce, classe);
  guarda($("cv-tit"), testi, { childList: true, characterData: true, subtree: true }); guarda($("claude-sw"), testi, { subtree: true, ...classe });
  guarda(b, () => { misura(); testi(); }, { attributes: true, attributeFilter: ["class", "data-state"] });   // i cambi ripetuti non modificano nulla, quindi non si richiama da solo
  addEventListener("resize", misura); mq.addEventListener("change", misura); misura(); testi();
})();
