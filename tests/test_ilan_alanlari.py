"""İlanın özellik tablosu, sessizce yok sayılan sözler ve seri adı yazım hatası (K-91)."""

import unittest

from ikinciel import alanlar, denetim, ozellik, teklif, yazilis
from tests.test_denetim_270 import DJI, TEL, ilan, tara

TABLO = ("{metin}\nİlan Tarihi 03 Ekim 2026 İlan No 1343767942 Marka Apple Model iPhone 17 Pro Max Renk Turuncu "
         "Alındığı Yer {yer} Garanti {garanti} Kimden Durumu İkinci El Takas {takas}")


def tablolu(metin="Temiz telefon", yer="Yurt içi", garanti="Garantisi Yok", takas="Evet", baslik="iPhone 17 Pro Max"):
    return ilan(baslik, 60000, aciklama=TABLO.format(metin=metin, yer=yer, garanti=garanti, takas=takas))


def var(i, ad):
    return ozellik.ilan_ozellikleri(i, (ad,)) == [ad]


class IlanTablosu(unittest.TestCase):
    def test_ayirma(self):
        serbest, tablo = alanlar.ayir(tablolu()["aciklama"])
        self.assertEqual(serbest.strip(), "temiz telefon")
        self.assertEqual(dict(tablo)["garanti"], "garantisi yok")
        self.assertEqual(dict(tablo)["kimden"], "")
        self.assertEqual(alanlar.ayir("tablosuz açıklama"), ("tablosuz aciklama", ()))

    def test_garanti_degerinden_okunur(self):
        self.assertFalse(var(tablolu(), "garantili"))
        for g in ("Var", "İthalatçı Garantili", "Distribütör Garantili"):
            self.assertTrue(var(tablolu(garanti=g), "garantili"), g)
        self.assertFalse(var(tablolu(garanti=""), "garantili"))
        # Dükkânın her ilana yazdığı söz tablodaki "Garantisi Yok"un önüne geçmez
        self.assertFalse(var(tablolu("Cihazlarımız mağaza garantilidir"), "garantili"))

    def test_takas_ve_alindigi_yer(self):
        self.assertTrue(var(tablolu(), "takaslı"))
        self.assertFalse(var(tablolu("Nakit veya takas imkanı", takas="Hayır"), "takaslı"))
        self.assertTrue(var(tablolu(), "yurt içi"))
        self.assertFalse(var(tablolu(), "yurt dışı"))
        self.assertTrue(var(tablolu(yer="Yurt dışı"), "yurt dışı"))
        self.assertFalse(var(tablolu(baslik="iPhone 17 Pro Max YD"), "yurt içi"))

    def test_metindeki_olumsuzluk(self):
        for ad, soz in (("faturalı", "faturası mevcut değil"), ("kutulu", "kutusu mevcut değil"), ("kutulu", "kutusu yok"),
                        ("garantili", "kutu fatura garantisi mevcut değil"), ("garantili", "garanti süresi bulunmamaktadır"),
                        ("kumandalı", "kumanda yok"), ("çantalı", "çantası yok")):
            self.assertFalse(var(ilan("Sony A7 III", 40000, aciklama=soz), ad), soz)
        for ad, soz in (("faturalı", "kutu fatura mevcut"), ("kutulu", "kutu fatura mevcut"), ("garantili", "1 yıl garantisi var")):
            self.assertTrue(var(ilan("Sony A7 III", 40000, aciklama=soz), ad), soz)

    def test_oneri_maddesiyle_celismez(self):
        """Gerçek taramalarda "garantili" sayılan hiçbir ilanın kartında "Garantisi yok" yazmaz."""
        from tests.test_dogruluk import dogruluk
        for dosya in (TEL, "sony_yedek_8.json", DJI):
            for i in dogruluk._ilanlar(dosya):
                if var(i, "garantili"):
                    g = teklif._garanti(teklif._katla(f"{i['baslik']}\n{i.get('aciklama') or ''}"))
                    self.assertTrue(g and g[0] > 0, i["baslik"])
        s = tara(TEL, "iphone 17 pro max garantili")
        self.assertFalse(s["oneri"]["id"].endswith("2033d4f2f8"))
        self.assertEqual(s["ozellik_yok"], [])


class SessizSozler(unittest.TestCase):
    def test_yurt_ici_ve_disi(self):
        ic, dis = tara(TEL, "iphone 17 pro max yurt içi"), tara(TEL, "iphone 17 pro max yurt dışı")
        self.assertNotEqual(ic["oneri"]["id"], dis["oneri"]["id"])
        self.assertEqual((ic["ozellik_yok"], dis["ozellik_yok"]), ([], []))
        self.assertEqual(dis["oneri"]["grup"], "kayitsiz")
        self.assertNotIn("kayitsiz", [n.get("kod") for n in denetim.oz_denetim(dis, {}, None)])
        # Olağan aramada yurt dışı cihaz yine önerilmez (K-50)
        self.assertEqual(tara(TEL, "iphone 17 pro max")["oneri"]["grup"], "tek")

    def test_cift_sim(self):
        s = tara(TEL, "iphone 17 pro max çift sim")
        self.assertTrue(s["oneri"]["id"].endswith("7de1ef7abb"))
        self.assertFalse(var(ilan("iPhone 17 Pro Max", 1, aciklama="1 fiziki 1 e sim"), "çift sim"))
        self.assertFalse(var(ilan("iPhone 17 Pro Max", 1, aciklama="çift fiziki sim modellerimiz mevcut"), "çift sim"))
        self.assertFalse(var(ilan("iPhone 17 Pro Max Çift E-SIM", 1), "çift sim"))

    def test_taninmayan_soz_soylenir(self):
        s = tara(TEL, "iphone 17 pro max zzz")
        self.assertEqual(s["ozellik_yok"], ["zzz"])
        self.assertIn("ozellik_yok", [n.get("kod") for n in denetim.oz_denetim(s, {}, None)])
        self.assertIn("değişensiz", teklif._katla(tara(TEL, "iphone 17 pro max değişensiz")["oneri"]["baslik"]).replace("degisensiz", "değişensiz"))

    def test_modelin_parcasi_ayrilmaz(self):
        for q in ("iphone 17 air", "xiaomi 14t pro 5g", "samsung a55 8/256", "iphone se 2022", "iphone 17 pro max kılıf",
                  "iphone 17 pro max turuncu", "iphone 15 5g", "redmi note 13 pro plus"):
            self.assertEqual(teklif.aramayi_coz(q)[0], (), q)
        self.assertEqual(teklif.aramayi_coz("sony a7 iii tr")[0], ())
        self.assertEqual(teklif.aramayi_coz("iphone 17 pro max türkiye garantili")[0], ("yurt içi", "garantili"))


class Kucukler(unittest.TestCase):
    def test_kumandali(self):
        self.assertTrue(tara(DJI, "dji neo 2 rc2 kumandalı")["oneri"]["id"].endswith("7fd9258ef4"))
        self.assertIn("kumandal", teklif._katla(tara(DJI, "dji neo 2 kumandalı")["oneri"]["baslik"]))
        self.assertEqual(ozellik.ozellik_ayir("wltoys 144001 uzaktan kumandalı araba")[0], ())

    def test_seri_adi_yazim_hatasi(self):
        self.assertTrue(tara(DJI, "dji osmo action 3 adventure combo")["oneri"]["id"].endswith("806e2353a0"))
        self.assertEqual(yazilis.seri_duzelt("dji osmo aciton 3", ["action", "3"]), "dji osmo action 3")
        self.assertEqual(yazilis.seri_duzelt("rocket 3", ["pocket", "3"]), "rocket 3")
        self.assertEqual(yazilis.seri_duzelt("dji action 4 fraction 3", ["action"]), "dji action 4 fraction 3")


if __name__ == "__main__":
    unittest.main()
