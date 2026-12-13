import types
import unittest

from alisai.xiaozhi import muto_per_discord


class Cfg(dict):
    def get_path(self, chiave, base=None):
        return self.get(chiave, base)


def core_con(connessa):
    vc = None if connessa is None else types.SimpleNamespace(is_connected=lambda: connessa)
    return types.SimpleNamespace(discord=types.SimpleNamespace(_vc=vc))


class MutoDiscord(unittest.TestCase):
    def test_in_stanza_i_microfoni_sono_muti(self):
        self.assertTrue(muto_per_discord(core_con(True), Cfg()))

    def test_fuori_dalla_stanza_si_ascolta(self):
        self.assertFalse(muto_per_discord(core_con(None), Cfg()))
        self.assertFalse(muto_per_discord(core_con(False), Cfg()))
        self.assertFalse(muto_per_discord(types.SimpleNamespace(), Cfg()))

    def test_si_puo_spegnere(self):
        self.assertFalse(muto_per_discord(core_con(True), Cfg({"xiaozhi.muto_su_discord": False})))


if __name__ == "__main__":
    unittest.main()
