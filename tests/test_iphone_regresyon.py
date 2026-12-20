"""Ekrem'in ilk A7C dışı taraması: "iphone 17 pro max" (1.4.1 ile, 2026-12-20 16:38). K-50.

Sorunlar: "17 promax" yazan 20 ilan "farklı model" sayıldı; öneri yurt dışı (kayıtsız) bir cihazdı; Akakçe sıfır ürünü
olarak şarj kablosu seçildi; fiyata göre artan listenin ilk sayfaları kılıflarla doldu."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, denetim, kategori, teklif, uygulama, yeni_fiyat
from ikinciel.normalize import model_bul

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "iphone17promax_disa_aktarim.json")


class Iphone17Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.veri = json.load(f)
        cls.s = aktarim.yeniden_puanla(cls.veri)["sonuc"]

    def test_promax_yazimlari_ayni_model(self):
        for t in ("İPHONE 17 PROMAX", "ıphone 17 promax", "iPhone 17promax 256", "iphone 17 pm", "İPHONE 17 PMX"):
            self.assertEqual(model_bul(t), "apple iphone 17 pro max", t)
        self.assertFalse(any("promax" in e["neden"] for e in self.s["elenen"]))

    def test_yurt_disi_kayitsiz_ayri_ve_onerilmez(self):
        self.assertEqual(self.s["kategori"], "telefon")
        kayitsiz = [k for k in self.s["liste"] if k["grup"] == "kayitsiz"]
        self.assertGreater(len(kayitsiz), 50)
        self.assertNotEqual(self.s["oneri"]["grup"], "kayitsiz")
        eski = next(k for k in self.s["liste"] if k["baslik"] == "İPHONE 17 PRO MAX 256 GB (KULLANIMA AÇIK)")
        self.assertEqual(eski["grup"], "kayitsiz")
        metinler = [m["metin"] for m in eski["maddeler"]]
        self.assertIn("İthalatçı garantili, süresi yazmıyor", metinler)  # "Resmi (Türkiye)" değil
        self.assertTrue(any(m.startswith("Ekranı değişmiş") for m in metinler))
        self.assertIn("Deformasyon, ezik veya darbe izi var", metinler)
        self.assertNotIn("Kusursuz/çiziksiz deniyor", metinler)

    def test_telefonda_oneri_dogrulanmamissa_uyari(self):
        kodlar = [d["kod"] for d in denetim.oz_denetim(self.s, self.veri["tarama"], None, {})]
        self.assertIn("kayitsiz", kodlar)
        if not self.s["oneri"]["aciklama_var"]:
            self.assertIn("dogrulanmis_yok", kodlar)

    def test_kayit_durumu(self):
        self.assertEqual(kategori.kayit_bul("Alındığı Yer Yurt dışı Garanti İthalatçı Garantili"), "kayitsiz")
        self.assertEqual(kategori.kayit_bul("YD SORUNSUZ İPHONE 17 PROMAX"), "kayitsiz")
        self.assertEqual(kategori.kayit_bul("PİL 91 - SÜRE BİTİK"), "kayitsiz")
        self.assertEqual(kategori.kayit_bul("yurt dışı cihaz, harcı ödendi, e-devlet kayıtlı"), "kayitli")
        self.assertEqual(kategori.kayit_bul("Alındığı Yer Yurt içi"), "kayitli")
        self.assertEqual(kategori.kayit_bul("Apple Türkiye garantili"), "kayitli")
        self.assertIsNone(kategori.kayit_bul("temiz telefon, pil 95"))

    def test_aksesuar_ve_kategori(self):
        self.assertTrue(teklif.aksesuar_mi(teklif._katla("iPhone 17 Pro Max Silikon Kılıf")))
        self.assertTrue(teklif.aksesuar_mi(teklif._katla("Apple Iphone 17 Pro Max Orijinal Usb-C Örgülü Data ve Şarj Kablosu")))
        self.assertFalse(teklif.aksesuar_mi(teklif._katla("iPhone 17 Pro Max Kutulu Hatasız + Orijinal MagSafe Kılıf")))
        self.assertFalse(teklif.aksesuar_mi(teklif._katla("RAPTIC KILIFLI TERTEMİZ 17 PRO MAX")))
        self.assertFalse(teklif.aksesuar_mi(teklif._katla("IPHONE 17 PRO MAX E SİM BÜYÜK BATARYA")))
        self.assertTrue(kategori.aksesuar_yolu_mu("cep-telefonu-aksesuar-aksesuar"))
        self.assertFalse(kategori.aksesuar_yolu_mu("cep-telefonu-aksesuar-cep-telefonu"))
        hamlar = [{"baslik": "iPhone 17 Pro Max Kılıf", "fiyat_ham": "150 TL"}] * 10
        self.assertEqual(uygulama._aday_fiyatlari("iphone 17 pro max", hamlar), [])

    def test_akakce_kablo_sifir_urun_sayilmaz(self):
        kablo = self.veri["sifir_ham"]["urunler"][0]
        self.assertFalse(yeni_fiyat.kategori_uygun(kablo["url"], "iphone 17 pro max"))
        self.assertIsNone(yeni_fiyat._grup_ve_uygun(kablo["ad"], "iphone 17 pro max"))
        self.assertTrue(yeni_fiyat.kategori_uygun(
            "https://www.akakce.com/cep-telefonu/en-ucuz-iphone-17-pro-max-256-gb-fiyati,1.html", "iphone 17 pro max"))
        k = yeni_fiyat.karsilastir(self.s, [kablo], "iphone 17 pro max")
        self.assertTrue(k is None or not k.get("en_iyi"))

    def test_ilk_taramada_akakce_alt_siniri(self):
        uygulama.baslat(tempfile.mkdtemp())
        sifir = {"urunler": [{"ad": "Apple iPhone 17 Pro Max 256 GB", "grup": "tek",
                              "url": "https://www.akakce.com/cep-telefonu/en-ucuz-iphone-17-pro-max-256-gb-fiyati,1.html",
                              "teklifler": [{"toplam_pesin": 92000.0}]}]}
        with open(uygulama._sifir_yolu("iphone 17 pro max"), "w", encoding="utf-8") as f:
            json.dump(sifir, f)
        adres = uygulama._tarayici_adresleri("iphone 17 pro max")["sahibinden"]
        self.assertIn("price_min=23000", adres)


if __name__ == "__main__":
    unittest.main()
