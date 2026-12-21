"""Yol haritası V10 (1.18.0, K-70): performans ve bakım."""

import json
import os
import random
import tempfile
import time
import unittest

from ikinciel import teklif, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


def buyuk_depo(adet=10000):
    with open(YOL, encoding="utf-8") as f:
        il = json.load(f)["ilanlar"]
    random.seed(1)
    out, n = [], 0
    diger = ["iPhone 15 128GB", "Galaxy S24 256GB", "MacBook Air M2 8GB 256GB", "PS5 Slim", "Dyson V15", "Canon R6"]
    while len(out) < adet:
        for i in il:
            n += 1
            d = dict(i, id=f"{i['id']}-{n}", url=i["url"].replace("/detay", f"{n}/detay"),
                     fiyat=round(i["fiyat"] * random.uniform(0.9, 1.1)))
            if n % 3 == 0:
                d["baslik"] = random.choice(diger) + " temiz"
            out.append(d)
    return out[:adet]


class PerformansTest(unittest.TestCase):
    def test_on_bin_ilanda_puanlama(self):
        il = buyuk_depo()
        t = time.time()
        s1 = teklif.degerlendir(il, "A7C")
        ilk = time.time() - t
        t = time.time()
        s2 = teklif.degerlendir(il, "A7C")
        ikinci = time.time() - t
        # Geliştirme makinesinde ilk ≈ 0,9 sn, ikinci ≈ 0,5 sn; CI için geniş sınır (O(n²) geri dönüşünü yakalar)
        self.assertLess(ilk, 12)
        self.assertLess(ikinci, ilk)
        self.assertEqual([k["id"] for k in s1["liste"][:20]], [k["id"] for k in s2["liste"][:20]])
        self.assertEqual(s1["oneri"]["puan"], s2["oneri"]["puan"])

    def test_onbellek_maddeleri_kopyalar(self):
        il = buyuk_depo(600)
        s1 = teklif.degerlendir(il, "A7C")
        s2 = teklif.degerlendir(il, "A7C")
        # deklanşör maddesine TL eklenir; önbellekteki madde değişmemeli (iki kez eklenmemeli)
        for k in s2["liste"]:
            for m in k["maddeler"]:
                self.assertLessEqual(m["metin"].count("≈"), 1, m["metin"])
        self.assertEqual(s1["oneri"]["maddeler"], s2["oneri"]["maddeler"])

    def test_persentil_ikili_arama(self):
        degerler = [10, 20, 20, 30, 40]
        for d in (5, 10, 20, 25, 40, 50):
            eski = round(100 * sum(1 for x in degerler if x < d) / len(degerler))
            self.assertEqual(teklif._persentil(d, degerler), eski)


class BakimTest(unittest.TestCase):
    def test_eski_onbellek_ve_ziyaret_silinir(self):
        d = tempfile.mkdtemp()
        uygulama.baslat(d)
        ob = os.path.join(d, "onbellek")
        os.makedirs(ob, exist_ok=True)
        eski, yeni = os.path.join(ob, "eski.json"), os.path.join(ob, "yeni.json")
        for y in (eski, yeni):
            open(y, "w").write("{}")
        os.utime(eski, (time.time() - 5 * 86400,) * 2)
        depo = Depo(os.path.join(d, "ilanlar.db"))
        depo.ziyaret_et("https://x/eski", zaman="2026-10-01T10:00:00+00:00")
        depo.ziyaret_et("https://x/yeni")
        depo.kapat()
        r = uygulama.bakim(zorla=True)
        self.assertEqual((r["onbellek"], r["ziyaret"]), (1, 1))
        self.assertTrue(os.path.exists(yeni))
        self.assertTrue(uygulama.bakim()["atlandi"])  # günde bir kez


if __name__ == "__main__":
    unittest.main()
