import os
import unittest

from ikinciel.ayristir import metin_ayristir
from ikinciel.normalize import normalize
from ikinciel.teklif import degerlendir, eleme_nedeni, ozellik_puanlari, ozet_markdown

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def ilanlar():
    with open(os.path.join(FIX, "tab_s10plus.txt"), encoding="utf-8") as f:
        return [i for i in (normalize(h, "sahibinden") for h in metin_ayristir(f.read())) if i]


def metinler(ilan):
    return {m["metin"]: m["puan"] for m in ozellik_puanlari(ilan)}


class TeklifTest(unittest.TestCase):
    def test_oneri_garantili_temiz_ilan(self):
        s = degerlendir(ilanlar(), "galaxy tab s10+")
        self.assertEqual(s["oneri"]["fiyat"], 32500)
        self.assertGreaterEqual(s["oneri"]["puan"], 70)
        self.assertEqual(s["en_ucuz"]["fiyat"], 31000)  # hasarsız, şüphesiz en ucuz

    def test_supheli_ilan_oneriye_girmez(self):
        s = degerlendir(ilanlar(), "galaxy tab s10+")
        ucuz = next(k for k in s["liste"] if k["fiyat"] == 18000)
        self.assertFalse(ucuz["uygun"])
        self.assertNotEqual(s["oneri"]["id"], ucuz["id"])

    def test_yanlis_model_ve_aksesuar_elenir(self):
        s = degerlendir(ilanlar(), "galaxy tab s10+")
        nedenler = {e["baslik"]: e["neden"] for e in s["elenen"]}
        self.assertIn("Farklı model", nedenler["Galaxy Tab S10 Ultra 512GB"])
        self.assertIn("Aksesuar", nedenler["Galaxy Tab S10+ kılıf klavye"])
        self.assertTrue(all("ultra" not in k["baslik"].lower() for k in s["liste"]))

    def test_olumsuzlama_ve_hasar(self):
        temiz = metinler({"baslik": "Tab", "aciklama": "Çizik yok, kırık yok, deformasyon bulunmuyor"})
        self.assertIn("Kusursuz/çiziksiz deniyor", temiz)
        self.assertFalse(any(p < 0 for p in temiz.values()))
        hasar = metinler({"baslik": "Tab", "aciklama": "Ekranı değişti, kasada ezik var, ölü piksel mevcut"})
        self.assertIn("Deformasyon, ezik veya darbe izi var", hasar)
        self.assertIn("Parça değişmiş veya tamir görmüş", hasar)
        self.assertIn("Ekran kusuru (ölü piksel, yanık, leke)", hasar)

    def test_garanti_suresi_ve_pil(self):
        m = metinler({"baslik": "Tab", "aciklama": "3 ay garantisi var. Pil sağlığı %78"})
        self.assertEqual(m["Garantisi var (3 ay, kısa)"], 6)
        self.assertEqual(m["Pil sağlığı düşük (%78)"], -8)
        self.assertIn("Garantisi yok veya bitmiş", metinler({"baslik": "Tab", "aciklama": "Garantisi bitti"}))

    def test_varyant_kelime_eslesmesi(self):
        self.assertIsNone(eleme_nedeni({"baslik": "PlayStation 5 Slim", "model": None}, "playstation 5 slim"))
        self.assertIn("Farklı sürüm", eleme_nedeni({"baslik": "Kindle Paperwhite Pro", "model": None}, "kindle paperwhite"))

    def test_ozet(self):
        md = ozet_markdown(degerlendir(ilanlar(), "galaxy tab s10+"))
        self.assertIn("Önerilen", md)
        self.assertIn("32.500 TL", md)


if __name__ == "__main__":
    unittest.main()
