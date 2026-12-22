"""Yol haritası V14 (1.22.0, K-74): teslim kontrol listesi ve "Aldım" kaydı."""

import json
import os
import tempfile
import unittest

from ikinciel import teslim, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


class TeslimTest(unittest.TestCase):
    def test_liste_kategoriye_gore(self):
        foto = [m["kod"] for m in teslim.kontrol_listesi("fotograf")]
        tel = [m["kod"] for m in teslim.kontrol_listesi("telefon")]
        self.assertIn("shutter", foto)
        self.assertNotIn("imei", foto)
        self.assertIn("imei", tel)
        self.assertNotIn("shutter", tel)
        genel = [m["kod"] for m in teslim.kontrol_listesi("genel")]
        self.assertEqual(genel, ["kimlik", "fatura", "kutu", "dis", "odeme"])

    def test_tasarruf(self):
        t = teslim.tasarruf(36000, 40000, 50442)
        self.assertEqual((t["medyana_gore"], t["sifira_gore"]), (4000, 14442))
        self.assertIn("4.000 TL tasarruf", t["metin"])
        fazla = teslim.tasarruf(42000, 40000, None)
        self.assertEqual(fazla["medyana_gore"], -2000)
        self.assertIn("2.000 TL fazla", fazla["metin"])
        self.assertIsNone(fazla["sifira_gore"])


class AldimTest(unittest.TestCase):
    def setUp(self):
        self.dizin = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            ilanlar = json.load(f)["ilanlar"]
        d = Depo(os.path.join(self.dizin, "ilanlar.db"))
        try:
            for i in ilanlar:
                d.kaydet(dict(i))
        finally:
            d.kapat()
        uygulama.baslat(self.dizin)

    def test_aldim_tasarruf_ve_oneriden_cikar(self):
        p = json.loads(uygulama.sonuc("A7C"))
        o = p["sonuc"]["oneri"]
        r = json.loads(uygulama.aldim(o["id"], "A7C", "36.500"))
        self.assertEqual(r["odenen"], 36500)
        self.assertEqual(r["medyan"], o["kiyas"])
        self.assertEqual(r["tasarruf"]["medyana_gore"], round(o["kiyas"] - 36500))
        p2 = json.loads(uygulama.sonuc("A7C"))
        self.assertNotEqual(p2["sonuc"]["oneri"]["id"], o["id"])
        self.assertNotIn(o["id"], [k["id"] for k in p2["sonuc"]["liste"]])
        self.assertEqual(p2["alimlar"][0]["ilan_id"], o["id"])
        self.assertEqual(json.loads(uygulama.alimlar_listesi())["toplam_medyana_gore"], r["tasarruf"]["medyana_gore"])
        # yedekte taşınır
        yedek = json.loads(uygulama.yedek_metni())
        self.assertEqual(yedek["yerel"]["alimlar"][0]["ilan_id"], o["id"])
        uygulama.baslat(tempfile.mkdtemp())
        uygulama.ice_aktar(json.dumps(yedek))
        self.assertEqual(json.loads(uygulama.alimlar_listesi())["alimlar"][0]["odenen"], 36500)

    def test_geri_al_ve_varsayilan_fiyat(self):
        o = json.loads(uygulama.sonuc("A7C"))["sonuc"]["oneri"]
        r = json.loads(uygulama.aldim(o["id"], "A7C"))
        self.assertEqual(r["odenen"], o["fiyat"])
        self.assertTrue(json.loads(uygulama.aldim_geri_al(o["id"]))["silindi"])
        self.assertEqual(json.loads(uygulama.sonuc("A7C"))["sonuc"]["oneri"]["id"], o["id"])
        self.assertIn("hata", json.loads(uygulama.aldim("yok:1", "A7C")))
        self.assertIn("hata", json.loads(uygulama.aldim(o["id"], "A7C", "abc")))

    def test_teslim_isaretleri_saklanir(self):
        o = json.loads(uygulama.sonuc("A7C"))["sonuc"]["oneri"]
        r = json.loads(uygulama.teslim_listesi(o["id"], "A7C"))
        self.assertEqual(r["kategori"], "fotograf")
        uygulama.teslim_isaretle(o["id"], "shutter", "1")
        uygulama.teslim_isaretle(o["id"], "sensor", "1")
        uygulama.teslim_isaretle(o["id"], "sensor", "0")
        isaret = {m["kod"]: m["isaretli"] for m in json.loads(uygulama.teslim_listesi(o["id"], "A7C"))["maddeler"]}
        self.assertTrue(isaret["shutter"])
        self.assertFalse(isaret["sensor"])


if __name__ == "__main__":
    unittest.main()
