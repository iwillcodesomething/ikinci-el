"""Yol haritası V3 (1.11.0, K-63): favoriler ve yan yana karşılaştırma."""

import json
import os
import tempfile
import unittest

from ikinciel import uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class FavoriTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        depo = uygulama._depo()
        try:
            for i in self.ilanlar:
                depo.kaydet(dict(i))
        finally:
            depo.kapat()
        self.liste = json.loads(uygulama.sonuc("A7C"))["sonuc"]["liste"]

    def test_ekle_cikar_ve_isaret(self):
        a, b = self.liste[0]["id"], self.liste[1]["id"]
        self.assertTrue(json.loads(uygulama.favori_degistir(a, "A7C"))["favori"])
        uygulama.favori_degistir(b, "A7C")
        p = json.loads(uygulama.sonuc("A7C"))
        self.assertEqual(p["sonuc"]["favori_sayisi"], 2)
        self.assertTrue(p["sonuc"]["oneri"].get("favori"))
        self.assertFalse(json.loads(uygulama.favori_degistir(a))["favori"])
        self.assertEqual(json.loads(uygulama.sonuc("A7C"))["sonuc"]["favori_sayisi"], 1)
        self.assertIn("hata", json.loads(uygulama.favori_degistir("yok-boyle-ilan")))

    def test_favoriden_beri_fiyat_dususu(self):
        k = self.liste[2]
        uygulama.favori_degistir(k["id"], "A7C")
        i = next(i for i in self.ilanlar if i["id"] == k["id"])
        depo = uygulama._depo()
        try:
            depo.kaydet(dict(i, fiyat=k["fiyat"] - 2000))
        finally:
            depo.kapat()
        kart = next(x for x in json.loads(uygulama.sonuc("A7C"))["sonuc"]["liste"] if x["id"] == k["id"])
        self.assertEqual(kart["favori_dusus"]["ilk"], k["fiyat"])
        fl = json.loads(uygulama.favoriler_listesi())["favoriler"]
        self.assertLess(fl[0]["degisim_yuzde"], 0)

    def test_karsilastirma(self):
        a7c = [k["id"] for k in self.liste[:3]]
        a6400 = json.loads(uygulama.sonuc("Sony A6400"))["sonuc"]["liste"][0]["id"]
        r = json.loads(uygulama.karsilastir(json.dumps(a7c[:2] + [a6400]), "A7C"))
        self.assertEqual(len(r["kartlar"]), 2)
        self.assertEqual(len(r["eksik"]), 1)
        self.assertEqual(r["en_iyi"], max(r["kartlar"], key=lambda k: k["puan"])["id"])
        ad = [x["ad"] for x in r["satirlar"]]
        self.assertIn("Deklanşör", ad)
        self.assertEqual(len(r["satirlar"][0]["degerler"]), 2)
        r = json.loads(uygulama.karsilastir(json.dumps(a7c + ["x", "y"]), "A7C"))
        self.assertEqual(len(r["kartlar"]) + len(r["eksik"]), 3)  # en çok 3

    def test_yedek_favorileri_tasir(self):
        uygulama.favori_degistir(self.liste[0]["id"], "A7C")
        yedek = uygulama.yedek_metni()
        uygulama.baslat(tempfile.mkdtemp())
        uygulama.ice_aktar(yedek)
        self.assertEqual(len(json.loads(uygulama.favoriler_listesi())["favoriler"]), 1)


if __name__ == "__main__":
    unittest.main()
