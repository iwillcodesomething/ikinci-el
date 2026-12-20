import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

from ikinciel import cli

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class KullanimTest(unittest.TestCase):
    def _calistir(self, *arg):
        db = os.path.join(tempfile.mkdtemp(), "x.db")
        cikti = io.StringIO()
        with redirect_stdout(cikti):
            kod = cli.main(["--db", db, *arg])
        return kod, cikti.getvalue()

    def test_varsayilan_ara_engelli_kaynaklari_atlar(self):
        from unittest import mock
        with mock.patch.object(cli.Cekici, "getir", side_effect=cli.EngelHatasi("test")) as g:
            _, cikti = self._calistir("ara", "iphone 13")
        self.assertIn("Atlandı", cikti)
        self.assertEqual(g.call_count, 1)  # yalnızca getmobil denendi
        self.assertIn("getmobil.com", g.call_args[0][0])

    def test_telefon_olmayan_sorgu_getmobilde_cokmez(self):
        _, cikti = self._calistir("ara", "nike ayakkabı", "--kaynak", "getmobil")
        self.assertIn("adres kurulamadı", cikti)

    def test_calistir_py_klasor_disindan(self):
        db = os.path.join(tempfile.mkdtemp(), "x.db")
        r = subprocess.run([sys.executable, os.path.join(KOK, "calistir.py"), "--db", db, "rapor", "iphone"],
                           cwd=tempfile.gettempdir(), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Eşleşen ilan yok", r.stdout)


if __name__ == "__main__":
    unittest.main()
