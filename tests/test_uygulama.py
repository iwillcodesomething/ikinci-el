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


class YeniArayuzTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())

    def test_tarayici_sayfa_oku_liste_ilan_dogrulama(self):
        r = json.loads(uygulama.sayfa_oku(json.dumps(oku("tarayici", "sahibinden_arama.html")),
                                          "https://www.sahibinden.com/arama?query_text=iphone+13"))
        self.assertEqual(r["tur"], "liste")
        # K-38: önce liste sayfaları; sonraki sayfa 50'lik, detay henüz açılmaz
        self.assertEqual(r["detaylar"], [])
        self.assertIn("pagingOffset=20", r["sonraki_sayfa"])
        self.assertIn("pagingSize=50", r["sonraki_sayfa"])
        son_sayfa = oku("tarayici", "sahibinden_arama.html").replace('href="/arama?query_text=iphone+13&pagingOffset=20"', 'href="#"')
        r = json.loads(uygulama.sayfa_oku(son_sayfa, "https://www.sahibinden.com/arama?query_text=iphone+13&pagingOffset=20"))
        self.assertIsNone(r["sonraki_sayfa"])
        self.assertEqual(len(r["detaylar"]), 2)  # liste bitti: en iyi adayların detayı
        r = json.loads(uygulama.sayfa_oku(oku("tarayici", "sahibinden_ilan.html"),
                                          "https://www.sahibinden.com/ilan/iphone-13-111/detay"))
        self.assertEqual(r["tur"], "ilan")
        r = json.loads(uygulama.sayfa_oku(son_sayfa, "https://www.sahibinden.com/arama?query_text=iphone+13&pagingOffset=40"))
        self.assertEqual(len(r["detaylar"]), 1)  # açıklaması okunan (24 saatte açılan) ilan bir daha açılmaz
        r = json.loads(uygulama.sayfa_oku(oku("cloudflare.html"), "https://www.letgo.com/items/q-x"))
        self.assertEqual(r["tur"], "dogrulama")

    def test_ara_sonuc_paketi(self):
        uygulama.ekle_girdi(oku("tab_s10plus.txt"), "sahibinden")
        with mock.patch("ikinciel.uygulama.Cekici") as cek:
            cek.return_value.getir.side_effect = uygulama.EngelHatasi("ağ yok")
            p = json.loads(uygulama.ara("galaxy tab s10+"))
        self.assertEqual(p["sonuc"]["oneri"]["fiyat"], 32500)
        self.assertIn("getmobil.com/satin-al/tablet/samsung/galaxy-tab-s10-plus", cek.return_value.getir.call_args_list[0][0][0])
        self.assertIn("sahibinden.com/arama?query_text=galaxy+tab+s10%2B", p["tarayici"]["sahibinden"])
        self.assertIn("letgo.com/items/q-galaxy-tab-s10-plus", p["tarayici"]["letgo"])
        self.assertEqual(json.loads(uygulama.son_aramalar())[0], "galaxy tab s10+")

    def test_paylasim_isle_siralamada_gosterir(self):
        uygulama.ekle_girdi(oku("tab_s10plus.txt"), "sahibinden")
        p = json.loads(uygulama.paylasim_isle("Galaxy Tab S10+ 256GB\n30.000 TL\nÇiziksiz, faturalı\nhttps://www.letgo.com/item/x-iid-7"))
        self.assertTrue(any(k["id"] == p["vurgula"] for k in p["sonuc"]["liste"]))
        p = json.loads(uygulama.paylasim_isle("https://www.sahibinden.com/ilan/x-1/detay"))
        self.assertIn("tarayicida_ac", p)
