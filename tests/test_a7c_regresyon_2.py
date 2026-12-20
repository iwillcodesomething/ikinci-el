"""Ekrem'in ikinci gerçek testi (1.3.0, sahibinden "A7C", 2026-12-20 12:35): 3 liste + 2 detay isteği, 131 ilan (K-41)."""

import json
import os
import unittest

from ikinciel import aktarim, teklif

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim_2.json")


class A7CIkinciTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.s = aktarim.yeniden_puanla(cls.veri)["sonuc"]
        cls.liste = {k["baslik"]: k for k in cls.s["liste"]}
        cls.elenen = {e["baslik"]: e["neden"] for e in cls.s["elenen"]}

    def metinler(self, baslik):
        return [m["metin"] for m in self.liste[baslik]["maddeler"]]

    def test_shutter_egrisi(self):
        # K-55: kalan ömre göre (A7C ≈ 200 bin çekim)
        self.assertTrue(any(x.startswith("Shutter sayısı yüksek (61.000; tahmini ömrün %30'u") for x in self.metinler("Sony A7C Kutulu Faturalı 61 bin Shutter")))
        self.assertTrue(any(x.startswith("Shutter sayısı düşük (13.900; tahmini ömrün %7'si") for x in self.metinler("SONY A7C BODY 13900 çekimde FOTOCENTER DAN")))
        self.assertTrue(any(x.startswith("Shutter sayısı düşük (22.000; tahmini ömrün %11'i") for x in self.metinler("Sony A7C Body / Shutter 22k / Takasli / Garantili")))
        self.assertEqual(teklif._shutter("sony a7c shutter 160k")[0], -20)

    def test_cok_lensli_set_ayri_grup(self):
        for b in ("Sony A7C + Sony28-60 + Tamron 70-300", "Sony a7c body + Sony 85mm 1.8",
                  "Sony a7c + Sony 50mm f1.2 lens full set", "Sony a7c + sigma 28-70 mm"):
            self.assertEqual(self.liste[b]["grup"], "ek_lens", b)
            self.assertFalse(self.liste[b]["uygun"])
        for b in ("Sony A7c + 28-60mm lens", "Sony A7C + 28-60mm Kit (459)", "SONY A7C , SONY 28-60MM F4-5.6 GÖVDE VE LENS SIFIR."):
            self.assertEqual(self.liste[b]["grup"], "kit", b)
        self.assertEqual(self.s["en_iyi_set"]["grup"], "kit")

    def test_modeli_baslikta_olmayan_elenmez(self):
        for b in ("7 Aylık sıfır gibi sony garantili", "ilk sahibinden sıfır gibi"):
            self.assertTrue(self.liste[b]["model_belirsiz"], b)
            self.assertFalse(self.liste[b]["uygun"])
        for b in ("SONY A7 C2 BODY SIFIR KAPALI KUTU İMAJ FOTOĞRAFÇILIKTAN", "Sony A7 c2"):
            self.assertEqual(self.elenen[b], "Farklı sürüm (II)")

    def test_model_aciklamada_dogrulaninca_aday(self):
        ilan = dict(next(k["ilan"] for k in self.veri["kayitlar"] if k["ilan"]["baslik"] == "7 Aylık sıfır gibi sony garantili"))
        ilan["aciklama"] = "Marka Sony Model Alpha a7C Garanti Var Kimden Bireysel"
        diger = [k["ilan"] for k in self.veri["kayitlar"] if k["ilan"]["id"] != ilan["id"]]
        s = teklif.degerlendir(diger + [ilan], "A7C")
        k = next(k for k in s["liste"] if k["id"] == ilan["id"])
        self.assertFalse(k["model_belirsiz"])
        self.assertTrue(k["uygun"])

    def test_magaza_elden_teslimde_havale_hafif(self):
        sup = [m for m in self.liste["Sony A7C Body / Shutter 22k / Takasli / Garantili"]["maddeler"] if m["tur"] == "supheli"]
        self.assertGreaterEqual(sup[0]["puan"], -3)

    def test_oneri_basta_ve_govde(self):
        self.assertEqual(self.s["liste"][0]["id"], self.s["oneri"]["id"])
        self.assertEqual(self.s["oneri"]["grup"], "tek")

    def test_garanti_alti_ay(self):
        self.assertIn("Garantisi var (6 ay)", self.metinler("Sony A7C Body / Shutter 22k / Takasli / Garantili"))
