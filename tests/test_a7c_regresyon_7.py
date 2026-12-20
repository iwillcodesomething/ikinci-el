"""Yedinci A7C taraması (1.8.0, 2026-12-20 21:15): uygulama yeniden kurulmuş, depo boş başlamış; 83 ilan okunmuş ama
yalnızca önerinin açıklaması açılmış. Öneri 75.600 deklanşörlü 35.000 TL'lik ilandı; düz −8 puanlık deklanşör eksisi
3.500 TL fiyat farkına göre zayıf kaldı. K-55: deklanşör kalan ömre göre değerlenir; K-56: dışa aktarım özeti ve
"Adayları aç"."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, teklif, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim_7.json")


class A7CYedinciTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(YOL, encoding="utf-8") as f:
            cls.ilanlar = json.load(f)["ilanlar"]
        cls.s = teklif.degerlendir(cls.ilanlar, "a7c")
        cls.liste = {k["baslik"]: k for k in cls.s["liste"]}

    def shutter(self, baslik):
        return next(m for m in self.liste[baslik]["maddeler"] if m["tur"] == "shutter")

    def test_deklansor_kalan_omre_gore(self):
        yuksek = self.shutter("Sony a7c")  # 75.600 çekim
        dusuk = self.shutter("SONY A7C BODY 13900 çekimde FOTOCENTER DAN")
        self.assertLessEqual(yuksek["puan"], -10)
        self.assertGreaterEqual(dusuk["puan"], 3)
        self.assertIn("tahmini ömrün %38'i", yuksek["metin"])
        self.assertIn("TL değer kaybı", yuksek["metin"])
        # 3.500 TL ucuzluk, 61.700 fazla çekimi karşılamaz: fiyat + deklanşör toplamında 13.900 çekimli 38.500 TL önde
        def fiyat_deklansor(b):
            return sum(m["puan"] for m in self.liste[b]["maddeler"] if m["tur"] in ("fiyat", "shutter"))
        self.assertGreater(fiyat_deklansor("SONY A7C BODY 13900 çekimde FOTOCENTER DAN"), fiyat_deklansor("Sony a7c"))
        # açıklaması okunmadığı için (6 ay garanti yazmıyor) henüz geride; okununca geçebilir: olası birinci
        k = self.liste["SONY A7C BODY 13900 çekimde FOTOCENTER DAN"]
        self.assertIn(k["id"], self.s["olasi_birinci_okunmadi"])

    def test_okunmamis_adaylar_kesinlestirmeyi_engeller(self):
        self.assertGreaterEqual(len(self.s["olasi_birinci_okunmadi"]), 30)

    def test_a7c_ii_ve_aksesuar_ayrilir(self):
        self.assertFalse(any("ii" in k["baslik"].lower().split() for k in self.s["liste"]))

    def test_disa_aktarim_ozeti_ve_aday_dugmesi(self):
        d = tempfile.mkdtemp()
        uygulama.baslat(d)
        depo = uygulama._depo()
        try:
            for i in self.ilanlar:
                depo.kaydet(dict(i))
        finally:
            depo.kapat()
        p = json.loads(uygulama.sonuc("a7c"))
        self.assertTrue(p["ilk_aday"])
        self.assertGreaterEqual(p["aday_sayisi"], 30)
        dosyalar = json.loads(uygulama.disa_aktar("a7c"))["dosyalar"]
        csv_yolu = next(x for x in dosyalar if x.endswith(".csv"))
        with open(csv_yolu, encoding="utf-8-sig") as f:
            metin = f.read()
        for anahtar in ("uygulama_surumu", "ilan_sayfasi_istegi", "okunmamis_olasi_birinci", "aciklamasi_okunan_ilan",
                        "sifir_en_iyi", "denetim"):
            self.assertIn(anahtar, metin)
        self.assertIn("sira;kaynak;baslik", metin)


if __name__ == "__main__":
    unittest.main()
