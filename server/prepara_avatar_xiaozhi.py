r"""Prepara (SOLO sul PC, non scrive nulla sul dispositivo) le immagini dell'avatar per lo schermo rotondo di XiaoZhi:
21 emozioni 240x240 in PNG + un foglio di anteprima. Uso:  .venv\Scripts\python.exe server\prepara_avatar_xiaozhi.py [cartella-uscita]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

RADICE = Path(__file__).resolve().parent.parent
SRC = RADICE / "alisai" / "web" / "avatar" / "volto"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else RADICE / "server" / "xiaozhi_avatar"
LATO = 240
# emozione del firmware -> immagine del tuo avatar (quelle senza disegno ricadono sulla neutra)
MAPPA = {"neutral": "m0c", "happy": "felice", "laughing": "felice", "funny": "occhiolino", "sad": None, "angry": None,
         "crying": None, "loving": "felice", "embarrassed": None, "surprised": "moa", "shocked": "moa", "thinking": "pensa",
         "winking": "occhiolino", "cool": "ascolta", "relaxed": None, "delicious": "felice", "kissy": "soffio",
         "confident": "felice", "sleepy": None, "silly": "occhiolino", "confused": "pensa"}
OUT.mkdir(parents=True, exist_ok=True)
foglio = Image.new("RGB", (LATO * 7, (LATO + 22) * 3), "#101820")
d = ImageDraw.Draw(foglio)
maschera = Image.new("L", (LATO, LATO), 0)
ImageDraw.Draw(maschera).ellipse((0, 0, LATO - 1, LATO - 1), fill=255)   # lo schermo è rotondo
for i, (emo, nome) in enumerate(MAPPA.items()):
    im = Image.open(SRC / f"{nome or 'm0c'}.jpg").convert("RGB").resize((LATO, LATO), Image.LANCZOS)
    im.save(OUT / f"{emo}.png", optimize=True)
    x, y = (i % 7) * LATO, (i // 7) * (LATO + 22)
    foglio.paste(im, (x, y + 22), maschera)
    d.text((x + 6, y + 5), emo + ("" if nome else "  (neutra)"), fill="white")
foglio.save(OUT / "anteprima.png")
print(f"{len(MAPPA)} immagini in {OUT} · senza disegno proprio: {sum(1 for v in MAPPA.values() if not v)}")
