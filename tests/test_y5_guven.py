"""Yol haritası V5 (1.13.0, K-65): ilan güven sinyalleri, kişisel veri kullanmadan."""

import json
import os
import unittest

from ikinciel import supheli, teklif

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


def ilan(i, fiyat, aciklama="", baslik="Sony A7C body", **ek):
    return dict({"id": i, "baslik": baslik, "fiyat": fiyat, "aciklama": aciklama, "kaynak": "sahibinden",
                 "url": f"https://www.sahibinden.com/ilan/x-{i}/detay", "para_birimi": "TRY", "durum": "iyi"}, **ek)


class GuvenTest(unittest.TestCase):
    def test_dolandiricilik_kaliplari(self):
        for metin in ("Ödemeyi Google Play kart ile alırım", "Param güvende dışında satış", "Kargo sigortası ücreti önden"):
            b = supheli.kalip_kurallari(ilan("a", 30000, metin))
            self.assertTrue(b and b[0]["puan"] >= 20, metin)

    def test_ayni_aciklama_farkli_fiyat_bireysel(self):
        metin = "Makineyi çok az kullandım, hiçbir sorunu yoktur, kutusu ve faturası mevcut, sadece ciddi alıcılar arasın lütfen"
        il = [ilan("a", 30000, metin), ilan("b", 36000, metin), ilan("c", 40000, "başka bir açıklama metni " * 5)]
        b = supheli.baglam_hazirla(il)
        self.assertEqual(b["aciklama_kopya"], {"a": 1, "b": 1})
        # Mağaza şablon açıklaması sayılmaz
        magaza = metin + " Kimden Mağazadan"
        self.assertEqual(supheli.baglam_hazirla([ilan("a", 30000, magaza), ilan("b", 36000, magaza)])["aciklama_kopya"], {})

    def test_yeniden_acilan(self):
        metin = "Tertemiz kullanılmış makine, kutusu faturası ve tüm aksesuarları mevcuttur, takas yapılmaz lütfen"
        il = [ilan("a", 30000, metin, ilk_gorulme="2026-12-01T10:00:00", son_gorulme="2026-12-05T10:00:00"),
              ilan("b", 30200, metin, ilk_gorulme="2026-12-10T10:00:00", son_gorulme="2026-12-20T10:00:00"),
              ilan("c", 30000, "", ilk_gorulme="2026-12-10T10:00:00", son_gorulme="2026-12-20T10:00:00")]
        self.assertEqual(supheli.baglam_hazirla(il)["yeniden"], {"b"})

    def test_yeni_ve_cok_ucuz(self):
        i = ilan("a", 20000, "İlan Tarihi 20 Aralık 2026", aykiri="dusuk", indirim=0.4)
        from datetime import date
        from unittest import mock
        with mock.patch("ikinciel.pazarlik.date") as d:
            d.today.return_value = date(2026, 12, 21)
            d.side_effect = lambda *a, **k: date(*a, **k)
            b = supheli.guven_kurallari(i, None)
        self.assertTrue(any("1 günlük" in x["gerekce"] for x in b))

    def test_guven_ozeti_ve_gercek_oneriler(self):
        g = supheli.guven_ozeti(ilan("a", 1, "Kimden Mağazadan faturalı 1 yıl garantili elden teslim"), [])
        self.assertEqual(g["seviye"], "iyi")
        self.assertEqual(g["artilar"], ["mağaza", "faturalı", "elden teslim", "garanti"])
        with open(YOL, encoding="utf-8") as f:
            il = json.load(f)["ilanlar"]
        for q in ("a7 iii", "A7C", "Sony A6400"):
            self.assertEqual(teklif.degerlendir(il, q)["oneri"]["guven"]["seviye"], "iyi")


if __name__ == "__main__":
    unittest.main()
