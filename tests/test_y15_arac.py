"""Yol haritası V15 (1.23.0, K-75): araç kapsamı. Gerçek vasıta sayfası örneği yok; sentetik fikstür."""

import unittest
from datetime import date

from ikinciel import arac, kategori, sorular, teklif, teslim


def ilan(no, fiyat, yil, km, aciklama, baslik=None):
    return {"id": f"sahibinden:{no}", "kaynak": "sahibinden", "baslik": baslik or f"Fiat Egea {yil} 1.3 Multijet Easy",
            "fiyat": fiyat, "yil": yil, "km": km, "aciklama": aciklama, "url": f"https://www.sahibinden.com/ilan/{no}"}


TEMIZ = "Boyasız değişensiz, tramer kaydı yok. Yetkili servis bakımlı."
FIKSTUR = [
    ilan(1, 690000, 2018, 120000, TEMIZ),
    ilan(2, 705000, 2018, 98000, "2 parça boyalı, değişen yok. Tramer 8.500 TL. Bakımları zamanında yapıldı."),
    ilan(3, 715000, 2018, 150000, "Lokal boya var, değişensiz. Tramersiz."),
    ilan(4, 640000, 2018, 110000, "Ağır hasar kayıtlı, çekme belgeli. Motoru sorunsuz."),
    ilan(5, 655000, 2018, 105000, "Boyasız. Tramer kaydı 185.000 TL, 1 parça değişen."),
    ilan(6, 735000, 2018, 60000, "Hatasız, tramersiz. Ağır hasar kaydı yoktur. İlk sahibinden."),
    ilan(7, 700000, 2018, 210000, "3 parça boyalı 1 parça değişen. Tramer 22.000 TL."),
    ilan(8, 610000, 2016, 160000, "Boyasız değişensiz, tramer yok."),
    ilan(9, 600000, 2016, 175000, "2 parça boyalı. Tramer 9.000 TL."),
    ilan(10, 620000, 2016, 140000, "Tramersiz, 1 parça lokal boya."),
    ilan(11, 590000, 2017, 190000, "Değişensiz, boyalı parçalar var."),
    ilan(12, 9500, 2018, None, "Egea için orijinal jant takımı 4 adet", baslik="Fiat Egea jant takımı"),
]


class AracTest(unittest.TestCase):
    def test_kategori_tanima(self):
        for q, k in {"fiat egea 2018": "arac", "egea": "arac", "ford puma 2020": "arac", "yamaha r6": "arac",
                     "honda civic": "arac", "renault 2019 dizel": "arac", "motosiklet 250cc": "arac",
                     "canon r6": "fotograf", "puma suede 42": "giyim", "bebek arabası": "genel",
                     "polo tişört": "giyim", "hot wheels egea": "koleksiyon"}.items():
            self.assertEqual(kategori.kategori_bul(q), k, q)

    def test_ayristirma(self):
        m = teklif._katla("2018 model, 120.000 km, 2 parça boyalı 1 parça değişen, tramer 12.500 TL, ağır hasar kaydı yok")
        self.assertEqual((arac.yil_bul({}, m), arac.km_bul({}, m), arac.tramer_bul(m)), (2018, 120000, 12500))
        self.assertEqual(arac.hasar_bul(m), {"agir_hasar": False, "boyali": 2, "degisen": 1})
        self.assertTrue(arac.hasar_bul(teklif._katla("Ağır hasar kayıtlı araç"))["agir_hasar"])
        self.assertEqual(arac.tramer_bul(teklif._katla("Ağır hasar kaydı yok")), None)
        self.assertEqual(arac.tramer_bul("tramersiz"), 0)

    def test_km_duzeltmesi_sinirli(self):
        az = arac.puanlar({"fiyat": 700000}, "2018 model 5.000 km", bugun=date(2026, 12, 22))
        cok = arac.puanlar({"fiyat": 700000}, "2018 model 900.000 km", bugun=date(2026, 12, 22))
        self.assertEqual(az[0]["puan"], arac.KM_EN_COK)
        self.assertEqual(cok[0]["puan"], -arac.KM_EN_COK)

    def test_agir_hasar_ve_yuksek_tramer_oneriden_duser(self):
        s = teklif.degerlendir(FIKSTUR, "fiat egea 2018")
        self.assertEqual(s["kategori"], "arac")
        elenen = {e.get("id"): e["neden"] for e in s["elenen"] if e.get("id")}
        self.assertIn("Ağır hasar", elenen["sahibinden:4"])
        o = s["oneri"]
        self.assertNotIn(o["id"], ("sahibinden:4", "sahibinden:5"))
        yuksek = next(k for k in s["liste"] if k["id"] == "sahibinden:5")
        self.assertTrue(any(m["puan"] == -30 and "Tramer" in m["metin"] for m in yuksek["maddeler"]))
        self.assertLess(yuksek["puan"], o["puan"])
        self.assertIn("sahibinden:12", elenen)  # jant takımı parça
        # sorguda yıl yazıyorsa başka yıl kıyasa girmez; yıl başlıkta değil ilanın Yıl alanında olabilir
        ids = {k["id"] for k in s["liste"]}
        self.assertFalse(ids & {"sahibinden:8", "sahibinden:9", "sahibinden:10", "sahibinden:11"})
        self.assertIn("Farklı model yılı (2016)", elenen["sahibinden:8"])
        yilsiz = [dict(i, baslik="Egea 1.3 Multijet Easy") for i in FIKSTUR[:3]]
        self.assertEqual(len(teklif.degerlendir(yilsiz, "fiat egea 2018")["liste"]), 3)

    def test_kiyas_ayni_yil(self):
        s = teklif.degerlendir(FIKSTUR, "fiat egea")
        k8 = next(k for k in s["liste"] if k["id"] == "sahibinden:8")
        k1 = next(k for k in s["liste"] if k["id"] == "sahibinden:1")
        self.assertEqual(k8["yapilandirma"].get("yil"), 2016)
        self.assertNotEqual(k8["kiyas"], k1["kiyas"])  # 2016 ilanları kendi yılıyla kıyaslanır
        self.assertLess(k8["kiyas"], k1["kiyas"])

    def test_sorular_ve_teslim(self):
        q = [x["kod"] for x in sorular.sorular({"baslik": "Fiat Egea 2018", "aciklama_var": True},
                                               {"aciklama": "Temiz araç."}, "arac")]
        for kod in ("tramer", "boya", "km", "bakim", "ekspertiz_izni"):
            self.assertIn(kod, q)
        for yok in ("kutu", "fatura", "garanti"):
            self.assertNotIn(yok, q)
        t = [m["kod"] for m in teslim.kontrol_listesi("arac")]
        self.assertIn("ekspertiz", t)
        self.assertIn("sasi", t)


if __name__ == "__main__":
    unittest.main()
