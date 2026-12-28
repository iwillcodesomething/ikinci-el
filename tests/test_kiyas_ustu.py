"""K-95: kıyasının çok üstündeki tek ilan önerilmez, tanınmayan tek söz bütün ilanları elemez, yazılan güç denetlenir."""
import os
import sys
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [KOK, os.path.join(KOK, "araclar")]
from dogruluk import _ilanlar  # noqa: E402
from ikinciel import denetim, istek, ozellik, teklif, tur  # noqa: E402

IPH, SONY = "iphone17promax_disa_aktarim_2.json", "sony_yedek_8.json"
SCO, DJI = "elektrikli_scooter_disa_aktarim.json", "dji_disa_aktarim.json"


def tara(dosya, sorgu):
    s = teklif.degerlendir(_ilanlar(dosya), sorgu)
    return s, {n.get("kod"): n["metin"] for n in denetim.oz_denetim(s, {}, None)}


def oneri_id(dosya, sorgu):
    s, _ = tara(dosya, sorgu)
    return s["oneri"] and s["oneri"]["id"]


class CokPahali(unittest.TestCase):
    def test_bildirilen_aramalar(self):
        for q in ("iphone 17 pro max lacivert 512", "iphone 17 pro max mavi 512"):
            s, n = tara(IPH, q)
            self.assertIsNone(s["oneri"])
            self.assertIn("149.999 TL", n["cok_pahali"])
            self.assertIn("öneri yapılmadı", n["cok_pahali"])
            k = next(x for x in s["liste"] if x["id"].endswith("aa5330"))  # listede durur, teklif aralığı verilmez
            self.assertTrue(k["cok_pahali"])
            self.assertIsNone(k["teklif_araligi"])

    def test_makul_fark_onerilir(self):
        s, n = tara(IPH, "iphone 17 pro max 2tb")  # daha büyük hafıza, kıyasın %30 üstünde
        self.assertTrue(s["oneri"])
        self.assertNotIn("cok_pahali", n)

    def test_parca_aramasinda_uygulanmaz(self):
        self.assertTrue(oneri_id(SCO, "elektrikli scooter motoru 1000w"))


class TaninmayanSoz(unittest.TestCase):
    def test_govde_yazimlari_ayni(self):
        for q in ("sony a7 iii body only", "sony a7 iii only body", "sony a7 iii sadece gövde", "sony a7 iii acele"):
            self.assertEqual(oneri_id(SONY, q), oneri_id(SONY, "sony a7 iii body"), q)

    def test_durum_sozu_oneriyi_kapatmaz(self):
        for d, q in ((SONY, "sony a7c takassız"), (SONY, "sony a7c pazarlıklı"), (SONY, "sony a7c yurt içi garantili"),
                     (SONY, "sony a7c hediyeli"), (SONY, "sony a7c öğrenciden"), (DJI, "dji osmo action 4 takassız"),
                     (DJI, "dji neo takassız"), (SCO, "elektrikli scooter takassız"), (SCO, "garantili elektrikli scooter"),
                     (IPH, "iphone 17 pro max takassız")):
            s, n = tara(d, q)
            self.assertTrue(s["oneri"], q)
            self.assertEqual(bool(s["ozellik_yok"]), "ozellik_yok" in n, q)

    def test_kanit(self):
        def var(ad, metin):
            return bool(ozellik.ilan_ozellikleri({"baslik": "Sony A7C", "aciklama": metin}, (ad,)))
        for m in ("takas yok", "Takas düşünmüyorum", "takas kabul etmiyorum", "TAKASSIZ", "Takas teklifi yollamayın"):
            self.assertTrue(var("takassız", m), m)
        for m in ("takas olur", "takaslı", "takas yapılır"):
            self.assertFalse(var("takassız", m), m)
        self.assertTrue(var("pazarlıklı", "pazarlık payı vardır"))
        self.assertFalse(var("pazarlıklı", "pazarlık payı maalesef yok"))
        self.assertTrue(var("pazarlıksız", "pazarlık yok"))

    def test_baska_model_onerilmez(self):
        for d, q in ((SONY, "sony a7 iv"), (SONY, "sony a7 iv takassız"), (SONY, "sony a6700"), (SONY, "sony a6700 body only"),
                     (SONY, "sony a7cr"), (SONY, "sony a7 v"), (DJI, "dji air 3"), (DJI, "dji air 3 takassız"),
                     (DJI, "dji avata 3")):
            self.assertIsNone(oneri_id(d, q), q)
        self.assertTrue(oneri_id(DJI, "dji mini 3 takassız").endswith("f8311f"))

    def test_hic_gecmeyen_soz_soylenir(self):
        s, n = tara(SONY, "sony a7 iii zzz")
        self.assertIsNone(s["oneri"])
        self.assertIn('"zzz"', n["soz_yok"])

    def test_model_ve_tur_sozu_ayrilmaz(self):
        for q in ("sony a7 iii lensli", "sony a7 iii", "playstation 5 diskli", "kablosuz kulaklık", "kutulu lego", "dji mini 4 pro"):
            self.assertEqual(teklif._durum_sozu(q), ((), q))


class Guc(unittest.TestCase):
    def test_ayirma(self):
        for q, urun, az, cok in (("elektrikli scooter 500w", "elektrikli scooter", 500, None),
                                 ("elektrikli scooter 500 watt", "elektrikli scooter", 500, None),
                                 ("350 watt elektrikli scooter", "elektrikli scooter", 350, None),
                                 ("elektrikli scooter 1.000 watt üstü", "elektrikli scooter", 1000, None),
                                 ("elektrikli scooter motor gücü en az 500w", "elektrikli scooter", 500, None),
                                 ("elektrikli scooter 500 wattan az", "elektrikli scooter", None, 500),
                                 ("elektrikli scooter en az 350w en fazla 800w", "elektrikli scooter", 350, 800),
                                 ("elektrikli scooter en fazla 250w", "elektrikli scooter", None, 250),
                                 ("elektrikli scooter 250 watt altı", "elektrikli scooter", None, 250)):
            i = istek.ayir(q)
            self.assertEqual((i.urun, i.guc, i.guc_ust), (urun, az, cok), q)
        for q in ("iphone 65w şarj aleti", "scooter şarj aleti 84w", "monitör 65w", "volta vsm"):
            self.assertIsNone(istek.ayir(q).guc, q)

    def test_ilandan_okuma(self):
        for b, a, w in (("Onvo OV-012 800w", "", 800), ("Mi Pro 4 700 W Scooter", "42V 71W şarj", 700),
                        ("Scooter", "71W adaptör, 350 watt motor", 350), ("Scooter 1.000 watt", "", 1000), ("Scooter 48V", "", None)):
            self.assertEqual(tur.guc_watt({"baslik": b, "aciklama": a}), w)

    def test_iki_yazilis_ayni_ve_guc_karsilanir(self):
        for w in (350, 500, 800):
            a, b = (tara(SCO, f"elektrikli scooter {w}{y}")[0]["oneri"] for y in ("w", " watt"))
            self.assertEqual(a["id"], b["id"])
            ilan = next(i for i in _ilanlar(SCO) if i["id"] == a["id"])
            self.assertGreaterEqual(tur.guc_watt(ilan), w)

    def test_karsilanmayan_guc_soylenir(self):
        s, n = tara(SCO, "elektrikli scooter 5000w")
        self.assertIsNone(s["oneri"])
        self.assertIn("5000 W", n["istek_yok"])
        self.assertIn("güç (watt)", tara(SCO, "elektrikli scooter 500w")[1]["olcut_belirsiz"])


if __name__ == "__main__":
    unittest.main()
