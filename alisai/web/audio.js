/* ======================= Audio: ingresso, uscita e riduzione del rumore =======================
   Impostazioni → Voce → «Audio». Scelte di QUESTO dispositivo (restano nel browser, localStorage «audio_v1»):
   microfono e uscita voce, volume, soppressione del rumore (del browser e un filtro nostro: taglia ronzii e basse frequenze e silenzia sotto una soglia),
   guadagno, sensibilità e pausa per capire quando hai finito di parlare, suono di inizio ascolto. In più: prove con livelli in diretta, rilevamento e prova
   del cavo audio virtuale (per le chiamate con altre IA) e, sul PC con il programma incluso, il microfono/uscita della parola di attivazione.
   Usa $, esc, store, audioEl, IMP, impDisegna, authQ, adminQ (index.html). toggleMic (index.html) usa AUDIO.vincoli/elabora/cfg. */
const AUDIO = {
  def: { ingresso: "", uscita: "", volume: 100, soppressione: true, eco: true, agc: true, filtro: false, gate: 0.03, guadagno: 1, sensib: 0.08, pausa: 1.2, max: 20, pausaChiamata: 2.8, maxChiamata: 60, chime: true },
  cfg: {},
  carica() { let s = {}; try { s = JSON.parse(localStorage.getItem("audio_v1") || "{}"); } catch (_) {} this.cfg = { ...this.def, ...s }; return this.cfg; },
  // in chiamata con un'altra IA le frasi sono lunghe e con pause di riflessione: si aspetta di piu' prima di considerare finita la frase
  inChiamata() { return typeof chiamataAttiva === "function" && chiamataAttiva(); },
  pausaEff() { return this.inChiamata() ? Math.max(this.cfg.pausa, this.cfg.pausaChiamata || 2.8) : this.cfg.pausa; },
  maxEff() { return this.inChiamata() ? Math.max(this.cfg.max, this.cfg.maxChiamata || 60) : this.cfg.max; },
  salva() { try { localStorage.setItem("audio_v1", JSON.stringify(this.cfg)); } catch (_) {} },
  vincoli(chiamataMic) {   // vincoli per getUserMedia (in chiamata acustica niente elaborazioni del browser: toglierebbero la voce dell'altra IA)
    const c = this.cfg, a = chiamataMic ? { echoCancellation: false, noiseSuppression: false, autoGainControl: false } : { echoCancellation: c.eco, noiseSuppression: c.soppressione, autoGainControl: c.agc };
    const dc = chiamataMic && typeof CHDEV !== "undefined" ? CHDEV.attivo.ingresso : "";   // microfono scelto per la chiamata (vale solo finché dura)
    if (dc) a.deviceId = { exact: dc };
    else if (c.ingresso) a.deviceId = { ideal: c.ingresso };   // «ideal»: se il microfono scelto non c'è più (id cambiato dopo un riavvio del RODECaster) usa quello predefinito invece di fallire
    return a;
  },
  elabora(stream, ac, an) {   // catena audio opzionale: filtro passa-banda, guadagno e «cancello» che silenzia sotto soglia. Ritorna il flusso da registrare.
    const c = this.cfg, src = ac.createMediaStreamSource(stream);
    if (!c.filtro && c.guadagno === 1) { src.connect(an); return stream; }
    let nodo = src;
    if (c.filtro) { const hp = ac.createBiquadFilter(); hp.type = "highpass"; hp.frequency.value = 110; const lp = ac.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 7500; nodo.connect(hp); hp.connect(lp); nodo = lp; }
    const g = ac.createGain(); g.gain.value = c.guadagno; nodo.connect(g); let out = g;
    if (c.filtro) {
      const gt = ac.createGain(), mis = ac.createAnalyser(), b = new Uint8Array(256); g.connect(mis); g.connect(gt); out = gt;
      ac.__gate = setInterval(() => { mis.getByteTimeDomainData(b); const v = Math.max(...b.map(x => Math.abs(x - 128))) / 128; gt.gain.setTargetAtTime(v > c.gate ? 1 : 0.03, ac.currentTime, 0.03); }, 25);
    }
    const dest = ac.createMediaStreamDestination(); out.connect(dest); out.connect(an); return dest.stream;
  },
  applica() {   // volume e uscita della voce di Alisa
    audioEl.volume = Math.max(0, Math.min(1, this.cfg.volume / 100));
    if (audioEl.setSinkId) audioEl.setSinkId(this.cfg.uscita || "").catch(() => {});
  },
};
AUDIO.carica();
try { AUDIO.applica(); } catch (_) {}

(function () {
  const css = document.createElement("style");
  css.textContent = `
  .au-sec { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; margin: 0 0 12px; background: rgba(var(--c-rgb), .03); } .au-sec h5 { margin: 0 0 8px; font: 600 12px var(--mono); letter-spacing: .14em; color: var(--c); text-transform: uppercase; }
  .au-r { display: grid; grid-template-columns: minmax(150px, 220px) 1fr; gap: 6px 14px; align-items: center; margin: 9px 0; } @media (max-width: 700px) { .au-r { grid-template-columns: 1fr; } }
  .au-r label { font-size: 13px; } .au-r small { display: block; color: var(--muted); font-size: 12px; line-height: 1.4; margin-top: 2px; }
  .au-r select, .au-r input[type=text] { width: 100%; max-width: 440px; box-sizing: border-box; padding: 8px 10px; background: #04101a; color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px var(--ui); } .au-r input[type=range] { width: 100%; max-width: 300px; accent-color: var(--c); } .au-r output { margin-left: 8px; font: 12px var(--mono); color: var(--c); }
  .au-az { display: flex; gap: 8px; flex-wrap: wrap; margin: 6px 0; } .au-az button { min-height: 36px; padding: 0 14px; border-radius: 9px; border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer; font: 600 13px var(--ui); } .au-az button.pri { background: var(--c); color: var(--bg); border-color: var(--c); }
  .au-liv { height: 10px; border-radius: 5px; background: rgba(255,255,255,.08); overflow: hidden; margin: 6px 0; max-width: 440px; } .au-liv i { display: block; height: 100%; width: 0; background: #6fdc8c; transition: width .07s; }
  .au-e { font-size: 13px; margin: 4px 0; } .au-e.ok { color: #6fdc8c; } .au-e.no { color: #ff9a7a; } .au-pc { font: 12px var(--mono); line-height: 1.7; } .au-pc button { margin-left: 8px; min-height: 26px; padding: 0 10px; border-radius: 7px; border: 1px solid var(--line); background: transparent; color: var(--c); cursor: pointer; }`;
  document.head.appendChild(css);
})();

const AU_CAVO = /cable|virtual|vb-audio|voicemeeter|blackhole|loopback|soundflower/i;
function auTono(freq = 660) {
  const sr = 8000, n = Math.round(sr * 0.7), b = new Uint8Array(44 + n * 2), v = new DataView(b.buffer), w = (o, s) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.sin(2 * Math.PI * freq * i / sr) * 12000 * Math.min(1, i / 400, (n - i) / 400), true);
  let bin = ""; b.forEach(x => bin += String.fromCharCode(x)); return "data:audio/wav;base64," + btoa(bin);
}
async function auLivello(stream, barra, ms) {   // livello massimo di un flusso, con barra in diretta
  const ac = new AudioContext(), an = ac.createAnalyser(), buf = new Uint8Array(256); ac.createMediaStreamSource(new MediaStream(stream.getAudioTracks())).connect(an); let max = 0; const t0 = Date.now();
  await new Promise(res => { const i = setInterval(() => { an.getByteTimeDomainData(buf); const v = Math.max(...buf.map(x => Math.abs(x - 128))) / 128; max = Math.max(max, v); if (barra) barra.style.width = Math.min(100, v * 160) + "%"; if (Date.now() - t0 > ms) { clearInterval(i); res(); } }, 50); });
  ac.close(); return max;
}

async function impAudioPag(c) {
  const A = AUDIO.cfg;
  let dev = []; try { dev = await navigator.mediaDevices.enumerateDevices(); } catch (_) {}
  const ing = dev.filter(d => d.kind === "audioinput"), usc = dev.filter(d => d.kind === "audiooutput"), senzaNomi = dev.length && !dev.some(d => d.label);
  const opt = (lista, sel, pre) => `<option value="">${pre}</option>` + lista.filter(d => d.deviceId !== "default" && d.deviceId !== "communications").map(d => `<option value="${esc(d.deviceId)}" ${sel === d.deviceId ? "selected" : ""}>${esc(d.label || "Dispositivo audio")}</option>`).join("");
  const sli = (k, et, min, max, step, nota, fmt = v => v) => `<div class="au-r"><div><label>${et}</label><small>${nota}</small></div><div><input type="range" data-k="${k}" min="${min}" max="${max}" step="${step}" value="${A[k]}"><output>${fmt(A[k])}</output></div></div>`;
  const chk = (k, et, nota) => `<div class="au-r"><div><label for="au-${k}">${et}</label><small>${nota}</small></div><div><input type="checkbox" id="au-${k}" data-b="${k}" ${A[k] ? "checked" : ""}></div></div>`;
  const cavoIn = ing.find(d => AU_CAVO.test(d.label) && /output/i.test(d.label)) || ing.find(d => AU_CAVO.test(d.label)), cavoOut = usc.find(d => AU_CAVO.test(d.label) && /input/i.test(d.label)) || usc.find(d => AU_CAVO.test(d.label));
  c.innerHTML = `<h3>Audio</h3><div class="avhelp">Scegli il microfono e l'uscita di Alisa, pulisci il rumore e prova tutto con i livelli in diretta. Queste scelte valgono per <b>questo dispositivo</b> (browser). ${senzaNomi ? `<br><b>Per vedere i nomi dei dispositivi il browser vuole il permesso del microfono:</b> <button class="btn sm" id="au-perm">Consenti</button>` : ""}</div>
    <div class="au-sec"><h5>🎙 Microfono (ingresso)</h5>
      <div class="au-r"><div><label>Dispositivo</label><small>Quello che Alisa ascolta quando premi il microfono o in conversazione continua.</small></div><div><select id="au-in">${opt(ing, A.ingresso, "Predefinito del sistema")}</select></div></div>
      ${sli("guadagno", "Volume del microfono", 0.5, 3, 0.1, "Alza se Alisa ti sente poco, abbassa se il suono è saturo.", v => (+v).toFixed(1) + "×")}
      ${chk("soppressione", "Soppressione del rumore", "Il browser toglie fruscii, ventole e rumori di fondo costanti.")}
      ${chk("eco", "Cancellazione dell'eco", "Evita che Alisa senta la propria voce dagli altoparlanti. Spegnila con le cuffie.")}
      ${chk("agc", "Controllo automatico del volume", "Tiene il livello della voce uniforme anche se ti allontani o ti avvicini.")}
      ${chk("filtro", "Filtro anti-rumore avanzato", "Taglia ronzii e basse frequenze e silenzia tutto ciò che è sotto la soglia: utile con ventole, tastiere e ambienti rumorosi.")}
      ${sli("gate", "Soglia del filtro", 0.01, 0.15, 0.005, "Più alta = taglia di più. Se ti sente a scatti, abbassala.", v => (+v).toFixed(3))}
      ${sli("sensib", "Sensibilità alla voce", 0.02, 0.25, 0.01, "Livello da cui Alisa considera che stai parlando. Più basso = più sensibile.", v => (+v).toFixed(2))}
      ${sli("pausa", "Pausa per capire che hai finito", 0.6, 3, 0.1, "Secondi di silenzio dopo i quali invia la frase. Più lungo se fai pause mentre parli.", v => (+v).toFixed(1) + " s")}
      ${sli("max", "Durata massima di una frase", 8, 60, 1, "Dopo questi secondi invia comunque.", v => v + " s")}
      ${chk("chime", "Suono quando inizia l'ascolto", "Un breve segnale per sapere che Alisa ti sta ascoltando (si spegne da solo nelle chiamate con altre IA).")}
      <div class="au-az"><button class="pri" id="au-prova-in">🎙 Prova il microfono (4 secondi)</button></div><div class="au-liv"><i id="au-liv"></i></div><div class="au-e" id="au-e-in">Parla: la barra deve muoversi. Poi riascolti quello che ha sentito.</div></div>
    <div class="au-sec"><h5>🔊 Voce di Alisa (uscita)</h5>
      <div class="au-r"><div><label>Dispositivo</label><small>Dove esce la voce di Alisa. ${audioEl.setSinkId ? "" : "<b>Questo browser non permette di scegliere l'uscita.</b>"}</small></div><div><select id="au-out" ${audioEl.setSinkId ? "" : "disabled"}>${opt(usc, A.uscita, "Altoparlanti predefiniti")}</select></div></div>
      ${sli("volume", "Volume della voce", 0, 100, 1, "Solo la voce di Alisa, non il resto del sistema.", v => v + "%")}
      <div class="au-az"><button id="au-prova-out">🔔 Prova l'uscita</button></div><div class="au-e" id="au-e-out"></div></div>
    <div class="au-sec"><h5>🔌 Cavo audio virtuale (chiamate con altre IA)</h5>
      <div class="au-e ${cavoIn || cavoOut ? "ok" : ""}" id="au-cavo-s">${cavoIn || cavoOut ? `✓ Trovato: ${esc((cavoOut || cavoIn).label)}` : "Nessun cavo virtuale rilevato."}</div>
      <p class="avhelp" style="margin:6px 0">Un cavo virtuale porta la voce di Alisa dentro il microfono di un'altra app (e viceversa) senza altoparlanti né rumori. Sul computer serve un driver audio: Alisa non può crearlo da sola, ma qui lo rileva, lo prova e lo imposta. ${cavoIn || cavoOut ? "" : `Su Windows il più usato è <a href="https://vb-audio.com/Cable/" target="_blank" rel="noopener">VB-Cable</a> (gratuito, dal sito ufficiale); su Mac BlackHole. Dopo l'installazione riapri questa pagina.`}</p>
      <div class="au-az"><button id="au-cavo-prova" ${cavoIn && cavoOut ? "" : "disabled"}>▶ Prova il cavo (invia un bip e lo ascolta)</button><button id="au-cavo-usa" ${cavoOut ? "" : "disabled"}>Usa il cavo per la voce di Alisa</button></div><div class="au-liv"><i id="au-liv2"></i></div><div class="au-e" id="au-e-cavo"></div></div>
    <div class="au-sec" id="au-pc"><h5>🖥 Programma sul PC (parola «Hey Alisa»)</h5><div class="au-e" id="au-pc-e">Controllo…</div></div>
    <div class="au-az"><button id="au-reset">Ripristina i valori consigliati</button></div>`;
  const salva = () => { AUDIO.salva(); AUDIO.applica(); };
  c.querySelectorAll("[data-k]").forEach(i => { i.oninput = () => { AUDIO.cfg[i.dataset.k] = +i.value; i.nextElementSibling.textContent = ({ guadagno: v => (+v).toFixed(1) + "×", gate: v => (+v).toFixed(3), sensib: v => (+v).toFixed(2), pausa: v => (+v).toFixed(1) + " s", max: v => v + " s", volume: v => v + "%" })[i.dataset.k](i.value); salva(); }; });
  c.querySelectorAll("[data-b]").forEach(i => i.onchange = () => { AUDIO.cfg[i.dataset.b] = i.checked; salva(); });
  $("au-in").onchange = e => { AUDIO.cfg.ingresso = e.target.value; salva(); };
  const out = $("au-out"); out.onchange = e => { AUDIO.cfg.uscita = e.target.value; salva(); };
  const perm = $("au-perm"); if (perm) perm.onclick = async () => { try { (await navigator.mediaDevices.getUserMedia({ audio: true })).getTracks().forEach(t => t.stop()); } catch (_) {} impAudioPag(c); };
  $("au-reset").onclick = () => { AUDIO.cfg = { ...AUDIO.def }; salva(); impAudioPag(c); };
  $("au-prova-in").onclick = async () => { const e = $("au-e-in"), b = $("au-prova-in"); b.disabled = true; e.className = "au-e"; e.textContent = "Registro 4 secondi… parla.";
    try { const s = await navigator.mediaDevices.getUserMedia({ audio: AUDIO.vincoli(false) }), ac = new AudioContext(), an = ac.createAnalyser(), reg = AUDIO.elabora(s, ac, an), rec = new MediaRecorder(reg), pezzi = []; rec.ondataavailable = ev => ev.data.size && pezzi.push(ev.data); rec.start();
      const buf = new Uint8Array(256); let max = 0; const t0 = Date.now(); await new Promise(r => { const i = setInterval(() => { an.getByteTimeDomainData(buf); const v = Math.max(...buf.map(x => Math.abs(x - 128))) / 128; max = Math.max(max, v); $("au-liv").style.width = Math.min(100, v * 160) + "%"; if (Date.now() - t0 > 4000) { clearInterval(i); r(); } }, 50); });
      await new Promise(r => { rec.onstop = r; rec.stop(); }); clearInterval(ac.__gate); s.getTracks().forEach(t => t.stop()); ac.close();
      e.className = "au-e " + (max > AUDIO.cfg.sensib ? "ok" : "no"); e.textContent = max > AUDIO.cfg.sensib ? "✓ Ti sento. Ecco cosa ha registrato:" : "✗ Quasi niente: avvicinati, alza il volume del microfono o abbassa la sensibilità.";
      const a = new Audio(URL.createObjectURL(new Blob(pezzi, { type: rec.mimeType }))); if (a.setSinkId) await a.setSinkId(AUDIO.cfg.uscita || "").catch(() => {}); a.volume = AUDIO.cfg.volume / 100; a.play().catch(() => {}); }
    catch (err) { e.className = "au-e no"; e.textContent = "✗ " + (err.message || "Non riesco ad accedere al microfono."); } b.disabled = false; $("au-liv").style.width = "0"; };
  $("au-prova-out").onclick = async () => { const e = $("au-e-out"); try { const a = new Audio(auTono()); a.volume = AUDIO.cfg.volume / 100; if (a.setSinkId) await a.setSinkId(AUDIO.cfg.uscita || ""); await a.play(); e.className = "au-e ok"; e.textContent = "✓ Bip inviato a: " + ((out.options[out.selectedIndex] || {}).text || "uscita"); } catch (_) { e.className = "au-e no"; e.textContent = "✗ Non riesco a usare quell'uscita."; } };
  const usa = $("au-cavo-usa"); if (usa) usa.onclick = () => { AUDIO.cfg.uscita = cavoOut.deviceId; salva(); impAudioPag(c); };
  const prova = $("au-cavo-prova"); if (prova) prova.onclick = async () => { const e = $("au-e-cavo"); e.className = "au-e"; e.textContent = "Invio un bip sul cavo e lo ascolto dall'altra parte…"; prova.disabled = true;
    try { const s = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: { exact: cavoIn.deviceId }, echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); const a = new Audio(auTono(880)); await a.setSinkId(cavoOut.deviceId);
      const mis = auLivello(s, $("au-liv2"), 1800); setTimeout(() => a.play().catch(() => {}), 300); const m = await mis; s.getTracks().forEach(t => t.stop());
      e.className = "au-e " + (m > 0.03 ? "ok" : "no"); e.textContent = m > 0.03 ? "✓ Il cavo funziona: ciò che esce da «" + cavoOut.label + "» arriva a «" + cavoIn.label + "»." : "✗ Il bip non è arrivato: controlla che i due lati del cavo siano quelli giusti e che non siano muti."; }
    catch (err) { e.className = "au-e no"; e.textContent = "✗ " + (err.message || "Prova non riuscita."); } prova.disabled = false; };
  // programma sul PC: elenco dei dispositivi (se questo computer ha il riconoscimento vocale incluso)
  try { const r = await (await fetch("/api/audio/dispositivi?" + authQ() + adminQ())).json(), pe = $("au-pc-e");
    if (!r.ok) { pe.textContent = r.msg || "Il microfono del programma sul PC si sceglie sul PC stesso."; }
    else { pe.className = "au-pc"; pe.innerHTML = `Ingresso attuale: <b>${esc(r.ingresso_attuale || "predefinito")}</b> · Uscita attuale: <b>${esc(r.uscita_attuale || "predefinita")}</b><br><br><b>Ingressi</b><br>${r.ingressi.map(d => `${d.id}. ${esc(d.nome)}<button data-t="voce.microfono" data-v="${d.id}">Usa</button>`).join("<br>")}<br><br><b>Uscite</b><br>${r.uscite.map(d => `${d.id}. ${esc(d.nome)}<button data-t="voce.uscita" data-v="${d.id}">Usa</button>`).join("<br>")}<br><br><span style="color:var(--muted)">Si applica al prossimo riavvio di Alisa.</span>`;
      pe.querySelectorAll("button[data-t]").forEach(b => b.onclick = async () => { b.textContent = "…"; try { await fetch("/api/impostazioni?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ valori: { [b.dataset.t]: b.dataset.v }, segreti: {} }) }); b.textContent = "✓ Scelto"; } catch (_) { b.textContent = "Non riuscito"; } }); } }
  catch (_) { $("au-pc-e").textContent = "Il microfono del programma sul PC si sceglie sul PC stesso."; }
}
