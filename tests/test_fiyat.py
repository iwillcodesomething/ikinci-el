import unittest

from ikinciel.fiyat import ceyrek, degerlendir, egilim, fiyat_dusurenler, istatistik
from ikinciel.rapor import analiz


def ilan(n, fiyat, durum="iyi", hafiza=256, model="samsung galaxy s25+", ilk=None):
    return {"id": f"i{n}", "kaynak": "test", "baslik": f"Galaxy S25+ {hafiza}GB", "fiyat": float(fiyat),
            "para_birimi": "TRY", "model": model, "hafiza_gb": hafiza, "durum": durum, "ilk_gorulme": ilk}


class FiyatTesti(unittest.TestCase):
    def test_ceyrek_ve_istatistik(self):
        self.assertEqual(ceyrek([1, 2, 3, 4], 0.25), 1.75)
        st = istatistik([10, 10, 10, 10, 100])
        self.assertEqual((st["medyan"], st["mad"]), (10, 0))

    def test_firsat_ve_aykiri(self):
        veri = [ilan(1, 40000), ilan(2, 41000), ilan(3, 39500), ilan(4, 40500), ilan(5, 42000),
                ilan(6, 35000), ilan(7, 15000), ilan(8, 36000, "hasarli")]
        d = {i["id"]: i for i in degerlendir(veri)}
        self.assertTrue(d["i6"]["firsat"])
        self.assertGreater(d["i6"]["firsat_skoru"], 0)
        self.assertEqual(d["i7"]["aykiri"], "dusuk")
        self.assertFalse(d["i7"]["firsat"])
        self.assertFalse(d["i8"]["firsat"])  # hasarlı fırsat sayılmaz
        self.assertLess(d["i8"]["beklenen_fiyat"], d["i1"]["beklenen_fiyat"])

    def test_sifir_pahali_aykiri_degil(self):
        veri = [ilan(i, f) for i, f in enumerate([40000, 40500, 41000, 39800, 40200])] + [ilan(9, 45000, "sifir")]
        d = {i["id"]: i for i in degerlendir(veri)}
        self.assertIsNone(d["i9"]["aykiri"])

    def test_segmentler_ayri(self):
        veri = ([ilan(i, 40000 + i * 100, hafiza=256) for i in range(5)]
                + [ilan(10 + i, 48000 + i * 100, hafiza=512) for i in range(5)])
        d = degerlendir(veri)
        self.assertTrue(all(i["segment"] == "model+hafıza" for i in d))
        self.assertFalse(any(i["firsat"] or i["aykiri"] for i in d))

    def test_az_ilanda_yorum_yok(self):
        d = degerlendir([ilan(1, 40000), ilan(2, 20000)])
        self.assertFalse(any(i["firsat"] or i["aykiri"] for i in d))

    def test_egilim_ve_fiyat_dusurenler(self):
        veri = ([ilan(i, 42000, ilk="2026-11-02T10:00:00+00:00") for i in range(3)]
                + [ilan(10 + i, 40000, ilk="2026-11-10T10:00:00+00:00") for i in range(3)])
        e = egilim(veri)
        self.assertEqual([x["medyan"] for x in e], [42000, 40000])
        g = {"i0": [{"fiyat": 42000, "zaman": "a"}, {"fiyat": 39900, "zaman": "b"}]}
        self.assertEqual(fiyat_dusurenler(veri, g)[0]["id"], "i0")

    def test_analiz_tl_disi_haric(self):
        veri = [ilan(i, 40000) for i in range(4)] + [dict(ilan(9, 999), para_birimi="USD")]
        a = analiz(veri, "galaxy s25+ 256gb")
        self.assertEqual((a["ilan_sayisi"], a["tl_ilan_sayisi"]), (5, 4))


if __name__ == "__main__":
    unittest.main()
