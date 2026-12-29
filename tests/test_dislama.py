"""K-96: aramada istenmeyen özellikler ("yurt dışı olmasın", "turuncu hariç", "kafessiz") tersine okunmaz."""
import os
import sys
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [KOK, os.path.join(KOK, "araclar")]
from dogruluk import _ilanlar  # noqa: E402
from ikinciel import denetim, dislama, istek, renk, teklif, tur  # noqa: E402

IPH, SONY = "iphone17promax_disa_aktarim_2.json", "sony_yedek_8.json"
SCO, DJI = "elektrikli_scooter_disa_aktarim.json", "dji_disa_aktarim.json"
I17 = "iphone 17 pro max"


def tara(dosya, sorgu):
    s = teklif.degerlendir(_ilanlar(dosya), sorgu)
    o = s["oneri"]
    ilan = next((i for i in _ilanlar(dosya) if o and i["id"] == o["id"]), None)
    return s, ilan, {n.get("kod"): n["metin"] for n in denetim.oz_denetim(s, {}, None)}


class Ayirma(unittest.TestCase):
    def esit(self, sorgu, urun, *adlar):
        i = istek.ayir(sorgu)
        self.assertEqual((i.urun, tuple(x.ad for x in i.dis)), (urun, adlar), sorgu)

    def test_disla_sozleri(self):
        for y in ("yurtdışı olmayan", "yurt dışı olmasın", "yurt dışı değil", "yurt dışı hariç", "yurtdışı istemiyorum",
                  "yurt dışından gelen olmasın", "yurt dışı almak istemiyorum"):
            self.esit(f"{I17} {y}", I17, "yurt dışı")
        self.esit(f"turuncu olmayan {I17}", I17, "turuncu")
        self.esit(f"{I17} kozmik turuncu hariç", I17, "turuncu")
        self.esit(f"{I17} turuncu ve gümüş olmasın", I17, "turuncu", "gümüş")
        self.esit(f"{I17} turuncu gümüş olmasın", I17, "turuncu", "gümüş")
        self.esit(f"{I17} ne turuncu ne gümüş", I17, "turuncu", "gümüş")
        self.esit(f"{I17} 256 olmasın", I17, "256 GB")
        self.esit(f"{I17} 256 gb turuncu olmasın", f"{I17} 256 gb", "turuncu")
        self.esit(f"{I17} hasarlı veya çizik olmasın", I17, "hasarlı", "çizik")
        self.esit(f"{I17} istanbul olmasın", I17, "İstanbul")
        self.esit("dji osmo pocket 3 combo olmasın", "dji osmo pocket 3", "combo")
        self.esit("xiaomi olmayan elektrikli scooter", "elektrikli scooter", "xiaomi")
        self.esit("elektrikli scooter xiaomi ve onvo olmasın", "elektrikli scooter", "xiaomi", "onvo")
        self.esit("elektrikli scooter mi pro 2 olmasın", "elektrikli scooter", "mi pro 2")
        self.esit("sony kamera a7 ii değil a7 iii", "sony kamera a7 iii", "a7 ii")
        self.esit("dji neo 2 olmasın", "dji neo", "neo 2")
        self.esit("sony a7 ii 28-70 olmasın", "sony a7 ii", "28-70")
        self.esit(f"{I17} hiç turuncu istemiyorum", I17, "turuncu")
        self.esit(f"hiç kullanılmamış {I17}", f"hiç kullanılmamış {I17}")
        self.esit("sony a7 iii tamron lens olmasın", "sony a7 iii", "tamron")
        self.esit(f"{I17} rengi turuncu olmasın", I17, "turuncu")
        self.esit(f"{I17} turuncudan başka renk", I17, "turuncu")
        self.esit("sony a7 iii body çizik olmasın", "sony a7 iii body", "çizik")

    def test_ekli(self):
        self.esit("sony a7 iii kafessiz", "sony a7 iii", "kafes")
        for y in ("lenssiz", "objektifsiz", "lens olmadan", "lens yok", "kit lensli olmasın"):
            self.esit(f"sony a7c {y}", "sony a7c", "lens")
        for q in (f"{I17} takassız", f"{I17} değişensiz", f"{I17} kutusuz", f"{I17} garantisiz", f"{I17} takas olmasın", "ps5 disksiz",
                  "kablosuz kulaklık", "torbasız süpürge", "sony a7 iii body", f"{I17} mavi", "28-70 lens", ""):
            self.esit(q, q)

    def test_cift_olumsuz_ve_sinir(self):
        self.esit(f"{I17} garantisiz olmasın", f"{I17} garantili")
        self.esit(f"{I17} garantisi olmayan istemiyorum", f"{I17} garantili")
        self.esit(f"{I17} kutu önemli değil", I17)
        self.esit(f"{I17} pahalı olmasın", I17)
        self.assertEqual(istek.ayir(f"{I17} 50 bin üstü olmasın").en_cok, 50000)
        self.assertEqual(istek.ayir(f"{I17} 40 bin altı olmasın").en_az, 40000)
        self.assertEqual(istek.ayir(f"{I17} pil 90 altı olmasın").pil, 90)
        self.assertEqual(istek.ayir("sony a7 iii 20 bin shutter üstü olmasın").shutter, 20000)


class IlandaVarMi(unittest.TestCase):
    def var(self, ad, metin, **k):
        return dislama.tasiyor(dict({"baslik": "iPhone 17 Pro Max", "aciklama": metin}, **k), dislama.Dis("soz", ad), I17)

    def test_soz(self):
        self.assertTrue(self.var("çizik", "ekranda ufak çizik var"))
        self.assertTrue(self.var("hasarlı", "hasar kaydı var"))
        for m in ("çiziksiz", "çizik yok", "herhangi bir çizik bulunmamaktadır"):
            self.assertIs(self.var("çizik", m), False, m)
        self.assertIsNone(self.var("çizik", "temiz telefon"))
        self.assertIs(self.var("değişen", "değişeni yok"), False)


class Oneri(unittest.TestCase):
    def test_yurt_disi(self):
        for y in ("yurtdışı olmayan", "yurt dışı olmasın", "yurt dışı değil"):
            s, ilan, _ = tara(IPH, f"{I17} {y}")
            self.assertIs(dislama.tasiyor(ilan, dislama.Dis("ozellik", "yurt dışı"), I17), False)
            self.assertFalse(any(k["grup"] == "kayitsiz" for k in s["liste"]))
        self.assertEqual(tara(IPH, f"{I17} yurt dışı")[0]["oneri"]["grup"], "kayitsiz")  # istenen eskisi gibi

    def test_renk_ve_hafiza(self):
        for y, r in (("gümüş istemiyorum", "gümüş"), ("turuncu olmasın", "turuncu"), ("turuncu hariç", "turuncu"), ("lacivert olmasın", "mavi")):
            r_ilan = renk.ilan_renkleri(tara(IPH, f"{I17} {y}")[1], I17)
            self.assertTrue(r_ilan and r not in r_ilan, y)
        self.assertNotIn(tara(IPH, f"{I17} 256 olmasın")[0]["oneri"]["hafiza_gb"], (256, None))

    def test_govde(self):
        for y in ("lenssiz", "objektifsiz", "lens olmadan"):
            self.assertEqual(tara(SONY, f"sony a7c {y}")[0]["oneri"]["id"], tara(SONY, "sony a7c body")[0]["oneri"]["id"])
        s, ilan, _ = tara(SONY, "sony a7 iii kafessiz")
        self.assertGreater(ilan["fiyat"], 30000)
        self.assertNotIn("kafes", teklif._katla(ilan["baslik"]))

    def test_diger_urunler(self):
        self.assertNotIn("combo", tara(DJI, "dji osmo pocket 3 combo olmasın")[1]["baslik"].lower())
        for y in ("olmasın", "hariç"):
            self.assertNotEqual(tur.marka(tur.k(tara(SCO, f"elektrikli scooter xiaomi {y}")[1]["baslik"])), "xiaomi")

    def test_bilgi_yoksa_soylenir(self):
        s, _, n = tara(DJI, "dji osmo pocket 3 yurt dışı olmasın")
        self.assertTrue(s["oneri"])
        self.assertIn("yurt dışı", n["istenmeyen_belirsiz"])

    def test_hepsi_istenmeyense_soylenir(self):
        il = [{"id": str(n), "baslik": "Sony A7C Body siyah", "fiyat": 40000 + n, "kaynak": "t", "url": ""} for n in range(4)]
        s = teklif.degerlendir(il, "sony a7c siyah olmasın")
        self.assertIsNone(s["oneri"])
        self.assertIn("siyah", {x.get("kod"): x["metin"] for x in denetim.oz_denetim(s, {}, None)}["istek_yok"])


if __name__ == "__main__":
    unittest.main()
