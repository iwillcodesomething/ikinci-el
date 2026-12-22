"""Yol haritası V22 (2.4.0, K-82): iki modeli karşılaştırma."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from ikinciel import cli, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class KiyasTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            ilanlar = json.load(f)["ilanlar"]
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            for i in ilanlar:
                db.kaydet(dict(i))
        finally:
            db.kapat()
        uygulama.baslat(self.d)

    def test_tek_basina_ile_ayni(self):
        r = json.loads(uygulama.modelleri_karsilastir("A7C", "a7 iii"))
        for m, q in zip(r["modeller"], ("A7C", "a7 iii")):
            tek = json.loads(uygulama.sonuc(q))["sonuc"]
            self.assertEqual(m["oneri"]["id"], tek["oneri"]["id"], q)
            self.assertEqual(m["oneri"]["puan"], tek["oneri"]["puan"])
            self.assertEqual(m["medyan"], tek["istatistik"]["medyan"])
            self.assertEqual(m["ilan_sayisi"], tek["ilan_sayisi"])
        self.assertTrue(r["ozet"][0].startswith("En iyi teklifler arasında"))

    def test_yan_etkisi_yok_ve_hatalar(self):
        uygulama.modelleri_karsilastir("A7C", "a6400")
        self.assertFalse(os.path.exists(os.path.join(self.d, "widget.json")))  # sonuç ekranı gibi yazmaz
        self.assertIn("hata", json.loads(uygulama.modelleri_karsilastir("A7C", "a7c")))
        self.assertIn("hata", json.loads(uygulama.modelleri_karsilastir("A7C", "")))
        az = json.loads(uygulama.modelleri_karsilastir("A7C", "galaxy s99"))
        self.assertIsNone(az["modeller"][1]["oneri"])
        self.assertTrue(any("yalnızca 0 ilan" in z for z in az["ozet"]))

    def test_cli(self):
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            kod = cli.main(["--db", os.path.join(self.d, "ilanlar.db"), "kiyasla", "a7c", "a6400"])
        self.assertEqual(kod, 0)
        self.assertIn("| En iyi teklif |", cikti.getvalue())


if __name__ == "__main__":
    unittest.main()
