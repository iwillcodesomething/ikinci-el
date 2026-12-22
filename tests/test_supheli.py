import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from ikinciel import supheli
from ikinciel.cli import main
from ikinciel.foto import dhash, hamming, pillow_var


def ilan(n, **k):
    d = {"id": f"i{n}", "baslik": "Galaxy S25+ 256GB", "aciklama": "Temiz, faturalı.", "fiyat": 40000.0,
         "gorseller": []}
    d.update(k)
    return d


class KuralTesti(unittest.TestCase):
    def test_temiz_ilan_dusuk(self):
        s = supheli.degerlendir(ilan(1))
        self.assertEqual((s["skor"], s["seviye"]), (0, "düşük"))

    def test_kalip_ifadeler(self):
        s = supheli.degerlendir(ilan(1, aciklama="Yurt dışındayım, kapora gönderin, IBAN veririm."))
        kurallar = [b["kural"] for b in s["bulgular"]]
        self.assertEqual(kurallar.count("kalip"), 3)
        self.assertEqual(s["seviye"], "yüksek")

    def test_celiskiler(self):
        s = supheli.degerlendir(ilan(1, baslik="Galaxy S25+ 256GB sıfır",
                                     aciklama="Aslında 128 GB, ekran kırık. iPhone 13 ile takas olur."))
        metin = " ".join(b["gerekce"] for b in s["bulgular"])
        self.assertIn("256 GB", metin)
        self.assertIn("hasar", metin)
        self.assertIn("model farklı", metin)

    def test_araba_yil_celiskisi(self):
        s = supheli.degerlendir(ilan(1, baslik="2018 Renault Clio", aciklama="2015 model, 120.000 km", km=120000))
        self.assertTrue(any("2018" in b["gerekce"] for b in s["bulgular"]))

    def test_aykiri_fiyat(self):
        s = supheli.degerlendir(ilan(1, aykiri="dusuk", indirim=0.5))
        self.assertEqual(s["skor"], 40)

    def test_ayni_foto_adresi(self):
        # V16 (K-76): aynı başlık ve fiyatlı ilan yeniden açılmış sayılır, fotoğraf adı kimlik olacak kadar özgül olmalı
        url = "https://ornek.test/photos/a1b2c3d4e5.jpg"
        veri = [ilan(i, gorseller=[url], fiyat=40000.0 + 3000 * i) for i in range(3)] + \
            [ilan(9, gorseller=["https://ornek.test/photos/f6g7h8i9j0.jpg"])]
        h = supheli.kopya_haritasi(veri)
        self.assertEqual(set(h), {"i0", "i1", "i2"})
        self.assertIn("stok", h["i0"][0]["gerekce"])


@unittest.skipUnless(pillow_var(), "Pillow yok")
class FotoTesti(unittest.TestCase):
    def _resim(self, yol, kaydir=0, ters=False):
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (200, 150), "white")
        d = ImageDraw.Draw(img)
        for i in range(0, 200, 25):
            d.rectangle([i + kaydir, 20, i + 12 + kaydir, 130], fill=(i, 50, 200 - i // 2))
        d.ellipse([60, 40, 140, 110], fill="black")
        if ters:
            img = img.transpose(Image.FLIP_LEFT_RIGHT).rotate(90, expand=True)
        img.save(yol, quality=70 if yol.endswith(".jpg") else None)

    def test_dhash_benzer_ve_farkli(self):
        d = tempfile.mkdtemp()
        a, b, c = (os.path.join(d, x) for x in ("a.png", "b.jpg", "c.png"))
        self._resim(a)
        self._resim(b)  # aynı görüntü, farklı biçim ve sıkıştırma
        self._resim(c, ters=True)
        self.assertLessEqual(hamming(dhash(a), dhash(b)), supheli.FOTO_ESIGI)
        self.assertGreater(hamming(dhash(a), dhash(c)), supheli.FOTO_ESIGI)

    def test_kayitli_sayfadaki_yerel_fotolar(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "ilan_files"))
        self._resim(os.path.join(d, "ilan_files", "foto 1.png"))
        for n, ad in ((1, "a.html"), (2, "b.html")):
            with open(os.path.join(d, ad), "w", encoding="utf-8") as f:
                f.write('<html><head><script type="application/ld+json">{"@type":"Product","name":"Galaxy S25+ 256GB '
                        f'ilan {n}","url":"https://ornek.test/{n}","image":"ilan_files/foto%201.png",'
                        '"offers":{"price":"40000","priceCurrency":"TRY"}}</script></head></html>')
        db = os.path.join(d, "t.db")
        buf = io.StringIO()
        with redirect_stdout(buf):
            main(["--db", db, "ekle", os.path.join(d, "a.html"), "--kaynak", "letgo"])
            kod = main(["--db", db, "incele", os.path.join(d, "b.html"), "--kaynak", "dolap"])
        self.assertEqual(kod, 0)
        self.assertIn("çok benziyor", buf.getvalue())


class InceleTesti(unittest.TestCase):
    def test_incele_metin(self):
        db = os.path.join(tempfile.mkdtemp(), "t.db")
        metin = "Galaxy S25+ 512GB yeni gibi\n30.000 TL\n256 GB, ekran kırık. Kapora ile kargo ile gönderirim.\n"
        buf = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(metin)), redirect_stdout(buf):
            kod = main(["--db", db, "incele", "--metin"])
        self.assertEqual(kod, 0)
        self.assertIn("Şüphe: **yüksek**", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
