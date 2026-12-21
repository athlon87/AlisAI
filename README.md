# AlisAI

### Your private assistant

🇬🇧 **English** · [Italiano](README.it.md)

![Alisa's brain in 3D: memories, character, tools and home as a graph you can orbit and fly into](docs/immagini/pc-cervello-3d.png)

**AlisAI** ("Alisa") is a personal home assistant that runs on your own computer or home server. She speaks and listens in Italian, remembers what you tell her, reads your documents, senses and controls your home, and uses **local** language models: by default nothing leaves your computer.

🇮🇹 **Made in Italy.** Designed, directed and tested in Italy, built with the help of Claude.

> **Status: beta, experimental.** AlisAI is designed and directed by one person, written largely with the help of AI, and tested by a few friends. It works, but expect rough edges. Reports and ideas are welcome: see [How to help](#how-to-help).

> **Language.** The assistant, her interface and most of the documentation are in **Italian**. This page is the English introduction.

**On this page:** [What she can do](#what-she-can-do) · [Where it comes from](#where-it-comes-from) · [Try it](#try-it) · [Releases](#releases) · [Privacy](#privacy-in-a-few-lines) · [Documentation](#documentation) · [How to help](#how-to-help) · [License](#license) · [Support the project](#support-the-project)

## What she can do
- **Chat and voice in Italian.** Local speech recognition (Whisper); local voices (Kokoro, Piper) or the Windows voice.
- **Memory.** Memories, reminders, documents (also searched by meaning) and a personal wiki she tidies up at night.
- **Learns from her mistakes.** The corrections she receives become rules; at night she trains, measures herself and keeps only the changes that improve the results.
- **Home.** Through Home Assistant she senses what happens as it happens (who comes in, doorbell, cameras, power use, robots, parcels) and controls lights, plugs, climate and robots. She discovers the map of the home on her own: there is no specific home in the code.
- **Tools.** Weather and news, web search, PC control, NAS files, network, Unraid server, photos (Immich) and videos (Jellyfin) if you already have them.
- **Where you use her.** Web interface (also from your phone) with avatar, memory graph and panels; Discord voice; Telegram.
- **A character of her own.** Ironic, homely, obedient: she does what you ask right away and does not end every sentence with a joke.
- **Also on a modest PC.** You choose how large the model is: see [docs/HARDWARE_E_MODELLI.md](docs/HARDWARE_E_MODELLI.md) (in Italian).

## Screenshots

Taken on an empty test instance: no home connected, no personal data.

### New in 2.0b: desktop mode

Programs, texts and notes in windows, with Alisa always at hand. (The tasks, texts and sticky notes in the pictures are made up.)

![Desktop mode: Tasks and Texts windows, sticky notes, clock and calendar](docs/immagini/pc-desktop.png)

| One button brings the sticky notes in front of the windows | Calendar and calculator |
|---|---|
| ![Sticky notes in front of the windows](docs/immagini/pc-desktop-postit.png) | ![The calendar with task deadlines, and the calculator](docs/immagini/pc-desktop-calendario.png) |

On the phone the same desktop becomes a single column, with the sticky notes right below the clock. (Taken at phone size, not on a real device.)

<img src="docs/immagini/telefono-desktop.png" alt="Desktop mode at phone size: clock, sticky notes and programs" width="300">

### The other screens

**Alisa's brain.** Memories, character, tools and home as a graph you can explore.

![The "Cervello" (brain) layout: a graph of what Alisa knows and can do](docs/immagini/pc-cervello.png)

**The main screen.** Alisa in the centre, the engines on the left, the home panel on the right.

![AlisAI main screen](docs/immagini/pc-principale.png)

| A conversation | Avatars |
|---|---|
| ![A short conversation with Alisa](docs/immagini/pc-conversazione.png) | ![Four of the built-in avatars: orb, ring, cube and brain](docs/immagini/pc-avatar.png) |

| "Mente" (mind): what she has learned | "Sogno REM": her work during the night |
|---|---|
| ![The Mente page: memories and rules, all editable](docs/immagini/pc-mente.png) | ![The Sogno REM page: what Alisa does at night and what she may decide alone](docs/immagini/pc-sogno-rem.png) |

| "Modi" (modes) | "Riservatezza" (privacy) |
|---|---|
| ![The Modi page: Assistant, Programmer, Human, Study, Silent](docs/immagini/pc-modi.png) | ![The privacy page: what stays at home and what goes out](docs/immagini/pc-riservatezza.png) |

**On the phone.** The Android app 2.1: first start with the QR code, Alisa, a conversation and the "Altro" (more) menu. The five buttons at the bottom open Alisa, Casa (home), Desktop, Sistemi (systems) and Altro. (Taken at phone size on an empty test instance, not on a real device; the conversation is made up.)

![The AlisAI app on the phone: first start with the QR code, Alisa's screen, a conversation, the Altro menu](docs/immagini/telefono.png)

**Talk to Alisa.** The bar with photo, call, microphone and send, and the voice call. The button in the middle turns the camera on.

<img src="docs/immagini/telefono-parla.png" alt="Alisa's screen with the new bar, and the full-screen voice call" width="600">

## Where it comes from
The idea for AlisAI was born while watching the "Jarvis-style" assistants built by others, in particular **Jarvis Local** by Mattia Esposito and the videos by **Zubair Trabzada** (AI Workshop channel). AlisAI is a kind of stepsister: same spark, different road.

| | The projects that inspired it | AlisAI |
|---|---|---|
| **Made for** | mostly work at the computer | the home and the people living in it |
| **Language** | Italian (Jarvis Local), English (AI Workshop) | Italian |
| **Where it runs** | on the PC (Jarvis Local) or mostly with online services (AI Workshop) | on your PC or your home server; online services are optional and off by default |
| **Home** | not their focus | senses and controls the home through Home Assistant |
| **How you get it** | by invitation or by following their courses | the code is here, readable by everyone |

This is not a ranking: these are projects with different goals, and the table only sums up what their authors say on their public pages (December 2026).

**Independence.** AlisAI is an independent project, written from scratch: it contains no code or material from those projects and is not connected to or endorsed by their authors. It is not affiliated with Marvel or Disney: "Jarvis" here only names a kind of assistant, it is not the name of this project.

**Who makes it.** AlisAI is designed, directed and tested by one person, who signs here as **DannyDanno**, who is not a professional programmer: the code is written largely by AI, under that person's direction.

## Try it
There are two ways. The step-by-step guide is in **[LEGGIMI.md](LEGGIMI.md)** (in Italian).

| Way | For whom | What you need |
|---|---|---|
| **A single Windows PC** | you want to try it now, with no server | Windows 10 or 11, about 10 GB free, internet during setup. Better with an NVIDIA graphics card with 8 GB or more; it also works without, with a smaller model. |
| **Home server with Docker** | you want it always on (Unraid, NAS, Linux) | a server with Docker; a graphics card for the larger models |

In short, for the Windows PC: download a release from the table below, prepare the package with a script, double-click `INSTALLA.cmd` and follow the guided setup. Nothing is installed into Windows: everything stays in one folder, and to remove it you just delete the folder.

> Ready-made packages ("download and run") are not attached to the releases yet: for now you start from the code, with the two commands explained in the guide.

## Android app (beta)
The app opens **your own** AlisAI on your phone: it does nothing by itself. In three steps:

1. Install [Tailscale](https://tailscale.com) (free for personal use) on the AlisAI computer and on the phone, and enable the `https://` address.
2. Download **[AlisAI.apk](../../releases/download/2.0.1b/AlisAI.apk)** on the phone and install it. It does not come from the Play Store, so Android may show a warning.
3. On the PC open AlisAI → **Impostazioni → Collega un telefono**, then in the app tap **Inquadra il codice**. No keys to copy.

You need AlisAI 2.0.1b or later: 2.0b does not have «Collega un telefono». Full guide (in Italian): **[android/ISTRUZIONI.md](android/ISTRUZIONI.md)** · what's new and SHA-256: [release page](../../releases/tag/2.0.1b).

## Releases

| Release | Date | In one line | Download |
|---|---|---|---|
| **2.0.1b** (latest) | 21 December 2026 | Talk to Alisa from your phone, with the Android app | [zip](../../archive/refs/tags/2.0.1b.zip) · [code](../../tree/2.0.1b) · [app](../../releases/download/2.0.1b/AlisAI.apk) |
| 2.0b | 20 December 2026 | A place to work | [zip](../../archive/refs/tags/2.0b.zip) · [code](../../tree/2.0b) |
| 1.9b | 13 December 2026 | Learns from her mistakes | [zip](../../archive/refs/tags/1.9b.zip) · [code](../../tree/1.9b) |
| 1.8b | 6 December 2026 | Senses the home in real time | [zip](../../archive/refs/tags/1.8b.zip) · [code](../../tree/1.8b) |
| 1.7b | 4 December 2026 | Voice becomes conversation | [zip](../../archive/refs/tags/1.7b.zip) · [code](../../tree/1.7b) |
| 1.6b | 4 November 2026 | Works at night too | [zip](../../archive/refs/tags/1.6b.zip) · [code](../../tree/1.6b) |

The `main` branch may hold work in progress after the latest release: for a quiet life, download a release from the table. Each release has its own presentation page and its own guide.

### What changed, release by release
The full list is in **[NOVITA.md](NOVITA.md)** (in Italian). Here is the summary.

**2.0.1b: talk to Alisa from your phone**
- **Android app (beta).** Connects by scanning a QR code, with no keys to copy.
- **Talk to Alisa.** A full-screen call: you speak, she answers out loud and goes back to listening. The camera turns on only when you need it, to show her something live.
- **Quick photos.** One button takes a photo and attaches it to your question; the main model looks at it, if it has vision.
- **Desktop.** Stackable sticky notes, and icons you can move from the phone too.

**2.0b: a place to work**
- **Desktop mode.** Programs, files and notes in windows, like a computer, with read-only server storage, services and a Store.
- **Talks to whoever rings the intercom.** If nobody answers, she greets couriers and visitors, takes messages and notifies the household phones. She never opens on her own and never says whether the home is empty.
- **Sees through the camera.** During a conversation she can look at the current frame, kept in memory only.
- **Answers right away.** Text appears as it is written, and the first spoken sentence is prepared in advance.
- **Hermes does the long searches** (experimental: no real search tested yet; off without a key).
- **Suite.** Work programs (PDF, whiteboard, tasks, code, utilities) to download and use on your own server.
- **Tidier home panel.** No duplicate cameras, controls grouped by type.
- **"How is the Wi-Fi?"** Reads the access point data from Home Assistant.
- **The night is a single round**, **automatic model choice** (off by default) and the **"Riservatezza" (privacy) page**.

**1.9b: learns from her mistakes**
- The corrections she receives are checked and, if they are true, become rules that stay.
- She chooses which memories to use based on the question; the rules you gave her always stay.
- Every night she compares the week with the one before: how many corrections, how many things learned.
- Shorter answers.
- The interface is split into pieces: same page, but each part lives in its own file.

**1.8b: senses the home**
- She knows in real time what happens at home, notices it on her own and reports it with real data.
- She knows what she has available (eyes, senses, voice, hands) and no longer says "I have no access" to what she has.
- No longer sewn onto one home: names, addresses and devices are settings and data files, outside the code.
- On Discord she is a presence: she talks with guests without revealing anything about the home.
- Faster, with more voices to choose from; at night she learns on her own by rereading conversations.

**1.7b: voice becomes conversation**
- Call mode, Discord voice room and a tabletop voice device.
- She does what she says: clear commands are really executed, and she no longer makes up actions or data.
- Privacy and spending under control: "All local", permission centre, spending caps in euros.
- Music, radio, files, photos and videos in one place.
- Interface redone for the phone, and settings on three levels.

**1.6b: works at night too**
- Training, self-review and wiki run in a row at night; in the morning a single report arrives.
- A new rule stays only if the 33 training tests improve.
- The wiki is born: knowledge becomes a set of readable, editable text files.
- Packages with an integrity check and no real configuration inside.
- A sturdier interface on narrow windows and tablets.

## Privacy, in a few lines
- By default **nothing leaves your computer**: model, voice, memory and documents stay with you.
- Only the features you turn on go out: web search and weather (the requests), the **Edge** voices (the text read aloud goes to an unofficial Microsoft service), Radio Browser, the download of models and voices, and an external AI service if you choose one.
- Keys (tokens, API keys) stay only on your computer, in files you can read.
- Error reports are off until you turn them on, and personal data is masked before they leave.
- The values of your home (addresses, names, keys) never go into the code: they live in `config.yaml`, in `.env` and in the `dati/` folder, which stay on your computer.
- What is NOT guaranteed: a language model can be wrong. AlisAI asks for confirmation before delicate actions, but you decide what to let her do.

## Documentation
Most documents are in Italian.

| Topic | Where |
|---|---|
| This page in Italian | [README.it.md](README.it.md) |
| Installation and first start | [LEGGIMI.md](LEGGIMI.md) |
| What is new, and differences between releases | [NOVITA.md](NOVITA.md) |
| What is planned | [ROADMAP.md](ROADMAP.md) |
| Unraid server, step by step | [server/INSTALLA_SU_UNRAID.md](server/INSTALLA_SU_UNRAID.md) |
| Home senses and Home Assistant | [docs/SENSI_DI_CASA.md](docs/SENSI_DI_CASA.md) |
| Graphics cards and models | [docs/HARDWARE_E_MODELLI.md](docs/HARDWARE_E_MODELLI.md) |
| Discord | [server/DISCORD.md](server/DISCORD.md) |
| Rules for those who change the code (also with an AI) | [AGENTS.md](AGENTS.md) |

## How to help
- **Found a problem?** [Open an issue](../../issues/new?template=segnalazione_problema.md): release, what you did, what you expected. English is fine.
- **Have an idea?** [Propose it](../../issues/new?template=idea.md): which problem it solves and how you imagine it.
- **Want to write code?** Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). For large things open a proposal first, so you do not work for nothing.
- **A vulnerability?** Not in public: follow [SECURITY.md](SECURITY.md).

## Security
By default AlisAI opens only on the computer where it runs. To use it from outside your home use your own VPN (for example Tailscale), always with the access key. Do not expose it directly to the internet.

## License
AlisAI is free software, released under the **GNU AGPL-3.0** license (the text is in the [LICENSE](LICENSE) file): you may use, study, modify and redistribute it. If you distribute it, or offer it to others as a network service, you must make the source code of your changes available under the same license. Notices about third-party components are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The name "AlisAI" and the logo remain their author's.

## Support the project
AlisAI is and stays usable **in full and for free**: no feature is paid, and none will be.

Behind it there is one person, working on it in their spare time: evenings, nights and weekends spent designing it, testing it in their own home, fixing it and redoing it when it did not work. On top of that come real costs: the power for an always-on server, the graphics cards, the AI services used to write and test it.

If AlisAI is useful to you, or you simply like the idea, a voluntary donation helps keep it alive and growing. It buys nothing and unlocks nothing: it is a thank you, and a way of saying "keep going".

🚧 **Work in progress:** the way to donate will be listed here.

Help that costs nothing counts too:
- **a star** for the project here on GitHub, so that other people find it;
- **an issue** when something does not work, or the story of how you installed it;
- **telling** someone who might use it.
