/* ======================= avatar Live2D (manga, con velo olografico: si capisce che è un'IA) ======================= */
let talkUntil = 0;
const AVATARS = {
  bionda: "/cdn/cdn.jsdelivr.net/gh/guansss/pixi-live2d-display/test/assets/haru/haru_greeter_t03.model3.json",   // modello di esempio Live2D «Haru», scaricato dal sito originale
  rice: "/cdn/cdn.jsdelivr.net/gh/Live2D/CubismWebSamples/Samples/Resources/Rice/Rice.model3.json",
  natori: "/cdn/cdn.jsdelivr.net/gh/Live2D/CubismWebSamples/Samples/Resources/Natori/Natori.model3.json",
  ren: "/cdn/cdn.jsdelivr.net/gh/Live2D/CubismWebSamples/Samples/Resources/Natori/Natori.model3.json",
  haru: "/cdn/cdn.jsdelivr.net/gh/guansss/pixi-live2d-display/test/assets/haru/haru_greeter_t03.model3.json",
  hiyori: "/cdn/cdn.jsdelivr.net/gh/Live2D/CubismWebSamples/Samples/Resources/Hiyori/Hiyori.model3.json",
  mao: "/cdn/cdn.jsdelivr.net/gh/Live2D/CubismWebSamples/Samples/Resources/Mao/Mao.model3.json",
};
let l2dApp = null, l2dModel = null, l2dBaseW = 0, l2dBaseH = 0, mouth = 0, pensa = 0;
const _scripts = new Map();
function loadScript(src) {
  if (_scripts.has(src)) return _scripts.get(src);
  const p = new Promise((ok, ko) => {
    const s = document.createElement("script"); s.src = src;
    const t = setTimeout(() => { _scripts.delete(src); s.remove(); ko(new Error("timeout caricamento libreria")); }, 30000);
    s.onload = () => { clearTimeout(t); ok(); };
    s.onerror = () => { clearTimeout(t); _scripts.delete(src); s.remove(); ko(new Error("serve internet al primo caricamento")); };
    document.head.appendChild(s);
  });
  _scripts.set(src, p);
  return p;
}
async function avatar(nome) {
  try {
    if (!window.PIXI || !PIXI.live2d) {
      await loadScript("/cdn/cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js");
      await loadScript("/cdn/cdn.jsdelivr.net/npm/pixi.js@6.5.10/dist/browser/pixi.min.js");
      await loadScript("/cdn/cdn.jsdelivr.net/npm/pixi-live2d-display@0.4.0/dist/cubism4.min.js");
    }
    const cv = $("avatar");
    if (!l2dApp) {
      l2dApp = new PIXI.Application({ view: cv, width: Math.max(170, cv.clientWidth || 640), height: Math.max(170, cv.clientHeight || 640), backgroundAlpha: 0,
                                      antialias: true, resolution: Math.min(devicePixelRatio || 1, 1.5), autoDensity: true, preserveDrawingBuffer: true });   // preserveDrawingBuffer: serve a leggere la sagoma dell'avatar per l'aura
      addEventListener("pointermove", e => { if (l2dModel && document.body.classList.contains("l2d-on")) l2dModel.focus(e.clientX, e.clientY); }, { passive: true });
      l2dApp.ticker.add(() => {
        const talking = !audioEl.paused || Date.now() < talkUntil || document.body.dataset.state === "speaking";
        document.body.classList.toggle("talking", talking);
        const t = performance.now() / 1000;
        const target = talking ? Math.max(Math.min(1, level * 1.6), .3 + .5 * Math.abs(Math.sin(t * 12)) * Math.abs(Math.sin(t * 4.7))) : 0;
        mouth += (target - mouth) * .4;
      });
      addEventListener("resize", () => requestAnimationFrame(placeAvatar));
      if (window.ResizeObserver) new ResizeObserver(() => requestAnimationFrame(placeAvatar)).observe(cv);
      document.addEventListener("visibilitychange", () => { if (!l2dApp) return; if (document.hidden) l2dApp.stop(); else if (document.body.classList.contains("l2d-on") && !document.body.classList.contains("noAva")) l2dApp.start(); });
    }
    l2dApp.start();
    if (l2dModel) { l2dApp.stage.removeChild(l2dModel); l2dModel.destroy(); l2dModel = null; }
    const m = await PIXI.live2d.Live2DModel.from(AVATARS[nome] || AVATARS.haru, { autoInteract: false });
    m.scale.set(1); l2dBaseW = m.width || 1000; l2dBaseH = m.height || 2000;
    m.internalModel.on("beforeModelUpdate", () => {
      const core = m.internalModel.coreModel, t = performance.now() / 1000;
      const set = (id, v) => core.setParameterValueById(id, v);
      if (dorme) { const sw = Math.sin(t * .7);   // dorme: occhi chiusi, testa bassa che ciondola, bocca socchiusa, respiro lento
        set("ParamEyeLOpen", 0); set("ParamEyeROpen", 0); set("ParamAngleX", 3); set("ParamAngleY", -14 + sw * 2); set("ParamAngleZ", 7 + Math.sin(t * .35) * 4);
        set("ParamMouthOpenY", .06 + .08 * Math.max(0, sw)); set("ParamMouthForm", .1); set("ParamBreath", .5 + .5 * Math.sin(t * 1.1)); set("ParamBodyAngleZ", 2 + sw); return; }
      // posa "sto pensando": testa inclinata, sguardo in alto di lato, labbra a "mmm",
      // ogni tanto un occhiolino furbo (tehepero). Si attiva e si spegne con dolcezza.
      pensa += ((document.body.dataset.state === "thinking" ? 1 : 0) - pensa) * .06;
      if (pensa > .01) {
        const mix = (id, v) => set(id, core.getParameterValueById(id) * (1 - pensa) + v * pensa);
        mix("ParamAngleX", 14 + Math.sin(t * .9) * 4);
        mix("ParamAngleY", 12 + Math.sin(t * .7) * 3);
        mix("ParamAngleZ", -10 + Math.sin(t * 1.1) * 3);
        mix("ParamEyeBallX", .65); mix("ParamEyeBallY", .75);
        mix("ParamBrowLY", .4); mix("ParamBrowRY", -.2);
        const wink = (t % 4.5) > 3.7;   // occhiolino ogni ~4 secondi
        mix("ParamEyeROpen", wink ? 0 : .8);
        mix("ParamMouthForm", wink ? 1 : -.6);
      }
      // occhi sempre in coppia: i movimenti del modello a volte chiudono un occhio per volta; qui si fa chiudere il più chiuso dei due a entrambi (tranne l'occhiolino del pensiero)
      if (pensa < .3) { const l = core.getParameterValueById("ParamEyeLOpen"), r = core.getParameterValueById("ParamEyeROpen"), v = Math.min(l, r); set("ParamEyeLOpen", v); set("ParamEyeROpen", v);
        const sl = core.getParameterValueById("ParamEyeLSmile"), sr = core.getParameterValueById("ParamEyeRSmile"); if (sl != null && sr != null) { const w = Math.max(sl, sr); set("ParamEyeLSmile", w); set("ParamEyeRSmile", w); } }
      // labbra sincronizzate con la voce
      if (mouth > .01 || pensa < .5) {
        set("ParamMouthOpenY", mouth);
        set("ParamMouthForm", .3 + mouth * .3);
      }
    });
    l2dModel = m; l2dApp.stage.addChild(m);
  } catch (err) { console.warn("avatar non disponibile", err); throw err; }
}
function placeAvatar() {
  if (!l2dModel || !l2dApp || !document.body.classList.contains("l2d-on")) return;
  document.body.classList.add("has-avatar");
  const cv = $("avatar"), W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return;
  if (Math.abs(l2dApp.screen.width - W) > 1 || Math.abs(l2dApp.screen.height - H) > 1) l2dApp.renderer.resize(W, H);
  const mw = l2dBaseW || (l2dModel.scale.set(1), l2dModel.width || 1), mh = l2dBaseH || l2dModel.height || 1, intero = mh / mw > 1.45;
  const b = document.body.classList;
  if (b.contains("mini")) {
    const sm = intero ? Math.min((H * 1.65) / mh, (W * 1.2) / mw) : Math.min((H * 1.05) / mh, (W * 1.08) / mw);
    l2dModel.scale.set(sm); l2dModel.x = (W - mw * sm) / 2; l2dModel.y = intero ? H * .01 : (H - mh * sm) * .35; return;
  }
  if (b.contains("layout-dash") || b.contains("layout-chat") || b.contains("layout-sinapsi")) {
    const sc = intero ? Math.min((H * 2.35) / mh, (W * 1.55) / mw) : Math.min((H * 1.32) / mh, (W * 1.32) / mw);
    l2dModel.scale.set(sc); l2dModel.x = (W - mw * sc) / 2; l2dModel.y = intero ? -mh * sc * .035 : H * .03; return;
  }
  const zoom = (typeof T !== "undefined" ? (T.avaS || 100) : 100) / 100;
  const s = (intero ? Math.min((H * 1.72) / mh, (W * 1.38) / mw) : Math.min((H * .98) / mh, (W * 1.12) / mw)) * zoom;
  l2dModel.scale.set(s);
  l2dModel.x = (W - mw * s) / 2 + (typeof T !== "undefined" ? (T.avaX || 0) : 0);
  l2dModel.y = H * (intero ? .04 : .07) + (typeof T !== "undefined" ? (T.avaY || 0) : 0);
}
/* avatar "Alisa": fotogrammi generati dal ritratto con LivePortrait (bocca a 5 gradi + "o", occhi aperti/chiusi, pensiero, soffio).
   La bocca segue il volume vero della voce; gli occhi sbattono da soli; ogni tanto soffia via una ciocca. */
const FRAMES = ["m0", "m1", "m2", "m3", "m4", "mo"].flatMap(m => ["a", "c"].map(e => m + e)).concat(["pensa", "soffio", "ascolta", "notifica", "felice", "occhiolino"]);
let clipOn = false, faceRaf = 0, F = { reactName: "", reactUntil: 0, wasTalking: false, eyesClosedUntil: 0, nextBlink: 0, mouth: 0, oUntil: 0, nextPuff: 0, puffUntil: 0, hold: 0, cur: "" };
// il ciondolo sta sul collarino di Alisa: è dentro l'avatar, quindi respira e si muove con lei. Le misure sono percentuali del disegno quadrato, uguali a qualsiasi finestra.
const CIONDOLO = { x: 325 / 640, y: 412 / 640, d: 82 / 640 };
let ciondoloCache = { fatto: false }, vavaObs = null;
function posCiondolo() {
  const w = $("reactor-wrap"), b = document.body.classList;
  if (!w || document.body.dataset.avatar !== "alisa" || b.contains("mini") || b.contains("noAva") || b.contains("noReactor") || b.contains("layout-dash") || b.contains("layout-chat") || b.contains("layout-sinapsi") || b.contains("stile-basico") || b.contains("stile-medio")) return;
  const box = $("vavatar"); if (!box) return;
  let ca = $("cio-box"); if (!ca) { ca = document.createElement("div"); ca.id = "cio-box"; ca.innerHTML = '<div id="sogno-fx"><i>✦</i><i>✧</i><i>✦</i><i>✧</i></div>'; }
  if (ca.parentElement !== box) box.appendChild(ca);
  if (w.parentElement !== ca) { w.__casa = w.__casa || w.parentElement; ca.appendChild(w); ciondoloCache.fatto = false; }
  if (ciondoloCache.fatto) return;
  const set = (k, v) => w.style.setProperty(k, v, "important"), pc = n => Math.round(n * 10000) / 100 + "%";
  set("position", "absolute"); set("left", pc(CIONDOLO.x)); set("top", pc(CIONDOLO.y)); set("bottom", "auto"); set("width", pc(CIONDOLO.d)); set("height", pc(CIONDOLO.d)); set("transform", "translate(-50%, -50%)"); set("z-index", "1");
  ciondoloCache.fatto = true;
}
addEventListener("resize", () => requestAnimationFrame(posCiondolo));
function videoAvatar(on, base = "avatar/volto/", mappa = null) {
  clipOn = on;
  let box = $("vavatar");
  if (on && (!box || box.dataset.base !== base)) {   // (ri)costruisce i fotogrammi: Alisa o un pacchetto dell'utente
    if (vavaObs) { vavaObs.disconnect(); vavaObs = null; }
    if (box) { const rw = $("reactor-wrap"); if (rw && rw.__casa) rw.__casa.appendChild(rw); box.remove(); }   // il ciondolo non va perso con l'avatar
    box = document.createElement("div"); box.id = "vavatar"; box.dataset.base = base;
    const nomi = mappa ? Object.keys(mappa) : FRAMES;
    box.innerHTML = nomi.map(n => `<img data-c="${n}" src="${base}${mappa ? mappa[n] : n + ".jpg"}" alt="">`).join("") +
      (mappa ? "" : `<img data-c="ultra" src="avatar/volto/ultra.jpg" alt="" onerror="this.remove()">`);
    box.querySelectorAll("img").forEach(i => { i.onerror = () => i.remove(); if (i.dataset.c === "m0a") i.onload = () => requestAnimationFrame(posCiondolo); });   // fotogramma mancante: si usa m0a
    $("avatar").after(box); F.cur = "";
    if (window.ResizeObserver) { vavaObs = new ResizeObserver(() => requestAnimationFrame(posCiondolo)); vavaObs.observe(box); }
  }
  if (box) box.style.display = on ? "" : "none";
  $("avatar").style.display = "none";
  document.body.classList.toggle("has-avatar", true);
  if (on && !faceRaf) faceRaf = requestAnimationFrame(faceLoop);
  if (!on) { cancelAnimationFrame(faceRaf); faceRaf = 0; }
  if (on) { ciondoloCache.w = -1; requestAnimationFrame(posCiondolo); }
}function react(nome, ms) { F.reactName = nome; F.reactUntil = performance.now() + ms; }   // espressione legata a un evento
function voiceLevel() {   // 0..1: volume della voce che sta uscendo dall'app
  if (ttsAnalyser && !audioEl.paused) {
    ttsAnalyser.getByteTimeDomainData(ttsBuf); let s = 0; for (const v of ttsBuf) { const d = (v - 128) / 128; s += d * d; }
    return Math.min(1, Math.sqrt(s / ttsBuf.length) * 4.2);
  }
  return -1;   // nessun dato reale: si userà un ritmo "sillabico" naturale
}
function faceLoop(now) {
  faceRaf = requestAnimationFrame(faceLoop);
  if (!clipOn || document.hidden) return;
  const T = now / 1000, st = document.body.dataset.state;
  const parlando = !audioEl.paused || Date.now() < talkUntil || st === "speaking";
  if (parlando) F.hold = now + 450;                    // niente blocchi a metà frase: tiene la bocca "in gioco" ancora un attimo
  const talking = now < F.hold;
  if (F.wasTalking && !talking) { react("felice", 1400); F.nextBlink = now + 160; }   // ha finito di rispondere: sorriso
  F.wasTalking = talking;
  document.body.classList.toggle("talking", talking);
  if (document.body.classList.contains("noAva")) return;
  // occhi: sbattono ogni 2,5-6 s (a volte due volte di fila)
  if (now > F.nextBlink) { F.eyesClosedUntil = now + 85 + Math.random() * 75; F.nextBlink = now + (Math.random() < .16 ? 260 : 1700 + Math.pow(Math.random(), 1.6) * 5400); }
  const closed = now < F.eyesClosedUntil && st !== "thinking";
  // bocca: livello 0-4 dal volume (o ritmo sillabico), smorzato
  let lv = 0, o = false;
  if (talking) {
    let v = voiceLevel(); if (v < 0) v = Math.max(0, Math.sin(T * 11) * Math.sin(T * 3.3 + 1) * .5 + .45 + Math.sin(T * 7.1) * .15) * (Math.sin(T * .9) + Math.sin(T * 1.7) > -1.3 ? 1 : .08);   // con le pause tra le frasi
    F.mouth += (v - F.mouth) * (v > F.mouth ? .7 : .24);   // si apre svelta e si chiude morbida, come le labbra vere
    const vol = F.mouth < .09 ? 0 : F.mouth < .22 ? 1 : F.mouth < .42 ? 2 : F.mouth < .62 ? 3 : 4;
    if (vol !== F.lipLv && now - (F.lipT || 0) > 65) { F.lipLv = vol; F.lipT = now; }   // niente sfarfallio: ogni posizione resta almeno un attimo
    lv = F.lipLv || 0;
    if (now > F.oUntil + 600 && lv >= 1 && lv <= 2 && Math.random() < .02) F.oUntil = now + 110 + Math.random() * 90;
    o = now < F.oUntil;
  } else F.mouth = 0;
  let want;
  if (!talking && now < F.reactUntil) want = F.reactName;
  else if (!talking && st === "listening") want = "ascolta";
  else if (st === "thinking" && !talking) want = "pensa";
  else if (!talking && now < F.puffUntil) want = "soffio";
  else want = (o ? "mo" : "m" + lv) + (closed ? "c" : "a");
  // ogni tanto, da ferma, soffia via una ciocca di capelli guardando in alto
  if (!talking && st !== "thinking") {
    if (!F.nextPuff) F.nextPuff = now + 12000 + Math.random() * 15000;
    if (now > F.nextPuff) { F.puffUntil = now + 1300; F.nextPuff = now + 18000 + Math.random() * 22000; }
  } else F.nextPuff = 0;
  const cl = document.body.classList, attenta = now - (F.tocco || 0) < 30000;
  const sogna = cl.contains("sogna") && !cl.contains("mini") && !talking && !attenta && st !== "thinking" && st !== "listening";   // se la stai usando resta sveglia anche mentre lavora
  if (!talking && !dorme && !sogna && st !== "thinking" && st !== "listening" && now > (F.nextIdle || 0)) {   // ogni tanto un'espressione, come chi è assorto
    if (F.nextIdle) react("felice", 1300 + Math.random() * 600);
    F.nextIdle = now + 25000 + Math.random() * 40000;
  }
  const box = $("vavatar"); if (!box) return;
  if (document.body.classList.contains("ultra") && !talking && box.querySelector('[data-c="ultra"]')) want = "ultra";
  if (dorme) want = "m" + (Math.sin(T * 1.4) > .8 ? 2 : Math.sin(T * 1.4) > -.2 ? 1 : 0) + "c";   // respira a bocca socchiusa, occhi chiusi
  if (sogna && !dorme) want = "m" + (Math.sin(T * .9) > .78 ? 1 : 0) + "c";   // sogna: occhi chiusi e sorriso, respiro lento
  if (!dorme && now < (F.yawnUntil || 0)) want = "m4c";   // sbadiglio al risveglio
  box.classList.toggle("stira", !dorme && now < (F.yawnUntil || 0));
  if (dorme && now - (F.slpT || 0) > 65) {   // zzz, bavetta e bolla seguono il volto durante il sonno (~15 Hz, senza forzare layout continuo)
    F.slpT = now;
    const im = box.querySelector("img.on") || box.querySelector("img"); if (im) { const r = im.getBoundingClientRect();
      const put = (id, fx, fy) => { const el = $(id); el.style.left = (r.left + r.width * fx) + "px"; el.style.top = (r.top + r.height * fy) + "px"; };
      put("zzz", .66, .22); put("moon", .06, .1); put("drool", .535, .585); put("bolla", .515, .5); posCiondolo(); }
  }
  box.classList.toggle("puff", want === "soffio"); box.classList.toggle("pensa", want === "pensa");
  if (want !== F.cur) {
    if (!box.querySelector(`[data-c="${want}"]`)) want = box.querySelector('[data-c="m0a"]') ? "m0a" : (box.querySelector("[data-c]") || { dataset: { c: "" } }).dataset.c;
    if (want !== F.cur) { F.cur = want; box.querySelectorAll("[data-c]").forEach(v => v.classList.toggle("on", v.dataset.c === want)); requestAnimationFrame(posCiondolo); }
  }
}
/* ======================= avatar: scelta, avatar personali, orbe, dimensione ======================= */
const AVA_BUILTIN = [
  { id: "alisa", nome: "Alisa (anime)", tipo: "animata", txt: "Labbra a tempo con la voce, occhi che sbattono, espressioni. Funziona senza internet." },
  { id: "orbe", nome: "Orbe HUD", tipo: "leggera", txt: "Un nucleo luminoso luminoso che pulsa con la voce. Leggerissimo: perfetto per PC modesti." },
  { id: "anello", nome: "Anello HUD", tipo: "leggera", txt: "Un anello da cruscotto con tacche, testo e arco arancione che reagisce alla voce." },
  { id: "cubo", nome: "Cubo", tipo: "3D", txt: "Un cubo wireframe che ruota e pulsa con la voce. Leggero, senza internet." },
  { id: "sinapsi", nome: "Sinapsi", tipo: "neurale", txt: "Una rete neurale luminosa: gli impulsi corrono mentre pensa e pulsano a tempo con la voce." },
  { id: "bionda", nome: "Haru", tipo: "Live2D", txt: "Avatar Live2D interattivo che segue lo sguardo (scarica il modello la prima volta, poi resta in cache)." },
  { id: "haru", nome: "Haru", tipo: "Live2D", txt: "Modello Live2D interattivo. Richiede internet al primo avvio, poi resta salvato." },
  { id: "hiyori", nome: "Hiyori", tipo: "Live2D", txt: "Modello Live2D interattivo. Richiede internet al primo avvio, poi resta salvato." },
  { id: "rice", nome: "Rice", tipo: "Live2D", txt: "Modello Live2D a mezzo busto. Richiede internet al primo avvio, poi resta salvato." },
  { id: "mao", nome: "Mao", tipo: "Live2D", txt: "Modello Live2D interattivo. Richiede internet al primo avvio, poi resta salvato." },
  { id: "natori", nome: "Natori", tipo: "Live2D", txt: "Modello Live2D maschile in abito elegante. Richiede internet al primo avvio, poi resta salvato." },
];
let avaCustom = [], avaTick = 0;
document.body.dataset.avatar = (store.get("avatar") === "alisai" ? "alisa" : store.get("avatar")) || "alisa";
const authQ = () => "token=" + encodeURIComponent(store.get("token") || "");
function parla() { document.body.classList.toggle("talking", !audioEl.paused || Date.now() < talkUntil || document.body.dataset.state === "speaking"); }
const colAva = () => document.body.classList.contains("ultra") && !document.body.classList.contains("sleep") ? "150,205,255" : (getComputedStyle(document.body).getPropertyValue("--c-rgb").trim() || "79,216,255");   // Ultra Istinto: gli avatar non fisici si caricano di energia bianco-azzurra
const velAva = () => (document.body.classList.contains("sleep") ? .14 : document.body.classList.contains("ultra") ? 1.7 : 1);
function nascondiAvatar() {
  for (const id of ["vavatar", "cavatar", "orbcanvas", "sinapsicanvas", "geomcanvas", "avatar"]) { const e = $(id); if (e) e.style.display = "none"; }
  document.body.classList.remove("l2d-on");
  if (l2dApp) l2dApp.stop();
  clipOn = false; cancelAnimationFrame(faceRaf); faceRaf = 0; cancelAnimationFrame(avaTick); avaTick = 0;
}
function mostraSinapsi() {
  let c = $("sinapsicanvas"); if (!c) { c = document.createElement("canvas"); c.id = "sinapsicanvas"; $("avatar").after(c); }
  c.style.display = ""; document.body.classList.add("has-avatar");
  const g = c.getContext("2d"); let t = 0, sm = 0, skip = 0;
  // Aree anatomiche del cervello umano di Alisa: posizione [x, y], colore RGB, forma e funzione
  const LOBI = [
    { id: "carattere", nome: "PREFRONTALE · Carattere", x: .58, y: -.12, rgb: "255,77,148", hex: "#ff4d94", sh: "star4" },
    { id: "conv", nome: "BROCA · Dialogo", x: .42, y: .22, rgb: "45,212,191", hex: "#2dd4bf", sh: "bubble" },
    { id: "strumento", nome: "MOTORIA · Strumenti", x: .15, y: -.52, rgb: "236,72,153", hex: "#ec4899", sh: "gear" },
    { id: "nota", nome: "PARIETALE · Note", x: -.18, y: -.48, rgb: "253,224,71", hex: "#fde047", sh: "diamond" },
    { id: "ricordo", nome: "IPPOCAMPO · Ricordi", x: .12, y: -.04, rgb: "56,189,248", hex: "#38bdf8", sh: "hex" },
    { id: "persona", nome: "LIMBICO · Persone", x: .26, y: .08, rgb: "255,143,177", hex: "#ff8fb1", sh: "ring" },
    { id: "documento", nome: "WERNICKE · Documenti", x: -.38, y: -.16, rgb: "59,130,246", hex: "#3b82f6", sh: "page" },
    { id: "audio", nome: "TEMPORALE · Audio", x: .04, y: .36, rgb: "192,132,252", hex: "#c084fc", sh: "wave" },
    { id: "video", nome: "TEMP-OCCIP · Video", x: -.44, y: .16, rgb: "251,146,60", hex: "#fb923c", sh: "play" },
    { id: "foto", nome: "OCCIPITALE · Foto", x: -.66, y: -.04, rgb: "163,230,53", hex: "#a3e635", sh: "frame" },
    { id: "comando", nome: "CERVELLETTO · Routine", x: -.46, y: .46, rgb: "139,92,246", hex: "#8b5cf6", sh: "gear" }
  ];
  const nodi = [{ x: 0, y: 0, ph: 0, v: .5, rgb: "255,222,140", hex: "#ffde8c", sh: "core", core: 1 }];
  let seed = 19; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  LOBI.forEach((lb, li) => {
    nodi.push({ x: lb.x, y: lb.y, ph: li * .8, v: .2, rgb: lb.rgb, hex: lb.hex, sh: lb.sh, hub: 1, nome: lb.nome });
    for (let k = 0; k < 7; k++) {
      const a = k / 7 * 6.2832 + rnd() * .7, r = .07 + rnd() * .16;
      const x = Math.max(-.84, Math.min(.84, lb.x + Math.cos(a) * r * 1.15)), y = Math.max(-.68, Math.min(.68, lb.y + Math.sin(a) * r * .9));
      nodi.push({ x, y, ph: rnd() * 6.28, v: 0, rgb: lb.rgb, hex: lb.hex, sh: lb.sh });
    }
  });
  const archi = []; nodi.forEach((n, i) => {
    if (n.hub) archi.push({ a: 0, b: i });
    nodi.map((m, j) => ({ j, d: Math.hypot(n.x - m.x, n.y - m.y) * (n.rgb === m.rgb ? .65 : 1.15) })).filter(o => o.j !== i && o.j !== 0).sort((a, b) => a.d - b.d).slice(0, 3)
      .forEach(o => { if (!archi.some(a => (a.a === i && a.b === o.j) || (a.a === o.j && a.b === i))) archi.push({ a: i, b: o.j }); });
  });
  const disegnaSh = (sh, x, y, r, dpr, col) => {
    g.beginPath();
    if (sh === "star4") { for (let k = 0; k < 8; k++) { const a = k * .7854, rr = k & 1 ? r * .42 : r * 1.35; k ? g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr) : g.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } g.closePath(); g.fill(); }
    else if (sh === "hex") { for (let k = 0; k < 6; k++) { const a = k * 1.0472; k ? g.lineTo(x + Math.cos(a) * r * 1.15, y + Math.sin(a) * r * 1.15) : g.moveTo(x + Math.cos(a) * r * 1.15, y + Math.sin(a) * r * 1.15); } g.closePath(); g.fill(); }
    else if (sh === "frame") { g.rect(x - r, y - r * .82, r * 2, r * 1.64); g.lineWidth = Math.max(1.2, dpr); g.strokeStyle = col; g.stroke(); g.beginPath(); g.arc(x, y, r * .4, 0, 7); g.fill(); }
    else if (sh === "play") { g.moveTo(x - r * .75, y - r * .95); g.lineTo(x + r * 1.15, y); g.lineTo(x - r * .75, y + r * .95); g.closePath(); g.fill(); }
    else if (sh === "wave") { g.arc(x, y, r * .52, 0, 7); g.fill(); g.beginPath(); g.arc(x, y, r * 1.25, -.9, .9); g.moveTo(x - Math.cos(.9) * r * 1.25, y + Math.sin(.9) * r * 1.25); g.arc(x, y, r * 1.25, 2.24, 4.04); g.lineWidth = Math.max(1.1, dpr * .9); g.strokeStyle = col; g.stroke(); }
    else if (sh === "page") { g.rect(x - r * .78, y - r * 1.05, r * 1.56, r * 2.1); g.fill(); }
    else if (sh === "diamond") { g.moveTo(x, y - r * 1.25); g.lineTo(x + r * 1.05, y); g.lineTo(x, y + r * 1.25); g.lineTo(x - r * 1.05, y); g.closePath(); g.fill(); }
    else if (sh === "ring") { g.arc(x, y, r * .55, 0, 7); g.fill(); g.beginPath(); g.arc(x, y, r * 1.2, 0, 7); g.lineWidth = Math.max(1, dpr * .85); g.strokeStyle = col; g.stroke(); }
    else if (sh === "gear") { for (let k = 0; k < 12; k++) { const a = k * .5236, rr = k & 1 ? r * .65 : r * 1.2; k ? g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr) : g.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } g.closePath(); g.fill(); }
    else { g.arc(x, y, r, 0, 7); g.fill(); }
  };
  const impulsi = [];
  (function f() {
    avaTick = requestAnimationFrame(f); parla();
    if (document.hidden || document.body.classList.contains("noAva")) return;
    const dpr = Math.min(devicePixelRatio || 1, 1.5), W = Math.round(c.clientWidth * dpr), H = Math.round(c.clientHeight * dpr); if (!W || !H) return; if (c.width !== W) c.width = W; if (c.height !== H) c.height = H;
    const st = document.body.dataset.state, col = colAva(), C = a => `rgba(${col},${a})`;
    level *= .9; if (ttsAnalyser && !audioEl.paused) { ttsAnalyser.getByteTimeDomainData(ttsBuf); let m = 0; for (const v of ttsBuf) m = Math.max(m, Math.abs(v - 128)); level = Math.max(level, m / 64); }
    sm += (Math.min(1, level) - sm) * .25; t += .016 * velAva();
    const lay = /layout-(dash|chat|sinapsi)/.test(document.body.className) || document.body.classList.contains("mini");
    const S = Math.min(W, H) * .46 * (lay ? 1 : (T.avaS || 100) / 100), cx = W / 2 + (lay ? 0 : (T.avaX || 0) * dpr), cy = H / 2 + (lay ? 0 : (T.avaY || 0) * dpr);
    const rate = st === "thinking" ? .55 : st === "listening" ? .25 : (document.body.classList.contains("talking") ? .12 + sm * .55 : .05);
    if (Math.random() < rate && impulsi.length < 36) impulsi.push({ k: Math.floor(Math.random() * archi.length), p: 0, dir: Math.random() < .5 ? 1 : -1 });
    g.clearRect(0, 0, W, H); g.globalCompositeOperation = "lighter";
    const hl = g.createRadialGradient(cx, cy, S * .08, cx, cy, S * 1.35); hl.addColorStop(0, C(.15 + sm * .18)); hl.addColorStop(1, C(0)); g.fillStyle = hl; g.fillRect(0, 0, W, H);
    // Sagoma anatomica dei lobi cerebrali
    for (const lb of LOBI) {
      const lx = cx + lb.x * S * 1.35, ly = cy + lb.y * S * 1.25, lr = S * .38;
      const lg = g.createRadialGradient(lx, ly, 0, lx, ly, lr); lg.addColorStop(0, `rgba(${lb.rgb},${.14 + sm * .08})`); lg.addColorStop(1, `rgba(${lb.rgb},0)`);
      g.fillStyle = lg; g.beginPath(); g.arc(lx, ly, lr, 0, 7); g.fill();
    }
    g.lineWidth = Math.max(1, dpr * .8);
    for (const a of archi) { const n = nodi[a.a], m = nodi[a.b]; g.strokeStyle = `rgba(${m.rgb},${.16 + .06 * Math.sin(t + n.ph)})`; g.beginPath(); g.moveTo(cx + n.x * S * 1.35, cy + n.y * S * 1.25); g.lineTo(cx + m.x * S * 1.35, cy + m.y * S * 1.25); g.stroke(); }
    for (let i = impulsi.length - 1; i >= 0; i--) { const p = impulsi[i], a = archi[p.k], n = nodi[a.a], m = nodi[a.b]; p.p += .035 + sm * .03;
      if (p.p >= 1) { const dst = nodi[p.dir > 0 ? a.b : a.a]; dst.v = 1; const idx = nodi.indexOf(dst);
        const vic = archi.map((q, k) => ({ q, k })).filter(o => (o.q.a === idx || o.q.b === idx) && o.k !== p.k); if (vic.length && Math.random() < .72) { const o = vic[Math.floor(Math.random() * vic.length)]; impulsi.push({ k: o.k, p: 0, dir: o.q.a === idx ? 1 : -1 }); }
        impulsi.splice(i, 1); continue; }
      const u = p.dir > 0 ? p.p : 1 - p.p, x = cx + (n.x + (m.x - n.x) * u) * S * 1.35, y = cy + (n.y + (m.y - n.y) * u) * S * 1.25, dest = p.dir > 0 ? m : n;
      g.fillStyle = "rgba(255,255,255,.95)"; g.beginPath(); g.arc(x, y, 2.2 * dpr, 0, 7); g.fill(); g.fillStyle = `rgba(${dest.rgb},.65)`; g.beginPath(); g.arc(x, y, 6.5 * dpr, 0, 7); g.fill(); }
    for (const n of nodi) {
      n.v *= .94; const nx = cx + n.x * S * 1.35, ny = cy + n.y * S * 1.25;
      const r = (n.core ? 5.5 : n.hub ? 3.4 : 2.2) * dpr + (n.v * 2.8 + sm * 1.5 + Math.sin(t * 1.6 + n.ph) * .45) * dpr;
      g.fillStyle = `rgba(${n.rgb},${.15 + n.v * .32})`; g.beginPath(); g.arc(nx, ny, r * 2.9, 0, 7); g.fill();
      const colN = `rgba(${n.rgb},${.78 + n.v * .22})`; g.fillStyle = n.core ? "#fff" : colN;
      disegnaSh(n.sh, nx, ny, r, dpr, colN);
      if (n.hub && S > 110 * dpr) { g.font = `600 ${Math.round(8.5 * dpr)}px sans-serif`; g.textAlign = "center"; g.fillStyle = `rgba(${n.rgb},.78)`; g.fillText(n.nome.split(" · ")[1] || n.nome, nx, ny - r * 2.1); }
    }
    g.globalCompositeOperation = "source-over";
  })();
}
function mostraGeom(tipo) {
  let c = $("geomcanvas"); if (!c) { c = document.createElement("canvas"); c.id = "geomcanvas"; $("avatar").after(c); }
  c.style.display = ""; document.body.classList.add("has-avatar");
  const g = c.getContext("2d"); let t = 0, sm = 0;
  const V = [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]], E = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
  (function f() {
    avaTick = requestAnimationFrame(f); parla();
    if (document.hidden || document.body.classList.contains("noAva")) return;
    const d = Math.min(devicePixelRatio || 1, 1.5), W = Math.round(c.clientWidth * d), H = Math.round(c.clientHeight * d); if (!W || !H) return; if (c.width !== W) c.width = W; if (c.height !== H) c.height = H;
    const st = document.body.dataset.state, col = colAva(), C = a => `rgba(${col},${a})`;
    level *= .9; if (ttsAnalyser && !audioEl.paused) { ttsAnalyser.getByteTimeDomainData(ttsBuf); let m = 0; for (const v of ttsBuf) m = Math.max(m, Math.abs(v - 128)); level = Math.max(level, m / 64); }
    sm += (Math.min(1, level) - sm) * .25; t += .016 * velAva() * (st === "thinking" ? 3 : st === "listening" ? 1.6 : 1);
    const lay = /layout-(dash|chat|sinapsi)/.test(document.body.className) || document.body.classList.contains("mini");
    const cx = W / 2 + (lay ? 0 : (T.avaX || 0) * d), cy = H * (lay ? .5 : .45) + (lay ? 0 : (T.avaY || 0) * d), R = Math.min(W, H) * (lay ? .36 : .3 * ((T.avaS || 100) / 100)) * (1 + sm * .08);
    g.clearRect(0, 0, W, H); g.globalCompositeOperation = "lighter";
    const halo = g.createRadialGradient(cx, cy, R * .2, cx, cy, R * 1.9); halo.addColorStop(0, C(.2 + sm * .25)); halo.addColorStop(1, C(0)); g.fillStyle = halo; g.fillRect(0, 0, W, H);
    if (tipo === "cubo") {
      const a = t * .6, b = t * .4, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), s = R * .55;
      const P = V.map(([x, y, z]) => { const x1 = x * ca + z * sa, z1 = -x * sa + z * ca, y1 = y * cb - z1 * sb, z2 = y * sb + z1 * cb, k = 4 / (4 + z2); return [cx + x1 * s * k, cy + y1 * s * k, z2]; });
      g.lineWidth = 2 * d; for (const [i, j] of E) { g.strokeStyle = C(.55 + .3 * sm); g.beginPath(); g.moveTo(P[i][0], P[i][1]); g.lineTo(P[j][0], P[j][1]); g.stroke(); }
      for (const q of P) { g.fillStyle = "rgba(255,255,255,.9)"; g.beginPath(); g.arc(q[0], q[1], 3 * d, 0, 7); g.fill(); }
      const k2 = R * .22 * (1 + sm); g.strokeStyle = C(.8); g.lineWidth = 1.5 * d; g.strokeRect(cx - k2, cy - k2, k2 * 2, k2 * 2);
    } else {
      g.lineWidth = 2 * d; g.strokeStyle = C(.5); g.beginPath(); g.arc(cx, cy, R, 0, 7); g.stroke();
      for (let i = 0; i < 72; i++) { const an = i / 72 * 6.2832 + t * .1, l = i % 6 ? .05 : .1; g.strokeStyle = C(i % 6 ? .35 : .7); g.lineWidth = d; g.beginPath(); g.moveTo(cx + Math.cos(an) * R * 1.04, cy + Math.sin(an) * R * 1.04); g.lineTo(cx + Math.cos(an) * R * (1.04 + l), cy + Math.sin(an) * R * (1.04 + l)); g.stroke(); }
      g.strokeStyle = "rgba(255,160,40,.9)"; g.lineWidth = 5 * d; g.beginPath(); g.arc(cx, cy, R * .86, t * 1.2, t * 1.2 + 1.4 + sm * 2); g.stroke();
      g.strokeStyle = C(.6); g.lineWidth = 2 * d; g.beginPath(); g.arc(cx, cy, R * .7, -t * .8, -t * .8 + 3.6); g.stroke();
      if (ttsAnalyser && !audioEl.paused) { g.strokeStyle = C(.9); g.beginPath(); for (let i = 0; i <= 120; i++) { const an = i / 120 * 6.2832, v = (ttsBuf[(i * 2) % ttsBuf.length] - 128) / 128, r = R * .45 + v * R * .2; const x = cx + Math.cos(an) * r, y = cy + Math.sin(an) * r; i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
      g.fillStyle = C(.9); g.font = `${R * .22}px monospace`; g.textAlign = "center"; g.fillText(st === "thinking" ? "THINKING" : st === "listening" ? "LISTENING" : st === "speaking" ? "SPEAKING" : "ALISA", cx, cy + R * .08);
    }
    g.globalCompositeOperation = "source-over";
  })();
}
function mostraOrbe() {  let c = $("orbcanvas"); if (!c) { c = document.createElement("canvas"); c.id = "orbcanvas"; $("avatar").after(c); }
  c.style.display = ""; document.body.classList.add("has-avatar");
  const g = c.getContext("2d"); let t = 0, sm = 0;
  (function f() {
    avaTick = requestAnimationFrame(f); parla();
    if (document.hidden || document.body.classList.contains("noAva")) return;
    const dpr = Math.min(devicePixelRatio || 1, 1.5), W = Math.round(c.clientWidth * dpr), H = Math.round(c.clientHeight * dpr); if (!W || !H) return; if (c.width !== W) c.width = W; if (c.height !== H) c.height = H;
    const st = document.body.dataset.state, col = colAva(), C = a => `rgba(${col},${a})`;
    level *= .9; if (ttsAnalyser && !audioEl.paused) { ttsAnalyser.getByteTimeDomainData(ttsBuf); let m = 0; for (const v of ttsBuf) m = Math.max(m, Math.abs(v - 128)); level = Math.max(level, m / 64); }
    sm += (Math.min(1, level) - sm) * .25; t += .016 * velAva() * (st === "thinking" ? 3 : st === "listening" ? 1.6 : 1);
    const lay = /layout-(dash|chat|sinapsi)/.test(document.body.className) || document.body.classList.contains("mini");
    const cx = W / 2 + (lay ? 0 : (T.avaX || 0) * dpr), cy = H * (lay ? .5 : .42) + (lay ? 0 : (T.avaY || 0) * dpr), R = Math.min(W, H) * (lay ? .3 : .24 * ((T.avaS || 100) / 100)) * (1 + sm * .1);
    g.clearRect(0, 0, W, H); g.globalCompositeOperation = "lighter";
    const halo = g.createRadialGradient(cx, cy, R * .3, cx, cy, R * 2.3); halo.addColorStop(0, C(.38 + sm * .3)); halo.addColorStop(1, C(0)); g.fillStyle = halo; g.beginPath(); g.arc(cx, cy, R * 2.3, 0, 7); g.fill();
    for (let k = 0; k < 4; k++) { g.strokeStyle = C(.5 - k * .09); g.lineWidth = (2.4 - k * .4) * dpr; g.setLineDash(k % 2 ? [R * .06, R * .1] : [R * .3, R * .08, R * .02, R * .08]);
      g.lineDashOffset = -t * R * (k % 2 ? -.5 : .35) * (1 + k); g.beginPath(); g.arc(cx, cy, R * (.62 + k * .17) + sm * R * .05 * (k + 1), 0, 7); g.stroke(); }
    g.setLineDash([]);
    if (ttsAnalyser && !audioEl.paused) { g.strokeStyle = C(.9); g.lineWidth = 2 * dpr; g.beginPath();   // onda della voce attorno al nucleo
      for (let i = 0; i <= 120; i++) { const a = i / 120 * 6.2832, v = (ttsBuf[(i * 2) % ttsBuf.length] - 128) / 128, r = R * .5 + v * R * .25; const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r; i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
    const core = g.createRadialGradient(cx, cy, 0, cx, cy, R * .55); core.addColorStop(0, "rgba(255,255,255,.95)"); core.addColorStop(.4, C(.8)); core.addColorStop(1, C(0)); g.fillStyle = core; g.beginPath(); g.arc(cx, cy, R * .55, 0, 7); g.fill();
    g.globalCompositeOperation = "source-over";
  })();
}
function avatarCustom(a) {
  let c = $("cavatar"); if (!c) { c = document.createElement("div"); c.id = "cavatar"; $("avatar").after(c); }
  c.style.display = ""; document.body.classList.add("has-avatar");
  c.innerHTML = a.tipo === "video" ? `<video src="${a.base}${a.file}" autoplay loop muted playsinline></video>` : `<img src="${a.base}${a.file}" alt="">`;
  let lastV = -1;
  (function f() { avaTick = requestAnimationFrame(f); if (document.hidden) return; parla(); const v = Math.round(Math.min(1, level) * 1000) / 1000;
    if (v !== lastV) { lastV = v; document.documentElement.style.setProperty("--lv", v.toFixed(3)); } })();
}
async function caricaAvatarPersonali() {
  try { const r = await fetch("/api/avatar/lista?" + authQ()); if (r.ok) avaCustom = (await r.json()).avatar || []; } catch (_) {}
}
let avaMsg = "", avaMsgCol = "";
async function usaAvatar(id, temporaneo = false, daScelta = false) {
  if (id === "alisai") id = "alisa";
  if (daScelta && avaMinimal() && !AVA_NU.includes(id)) {   // Minimal = solo lavoro: niente volti. Lo dice, invece di tornare al cerchio senza spiegare
    avaMsgCol = "var(--warn)"; avaMsg = "In Minimal si usano solo avatar non umani (orbe, anello, cubo, rete). Cambia stile per usare questo.";
    if ($("ava-win").classList.contains("open")) disegnaAvatar();
    return;
  }
  if (daScelta && typeof T !== "undefined" && !T.showAvatar) { T.showAvatar = true; store.set("tema", JSON.stringify(T)); applicaTema(); }
  try {
    if (id === "alisa") { nascondiAvatar(); if (l2dModel) { l2dApp.stage.removeChild(l2dModel); l2dModel.destroy(); l2dModel = null; } videoAvatar(true); }
    else if (id === "orbe") { nascondiAvatar(); mostraOrbe(); }
    else if (id === "sinapsi") { nascondiAvatar(); mostraSinapsi(); }
    else if (id === "anello" || id === "cubo") { nascondiAvatar(); mostraGeom(id); }
    else if (AVATARS[id]) {   // Live2D: prima si carica, solo dopo si sostituisce quello visibile (se fallisce non sparisce niente)
      if ($("ava-msg")) { $("ava-msg").style.color = "var(--c)"; $("ava-msg").textContent = "Carico il modello Live2D… (la prima volta può richiedere qualche secondo)"; }
      await Promise.race([avatar(id), new Promise((_, ko) => setTimeout(() => ko(new Error("timeout")), 32000))]);
      nascondiAvatar(); document.body.classList.add("l2d-on"); $("avatar").style.display = ""; l2dApp.start(); placeAvatar(); requestAnimationFrame(placeAvatar);
    } else {
      const a = avaCustom.find(x => x.id === id); if (!a) throw new Error("avatar mancante");
      nascondiAvatar();
      if (a.tipo === "pack") videoAvatar(true, a.base, a.frames); else avatarCustom(a);
    }
    if (!temporaneo) store.set(avaMinimal() && AVA_NU.includes(id) ? "avatar_minimal" : "avatar", id);   // in Minimal la scelta è a parte: Alisa resta l'avatar degli altri stili. Se un avatar non si carica si vede Alisa ma la scelta resta salvata (riprova al prossimo avvio)
    document.body.dataset.avatar = id;   // il ciondolo (reattore) appartiene solo ad Alisa
    if (typeof aggiornaBtnLayout === "function") aggiornaBtnLayout();
    if (daScelta) { avaMsgCol = "var(--ok)"; avaMsg = "✓ Avatar attivo."; }
    if (typeof sgAttivo === "function" && sgAttivo() && typeof SG !== "undefined" && !SG.caricato && store.get("token")) sgCarica();
    if (typeof sgAvatar === "function") sgAvatar();
    if (typeof aggiornaFondoMain === "function") aggiornaFondoMain();
    setTimeout(hudPos, 40);
  } catch (err) {
    console.warn("avatar", err);
    const det = err && err.message ? err.message : "errore";
    avaMsgCol = "var(--warn)"; avaMsg = `⚠ Non riesco a caricare questo avatar (${det}): uso Alisa.`;
    add("system", `Non riesco a caricare questo avatar (${det}): torno ad Alisa.`);
    if (id !== "alisa") return usaAvatar("alisa", true);
  }
  if ($("ava-win").classList.contains("open")) disegnaAvatar();
}
function disegnaAvatar() {
  const cur = avaMinimal() ? (document.body.dataset.avatar || "orbe") : (store.get("avatar") === "alisai" ? "alisa" : (store.get("avatar") || "alisa"));
  const tipoTxt = { immagine: "La tua immagine, con respiro e bagliore a tempo con la voce.", video: "Il tuo video in ciclo.", pack: "Fotogrammi tuoi: bocca, occhi e pensiero come Alisa." };
  const card = (a, extra = "") => `<div class="avc ${a.id === cur ? "sel" : ""}${avaMinimal() && !AVA_NU.includes(a.id) ? " off" : ""}" data-id="${esc(a.id)}"><b>${esc(a.nome)}</b><span class="tg">${esc(a.tipo)}</span><p>${esc(a.txt || tipoTxt[a.tipo] || "")}</p>${extra}</div>`;
  const slider = (k, et, mn, mx) => `<div class="cfg-r"><label>${et}</label><input type="range" data-t="${k}" min="${mn}" max="${mx}" value="${T[k]}"><output>${T[k]}</output></div>`;
  $("ava-body").innerHTML = `<div id="ava-msg" style="margin:2px 0 8px;font-size:13px;min-height:18px;color:${avaMsgCol || "var(--c)"}">${esc(avaMsg)}</div>` +
    (avaMinimal() ? `<div class="avhelp" style="margin:0 0 8px">Sei nello stile <b>Minimal</b> (solo lavoro): qui puoi scegliere tra orbe, anello, cubo e rete. Gli avatar con un volto, come Alisa, tornano con gli altri stili. Il tasto <b>AVATAR</b> in alto li fa scorrere.</div>` : "") + `<div class="cfg-g">AVATAR INCLUSI</div><div class="avg">${AVA_BUILTIN.map(a => card(a)).join("")}</div>` +
    `<div class="cfg-g">I TUOI AVATAR</div><div class="avg">${avaCustom.map(a => card(a, `<button class="btn no sm" data-del="${esc(a.id)}">Elimina</button>`)).join("")}` +
    `<div class="avc add"><b>＋ Aggiungi il tuo</b><input type="text" id="ava-nome" placeholder="Nome (facoltativo)" maxlength="40"><input type="file" id="ava-file" accept=".png,.jpg,.jpeg,.webp,.gif,.mp4,.webm,.zip">` +
    `<button class="btn ok sm" id="ava-up">Carica</button><p id="ava-st"></p></div></div>` +
    `<div class="avhelp"><b>Cosa puoi caricare:</b> un'<b>immagine</b> (png, jpg, webp, gif), un <b>video</b> in ciclo (mp4, webm) oppure uno <b>ZIP di fotogrammi</b> animati come Alisa ` +
    `(file chiamati m0a, m1a, m2a, m3a, m4a per la bocca a occhi aperti, m0c…m4c a occhi chiusi, e facoltativi pensa, ascolta, felice: quelli che mancano vengono sostituiti da m0a). Resta tutto su questo computer.</div>` +
    `<div class="cfg-g">DIMENSIONE E POSIZIONE</div>` + slider("avaS", "Dimensione %", 30, 200) + slider("avaX", "Sinistra ↔ destra", -600, 600) + slider("avaY", "Su ↔ giù", -400, 400) +
    `<div class="cfg-r"><label>Solo chat (nascondi l'avatar)</label><input type="checkbox" id="ava-solo" ${T.showAvatar ? "" : "checked"}></div>` +
    `<div class="avhelp">Suggerimento: sull'avatar puoi anche <b>trascinare</b> per spostarlo e usare la <b>rotella</b> per ingrandirlo o rimpicciolirlo; i tasti − + 💬 in alto a sinistra fanno lo stesso.</div>` +
    `<div class="cfg-r"><button class="btn sm" id="ava-reset">Reimposta dimensione e posizione</button></div>`;
  $("ava-body").querySelectorAll(".avc[data-id]").forEach(el => el.onclick = e => { if (e.target.dataset.del) return; usaAvatar(el.dataset.id, false, true); });
  $("ava-body").querySelectorAll("[data-del]").forEach(b => b.onclick = async () => { if (!confirm("Eliminare questo avatar?")) return;
    await fetch("/api/avatar/rimuovi?" + authQ() + "&id=" + encodeURIComponent(b.dataset.del), { method: "POST" });
    if ((store.get("avatar") || "") === b.dataset.del) await usaAvatar("alisa"); await caricaAvatarPersonali(); disegnaAvatar(); });
  $("ava-up").onclick = async () => { const f = $("ava-file").files[0]; if (!f) { $("ava-st").textContent = "Scegli prima un file."; return; }
    $("ava-st").textContent = "Carico…";
    try { const r = await fetch("/api/avatar/carica?" + authQ() + "&nome=" + encodeURIComponent($("ava-nome").value.trim()), { method: "POST", headers: { "X-Filename": f.name }, body: f });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
      const a = await r.json(); await caricaAvatarPersonali(); await usaAvatar(a.id); disegnaAvatar();
    } catch (err) { $("ava-st").textContent = "Non riuscito: " + (err.message || err); } };
  $("ava-body").querySelectorAll("input[data-t]").forEach(i => i.oninput = () => { T[i.dataset.t] = +i.value; i.nextElementSibling.textContent = i.value; store.set("tema", JSON.stringify(T)); applicaTema(); });
  $("ava-solo").onchange = e => { T.showAvatar = !e.target.checked; store.set("tema", JSON.stringify(T)); applicaTema(); };
  $("ava-reset").onclick = () => { T.avaS = 100; T.avaX = 0; T.avaY = 0; T.showAvatar = true; store.set("tema", JSON.stringify(T)); applicaTema(); disegnaAvatar(); };
}
$("ava-btn").onclick = () => { $("ava-win").classList.toggle("open"); disegnaAvatar(); };
const AVA_NU = ["orbe", "anello", "cubo", "sinapsi"];   // gli unici avatar che Minimal può mostrare: niente volti
const avaMinimal = () => { try { return stileCorr() === "basico"; } catch (_) { return false; } };
function avaElenco() { return [...AVA_BUILTIN.map(a => ({ id: a.id, nome: a.nome })), ...avaCustom.map(a => ({ id: a.id, nome: a.nome }))].filter(a => avaMinimal() ? AVA_NU.includes(a.id) : (!AVATARS[a.id] || (T.layout || "hud") === "hud")); }   // i Live2D si vedono solo nel layout a tutto schermo
function avaEtichetta() { const b = $("ava-sw"); if (!b) return; const cur = document.body.dataset.avatar || "alisa", a = avaElenco().find(x => x.id === cur), sp = b.querySelector("span"), n = (a && a.nome) || cur; if (sp) sp.textContent = "AVATAR · " + String(n).split(/[ ·(]/)[0].toUpperCase(); b.title = `Avatar attuale: ${n}. Un clic: quello successivo (per sceglierlo dall'elenco: menu del nome → Scegli avatar)`; }
$("ava-sw").onclick = async () => { const b = $("ava-sw"); if (b.disabled) return; const l = avaElenco(), i = l.findIndex(x => x.id === (document.body.dataset.avatar || "alisa")), nx = l[(i + 1) % l.length]; if (!nx) return; b.disabled = true; { const sp = b.querySelector("span"); if (sp) sp.textContent = "AVATAR · …"; } try { await usaAvatar(nx.id); } finally { b.disabled = false; avaEtichetta(); } };
setTimeout(avaEtichetta, 1200); new MutationObserver(avaEtichetta).observe(document.body, { attributes: true, attributeFilter: ["data-avatar"] });
$("ava-x").onclick = () => $("ava-win").classList.remove("open");
function ritocca(d) { T.avaS = Math.max(30, Math.min(200, Math.round((T.avaS || 100) + d))); store.set("tema", JSON.stringify(T)); applicaTema(); }
$("ava-m").onclick = () => ritocca(-10); $("ava-p").onclick = () => ritocca(10);
$("ava-c").onclick = () => { T.showAvatar = !T.showAvatar; store.set("tema", JSON.stringify(T)); applicaTema(); };
(function trascinaAvatar() {   // sull'avatar: trascina per spostare, rotella per ingrandire/rimpicciolire
  const m = document.querySelector("main"); let da = null;
  m.addEventListener("pointerdown", e => { if (e.target !== m || e.button !== 0 || document.body.classList.contains("noAva")) return; da = { x: e.clientX, y: e.clientY, ax: T.avaX || 0, ay: T.avaY || 0 };
    m.setPointerCapture(e.pointerId); document.body.classList.add("avaTrascina"); });
  m.addEventListener("pointermove", e => { if (!da) return; T.avaX = Math.round(da.ax + (e.clientX - da.x)); T.avaY = Math.round(da.ay + (e.clientY - da.y)); applicaTema(); });
  const fine = () => { if (!da) return; da = null; document.body.classList.remove("avaTrascina"); store.set("tema", JSON.stringify(T)); };
  m.addEventListener("pointerup", fine); m.addEventListener("pointercancel", fine);
  m.addEventListener("wheel", e => { if (!e.ctrlKey || e.target !== m || document.body.classList.contains("noAva")) return; e.preventDefault(); ritocca(e.deltaY < 0 ? 5 : -5); }, { passive: false });   // solo con Ctrl: la rotellina normale non deve cambiare la grandezza dell'avatar
})();
(async () => { await caricaAvatarPersonali(); await usaAvatar(store.get("avatar") || "alisa"); })();

/* ======================= aura ULTRA ISTINTO: fiamme blu/viola/bianche, schegge, scintille, lampi ======================= */
(function ultraAura() {
  const cv = $("auracanvas"), g = cv.getContext("2d");
  const R = (a, b) => a + Math.random() * (b - a);
  // Aura "ultra istinto" come nei riferimenti: fuoco morbido e fumoso bianco-azzurro che avvolge il corpo,
  // molto luminoso vicino alla pelle e blu scuro verso l'esterno, con pennellate verticali che salgono, scintille e filamenti.
  const sprite = (rgb) => { const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d");
    const gr = x.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, `rgba(${rgb},1)`); gr.addColorStop(.35, `rgba(${rgb},.55)`); gr.addColorStop(1, `rgba(${rgb},0)`);
    x.fillStyle = gr; x.fillRect(0, 0, 128, 128); return c; };
  const SP = [sprite("245,252,255"), sprite("140,215,255"), sprite("60,120,255"), sprite("140,80,255")];
  // sagoma approssimata: spalla sinistra -> collo -> testa -> collo -> spalla destra (coordinate relative alla tela)
  let sag; const SAG0 = [[.225, 1.0], [.225, .9], [.23, .8], [.29, .73], [.38, .69], [.335, .6], [.31, .455], [.31, .32], [.36, .19], [.42, .08], [.5, .03], [.58, .08], [.64, .19], [.69, .32], [.695, .45], [.67, .6], [.62, .69], [.71, .73], [.77, .8], [.775, .9], [.775, 1.0]]; sag = SAG0;
  let geo = null, fisso = false;   // geo: l'aura segue un cerchio (avatar tondo, orbe, cubo...) invece della sagoma di Alisa
  const pt = (p) => { if (geo) {
      if (geo.forma === "quad") {   // cubo: la fiamma sale lungo i bordi del quadrato (lato sinistro, alto, lato destro)
        const h = geo.r * .72, q = p * 3, x = q < 1 ? -h : q < 2 ? -h + (q - 1) * 2 * h : h, y = q < 1 ? h * .6 - q * h * 1.6 : q < 2 ? -h : -h + (q - 2) * h * 1.6;
        return [(geo.cx + x) / geo.W, (geo.cy + y) / geo.H]; }
      const a = Math.PI * (.9 + 1.2 * p), k = geo.forma === "cervello" ? 1 + .07 * Math.sin(a * 9) : 1, ry = geo.forma === "cervello" ? .72 : 1;
      return [(geo.cx + Math.cos(a) * geo.r * k) / geo.W, (geo.cy + Math.sin(a) * geo.r * k * ry) / geo.H]; }
    return ptSag(p); };
  // sagoma reale dell'avatar: si legge la trasparenza dell'immagine/canvas (Live2D, PNG con sfondo trasparente) e si segue il contorno superiore
  const campione = document.createElement("canvas"); let sagCache = { t: 0, el: null, sag: null };
  function leggiSagoma(el, cv0) {
    const now = performance.now(); if (sagCache.el === el && now - sagCache.t < 700) return sagCache.sag; sagCache = { t: now, el, sag: null };
    try {
      const r = el.getBoundingClientRect(), c0 = cv0.getBoundingClientRect(), N = 64, Hn = Math.max(8, Math.round(N * r.height / Math.max(1, r.width))); campione.width = N; campione.height = Hn;
      const x = campione.getContext("2d", { willReadFrequently: true }); x.clearRect(0, 0, N, Hn); x.drawImage(el, 0, 0, N, Hn);
      const d = x.getImageData(0, 0, N, Hn).data, top = [];
      for (let i = 0; i < N; i++) { let y = -1; for (let j = 0; j < Hn; j++) if (d[(j * N + i) * 4 + 3] > 60) { y = j; break; } top.push(y); }
      const validi = top.filter(v => v >= 0).length; if (validi < N * .15 || top.filter(v => v === 0).length > N * .7) return null;   // vuoto o a tutto rettangolo: niente sagoma
      const pts = []; for (let i = 0; i < N; i += 2) { if (top[i] < 0) continue; pts.push([(r.left - c0.left + (i + .5) / N * r.width) / c0.width, (r.top - c0.top + (top[i] + .5) / Hn * r.height) / c0.height]); }
      if (pts.length < 6) return null; pts.unshift([pts[0][0], Math.min(1, pts[0][1] + .3)]); pts.push([pts[pts.length - 1][0], Math.min(1, pts[pts.length - 1][1] + .3)]);
      return sagCache.sag = pts;
    } catch (_) { return null; } }
  // contorno del ritratto di Alisa in coordinate dell'immagine (0-1): capelli, collo, spalle; si adatta a qualunque posizione e dimensione
  const SAGA = [[.11, 1], [.11, .84], [.15, .76], [.24, .70], [.34, .68], [.38, .63], [.30, .52], [.25, .46], [.23, .36], [.23, .27], [.27, .14], [.36, .04], [.5, 0], [.64, .04], [.73, .14], [.77, .27], [.77, .36], [.75, .46], [.70, .52], [.62, .63], [.66, .68], [.76, .70], [.85, .76], [.89, .84], [.89, 1]];
  const sagAlisa = (el, c0) => { const im = el.querySelector("img.on, video.on, img") || el, r = im.getBoundingClientRect(); if (!r.width) return null;
    return SAGA.map(([x, y]) => [(r.left - c0.left + x * r.width) / c0.width, (r.top - c0.top + y * r.height) / c0.height]); };
  const ptSag = (p) => { const f = p * (sag.length - 1), i = Math.min(sag.length - 2, Math.floor(f)), k = f - i; return [sag[i][0] + (sag[i + 1][0] - sag[i][0]) * k, sag[i][1] + (sag[i + 1][1] - sag[i][1]) * k]; };
  const wisps = Array.from({ length: 40 }, () => ({ p: Math.random(), ph: R(0, 6.28), sp: R(.6, 1.6), len: R(.16, .4), w: R(.026, .055), seed: R(0, 100), tint: Math.random() }));
  const sparks = Array.from({ length: 56 }, () => ({ x: R(0, 1), y: R(0, 1), v: R(.08, .35), z: R(.5, 1.8), ph: R(0, 6.28) }));
  const streaks = Array.from({ length: 12 }, () => ({ x: R(.04, .96), y: R(0, 1), v: R(.25, .7), l: R(.04, .12), ph: R(0, 6.28) }));
  let bolts = [], boltT = 0, t = 0, last = performance.now();
  function frame(now) {
    requestAnimationFrame(frame);
    if (!document.body.classList.contains("ultra")) return;
    // forma in base a layout e avatar: sagoma di Alisa nel layout Classico, altrimenti un cerchio attorno all'avatar (anche in piccolo, negli angoli degli altri layout)
    const lay = /layout-(dash|chat|sinapsi)/.test(document.body.className), av = document.body.dataset.avatar || "alisa", sc = (T.avaS || 100) / 100, d = devicePixelRatio;
    const el = ["#vavatar", "#cavatar", "#orbcanvas", "#sinapsicanvas", "#geomcanvas", "#avatar"].map(q => document.querySelector(q)).find(x => x && getComputedStyle(x).display !== "none" && x.getBoundingClientRect().width > 0);
    let rc = el ? el.getBoundingClientRect() : null;
    if (lay) {
      if (!rc) return;
      const S = Math.max(rc.width, rc.height) * 2.7; fisso = true;
      Object.assign(cv.style, { position: "fixed", inset: "auto", left: rc.x + rc.width / 2 - S / 2 + "px", top: rc.y + rc.height / 2 - S / 2 + "px", width: S + "px", height: S + "px", zIndex: 7 });
    } else if (fisso) { cv.removeAttribute("style"); fisso = false; }
    const dt = Math.min(.05, (now - last) / 1000); last = now; t += dt;
    const W = cv.clientWidth * devicePixelRatio, H = cv.clientHeight * devicePixelRatio;
    { const m = Math.min(W, H), c0 = cv.getBoundingClientRect(); geo = null; sag = SAG0;
      if (lay) geo = { cx: W / 2, cy: H / 2, r: rc.width / 2 * d, W, H };
      else if (av === "orbe") geo = { cx: W / 2 + (T.avaX || 0) * d, cy: H * .42 + (T.avaY || 0) * d, r: m * .24 * sc * 1.2, W, H };
      else if (av === "anello" || av === "cubo") geo = { cx: W / 2 + (T.avaX || 0) * d, cy: H * .45 + (T.avaY || 0) * d, r: m * .3 * sc * 1.15, W, H, forma: av === "cubo" ? "quad" : "cerchio" };
      else if (av === "sinapsi") geo = { cx: W / 2 + (T.avaX || 0) * d, cy: H / 2 + (T.avaY || 0) * d, r: m * .46 * sc * 1.05, W, H, forma: "cervello" };
      else if (av === "alisa" && !lay && el && el.id === "vavatar") { const s3 = sagAlisa(el, c0); if (s3) sag = s3; }   // Alisa: il contorno segue il suo ritratto
      else if (AVATARS[av] && !lay) { const s2 = leggiSagoma($("avatar"), cv); if (s2) sag = s2; }   // Live2D: contorno vero del personaggio
      else if (rc && av !== "alisa" && !lay && el && (el.tagName === "IMG" || el.tagName === "VIDEO" || el.querySelector("img,video")) && (sag = leggiSagoma(el.querySelector("img.on,video,img") || el, cv) || SAG0) !== SAG0) { /* avatar personale con sfondo trasparente */ }
      else if (rc && !AVATARS[av] && av !== "alisa") geo = { cx: (rc.x + rc.width / 2 - c0.x) * d, cy: (rc.y + rc.height / 2 - c0.y) * d, r: Math.max(rc.width, rc.height) / 2 * .95 * d, W, H }; }
    if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
    const u = Math.min(W, H) / 700, pulse = .88 + .12 * Math.sin(t * 5) + .04 * Math.sin(t * 13);
    g.clearRect(0, 0, W, H); g.globalCompositeOperation = "lighter";
    if (fisso) { g.save(); g.beginPath(); g.arc(W / 2, H / 2, W / 2, 0, 7); g.clip(); }   // negli angoli l'aura resta tonda, senza bordi quadrati
    // velo blu-viola di fondo
    const bg = g.createRadialGradient(W / 2, H * .45, H * .12, W / 2, H * .45, H * .75);
    bg.addColorStop(0, "rgba(90,130,255,0)"); bg.addColorStop(.55, `rgba(60,90,255,${.06 * pulse})`); bg.addColorStop(1, "rgba(30,40,160,0)");
    if (!fisso) { g.fillStyle = bg; g.fillRect(0, 0, W, H); }
    // pennellate di fuoco: partono dalla sagoma e salgono ondeggiando, sempre più sottili e blu
    for (const f of wisps) {
      const [bx, by] = pt(f.p), n = 9, up = f.len * H * (.8 + .25 * Math.sin(t * f.sp * 2 + f.ph));
      const side = geo ? (bx * W - geo.cx) / geo.r : (bx - .5) * 2, basso = geo ? 0 : by > .58 ? 1 : 0;              // spalle e collo: la fiamma si apre verso l'esterno, non sul viso
      for (let i = 0; i < n; i++) {
        const k = i / (n - 1), age = (t * f.sp * .6 + f.seed) % 1;
        const wob = Math.sin(t * 2.2 * f.sp + f.ph + k * 4.2) * (10 + 26 * k) * u + Math.sin(t * 5 + f.seed + k * 7) * 4 * u;
        const x = bx * W + wob + side * k * (basso ? 110 : geo ? 70 : 26) * u, y = by * H - k * up * (basso ? .55 : 1) - Math.sin(k * 3) * 6 * u;
        const r = f.w * W * (1.15 - k * .85) * (.9 + .15 * Math.sin(t * 7 + f.ph + k * 5));
        // vicino al corpo bianco, poi azzurro, poi blu/viola ai margini
        const spr = k < .08 ? SP[0] : k < .5 ? SP[1] : (f.tint > .75 ? SP[3] : SP[2]);
        g.globalAlpha = Math.min(1, (1 - k) * .15 * pulse + .01); g.drawImage(spr, x - r, y - r, r * 2, r * 2);
      }
    }
    g.globalAlpha = 1;
    // alone bianco lungo la sagoma (la pelle sembra incandescente)
    for (let i = 0; i <= 40; i++) { const [bx, by] = pt(i / 40), r = W * .05 * (.9 + .1 * Math.sin(t * 6 + i));
      g.globalAlpha = .12 * pulse; g.drawImage(SP[1], bx * W - r, by * H - r, r * 2, r * 2); }
    g.globalAlpha = 1;
    // filamenti verticali chiari che salgono (come le righe luminose dei riferimenti)
    for (const s of streaks) {
      s.y -= dt * s.v; if (s.y < -.15) { s.y = R(.9, 1.1); s.x = R(.04, .96); }
      const x = s.x * W + Math.sin(t * 2 + s.ph) * 6 * u, y = s.y * H, l = s.l * H, a = Math.sin(Math.min(1, Math.max(0, s.y)) * Math.PI) * .28;
      const lg = g.createLinearGradient(x, y, x, y - l); lg.addColorStop(0, "rgba(200,235,255,0)"); lg.addColorStop(.5, `rgba(210,240,255,${a})`); lg.addColorStop(1, "rgba(200,235,255,0)");
      g.strokeStyle = lg; g.lineWidth = 1.6 * u; g.beginPath(); g.moveTo(x, y); g.lineTo(x, y - l); g.stroke();
    }
    // scintille
    for (const s of sparks) {
      s.y -= dt * s.v; if (s.y < -.05) { s.y = R(.8, 1.05); s.x = R(0, 1); }
      const x = s.x * W + Math.sin(t * 2 + s.ph) * 8 * u, y = s.y * H, tw = .5 + .5 * Math.sin(t * 8 + s.ph);
      g.fillStyle = s.z > 1.3 ? `rgba(255,255,255,${.5 * tw})` : `rgba(150,200,255,${.42 * tw})`; g.beginPath(); g.arc(x, y, s.z * u * 1.4, 0, 7); g.fill();
    }
    // qualche scarica elettrica sottile attorno al corpo
    boltT -= dt;
    if (boltT <= 0) { boltT = R(1.4, 3.6); const [sx, sy] = pt(R(.05, .95)); let x = sx * W, y = sy * H, d = R(0, 6.28); const pts = [[x, y]];
      for (let i = 0; i < 8; i++) { d += R(-.8, .8); x += Math.cos(d) * R(8, 20) * u; y += Math.sin(d) * R(8, 20) * u - 5 * u; pts.push([x, y]); }
      bolts.push({ pts, life: R(.06, .13) }); }
    bolts = bolts.filter(b => (b.life -= dt) > 0);
    g.shadowColor = "#8fc0ff"; g.shadowBlur = 10 * u; g.strokeStyle = "rgba(230,245,255,.55)"; g.lineWidth = 1.2 * u;
    for (const b of bolts) { g.beginPath(); b.pts.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.stroke(); }
    g.shadowBlur = 0; g.globalCompositeOperation = "source-over"; if (fisso) g.restore();
  }
  requestAnimationFrame(frame);
})();
