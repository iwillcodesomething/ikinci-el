"""Eş yazılışlar aynı öneriyi verir (K-89): "sony a7 iii", "a7 3", "a73", "a7m3", "alpha 7 iii" tek aramadır."""

import unittest

from ikinciel import nesil, rapor, teklif, yazilis
from tests.test_denetim_270 import DJI, SCO, TEL, ilan, tara

SONY = "sony_yedek_8.json"
# İlk yazılış ölçüttür; diğerleri onunla aynı ilanı önermeli
GRUPLAR = [
    (SONY, "sony a7 iii", "sony a7 3", "sony a7 mark 3", "sony a7m3", "sony a73", "sony alpha 7 iii", "sony ilce-7m3", "SONY A7III",
     "sony 7 iii", "a7 iii sony", "sony a7 üç", "sony a7 iii fotoğraf makinesi", "sony a7 iii gövde", "ikinci el sony a7 iii"),
    (SONY, "sony a7 ii", "sony a7m2", "sony a72", "sony a7 2", "sony a7ii", "a7 mark ii"),
    (SONY, "sony a7c", "sony alpha 7c", "sony a7-c", "sony ilce-7c", "sony 7c", "a7c"),
    (SONY, "sony a7c ii", "sony a7cii", "sony a7c2", "sony ilce-7cm2", "a7c mark 2"),
    (SONY, "sony a6400", "sony 6400", "sony alpha 6400", "sony a-6400", "a6400"),
    (SONY, "sony a7s iii", "sony a7s3", "sony a7siii", "sony a7 s iii"),
    (SONY, "sony a7r iii", "sony a7r3", "sony a7riii"),
    (TEL, "iphone 17 pro max", "17 pro max", "ayfon 17 pro max", "iphone 17 promax", "iphone17 pro max", "iphone 17 pro-max",
     "iphone 17 pm", "i phone 17 pro max", "iphone on yedi pro max", "iphone 17 pro max cep telefonu"),
    (TEL, "iphone 17 pro max 512gb", "iphone 17 pro max 512", "iphone 17 pro max 512 gb", "17 pro max 512"),
    (TEL, "iphone 17 pro max 1tb", "iphone 17 pro max 1 tb", "iphone 17 pro max 1 tera"),
    (DJI, "dji mini 4 pro", "mini 4 pro", "dji mini4pro", "dji mini dört pro", "dji mini 4 pro drone", "dji mavic mini 4 pro"),
    (DJI, "dji avata 2", "dji avata2", "dji avata ii", "dji avata iki"),
    (DJI, "dji air 2s", "dji air2s", "dji air 2 s", "dji mavic air 2s"),
    (DJI, "dji mini 5 pro plus", "dji mini beş pro plus", "dji mini5 pro plus"),
    (SCO, "xiaomi scooter 4 pro", "xiomi scooter 4 pro", "şaomi scooter 4 pro", "xiaomi electric scooter 4 pro", "xiaomi 4 pro scooter"),
    (SCO, "segway ninebot e2", "ninebot e2", "segway e2", "segway ninebot e2 elektrikli scooter"),
]


def oneri(dosya, sorgu):
    o = tara(dosya, sorgu)["oneri"]
    return o and (o["id"], o["baslik"], o["fiyat"])


class EsYazilis(unittest.TestCase):
    def test_ayni_urunun_yazilislari_ayni_oneriyi_verir(self):
        for dosya, olcut, *digerleri in GRUPLAR:
            beklenen = oneri(dosya, olcut)
            self.assertIsNotNone(beklenen, olcut)
            for q in digerleri:
                with self.subTest(sorgu=q):
                    self.assertEqual(oneri(dosya, q), beklenen)

    def test_onerinin_nesli_dogru(self):
        # "a7 3" araması açıklamasında A7 II yazan ilanı öneriyordu
        self.assertIn("A7 III", oneri(SONY, "sony a7 3")[1])
        self.assertIn("512", oneri(TEL, "iphone 17 pro max 512")[1])

    def test_baska_urunler(self):
        """Kural ürüne özel değil: elde taraması olmayan ürünlerde de iki yazılış aynı biçime iner."""
        for a, b in [("canon r6 mark ii", "canon r6 2"), ("nikon z6 iii", "nikon z6 3"), ("canon 5d mark iv", "canon 5d mark 4"),
                     ("sony rx100 vii", "sony rx100 m7"), ("samsung s24 ultra 256gb", "samsng s24 ultra 256"), ("ps5", "play station 5"),
                     ("airpods pro 2", "airpods pro 2. nesil"), ("iphone 13 mini", "13 mini"), ("xiaomi m365", "xiaomi m 365"),
                     ("iphone 17 pro max", "iphone 17 pro maxx"), ("iphone 17 pro max", "apple 17 pro max"), ("iphone 15 512gb", "iphone 15 yarım tera"),
                     ("navee v50", "nave v50"), ("segway f2", "segway f-2"), ("sony a7 iii", "sonny a7.3"), ("sony a6400", "6400 sony"),
                     ("sony 85mm f1.8", "sony 85 1.8"), ("sony 24-70mm f2.8 gm", "sony 24-70 f/2,8 gm"), ("roborock s8", "roborock s8 robot süpürge")]:
            self.assertEqual(yazilis.sorgu_ortak(a), yazilis.sorgu_ortak(b), (a, b))

    def test_farkli_urunler_birlesmez(self):
        for q in ("canon r50", "nikon z50", "samsung a73", "galaxy a52", "sony a99", "iki kapılı dolap", "insta360 x4", "elektrikli scooter",
                  "nike air max 90 42 numara", "bebek arabası 3 kişilik", "lg 55 inç televizyon", "canyon bisiklet", "on running ayakkabı 42",
                  "bmw 320i 2015", "bosch serie 6 çamaşır makinesi", "singer 4411 dikiş makinesi", "xiaomi 360 güvenlik kamerası", "honor magic 5",
                  "swatch saat", "audi a7 3.0 tdi", "audi a7 2015", "vw golf 7 1.6 tdi", "yamaha r6 2008", "3 lü koltuk", "canon 600d", "ddr4 ram", "wh-1000xm5"):
            self.assertEqual(yazilis.sorgu_ortak(q), q)
        self.assertNotEqual(oneri(SONY, "sony a7 iii"), oneri(SONY, "sony a7 ii"))

    def test_bir_kez_yeter(self):
        for _, *hepsi in GRUPLAR:
            for q in hepsi:
                a = yazilis.sorgu_ortak(q)
                self.assertEqual(yazilis.sorgu_ortak(a), a, q)

    def test_sayi_nesil_sayilmaz(self):
        for b, beklenen in [("sony a7 3 batarya ile", "a7 3 batarya"), ("a7 2 adet lens", "a7 2 adet"), ("a7 3 bin shutter", "a7 3 bin")]:
            self.assertIn(beklenen, yazilis.ilan_metni(b))

    def test_arama_metni_oldugu_gibi_gorunur(self):
        self.assertEqual(tara(SONY, "Sony A7 3")["sorgu"], "Sony A7 3")

    def test_rapor_ve_yeni_nesil(self):
        self.assertTrue(rapor.eslesir({"baslik": "Sony A7III body"}, "sony a7 3"))
        self.assertEqual(nesil.sonraki("sony alpha 7 mark 3"), nesil.sonraki("sony a7 iii"))


class Fiyat(unittest.TestCase):
    def test_yer_tutucu(self):
        for f in (9999999, 1111111, 111111, 1234567, 123456):
            self.assertTrue(yazilis.yer_tutucu_fiyat(f), f)
        for f in (99999, 999999, 45000, 1250000, 33333, None):
            self.assertFalse(yazilis.yer_tutucu_fiyat(f), f)
        self.assertIsNone(tara(DJI, "dji inspire 3")["oneri"])

    def test_birimsiz_depolama(self):
        for b, h in [("iPhone 17 Pro Max 256 Turuncu", 256), ("17 PRO MAX 512", 512), ("iPhone 15 128/256", None), ("iPhone 17 256 devir", None)]:
            self.assertEqual(yazilis.ciplak_hafiza(b), h, b)


class AciklamaKaniti(unittest.TestCase):
    def test_kisa_numara_modelin_ardinda_aranir(self):
        i = ilan("Pazarlık olur", aciklama="Marka Sony Model Alpha a7 II 3 adet batarya", url="https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-"
                 "alisveris-fotograf-kamera-dijital-fotograf-makinesi-pazarlik-olur-1/detay")
        self.assertEqual(teklif.degerlendir([i], "sony a7 3")["ilan_sayisi"], 0)
        self.assertEqual(teklif.degerlendir([i], "sony a7m2")["ilan_sayisi"], 1)


if __name__ == "__main__":
    unittest.main()
