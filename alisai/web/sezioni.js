/* ======================= Impostazioni: sezioni che si chiudono, si riordinano e si allargano =======================
   Ogni gruppo di opzioni (titolo + righe) si chiude con un clic sul titolo. Con «⇅ Riordina» compaiono ▲ ▼ ⠿ (sposta) e ↔ (larghezza piena / metà):
   le scelte si ricordano per ogni pagina. Caricato da index.html (usa $, IMP). Non tocca le opzioni: sposta solo i blocchi già disegnati. */
(function () {
  const GR = ".cfg-g, .imp-sott, .tk-p .grp", FINE = ".imp-az, #imp-riavvio";
  const css = document.createElement("style");
  css.textContent = `
  .pn-chiuso { display: none !important; } #imp-corpo .pn-gr { cursor: pointer; user-select: none; } #imp-corpo .pn-gr::after { content: " ▾"; opacity: .6; } #imp-corpo .pn-gr.pn-chiuso-h::after { content: " ▸"; }
  #imp-corpo.pn-griglia { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 18px; align-content: start; }
  #imp-corpo.pn-griglia > :not(.pn-sez), #imp-corpo.pn-griglia > .pn-sez { grid-column: 1 / -1; } #imp-corpo.pn-griglia > .pn-sez.pn-meta { grid-column: auto; min-width: 0; }
  .pn-sez { position: relative; } #imp-corpo.pn-riordina .pn-sez { outline: 1px dashed rgba(var(--c-rgb), .45); outline-offset: 3px; border-radius: 6px; margin-bottom: 8px; }
  .pn-ctl { display: none; float: right; gap: 3px; } #imp-corpo.pn-riordina .pn-ctl { display: inline-flex; } .pn-ctl button { background: rgba(var(--c-rgb), .12); border: 1px solid var(--line); color: var(--text); border-radius: 5px; cursor: pointer; font: 700 11px var(--mono); padding: 1px 6px; }
  .pn-ctl button:hover { border-color: var(--c); color: var(--c); } .pn-sez.pn-trascinato { opacity: .5; } .pn-riord-btn { margin-left: 10px; font: 600 11px var(--ui); }`;
  document.head.appendChild(css);

  const sez = () => (typeof IMP !== "undefined" && IMP.sez) || "";
  const leggi = k => { try { return JSON.parse(localStorage.getItem(k) || "{}"); } catch (_) { return {}; } };
  const scrivi = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
  let lavoro = false, riordina = false;

  function gruppo(h, chiuso) {   // titolo + righe fino al prossimo titolo
    let n = h.nextElementSibling; while (n) { n.classList.toggle("pn-chiuso", chiuso); n = n.nextElementSibling; }
    h.classList.toggle("pn-chiuso-h", chiuso);
  }
  function struttura() {
    const c = document.getElementById("imp-corpo"); if (!c || lavoro) return; lavoro = true;
    try {
      const S = sez(), ord = (leggi("pannelli_ordine")[S] || []), larg = leggi("pannelli_larghezze")[S] || {}, chius = leggi("pannelli_gruppi");
      // 1) avvolge ogni gruppo (titolo + righe fino al prossimo titolo o ai tasti finali) in un blocco
      if (!c.querySelector(":scope > .pn-sez")) {
        const figli = [...c.children], blocchi = []; let cur = null;
        for (const f of figli) {
          if (f.matches(FINE)) { cur = null; continue; }
          if (f.matches(GR)) { cur = document.createElement("div"); cur.className = "pn-sez"; f.dataset.g = f.textContent.trim().replace(/[▸▾⇅]/g, "").trim(); blocchi.push([cur, f]); cur.dataset.g = f.dataset.g; c.insertBefore(cur, f); cur.appendChild(f); continue; }
          if (cur) cur.appendChild(f);
        }
        for (const [b, h] of blocchi) {
          h.classList.add("pn-gr");
          const ctl = document.createElement("span"); ctl.className = "pn-ctl";
          ctl.innerHTML = '<button data-a="su" title="Sposta su">▲</button><button data-a="giu" title="Sposta giù">▼</button><button data-a="drag" title="Trascina">⠿</button><button data-a="larg" title="Larghezza piena / metà">↔</button>';
          h.appendChild(ctl);
        }
      }
      const blocchi = [...c.querySelectorAll(":scope > .pn-sez")]; if (!blocchi.length) return;
      // 2) ordine salvato
      const fine = c.querySelector(FINE);
      const perChiave = new Map(blocchi.map(b => [b.dataset.g, b]));
      const voluti = [...ord.filter(k => perChiave.has(k)), ...blocchi.map(b => b.dataset.g).filter(k => !ord.includes(k))];
      voluti.forEach(k => c.insertBefore(perChiave.get(k), fine || null));
      // 3) larghezze e chiusure
      const opzioni = typeof IMP !== "undefined" && IMP.dati && IMP.dati.sezioni.some(x => x.nome === S) && !IMP.q, primo = perChiave.get(voluti[0]);
      blocchi.forEach(b => { b.classList.toggle("pn-meta", larg[b.dataset.g] === "m"); const h = b.querySelector(GR), v = chius[S + "|" + b.dataset.g]; if (h) gruppo(h, v === undefined ? opzioni && b !== primo : !!v); });
      c.classList.toggle("pn-griglia", blocchi.some(b => b.classList.contains("pn-meta")));
      c.classList.toggle("pn-riordina", riordina);
      // 4) il tasto «Riordina» accanto al titolo della pagina
      const t = c.querySelector(":scope > h3");
      if (t && !t.querySelector(".pn-riord-btn")) { const b = document.createElement("button"); b.className = "btn sm pn-riord-btn"; b.textContent = riordina ? "✓ Fatto" : "⇅ Riordina"; b.onclick = ev => { ev.stopPropagation(); riordina = !riordina; if (window.pannelliSblocca) { if (riordina) pannelliSblocca(); else pannelliBlocca(); } struttura(); b.textContent = riordina ? "✓ Fatto" : "⇅ Riordina"; }; t.appendChild(b);
        const r = document.createElement("button"); r.className = "btn sm pn-riord-btn"; r.textContent = "Ripristina"; r.title = "Ordine, larghezze e gruppi chiusi di questa pagina tornano come prima"; r.onclick = ev => { ev.stopPropagation(); const o = leggi("pannelli_ordine"), l = leggi("pannelli_larghezze"), g = leggi("pannelli_gruppi"); delete o[S]; delete l[S]; Object.keys(g).forEach(k => k.startsWith(S + "|") && delete g[k]); scrivi("pannelli_ordine", o); scrivi("pannelli_larghezze", l); scrivi("pannelli_gruppi", g); if (typeof impCorpo === "function") impCorpo(); }; t.appendChild(r); }
    } finally { setTimeout(() => { lavoro = false; }, 0); }
  }
  function salvaOrdine() {
    const c = document.getElementById("imp-corpo"), o = leggi("pannelli_ordine"); o[sez()] = [...c.querySelectorAll(":scope > .pn-sez")].map(b => b.dataset.g); scrivi("pannelli_ordine", o);
  }

  document.addEventListener("click", ev => {
    const c = document.getElementById("imp-corpo"); if (!c || !ev.target.closest) return;
    const bt = ev.target.closest(".pn-ctl button");
    if (bt) {
      ev.stopPropagation(); const b = bt.closest(".pn-sez"), a = bt.dataset.a;
      if (a === "su" && b.previousElementSibling && b.previousElementSibling.classList.contains("pn-sez")) b.parentNode.insertBefore(b, b.previousElementSibling);
      if (a === "giu" && b.nextElementSibling && b.nextElementSibling.classList.contains("pn-sez")) b.parentNode.insertBefore(b.nextElementSibling, b);
      if (a === "larg") { const l = leggi("pannelli_larghezze"); l[sez()] = l[sez()] || {}; const m = !b.classList.contains("pn-meta"); b.classList.toggle("pn-meta", m); if (m) l[sez()][b.dataset.g] = "m"; else delete l[sez()][b.dataset.g]; scrivi("pannelli_larghezze", l); c.classList.toggle("pn-griglia", !!c.querySelector(".pn-sez.pn-meta")); }
      salvaOrdine(); return;
    }
    const h = ev.target.closest("#imp-corpo .pn-gr"); if (!h || riordina) return;
    const chiuso = !h.classList.contains("pn-chiuso-h"); gruppo(h, chiuso);
    const g = leggi("pannelli_gruppi"), k = sez() + "|" + h.closest(".pn-sez").dataset.g; g[k] = chiuso ? 1 : 0; scrivi("pannelli_gruppi", g);
  });
  // trascinamento con il mouse o il dito sul manico ⠿
  document.addEventListener("pointerdown", ev => {
    const m = ev.target.closest && ev.target.closest('.pn-ctl button[data-a="drag"]'); if (!m) return;
    ev.preventDefault(); const b = m.closest(".pn-sez"), c = b.parentNode; b.classList.add("pn-trascinato"); m.setPointerCapture(ev.pointerId);
    m.onpointermove = e => { const t = document.elementFromPoint(e.clientX, e.clientY), o = t && t.closest && t.closest("#imp-corpo > .pn-sez"); if (!o || o === b) return;
      const r = o.getBoundingClientRect(); c.insertBefore(b, e.clientY < r.top + r.height / 2 ? o : o.nextElementSibling); };
    m.onpointerup = () => { m.onpointermove = m.onpointerup = null; b.classList.remove("pn-trascinato"); salvaOrdine(); };
  });
  const osserva = () => { const c = document.getElementById("imp-corpo"); if (!c) return setTimeout(osserva, 1500);
    new MutationObserver(() => { if (!lavoro) { clearTimeout(osserva.t); osserva.t = setTimeout(struttura, 60); } }).observe(c, { childList: true }); };
  if (document.readyState === "complete") setTimeout(osserva, 1500); else window.addEventListener("load", () => setTimeout(osserva, 1500));
})();
