"""Ekrem'in altıncı gerçek testi (1.4.1, 2026-12-20 14:02): 5 liste + 43 detay, ama 1-3. ve 4-5. sayfalar aynıydı
(site sayfa parametresini uygulamadı, 85 yerine 66 ilan görüldü). K-46: tekrar eden sayfa sayfalama hatasıdır,
sıralama uygulanmıyorsa erken durma kapanır, öneri ancak bütün ilanlar görüldüyse kesin sayılır."""

import json
import os
import tempfile
import unittest

from ikinciel import aktarim, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "a7c_disa_aktarim_6.json")
ARAMA = "https://www.sahibinden.com/arama?query_text=A7C&pagingSize=50&sorting=price_asc"


def liste(numaralar, fiyat=lambda n: 30000 + n * 100, toplam=83, sonraki=None):
    satirlar = "".join(
        f'<tr class="searchResultsItem" data-id="{n}"><td class="searchResultsTitleValue">'
        f'<a class="classifiedTitle" href="/ilan/elektronik-fotograf-makinesi-sony-a7c-body-{n}/detay">Sony A7C Body</a></td>'
        f'<td class="searchResultsPriceValue"><div>{int(fiyat(n)):,} TL</div></td></tr>'.replace(",", ".")
        for n in numaralar)
    alt = f'<div class="pageNavTable"><a href="{sonraki}" title="Sonraki">Sonraki</a></div>' if sonraki else ""
    return (f'<html><body><div class="result-text">"A7C" aramanızda <span>{toplam} ilan</span> bulundu</div>'
            f'<table id="searchResultsTable"><tbody>{satirlar}</tbody></table>{alt}</body></html>')


class A7CAltinciTest(unittest.TestCase):
    def setUp(self):
        uygulama.baslat(tempfile.mkdtemp())

    def test_disa_aktarim_yeniden_puanlanir(self):
        with open(YOL, encoding="utf-8") as f:
            veri = json.load(f)
        s = aktarim.yeniden_puanla(veri)["sonuc"]
        self.assertEqual(s["oneri"]["fiyat"], 38500)
        # Telefondaki sayfa özetleri: 1-3 ve 4-5 aynı; eski sürüm bunu "Liste sayfaları bitti" saydı
        sayfalar = veri["tarama"]["sayfalar"]
        self.assertEqual(sayfalar[0], sayfalar[2])
        self.assertEqual(sayfalar[3], sayfalar[4])

    def test_site_toplami_okunur(self):
        self.assertEqual(uygulama._site_toplam(liste(range(1000001, 1000006))), 83)
        self.assertEqual(uygulama._site_toplam('<span class="x">1.204 ilan</span>'), 1204)

    def test_tekrar_eden_sayfa_sayfalama_hatasidir(self):
        ilk = list(range(1000001, 1000051))
        s2 = ARAMA + "&pagingOffset=50"
        r = json.loads(uygulama.sayfa_oku(liste(ilk, sonraki=s2), ARAMA))
        self.assertIn("pagingOffset=50", r["sonraki_sayfa"])
        # Aynı sayfanın yeniden okunması (yükleme/kaydırma) tekrar sayılmaz
        r = json.loads(uygulama.sayfa_oku(liste(ilk, sonraki=s2), ARAMA))
        self.assertNotIn("Sayfalama çalışmadı", r["mesaj"])
        self.assertEqual(uygulama.tarama_istatistigi("A7C")["liste_istegi"], 1)
        # İkinci sayfa adresi birinciyle aynı ilanları gösterdi
        r = json.loads(uygulama.sayfa_oku(liste(ilk, sonraki=ARAMA + "&pagingOffset=100"), s2))
        self.assertIsNone(r["sonraki_sayfa"])
        self.assertIn("Sayfalama çalışmadı", r["mesaj"])
        ist = uygulama.tarama_istatistigi("A7C")
        self.assertTrue(ist["sayfalama_hatasi"])
        self.assertEqual(ist["site_toplam"], 83)
        s = uygulama._olasi_duzelt({"sorgu": "A7C", "liste": [], "olasi_birinci_okunmadi": []})
        self.assertIn("83 ilan var, 50 tanesi görüldü", s["kesin_degil"])

    def test_tum_ilanlar_gorulunce_kesin(self):
        r = json.loads(uygulama.sayfa_oku(liste(range(1000001, 1000051), toplam=60), ARAMA))
        r = json.loads(uygulama.sayfa_oku(liste(range(1000051, 1000061), toplam=60, fiyat=lambda n: 40000),
                                          ARAMA + "&pagingOffset=50"))
        s = uygulama._olasi_duzelt({"sorgu": "A7C", "liste": [], "olasi_birinci_okunmadi": []})
        self.assertNotIn("kesin_degil", s)
        self.assertEqual(s["gorulen_ilan"], 60)

    def test_siralama_uygulanmazsa_erken_durma_kapanir(self):
        karisik = lambda n: 60000 - (n % 7) * 3000  # noqa: E731  (sayfa içinde artmayan fiyatlar)
        self.assertTrue(uygulama._siralama_uygulanmadi(
            "A7C", json.loads(json.dumps([{"baslik": "Sony A7C Body", "fiyat_ham": f"{karisik(n)} TL"}
                                          for n in range(20)]))))
        artan = [{"baslik": "Sony A7C Body", "fiyat_ham": f"{30000 + n * 500} TL"} for n in range(20)]
        self.assertFalse(uygulama._siralama_uygulanmadi("A7C", artan))

    def test_aday_fiyatlari_monitor_standini_saymaz(self):
        hamlar = [{"baslik": "Sony A7C Body", "fiyat_ham": f"{38000 + n * 1000} TL",
                   "url": f"https://www.sahibinden.com/ilan/elektronik-fotograf-makinesi-sony-a7c-body-{n}/detay"}
                  for n in range(8)]
        hamlar.append({"baslik": "Sony A7C monitör standı", "fiyat_ham": "2.350 TL",
                       "url": "https://www.sahibinden.com/ilan/elektronik-bilgisayar-sony-a7c-monitor-standi-9/detay"})
        self.assertNotIn(2350.0, uygulama._aday_fiyatlari("A7C", hamlar))


if __name__ == "__main__":
    unittest.main()
