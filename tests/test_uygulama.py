import json
import os
import tempfile
import unittest
from unittest import mock

from ikinciel import uygulama
from ikinciel.depo import Depo

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def oku(*yol):
    with open(os.path.join(FIX, *yol), encoding="utf-8") as f:
        return f.read()


class UygulamaTest(unittest.TestCase):
    def setUp(self):
        self.db = uygulama.baslat(tempfile.mkdtemp())

    def _tum(self):
        d = Depo(self.db)
        try:
            return d.ilanlar()
        finally:
            d.kapat()

    def test_paylasim_coz(self):
        c = uygulama.paylasim_coz("iPhone 13 temiz https://www.sahibinden.com/ilan/x-111/detay")
        self.assertEqual(c["kaynak"], "sahibinden")
        self.assertFalse(c["fiyat_var"])

    def test_sahibinden_baglantisi_tek_basina_cekilmez(self):
        with mock.patch("ikinciel.uygulama.Cekici") as cek:
            h = uygulama.incele_girdi("https://www.sahibinden.com/ilan/x-111/detay")
        cek.assert_not_called()
        self.assertIn("tek başına okunamıyor", h)

    def test_yapistirilan_metin_incelenir(self):
        uygulama.ekle_girdi(oku("yapistirma.txt"), "sahibinden")
        h = uygulama.incele_girdi("Galaxy S25+ 256GB\n18.500 TL\nKapora gönderin\nhttps://www.letgo.com/item/x-iid-5")
        self.assertIn("Şüphe", h)
        self.assertIn("<b>", h)
        self.assertTrue(any(i["kaynak"] == "letgo" for i in self._tum()))

    def test_tarayicidan_toplu_ekle_ve_satici_verisi_yok(self):
        sayfa = json.dumps(oku("tarayici", "letgo_arama.html"))  # WebView JSON dizgesi verir
        h = uygulama.sayfa_toplu_ekle(sayfa, "https://www.letgo.com/items/q-iphone-13")
        self.assertIn("3 ilan okundu", h)
        h = uygulama.sayfa_toplu_ekle(oku("tarayici", "sahibinden_arama.html"), "https://www.sahibinden.com/iphone-13")
        self.assertIn("2 ilan okundu", h)
        dokum = json.dumps(self._tum(), ensure_ascii=False)
        for gizli in ("Ayşe", "Mehmet", "Ahmet", "0532", "0555", "/magaza/"):
            self.assertNotIn(gizli, dokum)

    def test_tarayicidan_tek_ilan(self):
        h = uygulama.sayfa_incele(oku("tarayici", "sahibinden_ilan.html"), "https://www.sahibinden.com/ilan/x-111/detay")
        self.assertIn("26.750", h)
        dokum = json.dumps(self._tum(), ensure_ascii=False)
        self.assertNotIn("Mehmet", dokum)
        self.assertNotIn("0555", dokum)
        self.assertNotIn("/kullanici/", dokum)

    def test_getmobil_telefon_disi(self):
        self.assertIn("yalnızca telefonlarda", uygulama.getmobil_ara("nike ayakkabı"))

    def test_rapor(self):
        uygulama.ekle_girdi(oku("yapistirma.txt"), "sahibinden")
        self.assertIn("Medyan", uygulama.rapor("galaxy s25+ 256gb"))


if __name__ == "__main__":
    unittest.main()
