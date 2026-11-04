/* ======================= Impostazioni → Componenti (solo versione per un solo PC) =======================
   Cosa si può aggiungere o togliere (voci, ricerca nei documenti, Discord…), con peso, cosa si ottiene e cosa si perde.
   Caricato da index.html (usa $, esc, authQ, adminQ, IMP, impDisegna). Backend: alisai/componenti.py, GET/POST /api/componenti. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .cp-g { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 10px; margin: 8px 0 16px; }
  .cp-c { padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; background: rgba(var(--c-rgb), .05); font: 14px/1.45 var(--ui); }
  .cp-c.on { border-color: var(--ok); } .cp-c b { color: var(--c); font-size: 15px; } .cp-c small { display: block; color: var(--muted); font-size: 12px; margin: 2px 0 6px; }
  .cp-c .si { color: var(--ok); } .cp-c .no { color: var(--warn); } .cp-c p { margin: 4px 0; }
  .cp-c .tag { float: right; font-size: 10px; letter-spacing: .08em; color: var(--ok); } .cp-c .tag.w { color: var(--warn); }
  .cp-c .az { margin-top: 8px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .cp-bar { height: 6px; border-radius: 3px; background: rgba(255,255,255,.1); overflow: hidden; flex: 1 1 120px; min-width: 100px; } .cp-bar i { display: block; height: 100%; background: var(--c); transition: width .4s; }
  .cp-riavvia { margin: 8px 0; padding: 10px 12px; border: 1px solid var(--warn); border-radius: 10px; font: 14px var(--ui); }`;
  document.head.appendChild(css);
  const gb = mb => mb >= 1000 ? (mb / 1000).toFixed(1).replace(".", ",") + " GB" : mb + " MB";
  let timer = null, daRiavviare = false;

  window.impComponentiPag = async function (c) {
    clearTimeout(timer);
    const q = "?" + authQ() + adminQ();
    const post = body => fetch("/api/componenti" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
    let d;
    try { const r = await fetch("/api/componenti" + q); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { c.innerHTML = '<h3>Componenti</h3><div class="avhelp">Questa pagina c\'è solo nella versione di AlisAI per un solo PC.</div>'; return; }
    const lista = d.componenti, inCorso = x => x.fase && !["errore", "pronto"].includes(x.fase) && !x.installato || (x.fase && x.fase.startsWith("rimuovo"));
    const gruppi = [...new Set(lista.map(x => x.gruppo))];
    c.innerHTML = `<h3>Componenti</h3><div class="avhelp">Qui scegli cosa aggiungere o togliere ad AlisAI. Ogni voce dice <b>cosa ottieni</b> e <b>cosa perdi se non la prendi</b>. Spazio libero sul disco: <b>${d.disco_libero_gb} GB</b>. I file scaricati vengono controllati prima dell'uso. Dopo un cambiamento riavvia AlisAI per usarlo.</div>
      ${daRiavviare ? '<div class="cp-riavvia">↻ Per usare le novità riavvia AlisAI. <button class="btn ok sm" id="cp-riav">Riavvia ora</button></div>' : ""}
      ${gruppi.map(g => `<div class="cfg-g">${esc(g.toUpperCase())}</div><div class="cp-g">` + lista.filter(x => x.gruppo === g).map(x => {
        const prog = inCorso(x), err = x.fase === "errore";
        const tag = x.installato ? '<span class="tag">INSTALLATO</span>' : err ? '<span class="tag w">NON RIUSCITO</span>' : x.consigliato ? '<span class="tag">CONSIGLIATO</span>' : "";
        const az = prog ? `<div class="cp-bar"><i style="width:${x.pct}%"></i></div><span>${esc(x.fase)} ${x.pct}%</span>` :
          x.modello_ollama ? `<button class="btn sm" data-md="1">Vai a Modelli</button>` :
          x.installato ? `<button class="btn no sm" data-a="rimuovi" data-id="${x.id}">Rimuovi</button>` : `<button class="btn ok sm" data-a="installa" data-id="${x.id}">Scarica · ${gb(x.mb)}</button>`;
        return `<div class="cp-c ${x.installato ? "on" : ""}">${tag}<b>${esc(x.nome)}</b><small>${gb(x.mb)}</small><p>${esc(x.txt)}</p>
          <p><span class="si">✔ Se lo prendi:</span> ${esc(x.se_si)}</p><p><span class="no">✖ Se non lo prendi:</span> ${esc(x.se_no)}</p>${x.avviso ? `<p style="font-size:13px;opacity:.9">ℹ ${x.avviso}</p>` : ""}${err && x.errore ? `<p class="no">${esc(x.errore)}</p>` : ""}<div class="az">${az}</div></div>`; }).join("") + `</div>`).join("")}`;
    c.querySelectorAll("[data-a]").forEach(b => b.onclick = async () => {
      if (b.dataset.a === "rimuovi" && !confirm("Togliere questo componente? I file scaricati vengono cancellati (si possono riscaricare).")) return;
      const r = await post({ azione: b.dataset.a, id: b.dataset.id });
      if (r.ok === false) alert(r.errore || "Non riuscito."); else daRiavviare = true;
      impComponentiPag(c); });
    c.querySelectorAll("[data-md]").forEach(b => b.onclick = () => { IMP.sez = "Modelli"; impDisegna(); });
    const ri = $("cp-riav"); if (ri) ri.onclick = async () => { ri.disabled = true; ri.textContent = "Riavvio…"; try { await fetch("/api/riavvia" + q, { method: "POST" }); } catch (_) {}
      setTimeout(() => location.reload(), 8000); };
    if (lista.some(inCorso)) timer = setTimeout(() => { if (IMP.sez === "Componenti" && c.isConnected) impComponentiPag(c); }, 1500);
  };
})();
