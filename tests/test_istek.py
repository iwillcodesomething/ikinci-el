"""Arama kutusuna yazılan bütçe, şehir ve sohbet sözleri (K-93)."""

import json
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from ikinciel import denetim, istek, kaynaklar, kriter, teklif, uygulama, yeni_fiyat
from tests.test_denetim_270 import DJI, SCO, TEL, ilan, tara

SONY = "sony_yedek_8.json"


def pazar(konumlar=("",) * 8):
    return [dict(ilan("Sony A7C Body", 40000 + 1000 * n, id=f"a{n}"), konum=k) for n, k in enumerate(konumlar)]


class Ayirma(unittest.TestCase):
    def esit(self, yazilan, urun, en_cok=None, en_az=None, sehir=None):
        self.assertEqual(istek.ayir(yazilan), istek.Istek(urun, en_cok, en_az, sehir), yazilan)

    def test_butce(self):
        for y in ("sony a7c 40000 tl altı", "sony a7c 40 bin altı", "sony a7c en fazla 40.000", "sony a7c max 40000 tl", "40 bine kadar sony a7c",
                  "sony a7c 40.000 TL'nin altında", "sony a7c 40k altı", "sony a7c 40 bin lira bütçem var", "sony a7c 40000₺", "sony a7c 40.000'e kadar"):
            self.esit(y, "sony a7c", 40000)
        self.esit("iphone 17 pro max max 60 bin", "iphone 17 pro max", 60000)
        self.esit("iphone 17 pro max 60 bin", "iphone 17 pro max", 60000)
        self.esit("en fazla 1,5 milyon tl egea", "egea", 1500000)

    def test_aralik_ve_alt_sinir(self):
        for y in ("ipad air 5 10-15 bin tl", "ipad air 5 10 bin 15 bin arası", "ipad air 5 10000 ile 15000 arası", "ipad air 5 10.000-15.000 tl"):
            self.esit(y, "ipad air 5", 15000, 10000)
        self.esit("rolex 126610 200 bin tl üstü", "rolex 126610", None, 200000)

    def test_butce_olmayan_sayilar(self):
        for y in ("iphone 17 pro max 512", "iphone 15 pro", "sony 28-70 2.8", "tamron 17-28", "playstation 5 2020 model", "audi a3 2015-2018 arası",
                  "sony a7 iii 10 bin shutter altı", "a7 iii en fazla 20 bin çekim", "vestel 12000 btu klima", "powerbank 20000 mah", "iphone 16 altı",
                  "iphone 15 pil en az 90", "sony 6400", "egea 100 bin km altı", "xiaomi 13t 256 gb", "sony wh-1000xm5", "rtx 4070"):
            self.esit(y, y)
        self.esit("rtx 4070 20.000 tl altı", "rtx 4070", 20000)
        self.esit("sony a7 iii 28-70 60000 altı", "sony a7 iii 28-70", 60000)
        self.esit("fiat egea 2019 500 bin tl altı", "fiat egea 2019", 500000)

    def test_para_sozu_olmadan_tutar(self):
        self.esit("mercedes c 180 izmir 1.5 milyon", "mercedes c 180", 1500000, sehir="İzmir")
        self.esit("samsung s24 ultra 45k", "samsung s24 ultra", 45000)
        self.esit("sony a7c 40.000", "sony a7c", 40000)
        self.esit("elektrikli scooter 10.000", "elektrikli scooter", 10000)
        self.esit("iphone 17 pro max 50000", "iphone 17 pro max", 50000)
        self.esit("iphone 17 pro max 50000 izmir", "iphone 17 pro max", 50000, sehir="İzmir")
        self.esit("rtx 4070 20000", "rtx 4070", 20000)
        for y in ("4k kamera", "canon r6 4k", "insta360 x4 8k", "blackmagic ursa 12k", "dji 5.4k", "rtx 4070", "rtx 5090", "i5 12500", "i9 14900k", "i9 14900k altı", "i7 12700k",
                  "ryzen 7 5800x", "rolex 126610", "sony 6400", "canon 2000d", "anker powerbank 20.000", "xiaomi powerbank 20000", "anker 20000",
                  "vestel klima 12000", "vestel 12000", "18k altın kolye", "sony a7 iii 12.500 shutter", "sony a7 iii 20k shutter", "galaxy s24 5000 mah",
                  "sigma 50mm 1.4", "nikon z 24-200", "playstation 5 825 gb", "iphone 15 128", "macbook m3 1000 gb"):
            self.esit(y, y)

    def test_sehir(self):
        self.esit("sony a7 iii ankara", "sony a7 iii", sehir="Ankara")
        self.esit("İstanbul'da sony a7 iii", "sony a7 iii", sehir="İstanbul")
        self.esit("sony a7 iii izmir 40 bin altı", "sony a7 iii", 40000, sehir="İzmir")
        self.esit("van'da bisiklet", "bisiklet", sehir="Van")
        for y in ("vans ayakkabı", "lego batman", "ankara", "ordu", "usaka kablo"):
            self.esit(y, y)

    def test_sohbet(self):
        for y in ("sony a7 iii almak istiyorum", "sony a7 iii arıyorum", "sony a7 iii sahibinden", "sony a7 iii var mı", "sony a7 iii ne kadar",
                  "sony a7 iii lazım acil", "bana en iyi sony a7 iii bul"):
            self.esit(y, "sony a7 iii")


class Oneri(unittest.TestCase):
    def test_bildirilen_aramalar(self):
        for dosya, temel, aramalar, sinir in (
                (SONY, "sony a7c", ("40000 tl altı", "40 bin altı", "en fazla 45000", "max 45000 tl"), 45000),
                (SONY, "sony a7 iii", ("ankara", "sahibinden", "mağazadan", "almak istiyorum"), None),
                (SCO, "elektrikli scooter", ("10000 tl altı", "15 bin altı"), 15000), (DJI, "dji neo", ("10000 tl altı",), 10000)):
            beklenen = tara(dosya, temel)["oneri"]["id"]
            for ek in aramalar:
                s = tara(dosya, f"{temel} {ek}")
                self.assertEqual(s["oneri"]["id"], beklenen, ek)
                self.assertTrue(not sinir or all(i["fiyat"] <= sinir for i in s["liste"]))
        for ek, sinir in (("50000 tl altı", 50000), ("en fazla 45 bin", 45000)):
            s = tara(TEL, f"iphone 17 pro max {ek}")
            self.assertTrue(s["liste"] and all(i["fiyat"] <= sinir for i in s["liste"]))
        self.assertEqual(tara(TEL, "iphone 17 pro max %100 pil")["oneri"]["id"], tara(TEL, "iphone 17 pro max pil 100")["oneri"]["id"])

    def test_kiyas_butceden_etkilenmez(self):
        """Ortanca bütün ilanlardan hesaplanır; bütçe yalnızca kimin önerileceğini belirler."""
        self.assertEqual(teklif.degerlendir(pazar(), "sony a7c 42 bin altı")["istatistik"], teklif.degerlendir(pazar(), "sony a7c")["istatistik"])

    def test_sehir_konuma_gore(self):
        k = ["Ankara, Çankaya"] * 6 + ["İzmir, Konak", ""]
        s = teklif.degerlendir(pazar(k), "sony a7c izmir")
        self.assertEqual((s["oneri"]["id"], s["istek"]["konum_belirsiz"]), ("a6", False))
        # O şehirde ilan yok: başka şehirdeki de, konumu yazmayan da önerilmez; nedeni söylenir
        s = teklif.degerlendir(pazar(k), "sony a7c bursa")
        self.assertIsNone(s["oneri"])
        self.assertTrue(s["istek"]["oneri_yok"] and s["istek"]["elenen"] == 7)
        self.assertIn("istek_yok", [d["kod"] for d in denetim.oz_denetim(s, {}, None)])

    def test_konum_hic_okunmamissa_uyarir(self):
        s = teklif.degerlendir(pazar(), "sony a7c bursa")
        self.assertTrue(s["oneri"] and s["istek"]["konum_belirsiz"])
        self.assertTrue(any("Konum yazmıyor" in m["metin"] for m in s["oneri"]["maddeler"]))
        self.assertIn("konum_belirsiz", [d["kod"] for d in denetim.oz_denetim(s, {}, None)])

    def test_uyan_ilan_yoksa_nedeni_yazar(self):
        s = teklif.degerlendir(pazar(), "sony a7c 20 bin altı")
        d = denetim.oz_denetim(s, {}, None)
        self.assertEqual((s["liste"], s["istek"]["elenen"], [x["kod"] for x in d]), ([], 8, ["istek_yok"]))
        self.assertIn("20.000", d[0]["metin"])


    def test_aranan_hafiza_butce_ustundeyse_baskasi_onerilmez(self):
        s = tara(TEL, "iphone 17 pro max 512gb 50 bin altı")
        self.assertTrue(s["oneri"] is None and s["istek"]["oneri_yok"])
        self.assertEqual(tara(TEL, "iphone 17 pro max 512gb 60 bin altı")["oneri"]["hafiza_gb"], 512)


class KayitliOlcut(unittest.TestCase):
    def test_kayitli_secim_degismez(self):
        kayitli = {"butce": 42000.0, "sehir": "Ankara", "cizik": "kabul_etmem"}
        k = kriter.birlestir(kayitli, istek.ayir("sony a7c 45 bin altı izmir"))
        self.assertEqual(k, {"butce": 42000.0, "sehir": "İzmir", "cizik": "kabul_etmem"})
        self.assertEqual(kayitli, {"butce": 42000.0, "sehir": "Ankara", "cizik": "kabul_etmem"})
        self.assertEqual(kriter.birlestir(kayitli, istek.ayir("sony a7c")), kayitli)
        s = teklif.degerlendir(pazar(), "sony a7c 45 bin altı", kriterler={"butce": 42000.0})
        self.assertTrue(all(i["fiyat"] <= 42000 for i in s["liste"]))


class SiteAramasi(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())

    def test_siteye_yalniz_urun_gider(self):
        q = parse_qs(urlparse(uygulama._tarayici_adresleri("sony a7c 40 bin altı ankara")["sahibinden"]).query)
        self.assertEqual((q["query_text"], q["price_max"]), (["sony a7c"], ["40000"]))
        q = parse_qs(urlparse(uygulama._tarayici_adresleri("sony a7c 30-40 bin arası")["sahibinden"]).query)
        self.assertEqual((q["query_text"], q["price_min"], q["price_max"]), (["sony a7c"], ["30000"], ["40000"]))
        self.assertNotIn("price_max", uygulama._tarayici_adresleri("sony a7c")["sahibinden"])
        self.assertEqual(yeni_fiyat.akakce_arama_url("sony a7c 40 bin altı"), yeni_fiyat.akakce_arama_url("sony a7c"))
        k = kaynaklar.KAYNAKLAR["getmobil"]
        self.assertEqual(k.arama_url("iphone 17 pro max izmir 50 bin altı"), k.arama_url("iphone 17 pro max"))

    def test_kayitli_butce_siteye_dar_olan_gider(self):
        uygulama.kriter_kaydet("sony a7c", json.dumps({"butce": "35000"}))
        q = parse_qs(urlparse(uygulama._tarayici_adresleri("sony a7c 40 bin altı")["sahibinden"]).query)
        self.assertEqual(q["price_max"], ["35000"])
        self.assertEqual(json.loads(uygulama.kriter_tanimlari("sony a7c 40 bin altı"))["secimler"], {"butce": 35000.0})

    def test_tarama_yazilan_aramayla_degerlendirilir(self):
        uygulama._aramayi_kaydet("Sony A7C 40 bin altı")
        adres = uygulama._tarayici_adresleri("Sony A7C 40 bin altı")["sahibinden"]
        self.assertEqual(uygulama._sorgu_url(adres), "Sony A7C 40 bin altı")
        self.assertEqual(uygulama._sorgu_url("https://www.sahibinden.com/arama?query_text=canon+r6"), "canon r6")
        uygulama.tarama_sifirla(uygulama._sorgu_url(adres))
        self.assertEqual(uygulama._tarama_anahtari("Sony A7C 40 bin altı"), uygulama._tarama_anahtari("sony a7c"))


if __name__ == "__main__":
    unittest.main()
