"""Gövde + objektif, durum sözcüğü ve kısaltmalı model numarası aramaları (K-90): ilan varken "öneri yok" çıkmamalı."""

import unittest

from ikinciel import denetim, objektif, ozellik, teklif, yazilis
from tests.test_denetim_270 import DJI, SCO, TEL, ilan, tara

SONY = "sony_yedek_8.json"


def oneri(dosya, sorgu):
    return tara(dosya, sorgu)["oneri"] or {"id": "yok", "baslik": "", "fiyat": 0}


class GovdeVeObjektif(unittest.TestCase):
    def test_denetimdeki_aramalar(self):
        for q, id_ in [("sony a7 ii samyang 35mm", "85e6009460"), ("sony a7 iii samyang 35mm", "2b780d92fa"),
                       ("sony a7 iii samyang 50mm", "12f9b2388d"), ("sony a7 ii viltrox 85mm", "3b07d6bc52"),
                       ("sony a7c samyang 24mm", "0b7674b31d"), ("sony a6400 18-105", "14cfa98ccf")]:
            with self.subTest(sorgu=q):
                self.assertTrue(oneri(SONY, q)["id"].endswith(id_), oneri(SONY, q))

    def test_uygun_setler_elenmez(self):
        liste = {k["id"][-10:] for k in tara(SONY, "sony a7 iii sigma 24-70")["liste"]}
        self.assertTrue({"31bbc2eabc", "2a3fd50c81", "24883fd17a", "4f5cb66cf5"} <= liste)

    def test_arama_ayrilir(self):
        O = objektif.Objektif
        for q, o, g in [("sony a7 iii samyang 35mm f1.8", O("samyang", "35", "1.8", None), "sony a7 iii"),
                        ("nikon z6 ii 24-70 f4", O(None, "24-70", "4", None), "nikon z6 ii"),
                        ("canon r6 rf 24-105mm", O(None, "24-105", None, None), "canon r6"),
                        ("sony a6400 kit lens", O(None, None, None, "kit"), "sony a6400"),
                        ("sony a7 iii tamron", O("tamron", None, None, None), "sony a7 iii")]:
            self.assertEqual(objektif.objektif_ayir(q), (o, g), q)
        # yalnızca gövde, yalnızca objektif ya da aksesuar araması ayrılmaz
        for q in ("sony a7 iii", "sony 28-70", "sigma 24-70 sony", "sony a7 iii kafes", "iphone 17 pro max", "sony a7 iii 4k"):
            self.assertEqual(objektif.objektif_ayir(q), (None, q))

    def test_baslikta_objektif_okuma(self):
        for b, beklenen in [("SONY A73 TAMRON 35MM 2.8 LENS 18K 4 K", [("tamron", "35", "2.8")]),
                            ("Sony a73+35 mm 1,4 samyang lens", [("samyang", "35", "1.4")]),
                            ("SONY A7III 35 MM TAMRON LENS", [("tamron", "35", None)]),
                            ("Sony A7 II sigma 16mm1.4 sony 50mm 1.8 lensler", [("sigma", "16", "1.4"), ("sony", "50", "1.8")]),
                            ("Sony A6400 ve Sony SELP 18105G lens", [("sony", "18-105", None)]),
                            ("A7 III + SEL35F18 + 2870mm", [("sony", "35", "1.8"), (None, "28-70", None)]),
                            ("Sony a7 II ve 24×240 lens", [(None, "24-240", None)]), ("SONY A6400 | 10/10 kozmetik", [])]:
            self.assertEqual([tuple(o[:3]) for o in objektif.objektifler(b)], beklenen, b)

    def test_baska_objektif_onerilmez(self):
        def el(b, q):
            return teklif.eleme_nedeni(ilan(b), q)
        self.assertIsNone(el("Canon R6 + Sigma 35mm f1.4 Art", "canon r6 sigma 35mm"))
        self.assertIsNotNone(el("Canon R6 + Sigma 50mm f1.4 Art", "canon r6 sigma 35mm"))
        self.assertIsNotNone(el("Canon R6 + Tamron 35mm", "canon r6 sigma 35mm"))
        self.assertIsNotNone(el("Canon R6 + Sigma 85mm + Tamron 35mm", "canon r6 sigma 35mm"))
        self.assertIsNotNone(el("Canon R6 body", "canon r6 sigma 35mm"))
        self.assertIsNotNone(el("Canon R6 II + Sigma 35mm", "canon r6 sigma 35mm"))
        self.assertIsNotNone(el("Sony A7 III + 85mm f1.4", "sony a7 iii 85mm f1.8"))


class DurumSozcugu(unittest.TestCase):
    def test_yazan_ilan_varsa_o_onerilir(self):
        for d, q, sozcuk in [(SONY, "sony a7 iii düşük shutter", "düşük shutter"), (SONY, "sony a7 iii çiziksiz", "çiziksiz"),
                             (TEL, "iphone 17 pro max kutulu", "kutulu"), (TEL, "sıfır iphone 17 pro max", "sıfır")]:
            s = tara(d, q)
            self.assertIn(sozcuk, s["oneri"]["ozellikler"], q)
            self.assertEqual(s["ozellik_yok"], [])

    def test_yazan_yoksa_urunun_onerisi_ve_not(self):
        for d, q, yalin, sozcuk in [(DJI, "dji osmo action 3 kutulu", "dji osmo action 3", "kutulu"),
                                    (SCO, "xiaomi mi pro 2 garantili", "xiaomi mi pro 2", "garantili")]:
            s = tara(d, q)
            self.assertEqual(s["oneri"]["id"], oneri(d, yalin)["id"])
            self.assertEqual(s["ozellik_yok"], [sozcuk])
            self.assertIn("ozellik_yok", [n.get("kod") for n in denetim.oz_denetim(s, {}, None)])

    def test_ayirma(self):
        self.assertEqual(ozellik.ozellik_ayir("canon 600d faturalı kutulu"), (("kutulu", "faturalı"), "canon 600d"))
        for q in ("kutulu lego", "garantili elektrikli scooter", "sony a7 iii"):
            self.assertEqual(ozellik.ozellik_ayir(q), ((), q))

    def test_olumsuz_kanit_sayilmaz(self):
        for b in ("Sony A7 III garantisi bitti", "Sony A7 III garantisiz"):
            self.assertEqual(ozellik.ilan_ozellikleri({"baslik": b}, ("garantili",)), [])
        self.assertEqual(ozellik.ilan_ozellikleri({"baslik": "Sony A7 III 98.000 shutter"}, ("düşük shutter",)), [])
        self.assertEqual(ozellik.ilan_ozellikleri({"baslik": "Sony A7 III sıfır ayarda"}, ("sıfır",)), [])


class OlcumdeBulunanlar(unittest.TestCase):
    """Sekizinci turun ilk ölçümünde çıkan nedenler (54/63)."""

    def test_gm_kit_objektifi_degildir(self):
        o = objektif.objektif_ayir("sony a7 iii 24-70 gm")[0]
        self.assertTrue(o.gm)
        self.assertIsNotNone(teklif.eleme_nedeni(ilan("Sony A7 III + 24-70 mm Kit Lens", 70000), "sony a7 iii 24-70 gm"))
        self.assertIsNone(teklif.eleme_nedeni(ilan("Sony A7 III + 24-70mm f2.8 GM", 93000), "sony a7 iii 24-70 gm"))

    def test_yazilan_diyafram_one_gecer(self):
        self.assertTrue(oneri(SONY, "sony a7 iii 50mm f1.4")["id"].endswith("02dbff71f9"))

    def test_odaktan_sonrasi_surum_degildir(self):
        self.assertIsNone(teklif.eleme_nedeni(ilan("A7 S II 35 M 1.8 FE LENS", 56500), "sony a7s ii 35mm"))

    def test_marka_ve_seri_adinda_ozellik(self):
        self.assertEqual(ozellik.ozellik_ayir("volta vsm garantili"), (("garantili",), "volta vsm"))
        self.assertEqual(ozellik.ozellik_ayir("garantili volta"), ((), "garantili volta"))

    def test_aciklamadaki_baska_govde(self):
        ac = "Sony Alpha A7 S2 ve 24-70 lens satılıktır. Marka Sony Model Alpha a7 II"
        self.assertTrue(teklif._aciklama_celiskisi(teklif.baslik_hazirla(ac, "sony a7 ii"), "sony a7 ii"))
        ac = "Ödevler için a7s ii'ye geçmek istiyorum. Marka Sony Model a7 II"
        self.assertIsNone(teklif._aciklama_celiskisi(teklif.baslik_hazirla(ac, "sony a7 ii"), "sony a7 ii"))


class Kucukler(unittest.TestCase):
    def test_kisaltmali_model_numarasi(self):
        for q in ("onvo 006", "onvo 06", "onvo ov-006", "onvo ov006"):
            self.assertTrue(oneri(SCO, q)["id"].endswith("b58a0a28ac"), q)
        self.assertEqual(teklif.aramayi_coz("volta vt1")[1], "volta vt1")
        self.assertEqual(yazilis.ilan_kodu("onvo ov kx01", ["onvo", "1"], "onvo"), "onvo ov kx01")
        self.assertEqual(yazilis.ilan_kodu("samsung sm 9", ["samsung", "9"], None), "samsung sm 9")
        self.assertEqual(teklif.aramayi_coz("sony a7 iii")[1], "sony a7 iii")

    def test_renkli_ozel_seri(self):
        self.assertTrue(oneri(SCO, "xiaomi mi pro 2 mercedes amg")["id"].endswith("ca864f582d"))
        self.assertIsNone(tara(DJI, "dji fpv")["oneri"])  # K-88: gözlük drone değildir

    def test_olmayan_hafiza_tahmin_edilmez(self):
        s = tara(TEL, "iphone 17 pro max 128gb")
        self.assertIsNone(s["oneri"])
        self.assertIn("hafiza_yok", [n.get("kod") for n in denetim.oz_denetim(s, {}, None)])
        # Hafızayı kimse yazmıyorsa ilan yine önerilir
        il = [ilan(f"iPhone 15 temiz no:{n}", 30000 + n, id=str(n)) for n in range(4)]
        self.assertIsNotNone(teklif.degerlendir(il, "iphone 15 256gb")["oneri"])

    def test_kiyas_yokken_fiyat_sayilir(self):
        il = [ilan("Fuji X-T3 body, ek batarya hediyeli", 44000, id="a"), ilan("Fuji X-T3 body", 36000, id="b")]
        self.assertEqual(teklif.degerlendir(il, "fuji x-t3")["oneri"]["id"], "b")


if __name__ == "__main__":
    unittest.main()
