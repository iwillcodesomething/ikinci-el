import unittest

from ikinciel.robots import Robots

UA = "ikinci-el-skill/1.0.0 (+https://github.com/iwillcodesomething/ikinci-el)"

LETGO = """User-agent: *
Allow: /
Disallow: /api/
Disallow: /items$
Disallow: /*?query_text=*
Disallow: /arama?*
Allow: /arama?let_pay=1$

User-agent: GPTBot
Disallow: /
"""


class RobotsTest(unittest.TestCase):
    def test_jokerler(self):
        r = Robots(LETGO)
        self.assertFalse(r.izin(UA, "https://www.letgo.com/arama?query_text=iphone"))
        self.assertFalse(r.izin(UA, "https://www.letgo.com/x?query_text=iphone"))
        self.assertTrue(r.izin(UA, "https://www.letgo.com/arama?let_pay=1"))
        self.assertFalse(r.izin(UA, "https://www.letgo.com/items"))
        self.assertTrue(r.izin(UA, "https://www.letgo.com/items/q-iphone-13"))
        self.assertFalse(r.izin(UA, "https://www.letgo.com/api/v1"))

    def test_kendi_grubu_secilir(self):
        r = Robots("User-agent: *\nDisallow: /\n\nUser-agent: ikinci-el-skill\nAllow: /ilan\nDisallow: /\n")
        self.assertTrue(r.izin(UA, "https://x.com/ilan/1"))
        self.assertFalse(r.izin(UA, "https://x.com/baska"))

    def test_bos_disallow_ve_gecikme(self):
        r = Robots("User-agent: *\nDisallow:\nCrawl-delay: 10\n")
        self.assertTrue(r.izin(UA, "https://x.com/her-sey"))
        self.assertEqual(r.gecikme(UA), 10.0)

    def test_uzun_kural_kazanir(self):
        r = Robots("User-agent: *\nDisallow: /urun\nAllow: /urun/telefon\n")
        self.assertTrue(r.izin(UA, "https://x.com/urun/telefon/1"))
        self.assertFalse(r.izin(UA, "https://x.com/urun/tablet"))


if __name__ == "__main__":
    unittest.main()


class AramaAdresiTest(unittest.TestCase):
    def test_sablonlar(self):
        from ikinciel.kaynaklar import KAYNAKLAR as K
        self.assertEqual(K["letgo"].arama_url("iPhone 13"), "https://www.letgo.com/items/q-iphone-13")
        self.assertEqual(K["getmobil"].arama_url("galaxy s25+"),
                         "https://getmobil.com/satin-al/cep-telefonu/samsung/galaxy-s25-plus/")
        self.assertIsNone(K["getmobil"].arama_url("nike ayakkabı"))  # telefon değil: kategori yok
        self.assertIsNone(K["sahibinden"].arama_url("iphone"))
