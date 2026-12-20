"""İkinci iPhone 17 Pro Max taraması (1.5.1 ile, 2026-12-20 16:56): sayfalama çalıştı (20 sayfa, fiyata göre artan),
ama taramanın ortasında fiyat alt sınırı (40.300 → 15.100 …) ve şehir filtresi (İstanbul + Ankara → yalnızca Ankara)
değişti; sitenin toplam ilan sayısı okunamadı. K-51."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "iphone17promax_disa_aktarim_2.json")


class Iphone17IkinciTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.s = aktarim.yeniden_puanla(cls.veri)["sonuc"]

    def test_sayfalar_artan_ve_tekrarsiz(self):
        sayfalar = self.veri["tarama"]["sayfalar"]
        self.assertEqual(len({x["adres"] for x in sayfalar}), len(sayfalar))
        kumeler = list(self.veri["teshis"]["sayfa_kumeleri"].values())
        tum = [i for k in kumeler for i in k]
        self.assertEqual(len(tum), len(set(tum)))  # hiçbir ilan iki sayfada görünmedi

    def test_filtre_ve_alt_sinir_taramada_degismez(self):
        uygulama.baslat(tempfile.mkdtemp())
        ilk = self.veri["tarama"]["sayfalar"][0]["adres"]
        url = "https://www.sahibinden.com" + ilk
        # site'nin kendi "sonraki" bağlantısı (iki şehir, aynı alt sınır)
        sonraki = "https://www.sahibinden.com" + self.veri["teshis"]["sayfalama_baglantilari"][0]
        yeni = uygulama._url_param(sonraki, pagingSize=50, sorting="price_asc")
        self.assertIn("address_city=34", yeni)
        self.assertIn("address_city=6", yeni)
        alt = uygulama._url_param_deger(url, "price_min")
        self.assertEqual(alt, "40300")
        self.assertIn("price_min=40300", uygulama._url_param(yeni, price_min=alt))

    def test_yeniden_puanlama(self):
        self.assertEqual(self.s["kategori"], "telefon")
        self.assertNotEqual(self.s["oneri"]["grup"], "kayitsiz")
        self.assertGreater(sum(1 for k in self.s["liste"] if k["grup"] == "kayitsiz"), 30)
        self.assertFalse(any("promax" in e["neden"] for e in self.s["elenen"]))


if __name__ == "__main__":
    unittest.main()
