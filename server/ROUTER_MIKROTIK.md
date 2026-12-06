# Menu «Rete» del bot Telegram: collegare il router MikroTik (solo lettura)

Il menu 🌐 *Rete di casa* (anche `/rete`) legge dal router: internet, uptime e carico, traffico, dispositivi collegati, dispositivi nuovi, raggiungibilità di stampante/tado e di AdGuard, accessi falliti.
Funziona solo per la chat del proprietario e **non può cambiare niente**: il programma ha una lista bianca di sei richieste e l'utente sul router non ha i permessi di scrittura né di riavvio.

Il programma parla con l'API web (REST, HTTPS) di RouterOS. Non serve installare pacchetti.

## 1. Sul router (Winbox → New Terminal)
Le password le scrivi tu, mai in chat. L'indirizzo del server è `192.168.1.10`.

```text
/user group add name=bot-lettura policy=read,test,rest-api
/certificate add name=rest-cert common-name=192.168.1.1 subject-alt-name=IP:192.168.1.1 key-usage=tls-server days-valid=1825
/certificate sign rest-cert
/ip service set www-ssl certificate=rest-cert address=192.168.1.10/32 disabled=no tls-version=only-1.2
/user add name=bot-alisa group=bot-lettura address=192.168.1.10/32 password="SCRIVI-QUI-UNA-PASSWORD-LUNGA"
```

Controlla che il gruppo **non** abbia `write`, `reboot`, `policy`, `sensitive`, `password`, `ssh`, `winbox`, `ftp`, `telnet`:

```text
/user group print where name=bot-lettura
```

L'impronta SHA-256 del certificato (serve al passo 2):

```text
/certificate print detail where name=rest-cert
```

Copia il valore di `fingerprint` (64 caratteri esadecimali).

Il servizio web è raggiungibile solo dal server. Per toglierlo: `/ip service set www-ssl disabled=yes`.

## 2. In AlisAI (Account → MikroTik)
- **Indirizzo del router:** `https://192.168.1.1`
- **Utente:** `bot-alisa`
- **Password:** quella del passo 1
- **Impronta:** il `fingerprint` del certificato
- **Cosa controllare:** per esempio `Stampante HP=192.168.50.150; Bridge tado=192.168.50.155; AdGuard=192.168.1.53`. Se hai una rete IoT separata, scrivi l'inizio dei suoi indirizzi nel campo «iot_prefisso» (per esempio `192.168.50.`): quelli compaiono in «Rete IoT», gli altri in «AdGuard (DNS)».

Se l'impronta manca, il primo tocco del menu dice quale certificato vede il programma: **confrontala con quella del router prima di salvarla**. Se l'impronta non coincide, il programma non parla col router.

## Cosa può fare il programma (lista bianca)
| Voce | Richiesta al router |
|---|---|
| Internet | `GET interface/pppoe-client`, `POST ping` verso 1.1.1.1 |
| Uptime e carico | `GET system/resource` |
| Traffico | `GET interface/pppoe-client`, `POST interface/monitor-traffic` (solo la connessione verso internet) |
| Dispositivi, Dispositivi nuovi | `GET ip/dhcp-server/lease?status=bound` |
| Rete IoT, AdGuard | `POST ping` solo verso gli indirizzi di casa del campo «Cosa controllare» |
| Accessi falliti | `GET log`, e dai messaggi escono solo utente, indirizzo, servizio e ora degli accessi falliti |

Non escono mai log completi, script, esportazioni né password. Gli avvisi automatici del router (nuovo dispositivo, internet tornato…) restano sul router: il menu risponde solo a richiesta.
