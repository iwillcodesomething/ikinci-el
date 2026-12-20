"""Skill zip'ini üretir: dist/ikinci-el-skill-<sürüm>.zip

Zip'in içinde tek klasör vardır (ikinci-el/), SKILL.md bu klasörün kökündedir.
Testler, CI dosyaları ve geliştirme araçları pakete girmez.
"""

import os
import sys
import zipfile

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from ikinciel import __version__  # noqa: E402

DOSYALAR = ["SKILL.md", "README.md", "LICENSE", "calistir.py"]
DIZINLER = ["ikinciel", "docs", "ornekler"]


def paketle(cikti_dizini: str = os.path.join(KOK, "dist")) -> str:
    os.makedirs(cikti_dizini, exist_ok=True)
    yol = os.path.join(cikti_dizini, f"ikinci-el-skill-{__version__}.zip")
    with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as z:
        for d in DOSYALAR:
            z.write(os.path.join(KOK, d), f"ikinci-el/{d}")
        for dz in DIZINLER:
            for kok, alt, dosyalar in os.walk(os.path.join(KOK, dz)):
                alt[:] = sorted(a for a in alt if a != "__pycache__")
                for f in sorted(dosyalar):
                    if f.endswith(".pyc"):
                        continue
                    tam = os.path.join(kok, f)
                    z.write(tam, "ikinci-el/" + os.path.relpath(tam, KOK).replace(os.sep, "/"))
    return yol


if __name__ == "__main__":
    print(paketle(*sys.argv[1:2]))
