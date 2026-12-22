"""Yol haritası V13 (1.21.0, K-73): satıcıya sorulacaklar."""

import json
import os
import tempfile
import unittest

from ikinciel import sorular, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


def kodlar(liste):
    return [x["kod"] for x in liste]


class SorularTest(unittest.TestCase):
    def test_ilanda_yazan_sorulmaz(self):
        ilan = {"baslik": "Sony A7C body", "aciklama": "1 yıl garantili, faturalı, kutulu. Shutter 5.000. Sensör "
                "temiz, hasarsız. Elden teslim, yerinde deneyebilirsiniz."}
        k = kodlar(sorular.sorular({"baslik": ilan["baslik"], "aciklama_var": True}, ilan, "fotograf"))
        for yok in ("garanti", "fatura", "kutu", "shutter", "sensor", "elden", "hasar", "lens", "aciklama"):
            self.assertNotIn(yok, k)

    def test_eksik_bilgiler_sorulur_kategoriye_gore(self):
        foto = kodlar(sorular.sorular({"baslik": "Sony A7 III", "aciklama_var": True},
                                      {"aciklama": "Az kullanıldı."}, "fotograf"))
        self.assertEqual(foto[:3], ["garanti", "fatura", "shutter"])
        tel = kodlar(sorular.sorular({"baslik": "iPhone 15 128 GB", "aciklama_var": True},
                                     {"aciklama": "Temiz kullanıldı."}, "telefon"))
        for kod in ("pil", "kayit", "hesap"):
            self.assertIn(kod, tel)
        self.assertNotIn("shutter", tel)
        konsol = kodlar(sorular.sorular({"baslik": "PS5", "aciklama_var": True}, {"aciklama": "Sorunsuz."}, "konsol"))
        self.assertIn("kumanda", konsol)
        self.assertLessEqual(len(foto), sorular.EN_COK)

    def test_aciklama_okunmadi_ve_odeme_sorusu_once(self):
        k = sorular.sorular({"baslik": "Sony A7C", "aciklama_var": False,
                             "guven": {"seviye": "orta", "nedenler": ["Havale/kapora isteniyor"]}}, {}, "fotograf")
        self.assertEqual(kodlar(k)[:2], ["odeme", "aciklama"])

    def test_teklif_sorusu_ve_mesaj(self):
        kart = {"baslik": "Sony A7C", "aciklama_var": True,
                "teklif_araligi": {"durum": "oner", "alt": 37250, "ust": 38000, "indirim": 3}}
        liste = sorular.sorular(kart, {"aciklama": "Temiz."}, "fotograf")
        self.assertEqual(liste[-1]["kod"], "teklif")
        self.assertIn("37.250 TL", liste[-1]["soru"])
        m = sorular.mesaj(liste)
        self.assertTrue(m.startswith("Merhaba, ilanınızla ilgileniyorum."))
        self.assertIn("1. ", m)
        self.assertTrue(m.rstrip().endswith("Teşekkürler."))
        self.assertEqual(sorular.mesaj([]), "")


class SorularUygulamaTest(unittest.TestCase):
    def setUp(self):
        self.dizin = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        d = Depo(os.path.join(self.dizin, "ilanlar.db"))
        try:
            for i in self.ilanlar:
                d.kaydet(dict(i))
        finally:
            d.kapat()
        uygulama.baslat(self.dizin)

    def test_oneri_icin_sorular(self):
        p = json.loads(uygulama.sonuc("A7C"))
        q = p["sorular"]
        self.assertEqual(q["id"], p["sonuc"]["oneri"]["id"])
        k = kodlar(q["liste"])
        self.assertNotIn("shutter", k)  # önerinin ilanında 13.900 çekim yazıyor
        self.assertEqual(k[-1], "teklif")
        self.assertIn("Merhaba", q["mesaj"])

    def test_favori_icin_sorular(self):
        p = json.loads(uygulama.sonuc("A7C"))
        ikinci = p["sonuc"]["liste"][1]["id"]
        uygulama.favori_degistir(ikinci, "A7C")
        r = json.loads(uygulama.satici_sorulari(ikinci))
        self.assertTrue(r["liste"])
        self.assertTrue(r["baslik"])
        self.assertIn("hata", json.loads(uygulama.satici_sorulari("yok:1")))


if __name__ == "__main__":
    unittest.main()
