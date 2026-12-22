"""Yol haritası V19 (2.1.0, K-79): yayından kalkmış ilanlar öneriye girmez."""

import json
import os
import tempfile
import unittest
from datetime import datetime

from ikinciel import kalkan, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")
SIMDI = datetime(2026, 12, 22, 20, 0)


def ilan(no, fiyat, son):
    return {"id": f"sahibinden:{no}", "url": f"https://www.sahibinden.com/ilan/sony-a7c-{no}/detay",
            "fiyat": fiyat, "son_gorulme": son}


def tarama(gorulen, toplam, adres="/sony-a7c?pagingSize=50&sorting=price_asc", **k):
    return dict({"baslangic": "2026-12-22T18:00:00", "son": "2026-12-22T18:20:00", "gorulen": gorulen,
                 "site_toplam": toplam, "sayfalar": [{"adres": adres}]}, **k)


class KalkanTest(unittest.TestCase):
    def test_tam_taramada_gorulmeyen_kalkmis(self):
        v = [ilan(1000001, 38000, "2026-12-20T10:00:00"), ilan(1000002, 39000, "2026-12-22T18:05:00")]
        r = kalkan.bul(v, [tarama(["1000002", "1000003"], 2)], SIMDI)
        self.assertEqual(list(r), ["sahibinden:1000001"])
        self.assertIn("yayından kalkmış", r["sahibinden:1000001"])

    def test_eksik_ya_da_filtreli_taramada_karar_yok(self):
        v = [ilan(1000001, 38000, "2026-12-20T10:00:00")]
        self.assertEqual(kalkan.bul(v, [tarama(["1000002"], 40)], SIMDI), {})                       # eksik
        self.assertEqual(kalkan.bul(v, [tarama(["1000002"], 1, sayfalama_hatasi=True)], SIMDI), {})  # sayfalama
        filtreli = "/sony-a7c?pagingSize=50&a5=1234&sorting=price_asc"
        self.assertEqual(kalkan.bul(v, [tarama(["1000002"], 1, adres=filtreli)], SIMDI), {})        # kullanıcı filtresi
        aralik = "/sony-a7c?pagingSize=50&sorting=price_asc&price_min=39500"
        self.assertEqual(kalkan.bul(v, [tarama(["1000002"], 1, adres=aralik)], SIMDI), {})          # fiyat aralığı dışı
        self.assertEqual(kalkan.bul([dict(v[0], id="getmobil:1")], [tarama(["1000002"], 1)], SIMDI), {})

    def test_uzun_suredir_gorulmeyen(self):
        v = [ilan(1000001, 38000, "2026-11-20T10:00:00"), ilan(1000004, 38000, "2026-12-10T10:00:00")]
        r = kalkan.bul(v, [tarama(["1000002"], 40)], SIMDI)
        self.assertEqual(list(r), ["sahibinden:1000001"])
        self.assertIn("32 gündür", r["sahibinden:1000001"])
        self.assertEqual(kalkan.bul(v, [], SIMDI), {})  # hiç tarama yoksa karar yok


class KalkanUygulamaTest(unittest.TestCase):
    def test_saat_dilimi(self):
        # depo UTC yazar, tarama yerel saat: 18:00Z, 21:00+03 ile aynı an
        self.assertEqual(kalkan._zaman("2026-12-22T18:00:00+00:00"),
                         datetime(2026, 12, 22, 18, 0).replace(tzinfo=__import__("datetime").timezone.utc)
                         .astimezone().replace(tzinfo=None))

    def test_oneri_kalkmis_ilan_olmaz(self):
        d = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            ilanlar = json.load(f)["ilanlar"]
        db = Depo(os.path.join(d, "ilanlar.db"))
        try:
            for i in ilanlar:
                db.kaydet(dict(i), zaman="2026-12-20T10:00:00+00:00")
        finally:
            db.kapat()
        uygulama.baslat(d)
        o = json.loads(uygulama.sonuc("A7C"))["sonuc"]["oneri"]
        no = re.search(r"(\d{6,12})", o["url"]).group(1)
        hepsi = [kalkan._no(i.get("url")) for i in ilanlar if kalkan._no(i.get("url"))]
        gorulen = [x for x in hepsi if x != no]
        with open(uygulama._istatistik_yolu(), "w", encoding="utf-8") as f:
            json.dump({"son_sorgu": "a7c", "aramalar": {"a7c": dict(tarama(gorulen, len(gorulen)),
                                                                      baslangic=datetime.now().isoformat(timespec="seconds"),
                                                                      son=datetime.now().isoformat(timespec="seconds"))}}, f)
        p = json.loads(uygulama.sonuc("A7C"))
        self.assertNotEqual(p["sonuc"]["oneri"]["id"], o["id"])
        self.assertEqual([k["id"] for k in p["kalkan"]], [o["id"]])


import re  # noqa: E402

if __name__ == "__main__":
    unittest.main()
