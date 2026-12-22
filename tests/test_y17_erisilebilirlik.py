"""Yol haritası V17 (1.25.0, K-77): tablet iki sütun ve erişilebilirlik (arayüz dosyasının durağan denetimi).

Arayüz WebView'da çalışır; burada HTML ve JS şablonlarındaki düğme, giriş ve seçim öğeleri taranır: etiketsiz düğme,
etiketsiz giriş/seçim kalmamalı; dokunma alanı ve geniş ekran kuralları CSS'te bulunmalı."""

import os
import re
import unittest

YOL = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main", "assets", "arayuz", "index.html")
with open(YOL, encoding="utf-8") as f:
    HTML = f.read()


def _ic_metin(ic: str) -> str:
    """Düğme içindeki görünür metin: etiketler ve yalnızca değişken basan şablon ifadeleri atılır, koşullu
    ifadelerdeki sabit metinler ("★ Favoride") sayılır."""
    sabit = " ".join(re.findall(r'"([^"]{2,})"', ic))
    ic = re.sub(r"\$\{[^{}]*\}", " ", ic)
    ic = re.sub(r"<[^>]+>", " ", ic)
    return (ic + " " + sabit).strip()


class ErisilebilirlikTest(unittest.TestCase):
    def test_etiketsiz_dugme_yok(self):
        dugmeler = re.findall(r"<button\b([^>]*)>(.*?)</button>", HTML, re.S)
        self.assertGreater(len(dugmeler), 20)
        for oz, ic in dugmeler:
            if "aria-label" in oz:
                continue
            self.assertRegex(_ic_metin(ic), r"[A-Za-zÇĞİÖŞÜçğıöşü★☆]{2,}", f"etiketsiz düğme: <button{oz}>{ic[:60]}")

    def test_giris_ve_secimlerin_etiketi_var(self):
        for etiket in ("input", "select", "textarea"):
            for m in re.finditer(rf"<{etiket}\b([^>]*)>", HTML):
                oz = m.group(1)
                if "aria-label" in oz or 'type="hidden"' in oz:
                    continue
                onu = HTML[max(0, m.start() - 200):m.start()]
                # <label> içindeki onay kutusu etiketini label'dan alır
                self.assertTrue(onu.rfind("<label") > onu.rfind("</label>"), f"etiketsiz <{etiket}{oz[:80]}>")

    def test_puan_halkasi_okunur(self):
        self.assertIn('role="img" aria-label="Puan ${p} / 100"', HTML)

    def test_dokunma_alani_ve_iki_sutun(self):
        self.assertRegex(HTML, r"button[^{]*\{min-height:48px")
        self.assertRegex(HTML, r"\.cip\{min-height:48px")
        self.assertIn("@media (min-width:600px)", HTML)
        self.assertRegex(HTML, r"\.iki\{display:grid;grid-template-columns:")
        self.assertIn('<div class="iki"><div class="sol"><div id="secili"', HTML)
        self.assertIn("prefers-reduced-motion", HTML)

    def test_yazi_olcegi_ve_dondurme(self):
        kt = os.path.join(os.path.dirname(YOL), "..", "..", "java", "io", "github", "iwillcodesomething", "ikinciel",
                          "AnaActivity.kt")
        with open(kt, encoding="utf-8") as f:
            k = f.read()
        self.assertIn("textZoom = (resources.configuration.fontScale * 100)", k)
        with open(os.path.join(os.path.dirname(YOL), "..", "..", "AndroidManifest.xml"), encoding="utf-8") as f:
            m = f.read()
        self.assertRegex(m, r'name="\.AnaActivity"\s+android:configChanges="[^"]*screenSize')


if __name__ == "__main__":
    unittest.main()
