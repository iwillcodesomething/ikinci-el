"""Yol haritası V6 (1.14.0, K-66): yapılandırmaya göre değer, ilanlardan öğrenilen katsayı."""

import math
import unittest

from ikinciel import deger, teklif


def ilanlar(dagilim):
    """dagilim: {hafıza: [fiyatlar]}"""
    out, n = [], 0
    for h, fiyatlar in dagilim.items():
        for f in fiyatlar:
            n += 1
            out.append({"id": str(n), "baslik": f"Galaxy Tab S10+ {h}GB Wi-Fi", "fiyat": float(f), "hafiza_gb": h,
                        "kaynak": "sahibinden", "para_birimi": "TRY", "aciklama": "temiz", "durum": "iyi",
                        "url": f"https://www.sahibinden.com/ilan/x-{1000000 + n}/detay"})
    return out


class DegerTest(unittest.TestCase):
    def test_varsayilan_az_veride(self):
        k, ogrenildi, n = deger.katsayi(ilanlar({256: [30000, 31000, 32000]}), "hafiza")
        self.assertEqual((k, ogrenildi), (1.08, False))

    def test_ogrenilen_katsayi(self):
        veri = {128: [30000] * 20, 256: [36000] * 20}  # iki katı hafıza +%20, 40 ilan: tam ağırlık
        k, ogrenildi, n = deger.katsayi(ilanlar(veri), "hafiza")
        self.assertTrue(ogrenildi)
        self.assertAlmostEqual(k, 1.2, places=2)

    def test_az_ilanda_varsayilana_buzulur(self):
        veri = {128: [30000] * 3, 256: [36000] * 3}  # 6 ilan: ağırlık 0,15
        k, _, _ = deger.katsayi(ilanlar(veri), "hafiza")
        beklenen = math.exp(0.15 * math.log(1.2) + 0.85 * math.log(1.08))
        self.assertAlmostEqual(k, beklenen, places=3)

    def test_sinirlar(self):
        k, _, _ = deger.katsayi(ilanlar({128: [30000] * 20, 256: [90000] * 20}), "hafiza")
        self.assertEqual(k, 1.35)

    def test_seyrek_yapilandirma_ogrenilen_farkla_kiyaslanir(self):
        veri = {128: [30000] * 20, 256: [36000] * 20, 512: [43000, 44000]}
        s = teklif.degerlendir(ilanlar(veri), "galaxy tab s10+")
        k = next(k for k in s["liste"] if k["hafiza_gb"] == 512)
        m = k["maddeler"][0]["metin"]
        self.assertIn("yapılandırmaya göre düzeltilmiş", m)
        self.assertIn("ilanlardan öğrenildi", m)
        self.assertIn("%20", m)


if __name__ == "__main__":
    unittest.main()
