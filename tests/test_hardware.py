from alisai import hardware


def test_nomi_cpu_brevi():
    assert hardware.breve_cpu("12th Gen Intel(R) Core(TM) i7-12700K") == "i7-12700K"
    assert hardware.breve_cpu("Intel(R) Xeon(R) CPU E5-2680 v4 @ 2.40GHz") == "Xeon E5-2680 v4"
    assert hardware.breve_cpu("AMD Ryzen 9 7950X 16-Core Processor") == "Ryzen 9 7950X"


def test_testo_elenca_tutte_le_schede():
    d = {"cpu": "i7-12700K", "thread": 20, "ram_gb": 16, "gpu": [
        {"nome": "Tesla V100", "vram_gb": 16, "usata_gb": 14, "temp": "40", "usi": [("ollama", 14000), ("alisai", 1300)]},
        {"nome": "GTX 1050 Ti", "vram_gb": 4, "usata_gb": 1, "temp": "35", "usi": [("whisper", 1000)]},
        {"nome": "RTX prova", "vram_gb": 8, "usata_gb": 0, "temp": "30", "usi": []}]}
    t = hardware.testo(d)
    assert "i7-12700K" in t and "16 GB di RAM" in t and "GTX 1050 Ti" in t and "Whisper" in t and "libera adesso" in t
    b = hardware.testo(d, breve=True)
    assert b.startswith("HARDWARE: i7-12700K") and "GTX 1050 Ti 4 GB (Whisper di Home Assistant)" in b and len(b) < 200


def test_contenitori_veri_nel_testo():
    d = {"contenitori": [{"nome": "ollama", "acceso": True, "immagine": "ollama/ollama:latest"},
                         {"nome": "casa", "acceso": True, "immagine": "ghcr.io/home-assistant/home-assistant:stable"},
                         {"nome": "coso-sconosciuto", "acceso": True, "immagine": "tizio/coso:1"},
                         {"nome": "vecchio", "acceso": False, "immagine": "x/y"}]}
    t = hardware.contenitori_testo(d)
    assert "GIRANO ADESSO 3 CONTENITORI" in t and "ollama (il modello con cui ragioni)" in t
    assert "casa (la domotica di casa)" in t          # riconosciuto dall'immagine, non dal nome
    assert "coso-sconosciuto," in t or "coso-sconosciuto." in t   # non si inventa a cosa serve
    assert "Spenti: vecchio." in t
    assert hardware.contenitori_testo({"contenitori": []}) == "" and hardware.contenitori_testo({}) == ""
