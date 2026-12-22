"""Yol haritası V12 (1.20.0, K-72): skill (CLI) ile uygulama aynı fikstürde aynı sonucu verir."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from ikinciel import cli, uygulama
from ikinciel.depo import Depo

YOL = os.path.join(os.path.dirname(__file__), "fixtures", "sony_yedek_8.json")


def _cli(*arg) -> str:
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        kod = cli.main(list(arg))
    assert kod == 0, cikti.getvalue()
    return cikti.getvalue()


class CliEsitlemeTest(unittest.TestCase):
    def setUp(self):
        self.dizin = tempfile.mkdtemp()
        self.db = os.path.join(self.dizin, "ilanlar.db")
        with open(YOL, encoding="utf-8") as f:
            self.ilanlar = json.load(f)["ilanlar"]
        d = Depo(self.db)
        try:
            for i in self.ilanlar:
                d.kaydet(dict(i))
        finally:
            d.kapat()

    def _uygulama(self, sorgu):
        uygulama.baslat(self.dizin)
        return json.loads(uygulama.sonuc(sorgu))

    def test_en_iyi_ayni_oneri_puan_teklif_guven(self):
        for sorgu in ("A7C", "a7 iii", "a6400"):
            app = self._uygulama(sorgu)
            kom = json.loads(_cli("--db", self.db, "en-iyi", sorgu, "--json", "--tam"))
            a, k = app["sonuc"], kom["sonuc"]
            self.assertTrue(a["oneri"], sorgu)
            for alan in ("id", "puan", "fiyat", "teklif_araligi", "guven", "grup"):
                self.assertEqual(a["oneri"].get(alan), k["oneri"].get(alan), f"{sorgu} {alan}")
            self.assertEqual([x["id"] for x in a["liste"][:20]], [x["id"] for x in k["liste"][:20]], sorgu)
            self.assertEqual(a.get("kesin_degil"), k.get("kesin_degil"))
            self.assertEqual([d["kod"] for d in app["denetim"]], [d["kod"] for d in kom["denetim"]])
            # --tam olmadan yalnızca puanlama sonucu (eski çıktı biçimi)
            yalin = json.loads(_cli("--db", self.db, "en-iyi", sorgu, "--json"))
            self.assertEqual(yalin["oneri"]["id"], a["oneri"]["id"])

    def test_metin_ciktisi_uygulamadaki_ayrintilari_tasir(self):
        m = _cli("--db", self.db, "en-iyi", "A7C")
        self.assertIn("# En iyi teklif: A7C", m)
        self.assertIn("## Ayrıntılar", m)
        self.assertIn("Önerilen teklif:", m)
        self.assertIn("Güven:", m)
        self.assertIn("Fiyat eğilimi:", m)

    def test_favori_ve_karsilastirma_ayni(self):
        app = self._uygulama("A7C")["sonuc"]["liste"]
        idler = [app[0]["id"], app[1]["id"], app[2]["id"]]
        _cli("--db", self.db, "favori", idler[0], "--sorgu", "A7C")
        liste = json.loads(_cli("--db", self.db, "favori", "--json"))["favoriler"]
        self.assertEqual([f["id"] for f in liste], [idler[0]])
        kom = json.loads(_cli("--db", self.db, "karsilastir", "A7C", *idler, "--json"))
        uygulama.baslat(self.dizin)
        uyg = json.loads(uygulama.karsilastir(json.dumps(idler), "A7C"))
        self.assertEqual(kom["en_iyi"], uyg["en_iyi"])
        self.assertEqual(kom["satirlar"], uyg["satirlar"])
        tablo = _cli("--db", self.db, "karsilastir", "A7C", *idler)
        self.assertIn("| Teklif |", tablo)
        _cli("--db", self.db, "favori", idler[0])
        self.assertIn("Favori yok.", _cli("--db", self.db, "favori"))

    def test_izleme_farki(self):
        self.assertIn("12 saatte bir", _cli("--db", self.db, "izle", "A7C", "--saat", "12"))
        self.assertIn("İzleme başladı", _cli("--db", self.db, "izle", "A7C"))
        ornek = next(i for i in self.ilanlar if "a7c" in (i.get("baslik") or "").lower() and i.get("aciklama"))
        d = Depo(self.db)
        try:
            d.kaydet(dict(ornek, id="sahibinden:777000111", fiyat=ornek["fiyat"] - 3000))
        finally:
            d.kapat()
        cikti = _cli("--db", self.db, "izle", "A7C")
        self.assertIn("yeni ilan", cikti)
        self.assertIn("- yeni:", cikti)

    def test_egilim(self):
        e = json.loads(_cli("--db", self.db, "egilim", "A7C", "--json"))
        self.assertIn("metin", e["egilim"])


if __name__ == "__main__":
    unittest.main()
