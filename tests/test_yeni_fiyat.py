"""Sıfır fiyat katmanı (K-44): Akakçe arama/ürün sayfası, taksit ve vade farkı, ikinci el ile karşılaştırma."""

import json
import os
import tempfile
import unittest
from unittest import mock

from ikinciel import aktarim, uygulama, yeni_fiyat as y

F = os.path.join(os.path.dirname(__file__), "fixtures")


def oku(*yol):
    with open(os.path.join(F, *yol), encoding="utf-8") as f:
        return f.read()


class AkakceAyristirmaTest(unittest.TestCase):
    def test_arama_urun_basina_en_dusuk_fiyat(self):
        urunler = y.arama_ayristir(oku("akakce", "arama_sony_a7c.html"))
        adlar = {u["ad"]: u for u in urunler}
        self.assertEqual(adlar["Sony A7C Body Aynasız Fotoğraf Makinesi"]["en_dusuk"], 53498)
        self.assertIn("Sony A7C II Body Aynasız Fotoğraf Makinesi", adlar)
        # Eşleştirme: II ve kit ayrı gruplar
        self.assertEqual(y._grup_ve_uygun("Sony A7C Body Aynasız Fotoğraf Makinesi", "A7C"), "tek")
        self.assertIsNone(y._grup_ve_uygun("Sony A7C II Body Aynasız Fotoğraf Makinesi", "A7C"))
        self.assertEqual(y._grup_ve_uygun("Sony A7C + 28-60mm Lens Aynasız Fotoğraf Makinesi", "A7C"), "kit")

    def test_urun_satici_fiyat_taksit(self):
        u = y.urun_ayristir(oku("akakce", "urun_a7c_body_gumus.html"))
        self.assertEqual(len(u["teklifler"]), 16)
        ilk = u["teklifler"][0]
        self.assertEqual((ilk["satici"], ilk["toplam_pesin"]), ("Fotozeynep", 53498))
        self.assertEqual([(p["ay"], p["vade_farki"]) for p in ilk["taksitler"]], [(3, 0.0)])


class TaksitTest(unittest.TestCase):
    def test_vade_farki_ve_bugunku_deger(self):
        planlar = y.taksitleri_coz(["12 x 5.000 TL", "Peşin fiyatına 6 taksit", "9 taksit imkanı"], 54000)
        p12 = next(p for p in planlar if p["ay"] == 12)
        self.assertAlmostEqual(p12["vade_farki"], 60000 / 54000 - 1, places=3)
        self.assertFalse(next(p for p in planlar if p["ay"] == 9)["bilinen"])
        t = y.teklif_degerlendir({"toplam_pesin": 54000, "taksitler": planlar}, 0.03)
        # %3 aylık oranda: vade farksız 6 taksit (bugünkü değer ~48.755) %11 vade farklı 12 taksitten (~49.770) iyi
        self.assertLess(t["etkin_maliyet"], 54000)
        self.assertEqual(t["en_iyi_odeme"], "6 taksit")
        self.assertAlmostEqual(y.bugunku_deger(5000, 12, 0.03), 49770, delta=5)
        self.assertEqual(y.bugunku_deger(1000, 3, 0), 3000)


class KarsilastirmaTest(unittest.TestCase):
    def test_a7c_ikinci_el_daha_ucuz(self):
        with open(os.path.join(F, "a7c_disa_aktarim_4.json"), encoding="utf-8") as f:
            s = aktarim.yeniden_puanla(json.load(f))["sonuc"]
        u = y.urun_ayristir(oku("akakce", "urun_a7c_body_gumus.html"))
        k = y.karsilastir(s, [u], "A7C")
        self.assertEqual(k["karar"], "ikinci_el")
        self.assertEqual(k["en_iyi"]["satici"], "Fotozeynep")
        self.assertEqual(k["ikinci_el_garanti_ay"], 6)
        self.assertGreater(k["fark"], 0)

    def test_sifir_al_yakin_fiyatta(self):
        oneri = {"fiyat": 50000, "grup": "tek", "maddeler": []}
        u = {"ad": "Sony A7C Body", "teklifler": [{"satici": "X", "fiyat": 53000, "kargo": 0, "toplam_pesin": 53000,
                                                  "taksitler": y.taksitleri_coz(["Peşin fiyatına 6 taksit"], 53000)}]}
        k = y.karsilastir({"oneri": oneri}, [u], "A7C")
        self.assertEqual(k["karar"], "sifir")


class UygulamaAkisTest(unittest.TestCase):
    def test_ara_akakce_cekilir_ve_pakete_girer(self):
        uygulama.baslat(tempfile.mkdtemp())
        sayfalar = {"arama": oku("akakce", "arama_sony_a7c.html"), "urun": oku("akakce", "urun_a7c_body_gumus.html")}
        with mock.patch("ikinciel.uygulama.Cekici") as cek:
            cek.return_value.getir.side_effect = lambda url: sayfalar["arama"] if "/arama/" in url else sayfalar["urun"]
            p = json.loads(uygulama.ara("A7C"))
        self.assertTrue(any(d["kaynak"] == "akakce" and d["durum"] == "tamam" for d in p["kaynak_durumu"]))
        self.assertIsNotNone(json.loads(uygulama.ayar_oku())["aylik_oran"])
        r = json.loads(uygulama.ayar_kaydet(json.dumps({"aylik_oran": 0.05, "bilinmeyen": 1})))
        self.assertEqual(r["ayar"]["aylik_oran"], 0.05)
        self.assertNotIn("bilinmeyen", r["ayar"])
