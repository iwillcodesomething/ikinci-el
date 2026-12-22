"""Yol haritası V21 (2.3.0, K-81): ne kadara satarım."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from ikinciel import cli, satis, teklif, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class SatisTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            cls.ilanlar = json.load(f)["ilanlar"]
        db = Depo(os.path.join(cls.d, "ilanlar.db"))
        try:
            for i in cls.ilanlar:
                db.kaydet(dict(i))
        finally:
            db.kapat()

    def setUp(self):
        uygulama.baslat(self.d)

    def _r(self, durum, sorgu="sony a7c"):
        return json.loads(uygulama.satis_fiyati(sorgu, json.dumps(durum)))

    def test_ceyreklerle_tutarli_ve_sirali(self):
        r = self._r({})
        self.assertEqual(r["durum"], "tamam")
        self.assertLessEqual(r["hizli"], r["olagan"])
        self.assertLessEqual(r["olagan"], r["sabirli"])
        s = teklif.degerlendir(self.ilanlar, "sony a7c")
        fiyatlar = sorted(k["fiyat"] for k in s["liste"] if k.get("grup", "tek") == s["oneri"].get("grup", "tek")
                          and not k.get("model_belirsiz") and k.get("supheli") != "yüksek")
        orta = satis._ceyrek(fiyatlar, 0.5)
        self.assertLessEqual(abs(r["olagan"] - orta * (1 + r["fark_yuzde"] / 100)), 1000)
        self.assertLessEqual(abs(r["fark_yuzde"]), 10)

    def test_iyi_durum_daha_pahali(self):
        iyi = self._r({"garanti_ay": 12, "fatura": True, "kutu": True, "hasar": "yok", "shutter": 8000})
        kotu = self._r({"hasar": "var", "shutter": 90000, "garanti_ay": 0})
        self.assertGreater(iyi["kalite"], kotu["kalite"])
        self.assertGreater(iyi["olagan"], kotu["olagan"])
        self.assertIn("garantili", iyi["ilan_metni"]["baslik"])
        self.assertIn("8.000 çekim", iyi["ilan_metni"]["baslik"])

    def test_ilan_metni_motorca_okunur(self):
        m = satis.durum_metni("Sony A7C", {"garanti_ay": 6, "fatura": True, "kutu": True, "shutter": 12000})
        madde = " ".join(x["metin"] for x in teklif.ozellik_puanlari(m, "fotograf"))
        for beklenen in ("Garantisi var (6 ay)", "Faturası var", "Kutusu var"):
            self.assertIn(beklenen, madde)
        self.assertNotRegex(m["aciklama"], r"\d{3}\s?\d{3}\s?\d{2}")  # telefon vb. kişisel bilgi yok

    def test_veri_az(self):
        r = self._r({}, "galaxy s99 ultra")
        self.assertEqual(r["durum"], "veri_az")
        self.assertIn("Veri az", r["metin"])
        self.assertIn("hata", json.loads(uygulama.satis_fiyati("", "{}")))

    def test_cli(self):
        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            kod = cli.main(["--db", os.path.join(self.d, "ilanlar.db"), "sat", "sony a7c", "--kutu", "--hasar", "yok"])
        self.assertEqual(kod, 0)
        self.assertIn("Hızlı satış", cikti.getvalue())
        self.assertIn("İlan metni taslağı", cikti.getvalue())


if __name__ == "__main__":
    unittest.main()
