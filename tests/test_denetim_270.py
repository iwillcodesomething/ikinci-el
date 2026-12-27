"""2.7.0 denetiminde bulunan yanlış öneriler (K-88). Kurallar ürüne özel değildir: her neden hem gerçek taramadaki
aramayla hem de başka ürünlerle sınanır."""

import os
import sys
import unittest

from ikinciel import denetim, renk, teklif, tur
from ikinciel.normalize import hafiza_bul, marka_bul, model_bul

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "araclar"))
import dogruluk  # noqa: E402

TEL = "iphone17promax_disa_aktarim_2.json"
DJI = "dji_disa_aktarim.json"
SCO = "elektrikli_scooter_disa_aktarim.json"
_dosyalar = {}


def tara(dosya, sorgu):
    if dosya not in _dosyalar:
        _dosyalar[dosya] = dogruluk._ilanlar(dosya)
    return teklif.degerlendir(_dosyalar[dosya], sorgu)


def ilan(baslik, fiyat=10000, id="x", aciklama="", url=""):
    return {"id": id, "baslik": baslik, "fiyat": fiyat, "url": url, "kaynak": "t", "aciklama": aciklama,
            "marka": marka_bul(baslik), "model": model_bul(baslik, marka_bul(baslik)), "hafiza_gb": hafiza_bul(baslik)}


class Ortak(unittest.TestCase):
    def elenir(self, baslik, sorgu, **k):
        self.assertIsNotNone(teklif.eleme_nedeni(ilan(baslik, **k), sorgu), f"{baslik} | {sorgu}")

    def kalir(self, baslik, sorgu, **k):
        self.assertIsNone(teklif.eleme_nedeni(ilan(baslik, **k), sorgu), f"{baslik} | {sorgu}")


class NumaraTest(Ortak):
    def test_gercek_tarama_devir_sayisi(self):
        # "17 PRO MAX … DEVİR 15", "17 PROMAX … DEVİR 14 15 GÜNLÜK" öneri oluyordu; taramada 14 ve 15 ilanı yok
        self.assertIsNone(tara(TEL, "iphone 15")["oneri"])
        self.assertIsNone(tara(TEL, "iphone 14")["oneri"])

    def test_olcum_degeri_model_numarasi_degil(self):
        for b in ("Tertemiz telefon devir 15", "Hatasız pil 15", "Kutulu garanti 15", "15 taksit imkanı"):
            self.elenir(b, "iphone 15")
        self.elenir("Mi band devir 8 kez", "xiaomi mi band 8")
        self.kalir("Tertemiz 15 128 GB", "iphone 15")
        self.kalir("PİL 100 17 PRO MAX", "iphone 17 pro max")
        self.kalir("KUSURSUZ PİL 17 PRO MAX", "iphone 17 pro max")

    def test_baslik_baska_numara_yaziyor(self):
        self.elenir("16 PRO 256 GB 15 ile takas olur", "iphone 15")
        self.kalir("15 PRO 256 GB", "iphone 15 pro")

    def test_ondalik_ve_aralik(self):
        b = 'Hover-1 All-Star 6.5" Elektrikli Kaykay'
        self.assertFalse(teklif.sayi_model_mi(teklif.baslik_hazirla(b, "x 5"), "5"))
        self.assertFalse(teklif.sayi_model_mi(" elektrikli scooter 5 10 defa binildi ", "5"))
        self.assertTrue(teklif.sayi_model_mi(" osmo action 4 2 aylik ", "4"))
        self.assertTrue(teklif.sayi_model_mi(" canon 50mm 1.8 stm ", "8", "canon 50mm 1.8"))

    def test_e_sim_17e_degil(self):
        self.assertIsNone(tara(TEL, "iphone 17e")["oneri"])
        self.elenir("Hatasız devir 17 e simli fiziki sim yok", "iphone 17e")
        self.assertEqual(model_bul("iPhone 17 E SİM 256"), "apple iphone 17")
        self.assertEqual(model_bul("iPhone 17e 128"), "apple iphone 17 e")
        self.kalir("17E 128 GB sıfır", "iphone 17e")

    def test_pro_max_yazim_hatasi(self):
        self.elenir("17 puromakx", "iphone 17")
        self.kalir("pil 91 17 pıro max", "iphone 17 pro max")


class MarkaTest(Ortak):
    def test_gercek_tarama(self):
        self.assertIsNone(tara(SCO, "xiaomi scooter 5")["oneri"])

    def test_marka_yoksa_ayirt_eden_kanit_gerekir(self):
        self.elenir("Elektrikli scooter 5 tertemiz", "xiaomi scooter 5")
        self.elenir("Robot süpürge 10 temiz", "xiaomi robot süpürge 10")
        self.kalir("Mi Electric Scooter 5", "xiaomi scooter 5")
        self.kalir("Mini 4 pro hatasız", "dji mini 4 pro")
        self.kalir("A7 S III temiz", "sony a7s iii")


class SeriTest(Ortak):
    def test_fpv_gozlugu_drone_degil(self):
        self.assertIsNone(tara(DJI, "dji fpv")["oneri"])
        self.elenir("DJI Goggles N3 FPV Drone Gözlüğü", "dji fpv")
        self.kalir("DJI FPV drone temiz", "dji fpv")

    def test_numarasiz_seri_aramasi(self):
        # İlk nesil Avata ilanı yok: Avata 2 ile Avata 360 arasından tek öneri yapılmaz, modele göre liste verilir
        s = tara(DJI, "dji avata")
        self.assertIsNone(s["oneri"])
        self.assertEqual(s["marka_sorgusu"], "dji")
        self.assertTrue({"DJI Avata 2", "DJI Avata 360"} <= {m["ad"] for m in s["modeller"]})
        self.elenir("Nintendo Switch 2 kutulu", "nintendo switch")
        self.elenir("Kindle Paperwhite 5", "kindle paperwhite")
        self.kalir("Nintendo Switch 32 GB", "nintendo switch")
        self.kalir("Kindle Paperwhite 8 GB", "kindle paperwhite")
        self.kalir("IKEA Kivik 3'lü koltuk", "ikea kivik")

    def test_numarasiz_model_varsa_ondan_secilir(self):
        il = [ilan("DJI Avata temiz", 20000, "a"), ilan("DJI Avata 2", 9000, "b"), ilan("DJI Avata 360", 8000, "c")]
        self.assertEqual(teklif.degerlendir(il, "dji avata")["oneri"]["id"], "a")

    def test_yalniz_parca(self):
        self.elenir("DJI Neo Orijinal Batarya ve Şarj Hub Seti", "dji neo")
        self.kalir("DJI Neo + batarya", "dji neo")
        self.kalir("GARANTİLİ DJI NEO (BATARYA 3 DOLUM)", "dji neo")
        self.assertIsNone(tur.yalniz_parca_mi("iPhone 13 pil 92", ["iphone", "13"]))


class RenkTest(Ortak):
    def test_gercek_tarama(self):
        for sorgu, aile in (("turuncu", "turuncu"), ("mavi", "mavi"), ("gümüş", "gümüş")):
            o = tara(TEL, "iphone 17 pro max " + sorgu)["oneri"]
            i = next(x for x in _dosyalar[TEL] if x["id"] == o["id"])
            self.assertIn(aile, renk.ilan_renkleri(i, "iphone 17 pro max"), o["baslik"])

    def test_ayirma(self):
        self.assertEqual(renk.renk_ayir("iPhone 17 Pro Max Kozmik Turuncu"), ({"turuncu"}, "iPhone 17 Pro Max"))
        self.assertEqual(renk.renk_ayir("siyah elektrikli scooter")[1], "elektrikli scooter")
        self.assertTrue(tur.tur_sorgusu_mu("siyah elektrikli scooter"))
        for s in ("gopro hero 12 black", "beyaz eşya", "mavi jean", "siyah", "dji mini 4"):
            self.assertEqual(renk.renk_ayir(s), (frozenset(), s))

    def test_farkli_renk_elenir_yazmayan_onerilmez(self):
        self.elenir("Segway F2 siyah", "segway f2 beyaz")
        self.elenir("iPhone 15 temiz", "iphone 15 mavi", aciklama="Model iPhone 15 Renk Siyah Depolama 128 GB")
        self.kalir("iPhone 15 turuncu kılıf hediyeli", "iphone 15 mavi")
        self.kalir("iPhone 17 Pro Max Beyaz Titanium", "iphone 17 pro max gümüş")
        il = [ilan("iPhone 15 128 GB", 20000, "a"), ilan("iPhone 15 mavi 128 GB", 25000, "b"),
              ilan("iPhone 15 128 GB pembe", 15000, "c")]
        s = teklif.degerlendir(il, "iphone 15 mavi")
        self.assertEqual(s["oneri"]["id"], "b")
        self.assertEqual({k["id"] for k in s["liste"]}, {"a", "b"})
        s = teklif.degerlendir(il[:1], "iphone 15 mavi")
        self.assertIsNone(s["oneri"])
        self.assertIn("renk_yok", [d.get("kod") for d in denetim.oz_denetim(s, {}, None, {})])


class AksesuarAramasiTest(Ortak):
    def test_gercek_tarama(self):
        s = tara(TEL, "iphone 17 pro max kılıf")
        self.assertIn("kilif", teklif._katla(s["oneri"]["baslik"]))
        self.assertLess(s["oneri"]["fiyat"], 1000)
        self.assertNotIn("oneri_parca", [d.get("kod") for d in denetim.oz_denetim(s, {}, None, {})])

    def test_aranan_parca_satilan_sey_olmali(self):
        for b, s in (("iPhone 15 128 GB", "iphone 15 kılıf"), ("iPhone 15 + kılıf", "iphone 15 kılıf"),
                     ("iPhone 15 kılıflı", "iphone 15 kılıf"), ("iPhone 15 kılıf hediye", "iphone 15 kılıf"),
                     ("iPhone 13 kılıf", "iphone 15 kılıf"), ("iPhone 15 pil 95", "iphone 15 batarya"),
                     ("Dyson V15 Detect", "dyson v15 filtre"), ("DJI Mini 4 Pro 3 batarya", "dji mini 4 pro batarya")):
            self.elenir(b, s)
        for b, s in (("iPhone 15 siyah silikon kılıf", "iphone 15 siyah kılıf"),
                     ("DJI Mini 4 Pro bataryası", "dji mini 4 pro batarya"), ("Dyson V11 filtresi", "dyson v11 filtre")):
            self.kalir(b, s)

    def test_urun_aramasi_aksesuar_sayilmaz(self):
        for s in ("iphone 15", "akü", "philips 3200 filtre kahve makinesi", "elektrikli scooter"):
            self.assertIsNone(teklif.aksesuar_sorgusu(s), s)


class YeniTurlarTest(Ortak):
    """Dördüncü ve beşinci doğruluk turunda çıkan yanlışlar."""

    def test_tek_rakamli_kodun_nesli(self):
        for b in ("Sony a7 3", "Sony a7-II body", "SONY A7 SII", "Sony A7 S2", "SONY A7 R3...", "Sony a7|||",
                  "SONY A7 lll BADİ", "SONY A7 MARK 3", "Sony A7 üç aynasız"):
            self.elenir(b, "sony a7")
        for b in ("Sony A7 body", "Sony A7 2 batarya ile", "Sony A7 + 28-70"):
            self.kalir(b, "sony a7")
        self.kalir("Sony a7|||", "sony a7 iii")

    def test_aciklamadaki_model_surumu(self):
        yol = "https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-alisveris-fotograf-kamera-dijital-fotograf-makinesi-x-1/detay"
        for model, sorgu, var in (("Alpha a7 II", "sony a7", False), ("Alpha a7S II", "sony a7s", False),
                                  ("Alpha a7", "sony a7", True), ("Alpha a7 III", "sony a7 iii", True)):
            i = ilan("Öğrenciden temiz body", 20000, "a", f"Temiz. Marka Sony Model {model} Ekran Boyutu 3 İnç", yol)
            self.assertEqual(bool(teklif.degerlendir([i], sorgu)["oneri"]), var, f"{model} | {sorgu}")

    def test_marka_yazim_hatasi(self):
        self.kalir("Nineboot e2 temiz elektrikli scooter", "segway ninebot e2")
        self.elenir("Seqway E2 Plus Elektrikli Scooter", "segway ninebot e2")
        self.assertFalse(teklif._tek_harf_farki("segway", "subway"))

    def test_cok_modelli_aksesuar(self):
        self.kalir("PDX Cage A7 IV, A1, A7 III, A7S III için KAFES", "sony a7 iii kafes")
        self.elenir("Leofoto A7 IV/A7S III Uyumlu KAFES", "sony a7 iii kafes")
        self.kalir("Sony VG-C2EM Battery Grip A7R II - A7 II", "sony a7 ii grip")
        self.elenir("Sony A7 II Body + Battery Grip", "sony a7 ii grip")

    def test_durum_bildiren_parca_sozcugu(self):
        self.elenir("DJI NEO (BATARYA 3 DOLUM)", "dji neo batarya")
        self.elenir("OSMO ACTİON 4 3 ADET BATARYA VAR", "dji osmo action 4 batarya")
        self.kalir("DJI Neo batarya 2 adet", "dji neo batarya")

    def test_objektif_uyum_listesi(self):
        self.kalir("Sony E 11mm f/1.8 Lens ( SONY FX30,A6700,A6400,A6500)", "sony 11mm")
        self.elenir("Sony A6400 + Sony 11mm F1.8 Lens", "sony 11mm")

    def test_marka_ve_parca(self):
        self.kalir("Onvo OV011/012 Elektrikli Scooter Şarj Aleti", "onvo şarj aleti")


if __name__ == "__main__":
    unittest.main()
