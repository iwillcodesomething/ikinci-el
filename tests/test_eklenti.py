import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from ikinciel import eklenti
from ikinciel.cek import Cekici, EngelHatasi
from ikinciel.cli import main
from ikinciel.kaynaklar import KAYNAKLAR, kaynak_bul

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
DIZIN = os.path.join(FIX, "eklentiler")


def calistir(*arg):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        kod = main(list(arg))
    return kod, out.getvalue(), err.getvalue()


class EklentiTesti(unittest.TestCase):
    def tearDown(self):
        eklenti.sifirla()

    def test_varsayilan_yuklenmez(self):
        self.assertNotIn("ornekpazar", KAYNAKLAR)

    def test_dizinden_yukleme_ve_kanca(self):
        self.assertEqual(eklenti.yukle_dizin(DIZIN), [])
        self.assertEqual(kaynak_bul("https://ornekpazar.test/ara?q=x").ad, "ornekpazar")
        with open(os.path.join(FIX, "ornekpazar.html"), encoding="utf-8") as f:
            hamlar = eklenti.ayristir("ornekpazar", f.read())
        self.assertEqual([h["konum"] for h in hamlar], ["İzmir", None])
        self.assertNotIn("Gizli Kişi", repr(hamlar))

    def test_kanca_yoksa_genel_ayristirici(self):
        with open(os.path.join(FIX, "jsonld_liste.html"), encoding="utf-8") as f:
            self.assertEqual(len(eklenti.ayristir("letgo", f.read())), 3)

    def test_yerlesik_alan_adi_ele_gecirilemez(self):
        with self.assertRaises(eklenti.EklentiHatasi) as c:
            eklenti.yukle_dosya(os.path.join(DIZIN, "_kotu_sahibinden.py"))
        self.assertIn("sahibinden", str(c.exception))
        with self.assertRaises(EngelHatasi):  # çekici hâlâ engeller
            Cekici(onbellek_dizini=tempfile.mkdtemp(), http_get=lambda u: (200, u, b"")).getir(
                "https://www.sahibinden.com/ara?q=x")

    def test_bozuk_eklenti_skilli_durdurmaz(self):
        d = tempfile.mkdtemp()
        for ad, icerik in (("bozuk.py", "raise RuntimeError('x')\n"), ("eksik.py", "X = 1\n"),
                           ("sablonsuz.py", "from ikinciel.kaynaklar import Kaynak, OTOMATIK\n"
                                            "KAYNAK = Kaynak('s', ('s.test',), OTOMATIK, 'https://s.test/ara', '')\n")):
            with open(os.path.join(d, ad), "w") as f:
                f.write(icerik)
        hatalar = eklenti.yukle_dizin(d)
        self.assertEqual(len(hatalar), 3)
        self.assertEqual(eklenti.YUKLU, {})

    def test_cli_kaynaklar_ve_saglik(self):
        kod, out, err = calistir("--eklenti-dizini", DIZIN, "kaynaklar")
        self.assertIn("ornekpazar", out)
        self.assertIn("[eklenti: ornekpazar.py]", out)
        kod, out, _ = calistir("--eklenti-dizini", DIZIN, "kaynak-test",
                               os.path.join(FIX, "ornekpazar.html"), "--kaynak", "ornekpazar")
        self.assertEqual(kod, 0)
        self.assertIn("sağlıklı. 2/2", out)
        self.assertIn("eklenti ayrıştırıcısı", out)
        kod, out, _ = calistir("kaynak-test", os.path.join(FIX, "cloudflare.html"), "--kaynak", "dolap")
        self.assertEqual(kod, 1)
        self.assertIn("okunamadı", out)

    def test_cli_ekle_eklentiyle(self):
        db = os.path.join(tempfile.mkdtemp(), "t.db")
        kod, out, _ = calistir("--db", db, "--eklenti-dizini", DIZIN, "ekle",
                               os.path.join(FIX, "ornekpazar.html"), "--kaynak", "ornekpazar")
        self.assertIn("2 yeni", out)


if __name__ == "__main__":
    unittest.main()
