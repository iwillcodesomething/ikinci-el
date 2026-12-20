"""Ekrem'in beşinci gerçek testi (1.4.0, sahibinden + Akakçe, 2026-12-20 13:37): 6 liste + 37 detay (K-45)."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, teklif, uygulama, yeni_fiyat as y

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim_5.json")


class A7CBesinciTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.s = aktarim.yeniden_puanla(cls.veri)["sonuc"]

    def test_akakce_hub_ve_kit_govde_yerine_gecmez(self):
        self.assertIsNone(y._grup_ve_uygun(
            "Juo Type-C ve USB-A 7 Portlu 4xUSB-A 3xType-C 5Gbps USB 3.2 Çoklayıcı Hub Dönüştürücü", "A7C"))
        uygulama.baslat(tempfile.mkdtemp())
        k = uygulama._sifir_karsilastir(self.s, self.veri["sifir_ham"], "A7C")
        # Telefonda yalnızca kit ürün sayfası vardı: gövde önerisiyle karşılaştırılmaz, nedeni yazılır
        self.assertIsNone(k["karar"])
        self.assertIn("sıfır ürün bulunamadı", k["neden"])

    def test_arama_kayitlari_karismaz(self):
        # İki ürün: ilkinde adres yok; eskiden ilk ürünün adı ikinci ürünün adresiyle eşleşiyordu
        html = ('{"code":[0,1],"price":[0,50000],"name":[0,"Sony A7C Body"],"hasGraph":[0,true]}],'
                '[0,{"code":[0,2],"price":[0,958],"name":[0,"Juo USB-A 7 Portlu Hub"],'
                '"url":[0,"/usb-cogaltici/en-ucuz-juo-hub-fiyati,2.html"]}]')
        urunler = y.arama_ayristir(html)
        self.assertEqual([(u["ad"], u["url"].rsplit("/", 1)[-1]) for u in urunler],
                         [("Juo USB-A 7 Portlu Hub", "en-ucuz-juo-hub-fiyati,2.html")])

    def test_iki_kez_okunamayan_kesinlikten_cikar(self):
        olasi = self.s["olasi_birinci_okunmadi"]
        if not olasi:
            self.skipTest("olası birinci yok")
        harita = {k["id"]: k for k in self.s["liste"]}
        sayilar = {harita[olasi[0]]["url"]: 2}
        self.assertEqual(uygulama._okunamayanlar(self.s, sayilar), [olasi[0]])

    def test_siralanmamis_sayfa_tespiti(self):
        uygulama.baslat(tempfile.mkdtemp())
        sayfa = lambda f: [{"baslik": "Sony A7C Body", "fiyat_ham": f"{f} TL"}] * 3  # noqa: E731
        uygulama._istatistik_ekle("A7C", liste=1, sayfa={"en_dusuk": 40000})
        uygulama._istatistik_ekle("A7C", liste=1, sayfa={"en_dusuk": 35000})
        self.assertEqual(len(uygulama.tarama_istatistigi("A7C")["sayfalar"]), 2)
        self.assertEqual(uygulama._aday_fiyatlari("A7C", sayfa(42000)), [42000.0] * 3)
