/* ======================= Impostazioni → Accesso da fuori (solo versione per un solo PC) =======================
   Raggiungere AlisAI dall'ufficio o dal telefono: Tailscale, link temporaneo Cloudflare, la tua VPN. Mostra l'indirizzo, la chiave nel link e un QR.
   Caricato da index.html (usa $, esc, authQ, adminQ, IMP, impDisegna). Backend: alisai/accesso.py, GET/POST /api/accesso. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .ac-g { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; margin: 8px 0 16px; }
  .ac-c { padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; background: rgba(var(--c-rgb), .05); font: 14px/1.45 var(--ui); cursor: pointer; text-align: left; color: var(--text); }
  .ac-c:hover { border-color: var(--c); } .ac-c.on { border-color: var(--ok); background: rgba(var(--c-rgb), .12); } .ac-c b { color: var(--c); font-size: 15px; }
  .ac-c .tag { float: right; font-size: 10px; letter-spacing: .06em; color: var(--ok); } .ac-c p { margin: 4px 0; } .ac-c .si { color: var(--ok); } .ac-c .no { color: var(--warn); }
  .ac-stato { padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 10px 0; display: grid; gap: 8px; }
  .ac-stato.ok { border-color: var(--ok); } .ac-url { font: 600 15px var(--mono); word-break: break-all; user-select: all; }
  .ac-qr { background: #fff; padding: 8px; border-radius: 10px; width: 170px; height: 170px; } .ac-qr svg { width: 100%; height: 100%; display: block; }
  .ac-az { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; } .ac-av { padding: 10px 12px; border: 1px solid var(--warn); border-radius: 10px; font: 13px/1.45 var(--ui); margin: 6px 0; }`;
  document.head.appendChild(css);
  let timer = null;

  window.impAccessoPag = async function (c) {
    clearTimeout(timer);
    const q = "?" + authQ() + adminQ();
    const post = body => fetch("/api/accesso" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(r => r.json());
    let d;
    try { const r = await fetch("/api/accesso" + q); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { c.innerHTML = '<h3>Accesso da fuori</h3><div class="avhelp">Questa pagina c\'è solo nella versione di AlisAI per un solo PC.</div>'; return; }
    const ts = d.tailscale || {}, cur = d.sistemi.find(s => s.id === d.scelto) || d.sistemi[0], avvio = d.fase === "avvio" || d.fase === "scarico cloudflared";
    const stato = d.scelto === "nessuno" ? `<div class="ac-stato"><b>Spento</b><span>AlisAI si apre solo su questo PC. Scegli sotto un sistema per raggiungerla da fuori.</span></div>` :
      avvio ? `<div class="ac-stato"><b>Attivo tra un attimo…</b><span>${esc(d.fase)}</span></div>` :
      d.attivo ? `<div class="ac-stato ok"><b>✓ Attivo: ${esc(cur.nome)}</b>
        <div>Indirizzo: <span class="ac-url">${esc(d.url)}</span></div>
        <div class="ac-az"><button class="btn ok sm" id="ac-copia">Copia il link con la chiave</button><button class="btn sm" id="ac-ferma">Ferma</button></div>
        ${d.qr ? `<div>Apri dal telefono: inquadra il codice.</div><div class="ac-qr">${d.qr}</div>` : ""}
        <div class="avhelp">⚠ Il link contiene la <b>chiave di accesso</b>: chi lo ha entra in AlisAI. Non condividerlo in pubblico. Dopo il primo accesso il browser se la ricorda.</div></div>` :
      `<div class="ac-stato"><b>Non ancora attivo</b><span>${esc(d.errore || "In attesa.")}</span>
        <div class="ac-az"><button class="btn ok sm" id="ac-riprova">Riprova</button></div></div>`;
    const extra = d.scelto === "tailscale" && !ts.connesso ? `<div class="ac-av">${ts.installato ? "Tailscale è installato ma non è collegato: aprilo, accedi al tuo account e premi «Riprova»." : "Tailscale non è installato su questo PC: scaricalo da <b>tailscale.com/download</b>, accedi (account gratuito) e premi «Riprova». Sul telefono o sul PC dell'ufficio installa Tailscale e accedi con lo stesso account."}</div>` :
      d.scelto === "vpn" ? `<div class="ac-av">Con la tua VPN: collegati alla VPN e apri <b>http://${esc(d.ip_lan)}:${d.porta}/</b> (poi inserisci la chiave: la trovi nel file <code>dati\\token.txt</code>). ${d.host === "0.0.0.0" || d.host === "::" ? "AlisAI sta già ascoltando sulla rete di casa." : "<b>Serve riavviare AlisAI</b> perché ascolti sulla rete di casa: Windows ti chiederà di consentirlo (scegli «Reti private»). <button class=\"btn ok sm\" id=\"ac-riav\">Riavvia ora</button>"}</div>` : "";
    c.innerHTML = `<h3>Accesso da fuori</h3><div class="avhelp">Lascia il PC acceso a casa e raggiungi AlisAI dall'ufficio o dal telefono. Scegli un sistema: ognuno dice cosa ottieni e a cosa rinunci. In ogni caso serve la chiave di accesso. Il sistema scelto riparte da solo con AlisAI.</div>${stato}${extra}
      <div class="cfg-g">SISTEMA</div><div class="ac-g">${d.sistemi.map(s => `<button class="ac-c ${s.id === d.scelto ? "on" : ""}" data-s="${s.id}">${s.id === d.scelto ? '<span class="tag">IN USO</span>' : s.consigliato ? '<span class="tag">CONSIGLIATO</span>' : ""}<b>${esc(s.nome)}</b><p>${esc(s.txt)}</p><p><span class="si">✔</span> ${esc(s.pro)}</p><p><span class="no">✖</span> ${esc(s.contro)}</p></button>`).join("")}</div>`;
    c.querySelectorAll("[data-s]").forEach(b => b.onclick = async () => { if (b.dataset.s === d.scelto) return; await post({ azione: "scegli", sistema: b.dataset.s }); impAccessoPag(c); });
    const sc = $("ac-copia"); if (sc) sc.onclick = async () => { try { await navigator.clipboard.writeText(d.link); sc.textContent = "Copiato ✓"; } catch (_) { prompt("Copia il link:", d.link); } };
    const fe = $("ac-ferma"); if (fe) fe.onclick = async () => { await post({ azione: "scegli", sistema: "nessuno" }); impAccessoPag(c); };
    const rp = $("ac-riprova"); if (rp) rp.onclick = async () => { await post({ azione: "scegli", sistema: d.scelto }); impAccessoPag(c); };
    const rv = $("ac-riav"); if (rv) rv.onclick = async () => { rv.disabled = true; rv.textContent = "Riavvio…"; try { await fetch("/api/riavvia" + q, { method: "POST" }); } catch (_) {} setTimeout(() => location.reload(), 9000); };
    if (avvio) timer = setTimeout(() => { if (IMP.sez === "Accesso da fuori" && c.isConnected) impAccessoPag(c); }, 1500);
  };
})();
