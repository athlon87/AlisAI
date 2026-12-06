## Cosa cambia e perché


## Come l'ho provato
- [ ] `server\controlla.ps1` senza errori
- [ ] `python -m unittest discover -s tests -p "test_*.py"` senza errori
- [ ] Ho aggiunto o aggiornato le prove in `tests/`
- [ ] Ho provato la modalità **mini** dell'interfaccia (se tocco pannelli, sezioni o CSS)

## Sicurezza e privacy
- [ ] Nessuna chiave, token, indirizzo privato, nome o dato di persone reali nel diff, nei test o negli screenshot
- [ ] Testo che arriva da fuori inserito con `textContent` o `esc()`
- [ ] Nessun comando di shell costruito con testo non fidato; richieste verso URL esterni con i controlli SSRF
- [ ] Se esce qualcosa dal computer, è spento di base e scritto nel README
- [ ] Gli strumenti che cambiano il PC o la casa chiedono conferma

## Licenza
- [ ] Il codice è mio (o ho il diritto di inviarlo) e può essere distribuito con la licenza del progetto
