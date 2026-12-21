"""Yol haritası V1 (1.9.0, K-61): fiyat hafızası, eğilim ve ilanın fiyat düşüşü."""

import json
import os
import tempfile
import unittest
from datetime import date

from ikinciel import egilim, teklif, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class EgilimHesabiTest(unittest.TestCase):
    def test_tek_gun_ve_bos(self):
        self.assertEqual(egilim.hesapla([])["durum"], "yok")
        r = egilim.hesapla([{"gun": "2026-12-20", "medyan": 40000, "adet": 20}], date(2026, 12, 20))
        self.assertEqual(r["durum"], "tek_gun")

    def test_yedi_ve_otuz_gun(self):
        oz = [{"gun": "2026-11-15", "medyan": 46000, "adet": 30},
              {"gun": "2026-12-10", "medyan": 45000, "adet": 30},
              {"gun": "2026-12-20", "medyan": 43200, "adet": 30}]
        r = egilim.hesapla(oz, date(2026, 12, 20))
        self.assertEqual(r["yon"], "dusuyor")
        self.assertEqual(r["pencereler"]["7"]["ref_gun"], "2026-12-10")
        self.assertEqual(r["pencereler"]["7"]["medyan_degisim"], -4.0)
        self.assertEqual(r["pencereler"]["30"]["ref_gun"], "2026-11-15")
        self.assertIn("%4 düştü", r["metin"])

    def test_az_ilanli_gun_sayilmaz(self):
        oz = [{"gun": "2026-12-13", "medyan": 30000, "adet": 2},
              {"gun": "2026-12-20", "medyan": 43200, "adet": 30}]
        self.assertEqual(egilim.hesapla(oz, date(2026, 12, 20))["durum"], "tek_gun")

    def test_ilan_dususu(self):
        g = [{"fiyat": 42000, "zaman": "2026-12-10T10:00:00"}, {"fiyat": 40000, "zaman": "2026-12-14T10:00:00"},
             {"fiyat": 38500, "zaman": "2026-12-19T10:00:00"}]
        d = egilim.ilan_dususu(g)
        self.assertEqual((d["ilk"], d["son"], d["kez"], d["yuzde"]), (42000, 38500, 2, 8))
        self.assertIsNone(egilim.ilan_dususu(g[:1]))
        self.assertIsNone(egilim.ilan_dususu([{"fiyat": 38000, "zaman": "a"}, {"fiyat": 39000, "zaman": "b"}]))


class DepoVeSonucTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = [i for i in json.load(f)["ilanlar"] if "a7c" in (i["baslik"] or "").lower()]
        depo = uygulama._depo()
        try:
            for i in self.ilanlar:
                depo.kaydet(dict(i), zaman="2026-12-13T10:00:00+00:00")
            # Fotocenter ilanının fiyatı bir hafta sonra düştü
            hedef = next(i for i in self.ilanlar if "13900" in i["baslik"])
            depo.kaydet(dict(hedef, fiyat=37000.0), zaman="2026-12-20T10:00:00+00:00")
        finally:
            depo.kapat()
        self.hedef = hedef

    def test_karta_dusus_ve_madde(self):
        p = json.loads(uygulama.sonuc("A7C"))
        k = next(k for k in p["sonuc"]["liste"] if k["id"] == self.hedef["id"])
        self.assertEqual(k["fiyat_dususu"]["ilk"], 38500.0)
        self.assertTrue(any(m["tur"] == "gecmis" and "38.500 TL → 37.000 TL" in m["metin"] for m in k["maddeler"]))

    def test_gunluk_ozet_yazilir_ve_eğilim(self):
        s = uygulama._olasi_duzelt(teklif.degerlendir(self.ilanlar, "A7C"))
        uygulama._egilim_guncelle("A7C", s, bugun=date(2026, 12, 13))
        uygulama._egilim_guncelle("a7c", dict(s, oneri=dict(s["oneri"], kiyas=s["oneri"]["kiyas"] * 0.95)),
                                  bugun=date(2026, 12, 20))
        depo = uygulama._depo()
        try:
            self.assertEqual([o["gun"] for o in depo.ozetler("a7c")], ["2026-12-13", "2026-12-20"])
        finally:
            depo.kapat()
        e = uygulama._egilim_guncelle("A7C", dict(s, oneri=dict(s["oneri"], kiyas=s["oneri"]["kiyas"] * 0.95)),
                                      bugun=date(2026, 12, 20))
        self.assertEqual(e["yon"], "dusuyor")
        self.assertIn("%5 düştü", e["metin"])

    def test_yedek_gecmisi_ve_ozetleri_tasir(self):
        uygulama._egilim_guncelle("A7C", teklif.degerlendir(self.ilanlar, "A7C"), bugun=date(2026, 12, 20))
        yedek = uygulama.yedek_metni()
        uygulama.baslat(tempfile.mkdtemp())
        uygulama.ice_aktar(yedek)
        depo = uygulama._depo()
        try:
            self.assertEqual(len(depo.gecmisler()[self.hedef["id"]]), 3)  # 2 eski + içe aktarım anı
            self.assertEqual(len(depo.ozetler("a7c")), 1)
        finally:
            depo.kapat()

    def test_disa_aktarimda_egilim(self):
        uygulama._egilim_guncelle("A7C", teklif.degerlendir(self.ilanlar, "A7C"), bugun=date(2026, 12, 20))
        dosyalar = json.loads(uygulama.disa_aktar("A7C"))["dosyalar"]
        with open(dosyalar[1], encoding="utf-8") as f:
            self.assertIn("ozet;fiyat_egilimi;", f.read())


if __name__ == "__main__":
    unittest.main()
