"""Yol haritası V7 (1.15.0, K-67): sıfır fiyat geçmişi, yeni nesil etkisi, çok modelli aksesuar ayıklama."""

import json
import os
import tempfile
import unittest
from datetime import date

from ikinciel import nesil, teklif, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class NesilTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.ilanlar = json.load(f)["ilanlar"]

    def test_sonraki_nesil(self):
        self.assertEqual(nesil.sonraki("a7c")["ad"], "A7C II")
        self.assertEqual(nesil.sonraki("Sony A7 III")["ad"], "A7 IV")
        self.assertEqual(nesil.sonraki("sony a7 mark iii")["ad"], "A7 IV")
        self.assertEqual(nesil.sonraki("iphone 15 pro max")["ad"], "iPhone 16")
        self.assertEqual(nesil.sonraki("Galaxy S24 Ultra")["ad"], "Galaxy S25")
        self.assertIsNone(nesil.sonraki("sony a6400"))  # a6400 → a6500 yanlış ilerleme olurdu

    def test_depodan_yeni_nesil_notu(self):
        n = nesil.notu("A7C", self.ilanlar)
        self.assertEqual(n["nesil"], "A7C II")
        self.assertGreaterEqual(n["ilan"], 20)
        self.assertGreater(n["medyan"], 60000)
        # A7 IV ilanlarının hepsi kafes/braket: yeni nesil sayılmaz
        self.assertIsNone(nesil.notu("a7 iii", self.ilanlar))
        # Akakçe arama sonucundaki ürün adı da yeter
        self.assertTrue(nesil.notu("a7 iii", self.ilanlar, ["Sony A7 IV Body Aynasız Fotoğraf Makinesi"])["akakcede"])

    def test_cok_modelli_aksesuar_ve_body_kafes(self):
        self.assertTrue(teklif.aksesuar_mi(teklif._katla("SmallRig Sony A7R V / A7 IV / A7S III İçin Kafes Kiti")))
        self.assertTrue(teklif.aksesuar_mi(teklif._katla("PDX Kafes Sony A7 IV")))
        self.assertFalse(teklif.aksesuar_mi(teklif._katla("Sony A7 III BODY VE kafes OLARAK FOTOCENTER DA")))
        self.assertEqual(teklif.degerlendir(self.ilanlar, "a7 iii")["oneri"]["fiyat"], 38000.0)


class SifirEgilimTest(unittest.TestCase):
    def test_sifir_gecmisi_ve_fark(self):
        uygulama.baslat(tempfile.mkdtemp())
        k1 = {"en_iyi": {"etkin_maliyet": 53000.0, "toplam_pesin": 53498.0}, "ikinci_el_fiyat": 38500.0}
        k2 = {"en_iyi": {"etkin_maliyet": 50000.0, "toplam_pesin": 50500.0}, "ikinci_el_fiyat": 38000.0}
        uygulama._sifir_egilim_guncelle("A7C", k1, bugun=date(2026, 12, 10))
        e = uygulama._sifir_egilim_guncelle("a7c", k2, bugun=date(2026, 12, 20))
        self.assertEqual(e["yon"], "dusuyor")
        self.assertIn("En iyi sıfır fiyat son 10 günde", e["metin"])
        self.assertIn("kapandı: 14.500 → 12.000 TL", e["fark_metni"])
        self.assertIsNone(uygulama._sifir_egilim_guncelle("A7C", {"karar": None}))


if __name__ == "__main__":
    unittest.main()
