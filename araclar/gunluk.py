"""docs/surumler/*.md dosyalarından tek sayfalık değişiklik günlüğü üretir (docs/DEGISIKLIK-GUNLUGU.md).

Kullanım: python araclar/gunluk.py   (V18, K-78; test aynı çıktıyı denetler)
"""

import os
import re
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _surum_anahtari(ad: str):
    return tuple(int(x) for x in re.findall(r"\d+", ad))


def uret(kok: str = KOK) -> str:
    dizin = os.path.join(kok, "docs", "surumler")
    satirlar = ["# Değişiklik günlüğü", "",
                "Her sürümün ayrıntısı docs/surumler/ altında; kararların gerekçesi docs/KARARLAR.md'de. "
                "Bu sayfa `python araclar/gunluk.py` ile üretilir.", ""]
    for ad in sorted(os.listdir(dizin), key=_surum_anahtari, reverse=True):
        if not ad.endswith(".md"):
            continue
        with open(os.path.join(dizin, ad), encoding="utf-8") as f:
            metin = f.read().strip().splitlines()
        surum = ad[:-3]
        baslik = next((m.group(1).strip() for x in metin[:3] for m in [re.match(r"#\s*[\d.v]+\s*·\s*(.+)", x)] if m), "")
        ilk = next((x.strip().lstrip("- ").strip() for x in metin if x.strip() and not x.startswith("#")), "")
        ilk = re.sub(r"\s+", " ", ilk)
        if len(ilk) > 220:
            ilk = ilk[:217].rsplit(" ", 1)[0] + "…"
        satirlar.append(f"- **{surum}**" + (f" · {baslik}" if baslik else "") + (f": {ilk}" if ilk else ""))
    return "\n".join(satirlar) + "\n"


if __name__ == "__main__":
    yol = os.path.join(KOK, "docs", "DEGISIKLIK-GUNLUGU.md")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(uret())
    print(yol, file=sys.stderr)
