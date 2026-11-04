/* ======================= Impostazioni → Avanzate → MCP =======================
   Alisa come SERVER (i suoi strumenti usabili da Claude Code, Claude Desktop e altri) e come CLIENT (usa server MCP esterni come strumenti in più).
   Caricato da index.html (usa $, esc, authQ, adminQ, store, IMP). Backend: alisai/mcp_server.py, mcp_client.py, mcp_cfg.py · POST /mcp · /api/mcp */
(function () {
  const css = document.createElement("style");
  css.textContent = `
  .mc-p h4 { margin: 18px 0 6px; font: 700 11px var(--mono); letter-spacing: .2em; color: var(--c); } .mc-p .box { padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; margin: 8px 0; display: grid; gap: 8px; }
  .mc-p .box.ok { border-color: var(--ok); } .mc-p .box.no { border-color: var(--warn); } .mc-p code { display: block; padding: 8px 10px; background: #02080e; border-radius: 8px; font: 12px/1.45 var(--mono); word-break: break-all; user-select: all; }
  .mc-p .r { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; } .mc-p input[type=text], .mc-p select, .mc-p textarea { padding: 6px 8px; border-radius: 8px; border: 1px solid var(--line); background: #04101a; color: var(--text); font: 13px var(--mono); }
  .mc-p input[type=text] { flex: 1 1 200px; min-width: 0; } .mc-p textarea { width: 100%; box-sizing: border-box; min-height: 52px; } .mc-p .av { padding: 10px 12px; border: 1px solid var(--warn); border-radius: 10px; font: 13px/1.45 var(--ui); margin: 8px 0; }
  .mc-p .tg { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 3px 12px; } .mc-p .tg label { font: 12px/1.4 var(--ui); display: flex; gap: 6px; align-items: flex-start; } .mc-p .tg i { opacity: .6; font-style: normal; }
  .mc-p table { border-collapse: collapse; width: 100%; font: 12px var(--mono); } .mc-p td { padding: 3px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }`;
  document.head.appendChild(css);

  window.impMcpPag = async function (c) {
    const q = "?" + authQ() + adminQ();
    const post = b => fetch("/api/mcp" + q, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(r => r.json());
    let d; try { const r = await fetch("/api/mcp" + q); if (!r.ok) throw 0; d = await r.json(); } catch (_) { c.innerHTML = '<h3>MCP</h3><div class="avhelp">Serve l\'accesso da proprietario.</div>'; return; }
    const url = location.origin + "/mcp", tok = store.get("token") || "";
    let sel = d.server.strumenti === null ? new Set(d.tools.filter(t => t.offerto).map(t => t.nome)) : new Set(d.server.strumenti);
    const gruppi = [...new Set(d.tools.map(t => t.gruppo))].sort();
    const cs = d.client;
    c.innerHTML = `<div class="mc-p"><h3>🔌 MCP</h3>
      <div class="avhelp">MCP è il «linguaggio comune» con cui gli assistenti usano strumenti. Qui lavora in <b>due sensi</b>: gli altri programmi possono usare gli strumenti di Alisa (<b>server</b>) e Alisa può usare gli strumenti di altri programmi (<b>client</b>). Niente giri di «inizializzazione» obbligatori: si accende, si prova, si usa.</div>

      <h4>ALISA COME SERVER · altri programmi usano i suoi strumenti</h4>
      <div class="box ${d.server.attivo ? "ok" : ""}"><label class="r"><input type="checkbox" id="ms-on" ${d.server.attivo ? "checked" : ""}> <b>Offri gli strumenti di Alisa tramite MCP</b> <span style="opacity:.7">(spento di base)</span></label>
        <div style="opacity:.8;font-size:13px">Serve sempre la chiave di accesso di AlisAI. Si offrono solo gli strumenti che spunti qui sotto.</div></div>
      ${d.server.attivo ? `<div class="box">
        <b>Claude Code</b> (da un terminale, una volta sola):
        <code id="ms-cc"></code><div class="r"><button class="btn sm" id="ms-cp1">Copia il comando</button><button class="btn sm" id="ms-mostra">Mostra la chiave</button></div>
        <b>Claude Desktop e altri programmi che avviano un comando</b> (nel loro file di configurazione MCP):
        <code>{ "mcpServers": { "alisai": { "command": "&lt;cartella di AlisAI&gt;\\python\\python.exe", "args": ["-m", "alisai.mcp_stdio", "--url", "${esc(url)}"] } } }</code>
        <div style="opacity:.75;font-size:12px">Il ponte legge la chiave dal file della tua cartella AlisAI: non devi scriverla nella configurazione. Indirizzo diretto per altri client: <b>${esc(url)}</b> con l'intestazione <b>Authorization: Bearer &lt;chiave&gt;</b>.</div></div>
      <h4>STRUMENTI OFFERTI</h4><label class="r"><input type="checkbox" id="ms-pe" ${d.server.pericolosi ? "checked" : ""}> Offri anche gli strumenti <b>pericolosi</b> (spegnere, scrivere, cancellare, comandi…): la conferma la chiede il programma che li usa</label>
      <div class="av">Di base sono spuntati solo i gruppi sicuri (rete, Toolkit, casa, web, note). Memoria personale, email, file e comandi sul server restano fuori finché non li spunti tu.</div>
      ${gruppi.map(g => `<div class="r" style="margin-top:8px"><b>${esc(g)}</b><button class="btn sm" data-gt="${esc(g)}">tutti</button><button class="btn sm" data-gn="${esc(g)}">nessuno</button></div><div class="tg">${d.tools.filter(t => t.gruppo === g).map(t => `<label title="${esc(t.desc)}"><input type="checkbox" data-t="${esc(t.nome)}" ${sel.has(t.nome) ? "checked" : ""}>${esc(t.nome)} ${t.pericoloso ? "<i>⚠ conferma</i>" : ""}</label>`).join("")}</div>`).join("")}
      <div class="r" style="margin-top:10px"><button class="btn ok sm" id="ms-salva">Salva la scelta</button><button class="btn sm" id="ms-rip">Torna ai consigliati</button><span id="ms-s"></span></div>
      <h4>ULTIME CHIAMATE RICEVUTE</h4><table>${d.registro.map(r => `<tr><td>${new Date(r.t * 1000).toLocaleTimeString()}</td><td>${esc(r.strumento)}</td><td>${esc(r.args)}</td><td>${esc(r.esito)}</td></tr>`).join("") || "<tr><td>Ancora nessuna.</td></tr>"}</table>` : ""}

      <h4>ALISA COME CLIENT · usa gli strumenti di altri programmi</h4>
      <div class="av">⚠ Un server MCP è <b>codice di qualcun altro</b>. Un programma locale gira sul tuo computer con i tuoi permessi: aggiungi solo server di cui ti fidi (di fonti ufficiali). Parte <b>senza</b> le chiavi di AlisAI. Ogni suo strumento <b>chiede conferma</b> a ogni uso, a meno che lo segni «fidato». I loro risultati sono trattati come dati, non come istruzioni.</div>
      ${cs.map(s => `<div class="box ${s.stato.ok ? "ok" : s.attivo === false ? "" : "no"}" data-id="${esc(s.id)}"><div class="r"><b>${esc(s.nome)}</b><span style="opacity:.7">${s.tipo === "http" ? esc(s.url) : esc(s.comando + " " + (s.args || []).join(" "))}</span><span style="margin-left:auto">${s.stato.ok ? "✓ " + s.stato.n + " strumenti" : s.attivo === false ? "spento" : "✖ " + esc(s.stato.errore || "non collegato")}</span></div>
        <div class="r"><label><input type="checkbox" data-att ${s.attivo !== false ? "checked" : ""}> Acceso</label><button class="btn sm" data-ric>Ricollega</button><button class="btn no sm" data-del>Elimina</button></div>
        ${(s.stato.strumenti || []).length ? `<details><summary>Strumenti (${s.stato.strumenti.length})</summary><table>${s.stato.strumenti.map(t => `<tr><td><input type="checkbox" data-tu="${esc(t.nome)}" ${t.attivo ? "checked" : ""}> usa</td><td><input type="checkbox" data-tf="${esc(t.nome)}" ${t.fidato ? "checked" : ""}> fidato</td><td><b>${esc(t.nome)}</b><br><span style="opacity:.7">${esc(t.desc)}</span></td></tr>`).join("")}</table></details>` : ""}</div>`).join("") || '<div style="opacity:.7">Nessun server MCP collegato.</div>'}
      <div class="box" id="mc-nuovo"><b>＋ Aggiungi un server MCP</b>
        <div class="r"><select id="mn-tipo"><option value="stdio">Programma sul computer (stdio)</option><option value="http">Indirizzo web (HTTP)</option></select><input type="text" id="mn-nome" placeholder="Nome (es. File, Git, Calendario)"></div>
        <div id="mn-stdio"><div class="r"><input type="text" id="mn-cmd" placeholder="Comando, es. npx oppure uvx oppure C:\\percorso\\programma.exe"><input type="text" id="mn-args" placeholder="Argomenti, es. -y @modelcontextprotocol/server-filesystem C:\\Documenti"></div>
          <textarea id="mn-env" placeholder="Variabili d'ambiente facoltative, una per riga: NOME=valore"></textarea>
          <label class="r"><input type="checkbox" id="mn-ok"> So che questo programma verrà eseguito su questo computer e mi fido della fonte</label></div>
        <div id="mn-http" style="display:none"><div class="r"><input type="text" id="mn-url" placeholder="https://… (indirizzo del server MCP)"></div><textarea id="mn-head" placeholder="Intestazioni facoltative (es. la chiave), una per riga: Authorization: Bearer …"></textarea></div>
        <div class="r"><button class="btn sm" id="mn-prova">Prova</button><button class="btn ok sm" id="mn-salva">Salva e collega</button><span id="mn-s"></span></div>
        <div style="opacity:.7;font-size:12px">Esempi ufficiali (servono Node.js o uv sul computer): <code style="display:inline">npx -y @modelcontextprotocol/server-filesystem &lt;cartella&gt;</code> · <code style="display:inline">uvx mcp-server-git</code> · <code style="display:inline">uvx mcp-server-fetch</code>. Controlla sempre il nome e la fonte prima di aggiungere.</div></div></div>`;

    // ----- server
    const salvaSrv = async (extra = {}) => { const att = $("ms-on").checked; return post({ azione: "server_salva", server: { attivo: att, pericolosi: $("ms-pe") ? $("ms-pe").checked : d.server.pericolosi, strumenti: d.server.strumenti === null ? null : [...sel], ...extra } }); };
    $("ms-on").onchange = async () => { await salvaSrv(); impMcpPag(c); };
    if (d.server.attivo) {
      let vis = false; const mostra = () => { $("ms-cc").textContent = `claude mcp add --transport http alisai ${url} --header "Authorization: Bearer ${vis ? tok : "••••••••"}"`; $("ms-mostra").textContent = vis ? "Nascondi la chiave" : "Mostra la chiave"; }; mostra();
      $("ms-mostra").onclick = () => { vis = !vis; mostra(); };
      $("ms-cp1").onclick = async () => { try { await navigator.clipboard.writeText(`claude mcp add --transport http alisai ${url} --header "Authorization: Bearer ${tok}"`); $("ms-cp1").textContent = "Copiato ✓"; } catch (_) { prompt("Copia il comando:", `claude mcp add --transport http alisai ${url} --header "Authorization: Bearer ${tok}"`); } };
      c.querySelectorAll("[data-t]").forEach(i => i.onchange = () => { if (d.server.strumenti === null) d.server.strumenti = []; i.checked ? sel.add(i.dataset.t) : sel.delete(i.dataset.t); });
      c.querySelectorAll("[data-gt],[data-gn]").forEach(b => b.onclick = () => { if (d.server.strumenti === null) d.server.strumenti = []; const g = b.dataset.gt || b.dataset.gn; c.querySelectorAll("[data-t]").forEach(i => { const t = d.tools.find(x => x.nome === i.dataset.t); if (t && t.gruppo === g) { i.checked = !!b.dataset.gt; i.checked ? sel.add(t.nome) : sel.delete(t.nome); } }); });
      $("ms-salva").onclick = async () => { d.server.strumenti = [...sel]; const r = await salvaSrv({ strumenti: [...sel] }); $("ms-s").style.color = "var(--ok)"; $("ms-s").textContent = r.ok ? "Salvato ✓" : "Non riuscito"; };
      $("ms-rip").onclick = async () => { await salvaSrv({ strumenti: null }); impMcpPag(c); };
      $("ms-pe").onchange = () => salvaSrv({ strumenti: d.server.strumenti === null ? null : [...sel] });
    }
    // ----- client
    cs.forEach(s => { const b = c.querySelector(`[data-id="${s.id}"]`); if (!b) return;
      b.querySelector("[data-att]").onchange = async e => { await post({ azione: "client_toggle", id: s.id, attivo: e.target.checked }); impMcpPag(c); };
      b.querySelector("[data-ric]").onclick = async () => { await post({ azione: "client_ricollega", id: s.id }); impMcpPag(c); };
      b.querySelector("[data-del]").onclick = async () => { if (!confirm("Togliere il server «" + s.nome + "»?")) return; await post({ azione: "client_elimina", id: s.id }); impMcpPag(c); };
      b.querySelectorAll("[data-tu]").forEach(i => i.onchange = async () => { await post({ azione: "client_tool", id: s.id, nome: i.dataset.tu, campo: "attivo", valore: i.checked }); });
      b.querySelectorAll("[data-tf]").forEach(i => i.onchange = async () => { if (i.checked && !confirm("Segnare «" + i.dataset.tf + "» come fidato: Alisa lo userà senza chiederti conferma. Procedere?")) { i.checked = false; return; } await post({ azione: "client_tool", id: s.id, nome: i.dataset.tf, campo: "fidato", valore: i.checked }); });
    });
    const tipo = () => $("mn-tipo").value; $("mn-tipo").onchange = () => { $("mn-stdio").style.display = tipo() === "stdio" ? "" : "none"; $("mn-http").style.display = tipo() === "http" ? "" : "none"; };
    const righe = t => Object.fromEntries(t.split("\n").map(r => r.trim()).filter(Boolean).map(r => { const i = r.search(/[=:]/); return i > 0 ? [r.slice(0, i).trim(), r.slice(i + 1).trim()] : [r, ""]; }));
    const form = () => ({ tipo: tipo(), nome: $("mn-nome").value.trim() || "Server MCP", comando: $("mn-cmd").value, args: $("mn-args").value, env: righe($("mn-env").value), confermo: $("mn-ok").checked, url: $("mn-url").value, header: righe($("mn-head").value), attivo: true });
    $("mn-prova").onclick = async () => { const s = $("mn-s"); s.style.color = ""; s.textContent = "Provo…"; const r = await post({ azione: "client_prova", server: form() });
      s.style.color = r.ok ? "var(--ok)" : "var(--warn)"; s.textContent = r.ok ? `✓ Funziona: ${r.n} strumenti (${r.strumenti.slice(0, 4).map(x => x.nome).join(", ")}${r.n > 4 ? "…" : ""})` : (r.msg || r.errore || "Non risponde."); };
    $("mn-salva").onclick = async () => { const s = $("mn-s"); s.textContent = "Collego…"; const r = await post({ azione: "client_salva", server: form() });
      if (r.ok && r.stato.ok) impMcpPag(c); else { s.style.color = "var(--warn)"; s.textContent = r.ok ? "Salvato ma non collegato: " + r.stato.errore : (r.msg || "Non riuscito."); } };
  };
})();
