"""K-48: aynı kod telefon, tablet, dizüstü, fotoğraf makinesi ve konsolda doğru teklifi seçmeli.

Her kategori için sahibinden'e benzer örnek ilanlar (başlık, fiyat, kategori yolu, açıklama) kurulur ve motorun
seçimi, elemesi ve kıyas grubu denetlenir. Yeni ürün için kod yazmak gerekmemeli."""

import re
import unittest

from ikinciel import kategori, teklif
from ikinciel.normalize import normalize

_N = [5_000_000]


def ilan(baslik, fiyat, aciklama="", yol="elektronik"):
    _N[0] += 1
    slug = re.sub(r"[^a-z0-9]+", "-", teklif._katla(baslik).replace("+", " plus ")).strip("-")
    return normalize({"baslik": baslik, "fiyat_ham": f"{fiyat} TL", "aciklama": aciklama,
                      "url": f"https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-alisveris-{yol}-{slug}-{_N[0]}/detay"},
                     "sahibinden")


def bul(s, parca):
    return next(k for k in s["liste"] if parca in k["baslik"])


def elenen(s, parca):
    return next((e for e in s["elenen"] if parca in e["baslik"]), None)


class KategoriBulmaTest(unittest.TestCase):
    def test_kategoriler(self):
        beklenen = {
            "iphone 15 128gb": "telefon", "s24 ultra": "telefon", "Galaxy A55": "telefon", "redmi note 13": "telefon",
            "Galaxy Tab S10+": "tablet", "ipad air m2": "tablet", "Tab S9 FE": "tablet",
            "macbook air m2": "dizustu", "thinkpad t14": "dizustu", "asus rog strix": "dizustu",
            "A7C": "fotograf", "canon r6": "fotograf", "nikon z6 ii": "fotograf", "fujifilm x-t4": "fotograf",
            "ps5": "konsol", "nintendo switch oled": "konsol", "galaxy watch 6": "saat",
            "airpods pro 2": "kulaklik", "dyson v15": "ev_aleti", "eski bir tablo": "genel",
        }
        for sorgu, kat in beklenen.items():
            self.assertEqual(kategori.kategori_bul(sorgu), kat, sorgu)


class TelefonTest(unittest.TestCase):
    def setUp(self):
        y = "cep-telefonu-modeller-apple-iphone"
        self.ilanlar = [ilan(f"iPhone 15 128GB temiz {n}", 32000 + n * 600, "Kullanılmış, durumu iyi.", y) for n in range(6)]
        self.ilanlar += [
            ilan("iPhone 15 128GB uygun", 24000, "iCloud kilitli, parça olarak da olur.", y),
            ilan("iPhone 15 128 GB acil", 29000, "Ekranı değişti, Face ID çalışmıyor.", y),
            ilan("iPhone 15 128GB faturalı kutulu", 33000,
                 "Pil sağlığı %96. Faturalı, kutulu. 8 ay garantisi var. iCloud temiz, çiziksiz.", y),
            ilan("iPhone 15 Pro 128GB", 30000, "", y),
            ilan("iPhone 15 256GB", 31000, "", y),
            ilan("iPhone 15 Plus 128GB", 31000, "", y),
        ]
        self.s = teklif.degerlendir(self.ilanlar, "iphone 15 128gb")

    def test_kilitli_ve_ekrani_degisen_one_cikmaz(self):
        self.assertEqual(self.s["kategori"], "telefon")
        self.assertIn("faturalı kutulu", self.s["oneri"]["baslik"])
        kilitli = bul(self.s, "uygun")
        self.assertTrue(any("iCloud" in m["metin"] and m["puan"] == -40 for m in kilitli["maddeler"]))
        ekran = bul(self.s, "acil")
        metinler = [m["metin"] for m in ekran["maddeler"]]
        self.assertIn("Ekranı değişmiş (orijinal ekran olmayabilir)", metinler)
        self.assertIn("Face ID / parmak izi çalışmıyor", metinler)
        self.assertNotIn("Parça değişmiş veya tamir görmüş", metinler)  # aynı ekran değişimi iki kez sayılmaz

    def test_surum_ve_hafiza_elenir(self):
        for parca in ("Pro", "256GB", "Plus"):
            self.assertIsNotNone(elenen(self.s, parca), parca)

    def test_deklansor_kurali_telefonda_yok(self):
        k = teklif.ozellik_puanlari({"baslik": "iPhone 15", "aciklama": "20000 çekim yaptım"}, "telefon")
        self.assertFalse(any(m["tur"] == "shutter" for m in k))


class TabletTest(unittest.TestCase):
    def setUp(self):
        y = "tablet-samsung"
        self.ilanlar = [ilan(f"Samsung Galaxy Tab S10+ 256GB Wi-Fi {n}", 30000 + n * 800, "", y) for n in range(5)]
        self.ilanlar += [ilan(f"Galaxy Tab S10 Plus 256GB 5G {n}", 37000 + n * 800, "", y) for n in range(4)]
        self.ilanlar += [
            ilan("Tab S10+ 256gb wifi kalemli", 29500, "S Pen dahil, kutulu, faturalı, pil sağlığı %98.", y),
            ilan("Samsung Galaxy Tab S10 Ultra 256GB", 45000, "", y),
            ilan("Samsung Galaxy Tab S10 FE 128GB", 18000, "", y),
            ilan("Samsung Galaxy S10+ 128GB telefon", 6000, "", "cep-telefonu-modeller-samsung"),
        ]
        self.s = teklif.degerlendir(self.ilanlar, "Galaxy Tab S10+")

    def test_model_ve_varyantlar(self):
        self.assertEqual(self.s["kategori"], "tablet")
        for parca in ("Ultra", "FE", "S10+ 128GB telefon"):
            self.assertIsNotNone(elenen(self.s, parca), parca)
        # "Galaxy" yazmayan "Tab S10+" ilanı elenmez ve öneri olur
        self.assertIn("kalemli", self.s["oneri"]["baslik"])

    def test_hucresel_kendi_grubuyla_kiyaslanir(self):
        k = bul(self.s, "5G 0")
        fiyat = next(m for m in k["maddeler"] if m["tur"] == "fiyat")
        self.assertIn("hücresel", fiyat["metin"])
        self.assertEqual(k["yapilandirma"]["baglanti"], "hucresel")

    def test_baglanti_sorguda_yaziyorsa_eler(self):
        s = teklif.degerlendir(self.ilanlar, "Galaxy Tab S10+ wifi")
        self.assertIsNotNone(elenen(s, "5G 1"))


class DizustuTest(unittest.TestCase):
    def setUp(self):
        y = "bilgisayar-dizustu-notebook-apple"
        self.ilanlar = [ilan(f"MacBook Air M2 8GB 256GB {n}", 25000 + n * 700, "", y) for n in range(5)]
        self.ilanlar += [ilan(f"Apple MacBook Air M2 16GB 512GB {n}", 35000 + n * 900, "", y) for n in range(4)]
        self.ilanlar += [
            ilan("MacBook Air M2 16GB 512GB az kullanılmış", 33000,
                 "Pil döngü sayısı 42, pil sağlığı %100. Kutulu faturalı.", y),
            ilan("MacBook Air M3 8/256", 32000, "", y),
            ilan("MacBook Pro M2 16GB 512GB", 42000, "", y),
            ilan("MacBook Air M2 8GB 256GB", 22000, "Anakart değişti, pil servis uyarısı veriyor.", y),
        ]
        self.s = teklif.degerlendir(self.ilanlar, "macbook air m2")

    def test_ram_depolama_sanilmaz_ve_yapilandirma_kiyasi(self):
        self.assertEqual(self.s["kategori"], "dizustu")
        k = bul(self.s, "az kullanılmış")
        self.assertEqual(k["hafiza_gb"], 512)
        self.assertEqual(k["yapilandirma"]["ram"], 16)
        fiyat = next(m for m in k["maddeler"] if m["tur"] == "fiyat")
        self.assertIn("M2, 16 GB RAM, 512 GB", fiyat["metin"])
        self.assertIn("altında", fiyat["metin"])  # 16/512 grubunun medyanından ucuz
        self.assertTrue(any(m["metin"].startswith("Pil şarj döngüsü 42") and m["puan"] > 0 for m in k["maddeler"]))

    def test_baska_islemci_ve_seri_elenir(self):
        self.assertIsNotNone(elenen(self.s, "M3"))
        self.assertIsNotNone(elenen(self.s, "Pro M2"))

    def test_parca_degisimi_ve_pil_servisi(self):
        k = bul(self.s, "8GB 256GB") if False else next(x for x in self.s["liste"] if x["fiyat"] == 22000)
        metinler = [m["metin"] for m in k["maddeler"]]
        self.assertIn("Pil servis uyarısı veriyor", metinler)
        self.assertIn("Parça değişmiş (anakart/klavye/kasa)", metinler)
        self.assertNotEqual(self.s["oneri"]["fiyat"], 22000)

    def test_islemci_sorguda_yaziyorsa(self):
        s = teklif.degerlendir(self.ilanlar, "macbook air m2 16gb ram")
        self.assertIsNotNone(elenen(s, "8GB 256GB 0"))


class FotografTest(unittest.TestCase):
    def setUp(self):
        y = "fotograf-kamera-dijital-fotograf-makinesi"
        self.ilanlar = [ilan(f"Canon EOS R6 Body {n}", 60000 + n * 1500, "", y) for n in range(5)]
        self.ilanlar += [
            ilan("Canon R6 body 12.000 shutter", 61000, "12000 shutter, faturalı, kutulu, 1 yıl garantili.", y),
            ilan("Canon EOS R6 Mark II Body", 85000, "", y),
            ilan("Canon R6 + 24-105 lens", 80000, "", y),
            ilan("Canon R6 batarya şarj aleti", 2500, "", "fotograf-kamera-aksesuarlar"),
        ]
        self.s = teklif.degerlendir(self.ilanlar, "canon r6")

    def test_marka_yazmayan_kalir_nesil_elenir(self):
        self.assertEqual(self.s["kategori"], "fotograf")
        self.assertIn("12.000 shutter", self.s["oneri"]["baslik"])
        self.assertIsNotNone(elenen(self.s, "Mark II"))
        self.assertIsNotNone(elenen(self.s, "şarj aleti"))
        self.assertEqual(bul(self.s, "24-105")["grup"], "ek_lens")


class KonsolTest(unittest.TestCase):
    def test_slim_ayni_dijital_ayri_ek_kol(self):
        y = "oyun-konsol-playstation"
        ilanlar = [ilan(f"Sony PS5 Slim Disk {n}", 18000 + n * 500, "", y) for n in range(4)]
        ilanlar += [ilan("PS5 1TB 2 kol", 18500, "2 adet orijinal kol, 3 oyun hediye. Faturalı.", y),
                    ilan("PS5 Digital", 15000, "", y), ilan("PS5 Pro", 30000, "", y)]
        s = teklif.degerlendir(ilanlar, "ps5")
        self.assertEqual(s["kategori"], "konsol")
        self.assertIsNotNone(elenen(s, "Digital"))
        self.assertIsNotNone(elenen(s, "Pro"))
        self.assertIn("2 kol", s["oneri"]["baslik"])
        self.assertTrue(any(m["metin"] == "Ek kol (kontroller)" for m in s["oneri"]["maddeler"]))


class SinirTest(unittest.TestCase):
    def test_en_cok_arti_tum_kurallari_kapsar(self):
        """Sınır hesabı (K-42): her kategoride açıklamanın verebileceği en yüksek toplam artı, gerçek bir
        "her şeyi var" ilanının kazandığından az olmamalı; yoksa iyi ilan kaçabilir."""
        metinler = {
            "telefon": "iPhone 15 128GB sıfır kutusu açılmamış, çiziksiz. 2 yıl garantili, faturalı, kutulu. "
                       "IMEI kayıtlı. Pil sağlığı %100. Kılıf hediye, kalemi var. iCloud temiz. 2 aylık. "
                       "Yedek batarya, çanta, şarj aleti, hafıza kartı, cage, tripod.",
            "fotograf": "A7C sıfır kutusu açılmamış çiziksiz 2 yıl garantili faturalı kutulu 2000 shutter 2 aylık "
                        "yedek batarya çanta şarj aleti hafıza kartı cage tripod",
            "dizustu": "MacBook Air M2 sıfır kutusu açılmamış çiziksiz 2 yıl garantili faturalı kutulu pil sağlığı "
                       "%100, 10 döngü, kılıf hediye, 2 aylık, yedek batarya çanta şarj aleti cage tripod",
            "konsol": "PS5 sıfır kutusu açılmamış çiziksiz 2 yıl garantili faturalı kutulu 2 aylık 2 kol 3 oyun "
                      "yedek batarya çanta şarj aleti hafıza kartı cage tripod",
        }
        for kat, metin in metinler.items():
            i = {"baslik": "x", "aciklama": metin, "durum": "sifir"}
            arti = sum(m["puan"] for m in teklif.ozellik_puanlari(i, kat) if m["puan"] > 0)
            self.assertLessEqual(arti, kategori.EN_COK_ARTI[kat], kat)


if __name__ == "__main__":
    unittest.main()
