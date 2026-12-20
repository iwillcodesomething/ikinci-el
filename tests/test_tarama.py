"""K-49: aynı gün ikinci tarama, sayfalama döngü önleme ve yeni tarama sınırı."""

import json
import sys
import os
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_a7c_regresyon_6 import ARAMA, liste  # noqa: E402

from ikinciel import uygulama  # noqa: E402


class IkinciTaramaTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())

    def test_ikinci_taramada_sayfalar_yeniden_okunur(self):
        s1 = list(range(2000001, 2000051))
        s2 = list(range(2000051, 2000101))
        r = json.loads(uygulama.sayfa_oku(liste(s1, toplam=100), ARAMA))
        self.assertIn("pagingOffset=50", r["sonraki_sayfa"])
        uygulama.sayfa_oku(liste(s2, toplam=100), ARAMA + "&pagingOffset=50")
        # Yeni tarama (Otomatik gez ilk sayfadan): ilanlar zaten kayıtlı ve sayfalar bugün açıldı, yine de devam eder
        self.assertTrue(json.loads(uygulama.yeni_tarama(ARAMA))["sifirlandi"])
        r = json.loads(uygulama.sayfa_oku(liste(s1, toplam=100), ARAMA))
        self.assertIn("pagingOffset=50", r["sonraki_sayfa"])
        self.assertEqual(r["detaylar"], [])

    def test_ayni_taramada_okunan_sayfaya_donulmez(self):
        s1 = list(range(3000001, 3000051))
        uygulama.sayfa_oku(liste(s1, toplam=100), ARAMA)
        sonraki = ARAMA + "&pagingOffset=50"
        uygulama.sayfa_oku(liste(list(range(3000051, 3000101)), toplam=100, sonraki=ARAMA), sonraki)
        # site "sonraki" olarak ilk sayfayı gösterse bile o sayfa bu taramada okundu: yeniden açılmaz
        r = json.loads(uygulama.sayfa_oku(liste(list(range(3000051, 3000101)), toplam=100, sonraki=ARAMA), sonraki))
        self.assertIsNone(r["sonraki_sayfa"])

    def test_ortadan_baslayan_otomatik_gezme_sifirlamaz(self):
        self.assertFalse(json.loads(uygulama.yeni_tarama(ARAMA + "&pagingOffset=100"))["sifirlandi"])


if __name__ == "__main__":
    unittest.main()


class DenetimHatalariTest(unittest.TestCase):
    """K-49 öz denetimde bulunan hatalar."""

    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())

    def test_bos_sorgu_yedek_ve_disa_aktarim_calisir(self):
        uygulama.sayfa_oku(liste(list(range(4000001, 4000011)), toplam=10), ARAMA)
        self.assertTrue(json.loads(uygulama.yedek_metni())["kayitlar"])  # eskiden IndexError: yedek hiç yazılmıyordu
        self.assertEqual(json.loads(uygulama.disa_aktar(""))["kayit"], 10)

    def test_yeniden_okuma_ikinci_deneme_sayilmaz(self):
        from ikinciel.depo import Depo
        d = Depo(uygulama._AYAR["db"])
        try:
            u = "https://www.sahibinden.com/ilan/x-1234567/detay"
            d.ziyaret_et(u, "2026-12-20T10:00:00+00:00")
            d.ziyaret_et(u, "2026-12-20T10:00:30+00:00")  # kaydırma ile yeniden okuma
            self.assertEqual(d.ziyaret_sayilari()[u], 1)
            d.ziyaret_et(u, "2026-12-20T11:00:00+00:00")  # gerçekten yeniden açıldı
            self.assertEqual(d.ziyaret_sayilari()[u], 2)
        finally:
            d.kapat()

    def test_supheli_yanlis_alarmlar(self):
        from ikinciel import supheli
        self.assertEqual(supheli.sablon_kurallari({"baslik": "iPhone 15 128GB 6.1 inç garantisi var"}), [])
        self.assertEqual(supheli.sablon_kurallari({"baslik": "Lenovo 15.6 inç SSD var temiz"}), [])
        self.assertTrue(supheli.sablon_kurallari({"baslik": "3 İnç Var Acele edin! 24 - 25 MP Fırsat"}))
        k = supheli.kalip_kurallari({"baslik": "iPhone 13", "aciklama": "Muadil ekran takıldı."})
        self.assertFalse(any("taklit" in b["gerekce"] for b in k))
        k = supheli.kalip_kurallari({"baslik": "AirPods Pro", "aciklama": "Muadil ürün, A kalite."})
        self.assertTrue(any("taklit" in b["gerekce"] for b in k))
