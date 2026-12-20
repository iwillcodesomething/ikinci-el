"""Ekrem'in ilk gerçek testi (sahibinden, "A7C", 2026-12-20): dışa aktarım dosyası regresyon örneği (K-38).

Dosyada satıcı bilgisi yoktur; yalnızca ilan başlığı, fiyatı, adresi ve motorun o günkü puanları vardır.
"""

import json
import os
import unittest

from ikinciel import aktarim, teklif

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim.json")


class A7CRegresyonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.sonuc = aktarim.yeniden_puanla(cls.veri)["sonuc"]
        cls.liste = {k["baslik"]: k for k in cls.sonuc["liste"]}
        cls.elenen = {e["baslik"]: e["neden"] for e in cls.sonuc["elenen"]}

    def test_arti_isareti_plus_surum_sayilmaz(self):
        for b in ("Temiz Sony A7C + 64Gb 200MB/s Sandisk Hafıza Kartı", "Sony A7C + SmallRig Cage",
                  "Sony a7c + sigma 28-70 mm", "Sony A7C =1 Yıl Garantili + Ekstralı =", "7505 SHUTTERDA A7C+SAMYANG 24MM T1.9"):
            self.assertIn(b, self.liste, b)
        self.assertFalse(any("plus" in n for n in self.elenen.values()))

    def test_a7c_ii_ayri_model(self):
        for b in ("Sony A7c II Sıfırdan Farksız", "Sony a7cii Garantisi Devam (Sony Türkiye)", "Sony a7c2",
                  "sony a7c 2 çiziksiz az kullanılmış", "Sony A7CII Body", "SONY A7 C II BODY SIFIR ACILMAMIŞ KUTUSUNDA"):
            self.assertEqual(self.elenen.get(b), "Farklı sürüm (II)", b)
        self.assertLess(self.sonuc["istatistik"]["medyan"], 46000)

    def test_aksesuarlar_elenir(self):
        self.assertTrue(self.elenen["NB A7C 17-32 inç 2Lİ MONİTÖR AYAĞI (SIFIR)"].startswith("Farklı kategori"))
        self.assertTrue(self.elenen["Sony A7C SmallRig 3081B Cage"].startswith(("Farklı kategori", "Aksesuar")))
        self.assertGreater(self.sonuc["istatistik"]["alt_sinir"], 0)

    def test_lensli_set_ayri_kiyaslanir_ve_oneri_govde(self):
        k = self.liste["SONY A7C , SONY 28-60MM F4-5.6 GÖVDE VE LENS SIFIR."]
        self.assertTrue(k["set"])
        self.assertEqual(k["grup"], "kit")
        self.assertIn("set", k["maddeler"][0]["metin"])
        self.assertFalse(self.sonuc["oneri"]["set"])
        # Bu dosyada yalnızca 2 kit lensli set var: kıyas için az, en iyi set kartı çıkmaz
        self.assertIsNone(self.sonuc["en_iyi_set"])

    def test_sifir_gibi_sifir_sayilmaz(self):
        metinler = [m["metin"] for m in self.liste["Sony A7C sıfır gibi"]["maddeler"]]
        self.assertNotIn("Sıfır / kutusu açılmamış", metinler)
        self.assertIn("Durumu çok iyi", metinler)

    def test_aralikli_model_yazimi(self):
        self.assertIn("SONY A 7 C BODY", self.liste)

    def test_kamera_alanlari(self):
        m = [x["metin"] for x in self.liste["Sony A7C Body 2081 Shutter Faturalı Resmi Garantili Sıfır Gibi"]["maddeler"]]
        self.assertTrue(any(x.startswith("Shutter sayısı düşük (2.081; tahmini ömrün %1'i") for x in m))
        self.assertIn("Resmi (Türkiye) garantili, süresi yazmıyor", m)
        self.assertIsNone(self.liste["Sony a7c silver, Sony 24-105 f4 Lens, Lexar 128GB hafıza kartı"]["hafiza_gb"])
        self.assertIn("Garantisi var (1 yıl)", [x["metin"] for x in self.liste["Sony A7C =1 Yıl Garantili + Ekstralı ="]["maddeler"]])

    def test_okunmamis_oneri_isaretlenir(self):
        self.assertTrue(self.sonuc["oneri_dogrulanmadi"])

    def test_meta_aciklama_yok_sayilir(self):
        ilan = {"id": "x", "baslik": "Sony A7C", "fiyat": 40000, "aciklama": "Sony A7C 40.000 TL'ye alışverişte ilk adres sahibinden.com'da"}
        self.assertEqual(teklif._metin_duzelt(ilan)["aciklama"], "")
