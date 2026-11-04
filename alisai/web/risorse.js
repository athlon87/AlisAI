/* ======================= Impostazioni → Cervello e modelli → Computer di casa =======================
   Altri PC di casa con Ollama che aiutano AlisAI (carichi bilanciati, o tutti insieme in Ultra Istinto). Solo rete privata.
   Caricato da index.html (usa $, esc, authQ, adminQ, IMP). Backend: alisai/risorse_casa.py, GET/POST /api/risorse. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .rc-c { padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 10px 0; display: grid; gap: 8px; background: rgba(var(--c-rgb), .05); }
  .rc-c.ok { border-color: var(--ok); } .rc-c.no { border-color: var(--warn); }
  .rc-r { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; } .rc-r input, .rc-r select { flex: 1 1 180px; min-width: 0; }
  .rc-m { font: 13px/1.45 var(--ui); } .rc-av { padding: 10px 12px; border: 1px solid var(--warn); border-radius: 10px; font: 13px/1.45 var(--ui); margin: 8px 0; }`;
  document.head.appendChild(css);

  window.impRisorsePag = async function (c) {
    const q = "?" + authQ() + adminQ();
    const post = body => fetch("/api/risorse" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
    let d;
    try { const r = await fetch("/api/risorse" + q); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { c.innerHTML = '<h3>Computer di casa</h3><div class="avhelp">Non riesco a leggere questa pagina (serve l\'accesso da proprietario).</div>'; return; }
    let lista = d.risorse.map(x => ({ ...x, _modelli: [] }));
    const salva = async () => {
      const r = await post({ azione: "salva", risorse: lista.map(({ id, nome, url, modello, tier, attivo }) => ({ id, nome, url, modello, tier, attivo })) });
      if (!r.ok) { alert(r.msg || "Non sono riuscita a salvare."); return false; }
      return true;
    };
    const disegna = () => {
      c.innerHTML = `<h3>Computer di casa</h3>
      <div class="avhelp">Hai un altro computer in casa con una buona scheda video? Aggiungilo qui: AlisAI userà <b>anche lui</b> per rispondere. Se uno è occupato la richiesta va all'altro (i carichi si bilanciano) e con <b>Ultra Istinto</b> lavorano tutti insieme. Se un computer si spegne viene saltato da solo.</div>
      <div class="rc-av">⚠ <b>Solo computer tuoi, nella tua rete di casa</b> (indirizzi come 192.168…): le domande, con il contesto della conversazione, passano da lì. Su quel computer deve esserci <b>Ollama</b> con almeno un modello, in ascolto sulla rete: imposta <code>OLLAMA_HOST = 0.0.0.0</code>, riavvia Ollama e consenti la porta 11434 nel firewall di Windows (solo «Reti private»). Ollama non ha password: non aprire quella porta su internet.</div>
      ${lista.map((x, i) => `<div class="rc-c ${x.risponde === true ? "ok" : x.risponde === false ? "no" : ""}" data-i="${i}">
        <div class="rc-r"><input class="rc-nome" placeholder="Nome (es. PC di Anna)" value="${esc(x.nome || "")}"><input class="rc-url" placeholder="Indirizzo, es. 192.168.1.20" value="${esc(x.url || "")}"><button class="btn sm rc-prova">Prova</button></div>
        <div class="rc-r"><select class="rc-mod">${(x._modelli.length ? x._modelli.map(m => m.nome) : (x.modello ? [x.modello] : [])).map(n => `<option ${n === x.modello ? "selected" : ""}>${esc(n)}</option>`).join("") || '<option value="">(premi «Prova» per scegliere il modello)</option>'}</select>
          <select class="rc-tier"><option value="grande" ${x.tier !== "piccolo" ? "selected" : ""}>Scheda potente (per le domande difficili)</option><option value="piccolo" ${x.tier === "piccolo" ? "selected" : ""}>Computer modesto (per le cose semplici)</option></select></div>
        <div class="rc-r"><label><input type="checkbox" class="rc-att" ${x.attivo !== false ? "checked" : ""}> Usalo</label><button class="btn sm rc-del">Togli</button>
          <span class="rc-m">${x.risponde === true ? "✓ risponde adesso" : x.risponde === false ? "✖ non risponde adesso (spento, o Ollama/modello non pronto)" : ""}</span></div>
        <div class="rc-m rc-esito"></div></div>`).join("")}
      <div class="rc-r"><button class="btn sm" id="rc-nuovo" ${lista.length >= 6 ? "disabled" : ""}>+ Aggiungi un computer</button><button class="btn ok sm" id="rc-salva">Salva</button><span class="rc-m" id="rc-s"></span></div>`;
      const leggi = () => c.querySelectorAll(".rc-c").forEach(el => { const x = lista[+el.dataset.i];
        x.nome = el.querySelector(".rc-nome").value.trim(); x.url = el.querySelector(".rc-url").value.trim(); x.modello = el.querySelector(".rc-mod").value || "";
        x.tier = el.querySelector(".rc-tier").value; x.attivo = el.querySelector(".rc-att").checked; });
      c.querySelectorAll(".rc-prova").forEach(b => b.onclick = async () => { leggi(); const el = b.closest(".rc-c"), x = lista[+el.dataset.i], es = el.querySelector(".rc-esito");
        es.textContent = "Provo…"; const r = await post({ azione: "prova", url: x.url });
        es.textContent = r.msg; es.style.color = r.ok ? "var(--ok)" : "var(--warn)";
        if (r.ok) { x._modelli = r.modelli; x.url = r.url; if (!x.modello || !r.modelli.some(m => m.nome === x.modello)) x.modello = r.modelli[0].nome;
          const sel = el.querySelector(".rc-mod"); sel.innerHTML = r.modelli.map(m => `<option value="${esc(m.nome)}" ${m.nome === x.modello ? "selected" : ""}>${esc(m.nome)} (${m.gb} GB)</option>`).join(""); el.querySelector(".rc-url").value = r.url; } });
      c.querySelectorAll(".rc-del").forEach(b => b.onclick = () => { leggi(); lista.splice(+b.closest(".rc-c").dataset.i, 1); disegna(); });
      $("rc-nuovo").onclick = () => { leggi(); lista.push({ nome: "", url: "", modello: "", tier: "grande", attivo: true, _modelli: [] }); disegna(); };
      $("rc-salva").onclick = async () => { leggi(); const s = $("rc-s");
        if (lista.some(x => x.url && !x.modello)) { s.style.color = "var(--warn)"; s.textContent = "Premi «Prova» su ogni computer per scegliere il modello."; return; }
        lista = lista.filter(x => x.url); s.textContent = "Salvo…"; if (await salva()) { s.style.color = "var(--ok)"; s.textContent = "Salvato ✓ (vale subito)"; setTimeout(() => IMP.sez === "Computer di casa" && c.isConnected && impRisorsePag(c), 1200); } else s.textContent = ""; };
    };
    disegna();
  };
})();
