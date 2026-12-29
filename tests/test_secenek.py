"""K-97: ürünü anlatmayan sözler, tür aramasındaki nitelikler, yazılan fiyat aralığı ve "veya" ile seçenekli arama."""
import os
import sys
import tempfile
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [KOK, os.path.join(KOK, "araclar")]
from dogruluk import _ilanlar  # noqa: E402
from ikinciel import denetim, istek, kaynaklar, secenek, teklif, uygulama  # noqa: E402

IPH, SONY = "iphone17promax_disa_aktarim_2.json", "sony_yedek_8.json"
SCO, DJI = "elektrikli_scooter_disa_aktarim.json", "dji_disa_aktarim.json"
I17 = "iphone 17 pro max"


def tara(dosya, sorgu):
    s = teklif.degerlendir(_ilanlar(dosya), sorgu)
    return s, {n.get("kod"): n["metin"] for n in denetim.oz_denetim(s, {}, None)}


class Dilek(unittest.TestCase):
    def test_urunu_anlatmayan_soz(self):
        for y in ("en ucuz {}", "{} en ucuz", "uygun fiyatlı {}", "{} fiyatları", "kaliteli {}", "en uygun fiyatlı {}", "fiyat performans {}",
                  "başlangıç için {}", "yeni başlayanlar için {}", "ekonomik {}", "çok satan {}", "{} modelleri", "ucuz bir {}"):
            for u in ("elektrikli scooter", "sony a7c", I17, "bulaşık makinesi"):
                self.assertEqual(istek.ayir(y.format(u)).urun, u, y)
        self.assertIn("iyi durumda", istek.ayir(f"iyi durumda {I17}").urun)

    def test_oneri_ayni_kalir(self):
        for dosya, u, aramalar in ((SCO, "elektrikli scooter", ("en ucuz elektrikli scooter", "elektrikli scooter fiyatları", "kaliteli elektrikli scooter")),
                                   (DJI, "drone", ("en ucuz drone", "başlangıç için drone")),
                                   (SONY, "sony kamera", ("en ucuz sony kamera",))):
            beklenen = tara(dosya, u)[0]["oneri"]["id"]
            for a in aramalar:
                self.assertEqual(tara(dosya, a)[0]["oneri"]["id"], beklenen, a)


class Nitelik(unittest.TestCase):
    def test_tur_sozleri(self):
        for a, beklenen in (("kameralı drone", (("kameralı",), "drone")), ("4k drone", (("4k",), "drone")),
                            ("elektrikli scooter 40 km menzil", (("40 km menzil",), "elektrikli scooter")),
                            ("menzili en az 40 km olan elektrikli scooter", (("40 km menzil",), "elektrikli scooter")),
                            ("elektrikli scooter 100 kg taşıyan", (("100 kg taşıma",), "elektrikli scooter")),
                            ("uzun menzilli elektrikli scooter", (("uzun menzilli",), "elektrikli scooter")),
                            ("video çekimi için kamera", (("video çekimi",), "kamera")),
                            ("öğrenci için laptop", (("öğrenci",), "laptop"))):
            self.assertEqual(teklif.aramayi_coz(a), beklenen, a)

    def test_urun_adi_olabilecek_soz_ayrilmaz(self):
        for a in ("titan drone", "airpods pro kulaklık", "bravia televizyon", "dji neo", "xiaomi scooter 4", "elektrikli scooter"):
            self.assertEqual(teklif.aramayi_coz(a)[0], (), a)

    def test_dogrulanamayan_uyari_olur(self):
        s, n = tara(SCO, "elektrikli scooter 40 km menzil")
        self.assertTrue(s["oneri"])
        self.assertIn("40 km menzil", n["ozellik_yok"])

    def test_yazan_ilan_one_gecer(self):
        il = [{"id": str(n), "baslik": b, "fiyat": f, "kaynak": "t", "url": "", "aciklama": a} for n, (b, f, a) in enumerate((
            ("Kugoo Elektrikli Scooter", 9000, "Menzil 20 km"), ("Rks Elektrikli Scooter", 9500, "sorunsuz"), ("Onvo Elektrikli Scooter", 10000, "45 km menzil, 120 kg taşıma kapasitesi"),
            ("Volta Elektrikli Scooter", 10500, "temiz")))]
        s = teklif.degerlendir(il, "elektrikli scooter 40 km menzil")
        self.assertEqual((s["oneri"]["id"], s["ozellik_yok"]), ("2", []))
        self.assertNotIn("0", [k["id"] for k in s["liste"]])  # 20 km yazıyor
        self.assertEqual(teklif.degerlendir(il, "elektrikli scooter 100 kg taşıyan")["oneri"]["id"], "2")


class Aralik(unittest.TestCase):
    def test_para_sozu_olmadan(self):
        for y in ("55000-60000", "55000 60000", "55.000-60.000", "55.000 - 60.000", "60000-55000", "55000 ile 60000", "55-60 bin"):
            i = istek.ayir(f"{I17} {y}")
            self.assertEqual((i.urun, i.en_az, i.en_cok), (I17, 55000, 60000), y)
        self.assertEqual(istek.ayir("elektrikli scooter 5000-10000")[:3], ("elektrikli scooter", 10000, 5000))
        self.assertEqual(istek.ayir(f"{I17} 60000-70000 gümüş")[:3], (f"{I17} gümüş", 70000, 60000))

    def test_aralik_olmayan(self):
        for a in ("sony 6400-6600", "rtx 4070-4080", "i5 10400-12400 işlemci", "canon 24-70", "powerbank 10000-20000", "18k altın kolye 12000-15000", "sony a7 iii 28-70"):
            self.assertEqual(istek.ayir(a)[:3], (a, None, None), a)

    def test_oneri_aralikta(self):
        for y in ("55000-60000", "55000 60000"):
            f = tara(IPH, f"{I17} {y}")[0]["oneri"]["fiyat"]
            self.assertTrue(55000 <= f <= 60000)


class Secenek(unittest.TestCase):
    def test_ayir(self):
        for a, *beklenen in (
                ("sony a7c veya a7 iii", "sony a7c", "sony a7 iii"), ("sony a7 iii ya da a7 ii", "sony a7 iii", "sony a7 ii"),
                ("sony a7c, a7 iii veya a7 ii", "sony a7c", "sony a7 iii", "sony a7 ii"), ("ya sony a7c ya a7 iii", "sony a7c", "sony a7 iii"),
                ("xiaomi mi pro 2 veya segway ninebot f2", "xiaomi mi pro 2", "segway ninebot f2"),
                ("dji mini 4 pro veya mini 3", "dji mini 4 pro", "dji mini 3"), ("dji osmo pocket 3 veya action 4", "dji osmo pocket 3", "dji osmo action 4"),
                ("dji neo 2 veya flip", "dji neo 2", "dji flip"), (f"{I17} veya 16 pro max 256", f"{I17} 256", "iphone 16 pro max 256"),
                (f"{I17} 256 ya da 512 gümüş", f"{I17} 256 gümüş", f"{I17} 512 gümüş"), ("iphone 17 pro veya pro max", "iphone 17 pro", I17),
                ("sony a7c veya a7 iii kutulu", "sony a7c kutulu", "sony a7 iii kutulu"), ("xiaomi veya segway scooter", "xiaomi scooter", "segway scooter"),
                ("sony a7 iii 24-70 veya 28-75", "sony a7 iii 24-70", "sony a7 iii 28-75"), ("ps5 veya xbox series x", "ps5", "xbox series x"),
                ("macbook air m2 veya m3", "macbook air m2", "macbook air m3"), ("robot süpürge veya dikey süpürge", "robot süpürge", "dikey süpürge")):
            self.assertEqual(secenek.sorgular(a), tuple(beklenen), a)

    def test_ayri_urun_olmayan(self):
        for a, urun in ((f"{I17} gümüş ya da mavi 512", f"{I17} gümüş mavi 512"), (f"{I17} ankara veya izmir 512", f"{I17} 512"),
                        (f"{I17} 50 bin veya altı", I17), (f"{I17} turuncu veya lacivert olmasın", I17), ("sony a7c veya", "sony a7c"),
                        (f"{I17} kutulu veya faturalı", f"{I17} kutulu faturalı")):
            self.assertEqual((istek.ayir(a).urun, secenek.sorgular(a)), (urun, ()), a)

    def test_en_iyi_secenek_onerilir(self):
        for dosya, a, b, c in ((SONY, "sony a7c veya a7 iii", "sony a7c", "sony a7 iii"), (DJI, "dji mini 4 pro veya mini 3", "dji mini 4 pro", "dji mini 3"),
                               (SCO, "xiaomi mi pro 2 veya segway ninebot f2", "xiaomi mi pro 2", "segway ninebot f2")):
            s, n = tara(dosya, a)
            tekler = [tara(dosya, x)[0]["oneri"] for x in (b, c)]
            self.assertIn((s["oneri"]["id"], s["oneri"]["kiyas"]), [(o["id"], o["kiyas"]) for o in tekler if o], a)  # kendi modelinin kıyasıyla
            self.assertEqual(s["liste"][0]["id"], s["oneri"]["id"])
            self.assertEqual([x["sorgu"] for x in s["secenekler"]], [b, c])
            self.assertIn(b, n["secenek"])
            kimlikler = [k["id"] for k in s["liste"]]
            self.assertEqual(len(kimlikler), len(set(kimlikler)))

    def test_butce_hepsine_uygulanir(self):
        s, _ = tara(SONY, "sony a7c veya a7 iii 40 bin altı")
        self.assertTrue(s["liste"] and all(k["fiyat"] <= 40000 for k in s["liste"]))

    def test_siteye_ilk_secenek_gider(self):
        self.assertEqual(secenek.site_metni("sony a7c veya a7 iii 40 bin altı"), "sony a7c")
        self.assertEqual(secenek.site_metni("elektrikli scooter 100 kg taşıyan"), "elektrikli scooter")
        self.assertNotIn("veya", kaynaklar.KAYNAKLAR["letgo"].arama_url("sony a7c veya a7 iii"))

    def test_uygulama_paketi(self):
        with tempfile.TemporaryDirectory() as d:
            uygulama.baslat(d) if hasattr(uygulama, "baslat") else self.skipTest("başlatma yok")
            self.assertEqual(uygulama._sifir_cek("sony a7c veya a7 iii")["durum"], "atlandi")
            self.assertEqual(uygulama._sonuc_paketi("sony a7c veya a7 iii", [])["sonuc"]["secenekler"][1]["sorgu"], "sony a7 iii")


if __name__ == "__main__":
    unittest.main()
