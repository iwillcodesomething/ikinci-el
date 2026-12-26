"""V25 (2.6.1, K-85): eski dışa aktarımlarla doğruluk denetiminde bulunan hatalar."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

from ikinciel import teklif, uygulama
from ikinciel.depo import Depo

katla = teklif._katla  # motorun kullandığı ASCII katlama

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DJI = os.path.join(os.path.dirname(__file__), "fixtures", "dji_disa_aktarim.json")


class AksesuarBaslikTest(unittest.TestCase):
    def test_sonda_aksesuar(self):
        for b in ("DJI Osmo Action 5 Pro Aksesuar Seti", "Osmo Pocket 3 Aksesuar", "Sony A7C aksesuarları",
                  "GoPro 12 aksesuar paketi"):
            self.assertTrue(teklif.aksesuar_mi(katla(b)), b)

    def test_urunle_birlikte(self):
        for b in ("DJI Lito X1 Fly More Combo + Ekstra Aksesuarlar", "DJI Avata 2 Flymore Combo Set Full+Full aksesuar",
                  "DGI AVATA 2 DRONE FULL AKSESUARLI", "SONY A6400 BODY TEMİZ, EK AKSESUARLARIYLA",
                  "Sony A7C ve aksesuarları", "Cep Telefonu & Aksesuar Yurt dışı", "Sony A7C tüm aksesuarlar"):
            self.assertFalse(teklif.aksesuar_mi(katla(b)), b)


class DjiDisaAktarimTest(unittest.TestCase):
    """Ekrem'in 1.7.0 "dji" taraması: "Aksesuar Seti" ilanı Action 5 Pro'da öneri çıkıyordu."""

    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        db = Depo(os.path.join(cls.d, "ilanlar.db"))
        try:
            with open(DJI, encoding="utf-8") as f:
                for i in json.load(f)["ilanlar"]:
                    db.kaydet(dict(i))
        finally:
            db.kapat()

    def setUp(self):
        uygulama.baslat(self.d)

    def test_action_5_pro(self):
        s = json.loads(uygulama.sonuc("dji osmo action 5 pro"))["sonuc"]
        self.assertNotIn("aksesuar", katla(s["oneri"]["baslik"]))
        self.assertTrue(all("aksesuar seti" not in katla(k["baslik"]) for k in s["liste"]))

    def test_pocket_3(self):
        s = json.loads(uygulama.sonuc("dji osmo pocket 3"))["sonuc"]
        self.assertTrue(all(katla(k["baslik"]) != "osmo pocket 3 aksesuar" for k in s["liste"]))
        self.assertGreaterEqual(s["oneri"]["fiyat"], 10000)

    def test_aksesuar_aramasi_calisir(self):
        s = json.loads(uygulama.sonuc("osmo pocket 3 aksesuar"))["sonuc"]
        self.assertIn("osmo pocket 3 aksesuar", [katla(k["baslik"]) for k in s["liste"]])


class CliTest(unittest.TestCase):
    def test_yanlis_bicim_iz_yok(self):
        c = subprocess.run([sys.executable, "-m", "ikinciel", "--db", os.path.join(tempfile.mkdtemp(), "x.db"),
                            "yeniden-puanla", DJI], cwd=KOK, capture_output=True, text=True)
        self.assertEqual(c.returncode, 1)
        self.assertIn("yeniden puanlanamadı", c.stderr)
        self.assertNotIn("Traceback", c.stderr)

    def test_motor_surumu(self):
        self.assertGreaterEqual(teklif.MOTOR_SURUMU, 11)


if __name__ == "__main__":
    unittest.main()
