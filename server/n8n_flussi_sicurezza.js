// Crea i flussi di sorveglianza per n8n. Si esegue DENTRO il contenitore n8n (vedi server/N8N.md):
// legge l'esportazione dei flussi, riprende l'intestazione col token da un flusso esistente senza stamparla e scrive i nuovi flussi.
// Uso: node n8n_flussi_sicurezza.js <flussi_esportati.json> <uscita.json>
const fs = require("fs");
const [entrata, uscita] = process.argv.slice(2);

const esistenti = JSON.parse(fs.readFileSync(entrata, "utf8"));
const conToken = esistenti.flatMap((f) => f.nodes).find((n) => n.name === "Avviso grave");
if (!conToken) throw new Error("manca il nodo «Avviso grave» da cui riprendere l'intestazione");

const GUARDIA = String.raw`// Porte che in rete di casa devono restare chiuse. Se una risponde, qualcuno ha aperto un servizio o cambiato la configurazione.
const DA_CONTROLLARE = [
  ["router", "192.168.1.1", [21, 23, 80, 443, 2000, 8080, 8728, 8729]],
  ["server", "192.168.1.10", [21, 23, 25, 2049, 2375, 2376, 3001, 3010, 3306, 3389, 5000, 5432, 6379, 8080, 8081, 8123, 8222, 9000, 9443]],
];
const CHIUSA = new Set(["ECONNREFUSED", "EHOSTUNREACH", "ENETUNREACH"]);
const aperte = [];
for (const [nome, ip, porte] of DA_CONTROLLARE) {
  for (const porta of porte) {
    try {
      await this.helpers.httpRequest({ url: "http://" + ip + ":" + porta + "/", timeout: 3000, ignoreHttpStatusCodes: true });
      aperte.push(nome + " " + porta);
    } catch (e) {
      const codice = e.code || (e.cause && e.cause.code) || "";
      if (!CHIUSA.has(codice)) aperte.push(nome + " " + porta);
    }
  }
}
if (!aperte.length) return [];
return [{ json: {
  titolo: "Guardia porte",
  testo: "Porte che dovrebbero essere chiuse e ora rispondono: " + aperte.join(", ") + ". Se non le hai aperte tu, controlla router e contenitori.",
  gravita: "attenzione",
  chiave: "porte-" + aperte.join("-").replace(/ /g, "_"),
  ripeti_h: 24,
} }];`;

const BOLLETTINI = String.raw`// Bollettini pubblici: solo letture verso GitHub e MikroTik, nessun dato di casa in uscita.
// Avvisa una volta sola per ogni bollettino alto o critico nuovo e per ogni nuova RouterOS stabile.
const PROGETTI = { "n8n": "n8n-io/n8n", "Vaultwarden": "dani-garcia/vaultwarden", "Immich": "immich-app/immich", "Home Assistant": "home-assistant/core", "AdGuard Home": "AdguardTeam/AdGuardHome" };
const st = $getWorkflowStaticData("global");
const primaVolta = !st.visti;
const visti = new Set(st.visti || []);
const nuovi = [];
const falliti = [];
for (const [nome, repo] of Object.entries(PROGETTI)) {
  try {
    const elenco = await this.helpers.httpRequest({ url: "https://api.github.com/repos/" + repo + "/security-advisories?per_page=30", json: true, timeout: 20000, headers: { "User-Agent": "alisai-n8n", Accept: "application/vnd.github+json" } });
    for (const a of elenco) {
      if (visti.has(a.ghsa_id)) continue;
      visti.add(a.ghsa_id);
      if (["high", "critical"].includes(a.severity)) {
        const corretta = ((a.vulnerabilities || [])[0] || {}).patched_versions;
        nuovi.push(nome + " (" + a.severity + "): " + String(a.summary).slice(0, 110) + (corretta ? ". Corretta in " + corretta : "") + " [" + a.ghsa_id + "]");
      }
    }
  } catch (e) { falliti.push(nome); }
}
let routeros = st.routeros;
try {
  const riga = await this.helpers.httpRequest({ url: "https://upgrade.mikrotik.com/routeros/NEWESTa7.stable", timeout: 20000, headers: { "User-Agent": "alisai-n8n" } });
  routeros = String(riga).trim().split(/\s+/)[0];
} catch (e) { falliti.push("RouterOS"); }
const cambiataRouteros = !primaVolta && routeros && routeros !== st.routeros;
st.visti = [...visti].slice(-500);
st.routeros = routeros;
st.falliti = falliti.length ? (st.falliti || 0) + 1 : 0;

const uscite = [];
if (primaVolta) {
  uscite.push({ titolo: "Bollettini di sicurezza", testo: "Controllo attivo su " + Object.keys(PROGETTI).join(", ") + " e RouterOS (ultima stabile " + routeros + "). Da ora avviso solo per le novità.", gravita: "info", chiave: "bollettini-avvio", ripeti_h: 0 });
} else {
  if (nuovi.length) uscite.push({ titolo: "Bollettini di sicurezza", testo: "Nuovi: " + nuovi.slice(0, 6).join(" | ") + ". Controlla se la versione installata è già corretta.", gravita: "attenzione", chiave: "bollettini-" + nuovi.length + "-" + visti.size, ripeti_h: 0 });
  if (cambiataRouteros) uscite.push({ titolo: "RouterOS", testo: "Nuova versione stabile: " + routeros + ". Prima di aggiornare fai un backup del router.", gravita: "info", chiave: "routeros-" + routeros, ripeti_h: 0 });
  if (st.falliti === 3) uscite.push({ titolo: "Bollettini di sicurezza", testo: "Da tre controlli non riesco a leggere: " + falliti.join(", ") + ".", gravita: "info", chiave: "bollettini-falliti", ripeti_h: 24 });
}
return uscite.map((json) => ({ json }));`;

function flusso(id, nome, percorso, regola, etichetta, codice) {
  const avviso = {
    ...conToken,
    id: id + "-avviso",
    name: "Avvisa AlisAI",
    position: [720, 200],
    parameters: { ...conToken.parameters, sendBody: true, specifyBody: "json", contentType: "json", jsonBody: "={{ JSON.stringify($json) }}", bodyParameters: undefined },
  };
  return {
    id, name: nome, active: false, settings: { executionOrder: "v1", saveDataSuccessExecution: "none" }, pinData: {}, versionId: id + "-v1",
    nodes: [
      { id: id + "-orario", name: etichetta, type: "n8n-nodes-base.scheduleTrigger", typeVersion: 1.2, position: [240, 120], parameters: { rule: { interval: [regola] } } },
      { id: id + "-prova", name: "Lancio a mano", type: "n8n-nodes-base.webhook", typeVersion: 2, position: [240, 300], webhookId: percorso, parameters: { httpMethod: "POST", path: percorso, responseMode: "onReceived", options: {} } },
      { id: id + "-controllo", name: "Controlla", type: "n8n-nodes-base.code", typeVersion: 2, position: [480, 200], parameters: { jsCode: codice } },
      avviso,
    ],
    connections: {
      [etichetta]: { main: [[{ node: "Controlla", type: "main", index: 0 }]] },
      "Lancio a mano": { main: [[{ node: "Controlla", type: "main", index: 0 }]] },
      Controlla: { main: [[{ node: "Avvisa AlisAI", type: "main", index: 0 }]] },
    },
  };
}

fs.writeFileSync(uscita, JSON.stringify([
  flusso("AlisAIGuardiaPrt", "AlisAI - Guardia porte", "alisai-guardia-porte", { field: "hours", hoursInterval: 1 }, "Ogni ora", GUARDIA),
  flusso("AlisAIBollettini", "AlisAI - Bollettini di sicurezza", "alisai-bollettini", { field: "days", daysInterval: 1, triggerAtHour: 8, triggerAtMinute: 30 }, "Ogni mattina", BOLLETTINI),
]));
console.log("flussi scritti");
