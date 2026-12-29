"""K-98: adet ("2 bataryalı"), ölçü ("25 km/h", "24 mp") ve "e-scooter" yazımı model adına karışmaz."""
import os
import sys
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [KOK, os.path.join(KOK, "araclar")]
from dogruluk import _ilanlar  # noqa: E402
from ikinciel import denetim, istek, ozellik, secenek, teklif  # noqa: E402

SONY, SCO, DJI = "sony_yedek_8.json", "elektrikli_scooter_disa_aktarim.json", "dji_disa_aktarim.json"
BASLIK = {d: tuple(teklif._katla(i.get("baslik") or "") for i in _ilanlar(d)) for d in (SONY, SCO, DJI)}


def tara(dosya, sorgu):
    s = teklif.degerlendir(_ilanlar(dosya), sorgu)
    return s, {n.get("kod"): n["metin"] for n in denetim.oz_denetim(s, {}, None)}


class Adet(unittest.TestCase):
    def esit(self, dosya, sorgu, ozellikler, urun):
        self.assertEqual(teklif.aramayi_coz(sorgu, BASLIK[dosya]), (ozellikler, urun), sorgu)

    def test_adet_modele_karismaz(self):
        for y in ("2 bataryalı", "2 batarya", "iki bataryalı", "çift bataryalı", "2 adet bataryalı", "2 yedek bataryalı"):
            self.esit(SONY, f"sony a7c {y}", ("2 batarya",), "sony a7c")
            self.esit(SONY, f"sony a7 iii {y}", ("2 batarya",), "sony a7 iii")
        self.esit(SONY, "sony a7 iii yedek bataryalı", ("yedek batarya",), "sony a7 iii")
        self.esit(DJI, "dji mini 4 pro 3 bataryalı", ("3 batarya",), "dji mini 4 pro")
        self.esit(DJI, "dji neo 3 batarya", ("3 batarya",), "dji neo")
        self.esit(DJI, "dji avata 2 3 bataryalı", ("3 batarya",), "dji avata 2")
        self.esit(DJI, "dji neo 2 1 yedek batarya", ("yedek batarya",), "dji neo 2")
        self.esit(DJI, "3 bataryalı drone", ("3 batarya",), "drone")

    def test_model_numarasi_ve_parca_aramasi_kalir(self):
        for d, a in ((SONY, "sony a7c 2"), (DJI, "dji neo 2"), (SCO, "xiaomi mi pro 2"), (DJI, "dji neo batarya"), (DJI, "dji neo 2 batarya"),
                     (DJI, "dji osmo action 4 batarya"), (DJI, "dji neo yedek batarya"), (DJI, "dji rc 2 kumanda"), (DJI, "dji rc 2 ekranlı kumanda"),
                     (SCO, "xiaomi mi pro 2 batarya"), (SCO, "elektrikli scooter batarya"), (SCO, "elektrikli scooter şarj aleti 42v")):
            self.assertEqual(teklif.aramayi_coz(a, BASLIK[d])[0], (), a)
        self.esit(DJI, "dji neo 2 kumandalı", ("kumandalı",), "dji neo 2")
        self.assertIn("a7c", teklif.aramayi_coz("sony a7c 2 lensli", BASLIK[SONY])[1])
        self.assertEqual(ozellik.adet_ayir("sony a7c 2 lensli", BASLIK[SONY])[1], "sony a7c 2 lensli")

    def test_cesit(self):
        self.esit(DJI, "dji mini 4 pro ekranlı kumanda", ("ekranlı kumanda",), "dji mini 4 pro")
        self.assertIn("ekranlı", tara(DJI, "dji flip ekranlı kumandalı")[0]["oneri"]["baslik"].replace("I", "ı").lower())

    def test_oneri(self):
        s, n = tara(SONY, "sony a7c 24 mp")
        self.assertEqual(s["oneri"]["id"], tara(SONY, "sony a7c")[0]["oneri"]["id"])
        self.assertIn("ozellik_yok", n)
        for y in ("2 bataryalı", "2 batarya"):  # ilanda "2x fz100 batarya" yazıyor
            s, _ = tara(SONY, f"sony a7c {y}")
            self.assertEqual((s["oneri"]["fiyat"], s["ozellik_yok"]), (40000, []))
        s, _ = tara(SONY, "sony a7 iii 2 bataryalı")
        self.assertEqual(s["ozellik_yok"], [])
        # Modelin bütün ilanlarında ortak olan ölçü için belirgin fazla ödenmez
        s, n = tara(SONY, "sony a7 iii 4k")
        self.assertEqual(s["oneri"]["id"], tara(SONY, "sony a7 iii")[0]["oneri"]["id"])
        self.assertIn("daha pahalı", n["ozellik_yok"])
        self.assertTrue(tara(DJI, "dji avata 2 3 bataryalı")[0]["oneri"]["ozellikler"])

    def test_kanit(self):
        for metin, ad, var in (("sony a7 iii + 4 batarya", "2 batarya", True), ("2 adet bataryasi var", "2 batarya", True), ("yedek batarya", "2 batarya", True),
                               ("batarya 3 adet", "3 batarya", True), ("2x fz100 batarya", "2 batarya", True), ("combo seti +1 batarya", "yedek batarya", True), ("cift bataryali sarj istasyonu", "3 batarya", False), ("a7 iii pil 92", "2 batarya", False),
                               ("avata 2 combo (3 pil)", "3 batarya", True), ("8,5 inch teker", "8.5 inç", True), ("18.5 inc", "8.5 inç", False),
                               ("35 km/h", "25 km/sa", True), ("20 km/h", "25 km/sa", False), ("36v 10ah", "36 volt", True)):
            self.assertEqual(ozellik._yaziyor(ad, metin), var, (metin, ad))


class Olcu(unittest.TestCase):
    def test_olculer(self):
        for a, beklenen in (("elektrikli scooter 25 km hız", (("25 km/sa",), "elektrikli scooter")), ("elektrikli scooter 25 km/h", (("25 km/sa",), "elektrikli scooter")),
                            ("elektrikli scooter 8,5 inç", (("8.5 inç",), "elektrikli scooter")), ("elektrikli scooter 10 inç teker", (("10 inç",), "elektrikli scooter")),
                            ("elektrikli scooter 36v", (("36 volt",), "elektrikli scooter")), ("elektrikli scooter 15 kg", (("15 kg",), "elektrikli scooter")),
                            ("elektrikli scooter 20 kg ağırlık", (("20 kg",), "elektrikli scooter")),
                            ("sony a7c 24 mp", (("24 MP",), "sony a7c")), ("9 kg çamaşır makinesi", (("9 kg",), "çamaşır makinesi"))):
            self.assertEqual(teklif.aramayi_coz(a), beklenen, a)

    def test_olcu_modelin_ya_da_yapilandirmanin_parcasi(self):
        for a in ("dji mini 4k", "55 inç televizyon", "26 jant bisiklet", "macbook air 13 inç", "canon 50mm lens"):
            self.assertEqual(teklif.aramayi_coz(a)[0], (), a)

    def test_dogrulanmayan_soylenir(self):
        for y in ("10 inç", "8.5 inç", "15 kg", "10 inç teker"):
            s, n = tara(SCO, f"elektrikli scooter {y}")
            self.assertTrue(s["oneri"], y)
            self.assertNotIn("cocuk", teklif._katla(s["oneri"]["baslik"]))
            self.assertIn("ozellik_yok", n, y)
        self.assertEqual(tara(SCO, "elektrikli scooter 25 km/h")[0]["ozellik_yok"], [])

    def test_siteye_giden(self):
        self.assertEqual(secenek.site_metni("sony a7c 2 bataryalı"), "sony a7c")
        self.assertEqual(secenek.site_metni("elektrikli scooter 25 km/h"), "elektrikli scooter")
        self.assertEqual(secenek.site_metni("9 kg çamaşır makinesi"), "9 kg çamaşır makinesi")


class EScooter(unittest.TestCase):
    def test_yazim(self):
        for y in ("e-scooter", "e scooter", "escooter", "E-Scooter"):
            self.assertEqual(istek.ayir(y).urun, "elektrikli scooter")
        self.assertEqual(istek.ayir("xiaomi e-scooter 4").urun, "xiaomi elektrikli scooter 4")
        self.assertEqual(istek.ayir("e-bike").urun, "elektrikli bisiklet")
        self.assertEqual(istek.ayir("iscooter i9").urun, "iscooter i9")
        beklenen = tara(SCO, "elektrikli scooter")[0]["oneri"]["id"]
        for y in ("e-scooter", "escooter"):
            self.assertEqual(tara(SCO, y)[0]["oneri"]["id"], beklenen)


if __name__ == "__main__":
    unittest.main()
