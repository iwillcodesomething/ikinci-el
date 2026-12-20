import csv
import io
import json
import os
import tempfile
import unittest

from ikinciel import aktarim, cli, uygulama
from ikinciel.depo import Depo

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


class AktarimTest(unittest.TestCase):
    def setUp(self):
        self.db = uygulama.baslat(tempfile.mkdtemp())
        with open(os.path.join(FIX, "tab_s10plus.txt"), encoding="utf-8") as f:
            uygulama.ekle_girdi(f.read(), "sahibinden")
        uygulama.ekle_girdi("iPhone 13 128GB\n25.000 TL\nTemiz", "letgo")

    def test_disa_aktar_json_csv_ve_ice_aktar(self):
        r = json.loads(uygulama.disa_aktar("galaxy tab s10+"))
        yol_json, yol_csv = r["dosyalar"]
        with open(yol_json, encoding="utf-8") as f:
            veri = json.load(f)
        self.assertEqual(veri["bicim"], aktarim.BICIM)
        self.assertIn("hasar", veri["motor"])
        oneri = [k for k in veri["kayitlar"] if k.get("oneri")]
        self.assertEqual(oneri[0]["ilan"]["fiyat"], 32500)
        self.assertTrue(any(k["elenme_nedeni"] for k in veri["kayitlar"]))
        tum = [k["ilan"]["baslik"] for k in veri["kayitlar"]] + [i["baslik"] for i in veri["diger_ilanlar"]]
        self.assertEqual(len(tum), 10)  # yedek: her kayıtlı ilan dosyada
        self.assertIn("iPhone 13 128GB", tum)
        with open(yol_csv, encoding="utf-8-sig") as f:
            satirlar = list(csv.reader(f, delimiter=";"))
        self.assertEqual(satirlar[0][:2], ["ozet", "uygulama_surumu"])  # K-56: başta tarama özeti
        baslik = next(r for r in satirlar if r and r[0] == "sira")
        self.assertIn("artilar", baslik)
        self.assertTrue(any("Garantisi var" in "".join(s) for s in satirlar))
        # kaldır-kur sonrası: boş depoya içe aktar
        uygulama.baslat(tempfile.mkdtemp())
        with open(yol_json, encoding="utf-8") as f:
            m = json.loads(uygulama.ice_aktar(f.read()))
        self.assertIn("10 ilan", m["mesaj"])
        self.assertIn("hata", json.loads(uygulama.ice_aktar("{}")))

    def test_yeniden_puanla_komutu(self):
        d = tempfile.mkdtemp()
        cikti = os.path.join(d, "sonuc")
        cli.main(["--db", self.db, "disa-aktar", "galaxy tab s10+", "--cikti", cikti])
        with open(cikti + ".json", encoding="utf-8") as f:
            veri = json.load(f)
        veri["kayitlar"][0]["puan"] = 1  # eski motor farklı puan vermiş gibi
        with open(cikti + ".json", "w", encoding="utf-8") as f:
            json.dump(veri, f)
        sonuc = aktarim.yeniden_puanla(veri)
        self.assertEqual(len(sonuc["farklar"]), 1)
        buf = io.StringIO()
        from contextlib import redirect_stdout
        with redirect_stdout(buf):
            cli.main(["yeniden-puanla", cikti + ".json"])
        self.assertIn("Puanı değişen 1 ilan", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
