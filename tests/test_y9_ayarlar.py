"""Yol haritası V9 (1.17.0, K-69): ayarlar sayfasının motor tarafı."""

import json
import os
import tempfile
import unittest
from datetime import date

from ikinciel import teklif, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class AyarlarTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        depo = uygulama._depo()
        try:
            for i in self.ilanlar[:50]:
                depo.kaydet(dict(i))
        finally:
            depo.kapat()

    def test_ozet(self):
        uygulama._aramayi_kaydet("A7C")
        uygulama.izleme_ayarla("A7C", "12")
        uygulama.favori_degistir(self.ilanlar[0]["id"])
        r = json.loads(uygulama.ayarlar_ozeti())
        self.assertEqual(r["kayit"]["ilan"], 50)
        self.assertEqual((r["kayit"]["favori"], r["kayit"]["arama"]), (1, 1))
        self.assertEqual(r["izlemeler"][0]["saat"], 12)
        self.assertIn("aylik_oran", r["ayar"])

    def test_fiyat_hafizasini_sil_ilanlar_kalir(self):
        uygulama._egilim_guncelle("A7C", teklif.degerlendir(self.ilanlar, "A7C"), bugun=date(2026, 12, 20))
        self.assertEqual(json.loads(uygulama.ayarlar_ozeti())["kayit"]["fiyat_ozeti"], 1)
        uygulama.fiyat_hafizasini_sil()
        k = json.loads(uygulama.ayarlar_ozeti())["kayit"]
        self.assertEqual((k["fiyat_ozeti"], k["ilan"]), (0, 50))


if __name__ == "__main__":
    unittest.main()
