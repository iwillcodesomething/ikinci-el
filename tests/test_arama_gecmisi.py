"""Arama geçmişini temizleme (K-60): tek arama ya da tümü silinir; kayıtlı ilanlar ve tarama sayıları kalır."""

import json
import tempfile
import unittest

from ikinciel import uygulama


class AramaGecmisiTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())
        for q in ("a7c", "Sony A6400", "a7 iii"):
            uygulama._aramayi_kaydet(q)
        depo = uygulama._depo()
        try:
            depo.kaydet({"id": "x1", "kaynak": "sahibinden", "url": "https://www.sahibinden.com/ilan/x-1/detay",
                         "baslik": "Sony A7C Body", "fiyat": 40000.0, "para_birimi": "TRY", "aciklama": "", "durum": "iyi"})
        finally:
            depo.kapat()

    def test_tek_arama_silinir(self):
        kalan = json.loads(uygulama.aramayi_sil("sony a6400"))
        self.assertEqual(kalan, ["a7 iii", "a7c"])
        self.assertEqual(json.loads(uygulama.son_aramalar()), ["a7 iii", "a7c"])

    def test_tumu_temizlenir_ilanlar_kalir(self):
        uygulama.arama_gecmisini_temizle()
        self.assertEqual(json.loads(uygulama.son_aramalar()), [])
        depo = uygulama._depo()
        try:
            self.assertEqual(len(depo.ilanlar()), 1)
        finally:
            depo.kapat()
        uygulama._aramayi_kaydet("a7c")
        self.assertEqual(json.loads(uygulama.son_aramalar()), ["a7c"])


if __name__ == "__main__":
    unittest.main()
