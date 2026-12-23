"""Yol haritası V24 (2.6.0, K-84): cihazdaki fiyat hafızası ve "Bu fiyat iyi mi?"."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

from ikinciel import hafiza, uygulama
from ikinciel.depo import Depo

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class KararTest(unittest.TestCase):
    def test_esikler(self):
        self.assertEqual([hafiza.karar(x)["seviye"] for x in (-15, -10, -5, 0, 2.9, 5, 12)],
                         ["cok_iyi", "cok_iyi", "iyi", "piyasa", "piyasa", "biraz_pahali", "pahali"])

    def test_kume(self):
        self.assertEqual(hafiza.kume_anahtari("sony a7c"), hafiza.kume_anahtari("a7c sony"))

    def test_hafizadan_ve_eski(self):
        bugun = date(2026, 12, 23)
        oz = [{"gun": "2026-11-01", "medyan": 40000, "adet": 3}, {"gun": "2026-11-20", "medyan": 42000, "adet": 20}]
        r = hafiza.degerlendir(44000, {"liste": []}, {}, oz, None, bugun)
        self.assertEqual((r["kaynak"], r["medyan"], r["adet"], r["yas_gun"]), ("hafiza", 42000, 20, 33))
        self.assertTrue(r["eski"])
        self.assertEqual(r["seviye"], "biraz_pahali")
        self.assertIn("33 gün önce", r["metin"])
        self.assertEqual(hafiza.degerlendir(1, {"liste": []}, {}, oz[:1], None, bugun)["durum"], "veri_yok")

    def test_sifira_yakin(self):
        oz = [{"gun": "2026-12-22", "medyan": 42000, "adet": 20}]
        r = hafiza.degerlendir(49000, {"liste": []}, {}, oz, {"fiyat": 50000, "gun": "2026-12-22"}, date(2026, 12, 23))
        self.assertIn("sıfır almak daha mantıklı", r["metin"])
        r = hafiza.degerlendir(30000, {"liste": []}, {}, oz, {"fiyat": 50000, "gun": "2026-12-22"}, date(2026, 12, 23))
        self.assertNotIn("sıfır almak", r["metin"])


class UygulamaTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            for i in self.ilanlar:
                db.kaydet(dict(i))
        finally:
            db.kapat()
        uygulama.baslat(self.d)

    def dosyalar(self):
        return sorted(os.listdir(self.d))

    def test_sonuc_ile_ayni_medyan_ve_yazmaz(self):
        once = self.dosyalar()
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        oz_once = db.db.execute("SELECT COUNT(*) FROM fiyat_ozeti").fetchone()[0]
        db.kapat()
        r = json.loads(uygulama.fiyat_sor("A7C", "40.000"))
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        self.assertEqual(db.db.execute("SELECT COUNT(*) FROM fiyat_ozeti").fetchone()[0], oz_once)
        db.kapat()
        self.assertEqual(self.dosyalar(), once)
        s = json.loads(uygulama.sonuc("A7C"))["sonuc"]
        self.assertEqual(r["medyan"], s["oneri"]["kiyas"])
        self.assertEqual(r["kaynak"], "ilanlar")
        self.assertEqual(r["fiyat"], 40000)
        self.assertLess(r["fark_yuzde"], 0)
        self.assertTrue(0 < r["daha_ucuz"] < r["adet"])
        pahali = json.loads(uygulama.fiyat_sor("A7C", "60000"))
        self.assertEqual(pahali["seviye"], "pahali")
        self.assertEqual(pahali["daha_ucuz"], pahali["adet"])

    def test_hatalar(self):
        self.assertIn("hata", json.loads(uygulama.fiyat_sor("A7C", "")))
        self.assertIn("hata", json.loads(uygulama.fiyat_sor("", "40000")))
        self.assertIn("hata", json.loads(uygulama.fiyat_sor("Sony", "40000")))
        self.assertEqual(json.loads(uygulama.fiyat_sor("pixel 9", "20000"))["durum"], "veri_yok")

    def test_hafiza_listesi_ve_silme(self):
        self.assertEqual(json.loads(uygulama.fiyat_hafizasi())["adet"], 0)
        uygulama.sonuc("A7C")
        uygulama.sonuc("a7 iii")
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:  # aynı ürün başka kelime sırasıyla, daha eski bir gün
            eski = (date.today() - timedelta(days=20)).isoformat()
            db.ozet_yaz("iii a7", eski, 50000, 45000, 10, 46000)
            db.ozet_yaz("sifir:a7c", date.today().isoformat(), 52000, 53000, 1, 38500)
        finally:
            db.kapat()
        r = json.loads(uygulama.fiyat_hafizasi())
        anahtarlar = [u["anahtar"] for u in r["urunler"]]
        self.assertEqual(sorted(anahtarlar), ["a7 iii", "a7c"])  # "iii a7" daha eski olduğu için birleşti
        a7c = next(u for u in r["urunler"] if u["anahtar"] == "a7c")
        self.assertEqual(a7c["sifir"]["fiyat"], 52000)
        self.assertEqual(a7c["yas_gun"], 0)
        self.assertIn("silindi", json.loads(uygulama.fiyat_hafizasini_sil("A7C"))["mesaj"])
        self.assertEqual([u["anahtar"] for u in json.loads(uygulama.fiyat_hafizasi())["urunler"]], ["a7 iii"])
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            self.assertEqual(db.ozetler("sifir:a7c"), [])
            self.assertGreater(len(db.ilanlar()), 0)  # ilanlar kalır
        finally:
            db.kapat()

    def test_ilan_azsa_hafiza(self):
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            db.ozet_yaz("zv-e10", (date.today() - timedelta(days=3)).isoformat(), 20000, 17000, 12, 18000)
        finally:
            db.kapat()
        r = json.loads(uygulama.fiyat_sor("ZV-E10", "18000"))
        self.assertEqual((r["kaynak"], r["medyan"], r["seviye"]), ("hafiza", 20000, "cok_iyi"))
        self.assertNotIn("eski", r)

    def test_cli(self):
        db = os.path.join(self.d, "ilanlar.db")
        c = subprocess.run([sys.executable, "-m", "ikinciel", "--db", db, "fiyat-sor", "A7C", "40000"],
                           cwd=KOK, capture_output=True, text=True)
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("medyandan", c.stdout)
        c = subprocess.run([sys.executable, "-m", "ikinciel", "--db", db, "hafiza"], cwd=KOK, capture_output=True,
                           text=True)
        self.assertEqual(c.returncode, 0, c.stderr)


class ArayuzTest(unittest.TestCase):
    def test_izin_listesi_ve_sayfa(self):
        k = os.path.join(KOK, "android", "app", "src", "main")
        with open(os.path.join(k, "java", "io", "github", "iwillcodesomething", "ikinciel", "AnaActivity.kt"),
                  encoding="utf-8") as f:
            a = f.read()
        self.assertIn('"fiyat_hafizasi", "fiyat_sor"', a)
        with open(os.path.join(k, "assets", "arayuz", "index.html"), encoding="utf-8") as f:
            h = f.read()
        self.assertIn('id="hafizaBtn"', h)
        self.assertIn('cagir("fiyat_sor"', h)


if __name__ == "__main__":
    unittest.main()
