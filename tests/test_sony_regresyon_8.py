"""Sekizinci taramalar (1.8.2, 2026-12-20 23:08): A7 III, A7C, A6400 ve yedek (K-59).

A7 III'te öneri "Sony A7 III Body (766)" 35.000 TL idi: sahibinden'in "Çekim Sayısı 3.000" alanı +5 aldı ama
açıklamada "Shutter 119K" yazıyordu; "1 yıl mağazamız tarafından garantilidir" süresiz garanti sayıldı. Akakçe'de
Pttavm'in 2.149 TL'lik teklifi "Sıfır al" dedirtti. CSV özetinde istek sayıları boştu (Ara'ya yeniden basınca
önceki taramanın sayaçları siliniyordu; "A7C" ile adresteki "a7c" ayrı anahtardı). Sabit hat numaraları maskelenmiyordu."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, normalize, teklif, uygulama, yeni_fiyat

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class SonySekizinciTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.ilanlar = json.load(f)["ilanlar"]
        cls.a7iii = teklif.degerlendir(cls.ilanlar, "a7 iii")

    def kart(self, s, parca):
        return next(k for k in s["liste"] if parca in k["baslik"])

    def test_alan_ve_aciklama_celisirse_yuksek_deklansor(self):
        k = self.kart(self.a7iii, "(766)")
        m = next(m for m in k["maddeler"] if m["tur"] == "shutter")
        self.assertIn("119.000", m["metin"])
        self.assertIn("3.000 de yazıyor", m["metin"])
        self.assertLessEqual(m["puan"], -15)
        self.assertNotEqual(self.a7iii["oneri"]["id"], k["id"])

    def test_magaza_garantisi_suresi(self):
        k = self.kart(self.a7iii, "(766)")
        g = next(m for m in k["maddeler"] if m["tur"] == "garanti")
        self.assertEqual(g["metin"], "Garantisi var (1 yıl)")
        self.assertEqual(teklif._garanti(teklif._katla("1 yıl kullandım, garantili"))[1], "Garantili, süresi yazmıyor")

    def test_celiskili_deklansor_arti_almaz(self):
        p, metin = teklif._shutter(teklif._katla("sony a7 iii çekim sayısı 3.000 aslında shutter 9.000"))
        self.assertLessEqual(p, 0)
        self.assertIn("9.000", metin)
        # "4K çekim" video çözünürlüğüdür
        self.assertEqual(teklif.shutter_sayilari(teklif._katla("4K çekim yapar, shutter 12.000")), [12000])

    def test_harfsiz_sony_model_kodu(self):
        s = teklif.degerlendir(self.ilanlar, "a7 iii")
        basliklar = {k["baslik"] for k in s["liste"]}
        self.assertNotIn("Sony alfa 6400", basliklar)
        self.assertNotIn("Sony 6400 fotoğraf makinası body", basliklar)
        a6400 = {k["baslik"] for k in teklif.degerlendir(self.ilanlar, "Sony A6400")["liste"]}
        self.assertIn("Sony alfa 6400", a6400)

    def test_a7c_ve_a6400_onerileri(self):
        a7c = teklif.degerlendir(self.ilanlar, "A7C")["oneri"]
        self.assertEqual((a7c["fiyat"], a7c["aciklama_var"]), (38500.0, True))
        a6400 = teklif.degerlendir(self.ilanlar, "Sony A6400")["oneri"]
        self.assertEqual(a6400["fiyat"], 28000.0)

    def test_akakce_inanilmaz_ucuz_teklif_elenir(self):
        urun = {"ad": "Sony A7 III Body Aynasız Fotoğraf Makinesi",
                "url": "https://www.akakce.com/fotograf-makinesi/en-ucuz-sony-a7-iii-body-fiyati,1.html",
                "teklifler": [{"satici": "Pttavm", "fiyat": 2149.24, "kargo": 0.0, "toplam_pesin": 2149.24, "metinler": []},
                              {"satici": "Mağaza", "fiyat": 61000.0, "kargo": 0.0, "toplam_pesin": 61000.0, "metinler": []},
                              {"satici": "Mağaza 2", "fiyat": 62500.0, "kargo": 0.0, "toplam_pesin": 62500.0, "metinler": []}]}
        k = yeni_fiyat.karsilastir(self.a7iii, [urun], "a7 iii")
        self.assertEqual(k["en_iyi"]["satici"], "Mağaza")
        self.assertEqual(k["karar"], "ikinci_el")
        self.assertEqual([e["satici"] for e in k["elenen_teklifler"]], ["Pttavm"])
        # Yalnızca inanılmaz ucuz teklif varsa karşılaştırma yapılmaz, nedeni yazılır
        urun["teklifler"] = urun["teklifler"][:1]
        k = yeni_fiyat.karsilastir(self.a7iii, [urun], "a7 iii")
        self.assertIsNone(k["karar"])
        self.assertIn("inanılmayacak kadar ucuz", k["neden"])

    def test_sabit_hat_maskelenir(self):
        self.assertEqual(normalize.maskele("TEL: 02125117662"), "TEL: [gizlendi]")
        self.assertEqual(normalize.maskele("0 (212) 511 76 62 arayın"), "[gizlendi] arayın")
        self.assertEqual(normalize.maskele("İlan No 1355486740"), "İlan No 1355486740")
        with open(YOL, encoding="utf-8") as f:
            self.assertNotIn("02125117662", f.read())


class TaramaSayaciTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        uygulama.baslat(self.d)
        with open(YOL, encoding="utf-8") as f:
            ilanlar = json.load(f)["ilanlar"]
        depo = uygulama._depo()
        try:
            for i in ilanlar:
                if "a7c" in (i["baslik"] or "").lower():
                    depo.kaydet(dict(i))
        finally:
            depo.kapat()

    def test_ara_yeniden_basilinca_sayaclar_kalir_ve_buyuk_kucuk_harf_ayni(self):
        # Tarayıcıda gezilen sayfalar adresteki "a7c" ile sayılır; arama kutusunda "A7C" yazıyor
        uygulama._istatistik_ekle("a7c", liste=5, detay=12, ilan=80, kimlikler=["1", "2", "3"], site_toplam=3)
        self.assertEqual(uygulama.tarama_istatistigi("A7C")["liste_istegi"], 5)
        uygulama.tarama_sifirla("A7C")  # Ara'ya yeniden basıldı
        self.assertEqual(uygulama.tarama_istatistigi("A7C").get("detay_istegi", 0), 0)  # yeni taramanın bütçesi sıfır
        dosyalar = json.loads(uygulama.disa_aktar("A7C"))["dosyalar"]
        with open(dosyalar[0], encoding="utf-8") as f:
            veri = json.load(f)
        satirlar = {s[1]: s[2] for s in aktarim.ozet_satirlari(veri)}
        self.assertEqual(satirlar["liste_sayfasi_istegi"], 5)
        self.assertEqual(satirlar["ilan_sayfasi_istegi"], 12)
        self.assertEqual(satirlar["sitedeki_ilan"], 3)
        self.assertEqual(satirlar["gorulen_ilan"], 3)
        self.assertIn("önceki tarama", satirlar["tarama_kaydi"])


if __name__ == "__main__":
    unittest.main()
