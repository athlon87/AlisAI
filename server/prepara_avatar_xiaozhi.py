r"""Prepara (SOLO sul PC, non scrive nulla sul dispositivo) l'avatar per lo schermo rotondo di XiaoZhi:
le emozioni 240x240 in GIF, il pacchetto assets.bin nel formato del firmware xiaozhi-esp32 (main/assets.cc) e un'anteprima.
Uso:   .venv\Scripts\python.exe server\prepara_avatar_xiaozhi.py [cartella-uscita] [pacchetto-di-base] [lato]
«lato» è la grandezza delle immagini in punti (240; 360 per lo schermo AMOLED 480x480).
«pacchetto-di-base» è il generated_assets.bin della compilazione del firmware (modelli vocali): si tiene tutto, si cambiano le
immagini con l'avatar e le parole di risveglio con quelle di Alisa. Vedi server/xiaozhi_firmware/LEGGIMI.md.
La scrittura sul dispositivo si fa a parte; per le sole immagini, sulla zona «assets»:  esptool --port <porta> write-flash 0x800000 assets.bin
"""
import io
import json
import math
import struct
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

RADICE = Path(__file__).resolve().parent.parent
SRC = RADICE / "alisai" / "web" / "avatar" / "volto"
LATO = 240
RITAGLIO = (110, 25, 530, 445)      # testa e spalle: sullo schermo piccolo il viso deve essere grande
SPAZIO = 8 * 1024 * 1024            # grandezza della zona «assets»
# parole che svegliano il dispositivo (modello inglese: «aleesa» è la pronuncia italiana scritta all'inglese)
RISVEGLIO = ["hey alisa", "hey aleesa", "hey lisa", "hey elisa", "hey eliza", "okay alisa", "okay lisa", "hello alisa", "alisa"]
SOGLIA = 0.1                        # più bassa = si sveglia più facilmente (e più spesso per sbaglio)
# emozione del firmware -> disegno (None = quella neutra). «parla» la chiede il server mentre Alisa sta parlando.
MAPPA = {"neutral": None, "parla": "parla", "happy": "felice", "laughing": "felice", "funny": "occhiolino", "sad": None,
         "angry": None, "crying": None, "loving": "felice", "embarrassed": None, "surprised": "soffio", "shocked": "soffio",
         "thinking": "pensa", "winking": "occhiolino", "cool": "ascolta", "relaxed": "m0c", "delicious": "felice",
         "kissy": "felice", "confident": "felice", "sleepy": "dorme", "silly": "occhiolino", "confused": "pensa",
         "robot_2": None}   # il firmware la chiede all'accensione

# Nei disegni allineati (stessa posa di «m0a») si muovono solo queste zone: il resto dell'immagine resta identico
# da un fotogramma all'altro, così non «frigge» e il dispositivo ridisegna pochi punti.
OCCHI = (205, 185, 435, 275)
BOCCA = (240, 270, 405, 415)
# bocca mentre parla: (apertura, millisecondi); «o» è la bocca tonda
PARLATO = [("0", 90), ("1", 90), ("3", 110), ("2", 90), ("4", 130), ("2", 90), ("1", 100), ("0", 110), ("2", 90), ("3", 100),
           ("o", 120), ("2", 90), ("4", 110), ("3", 90), ("1", 90), ("0", 160), ("1", 80), ("2", 100), ("4", 120), ("2", 90),
           ("o", 100), ("1", 90)]


def originale(nome: str) -> Image.Image:
    return Image.open(SRC / f"{nome}.jpg").convert("RGB")


def innesta(base: Image.Image, sopra: Image.Image, zona: tuple[int, int, int, int]) -> Image.Image:
    """Copia su «base» la sola zona di «sopra», con i bordi sfumati."""
    maschera = Image.new("L", base.size, 0)
    ImageDraw.Draw(maschera).rectangle(zona, fill=255)
    return Image.composite(sopra, base, maschera.filter(ImageFilter.GaussianBlur(6)))


def piccolo(im: Image.Image) -> Image.Image:
    return im.crop(RITAGLIO).resize((LATO, LATO), Image.LANCZOS)


def battito(viso: Image.Image) -> list[tuple[Image.Image, int]]:
    return [(innesta(viso, originale("m0c"), OCCHI), 120)]   # una via di mezzo sfumata lascia l'iride «fantasma»


def zeta(d: ImageDraw.ImageDraw, x: float, y: float, lato: float, forza: float, k: float = 1.0) -> None:
    """Una «Z» da fumetto: bianca con il bordo blu; «forza» 0..1 la fa nascere e svanire (in grandezza)."""
    x, y, a = x * k, y * k, lato * forza * k
    if a < 4 * k:
        return
    punti = [(x, y), (x + a, y), (x, y + a), (x + a, y + a)]
    d.line(punti, fill=(30, 60, 120), width=max(round(4 * k), round(a / 3)), joint="curve")
    d.line(punti, fill=(235, 248, 255), width=max(round(2 * k), round(a / 7)), joint="curve")


def pisolino(passi: int = 18, ms: int = 180) -> list[tuple[Image.Image, int]]:
    """Dorme da cartone animato: bolla al naso che si gonfia col respiro, bocca che si schiude e «Z» che salgono."""
    chiusi = originale("m0c")
    russa = innesta(chiusi, originale("m1c"), BOCCA)
    quadri, k240 = [], LATO / 240                               # le misure qui sotto sono pensate su 240 punti
    for i in range(passi):
        t = i / passi
        respiro = (1 - math.cos(2 * math.pi * t)) / 2          # 0 → 1 → 0
        im = piccolo(russa if respiro > 0.55 else chiusi).convert("RGBA")
        velo = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(velo)
        r = 5 + 17 * respiro                                    # la bolla parte dalla narice e cresce in basso a destra
        cx, cy = 126 + r * 0.8, 142 + r * 0.6
        cx, cy, r = cx * k240, cy * k240, r * k240
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(170, 220, 255, 115), outline=(235, 250, 255, 230), width=round(2 * k240))
        d.ellipse((cx - r * 0.55, cy - r * 0.6, cx - r * 0.1, cy - r * 0.2), fill=(255, 255, 255, 220))
        for k in range(3):                                      # tre Z sfalsate: salgono, crescono, svaniscono
            u = (t + k / 3) % 1
            zeta(d, 146 + 52 * u + 5 * math.sin(2 * math.pi * u), 104 - 78 * u, 7 + 17 * u, min(1.0, 4 * u, 4 * (1 - u)), k240)
        quadri.append((Image.alpha_composite(im, velo).convert("RGB"), ms))
    return quadri


def fotogrammi(nome: str | None) -> list[tuple[Image.Image, int]]:
    base = originale("m0a")
    if nome is None:      # a riposo e in ascolto: battiti di ciglia a intervalli diversi, ogni tanto doppio
        return ([(base, 2600)] + battito(base) + [(base, 4200)] + battito(base) + [(base, 160)] + battito(base)
                + [(base, 1900)] + [(innesta(base, originale("m1a"), BOCCA), 900)] + [(base, 3100)] + battito(base))
    if nome == "parla":
        giro = [(innesta(base, originale(f"m{m}a"), BOCCA), ms) for m, ms in PARLATO]
        bocca = giro[-1][0]
        return giro + giro[:11] + battito(bocca) + giro[11:]
    if nome == "felice":
        viso = originale("felice")
        return [(viso, 2400)] + battito(viso) + [(viso, 3000)]
    if nome == "occhiolino":
        return [(base, 500), (originale("occhiolino"), 900), (base, 1800)] + battito(base)
    return [(originale(nome), 1000)]


def gif(nome: str | None) -> bytes:
    """GIF con una sola tavolozza per tutti i fotogrammi (niente colori che cambiano da uno all'altro)."""
    quadri = pisolino() if nome == "dorme" else fotogrammi(nome)
    rgb = [im if im.size == (LATO, LATO) else piccolo(im) for im, _ in quadri]   # il pisolino è già piccolo
    campione = Image.new("RGB", (LATO * min(len(rgb), 6), LATO))
    for i, im in enumerate(rgb[::max(1, len(rgb) // 6)][:6]):
        campione.paste(im, (i * LATO, 0))
    tavolozza = campione.quantize(256, method=Image.Quantize.MEDIANCUT)
    primo = rgb[0].quantize(palette=tavolozza, dither=Image.Dither.FLOYDSTEINBERG)
    pronti = [primo]
    for im in rgb[1:]:
        q = im.quantize(palette=tavolozza, dither=Image.Dither.FLOYDSTEINBERG)
        cambiati = ImageChops.difference(im, rgb[0]).convert("L").point(lambda v: 255 if v > 6 else 0)
        pronti.append(Image.composite(q, primo, cambiati))
    b = io.BytesIO()
    if len(pronti) == 1:
        primo.save(b, "GIF")
    else:
        primo.save(b, "GIF", save_all=True, append_images=pronti[1:], duration=[ms for _, ms in quadri], loop=0, disposal=1)
    return b.getvalue()


def impacchetta(file: dict[str, bytes]) -> bytes:
    """Intestazione (quanti file, somma di controllo, lunghezza), tabella da 44 byte per file, poi i file preceduti da «ZZ»."""
    tabella, dati = b"", b""
    for nome, contenuto in file.items():
        lati = (LATO, LATO) if nome.endswith(".gif") else (0, 0)
        tabella += struct.pack("<32sIIHH", nome.encode(), len(contenuto), len(dati), *lati)
        dati += b"ZZ" + contenuto
    corpo = tabella + dati
    return struct.pack("<III", len(file), sum(corpo) & 0xFFFF, len(corpo)) + corpo


def spacchetta(pacchetto: bytes) -> dict[str, bytes]:
    n, somma, lunghezza = struct.unpack("<III", pacchetto[:12])
    corpo = pacchetto[12:12 + lunghezza]
    if len(corpo) != lunghezza or sum(corpo) & 0xFFFF != somma:
        raise SystemExit("il pacchetto di base è rovinato")
    base, out = 44 * n, {}
    for i in range(n):
        nome, grandezza, dove, _, _ = struct.unpack("<32sIIHH", corpo[44 * i:44 * (i + 1)])
        out[nome.rstrip(b"\0").decode()] = corpo[base + dove + 2:base + dove + 2 + grandezza]
    return out


def componi(avatar: dict[str, bytes], base: dict[str, bytes] | None = None) -> dict[str, bytes]:
    """File del pacchetto finale. Con un pacchetto di base: stessi modelli e caratteri, immagini e parole di risveglio nostre."""
    indice = json.loads(base["index.json"]) if base else {"version": 1}
    vecchie = {v.get("file") for v in indice.get("emoji_collection", [])}
    file = {k: v for k, v in (base or {}).items() if k != "index.json" and k not in vecchie}
    file.update(avatar)
    indice["emoji_collection"] = [{"name": k[:-4], "file": k} for k in sorted(avatar)]
    if "multinet_model" in indice:
        indice["multinet_model"]["language"] = "en"
        indice["multinet_model"]["threshold"] = SOGLIA
        indice["multinet_model"]["commands"] = [{"command": c, "text": "Hey Alisa", "action": "wake"} for c in RISVEGLIO]
    file["index.json"] = json.dumps(indice, indent=4).encode()
    return file


def main() -> None:
    global LATO
    if len(sys.argv) > 3:
        LATO = int(sys.argv[3])
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else RADICE / "server" / "xiaozhi_avatar"
    out.mkdir(parents=True, exist_ok=True)
    avatar = {f"{emo}.gif": gif(nome) for emo, nome in sorted(MAPPA.items())}
    base = spacchetta(Path(sys.argv[2]).read_bytes()) if len(sys.argv) > 2 else None
    file = componi(avatar, base)
    pacchetto = impacchetta(file)
    if len(pacchetto) > SPAZIO:
        raise SystemExit("il pacchetto non entra nella memoria del dispositivo")
    (out / "assets.bin").write_bytes(pacchetto)

    foglio = Image.new("RGB", (LATO * 7, (LATO + 22) * 4), "#101820")
    d = ImageDraw.Draw(foglio)
    maschera = Image.new("L", (LATO, LATO), 0)
    ImageDraw.Draw(maschera).ellipse((0, 0, LATO - 1, LATO - 1), fill=255)   # lo schermo è rotondo
    for i, (emo, nome) in enumerate(MAPPA.items()):
        x, y = (i % 7) * LATO, (i // 7) * (LATO + 22)
        foglio.paste(Image.open(io.BytesIO(avatar[f"{emo}.gif"])).convert("RGB"), (x, y + 22), maschera)
        d.text((x + 6, y + 5), emo + ("" if nome else "  (neutra)"), fill="white")
    foglio.save(out / "anteprima.png")
    print(f"assets.bin: {len(pacchetto) / 1024:.0f} KB, {len(file)} file · anteprima in {out}")


if __name__ == "__main__":
    main()
