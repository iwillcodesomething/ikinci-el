"""Yol haritası V16 (1.24.0, K-76): kopya ve stok fotoğraf, ek ağ isteği olmadan."""

import json
import os
import tempfile
import unittest

from ikinciel import foto, sayfa, supheli, teklif
from ikinciel.depo import Depo

CDN = "https://i0.shbdn.com/photos/12/34/56/"


def ilan(n, fiyat, gorsel, baslik="Sony A7C body temiz", aciklama="Az kullanıldı, kutulu."):
    return {"id": f"sahibinden:{n}", "kaynak": "sahibinden", "para_birimi": "TRY", "baslik": baslik, "fiyat": fiyat,
            "aciklama": aciklama, "gorseller": gorsel, "url": f"https://www.sahibinden.com/ilan/{n}"}


class FotoKimligiTest(unittest.TestCase):
    def test_boyutlar_ayni_kimlik_yer_tutucu_yok(self):
        a = foto.foto_kimligi(CDN + "thmb_1122334455abcd.jpg")
        b = foto.foto_kimligi("https://i1.shbdn.com/photos/12/34/56/x5_1122334455abcd.jpg")
        c = foto.foto_kimligi(CDN + "big_1122334455abcd.jpg")
        self.assertTrue(a)
        self.assertEqual(a, b)
        self.assertEqual(a, c)
        self.assertNotEqual(a, foto.foto_kimligi(CDN + "thmb_9988776655ffee.jpg"))
        for yok in ("https://s0.shbdn.com/assets/placeholder_ilan.png", "data:image/gif;base64,R0lGOD",
                    "https://www.sahibinden.com/assets/logo-sahibinden.png", CDN + "1.jpg", "/goreli/yol.jpg",
                    "https://ornek.test/sayfa.html"):
            self.assertIsNone(foto.foto_kimligi(yok), yok)

    def test_liste_sayfasindan_kucuk_resimler(self):
        html = """<html><body><table><tbody>
        <tr class="searchResultsItem"><td><a href="/ilan/sony-a7c-1"><img src="data:image/gif;base64,AAA"
          data-src="https://i0.shbdn.com/photos/12/34/56/thmb_1122334455abcd.jpg"></a></td>
          <td class="searchResultsTitleValue"><a href="/ilan/sony-a7c-1">Sony A7C body temiz</a></td>
          <td class="searchResultsPriceValue">38.500 TL</td></tr>
        <tr class="searchResultsItem"><td><a href="/ilan/sony-a7c-2"><img src="https://s0.shbdn.com/assets/placeholder_ilan.png"></a></td>
          <td class="searchResultsTitleValue"><a href="/ilan/sony-a7c-2">Sony A7C kit lens</a></td>
          <td class="searchResultsPriceValue">45.000 TL</td></tr>
        </tbody></table></body></html>"""
        k = {x["baslik"]: x for x in sayfa.kartlar(html, "https://www.sahibinden.com/arama")}
        self.assertEqual(k["Sony A7C body temiz"]["gorseller"], [CDN + "thmb_1122334455abcd.jpg"])
        self.assertEqual(k["Sony A7C kit lens"]["gorseller"], [])


class KopyaFotoTest(unittest.TestCase):
    def test_farkli_fiyatli_iki_ilanda_isaretlenir(self):
        v = [ilan(1, 38000, [CDN + "thmb_1122334455abcd.jpg"]),
             ilan(2, 31000, ["https://i2.shbdn.com/photos/12/34/56/x5_1122334455abcd.jpg"], baslik="Sony A7C acil"),
             ilan(3, 40000, [CDN + "thmb_9988776655ffee.jpg"])]
        h = supheli.kopya_haritasi(v)
        self.assertEqual(set(h), {"sahibinden:1", "sahibinden:2"})
        self.assertIn("Aynı fotoğraf 1 başka ilanda", h["sahibinden:2"][0]["gerekce"])
        self.assertEqual(h["sahibinden:2"][0]["puan"], 20)

    def test_magaza_ve_yeniden_acilan_sayilmaz(self):
        magaza = "Mağazamızda garantili, Kimden: Mağazadan"
        v = [ilan(1, 38000, [CDN + "thmb_1122334455abcd.jpg"], aciklama=magaza),
             ilan(2, 41000, [CDN + "big_1122334455abcd.jpg"], baslik="Sony A7C gövde", aciklama=magaza),
             ilan(3, 39000, [CDN + "thmb_5566778899aabb.jpg"]),
             ilan(4, 39200, [CDN + "x5_5566778899aabb.jpg"])]  # aynı başlık, fiyat ±%2: yeniden açılmış
        self.assertEqual(supheli.kopya_haritasi(v), {})

    def test_uc_ilanda_stok(self):
        v = [ilan(n, 30000 + 2000 * n, [CDN + "thmb_1122334455abcd.jpg"], baslik=f"Sony A7C {n}") for n in range(3)]
        h = supheli.kopya_haritasi(v)
        self.assertEqual(h["sahibinden:0"][0]["puan"], 25)
        self.assertIn("stok", h["sahibinden:0"][0]["gerekce"])

    def test_teklifte_guven_nedeni(self):
        v = [ilan(1, 38000, [CDN + "thmb_1122334455abcd.jpg"]),
             ilan(2, 31000, [CDN + "x5_1122334455abcd.jpg"], baslik="Sony A7C acil satılık")] + \
            [ilan(10 + n, 38000 + 500 * n, [CDN + f"thmb_{n}0a1b2c3d4e5f.jpg"], baslik=f"Sony A7C body {n}") for n in range(4)]
        s = teklif.degerlendir(v, "sony a7c")
        k2 = next(k for k in s["liste"] if k["id"] == "sahibinden:2")
        self.assertTrue(any("Aynı fotoğraf" in n for n in k2["guven"]["nedenler"]))
        # aynı ilan, kopya fotoğraf olmadan daha yüksek puan alır
        v[1] = dict(v[1], gorseller=[CDN + "thmb_7777777777aaaa.jpg"])
        k2_temiz = next(k for k in teklif.degerlendir(v, "sony a7c")["liste"] if k["id"] == "sahibinden:2")
        self.assertLess(k2["puan"], k2_temiz["puan"])

    def test_depo_fotograflari_birlestirir(self):
        d = Depo(os.path.join(tempfile.mkdtemp(), "ilanlar.db"))
        try:
            d.kaydet(ilan(1, 38000, [CDN + "thmb_1122334455abcd.jpg"]))
            d.kaydet(ilan(1, 38000, [CDN + "big_1122334455abcd.jpg"]))
            g = d.ilanlar()[0]["gorseller"]
        finally:
            d.kapat()
        g = json.loads(g) if isinstance(g, str) else g
        self.assertEqual(g, [CDN + "big_1122334455abcd.jpg", CDN + "thmb_1122334455abcd.jpg"])


if __name__ == "__main__":
    unittest.main()
