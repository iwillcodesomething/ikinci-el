"""Ekrem'in dördüncü gerçek testi (1.3.2, sahibinden "A7C", 2026-12-20 13:04): 8 liste + 16 detay, 25 olası birinci okunmadı (K-43)."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, teklif, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim_4.json")


class A7CDorduncuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.s = aktarim.yeniden_puanla(cls.veri)["sonuc"]

    def test_sablon_ilanlar_yuksek_supheli_ve_inc_surum_degil(self):
        for no in ("846862120", "846765243", "846836165"):
            k = next(k for k in self.s["liste"] if no in (k.get("url") or ""))
            self.assertEqual(k["supheli"], "yüksek", k["baslik"])
            self.assertFalse(k["uygun"])
        self.assertFalse(any("III" in e["neden"] for e in self.s["elenen"]))

    def test_detay_sirasi_tum_olasi_birincileri_kapsar(self):
        uygulama.baslat(tempfile.mkdtemp())
        depo = uygulama._depo()
        for i in aktarim.ilanlari_cikar(self.veri):
            depo.kaydet(i)
        depo.kapat()
        sira = uygulama._detay_sirasi("A7C", "www.sahibinden.com", adet=uygulama.DETAY_BUTCESI)
        harita = {k["id"]: k for k in self.s["liste"]}
        olasi_url = {harita[i]["url"] for i in self.s["olasi_birinci_okunmadi"]}
        self.assertTrue(olasi_url <= set(sira))
        self.assertGreaterEqual(uygulama.DETAY_BUTCESI, 40)

    def test_erken_durma_sayfadaki_aksesuar_fiyatina_takilmaz(self):
        uygulama.baslat(tempfile.mkdtemp())
        depo = uygulama._depo()
        for i in aktarim.ilanlari_cikar(self.veri):
            depo.kaydet(i)
        depo.kapat()
        sayfa = [{"baslik": "Sony A7C Body", "fiyat_ham": "56.000 TL"},
                 {"baslik": "Sony A7C SmallRig Cage", "fiyat_ham": "2.500 TL"},
                 {"baslik": "Sony A7C II Body", "fiyat_ham": "40.000 TL"}]
        self.assertIsNotNone(uygulama._erken_durma("A7C", sayfa, "sahibinden"))

    def test_sonraki_sayfa_siralamayi_korur(self):
        u = uygulama._url_param("https://www.sahibinden.com/arama?query_text=A7C&pagingOffset=50", sorting="price_asc")
        self.assertIn("sorting=price_asc", u)
