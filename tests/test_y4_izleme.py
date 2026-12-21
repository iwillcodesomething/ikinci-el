"""Yol haritası V4 (1.12.0, K-64): kayıtlı arama izleme ve değişiklik özeti."""

import json
import os
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from ikinciel import uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class IzlemeTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = [i for i in json.load(f)["ilanlar"] if "a7c" in (i["baslik"] or "").lower()]
        self.kaydet(self.ilanlar[:-5])

    def kaydet(self, ilanlar):
        depo = uygulama._depo()
        try:
            for i in ilanlar:
                depo.kaydet(dict(i))
        finally:
            depo.kapat()

    def test_ayarla_ve_kapat(self):
        r = json.loads(uygulama.izleme_ayarla("A7C", "12"))["izlemeler"]
        self.assertEqual((r[0]["sorgu"], r[0]["saat"]), ("A7C", 12))
        q = parse_qs(urlparse(r[0]["adres"]).query)
        self.assertEqual(q["sorting"], ["date_desc"])
        self.assertEqual(q["query_text"], ["A7C"])
        self.assertIn("hata", json.loads(uygulama.izleme_ayarla("A7C", "5")))
        self.assertEqual(json.loads(uygulama.izleme_ayarla("a7c", "0"))["izlemeler"], [])

    def test_fark_yeni_ucuzlayan_ve_oneri(self):
        uygulama.izleme_ayarla("A7C", "6")
        ilk = json.loads(uygulama.izleme_tamamlandi("A7C"))
        self.assertTrue(ilk["ilk"])
        # Değişiklik yok
        self.assertEqual(json.loads(uygulama.izleme_tamamlandi("A7C"))["metin"], "Son kontrolden beri değişiklik yok.")
        # 5 yeni ilan ve bir ilanın fiyatı düştü; çok ucuz, iyi bir ilan öneriyi değiştirir
        self.kaydet(self.ilanlar[-5:])
        hedef = next(i for i in self.ilanlar[:-5] if "13900" in i["baslik"])
        self.kaydet([dict(hedef, fiyat=33000.0)])
        f = json.loads(uygulama.izleme_tamamlandi("A7C"))
        self.assertGreaterEqual(f["yeni_sayisi"], 1)
        self.assertEqual(f["ucuzlayan_sayisi"], 1)
        self.assertEqual(f["ucuzlayan"][0]["onceki_fiyat"], 38500.0)
        self.assertIn("fiyatı düştü", f["metin"])
        p = json.loads(uygulama.sonuc("A7C"))
        self.assertEqual(p["izleme"]["saat"], 6)
        self.assertEqual(p["izleme"]["son_ozet"]["metin"], f["metin"])

    def test_izlenmeyen_arama(self):
        self.assertIn("hata", json.loads(uygulama.izleme_tamamlandi("iphone 15")))
        self.assertIsNone(json.loads(uygulama.sonuc("A7C"))["izleme"])


if __name__ == "__main__":
    unittest.main()
