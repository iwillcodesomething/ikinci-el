"""K-52: "Benim için önemli" kriterleri (isteğe bağlı, varsayılan = olağan puanlama)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_kategoriler import ilan  # noqa: E402

from ikinciel import kriter, teklif, uygulama  # noqa: E402

Y = "cep-telefonu-aksesuar-cep-telefonu"


def ilanlar():
    l = [ilan(f"iPhone 15 128GB temiz {n}", 32000 + n * 500, "Alındığı Yer Yurt içi. Pil sağlığı %90.", Y) for n in range(6)]
    l += [ilan("iPhone 15 128GB ekranı değişti", 27000, "Ekranı değişti, sorunsuz çalışıyor. Alındığı Yer Yurt içi. Pil %95", Y),
          ilan("iPhone 15 128GB YD", 22000, "Yurt dışı, pasaport kaydı. Pil sağlığı %97. Faturalı kutulu.", Y),
          ilan("iPhone 15 128GB YD temiz", 23000, "Alındığı Yer Yurt dışı. Pil %92", Y),
          ilan("iPhone 15 128GB YD 3", 24000, "Alındığı Yer Yurt dışı. Pil %90", Y),
          ilan("iPhone 15 128GB pil 79", 29000, "Pil sağlığı %79. Alındığı Yer Yurt içi", Y)]
    return l


class KriterTest(unittest.TestCase):
    def test_varsayilan_bugunku_davranis(self):
        l = ilanlar()
        a = teklif.degerlendir(l, "iphone 15 128gb")
        b = teklif.degerlendir(l, "iphone 15 128gb", kriterler={})
        self.assertEqual(a["oneri"]["id"], b["oneri"]["id"])
        self.assertEqual([k["puan"] for k in a["liste"]], [k["puan"] for k in b["liste"]])
        self.assertIsNone(a["en_iyi_kayitsiz"])
        self.assertEqual(a["kriterler"], [])

    def test_ekran_degisimi_onemli_degil_ve_kabul_etmem(self):
        s = teklif.degerlendir(ilanlar(), "iphone 15 128gb", kriterler={"ekran_degisim": "onemli_degil"})
        k = next(x for x in s["liste"] if "ekranı değişti" in x["baslik"])
        m = next(x for x in k["maddeler"] if x["metin"].startswith("Ekranı değişmiş"))
        self.assertEqual(m["puan"], 0)
        self.assertIn("önemli değil", m["metin"])
        self.assertEqual(s["oneri"]["id"], k["id"])  # en ucuz kayıtlı ve sorunsuz: artık öneri
        s = teklif.degerlendir(ilanlar(), "iphone 15 128gb", kriterler={"ekran_degisim": "kabul_etmem"})
        self.assertTrue(any("ekranı değişti" in e["baslik"] and e["neden"].startswith("Kriteriniz")
                            for e in s["elenen"]))

    def test_kayitsiz_kabul_ederim_ayri_kart(self):
        s = teklif.degerlendir(ilanlar(), "iphone 15 128gb", kriterler={"kayitsiz": "kabul_ederim"})
        self.assertEqual(s["oneri"]["grup"], "tek")
        self.assertEqual(s["en_iyi_kayitsiz"]["grup"], "kayitsiz")
        fiyat = next(m for m in s["en_iyi_kayitsiz"]["maddeler"] if m["tur"] == "fiyat")
        self.assertIn("yurt dışı / kayıtsız ilanların medyanı", fiyat["metin"])
        s = teklif.degerlendir(ilanlar(), "iphone 15 128gb", kriterler={"kayitsiz": "kabul_etmem"})
        self.assertFalse(any(k["grup"] == "kayitsiz" for k in s["liste"]))

    def test_sayisal_kriterler(self):
        s = teklif.degerlendir(ilanlar(), "iphone 15 128gb", kriterler={"pil_min": 85, "butce": 33000})
        basliklar = [k["baslik"] for k in s["liste"]]
        self.assertNotIn("iPhone 15 128GB pil 79", basliklar)
        self.assertTrue(all(k["fiyat"] <= 33000 for k in s["liste"]))
        self.assertIn("Bütçe (en çok TL): 33.000", s["kriterler"])

    def test_saklama_ve_uygulama_api(self):
        uygulama.baslat(tempfile.mkdtemp())
        t = json.loads(uygulama.kriter_tanimlari("iphone 15 128gb"))
        self.assertEqual(t["kategori"], "telefon")
        ids = {d["id"] for d in t["tanimlar"]}
        self.assertIn("kayitsiz", ids)
        self.assertNotIn("shutter_max", ids)
        p = json.loads(uygulama.kriter_kaydet("iphone 15 128gb", json.dumps(
            {"kayitsiz": "kabul_ederim", "butce": "60.000", "uydurma": 1, "cizik": "varsayilan"})))
        self.assertIn("sonuc", p)
        self.assertEqual(kriter.oku(os.path.dirname(uygulama._AYAR["db"]), "telefon"),
                         {"kayitsiz": "kabul_ederim", "butce": 60000.0})
        self.assertIn("price_max=60000", uygulama._tarayici_adresleri("iphone 15 128gb")["sahibinden"])
        # başka türün seçimleri ayrı
        self.assertEqual(json.loads(uygulama.kriter_tanimlari("A7C"))["secimler"], {})
        self.assertIn("shutter_max", {d["id"] for d in json.loads(uygulama.kriter_tanimlari("A7C"))["tanimlar"]})


if __name__ == "__main__":
    unittest.main()
