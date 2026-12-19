import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from ikinciel.cli import main
from ikinciel.depo import Depo

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def calistir(*arg):
    buf = io.StringIO()
    with redirect_stdout(buf):
        kod = main(list(arg))
    return kod, buf.getvalue()


class UctanUcaTesti(unittest.TestCase):
    def setUp(self):
        self.db = os.path.join(tempfile.mkdtemp(), "t.db")

    def test_ekle_ve_rapor(self):
        kod, cikti = calistir("--db", self.db, "ekle", os.path.join(FIX, "yapistirma.txt"), "--kaynak", "sahibinden")
        self.assertEqual(kod, 0)
        self.assertIn("6 yeni", cikti)
        calistir("--db", self.db, "ekle", os.path.join(FIX, "jsonld_liste.html"), "--url", "https://www.letgo.com/arama")
        kod, cikti = calistir("--db", self.db, "rapor", "galaxy s25+ 256gb", "--json")
        a = json.loads(cikti)
        self.assertEqual(a["ilan_sayisi"], 8)  # 6 yapıştırma + 2 letgo (512GB hariç)
        self.assertEqual(a["istatistik"]["medyan"], 40200)
        self.assertEqual([i["fiyat"] for i in a["supheli_dusuk"]], [19000])
        self.assertEqual(a["aykiri_yuksek"], [])  # 45.000 TL sıfır: durum farkı aykırı sayılmaz
        kod, md = calistir("--db", self.db, "rapor", "galaxy s25+ 256gb")
        self.assertIn("Medyan: **40.200 TL**", md)
        self.assertIn("Şüphe işaretleri", md)
        self.assertIn("kapora", md)
        self.assertNotIn("0555 123 45 67", md)

    def test_fiyat_gecmisi(self):
        d = Depo(self.db)
        ilan = {"id": "x1", "kaynak": "letgo", "url": "u", "baslik": "b", "fiyat": 100.0, "para_birimi": "TRY"}
        self.assertEqual(d.kaydet(ilan, "2026-01-01"), "yeni")
        self.assertEqual(d.kaydet(dict(ilan), "2026-01-02"), "ayni")
        self.assertEqual(d.kaydet(dict(ilan, fiyat=90.0), "2026-01-03"), "fiyat_degisti")
        self.assertEqual([g["fiyat"] for g in d.gecmis("x1")], [100.0, 90.0])
        d.kapat()

    def test_ara_kullanici_kaynagi_istek_atmaz(self):
        with mock.patch("ikinciel.cek._urllib_get", side_effect=AssertionError("ağ kullanılmamalı")):
            kod, cikti = calistir("--db", self.db, "ara", "s25", "--kaynak", "sahibinden,arabam")
        self.assertEqual(kod, 0)
        self.assertIn("otomatik toplanmaz", cikti)

    def test_ara_engelde_durur(self):
        with open(os.path.join(FIX, "cloudflare.html"), "rb") as f:
            cf = f.read()

        def ag(url):
            if url.endswith("robots.txt"):
                return 404, url, b""
            return 200, url, cf

        with mock.patch("ikinciel.cek._urllib_get", side_effect=ag):
            kod, cikti = calistir("--db", self.db, "ara", "--url", "https://dolap.com/ara?q=s25",
                                  "--onbellek", tempfile.mkdtemp())
        self.assertEqual(kod, 3)
        self.assertIn("ENGEL", cikti)


if __name__ == "__main__":
    unittest.main()
