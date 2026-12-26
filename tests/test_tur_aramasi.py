"""Ürün türü ve marka aramaları (K-54). Ders: "elektrikli scooter" aramasında gaz kolu parçası önerildi, "dji"
aramasında drone, aksiyon kamerası ve kumanda aynı medyana girdi. Her kategoride aynı hatalar denetlenir:
parça/aksesuar/sarf, takas ve kiralık ilanlar elenir; çocuk ürünü, hoverboard, ofis bilgisayarı gibi alt türler aynı
medyana girmez; Türkçe ekler ("scooterı", "süpürgesi") yeni sürüm sayılmaz; marka aramasında tek genel öneri yapılmaz."""

import json
import os
import re
import unittest

from ikinciel import denetim, teklif, tur

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
_n = [1000000000]


def ilan(baslik, fiyat, yol, aciklama=""):
    _n[0] += 1
    slug = re.sub(r"[^a-z0-9]+", "-", tur.k(baslik)).strip("-")
    return {"id": str(_n[0]), "kaynak": "sahibinden", "baslik": baslik, "fiyat": float(fiyat), "para_birimi": "TRY",
            "url": f"https://www.sahibinden.com/ilan/ikinci-el-ve-sifir-alisveris-{yol}-{slug}-{_n[0]}/detay",
            "aciklama": aciklama}


def basliklar(s):
    return {k["baslik"] for k in s["liste"]}


class TurSorgusuAlgilamaTest(unittest.TestCase):
    def test_tur_ve_model_ayrimi(self):
        for q in ("elektrikli scooter", "oyun bilgisayarı", "robot süpürge", "kahve makinesi", "çamaşır makinesi",
                  "kablosuz kulaklık", "55 inç televizyon", "bebek arabası", "koltuk takımı", "dağ bisikleti",
                  "akıllı saat", "fotoğraf makinesi", "oyun konsolu", "xiaomi scooter"):
            self.assertTrue(tur.tur_sorgusu_mu(q), q)
        for q in ("a7c", "iphone 17 pro max", "xiaomi m365", "dyson v15", "airpods pro", "rtx 4070", "ps5",
                  "galaxy tab s10+", "dji"):
            self.assertFalse(tur.tur_sorgusu_mu(q), q)
        self.assertEqual(tur.marka_sorgusu_mu("DJI"), "dji")
        self.assertIsNone(tur.marka_sorgusu_mu("dji neo 2"))

    def test_turkce_ekler(self):
        for w, metin in (("scooter", "elektrikli cocuk scooteri"), ("scooter", "scooterlar"),
                         ("supurge", "robot supurgesi"), ("bilgisayar", "oyun bilgisayari"),
                         ("makinesi", "camasir makinasi")):
            self.assertTrue(tur.kelime_var(w, tur.k(metin)), (w, metin))

    def test_parca_ve_urun(self):
        parca = ["Görünüm / Elektrikli Bisiklet / Scooter Gaz Kolu Seti - 3 Vitesli & Geri",
                 "ELEKTRİKLİ BİSİKLET VE SCOOTER AKILLI BEYİN SETİ", "Kugo g2 elektrikli scooter motoru",
                 "Xiaomi Elektrikli Scooter Yedek Batarya", "ONVO RX4 ELEKTRİKLİ SCOOTER AKÜSÜ 48 VOLT 18 AH İYİ DURUMDA",
                 "Ninebot Segway G30 D Akü batarya elektrikli Scooter için", "Elektrikli Scooter Lastik 280/65-6",
                 "Roborock S7 robot süpürge yan fırça seti", "Dyson V11 süpürge bataryası", "Laptop çantası",
                 "Samsung 55 inç televizyon kumandası", "DJI Neo 2 dijital alıcı-verici (Digital Transceiver)"]
        urun = ["Onvo 12 / 12 xPlus Motor 800 watt Elektrikli Scooter", "Xiaomi M365 scooter çift motor",
                "Xiaomi Pro 2 elektrikli scooter (çanta hediye)", "Salcano dağ bisikleti 26 jant",
                "Xiaomi Pro 2 scooter bataryası yeni", "Delonghi kahve makinesi"]
        kokler = ["scooter", "bisiklet", "supurge", "laptop", "televizyon", "kahve", "makinesi", "dji", "neo", "2"]
        for b in parca:
            self.assertTrue(tur.parca_mi(b, kokler), b)
        for b in urun:
            self.assertIsNone(tur.parca_mi(b, kokler), b)

    def test_takas_ve_alim_ilani(self):
        for b in ("elektrikli scooter ile takas olur", "KRON XC 250 - elektrikli SCOOTER İLE TAKAS OLUR",
                  "SADECE SCOOTER TAKASI OLUR", "Çanta hediyeli elektrikli scooter almak için satıyorum",
                  "PS4 pro 1TB elektrikli scooter veya skyjet e1pro takas var"):
            self.assertTrue(tur.takas_mi(b, ["scooter"]), b)
        self.assertFalse(tur.takas_mi("Xiaomi Pro 2 elektrikli scooter takas olur", ["scooter"]))

    def test_marka_model_kumesi(self):
        a = tur.kume_bilgisi
        self.assertEqual(a("XİAOMİ MI PRO 2 SORUNSUZ")["anahtar"], a("Xiaomi mi pro2 elektrikli scooter")["anahtar"])
        self.assertEqual(a("Dji Osmo Action 4 sıfırdan farksız")["anahtar"], a("DJİ ACTİON 4 ADVENTURE COMBO")["anahtar"])
        self.assertNotEqual(a("DJI Neo")["anahtar"], a("Dji Neo 2 gövde")["anahtar"])
        self.assertEqual(a("Onvo OV-012 800w")["anahtar"], a("Onvo ov 12")["anahtar"])
        self.assertEqual(a("DJI Osmo Nano 128 gb")["anahtar"], "dji nano")


class ScooterTaramasiTest(unittest.TestCase):
    """Ekrem'in 1.7.0 'elektrikli scooter' dışa aktarımı (412 ilan)."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(FIX, "elektrikli_scooter_disa_aktarim.json"), encoding="utf-8") as f:
            cls.ilanlar = json.load(f)["ilanlar"]
        cls.s = teklif.degerlendir(cls.ilanlar, "elektrikli scooter")

    def test_oneri_yetiskin_scooter_parca_degil(self):
        o = self.s["oneri"]
        self.assertIsNotNone(o)
        self.assertIsNone(tur.parca_mi(o["baslik"], ["scooter"]))
        self.assertEqual(o["yapilandirma"]["tur"], "yetişkin scooterı")
        self.assertNotIn("Gaz Kolu", o["baslik"])
        self.assertGreater(self.s["istatistik"]["medyan"], 8000)

    def test_parcalar_cocuk_hoverboard_takas_elenir(self):
        b = basliklar(self.s)
        for x in ("Görünüm / Elektrikli Bisiklet / Scooter Gaz Kolu Seti - 3 Vitesli & Geri sahibinden.comda - 1326732700",
                  "ELEKTRİKLİ BİSİKLET VE SCOOTER AKILLI BEYİN SETİ", "Xiaomi Elektrikli Scooter Yedek Batarya",
                  "Corby CS50 model mavi elektrikli çocuk scooter", "Smart Balance Hoverboard Smart Scooter Elektrikli Kaykay",
                  "SEGWAY Ninebot C2 Lite 130 W Elektrikli Çocuk Scooter", "Volta VSM Elektrikli Motosiklet",
                  "Decathlon Olexo 7xl Sıfıra Yakın Scooter (Elektrikli Değil)",
                  "KRON XC 250 - elektrikli SCOOTER İLE TAKAS OLUR", "MY1020 Elektrikli Bisiklet/Scooter Motoru 48V"):
            self.assertNotIn(x, b, x)
        ay = self.s["ayiklanan"]
        self.assertGreaterEqual(ay.get("parca", 0), 60)
        self.assertGreaterEqual(ay.get("alt_tur", 0), 100)
        self.assertGreaterEqual(ay.get("takas", 0), 8)

    def test_kategori_yolundaki_scooter_elenmez(self):
        b = basliklar(self.s)
        for x in ("Navee V50 Scooter", "Volta VT1 Scooter temiz sorunsuz", "Xiaomi S1 scooter dip fiyattt!!!",
                  "Segway D38E scooter", "Onvo ov 12 bu fiyata bulamasınız bu scooteri"):
            self.assertIn(x, b, x)

    def test_turkce_ek_surum_sayilmaz(self):
        self.assertFalse(any("Farklı sürüm" in e["neden"] for e in self.s["elenen"]))

    def test_her_ilan_kendi_modeliyle(self):
        k = next(k for k in self.s["liste"] if k["baslik"] == "XİAOMİ MI PRO 2 SORUNSUZ ELEKTRİKLİ SCOOTER")
        self.assertIn("Xiaomi", k["maddeler"][0]["metin"])

    def test_oz_denetim(self):
        d = denetim.oz_denetim(self.s, {}, None)
        self.assertTrue(any(x["kod"] == "tur_ayiklama" for x in d))
        self.assertFalse(any(x["kod"] in ("oneri_parca", "oneri_aykiri") for x in d))


class DjiMarkaTaramasiTest(unittest.TestCase):
    """Ekrem'in 1.7.0 'dji' dışa aktarımı: depoda önceki scooter taramasının ilanları da var."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(FIX, "dji_disa_aktarim.json"), encoding="utf-8") as f:
            cls.ilanlar = json.load(f)["ilanlar"]
        cls.s = teklif.degerlendir(cls.ilanlar, "dji")

    def test_tek_genel_oneri_yok_modele_gore(self):
        self.assertEqual(self.s["marka_sorgusu"], "dji")
        self.assertIsNone(self.s["oneri"])
        adlar = {m["anahtar"] for m in self.s["modeller"]}
        for a in ("dji action 4", "dji pocket 3", "dji neo", "dji neo 2", "dji avata 2"):
            self.assertIn(a, adlar)
        d = denetim.oz_denetim(self.s, {}, None)
        self.assertEqual(d[0]["kod"], "marka")

    def test_baska_aramanin_ilanlari_karismaz(self):
        self.assertFalse(any("scooter" in tur.k(k["baslik"]) for k in self.s["liste"]))

    def test_modele_inince_parca_onerilmez(self):
        s = teklif.degerlendir(self.ilanlar, "DJI Neo 2")
        self.assertIsNotNone(s["oneri"])
        self.assertNotIn("alıcı-verici", s["oneri"]["baslik"])
        self.assertIn("neo 2", tur.k(s["oneri"]["baslik"]))
        self.assertFalse(any("pocket" in tur.k(k["baslik"]) for k in s["liste"]))

    def test_combo_ayri_kiyaslanir(self):
        s = teklif.degerlendir(self.ilanlar, "DJI Osmo Action 4")
        combo = [k for k in s["liste"] if "combo" in tur.k(k["baslik"]) and not k["model_belirsiz"]]
        self.assertTrue(combo)
        # "Standard Combo" üreticinin temel paketidir (gövde, K-87); Adventure Combo ayrı kıyaslanır
        self.assertTrue(all(k["grup"] == ("tek" if "standard" in tur.k(k["baslik"]) else "kit") for k in combo))
        self.assertNotIn("adventure", tur.k(s["oneri"]["baslik"]))


class KategorilerArasiTest(unittest.TestCase):
    """En az 10 kategoride tür araması: parça, alt tür, takas ve ek hataları her yerde aynı şekilde ayıklanır."""

    def _dene(self, sorgu, iyi, kotu, cop=(), en_az=1):
        s = teklif.degerlendir(iyi + kotu + list(cop), sorgu)
        b = basliklar(s)
        for i in kotu:
            self.assertNotIn(i["baslik"], b, (sorgu, i["baslik"]))
        for i in iyi[:en_az]:
            self.assertIn(i["baslik"], b, (sorgu, i["baslik"]))
        self.assertIsNotNone(s["oneri"], sorgu)
        self.assertIn(s["oneri"]["baslik"], {i["baslik"] for i in iyi}, sorgu)
        return s

    def test_oyun_bilgisayari(self):
        y = "bilgisayar-masaustu"
        iyi = [ilan(f"Oyun bilgisayarı RTX 3060 i5 12400F 16GB {n}", 22000 + n * 1500, y) for n in range(5)]
        iyi.append(ilan("Gaming PC Ryzen 5 RTX 4060", 30000, y))
        kotu = [ilan("Ofis bilgisayarı i5 8GB", 7000, y), ilan("Oyun bilgisayarı kasası RGB", 2500, y),
                ilan("MSI RTX 3060 Ekran Kartı", 9000, "bilgisayar-bilesenler-ekran-karti")]
        self._dene("oyun bilgisayarı", iyi, kotu)

    def test_robot_supurge(self):
        y = "ev-elektronigi-supurge"
        iyi = [ilan(f"Roborock S{n} robot süpürge temiz", 9000 + n * 800, y) for n in range(5, 9)]
        iyi.append(ilan("Xiaomi robot süpürgesi", 6000, y))
        kotu = [ilan("Dyson V11 dikey süpürge", 12000, y), ilan("Roborock S7 robot süpürge yan fırça seti", 400, y),
                ilan("robot süpürge bataryası", 900, y), ilan("Philips el süpürgesi", 1200, y)]
        self._dene("robot süpürge", iyi, kotu)

    def test_kahve_makinesi(self):
        y = "ev-elektronigi-kahve-makinesi"
        iyi = [ilan(f"Delonghi Magnifica espresso kahve makinesi {n}", 9000 + n * 700, y) for n in range(4)]
        iyi += [ilan(f"Nespresso Vertuo kapsül kahve makinesi {n}", 3000 + n * 200, y) for n in range(3)]
        kotu = [ilan("kahve makinesi demliği", 500, y), ilan("Kahve makinesi filtresi", 200, y),
                ilan("Nespresso kahve makinesi ile takas olur", 8000, y)]
        self._dene("kahve makinesi", iyi, kotu)

    def test_camasir_makinesi(self):
        y = "ev-elektronigi-beyaz-esya-camasir-makinesi"
        iyi = [ilan(f"Bosch 9 kg çamaşır makinesi {n}", 9000 + n * 600, y) for n in range(5)]
        kotu = [ilan("Bebek çamaşır makinesi mini 3 kg", 2500, y), ilan("Çamaşır makinesi kapağı", 600, y),
                ilan("Arçelik çamaşır makinesi anakartı", 1500, y)]
        self._dene("çamaşır makinesi", iyi, kotu)

    def test_kablosuz_kulaklik(self):
        y = "elektronik-ses-goruntu-kulaklik"
        iyi = [ilan(f"AirPods Pro 2 {n}", 4500 + n * 300, y) for n in range(4)]
        iyi += [ilan("Sony WF-1000XM4 bluetooth kulaklık", 3500, y), ilan("JBL Tune kablosuz kulaklık", 1200, y)]
        kotu = [ilan("Çocuk kulaklığı kablosuz", 600, y), ilan("AirPods Pro 2 şarj kutusu", 1500, y),
                ilan("Kulaklık kılıfı", 150, y)]
        self._dene("kablosuz kulaklık", iyi, kotu)

    def test_televizyon(self):
        y = "elektronik-televizyon"
        iyi = [ilan(f"Samsung 55 inç QLED televizyon {n}", 15000 + n * 1000, y) for n in range(5)]
        kotu = [ilan("LG 65 inç OLED televizyon", 30000, y), ilan("Samsung 55 inç televizyon kumandası", 400, y),
                ilan("televizyon askı aparatı", 300, y)]
        self._dene("55 inç televizyon", iyi, kotu)

    def test_bebek_arabasi(self):
        y = "anne-bebek-bebek-arabasi"
        iyi = [ilan(f"Chicco travel sistem bebek arabası {n}", 6000 + n * 500, y) for n in range(3)]
        iyi += [ilan(f"Baston puset {n}", 1500 + n * 200, y) for n in range(3)]
        kotu = [ilan("bebek arabası yağmurluğu", 200, y), ilan("bebek arabası çantası", 300, y)]
        s = self._dene("bebek arabası", iyi, kotu)
        tur_ = {k["yapilandirma"].get("tur") for k in s["liste"]}
        self.assertIn("baston puset", tur_)  # baston ve travel sistem ayrı kıyaslanır

    def test_koltuk_takimi(self):
        y = "ev-dekorasyon-mobilya-koltuk"
        iyi = [ilan(f"3+3+1 koltuk takımı {n}", 12000 + n * 1000, y) for n in range(5)]
        kotu = [ilan("Oyuncu koltuğu RGB", 3000, y), ilan("Tekli berjer koltuk", 2500, y),
                ilan("Koltuk takımı ayakları", 400, y)]
        self._dene("koltuk takımı", iyi, kotu)

    def test_dag_bisikleti(self):
        y = "spor-bisiklet-dag-bisikleti"
        iyi = [ilan(f"Salcano dağ bisikleti 26 jant {n}", 7000 + n * 600, y) for n in range(5)]
        kotu = [ilan("Çocuk bisikleti 16 jant", 1500, y), ilan("Elektrikli bisiklet 250W 36V", 15000, y),
                ilan("Dağ bisikleti lastiği 26x2.1", 400, y), ilan("bisiklet ile takas olur", 5000, y)]
        self._dene("dağ bisikleti", iyi, kotu)

    def test_akilli_saat(self):
        y = "giyilebilir-teknoloji-akilli-saat"
        iyi = [ilan(f"Galaxy Watch 6 akıllı saat {n}", 4000 + n * 300, y) for n in range(5)]
        kotu = [ilan("Çocuk akıllı saati GPS", 800, y), ilan("Akıllı saat kordonu", 100, y)]
        self._dene("akıllı saat", iyi, kotu)

    def test_fotograf_makinesi(self):
        y = "fotograf-kamera-dijital-fotograf-makinesi"
        iyi = [ilan(f"Canon 2000D fotoğraf makinesi {n}", 9000 + n * 500, y) for n in range(5)]
        kotu = [ilan("GoPro Hero 11 aksiyon kamerası", 7000, "fotograf-kamera-aksiyon-kamera"),
                ilan("Instax mini 12 fotoğraf makinesi", 2000, y), ilan("Fotoğraf makinesi çantası", 300, y)]
        self._dene("fotoğraf makinesi", iyi, kotu)

    def test_oyun_konsolu(self):
        y = "oyun-konsol-oyun-konsollari"
        iyi = [ilan(f"PS5 slim oyun konsolu {n}", 18000 + n * 800, y) for n in range(5)]
        kotu = [ilan("DualSense PS5 kolu", 1800, y), ilan("Oyun konsolu standı", 300, y)]
        self._dene("oyun konsolu", iyi, kotu)


if __name__ == "__main__":
    unittest.main()
