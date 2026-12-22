"""Yol haritası V18 (2.0.0, K-78): kararlı sürüm denetimi."""

import os
import re
import sys
import unittest

import ikinciel

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, "araclar"))


class KararliSurumTest(unittest.TestCase):
    def test_surum_notlari_ve_gunluk(self):
        surum = ikinciel.__version__
        self.assertTrue(os.path.exists(os.path.join(KOK, "docs", "surumler", f"v{surum}.md")),
                        "yayin iş akışı bu dosyayı sürüm notu olarak kullanır")
        import gunluk
        with open(os.path.join(KOK, "docs", "DEGISIKLIK-GUNLUGU.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), gunluk.uret(KOK), "günlük güncel değil: python araclar/gunluk.py")

    def test_kabul_listesindeki_testler_var_ve_yeni_testler_listede(self):
        with open(os.path.join(KOK, "docs", "KABUL.md"), encoding="utf-8") as f:
            kabul = f.read()
        anilan = set(re.findall(r"\btest_\w+", kabul))
        mevcut = {d[:-3] for d in os.listdir(os.path.join(KOK, "tests")) if d.startswith("test_") and d.endswith(".py")}
        self.assertFalse(anilan - mevcut, f"KABUL.md'de olmayan test dosyası: {sorted(anilan - mevcut)}")
        yol_haritasi = {t for t in mevcut if re.match(r"test_y\d+_", t)}
        self.assertFalse(yol_haritasi - anilan, f"KABUL.md'de anılmayan yol haritası testi: {sorted(yol_haritasi - anilan)}")
        self.assertIn("## Telefonda doğrulanacaklar", kabul)

    def test_her_kararin_numarasi_tekil(self):
        with open(os.path.join(KOK, "docs", "KARARLAR.md"), encoding="utf-8") as f:
            nolar = [int(x) for x in re.findall(r"\*\*K-(\d+) ", f.read())]
        self.assertEqual(len(nolar), len(set(nolar)))
        self.assertEqual(set(range(1, max(nolar) + 1)) - set(nolar), set(), "atlanan karar numarası")


if __name__ == "__main__":
    unittest.main()
