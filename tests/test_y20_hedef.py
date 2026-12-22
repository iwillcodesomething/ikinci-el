"""Yol haritası V20 (2.2.0, K-80): hedef fiyat alarmı."""

import json
import os
import tempfile
import unittest

from ikinciel import hedef, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


def kart(i, fiyat, puan, **k):
    return dict({"id": f"k{i}", "baslik": f"Sony A7C {i}", "fiyat": fiyat, "puan": puan, "grup": "tek"}, **k)


class HedefTest(unittest.TestCase):
    def test_sart(self):
        s = {"oneri": kart(1, 38000, 80), "liste": [
            kart(1, 38000, 80), kart(2, 36000, 50), kart(3, 35000, 70, supheli="yüksek"),
            kart(4, 34000, 75, guven={"seviye": "dikkat"}), kart(5, 37000, 70, grup="kit"),
            kart(6, 39500, 90), kart(7, 37500, 60)]}
        e = [x["id"] for x in hedef.esleyenler(s, {"fiyat": 38500, "puan": 55})]
        self.assertEqual(e, ["k7", "k1"])  # düşük puan, şüpheli, dikkat, başka grup, hedef üstü elenir
        self.assertEqual(hedef.esleyenler(s, None), [])

    def test_bir_kez_bildirilir(self):
        s = {"liste": [kart(1, 38000, 80)]}
        h = {"fiyat": 39000}
        d = hedef.degerlendir(s, h)
        self.assertEqual(d["yeni"], ["k1"])
        hedef.isaretle(h, d["yeni"])
        self.assertEqual(hedef.degerlendir(s, h)["yeni"], [])
        self.assertIn("39.000 TL altında 1 ilan", d["metin"])


class HedefUygulamaTest(unittest.TestCase):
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

    def test_sonuc_ve_izleme(self):
        o = json.loads(uygulama.sonuc("A7C"))["sonuc"]["oneri"]
        self.assertEqual(json.loads(uygulama.hedef_ayarla("A7C", str(int(o["fiyat"]) + 1000)))["hedef"]["fiyat"],
                         int(o["fiyat"]) + 1000)
        p = json.loads(uygulama.sonuc("A7C"))
        self.assertIn(o["id"], [x["id"] for x in p["hedef"]["eslesen"]])
        self.assertIn(o["id"], p["hedef"]["yeni"])
        self.assertEqual(json.loads(uygulama.sonuc("A7C"))["hedef"]["yeni"], [])  # ikinci kez "yeni" değil
        # izleme: ucuz yeni ilan gelince bildirim sayısı ve metin
        uygulama.izleme_ayarla("A7C", "12")
        r = json.loads(uygulama.izleme_tamamlandi("A7C"))
        self.assertEqual((r["hedef_yeni"], r["yeni_sayisi"]), (0, 0))
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            ornek = next(i for i in self.ilanlar if i.get("url") and "a7c" in (i.get("baslik") or "").lower()
                         and i.get("id") == o["id"])
            db.kaydet(dict(ornek, id="sahibinden:888000111", url=ornek["url"].replace(ornek["url"][-12:], "888000111/x"),
                           fiyat=o["fiyat"] - 2000))
        finally:
            db.kapat()
        r = json.loads(uygulama.izleme_tamamlandi("A7C"))
        self.assertEqual(r["hedef_yeni"], 1)
        self.assertEqual(r["yeni_sayisi"], 1)
        self.assertTrue(r["metin"].startswith("Hedef"))

    def test_kaldir_ve_hata(self):
        uygulama.hedef_ayarla("A7C", "40000", "70")
        self.assertIsNone(json.loads(uygulama.hedef_ayarla("A7C", "0"))["hedef"])
        self.assertIsNone(json.loads(uygulama.sonuc("A7C"))["hedef"])
        self.assertIn("hata", json.loads(uygulama.hedef_ayarla("", "40000")))
        self.assertIn("hata", json.loads(uygulama.hedef_ayarla("A7C", "40000", "çok")))


if __name__ == "__main__":
    unittest.main()
