"""K-53: geniş ürün yelpazesi. Her tür için tanıma, aksesuar elemesi, kıyas grubu ve artı/eksi kuralları."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_kategoriler import bul, elenen, ilan  # noqa: E402

from ikinciel import kategori, teklif  # noqa: E402


def maddeler(k):
    return [m["metin"] for m in k["maddeler"]]


class GenisKategoriTest(unittest.TestCase):
    def test_tanima(self):
        beklenen = {
            "rtx 4070": "ekran_karti", "rx 7900 xt": "ekran_karti", "ryzen 7 7800x3d": "islemci",
            "core i7 13700k": "islemci", "oyun bilgisayarı rtx 4060": "masaustu", "mac mini m4": "masaustu",
            "sony 85mm f1.8": "lens", "sigma 24-70 f2.8": "lens", "a7c 28-60": "fotograf",
            "airpods pro 2": "kulaklik", "sony wh-1000xm5": "kulaklik", "jbl flip 6": "kulaklik",
            "lg oled 55": "tv", "samsung 65 qled": "tv", "dell monitör 27": "monitor",
            "dyson v15": "ev_aleti", "roborock s8": "ev_aleti", "delonghi kahve makinesi": "ev_aleti",
            "xiaomi scooter 4 pro": "bisiklet", "trek bisiklet": "bisiklet",
            "ikea koltuk": "mobilya", "yemek masası": "mobilya",
            "lego 42143": "koleksiyon", "funko pop": "koleksiyon",
            "nike air force 42": "giyim", "north face mont": "giyim",
            "iphone 15 kılıf": "genel", "honda civic araba": "arac",  # V15 (K-75): araçlar kendi kurallarıyla
        }
        for q, k in beklenen.items():
            self.assertEqual(kategori.kategori_bul(q), k, q)

    def test_ekran_karti(self):
        y = "bilgisayar-bilgisayar-bilesenleri-ekran-karti"
        l = [ilan(f"MSI RTX 4070 12GB Ventus {n}", 22000 + n * 400, "", y) for n in range(5)]
        l += [ilan("Asus RTX 4070 12GB", 21000, "Madencilikte hiç kullanılmadı. Faturalı kutulu, 18 ay garantili.", y),
              ilan("RTX 4070 12GB temiz", 19000, "Madencilikte kullanıldı, fanı sesli.", y),
              ilan("RTX 4070 Ti 12GB", 26000, "", y), ilan("RTX 4070 Super 12GB", 25000, "", y)]
        s = teklif.degerlendir(l, "rtx 4070")
        self.assertEqual(s["kategori"], "ekran_karti")
        self.assertIsNotNone(elenen(s, "Ti 12GB"))
        self.assertIsNotNone(elenen(s, "Super"))
        m = maddeler(bul(s, "temiz"))
        self.assertIn("Madencilikte (mining) kullanılmış", m)
        self.assertIn("Görüntü/fan arızası", m)
        self.assertNotIn("Madencilikte (mining) kullanılmış", maddeler(bul(s, "Asus")))  # "hiç kullanılmadı"
        self.assertIn("Asus", s["oneri"]["baslik"])
        fiyat = next(x for x in bul(s, "Ventus 0")["maddeler"] if x["tur"] == "fiyat")
        self.assertIn("12 GB VRAM", fiyat["metin"])

    def test_lens(self):
        y = "fotograf-kamera-objektif"
        l = [ilan(f"Sony FE 85mm f1.8 {n}", 14000 + n * 300, "", y) for n in range(5)]
        l += [ilan("Sony FE 85mm f1.8 temiz", 13500, "Mercekte mantar var, AF sorunlu.", y),
              ilan("Sony FE 85mm f1.8 kutulu", 14200, "Parasoley ve ön ve arka kapak dahil. Faturalı.", y),
              ilan("Sony 85mm lens kapağı", 300, "", "fotograf-kamera-aksesuarlar")]
        s = teklif.degerlendir(l, "sony 85mm f1.8")
        self.assertEqual(s["kategori"], "lens")
        m = maddeler(bul(s, "temiz"))
        self.assertIn("Mercekte mantar (fungus)", m)
        self.assertIn("Odak/sabitleme sorunu", m)
        self.assertIn("kutulu", s["oneri"]["baslik"])
        self.assertIsNotNone(elenen(s, "kapağı"))

    def test_kulaklik(self):
        y = "cep-telefonu-aksesuar-kulaklik"
        l = [ilan(f"AirPods Pro 2 USB-C {n}", 6000 + n * 150, "", y) for n in range(5)]
        l += [ilan("AirPods Pro 2 tek", 3500, "Sadece sağ kulaklık var, sol yok.", y),
              ilan("AirPods Pro 2 faturalı", 6100, "Faturalı, kutulu, Apple Türkiye garantili 10 ay.", y)]
        s = teklif.degerlendir(l, "airpods pro 2")
        self.assertEqual(s["kategori"], "kulaklik")
        self.assertIn("Tek taraf / eksik kulaklık", maddeler(bul(s, "tek")))
        self.assertIn("faturalı", s["oneri"]["baslik"])

    def test_tv_boyut_grubu(self):
        y = "elektronik-televizyon"
        l = [ilan(f"LG OLED 55 inç 4K C3 {n}", 30000 + n * 500, "", y) for n in range(4)]
        l += [ilan(f"LG OLED 65 inç 4K C3 {n}", 45000 + n * 500, "", y) for n in range(4)]
        l += [ilan("LG OLED 65 inç 4K C3 uygun", 43000, "Ekranda ölü piksel yok. Kumandası yok.", y)]
        s = teklif.degerlendir(l, "lg oled c3")
        self.assertEqual(s["kategori"], "tv")
        k = bul(s, "uygun")
        fiyat = next(x for x in k["maddeler"] if x["tur"] == "fiyat")
        self.assertIn("65 inç, 4K", fiyat["metin"])
        self.assertIn("altında", fiyat["metin"])  # 65 inç ilanlarıyla kıyaslanınca ucuz (55'lerle değil)
        self.assertIn("Kumandası yok", maddeler(k))
        self.assertNotIn("Ekran kusuru (ölü piksel, yanık, leke)", maddeler(k))  # "ölü piksel yok"

    def test_ev_aleti_bisiklet_mobilya(self):
        s = teklif.degerlendir([ilan(f"Dyson V15 Detect {n}", 15000 + n * 300, "") for n in range(4)] +
                               [ilan("Dyson V15 Detect temiz", 14000, "Batarya zayıf, bir başlık eksik.")], "dyson v15")
        m = maddeler(bul(s, "temiz"))
        self.assertIn("Batarya zayıf", m)
        self.assertIn("Eksik parça/aparat", m)
        s = teklif.degerlendir([ilan(f"Xiaomi Scooter 4 Pro {n}", 15000 + n * 300, f"{1000 + n * 3000} km") for n in range(4)] +
                               [ilan("Xiaomi Scooter 4 Pro az kullanılmış", 15500, "350 km, bakımı yeni yapıldı.")],
                               "xiaomi scooter 4 pro")
        self.assertEqual(s["kategori"], "bisiklet")
        m = maddeler(bul(s, "az kullanılmış"))
        self.assertIn("350 km kullanılmış", m)
        self.assertIn("Bakımı yapılmış", m)
        s = teklif.degerlendir([ilan(f"IKEA Kivik 3'lü koltuk {n}", 8000 + n * 300, "") for n in range(4)] +
                               [ilan("IKEA Kivik 3'lü koltuk", 7000, "Lekeli, minderler çökmüş."),
                                ilan("IKEA Kivik 3'lü koltuk bakımlı", 8200, "Sigara içilmeyen, evcil hayvan olmayan ev.")],
                               "ikea kivik koltuk")
        self.assertEqual(s["kategori"], "mobilya")
        self.assertIn("bakımlı", s["oneri"]["baslik"])

    def test_giyim_beden(self):
        l = [ilan(f"Nike Air Force 1 42 numara {n}", 2500 + n * 100, "") for n in range(4)]
        l += [ilan("Nike Air Force 1 44 numara", 2000, ""),
              ilan("Nike Air Force 1 42 numara etiketli", 2600, "Etiketli, hiç giyilmedi.")]
        s = teklif.degerlendir(l, "nike air force 1 42")
        self.assertEqual(s["kategori"], "giyim")
        self.assertIsNotNone(elenen(s, "44 numara"))
        self.assertIn("etiketli", s["oneri"]["baslik"])

    def test_aksesuar_aramasi(self):
        l = [ilan(f"iPhone 15 kılıf {n}", 150 + n * 10, "") for n in range(5)]
        s = teklif.degerlendir(l, "iphone 15 kılıf")
        self.assertEqual(s["kategori"], "genel")
        self.assertEqual(len(s["liste"]), 5)  # aranan şey aksesuarsa elenmez

    def test_sinir_her_turde_gercek_en_yuksek_artidan_az_degil(self):
        hepsi = ("sıfır kutusu açılmamış çiziksiz 2 yıl garantili faturalı kutulu 2 aylık yedek batarya çanta şarj aleti "
                 "hafıza kartı cage tripod filtre IMEI kayıtlı pil sağlığı %100 kılıf hediye kalemi var iCloud temiz "
                 "10 döngü 2000 shutter 2 kol 3 oyun parasoley ve ön ve arka kapak dahil duvar aparatı dahil "
                 "aparatlar eksiksiz 100 km bakımı yapıldı sigara içilmeyen ev evcil hayvan olmayan ev eksiksiz tam set "
                 "talimat dahil etiketli")
        for kat in kategori.KATEGORI_ADI:
            arti = sum(m["puan"] for m in teklif.ozellik_puanlari(
                {"baslik": "x", "aciklama": hepsi, "durum": "sifir"}, kat) if m["puan"] > 0)
            self.assertLessEqual(arti, kategori.EN_COK_ARTI[kat], kat)


if __name__ == "__main__":
    unittest.main()
