"""Doğruluk setleri (2.7.0, K-86/K-87): gerçek taramalarda önerinin elle belirlenen doğru öneriyle aynı olması.

2.6.1'de 18 vakadan 13'ü doğruydu; yanlışların genel nedenleri düzeltildi. Her neden için ayrıca birim testi var.
"""

import os
import sys
import unittest

from ikinciel import kategori as km, teklif
from ikinciel.normalize import hafiza_bul

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "araclar"))
import dogruluk  # noqa: E402


class DogrulukSetiTest(unittest.TestCase):
    def test_tum_vakalar_dogru(self):
        r = dogruluk.olc()
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 18)

    def test_bagimsiz_set(self):
        # Motor 12 donduruldu, cevaplar motor çalıştırılmadan yazıldı; ilk ölçüm 13/13 (docs/DOGRULUK.md)
        r = dogruluk.olc("dogruluk_bagimsiz.json")
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 13)

    def test_zor_set(self):
        # Motor 13 donduruldu, cevaplar önce yazıldı; ilk ölçüm 14/19, 5 yanlış genel kurallarla düzeltildi (K-87)
        r = dogruluk.olc("dogruluk_zor.json")
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 19)

    def test_taze_set(self):
        # Telefon ve DJI taze tur: motor 13 donduruldu, cevaplar önce yazıldı; ilk ölçüm 15/20 (K-87)
        r = dogruluk.olc("dogruluk_taze.json")
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 20)

    def test_dorduncu_set(self):
        # Motor 14 donduruldu, cevaplar önce yazıldı; ilk ölçüm 43/49 (aynı sette 2.7.0: 32/49) (K-88)
        r = dogruluk.olc("dogruluk_dorduncu.json")
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 49)

    def test_besinci_set(self):
        # Dördüncü turun düzeltmelerinden sonra yeniden donduruldu; ilk ölçüm 30/36 (aynı sette 2.7.0: 27/36) (K-88)
        r = dogruluk.olc("dogruluk_besinci.json")
        yanlis = [f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]]
        self.assertEqual(yanlis, [])
        self.assertGreaterEqual(r["vaka"], 36)


class YazilisSetleri(unittest.TestCase):
    def test_altinci_set(self):
        # Aynı ürünlerin yeni yazılışları; ilk ölçüm 67/81 (aynı sette 2.7.1: 25/81, 2.7.0: 27/81) (K-89)
        r = dogruluk.olc("dogruluk_yazilis.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 81)

    def test_yedinci_set(self):
        # Altıncı turun düzeltmelerinden sonra yeniden donduruldu; ilk ölçüm 49/56 (2.7.1: 23/56, 2.7.0: 26/56) (K-89)
        r = dogruluk.olc("dogruluk_yedinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 56)


class SetVeOzellikSeti(unittest.TestCase):
    def test_sekizinci_set(self):
        # Gövde + objektif, durum sözcüğü, kısaltmalı numara; ilk ölçüm 54/63 (2.7.1 ana dal: 40/63, 2.7.0: 37/63) (K-90)
        r = dogruluk.olc("dogruluk_sekizinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 63)


class IlanTablosuSeti(unittest.TestCase):
    def test_dokuzuncu_set(self):
        # İlan tablosu, çift SIM, tanınmayan söz, yanında gelen parça; ilk ölçüm 27/35 (ana dal ve 2.7.0: 14/35) (K-91)
        r = dogruluk.olc("dogruluk_dokuzuncu.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 35)


class ButceVeSehirSeti(unittest.TestCase):
    def test_onuncu_set(self):
        # Bütçe, şehir, sohbet sözü; 2.7.2: 15/51, ilk ölçüm 50/51 (K-93). "%95 pil"in cevabı K-94'te değişti: pil yüzdesi artık en az
        # değerdir, %96 yazan 51.000 TL'lik ilan uyar (eskiden yalnızca "95" yazan ilan aranıyordu)
        r = dogruluk.olc("dogruluk_onuncu.json")
        self.assertEqual([x["sorgu"] for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 51)

    def test_on_birinci_set(self):
        # Motor 19 dondurulduktan sonra yazılan başka yazılışlar; ilk ölçüm 26/28 (2.7.2: 7/28) (K-93)
        r = dogruluk.olc("dogruluk_on_birinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 28)


class DurumOlcutuSeti(unittest.TestCase):
    def test_on_ikinci_set(self):
        # Bildirilen deklanşör, garanti süresi, pil, "lensli" ve "drone" aramaları; önceki ana dal (motor 19): 4/33 (K-94)
        r = dogruluk.olc("dogruluk_on_ikinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 33)

    def test_on_ucuncu_set(self):
        # Motor 20 dondurulduktan sonra yazılan başka yazılışlar; ilk ölçüm 25/28 (motor 19: 7/28, 2.7.2: 3/28) (K-94)
        r = dogruluk.olc("dogruluk_on_ucuncu.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 28)

    def test_on_dorduncu_set(self):
        # Kıyas üstü fiyat, tanınmayan söz ve güç; motor 21 dondurulduktan sonra yazıldı, ilk ölçüm 31/34 (motor 20: 9/34, 2.7.2: 7/34) (K-95)
        r = dogruluk.olc("dogruluk_on_dorduncu.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 34)

    def test_on_besinci_set(self):
        # İstenmeyen özellikler; motor 22 dondurulduktan sonra yazıldı, ilk ölçüm 29/33 (2.7.3: 5/33) (K-96)
        r = dogruluk.olc("dogruluk_on_besinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 33)

    def test_on_altinci_set(self):
        # Ürünü anlatmayan söz, fiyat aralığı, seçenekli arama; motor 23 dondurulduktan sonra yazıldı, ilk ölçüm 17/21 (motor 22: 4/21) (K-97)
        r = dogruluk.olc("dogruluk_on_altinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 21)

    def test_on_yedinci_set(self):
        # Adet, ölçü, e-scooter yazımı; motor 24 dondurulduktan sonra yazıldı, ilk ölçüm 14/18 (motor 23: 2/18) (K-98)
        r = dogruluk.olc("dogruluk_on_yedinci.json")
        self.assertEqual([f"{x['sorgu']}: {x['oneri']} {x['hatalar']}" for x in r["sonuclar"] if not x["dogru"]], [])
        self.assertGreaterEqual(r["vaka"], 18)


class NedenlerTest(unittest.TestCase):
    def test_cok_secenekli_hafiza(self):
        self.assertIsNone(hafiza_bul("SIFIR KAPALI KUTU GARANTİLİ SERİ 17 PRO MAX 256/512/1TB/2TB"))
        self.assertIsNone(hafiza_bul("iPhone 16 256GB / 512GB seçenekli"))
        self.assertEqual(hafiza_bul("Galaxy S25 12/256"), 256)
        self.assertEqual(hafiza_bul("iPhone 17 Pro Max 512 GB"), 512)

    def test_hafizasi_dogrulanmis_oneri(self):
        il = [{"id": "a", "baslik": "iPhone 15 temiz", "fiyat": 30000, "kaynak": "x"},
              {"id": "b", "baslik": "iPhone 15 512 GB", "fiyat": 41000, "kaynak": "x"},
              {"id": "c", "baslik": "iPhone 15 512 GB hatasız", "fiyat": 42000, "kaynak": "x"},
              {"id": "d", "baslik": "iPhone 15 512GB", "fiyat": 43000, "kaynak": "x"},
              {"id": "e", "baslik": "iPhone 15 512 gb kutulu", "fiyat": 44000, "kaynak": "x"}]
        o = teklif.degerlendir(il, "iphone 15 512gb")["oneri"]
        self.assertEqual(o["hafiza_gb"], 512)

    def test_farkli_marka(self):
        n = teklif.eleme_nedeni({"baslik": "SEGWAY Ninebot C2 Lite 130 W Elektrikli Çocuk Scooter", "fiyat": 6000},
                                "xiaomi 4 lite")
        self.assertTrue(n and n.startswith("Farklı marka"))
        self.assertIsNone(teklif.eleme_nedeni({"baslik": "Xiaomi Electric Scooter 4 Lite", "fiyat": 9000}, "xiaomi 4 lite"))

    def test_tek_haneli_model_numarasi(self):
        self.assertIsNotNone(teklif.eleme_nedeni({"baslik": "xiaomi lite 3 scooter", "fiyat": 9000}, "xiaomi 4 lite"))
        self.assertIsNone(teklif.eleme_nedeni({"baslik": "DJI Mini 4 Pro Fly More", "fiyat": 30000}, "dji mini 4 pro"))

    def test_objektif_aramasi(self):
        self.assertEqual(km.kategori_bul("sony 28-70"), "lens")
        self.assertEqual(km.kategori_bul("sony a7 iii 28-70"), "fotograf")
        self.assertIsNotNone(teklif.eleme_nedeni({"baslik": "Sony A7 III + 28-70 kit", "fiyat": 65000}, "sony 28-70"))
        self.assertIsNone(teklif.eleme_nedeni({"baslik": "Sony FE 28-70mm OSS objektif temiz", "fiyat": 6000},
                                              "sony 28-70"))
        makine = {"baslik": "Sony 28-70", "fiyat": 57000, "aciklama": "Marka Sony Model Alpha a7 III Çekim Sayısı 1.000",
                  "url": "https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-alisveris-fotograf-kamera-dijital-"
                         "fotograf-makinesi-sony-28-70-1/detay"}
        self.assertIsNotNone(teklif.eleme_nedeni(makine, "sony 28-70"))


class DenetimKurallariTest(unittest.TestCase):
    """K-87: düzenli denetimin bulduğu yanlış öneriler; kurallar ürüne özel değil."""

    def el(self, baslik, sorgu, **k):
        return teklif.eleme_nedeni(dict({"id": "x", "baslik": baslik, "fiyat": 10000, "url": ""}, **k), sorgu)

    def test_pro_max_yazimlari_pro_aramasinda_elenir(self):
        for b in ("17 PRO MAX 256GB PİL92", "17 pro maks hatasız", "İPHONE 17 PMX KA 256 GB", "17 pm temiz",
                  "iPhone 17 promax", "İphone 17 Pro Mac 256"):
            self.assertIsNotNone(self.el(b, "iphone 17 pro"), b)
        self.assertIsNone(self.el("IPHONE 17 PRO 256 GB", "iphone 17 pro"))
        self.assertIsNotNone(self.el("Sıfır Ayarında 17 Pro Max Hatasız", "iphone 17"))
        self.assertIsNone(self.el("17 PRO MAX 256GB", "iphone 17 pro max"))

    def test_sayi_araligi_model_numarasi_degil(self):
        self.assertIsNotNone(self.el("NB A7C 17-32 inç 2Lİ MONİTÖR AYAĞI (SIFIR)", "iphone 17"))

    def test_seri_adi_yazilmamis_baska_seri(self):
        self.assertIsNotNone(self.el("DJI Avata 360 Sıfır Ayarında Body", "dji osmo 360"))
        self.assertIsNotNone(self.el("AVATA 360", "dji osmo 360"))
        self.assertIsNone(self.el("Dji osmo 360", "dji osmo 360"))
        self.assertIsNone(self.el("DJI 360 kamera temiz", "dji osmo 360"))

    def test_standard_combo_temel_paket(self):
        self.assertEqual(teklif.set_turu("DJI Osmo Pocket 4P Standard Combo"), "tek")
        self.assertEqual(teklif.set_turu("DJI Osmo Action 4 Standart Paket"), "tek")
        self.assertEqual(teklif.set_turu("DJI Osmo Pocket 4P Vlog Combo"), "kit")

    def test_marka_ve_birimsiz_sayi_model_aramasi(self):
        from ikinciel import tur
        self.assertFalse(tur.tur_sorgusu_mu("xiaomi scooter 4"))
        self.assertTrue(tur.tur_sorgusu_mu("elektrikli scooter"))
        self.assertTrue(tur.tur_sorgusu_mu("samsung 55 inç tv"))
        self.assertIsNotNone(self.el("XİAOMİ MI PRO 2 SORUNSUZ ELEKTRİKLİ SCOOTER", "xiaomi scooter 4"))
        self.assertIsNotNone(self.el("Xiaomi Mi Pro 4 700 W Elektrikli Scooter", "xiaomi scooter 4"))
        self.assertIsNone(self.el("Xiaomi electric scooter 4 düşük km'de temiz", "xiaomi scooter 4"))

    def test_model_aramasinda_tur_adindan_sonra_parca(self):
        self.assertEqual(km.kategori_bul("onvo rx4"), "bisiklet")
        self.assertIsNotNone(self.el("ONVO RX4 ELEKTRİKLİ SCOOTER AKÜSÜ 48 VOLT 18 AH İYİ DURUMDA", "onvo rx4"))
        self.assertIsNotNone(self.el("Orjinal Xiaomi Scooter m365 Batarya", "xiaomi m365"))
        # kumanda drone'la birlikte satılır; parça sayılmaz
        self.assertIsNone(self.el("DJİ NEO DRONE NC2 kumanda", "dji neo"))

    def test_calismayan_urun_elenir(self):
        for b in ("Xiaomi Mi Electric Scooter M365 Bakımlık / Eksik Parçalı", "Xiaomi M365 arızalı",
                  "Xiaomi M365 parça olarak satılık"):
            self.assertIsNotNone(self.el(b, "xiaomi m365"), b)
        self.assertIsNone(self.el("Xiaomi M365 arızalı değil tertemiz", "xiaomi m365"))
        self.assertIsNone(self.el("Xiaomi M365 bakımlık", "xiaomi m365 bakımlık"))

    def test_objektif_aramasinda_mount_yazili_set(self):
        self.assertIsNotNone(self.el("Sony A7II+A77 Set: Tamron 28-75mm E-Mount LA-EA4 Zengin Lensler", "tamron 28-75"))
        self.assertIsNone(self.el("Tamron 28-75mm f/2.8 Di III RXD G2 E-Mount", "tamron 28-75"))

    def test_numara_ve_surum_bitisik_gecmeli(self):
        self.assertIsNotNone(self.el("APPLE 17 PROMAX 256 PİL 100 DEVİR 14 15 GÜNLÜK", "iphone 14 pro max"))
        self.assertIsNone(self.el("14 PRO MAX 128GB temiz", "iphone 14 pro max"))
        self.assertIsNone(self.el("iphone 17pro max 256", "iphone 17 pro max"))

    def test_sure_bildiren_sayi_model_degil(self):
        self.assertIsNotNone(self.el("13 ay Apple Türkiye Garantili Turuncu Çiziksiz Hatasız", "iphone 13"))
        self.assertIsNotNone(self.el("Telefon 13 günlük kutulu", "iphone 13"))

    def test_gimbal_ve_kamera_parcasi(self):
        self.assertIsNotNone(self.el("DJI Mavic 3 Gimbal&Kamer\u00ada(Sorunsuz)", "dji mavic 3"))
        self.assertIsNone(self.el("DJI Osmo Pocket 3 gimbal kamera temiz", "dji osmo pocket 3"))

    def test_aranan_urun_ek_olarak_veriliyor(self):
        self.assertIsNotNone(self.el("DJI OSMO ACTION 4 + DJI MIC MINI", "dji mic mini"))
        self.assertIsNone(self.el("DJI Mic Mini + şarj kutusu", "dji mic mini"))
        self.assertIsNone(self.el("DJI Osmo Action 4 + DJI Mic Mini", "dji osmo action 4"))

    def test_ilanin_kendisi_kumanda(self):
        self.assertIsNotNone(self.el("DJI rc 2 neo . neo 2 . flip . lito . lito X1 . air 3 . kumanda", "dji air 3"))
        self.assertIsNone(self.el("Sıfır Niyetine DJI RC-2 Ekranlı Kumanda", "dji rc 2"))
        self.assertIsNone(self.el("Dji mavic 3 classic single rc ekranlı kumanda", "dji mavic 3 classic"))

    def test_gorunmez_karakter_kelimeyi_bolmez(self):
        self.assertEqual(teklif._katla("Kamer\u00ada A\u200b6400"), "kamera a6400")

    def test_taze_tur_kurallari(self):
        # "pmax" Pro Max'tır; model çözümleyicinin tanımadığı sürüm adı ("air") başlıkta da aranır
        self.assertIsNotNone(self.el("İphone 17 pmax turuncu 1 yıl garantili %93 pil", "iphone 17 air"))
        self.assertIsNotNone(self.el("İphone 17 pmax turuncu", "iphone 17 pro"))
        # hediye ya da "dahil" verilen ürün aranan ürün değildir
        self.assertIsNotNone(self.el("Nokta hatasız pil 97 devir 245 yanında iPhone 8 hediyeli", "iphone 8"))
        self.assertIsNotNone(self.el("DJI Osmo Pocket 4 Creator Combo (Mic 3 Dahil) Garantili", "dji mic 3"))
        self.assertIsNone(self.el("DJI Mini 4 Pro (kumanda dahil) temiz", "dji mini 4 pro"))
        # süre ve adet sayıları model numarası değildir
        self.assertIsNotNone(self.el("8 Aylık 17 Pro Max", "iphone 8"))
        self.assertIsNotNone(self.el("DJI OSMO ACTİON 4 3 ADET BATARYA VAR ACİLLL", "dji osmo action 3"))
        self.assertIsNone(self.el("Sigma 24-70mm f/2.8 DG DN Art Sony E", "sigma 24-70"))
        # bitişik yazım: "AIR2S", "MİNİ3"
        self.assertIsNone(self.el("DJİ AİR2S EKSTRALI FULL PAKET", "dji air 2s"))
        self.assertIsNone(self.el("SIFIR GİBİ DJİ MİNİ3 DRONE", "dji mini 3"))

    def test_tek_ilan_yoksa_set_onerilebilir(self):
        il = [{"id": "a", "baslik": "DJI Mini 3 Pro Combo eksiksiz set", "fiyat": 28500, "url": "", "kaynak": "t"},
              {"id": "b", "baslik": "DJI Avata 2 drone", "fiyat": 32500, "url": "", "kaynak": "t"}]
        self.assertEqual((teklif.degerlendir(il, "dji mini 3 pro")["oneri"] or {}).get("id"), "a")
        il.append({"id": "c", "baslik": "DJI Mini 3 Pro temiz", "fiyat": 30000, "url": "", "kaynak": "t"})
        self.assertEqual((teklif.degerlendir(il, "dji mini 3 pro")["oneri"] or {}).get("id"), "c")

    def test_aciklamasi_okunmamis_ilanin_guveni_bilinmiyor(self):
        from ikinciel import supheli
        self.assertEqual(supheli.guven_ozeti({"baslik": "Sony A7 III", "aciklama": ""}, [])["seviye"], "bilinmiyor")
        self.assertEqual(supheli.guven_ozeti({"baslik": "Sony A7 III", "aciklama": "Kutulu, elden teslim"}, [])["seviye"],
                         "iyi")


if __name__ == "__main__":
    unittest.main()
