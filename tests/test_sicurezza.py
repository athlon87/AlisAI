"""Prove delle difese di sicurezza (CSRF sull'Origin, SSRF sulle pagine web)."""
import unittest

from alisai import accesso
from alisai.tools import web


class ProveOrigine(unittest.TestCase):
    def test_stessa_origine_passa(self):
        self.assertTrue(accesso.origine_ok("http://127.0.0.1:8765", "127.0.0.1:8765"))
        self.assertTrue(accesso.origine_ok("https://abc.trycloudflare.com", "127.0.0.1:8765", "abc.trycloudflare.com"))

    def test_senza_origin_passa(self):   # script, curl, app
        self.assertTrue(accesso.origine_ok("", "127.0.0.1:8765"))

    def test_altro_sito_no(self):
        self.assertFalse(accesso.origine_ok("https://sito-cattivo.example", "127.0.0.1:8765"))
        self.assertFalse(accesso.origine_ok("http://127.0.0.1:9999", "127.0.0.1:8765"))
        self.assertFalse(accesso.origine_ok("null", "127.0.0.1:8765"))


class ProveSsrf(unittest.TestCase):
    def test_indirizzi_interni_bloccati(self):
        for u in ("http://127.0.0.1:11434/", "http://192.168.1.1/", "http://169.254.169.254/latest/meta-data", "http://localhost/",
                  "http://[::1]/", "file:///c:/windows/win.ini", "ftp://example.com/"):
            with self.assertRaises(ValueError, msg=u):
                web._url_pubblico(u)


if __name__ == "__main__":
    unittest.main()
