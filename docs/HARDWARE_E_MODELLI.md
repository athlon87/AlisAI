# Hardware e modelli consigliati — AlisAI 1.5b

Generato dal codice (`alisai/autoconfig.py`, `alisai/modelli.py`): la scansione del sistema (wizard e Impostazioni → Cervello e modelli → Auto-configura) usa gli stessi dati. Valori indicativi (modelli in quantizzazione Q4 dalla libreria ufficiale Ollama); i modelli «NUOVI» non sono ancora provati a fondo con gli strumenti di Alisa.

## Come sceglie

- Il modello deve stare **intero** nella memoria della scheda (VRAM) con 2-4 GB liberi per il contesto: fuori dalla scheda diventa 10-20 volte più lento.
- Senza scheda dedicata (grafica integrata, solo processore) conta la RAM: circa il 45% è utilizzabile e si scelgono modelli piccoli.
- Mac con Apple Silicon: la memoria è unificata (circa il 75% della RAM lavora come VRAM).
- Il contesto (quanto testo ricorda) si adatta alla memoria che avanza dopo il modello.

## Classi e piano consigliato

| Memoria utile | Classe | Modello | Peso | Contesto | Ragionamento | Whisper |
|---|---|---|---|---|---|---|
| da 0 GB | Essenziale (poca memoria) | `qwen3:1.7b` | 1.4 GB | 4096 | no | base |
| da 3.5 GB | Leggera | `qwen3:4b-instruct` | 2.6 GB | 8192 | no | base |
| da 7 GB | Equilibrata | `qwen3:8b` | 5.2 GB | 8192 | sì | small |
| da 11.5 GB | Potente | `qwen3:14b` | 9.3 GB | 16384 | sì | small |
| da 23 GB | Molto potente | `qwen3:30b` | 19.0 GB | 16384 | sì | medium |
| da 31 GB | Eccellente | `qwen3:32b` | 20.0 GB | 32768 | sì | medium |

## Schede video

| Famiglia | Scheda | VRAM | Banda | Piano consigliato |
|---|---|---|---|---|
| NVIDIA GeForce | GeForce RTX 5090 | 32 GB | 1792 GB/s | qwen3:32b · ctx 32768 |
| NVIDIA GeForce | GeForce RTX 5080 | 16 GB | 960 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 5070 Ti | 16 GB | 896 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 5070 | 12 GB | 672 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 5060 Ti 16 GB | 16 GB | 448 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 5060 Ti 8 GB | 8 GB | 448 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 5060 | 8 GB | 448 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 5050 | 8 GB | 320 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 4090 | 24 GB | 1008 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 4080 Super | 16 GB | 736 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 4080 | 16 GB | 717 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 4070 Ti Super | 16 GB | 672 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 4070 Ti | 12 GB | 504 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 4070 Super | 12 GB | 504 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 4070 | 12 GB | 504 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 4060 Ti 16 GB | 16 GB | 288 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 4060 Ti 8 GB | 8 GB | 288 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 4060 | 8 GB | 272 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3090 Ti | 24 GB | 1008 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 3090 | 24 GB | 936 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA GeForce | GeForce RTX 3080 Ti | 12 GB | 912 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3080 12 GB | 12 GB | 912 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3080 10 GB | 10 GB | 760 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3070 Ti | 8 GB | 608 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3070 | 8 GB | 448 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3060 Ti | 8 GB | 448 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3060 12 GB | 12 GB | 360 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3060 8 GB | 8 GB | 240 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 3050 | 8 GB | 224 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 2080 Ti | 11 GB | 616 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 2080 | 8 GB | 448 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 2070 | 8 GB | 448 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 2060 12 GB | 12 GB | 336 GB/s | qwen3:14b · ctx 8192 |
| NVIDIA GeForce | GeForce RTX 2060 6 GB | 6 GB | 336 GB/s | qwen3:4b-instruct · ctx 8192 |
| NVIDIA GeForce | GeForce GTX 1660 | 6 GB | 192 GB/s | qwen3:4b-instruct · ctx 8192 |
| NVIDIA GeForce | GeForce GTX 1650 | 4 GB | 128 GB/s | qwen3:4b-instruct · ctx 4096 |
| NVIDIA GeForce | GeForce GTX 1080 Ti | 11 GB | 484 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce GTX 1080 | 8 GB | 320 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce GTX 1070 | 8 GB | 256 GB/s | qwen3:8b · ctx 8192 |
| NVIDIA GeForce | GeForce GTX 1060 6 GB | 6 GB | 192 GB/s | qwen3:4b-instruct · ctx 8192 |
| NVIDIA GeForce | GeForce GTX 1050 Ti | 4 GB | 112 GB/s | qwen3:4b-instruct · ctx 4096 |
| NVIDIA GeForce | GeForce GTX 1050 | 2 GB | 112 GB/s | qwen3:4b-instruct · ctx 8192 |
| NVIDIA server | Tesla V100 16 GB | 16 GB | 900 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA server | Tesla V100 32 GB | 32 GB | 900 GB/s | qwen3:32b · ctx 32768 |
| NVIDIA server | Tesla P100 16 GB | 16 GB | 732 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA server | Tesla P40 24 GB | 24 GB | 346 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA server | Tesla T4 16 GB | 16 GB | 320 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA server | A100 40 GB | 40 GB | 1555 GB/s | qwen3:32b · ctx 32768 |
| NVIDIA server | A100 80 GB | 80 GB | 2039 GB/s | qwen3:32b · ctx 32768 |
| NVIDIA server | L4 24 GB | 24 GB | 300 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA server | A10 24 GB | 24 GB | 600 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA server | RTX A4000 16 GB | 16 GB | 448 GB/s | qwen3:14b · ctx 16384 |
| NVIDIA server | RTX A5000 24 GB | 24 GB | 768 GB/s | qwen3:30b · ctx 16384 |
| NVIDIA server | RTX A6000 48 GB | 48 GB | 768 GB/s | qwen3:32b · ctx 32768 |
| NVIDIA server | L40S 48 GB | 48 GB | 864 GB/s | qwen3:32b · ctx 32768 |
| AMD Radeon | Radeon RX 7900 XTX | 24 GB | 960 GB/s | qwen3:30b · ctx 16384 |
| AMD Radeon | Radeon RX 7900 XT | 20 GB | 800 GB/s | qwen3:14b · ctx 16384 |
| AMD Radeon | Radeon RX 9070 XT | 16 GB | 640 GB/s | qwen3:14b · ctx 16384 |
| AMD Radeon | Radeon RX 9070 | 16 GB | 640 GB/s | qwen3:14b · ctx 16384 |
| AMD Radeon | Radeon RX 7800 XT | 16 GB | 624 GB/s | qwen3:14b · ctx 16384 |
| AMD Radeon | Radeon RX 7700 XT | 12 GB | 432 GB/s | qwen3:14b · ctx 8192 |
| AMD Radeon | Radeon RX 7600 | 8 GB | 288 GB/s | qwen3:8b · ctx 8192 |
| AMD Radeon | Radeon RX 6900 XT | 16 GB | 512 GB/s | qwen3:14b · ctx 16384 |
| AMD Radeon | Radeon RX 6800 XT | 16 GB | 512 GB/s | qwen3:14b · ctx 16384 |
| AMD Radeon | Radeon RX 6700 XT | 12 GB | 384 GB/s | qwen3:14b · ctx 8192 |
| Intel Arc | Arc A770 16 GB | 16 GB | 560 GB/s | qwen3:14b · ctx 16384 |
| Intel Arc | Arc A750 | 8 GB | 512 GB/s | qwen3:8b · ctx 8192 |
| Intel Arc | Arc B580 | 12 GB | 456 GB/s | qwen3:14b · ctx 8192 |
| Intel Arc | Arc B570 | 10 GB | 380 GB/s | qwen3:8b · ctx 8192 |

Senza scheda dedicata: RAM 4 GB → `qwen3:1.7b`; RAM 8-32 GB → `qwen3:4b-instruct` (processore).

AMD: servono ROCm o Vulkan e non tutte le schede sono supportate da Ollama. Intel Arc: driver aggiornati o OpenVINO (vedi sezione NPU/Arc).

## Modelli del catalogo

| Modello | Peso | Tipo | Origine | Nota |
|---|---|---|---|---|
| `qwen3:1.7b` | 1.4 GB | veloce | Alibaba (Cina) | Piccolissimo: risponde in un lampo anche sulla CPU, ma capisce poco. Per comandi semplici. |
| `qwen3:4b-instruct` | 2.5 GB | veloce | Alibaba (Cina) | Veloce e preciso con gli strumenti, non ragiona a voce alta. Ideale per la 1050 Ti e per lo Xeon. |
| `llama3.2:3b` | 2.0 GB | veloce | Meta (USA) | Leggero e scorrevole nella conversazione; con gli strumenti è meno sicuro di Qwen. |
| `qwen3:8b` | 5.2 GB | intelligente | Alibaba (Cina) | Buon equilibrio: ragiona, usa bene gli strumenti. Perfetto per la 4070 Ti. |
| `qwen3:8b-q4_K_M` | 5.0 GB | intelligente | Alibaba (Cina) | Lo stesso modello compresso in modo esplicito (Q4): leggermente più piccolo e veloce, qualità quasi uguale. |
| `qwen3:14b` | 9.3 GB | intelligente | Alibaba (Cina) | La scelta migliore per la 4070 Ti (12 GB): ragiona a fondo e usa bene gli strumenti. Sta tutto nella scheda, con poco contesto libero (tienilo a 8-16k). |
| `gpt-oss:20b` | 13.0 GB | intelligente | OpenAI (USA) | Il più potente da provare: ragiona e usa gli strumenti. Pesa 13 GB: sta intero in una scheda da 16 GB (V100, 5080); nella 4070 Ti (12 GB) entra solo in parte e il resto va sul processore. |
| `qwen3:0.6b` | 0.5 GB | veloce | Alibaba (Cina) | Minuscolo: gira ovunque, anche su un portatile con grafica integrata. Solo comandi semplicissimi. |
| `llama3.2:1b` | 1.3 GB | veloce | Meta (USA) | Leggerissimo per chiacchiere brevi su PC con grafica integrata. Con gli strumenti è poco affidabile. |
| `smollm2:1.7b` | 1.8 GB | veloce | Hugging Face (USA/Francia) | Piccolo e scattante per PC senza scheda video dedicata; buono per risposte semplici. |
| `qwen3:4b` | 2.6 GB | veloce | Alibaba (Cina) | Ragiona e usa gli strumenti con 8 GB di RAM anche senza scheda dedicata (grafica integrata o CPU): il miglior compromesso piccolo. |
| `phi4-mini` | 2.5 GB | veloce | Microsoft (USA) | Microsoft, 3,8B: ottimo in logica e strumenti per le sue dimensioni; va bene su CPU e iGPU. |
| `granite3.3:2b` | 1.5 GB | veloce | IBM (USA) | IBM, 2B: pensato per strumenti e uso aziendale, leggero su CPU. |
| `llama3.1:8b` | 4.9 GB | intelligente | Meta (USA) | Meta, 8B: conversazione molto naturale e strumenti decenti. Per schede da 6-8 GB. |
| `deepseek-r1:8b` | 5.2 GB | intelligente | DeepSeek (Cina) | Ragiona a fondo (matematica, logica) ma è più lento a rispondere; poco adatto ai comandi rapidi. |
| `granite3.3:8b` | 4.9 GB | intelligente | IBM (USA) | IBM, 8B: sobrio e affidabile con gli strumenti. |
| `qwen2.5-coder:7b` | 4.7 GB | intelligente | Alibaba (Cina) | Specializzato nel codice: ottimo per il modo Programmatore su schede da 6-8 GB. |
| `qwen3:30b` | 19.0 GB | intelligente | Alibaba (Cina) | Per schede da 24 GB (3090, 4090): 30B parametri ma ne attiva solo 3 alla volta, quindi è veloce come un modello piccolo. |
| `qwen3:32b` | 20.0 GB | intelligente | Alibaba (Cina) | Per schede da 24-32 GB (5090, V100 32 GB): il più capace tra i Qwen3, ottimo per codice e analisi lunghe. |
| `qwen3.5:4b` | 3.4 GB | veloce | Alibaba (Cina) | NUOVO, Alibaba: strumenti e visione in un modello solo, contesto lunghissimo. Da provare su PC modesti. |
| `qwen3.5:9b` | 6.6 GB | intelligente | Alibaba (Cina) | NUOVO, Alibaba: strumenti e visione, per schede da 8-12 GB. Da provare al posto di qwen3:8b. |
| `qwen3.5:27b` | 17.0 GB | intelligente | Alibaba (Cina) | NUOVO, Alibaba: per schede da 24 GB, strumenti e visione. |
| `gemma4:e4b` | 6.6 GB | intelligente | Google (USA) | NUOVO, Google: strumenti e visione, leggero. Da provare su schede da 6-8 GB. |
| `gemma4:12b` | 8.0 GB | intelligente | Google (USA) | NUOVO, Google: strumenti e visione, per schede da 12 GB. |
| `gemma4:26b` | 18.0 GB | intelligente | Google (USA) | NUOVO, Google: per schede da 24 GB, strumenti e visione. |
| `phi4` | 9.1 GB | intelligente | Microsoft (USA) | Microsoft, 14B: forte nel ragionamento e nel codice; sta in una scheda da 12-16 GB. |
| `deepseek-r1:14b` | 9.0 GB | intelligente | DeepSeek (Cina) | Ragionamento profondo a 14B: ideale su 16 GB (V100, 5080) per analisi lunghe; più lento nelle risposte. |
| `qwen2.5-coder:14b` | 9.0 GB | intelligente | Alibaba (Cina) | Il migliore per il codice che entra in 16 GB: per il modo Programmatore su V100 e 5080. |
| `mistral-nemo` | 7.1 GB | intelligente | Mistral AI (Francia) | Mistral AI (Francia), 12B: scrittura molto fluida in italiano, contesto lungo; per 12-16 GB. |
| `mistral-small3.2` | 15.0 GB | intelligente | Mistral AI (Francia) | 24B: molto capace, occupa quasi tutta una scheda da 16 GB (V100, 5080) con poco contesto libero; tienilo a 4-8k. |
| `gemma3:4b` | 3.3 GB | visione | Google (USA) | Guarda le foto e descrive ciò che vede (già in uso sullo Xeon). Non adatto agli strumenti. |
| `gemma3:12b` | 8.1 GB | visione | Google (USA) | Visione molto più precisa e lettura del testo nelle foto: per la 4070 Ti. |
| `qwen2.5vl:7b` | 6.0 GB | visione | Alibaba (Cina) | Visione ottima su documenti, scontrini e schermate. |
