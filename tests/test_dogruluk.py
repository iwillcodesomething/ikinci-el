"""Doğruluk seti (2.7.0, K-86): gerçek taramalarda önerinin elle belirlenen doğru öneriyle aynı olması.

2.6.1'de 18 vakadan 13'ü doğruydu; yanlışların genel nedenleri düzeltildi. Her neden için ayrıca birim testi var.
"""

import os
import sys
import unittest

from ikinciel import kategori as km, teklif
from ikinciel.normalize import hafiza_bul

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "araclar"))
import dogruluk  # noqa: E402


class DogrulukSetiTest(unittest.TestCase):
    def test_tum_vakalar_dogru(self):
        r = dogruluk.olc()
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 18)

    def test_bagimsiz_set(self):
        # Motor 12 donduruldu, cevaplar motor çalıştırılmadan yazıldı; ilk ölçüm 13/13 (docs/DOGRULUK.md)
        r = dogruluk.olc("dogruluk_bagimsiz.json")
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 13)


class NedenlerTest(unittest.TestCase):
    def test_cok_secenekli_hafiza(self):
        self.assertIsNone(hafiza_bul("SIFIR KAPALI KUTU GARANTİLİ SERİ 17 PRO MAX 256/512/1TB/2TB"))
        self.assertIsNone(hafiza_bul("iPhone 16 256GB / 512GB seçenekli"))
        self.assertEqual(hafiza_bul("Galaxy S25 12/256"), 256)
        self.assertEqual(hafiza_bul("iPhone 17 Pro Max 512 GB"), 512)

    def test_hafizasi_dogrulanmis_oneri(self):
        il = [{"id": "a", "baslik": "iPhone 15 temiz", "fiyat": 30000, "kaynak": "x"},
              {"id": "b", "baslik": "iPhone 15 512 GB", "fiyat": 41000, "kaynak": "x"},
              {"id": "c", "baslik": "iPhone 15 512 GB hatasız", "fiyat": 42000, "kaynak": "x"},
              {"id": "d", "baslik": "iPhone 15 512GB", "fiyat": 43000, "kaynak": "x"},
              {"id": "e", "baslik": "iPhone 15 512 gb kutulu", "fiyat": 44000, "kaynak": "x"}]
        o = teklif.degerlendir(il, "iphone 15 512gb")["oneri"]
        self.assertEqual(o["hafiza_gb"], 512)

    def test_farkli_marka(self):
        n = teklif.eleme_nedeni({"baslik": "SEGWAY Ninebot C2 Lite 130 W Elektrikli Çocuk Scooter", "fiyat": 6000},
                                "xiaomi 4 lite")
        self.assertTrue(n and n.startswith("Farklı marka"))
        self.assertIsNone(teklif.eleme_nedeni({"baslik": "Xiaomi Electric Scooter 4 Lite", "fiyat": 9000}, "xiaomi 4 lite"))

    def test_tek_haneli_model_numarasi(self):
        self.assertIsNotNone(teklif.eleme_nedeni({"baslik": "xiaomi lite 3 scooter", "fiyat": 9000}, "xiaomi 4 lite"))
        self.assertIsNone(teklif.eleme_nedeni({"baslik": "DJI Mini 4 Pro Fly More", "fiyat": 30000}, "dji mini 4 pro"))

    def test_objektif_aramasi(self):
        self.assertEqual(km.kategori_bul("sony 28-70"), "lens")
        self.assertEqual(km.kategori_bul("sony a7 iii 28-70"), "fotograf")
        self.assertIsNotNone(teklif.eleme_nedeni({"baslik": "Sony A7 III + 28-70 kit", "fiyat": 65000}, "sony 28-70"))
        self.assertIsNone(teklif.eleme_nedeni({"baslik": "Sony FE 28-70mm OSS objektif temiz", "fiyat": 6000},
                                              "sony 28-70"))
        makine = {"baslik": "Sony 28-70", "fiyat": 57000, "aciklama": "Marka Sony Model Alpha a7 III Çekim Sayısı 1.000",
                  "url": "https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-alisveris-fotograf-kamera-dijital-"
                         "fotograf-makinesi-sony-28-70-1/detay"}
        self.assertIsNotNone(teklif.eleme_nedeni(makine, "sony 28-70"))


if __name__ == "__main__":
    unittest.main()
