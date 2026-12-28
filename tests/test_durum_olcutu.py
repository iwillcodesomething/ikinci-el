"""Aramaya yazılan deklanşör, garanti süresi ve pil ölçütleri; objektif sözleri ve drone araması (K-94)."""

import unittest

from ikinciel import denetim, istek, kriter, teklif, tur
from tests.test_denetim_270 import DJI, TEL, ilan, tara
from tests.test_istek import SONY


def makineler(aciklamalar):
    return [dict(ilan("Sony A7C Body", 40000 + 1000 * n, id=f"a{n}"), aciklama=a) for n, a in enumerate(aciklamalar)]


class Ayirma(unittest.TestCase):
    def esit(self, yazilan, urun, **k):
        self.assertEqual(istek.ayir(yazilan), istek.Istek(urun, k.pop("en_cok", None), None, k.pop("sehir", None), **k), yazilan)

    def test_deklansor(self):
        for y in ("sony a7c shutter 20 bin altı", "sony a7c 20 bin shutter altı", "sony a7c 20k shutter", "sony a7c en fazla 20000 shutter",
                  "sony a7c shutter en fazla 20.000", "20 binin altında shutter sony a7c", "sony a7c shutter'ı 20 bini geçmesin",
                  "sony a7c deklanşör sayısı 20 bin altı", "sony a7c 20.000 çekimin altında", "sony a7c 10-20 bin shutter", "sony a7c 20k shutterdan az"):
            self.esit(y, "sony a7c", shutter=20000)
        self.esit("sony 6400 shutter 20 bin altı", "sony 6400", shutter=20000)
        self.esit("sony a7 3 shutter 50 bin altı", "sony a7 3", shutter=50000)

    def test_butceyle_birlikte(self):
        for y in ("sony a7 iii 40 bin altı shutter 20 bin altı", "sony a7 iii 20 bin shutter 40 bin tl", "sony a7 iii 40 bin tl altı 20 bin shutter altı"):
            self.esit(y, "sony a7 iii", en_cok=40000, shutter=20000)
        self.esit("iphone 13 pil 90 üstü 25 bin altı izmir", "iphone 13", en_cok=25000, sehir="İzmir", pil=90)
        self.esit("a7 iii 50 bin altı", "a7 iii", en_cok=50000)

    def test_garanti_suresi(self):
        for y, ay in (("sony a7c 6 ay garantili", 6), ("sony a7c 1 yıl garantili", 12), ("sony a7c en az 6 ay garantisi olan", 6),
                      ("sony a7c garantisi en az 6 ay", 6), ("sony a7c 1 yıl daha garantili", 12), ("sony a7c 2 yıl sony garantili", 24)):
            self.esit(y, "sony a7c", garanti=ay)

    def test_pil(self):
        for y in ("iphone 13 pil 95 üstü", "iphone 13 pil sağlığı 95", "iphone 13 %95 pil", "iphone 13 en az %95 pil", "iphone 13 pil en az 95",
                  "iphone 13 pil yüzde 95", "iphone 13 95+ pil", "iphone 13 pil sağlığı %95 ve üzeri"):
            self.esit(y, "iphone 13", pil=95)

    def test_olcut_olmayanlar(self):
        for y in ("anker powerbank 20 bin mah", "sony np-fz100 pil", "sony a7c pil 100", "dji mini 4 pro 3 pil", "iphone 13 pil değişmemiş",
                  "a7 iii 4k 120 çekim", "canon 1300 shutter", "sony a7 iii düşük shutter", "sony a7c garantili", "iphone 15 6 aylık"):
            self.esit(y, y)


class Oneri(unittest.TestCase):
    def test_bilinmeyen_uyuyor_sayilmaz(self):
        s = teklif.degerlendir(makineler(["", "shutter 45 bin", "çizik yok", "9.000 shutter", "", "", ""]), "sony a7c 10 bin shutter altı")
        self.assertEqual(s["oneri"]["id"], "a3")
        self.assertEqual((s["istek"]["elenen"], s["istek"]["belirsiz"]), (1, 5))
        self.assertTrue(any("Deklanşör sayısı yazmıyor" in m["metin"] for k in s["liste"] if k["id"] == "a0" for m in k["maddeler"]))
        self.assertIn("olcut_belirsiz", [d["kod"] for d in denetim.oz_denetim(s, {}, None)])

    def test_hicbiri_uymuyorsa_nedeni_yazar(self):
        s = teklif.degerlendir(makineler(["shutter 45 bin", "", "garantili"]), "sony a7c 10 bin shutter altı")
        d = [x["metin"] for x in denetim.oz_denetim(s, {}, None) if x["kod"] == "istek_yok"]
        self.assertIsNone(s["oneri"])
        self.assertTrue(d and "10.000" in d[0] and "deklanşör sayısı" in d[0] and "2 ilanda" in d[0], d)

    def test_garanti_suresi(self):
        liste = makineler(["garantisi yok", "garantili", "6 ay mağaza garantili", "1 yıl garantili", "2 yıl garantili"])
        for sorgu, beklenen in (("sony a7c 6 ay garantili", 6), ("sony a7c 1 yıl garantili", 12), ("sony a7c 18 ay garantili", 24)):
            s = teklif.degerlendir(liste, sorgu)
            self.assertGreaterEqual(kriter._garanti_ay(s["oneri"]["maddeler"]), beklenen, sorgu)
        self.assertEqual(s["istek"]["yazilan"], ["Garanti süresi en az: 18 ay"])

    def test_panelden_secilen_olcut_degismez(self):
        """Panelde seçilen deklanşör sınırında bilinmeyen ilan eskisi gibi önerilebilir; dar olan sınır geçerlidir."""
        s = teklif.degerlendir(makineler(["", "shutter 45 bin", ""]), "sony a7c", kriterler={"shutter_max": 20000})
        self.assertEqual(s["oneri"]["id"], "a0")
        k = kriter.birlestir({"shutter_max": 10000, "pil_min": 95}, istek.ayir("iphone 13 pil 90"))
        self.assertEqual((k["shutter_max"], k["pil_min"]), (10000, 95))

    def test_pil_yuzdesi_karsilastirilir(self):
        s = tara(TEL, "iphone 17 pro max en az %98 pil")
        self.assertGreaterEqual(kriter._pil(s["oneri"]["maddeler"]), 98)
        self.assertGreater(s["istek"]["belirsiz"], 100)


class ObjektifSozu(unittest.TestCase):
    def test_nesil_objektif_adindan_okunmaz(self):
        i = ilan("Sony A7M2 - Tamron 70-300mm f/4.5-6.3 Di III RXD", 43000)
        self.assertIn("Farklı sürüm", teklif.eleme_nedeni(i, "sony a7 iii") or "")
        self.assertIsNone(teklif.eleme_nedeni(i, "sony a7 ii"))
        for b in ("Sony A7 III + Tamron 28-75", "Sony A7M3 Body", "SONY A7-III", "Sony A73 gövde", "Sony A7 (III) body"):
            self.assertIsNone(teklif.eleme_nedeni(ilan(b, 43000), "sony a7 iii"), b)

    def test_objektif_sozleri(self):
        ilk = tara(SONY, "sony a7 iii lensli")["oneri"]["id"]
        for y in ("sony a7 iii objektifli", "sony a7 iii lens dahil", "sony a7 iii lensiyle", "lensli sony a7 iii"):
            self.assertEqual(tara(SONY, y)["oneri"]["id"], ilk, y)
        self.assertEqual(tara(SONY, "sony a7 iii kitli lens")["oneri"]["id"], tara(SONY, "sony a7 iii kit lensli")["oneri"]["id"])


class Drone(unittest.TestCase):
    def test_drone_turu(self):
        s = tara(DJI, "drone")
        self.assertIn("neo", s["oneri"]["baslik"].lower())
        self.assertEqual(tara(DJI, "dron")["oneri"]["id"], s["oneri"]["id"])
        for k in s["liste"]:
            self.assertNotRegex(k["baslik"].lower(), r"osmo|pocket|goggles|^dj[iı] rc", k["baslik"])
        # Fiyatları çok ayrışan türde model başka modellerin medyanıyla kıyaslanmaz
        self.assertTrue(all(k["kiyas"] is None for k in s["liste"] if "MAVİC 4 PRO" in k["baslik"]))

    def test_durum_sozu_tur_aramasinda(self):
        s = tara(DJI, "kumandalı drone")
        self.assertEqual((s["ozellik"], s["ozellik_yok"]), (["kumandalı"], []))

    def test_parca_drone_degildir(self):
        for b in ("DJI Neo Orijinal Batarya ve Şarj Hub Seti", "DJI rc 2 neo . neo 2 . flip . kumanda", "DJI Goggles N3 FPV Drone Gözlüğü",
                  "Dji Lito & lito x1 plus batarya + hub"):
            self.assertTrue(tur.tur_parcasi_mi(b, ["drone"]), b)
        for b in ("Dji Neo 2 kumandalı paket", "DJI NEO 2 fly more combo drone seti +1 batarya", "GARANTİLİ DJI NEO (BATARYA 3 DOLUM)", "Mini 4 pro hatasız"):
            self.assertIsNone(tur.tur_parcasi_mi(b, ["drone"]), b)


if __name__ == "__main__":
    unittest.main()
