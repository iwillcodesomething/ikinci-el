import os
import tempfile
import unittest

from ikinciel.cek import USER_AGENT, AgHatasi, Cekici, EngelHatasi

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


class SahteAg:
    def __init__(self, yanitlar):
        self.yanitlar = yanitlar
        self.istekler = []

    def __call__(self, url):
        self.istekler.append(url)
        y = self.yanitlar.get(url, (404, url, b""))
        return y


class SahteSaat:
    def __init__(self):
        self.t = 0.0
        self.uyunan = []

    def saat(self):
        return self.t

    def uyu(self, s):
        self.uyunan.append(s)
        self.t += s


def cekici(ag, saat=None):
    saat = saat or SahteSaat()
    return Cekici(onbellek_dizini=tempfile.mkdtemp(), http_get=ag, saat=saat.saat, uyu=saat.uyu), saat


SAYFA = b"<html><body>ilan listesi</body></html>"


class CekiciTesti(unittest.TestCase):
    def test_kullanici_girdisi_kaynaklari_cekilmez(self):
        ag = SahteAg({})
        c, _ = cekici(ag)
        for url in ("https://www.sahibinden.com/arama?q=x", "https://www.arabam.com/ikinci-el",
                    "https://www.facebook.com/marketplace"):
            with self.assertRaises(EngelHatasi):
                c.getir(url)
        self.assertEqual(ag.istekler, [])

    def test_robots_yasaklarsa_cekilmez(self):
        ag = SahteAg({"https://www.letgo.com/robots.txt": (200, "", b"User-agent: *\nDisallow: /arama\n")})
        c, _ = cekici(ag)
        with self.assertRaises(EngelHatasi):
            c.getir("https://www.letgo.com/arama?query_text=s25")
        self.assertEqual(ag.istekler, ["https://www.letgo.com/robots.txt"])

    def test_robots_hatasi_temkinli(self):
        ag = SahteAg({"https://dolap.com/robots.txt": (503, "", b"")})
        c, _ = cekici(ag)
        with self.assertRaises(EngelHatasi):
            c.getir("https://dolap.com/ara?q=x")

    def test_captcha_ve_durum_kodlari(self):
        with open(os.path.join(FIX, "cloudflare.html"), "rb") as f:
            cf = f.read()
        for yanit in [(200, "https://dolap.com/ara", cf), (403, "https://dolap.com/ara", b""),
                      (429, "https://dolap.com/ara", b""), (200, "https://dolap.com/giris?r=1", SAYFA)]:
            ag = SahteAg({"https://dolap.com/robots.txt": (404, "", b""), "https://dolap.com/ara": yanit})
            c, _ = cekici(ag)
            with self.assertRaises(EngelHatasi):
                c.getir("https://dolap.com/ara")
            self.assertEqual(ag.istekler.count("https://dolap.com/ara"), 1, "yeniden deneme yapılmamalı")

    def test_hiz_siniri_ve_onbellek(self):
        ag = SahteAg({"https://dolap.com/robots.txt": (404, "", b""),
                      "https://dolap.com/a": (200, "https://dolap.com/a", SAYFA),
                      "https://dolap.com/b": (200, "https://dolap.com/b", SAYFA)})
        c, saat = cekici(ag)
        c.getir("https://dolap.com/a")
        c.getir("https://dolap.com/b")
        c.getir("https://dolap.com/a")  # önbellekten
        self.assertEqual(ag.istekler.count("https://dolap.com/a"), 1)
        self.assertTrue(all(s <= 5.0 for s in saat.uyunan))
        self.assertAlmostEqual(sum(saat.uyunan), 10.0)  # robots → a → b, her biri 5 sn arayla

    def test_dogrulama_sayfasi_engeldir(self):
        sayfa = b"<html><head><title>Challenge Validation</title></head><body></body></html>"
        ag = SahteAg({"https://www.letgo.com/robots.txt": (404, "", b""),
                      "https://www.letgo.com/items/q-x": (200, "https://www.letgo.com/items/q-x", sayfa)})
        c, _ = cekici(ag)
        with self.assertRaises(EngelHatasi):
            c.getir("https://www.letgo.com/items/q-x")

    def test_crawl_delay_uyulur(self):
        ag = SahteAg({"https://dolap.com/robots.txt": (200, "", b"User-agent: *\nCrawl-delay: 12\n"),
                      "https://dolap.com/a": (200, "https://dolap.com/a", SAYFA),
                      "https://dolap.com/b": (200, "https://dolap.com/b", SAYFA)})
        c, saat = cekici(ag)
        c.getir("https://dolap.com/a")
        c.getir("https://dolap.com/b")
        self.assertAlmostEqual(sum(saat.uyunan), 24.0)

    def test_ag_hatasi_anlasilir(self):
        def kopuk(url):
            raise OSError("ağ yok")
        c, _ = cekici(kopuk)
        with self.assertRaises(AgHatasi) as b:
            c.getir("https://getmobil.com/satin-al/cep-telefonu/apple/iphone-13/")
        self.assertIn("bağlanılamadı", str(b.exception))

    def test_aralik_gevsetilemez(self):
        c = Cekici(onbellek_dizini=tempfile.mkdtemp(), aralik=0.1, http_get=SahteAg({}))
        self.assertGreaterEqual(c.aralik, 5.0)

    def test_durust_user_agent(self):
        self.assertTrue(USER_AGENT.startswith("ikinci-el-skill/"))
        self.assertNotIn("Mozilla", USER_AGENT)


if __name__ == "__main__":
    unittest.main()
