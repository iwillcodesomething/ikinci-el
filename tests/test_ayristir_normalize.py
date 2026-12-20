import os
import unittest

from ikinciel.ayristir import html_ayristir, metin_ayristir
from ikinciel.normalize import fiyat_coz, hafiza_bul, maskele, model_bul, normalize

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def oku(ad):
    with open(os.path.join(FIX, ad), encoding="utf-8") as f:
        return f.read()


class AyristirmaTesti(unittest.TestCase):
    def test_jsonld_liste(self):
        hamlar = html_ayristir(oku("jsonld_liste.html"), "https://ornek.test/ara")
        self.assertEqual(len(hamlar), 3)
        self.assertEqual(hamlar[0]["url"], "https://ornek.test/ilan/1")
        n = [normalize(h, "letgo") for h in hamlar]
        self.assertEqual({x["model"] for x in n}, {"samsung galaxy s25+"})
        self.assertEqual([x["fiyat"] for x in n], [38500, 41000, 43000])
        self.assertEqual(n[0]["durum"], "cok_iyi")
        self.assertEqual(n[2]["hafiza_gb"], 512)

    def test_satici_verisi_alinmaz(self):
        for ad in ("jsonld_liste.html", "next_data.html"):
            hamlar = html_ayristir(oku(ad), "https://ornek.test/")
            metin = repr([normalize(h, "x") for h in hamlar])
            for gizli in ("Gizli Kişi", "05329998877", "Ad Soyad", "05321234567", "0532 111 22 33", "Satıcı Mağazası"):
                self.assertNotIn(gizli, metin, (ad, gizli))

    def test_gomulu_json(self):
        hamlar = html_ayristir(oku("next_data.html"), "https://ornek.test/")
        self.assertEqual(len(hamlar), 3)
        n = [normalize(h, "dolap") for h in hamlar]
        self.assertEqual(n[0]["konum"], "İstanbul")
        self.assertEqual(n[0]["url"], "https://ornek.test/item/a1")
        self.assertEqual(n[1]["durum"], "hasarli")
        self.assertEqual(n[2]["fiyat"], 61500)
        self.assertEqual(n[2]["hafiza_gb"], 256)

    def test_opengraph(self):
        hamlar = html_ayristir(oku("opengraph.html"))
        self.assertEqual(len(hamlar), 1)
        n = normalize(hamlar[0], "diger")
        self.assertEqual(n["model"], "sony ps5 digital")  # K-48: Slim aynı konsol, dijital ayrı model
        self.assertEqual(n["fiyat"], 17500)
        self.assertNotIn("ornek@eposta.test", n["aciklama"])

    def test_yapistirma(self):
        hamlar = metin_ayristir(oku("yapistirma.txt"))
        self.assertEqual(len(hamlar), 6)  # fiyatsız parça atlanır
        n = [normalize(h, "sahibinden") for h in hamlar]
        self.assertEqual(n[1]["fiyat"], 40500)
        self.assertIn("[gizlendi]", n[3]["aciklama"])
        self.assertEqual(n[4]["durum"], "sifir")

    def test_araba(self):
        n = normalize(metin_ayristir(oku("araba.txt"))[0], "arabam")
        self.assertEqual((n["yil"], n["km"], n["fiyat"]), (2018, 145000, 685000))


class NormalizeTesti(unittest.TestCase):
    def test_fiyat(self):
        for girdi, beklenen in [("12.500 TL", 12500), ("1.299,99", 1299.99), ("₺8.750", 8750),
                                ("45000", 45000), (12500, 12500), ("abc", None), (0, None)]:
            self.assertEqual(fiyat_coz(girdi), beklenen, girdi)

    def test_model(self):
        self.assertEqual(model_bul("iPhone 15 Pro Max 256 GB"), "apple iphone 15 pro max")
        self.assertEqual(model_bul("S24 Ultra 1TB"), "samsung galaxy s24 ultra")
        self.assertEqual(model_bul("Galaxy S25 Plus"), "samsung galaxy s25+")
        self.assertIsNone(model_bul("Bisiklet A5 jant"))
        self.assertEqual(hafiza_bul("S24 Ultra 1TB"), 1024)

    def test_maskele(self):
        self.assertEqual(maskele("0532 123 45 67 / +90 555 1234567 / a@b.co"),
                         "[gizlendi] / [gizlendi] / [gizlendi]")


if __name__ == "__main__":
    unittest.main()
