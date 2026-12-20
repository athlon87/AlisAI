/* ======================= Suite: il negozio dei programmi (Impostazioni → Suite e scrivania) =======================
   Programmi per lavorare da scaricare e usare: PDF, lavagna, attività, codice… Girano sul server di casa, si aprono in una scheda.
   Caricato da index.html (usa $, esc, authQ, adminQ, adminBox, impApri, IMP). Backend: alisai/suite.py, GET/POST /api/suite (solo proprietario). */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .su-g { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 270px), 1fr)); gap: 10px; margin: 6px 0 16px; }
  .su-c { display: flex; flex-direction: column; gap: 6px; padding: 14px; border: 1px solid var(--line); border-radius: 12px; background: rgba(var(--c-rgb), .05); font: 14px/1.45 var(--ui); min-width: 0; }
  .su-c.on { border-color: var(--ok); }
  .su-h { display: flex; align-items: center; gap: 10px; } .su-h > i { font: normal 26px/1 var(--ui); flex: none; width: 32px; text-align: center; } .su-h > div { flex: 1 1 auto; min-width: 0; overflow-wrap: anywhere; }
  .su-h b { display: block; font-size: 15px; } .su-h small { color: var(--muted); font-size: 12px; }
  .su-st { flex: none; font-size: 12px; color: var(--muted); } .su-c.on .su-st { color: var(--ok); }
  .su-no { font-size: 12.5px; color: var(--muted); } .su-er { font-size: 13px; color: var(--warn, #e0a030); overflow-wrap: anywhere; }
  .su-az { margin-top: auto; padding-top: 6px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; } .su-az .btn { min-height: 34px; } .su-az a.btn { text-decoration: none; display: inline-flex; align-items: center; }
  .su-bar { height: 6px; border-radius: 3px; background: rgba(127,127,127,.25); overflow: hidden; flex: 1 1 110px; } .su-bar i { display: block; height: 100%; background: var(--c); transition: width .4s; }
  .su-pw { font: 13px var(--mono); user-select: all; overflow-wrap: anywhere; }`;
  document.head.appendChild(css);
  const peso = mb => mb >= 1000 ? (mb / 1000).toFixed(1).replace(".", ",") + " GB" : mb + " MB";

  const casa = () => /^(localhost|\[.*\]|[\d.]+|[^.]+|.+\.(local|lan|home|internal|ts\.net))$/i.test(location.hostname);   // fuori casa, col nome pubblico, le porte dei programmi non si raggiungono (ed è giusto così)
  const link = window.suiteUrl = (ip, porta, https) => `${https ? "https" : "http"}://${ip || location.hostname}:${porta}/`;

  /* L'indirizzo con cui questo dispositivo raggiunge un programma: lo stesso della pagina se il programma risponde anche lì (così il browser si ricorda l'accesso), se no quello di casa o di Tailscale. */
  const tail = h => /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./.test(h) || /\.ts\.net$/i.test(h);
  const scegli = l => { const h = location.hostname; if (!l || !l.length) return ""; if (l.includes("*") || l.includes(h) || /\.ts\.net$/i.test(h) && l.some(tail)) return h; return l.find(i => tail(i) === tail(h)) || l[0]; };
  const numerico = x => [...(x.indirizzi || []), x.indirizzo].filter(i => /^[\d.]+$/.test(i || "")).sort((a, b) => (tail(b) === tail(location.hostname)) - (tail(a) === tail(location.hostname)))[0];   // per chi rifiuta i nomi
  window.suiteDove = x => { const h = x.numero && !/^[\d.]+$/.test(location.hostname) && numerico(x) || scegli(x.indirizzi); let via = x.via || "/"; if (x.url) { if (!h) return x.url; const u = new URL(x.url); via = u.pathname + u.hash; } return link(h || x.indirizzo, +x.porta, x.https).slice(0, -1) + via; };
  window.suiteTail = tail;

  window.impSuitePag = c => SuiteVista(c, { viva: () => IMP.sez === "Suite" && !IMP.q, riapri: () => impApri("Suite") });

  /* o.viva(): la vista è ancora quella mostrata · o.gruppo: una categoria sola · o.apri(programma): come si apre (senza: scheda del browser) · o.letto(dati) */
  window.SuiteVista = async function (c, o) {
    clearTimeout(c._suT); const rifai = () => SuiteVista(c, o);
    const q = "?" + authQ() + adminQ();
    const post = async body => { try { const r = await fetch("/api/suite" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); return await r.json(); } catch (_) { return { ok: false, errore: "Alisa non risponde: riprova." }; } };
    let d;
    try { const r = await fetch("/api/suite" + q); if (r.status === 401) return adminBox(c, "Suite", o.riapri); if (!r.ok) throw 0; d = await r.json(); }
    catch (_) { if (c.isConnected && o.viva()) c.innerHTML = '<h3>Suite</h3><div class="avhelp">Non riesco a leggere i programmi del server. Riapri la pagina tra poco.</div>'; return; }
    if (!c.isConnected || !o.viva()) return;   // nel frattempo si è passati ad altro
    if (!d.disponibile) { c.innerHTML = '<h3>Suite</h3><div class="avhelp">I programmi della Suite girano su un server di casa con Docker. Su questo computer Alisa funziona da sola, quindi qui non si possono installare.</div>'; return; }
    if (o.letto) o.letto(d);
    const occupato = d.pacchetti.some(x => x.fase);
    const carta = x => {
      const stato = x.acceso ? "● acceso" : x.installato ? "○ spento" : "";
      const tasto = (a, t, cl) => `<button class="btn ${cl} sm" data-a="${a}" data-id="${esc(x.id)}" ${occupato ? "disabled" : ""}>${t}</button>`;
      const az = x.fase ? `<div class="su-bar"><i style="width:${+x.pct}%"></i></div><span>${esc(x.fase)}…</span>` :
        !x.installato ? tasto("installa", "Scarica · " + peso(x.mb), "ok") :
        (x.acceso ? `<a class="btn ok sm" data-ap="${esc(x.id)}" href="${esc(link("", +x.porta, x.https))}" target="_blank" rel="noopener noreferrer">Apri</a>` + tasto("spegni", "Spegni", "") : tasto("accendi", "Accendi", "ok")) +
        (x.password ? `<button class="btn sm" data-pw="${esc(x.id)}">Password</button>` : "") + tasto("togli", "Togli", "no");
      return `<div class="su-c ${x.acceso ? "on" : ""}"><div class="su-h"><i>${window.suiteIcona ? suiteIcona(x) : x.icona}</i><div><b>${esc(x.nome)}</b><small>${esc(x.programma)} · ${esc(x.versione)}</small></div><span class="su-st">${stato}</span></div>
        <div>${esc(x.txt)}</div>${x.nota ? `<div class="su-no">${esc(x.nota)}</div>` : ""}${x.errore ? `<div class="su-er">Non riuscito: ${esc(x.errore)}</div>` : ""}<div class="su-pw" data-pwd="${esc(x.id)}"></div><div class="su-az">${az}</div></div>`;
    };
    const gruppi = [...new Set(d.pacchetti.map(x => x.gruppo))].filter(g => !o.gruppo || g === o.gruppo), lib = d.libero || {};
    c.innerHTML = `<h3>Suite</h3><div class="avhelp">Programmi per lavorare, da scaricare quando ti servono. Girano sul tuo server e i dati restano in casa. Liberi adesso: <b>${(lib.ram_mb / 1024).toFixed(1).replace(".", ",")} GB</b> di memoria e <b>${+lib.disco_gb} GB</b> di disco.</div>
      ${casa() ? "" : '<div class="su-er" style="margin:8px 0">Sei collegato da fuori casa: i programmi si aprono solo dalla rete di casa.</div>'}
      ${gruppi.map(g => `<div class="cfg-g">${esc(g.toUpperCase())}</div><div class="su-g">${d.pacchetti.filter(x => x.gruppo === g).map(carta).join("")}</div>`).join("")}
      ${d.presenti.length && (!o.gruppo || o.gruppo === "Già sul server") ? `<div class="cfg-g">GIÀ SUL TUO SERVER</div><div class="su-g">${d.presenti.map((x, i) => `<div class="su-c"><div class="su-h"><i>${window.suiteIcona ? suiteIcona(x) : x.icona}</i><div><b>${esc(x.nome)}</b><small>${esc(x.errore === "spento" ? "Adesso è spento" : x.txt)}</small></div><a class="btn sm" style="text-decoration:none" data-ap="p${i}" href="${esc(suiteDove(x))}" target="_blank" rel="noopener noreferrer">Apri</a></div></div>`).join("")}</div>` : ""}`;
    c.querySelectorAll("[data-a]").forEach(b => b.onclick = async () => {
      const a = b.dataset.a, x = d.pacchetti.find(p => p.id === b.dataset.id);
      if (a === "togli" && !confirm(`Togliere «${x.nome}»? I tuoi dati restano sul server: se lo scarichi di nuovo li ritrovi.`)) return;
      c.querySelectorAll("[data-a]").forEach(t => t.disabled = true);
      const r = await post({ azione: a, id: x.id }); if (!r.ok) alert(r.errore || "Non riuscito.");
      rifai(); });
    if (o.apri) c.querySelectorAll("[data-ap]").forEach(a => a.onclick = ev => { const x = d.pacchetti.find(p => p.id === a.dataset.ap) || d.presenti[+a.dataset.ap.slice(1)]; if (x) { ev.preventDefault(); o.apri(x); } });
    c.querySelectorAll("[data-pw]").forEach(b => b.onclick = async () => {
      const el = c.querySelector(`[data-pwd="${b.dataset.pw}"]`); if (el.textContent) { el.textContent = ""; return; }
      const r = await post({ azione: "password", id: b.dataset.pw }); el.textContent = r.ok ? r.password : r.errore || "Non riuscito."; });
    if (occupato) c._suT = setTimeout(() => { if (o.viva() && c.isConnected) rifai(); }, 2000);
  };
})();
