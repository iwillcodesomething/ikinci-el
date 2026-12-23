"""Yol haritası V23 (2.5.0, K-83): canlı izleme (en yeni ilanlar sayfasının tazeliği ve bildirim)."""

import json
import os
import re
import tempfile
import unittest

from ikinciel import izleme, uygulama
from ikinciel.depo import Depo

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")
KT = os.path.join(KOK, "android", "app", "src", "main", "java", "io", "github", "iwillcodesomething", "ikinciel")


class KararTest(unittest.TestCase):
    S = {"oneri": {"id": "a", "baslik": "Sony A7C", "fiyat": 38000, "kiyas": 41000}, "istatistik": {"medyan": 42000}}

    def ozet(self, yeni=(), ucuz=(), **k):
        return dict({"ilk": False, "yeni": list(yeni), "ucuzlayan": list(ucuz), "daha_iyi": False,
                     "metin": "Son kontrolden beri: x."}, **k)

    def test_ilk_kontrol_bildirmez(self):
        self.assertFalse(izleme.canli_karar({"ilk": True, "yeni": [{"fiyat": 1}]}, self.S, [], "hepsi")["bildir"])

    def test_onemli_yalnizca_medyan_alti(self):
        pahali = {"baslik": "Sony A7C kit", "fiyat": 52000}
        ucuz = {"baslik": "Sony A7C gövde", "fiyat": 39500}
        self.assertFalse(izleme.canli_karar(self.ozet([pahali]), self.S, [])["bildir"])
        k = izleme.canli_karar(self.ozet([pahali, ucuz]), self.S, [])
        self.assertTrue(k["bildir"])
        self.assertIn("1 yeni/ucuzlayan ilan medyanın (41.000 TL) altında", k["metin"])
        self.assertIn("39.500 TL", k["metin"])
        self.assertTrue(izleme.canli_karar(self.ozet(ucuz=[dict(ucuz, onceki_fiyat=43000)]), self.S, [])["bildir"])

    def test_hedef_ve_daha_iyi(self):
        self.assertTrue(izleme.canli_karar(self.ozet(), self.S, ["x"])["bildir"])
        k = izleme.canli_karar(self.ozet(daha_iyi=True), self.S, [])
        self.assertTrue(k["bildir"])
        self.assertIn("yeni öneri: Sony A7C · 38.000 TL", k["metin"])
        self.assertFalse(izleme.canli_karar(self.ozet(), self.S, [])["bildir"])

    def test_hepsi(self):
        self.assertTrue(izleme.canli_karar(self.ozet([{"baslik": "k", "fiyat": 60000}]), self.S, [], "hepsi")["bildir"])
        self.assertFalse(izleme.canli_karar(self.ozet(), self.S, [], "hepsi")["bildir"])

    def test_araliklar(self):
        self.assertEqual(min(izleme.CANLI_DAKIKALAR), 5)
        self.assertEqual(max(izleme.CANLI_SAATLER), 6)


class CanliUygulamaTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            for i in self.ilanlar:
                db.kaydet(dict(i))
        finally:
            db.kapat()
        uygulama.baslat(self.d)

    def ekle(self, no, fiyat):
        o = json.loads(uygulama.sonuc("A7C"))["sonuc"]["oneri"]
        ornek = next(i for i in self.ilanlar if i.get("id") == o["id"])
        db = Depo(os.path.join(self.d, "ilanlar.db"))
        try:
            db.kaydet(dict(ornek, id=f"sahibinden:{no}", url=ornek["url"].replace(ornek["url"][-12:], f"{no}/x"),
                           fiyat=fiyat))
        finally:
            db.kapat()
        return o

    def test_adres(self):
        r = json.loads(uygulama.canli_adresi("A7C"))
        self.assertTrue(r["adres"].startswith("https://www.sahibinden.com/"))
        self.assertIn("sorting=date_desc", r["adres"])
        self.assertEqual(r["dakikalar"][0], 5)
        self.assertIn("hata", json.loads(uygulama.canli_adresi("  ")))

    def test_akis(self):
        uygulama.canli_basla("A7C")
        r = json.loads(uygulama.canli_kontrol("A7C"))
        self.assertTrue(r["ilk"])
        self.assertFalse(r["bildir"])
        self.assertEqual(r["kontrol"], 1)
        r = json.loads(uygulama.canli_kontrol("A7C"))
        self.assertFalse(r["bildir"])
        self.assertEqual(r["yeni_sayisi"], 0)
        # pahalı yeni ilan: "önemli" modda bildirim yok, "hepsi" modunda var
        o = self.ekle(777000111, 90000)
        r = json.loads(uygulama.canli_kontrol("A7C"))
        self.assertEqual(r["yeni_sayisi"], 1)
        self.assertFalse(r["bildir"])
        self.ekle(777000112, 91000)
        self.assertTrue(json.loads(uygulama.canli_kontrol("A7C", "hepsi"))["bildir"])
        # medyanın altında yeni ilan: bildirim
        self.ekle(777000113, o["fiyat"] - 3000)
        r = json.loads(uygulama.canli_kontrol("A7C"))
        self.assertTrue(r["bildir"])
        self.assertIn("medyanın", r["bildirim"])
        self.assertEqual(r["kontrol"], 5)
        # yeni oturum başlangıcı sıfırlar; kayıtlı izlemeye (V4) dokunmaz
        uygulama.canli_basla("a7c")
        self.assertTrue(json.loads(uygulama.canli_kontrol("A7C"))["ilk"])
        self.assertIn("hata", json.loads(uygulama.izleme_tamamlandi("A7C")))

    def test_izleme_degismedi(self):
        uygulama.izleme_ayarla("A7C", "12")
        self.assertTrue(json.loads(uygulama.izleme_tamamlandi("A7C"))["ilk"])
        self.ekle(777000114, 90000)
        self.assertEqual(json.loads(uygulama.izleme_tamamlandi("A7C"))["yeni_sayisi"], 1)


class KotlinTest(unittest.TestCase):
    def oku(self, ad):
        with open(os.path.join(KT, ad), encoding="utf-8") as f:
            return f.read()

    def test_tarayici(self):
        k = self.oku("TarayiciActivity.kt")
        self.assertIn("listOf(5, 10, 15, 30)", k)  # en az 5 dk
        self.assertIn('"canli_kontrol"', k)
        self.assertIn("(otomatik || canli) && istek.isForMainFrame", k)  # 403/429 canlıyı da durdurur
        govde = k[k.index("private fun engelKaydet"):k.index("private fun kalanBekleme")]
        self.assertIn("canliDurdur(", govde)
        yenile = k[k.index("private fun canliYenile"):k.index("private fun canliDurdur")]
        self.assertIn("kalanBekleme()", yenile)
        self.assertIn("SAATLIK_SINIR_ACIK", yenile)
        self.assertIn("canliBitis", k[k.index("private fun canliKontrol"):k.index("private fun canliYenile")])
        self.assertIn("TaramaServisi.baslat", k[k.index("private fun canliBaslat"):k.index("private fun canliKontrol")])
        self.assertIn("listOf(1, 2, 4, 6)", k)
        self.assertIn("PARTIAL_WAKE_LOCK", k)  # ekran değil, yalnızca işlemci; süre sonunda bırakılır
        self.assertIn("acquire(canliBitis", k)
        self.assertIn("it.release()", k[k.index("private fun canliDurdur"):])
        self.assertIsNone(re.search(r"setUserAgentString|userAgentString\s*=", k))

    def test_kopru(self):
        a = self.oku("AnaActivity.kt")
        self.assertIn('"canli_adresi"', a)
        g = a[a.index("fun canliAc"):]
        self.assertIn('u.scheme == "https"', g[:500])


if __name__ == "__main__":
    unittest.main()
