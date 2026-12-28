"""Yanında verilen parça, bozuk yazılmış söz ya da komşu kategori yüzünden elenen gerçek ürün ilanları (K-92)."""

import unittest

from ikinciel import teklif
from tests.test_denetim_270 import DJI, SCO, TEL, ilan, tara

SONY = "sony_yedek_8.json"
YOL = "https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-alisveris-{}-{}-1234567890/detay"


def kamera(baslik, fiyat, no, yol="fotograf-kamera-dijital-fotograf-makinesi"):
    return ilan(baslik, fiyat, id=str(no), url=YOL.format(yol, teklif._slug(baslik)))


def pazar(*ek):
    """Fiyatı 40.000-46.000 TL olan yedi güvenilir gövde ilanı ve denenen ilanlar."""
    return [kamera("Sony A6400 temiz body", 40000 + 1000 * n, n) for n in range(7)] + list(ek)


class UrunKendisi(unittest.TestCase):
    def listede(self, sonuc, parca):
        return any(parca in i["baslik"] for i in sonuc["liste"])

    def test_bildirilen_ilanlar_listede(self):
        for dosya, sorgu, basliklar in (
                (SONY, "sony a7 iii", ["Kafesli SONY A7 İİİ temiz", "3884 shutter a7 3 kutu askı", "900 SHATTURDA A73",
                                       "Ayex marka Gripli A7iii", "Sony a73+35 mm 1,4 samyang", "Sony A7 iii +Sony G master"]),
                (SONY, "sony a7c", ["Sony A7C - Smallrig Kafes", "kompakt kit a7C 28-60mm"]),
                (SONY, "sony a6400", ["SONY A6400+16-50 LENS", "sony A6400 8 ay garantili"]),
                (DJI, "dji osmo pocket 3", ["Creator Combo + K&F ND&PL Filtre"]),
                (DJI, "dji osmo action 5 pro", ["Adventure Combo |Kullanılmadı"]),
                (TEL, "iphone 17 pro max", ["E SİM BÜYÜK BATARYA"]),
                (SCO, "xiaomi mi pro 2", ["Xiaomi Pro 2 Scooter", "Xiaomi Pro 2 Elektrik Scooter", "xiaomi pro2 elektrikli"])):
            s = tara(dosya, sorgu)
            for b in basliklar:
                self.assertTrue(self.listede(s, b), f"{sorgu}: {b}")

    def test_gercek_parcalar_elenir(self):
        for dosya, sorgu, basliklar in (
                (SONY, "sony a7 iii", ["Uyumlu Smallring Kafes", "Smallrig Kafes - Sony A7R III"]),
                (SONY, "sony a6400", ["Sony E 11mm f/1.8 Lens"]),
                (DJI, "dji osmo action 5 pro", ["Aksesuar Seti"]),
                (DJI, "dji neo", ["Batarya ve Şarj Hub Seti"]),
                (SCO, "xiaomi scooter", ["m365 Batarya"]),
                (SCO, "xiaomi mi pro 2", ["şarj kablosu", "scooter motoru", "Navee"])):
            s = tara(dosya, sorgu)
            for b in basliklar:
                self.assertFalse(self.listede(s, b), f"{sorgu}: {b}")

    def test_fiyat_urun_duzeyindeyse_parca_adi_elemez(self):
        for b in ("Sony A6400 - SmallRig Kafes", "Sony A6400 kutu askı şarj aleti batarya", "Sony A6400 + K&F ND Filtre"):
            self.assertTrue(self.listede(tara_(pazar(kamera(b, 39000, 90))), b), b)
            self.assertFalse(self.listede(tara_(pazar(kamera(b, 3900, 90))), b), b)
            if "+" not in b:  # "+ filtre" zaten birlikte veriliyor demektir
                self.assertFalse(self.listede(tara_(pazar(kamera(b, 20000, 90))), b), b)

    def test_uyumlu_ve_yedek_fiyata_bakmadan_elenir(self):
        for b in ("Sony A6400 uyumlu kafes", "Sony A6400 için batarya", "Sony A6400 yedek batarya", "Sony A6400 aksesuar seti"):
            self.assertFalse(self.listede(tara_(pazar(kamera(b, 42000, 90))), b), b)

    def test_az_ilanda_fiyat_kanit_sayilmaz(self):
        b = "Sony A6400 - SmallRig Kafes"
        self.assertFalse(self.listede(tara_(pazar(kamera(b, 39000, 90))[4:]), b))

    def test_komsu_kategori(self):
        video, lens = "fotograf-kamera-video-kamera", "fotograf-kamera-lens-filtre"
        for b, fiyat, yol, kalir in (("Sony A6400 8 ay garantili", 39000, video, True),
                                     ("Sony A6400 8 ay garantili", 15000, video, False),
                                     ("Sony A6400 + Sigma 16mm lens", 75000, lens, True),
                                     ("Sigma 18-50 lens Sony A6400", 39000, lens, False),
                                     ("Sony A6400 kurulu yayın masası", 90000, "bilgisayar-masaustu", False)):
            self.assertEqual(self.listede(tara_(pazar(kamera(b, fiyat, 90, yol))), b), kalir, (b, fiyat))

    def test_seri_adi_olmayan_sozcukler(self):
        for b in ("Gripli A7iii", "HATASIZ 900 SHATTURDA A73", "7505 shutterda a7 iii", "Kafesli Sony A7 III"):
            self.assertIsNone(teklif.eleme_nedeni(ilan(b), "sony a7 iii"), b)
        self.assertIsNotNone(teklif.eleme_nedeni(ilan("Samsung Tab S10 256 GB"), "samsung s10"))
        self.assertIsNotNone(teklif.eleme_nedeni(ilan("DJI Avata 360"), "dji osmo 360"))

    def test_makinede_arti_ile_demektir(self):
        self.assertIsNone(teklif.eleme_nedeni(ilan("SONY A6400+16-50 LENS"), "sony a6400"))
        self.assertIsNotNone(teklif.eleme_nedeni(ilan("Samsung Galaxy S24+ 256 GB"), "samsung s24"))

    def test_mi_xiaomi_kisaltmasidir(self):
        self.assertIsNone(teklif.eleme_nedeni(ilan("Xiaomi Pro 2 Scooter"), "xiaomi mi pro 2"))
        self.assertIsNotNone(teklif.eleme_nedeni(ilan("Xiaomi Pro 4 Scooter"), "xiaomi mi pro 2"))
        self.assertIsNotNone(teklif.eleme_nedeni(ilan("Navee v25i pro2 scooter"), "xiaomi mi pro 2"))


class ListeOlcumu(unittest.TestCase):
    def test_ilan_duzeyinde_etiketler(self):
        """İlk ölçüm 247/249 (2.7.1 de 247/249); kalan iki yanlış docs/DOGRULUK.md §11'de yazılı."""
        import liste_dogruluk
        dogru, toplam, hatalar = liste_dogruluk.olc()
        self.assertEqual(toplam, 249)
        self.assertLessEqual({h.split(": ", 2)[2] for h in hatalar},
                             {"Sony A7 AR II Body Tertemiz", "DJI OSMO POCKET 4 P VLOG COMBO 2 YIL GARANTİ GND BİLİŞİM"})


def tara_(ilanlar):
    return teklif.degerlendir(ilanlar, "sony a6400")


if __name__ == "__main__":
    unittest.main()
