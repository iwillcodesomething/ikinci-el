"""Yol haritası V2 (1.10.0, K-62): pazarlık payı ve teklif fiyatı önerisi."""

import json
import os
import unittest
from datetime import date

from ikinciel import pazarlik, teklif

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")
BUGUN = date(2026, 12, 20)


def kart(fiyat=40000.0, kiyas=42000, dusus=None):
    return {"id": "x", "fiyat": fiyat, "kiyas": kiyas, "fiyat_dususu": dusus, "grup": "tek", "model_adi": None}


class TeklifAraligiTest(unittest.TestCase):
    def test_olagan(self):
        t = pazarlik.teklif_araligi(kart(), {}, "sony a7c temiz", 39000, BUGUN)
        self.assertEqual((t["durum"], t["alt"], t["ust"]), ("oner", 38000, 39000))

    def test_son_fiyat_daraltir(self):
        t = pazarlik.teklif_araligi(kart(), {}, "son fiyattir pazarlik yok", 39000, BUGUN)
        self.assertEqual(t["indirim"], 2)
        self.assertGreaterEqual(t["alt"], 39000)

    def test_uzun_sure_ve_dusus_genisletir(self):
        dusus = {"ilk": 44000, "son": 40000, "kez": 2, "ilk_zaman": "2026-11-01", "yuzde": 9}
        t = pazarlik.teklif_araligi(kart(dusus=dusus), {}, "ilan tarihi 07 kasim 2026 pazarlik payi var", 30000, BUGUN)
        self.assertEqual(t["indirim"], 12)  # 5 + 3 + 2 + 2 = 12 (üst sınır)
        self.assertTrue(any("43 gündür" in g for g in t["gerekce"]))

    def test_en_ucuz_benzerin_yuzde_90i_alt_sinir(self):
        t = pazarlik.teklif_araligi(kart(fiyat=40000), {}, "pazarlik payi var", 40000, BUGUN)
        self.assertGreaterEqual(t["alt"], 36000)
        t = pazarlik.teklif_araligi(kart(fiyat=40000), {}, "pazarlik payi var ilan tarihi 01 ekim 2026", 38000, BUGUN)
        self.assertGreaterEqual(t["alt"], 34250)  # 0,9 × 38.000 = 34.200 → 250'ye yuvarlı

    def test_ucuz_ilanda_kucuk_teklif(self):
        t = pazarlik.teklif_araligi(kart(fiyat=34000, kiyas=42000), {}, "pazarlik payi var", 34000, BUGUN)
        self.assertLessEqual(t["indirim"], 3)

    def test_kiyas_yoksa_yok(self):
        self.assertIsNone(pazarlik.teklif_araligi(kart(kiyas=None), {}, "", None, BUGUN))

    def test_ilan_yasi_ilk_gorulmeden(self):
        self.assertEqual(pazarlik.ilan_yasi({"ilk_gorulme": "2026-12-01T10:00:00+00:00"}, "", BUGUN), 19)

    def test_gercek_onerilerde_aralik(self):
        with open(YOL, encoding="utf-8") as f:
            il = json.load(f)["ilanlar"]
        for q in ("a7 iii", "A7C", "Sony A6400"):
            o = teklif.degerlendir(il, q)["oneri"]
            t = o["teklif_araligi"]
            self.assertEqual(t["durum"], "oner")
            self.assertLess(t["ust"], o["fiyat"])
            self.assertGreater(t["alt"], 0.85 * o["fiyat"])


if __name__ == "__main__":
    unittest.main()
