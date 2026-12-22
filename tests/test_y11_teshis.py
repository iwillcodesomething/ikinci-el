"""Yol haritası V11 (1.19.0, K-71): teşhis dosyası ve motor hatalarının kaydı.

Teşhis dosyası sorun bildirmek içindir: ilan başlığı, açıklaması, ilan adresi, satıcı bilgisi, telefon, e-posta ve
HTML parçası taşımamalı; motor hataları türü ve yeriyle görünmeli."""

import json
import os
import tempfile
import unittest
from unittest import mock

from ikinciel import denetim, uygulama

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")
TELEFON = "0532 123 45 67"
EPOSTA = "satici.ornek@ornekposta.com"
GIZLI_BASLIK = "Sony A7C gövde tertemiz kutulu faturalı Kadıköy elden"
GIZLI_ACIKLAMA = "Makine çok az kullanıldı, deklanşör 4.200, beni arayın " + TELEFON


class TeshisTest(unittest.TestCase):
    def setUp(self):
        self.dizin = tempfile.mkdtemp()
        uygulama.baslat(self.dizin)
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        depo = uygulama._depo()
        try:
            for i in self.ilanlar[:120]:
                depo.kaydet(dict(i))
            ozel = dict(self.ilanlar[0], id="sahibinden:999000111", baslik=GIZLI_BASLIK, aciklama=GIZLI_ACIKLAMA,
                        url="https://www.sahibinden.com/ilan/elektronik-sony-a7c-govde-tertemiz-999000111/detay")
            depo.kaydet(ozel)
        finally:
            depo.kapat()
        uygulama._aramayi_kaydet("A7C")
        uygulama.izleme_ayarla("A7C", "12")
        # tarayıcı olayı ve ayrıştırma uyarısı: ilan adresi, ilan metni ve HTML parçası taşır
        uygulama.olay_kaydet("engel", f"doğrulama sayfası, iletişim {EPOSTA}",
                             "https://www.sahibinden.com/ilan/elektronik-sony-a7c-govde-tertemiz-999000111/detay")
        html = f'<html><body><div class="classifiedDescription">{GIZLI_ACIKLAMA}</div>' \
               f'<h1 class="classifiedTitle">{GIZLI_BASLIK}</h1></body></html>'
        denetim.ayristirma_uyarisi(self.dizin, "ilan", "https://www.sahibinden.com/ilan/foo-bar-999000111/detay",
                                   "açıklama bulunamadı", html, ipucu=GIZLI_BASLIK)

    def _olustur(self, cihaz=None):
        r = json.loads(uygulama.teshis_dosyasi(json.dumps(cihaz or {"model": "SM-S936B", "sdk": 35})))
        with open(r["dosyalar"][0], encoding="utf-8") as f:
            metin = f.read()
        return r, json.loads(metin), metin

    def test_dosya_denetimden_gecer_ve_ilan_metni_yok(self):
        r, veri, metin = self._olustur()
        self.assertEqual(r["denetim"], "geçti")
        self.assertEqual(veri["denetim"]["sonuc"], "geçti")
        self.assertEqual(denetim.teshis_denetle(veri, [GIZLI_BASLIK, GIZLI_ACIKLAMA[:40]]), [])
        for yasak in (GIZLI_BASLIK, GIZLI_ACIKLAMA[:30], TELEFON, EPOSTA, "999000111", 'classifiedDescription">',
                      "tertemiz"):
            self.assertNotIn(yasak, metin, yasak)
        for i in self.ilanlar[:120]:  # depodaki hiçbir ilanın başlığı geçmez
            if len(i.get("baslik") or "") >= 15:
                self.assertNotIn(i["baslik"], metin)
        self.assertNotIn("/ilan/elektronik", metin)

    def test_icerik_sorun_cozmeye_yeter(self):
        _, veri, _ = self._olustur()
        self.assertEqual(veri["uygulama_surumu"], uygulama.__dict__.get("__version__") or veri["uygulama_surumu"])
        self.assertEqual(veri["cihaz"]["model"], "SM-S936B")
        self.assertEqual(veri["kayit"]["ilanlar"], 121)
        self.assertEqual(veri["izlemeler"][0]["saat"], 12)
        a = veri["aramalar"][0]
        self.assertEqual(a["sorgu"], "A7C")
        self.assertIn("oz_denetim", a)
        self.assertTrue(a["oneri"]["puan"])
        self.assertEqual(veri["olaylar"][0]["tur"], "engel")
        self.assertEqual(veri["olaylar"][0]["yer"], "www.sahibinden.com/ilan/…")
        u = veri["ayristirma_uyarilari"][0]
        self.assertEqual(u["neden"], "açıklama bulunamadı")
        self.assertIn("classifiedDescription×1", u["siniflar"])
        self.assertNotIn("parca", u)

    def test_motor_hatasi_turu_ve_yeriyle_kaydedilir(self):
        with mock.patch.object(uygulama, "karsilastir", side_effect=ValueError("ilan metni: " + GIZLI_BASLIK)):
            for _ in range(2):
                with self.assertRaises(ValueError):
                    uygulama.guvenli("karsilastir", "[]", "A7C")
        _, veri, metin = self._olustur()
        self.assertNotIn(GIZLI_BASLIK, metin)  # hata mesajı yazılmaz
        h = veri["hatalar"][0]
        self.assertEqual(h["islev"], "karsilastir")
        self.assertEqual(h["adet"], 2)
        self.assertEqual(h["tur"], "ValueError")
        self.assertTrue(any(y.startswith("uygulama.py:") for y in h["yer"]))

    def test_guvenli_basarili_cagri_ve_bilinmeyen_islev(self):
        self.assertEqual(uygulama.guvenli("ilan_sayisi"), 121)
        for ad in ("_depo", "guvenli", "yok_boyle"):
            with self.assertRaises(AttributeError):
                uygulama.guvenli(ad)

    def test_temizle_ve_denetle(self):
        kirli = {"parca": "<div>x</div>", "olay": {"mesaj": "ara " + TELEFON,
                                                    "yer": "https://www.sahibinden.com/ilan/a-b-c-123/detay"},
                 "uzun": "a" * 900}
        self.assertTrue(denetim.teshis_denetle(kirli))
        temiz = denetim.teshis_temizle(kirli)
        self.assertNotIn("parca", temiz)
        self.assertEqual(denetim.teshis_denetle(temiz), [])
        self.assertIn("[gizlendi]", temiz["olay"]["mesaj"])
        self.assertTrue(denetim.teshis_denetle({"x": "foo " + GIZLI_BASLIK}, [GIZLI_BASLIK]))


if __name__ == "__main__":
    unittest.main()
