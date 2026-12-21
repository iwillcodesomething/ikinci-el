"""Yol haritası V8 (1.16.0, K-68): ana ekran widget'ının okuduğu özet dosyası."""

import json
import os
import tempfile
import unittest

from ikinciel import uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class WidgetTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        uygulama.baslat(self.d)
        with open(YOL, encoding="utf-8") as f:
            ilanlar = json.load(f)["ilanlar"]
        depo = uygulama._depo()
        try:
            for i in ilanlar:
                depo.kaydet(dict(i))
        finally:
            depo.kapat()

    def test_bos(self):
        self.assertTrue(json.loads(uygulama.widget_verisi())["bos"])

    def test_son_bakilan_ve_izlenen(self):
        uygulama.sonuc("A7C")
        uygulama.sonuc("Sony A6400")
        w = json.loads(uygulama.widget_verisi())
        self.assertEqual((w["sorgu"], w["fiyat"]), ("Sony A6400", 28000.0))  # son bakılan
        uygulama.izleme_ayarla("A7C", "24")
        uygulama.sonuc("A7C")
        uygulama.sonuc("a7 iii")
        w = json.loads(uygulama.widget_verisi())
        self.assertEqual(w["sorgu"], "A7C")  # izlenen arama önce
        self.assertTrue(w["izleniyor"])
        self.assertEqual(len(w["teklif"]), 2)
        with open(os.path.join(self.d, "widget.json"), encoding="utf-8") as f:
            ham = json.load(f)
        self.assertEqual(ham["son"], "a7 iii")
        self.assertNotIn("dji", ham["aramalar"])

    def test_marka_aramasi_yazilmaz(self):
        uygulama.sonuc("sony")
        self.assertTrue(json.loads(uygulama.widget_verisi())["bos"])


if __name__ == "__main__":
    unittest.main()
