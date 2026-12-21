/* ======================= Impostazioni → Collega un telefono =======================
   Un tasto, un QR usa e getta da inquadrare con l'app (o con la fotocamera). Nel QR non ci sono chiavi.
   Caricato da index.html (usa $, esc, store, authQ, adminQ). Backend: alisai/collega.py, POST /api/collega/crea. */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .cl-az { display: flex; gap: 10px; flex-wrap: wrap; margin: 14px 0; } .cl-qr { background: #fff; padding: 10px; border-radius: 12px; width: 260px; max-width: 100%; box-sizing: border-box; }
  .cl-qr svg { width: 100%; height: auto; display: block; } .cl-cod { font: 600 24px var(--mono); letter-spacing: .12em; margin: 12px 0 4px; user-select: all; }`;
  document.head.appendChild(css);
  let timer = null;
  // dove porta «Inquadra il codice»: nell'app apre il suo lettore, nel browser la pagina per scrivere il codice
  window.collegaDove = () => store.get("app") ? "https://localhost/#qr" : "/collega";
  window.impCollegaPag = function (c) {
    clearInterval(timer);
    c.innerHTML = `<h3>Collega un telefono</h3><div class="avhelp">Scegli di chi è il telefono, poi inquadra il codice con l'app AlisAI. Sul telefono deve essere acceso Tailscale.</div>
      <div class="cl-az"><button class="btn ok" id="cl-mio">È il mio telefono</button><button class="btn" id="cl-altro">È di un'altra persona</button></div><div id="cl-out" role="status"></div>`;
    const out = $("cl-out");
    const crea = async (proprietario, nome, indirizzo) => {
      clearInterval(timer); let d;
      try { const r = await fetch("/api/collega/crea?" + authQ() + adminQ(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ utente: nome, proprietario, indirizzo: indirizzo || location.origin }) }); if (!r.ok) throw 0; d = await r.json(); }
      catch (_) { out.innerHTML = '<div class="avhelp">Non riesco a creare il codice: riprova.</div>'; return; }
      if (!d.ok) { const i = prompt("Con quale indirizzo si apre AlisAI da fuori? È quello di Tailscale e finisce con .ts.net", indirizzo || "https://"); if (i && i !== indirizzo) return crea(proprietario, nome, i); out.innerHTML = '<div class="avhelp">Serve l\'indirizzo di Tailscale, che finisce con <b>.ts.net</b>.</div>'; return; }
      const fine = Date.now() + d.minuti * 60000;
      out.innerHTML = `<div class="cl-qr">${d.qr}</div><div class="cl-cod">${d.codice.slice(0, 4)}-${d.codice.slice(4)}</div><div class="avhelp">${proprietario ? "Con questo codice si entra da <b>proprietario</b>, con accesso completo: non mostrarlo ad altri." : `Con questo codice entra <b>${esc(nome)}</b>.`} Vale una volta sola, ancora per <span id="cl-t"></span>.<br>Indirizzo: ${esc(d.indirizzo)}</div>`;
      { const g = out.querySelector(".cl-qr svg"); if (g && !g.hasAttribute("viewBox")) g.setAttribute("viewBox", `0 0 ${parseFloat(g.getAttribute("width"))} ${parseFloat(g.getAttribute("height"))}`); }   // senza, il disegno non si ingrandisce col riquadro
      const batti = () => { const s = Math.round((fine - Date.now()) / 1000), t = $("cl-t"); if (!t) return clearInterval(timer); if (s <= 0) { clearInterval(timer); out.innerHTML = '<div class="avhelp">Codice scaduto: creane un altro.</div>'; return; } t.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
      batti(); timer = setInterval(batti, 1000);
    };
    $("cl-mio").onclick = () => crea(true, store.get("utente") || "");
    $("cl-altro").onclick = () => { const n = (prompt("Come si chiama l'altra persona? Se il telefono è tuo, annulla e scegli «È il mio telefono».") || "").trim(); if (n) crea(false, n); };
  };
})();
