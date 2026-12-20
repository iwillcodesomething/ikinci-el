"""Ekrem'in üçüncü gerçek testi (1.3.1, sahibinden "A7C", 2026-12-20 12:52): 3 liste + 16 detay (K-42)."""

import json
import os
import unittest

from ikinciel import aktarim, teklif
from ikinciel.normalize import durum_bul

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim_3.json")


class A7CUcuncuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.s = aktarim.yeniden_puanla(cls.veri)["sonuc"]
        cls.liste = {k["baslik"]: k for k in cls.s["liste"]}

    def metinler(self, baslik):
        return [m["metin"] for m in self.liste[baslik]["maddeler"]]

    def test_yanlis_sifir(self):
        self.assertNotIn("Sıfır / kutusu açılmamış", self.metinler("Sony A7C + SmallRig Cage"))
        self.assertNotIn("Sıfır / kutusu açılmamış", self.metinler("7 Aylık sıfır gibi sony garantili"))
        self.assertNotEqual(durum_bul("nisan ayında sıfır kutulu garantili aldım"), "sifir")
        self.assertNotEqual(durum_bul("SIFIR", "Durumu İkinci El"), "sifir")
        self.assertEqual(durum_bul("SONY A7C II BODY SIFIR KAPALI KUTU"), "sifir")

    def test_shutter_dik_egri(self):
        self.assertTrue(any(x.startswith("Shutter sayısı yüksek (99.080") for x in self.metinler("Sony A7C Body Aynasız Fotoğraf Makinesi (837)")))
        m = [x for x in self.liste["Sony A7C Body Aynasız Fotoğraf Makinesi (837)"]["maddeler"] if x["tur"] == "shutter"][0]
        self.assertEqual(m["puan"], -17)  # ömrün %50'si (K-55)
        self.assertEqual(teklif._shutter("a7c shutter 60k")[0], -8)

    def test_garanti_suresi_ve_ekstralar(self):
        m = self.metinler("Sony A7C =1 Yıl Garantili + Ekstralı =")
        self.assertIn("Garantisi var (1 yıl)", m)
        self.assertIn("Ekstralar: yedek batarya, şarj aleti, çanta", m)
        self.assertGreater(teklif._garanti("1 yil garantili")[0], teklif._garanti("6 ay garantili")[0])
        self.assertGreater(teklif._garanti("6 ay garantili")[0], teklif._garanti("garanti var")[0])

    def test_olasi_birinciler_listelenir(self):
        # Açıklaması okunmamış ve okununca öneriyi geçebilecek gövdeler "olası birinci" sayılır, detay sırasına girer
        olasi = set(self.s["olasi_birinci_okunmadi"])
        self.assertIn(self.liste["sony a7c"]["id"], olasi)
        self.assertIn(self.liste["Sony A7C Body Aynasız Fotoğraf Makinesi - Sıfır Sayılır"]["id"], olasi)
        for k in self.s["liste"]:
            if k["aciklama_var"]:
                self.assertNotIn(k["id"], olasi)
        self.assertGreater(self.liste["sony a7c"]["ust_sinir"], self.s["oneri"]["puan"])
