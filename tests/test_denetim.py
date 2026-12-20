"""K-47: öz denetim ve teşhis paketi."""

import json
import tempfile
import unittest

from ikinciel import denetim, uygulama

SAYFA = ('<html><head><script>var x=1</script></head><body><div class="classifiedDetail">'
         '<div class="user-info-module"><h5>Mehmet Satıcıoğlu</h5><span>0555 999 88 77</span></div>'
         '<a href="/magaza/mehmet" class="x">mağaza</a><div class="desc-yeni">İletişim: ali@ornek.com</div>'
         + "<p>dolgu</p>" * 4000 + '</div></body></html>')


class DenetimTest(unittest.TestCase):
    def setUp(self):
        self.dizin = tempfile.mkdtemp()
        uygulama.baslat(self.dizin)

    def test_parca_kisisel_veri_tasimaz(self):
        p = denetim.temiz_parca(SAYFA)
        for yasak in ("Satıcıoğlu", "0555", "ali@ornek.com", "/magaza/", "<script"):
            self.assertNotIn(yasak, p)
        self.assertLessEqual(len(p), denetim.PARCA_BOYU)
        self.assertIn("desc-yeni×1", denetim.sinif_ipuclari(SAYFA))

    def test_aciklamasiz_ilan_teshise_yazilir(self):
        uygulama.sayfa_oku(SAYFA.replace("<div class=\"desc-yeni\">", "<h1>Sony A7C Body</h1><div class=\"fiyat\">"
                                         "38.500 TL</div><div class=\"z\">"),
                           "https://www.sahibinden.com/ilan/elektronik-sony-a7c-body-1234567/detay", 12000)
        t = denetim.oku(self.dizin)
        self.assertTrue(any(o["tur"] == "yavas" for o in t["olaylar"]))

    def test_dogrulama_olayi_bir_kez_sayilir(self):
        for _ in range(5):
            denetim.olay(self.dizin, "dogrulama", "x", "https://www.sahibinden.com/arama")
        self.assertEqual(len(denetim.oku(self.dizin)["olaylar"]), 1)

    def test_oz_denetim_maddeleri(self):
        s = {"liste": [{"grup": "tek", "model_belirsiz": False}] * 3, "olasi_birinci_okunmadi": ["a"],
             "okunamayan": [], "oneri_dogrulanmadi": False}
        ist = {"sayfalama_hatasi": True, "site_toplam": 83, "gorulen": list(range(66)),
               "sayfalar": [{"siralama_uygulandi": False}]}
        kodlar = [d["kod"] for d in denetim.oz_denetim(s, ist, {"en_iyi": None, "neden": "yok"}, {})]
        for k in ("sayfalama", "eksik_ilan", "siralama", "olasi_birinci", "az_ilan", "sifir_yok"):
            self.assertIn(k, kodlar)
        self.assertNotIn("kesin", kodlar)
        s["olasi_birinci_okunmadi"] = []
        s["liste"] = [{"grup": "tek", "model_belirsiz": False}] * 10
        d = denetim.oz_denetim(s, {"site_toplam": 60, "gorulen": list(range(60))}, {"en_iyi": {"x": 1}}, {})
        self.assertEqual(d[0]["kod"], "kesin")
        self.assertIn("60 ilanın 60 tanesi", d[0]["metin"])

    def test_disa_aktarim_teshis_ve_denetim_icerir(self):
        satir = lambda n: (f'<tr class="searchResultsItem"><td class="searchResultsTitleValue"><a class="classifiedTitle" '  # noqa
                           f'href="/ilan/elektronik-sony-a7c-body-{n}/detay">Sony A7C Body</a></td>'
                           f'<td class="searchResultsPriceValue"><div>{30 + n % 50}.000 TL</div></td></tr>')
        html = f"<html><body><span>{120} ilan</span><table>{''.join(satir(n) for n in range(1000000, 1000050))}</table></body></html>"
        uygulama.sayfa_oku(html, "https://www.sahibinden.com/arama?query_text=A7C&pagingSize=50&sorting=price_asc", 2500)
        r = json.loads(uygulama.disa_aktar("A7C"))
        with open(r["dosyalar"][0], encoding="utf-8") as f:
            veri = json.load(f)
        self.assertIn("sayfa_kumeleri", veri["teshis"])
        self.assertEqual(len(list(veri["teshis"]["sayfa_kumeleri"].values())[0]), 50)
        self.assertEqual(veri["tarama"]["sayfalar"][0]["yukleme_ms"], 2500)
        self.assertTrue(any(d["kod"] == "eksik_ilan" for d in veri["denetim"]))
        p = json.loads(uygulama.sonuc("A7C"))
        self.assertTrue(p["denetim"])


if __name__ == "__main__":
    unittest.main()
