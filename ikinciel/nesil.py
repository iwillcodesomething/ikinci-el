"""Yeni nesil etkisi (yol haritası V7, K-67).

Aranan modelin daha yeni nesli satıştaysa (A7C → A7C II, A7 III → A7 IV, iPhone 15 → iPhone 16) eski modelin
fiyatı düşme eğilimindedir. Ek istek yapılmaz: yeni nesil, depodaki ilanlarda ya da zaten okunan Akakçe arama
sonuçlarının ürün adlarında aranır.
"""

import re
from statistics import median
from typing import Dict, List, Optional

from . import yazilis
from .normalize import katla

ROMA_SONRAKI = {"": "ii", "ii": "iii", "iii": "iv", "iv": "v", "v": "vi"}
ROMA_RAKAM = {"2": "ii", "3": "iii", "4": "iv", "5": "v", "mark ii": "ii", "mark iii": "iii", "mark iv": "iv",
              "mk2": "ii", "mk3": "iii", "mk4": "iv", "mkii": "ii", "mkiii": "iii", "mkiv": "iv"}
_ASCII = str.maketrans("çğöşü", "cgosu")
# Rakamla ilerleyen seriler: (desen, biçim) — yalnızca bilinen aileler; "a6400 → a6500" gibi yanlış ilerlemeler yok
SAYISAL = [
    (r"\biphone (\d{2})\b", "iphone {}"),
    (r"\bgalaxy s(\d{2})\b", "galaxy s{}"),
    (r"\b(?:galaxy )?tab s(\d{1,2})\b", "tab s{}"),
    (r"\bpixel (\d{1,2})\b", "pixel {}"),
    (r"\bps(\d)\b", "ps{}"),
]
# Romen rakamıyla ilerleyen fotoğraf makineleri: harf+rakam(+harf) model kodu
ROMA_MODEL = re.compile(r"\b(a7c|a7r|a7s|a7|a9|a1|zv ?-?e10|zv ?-?e1|r6|r5|z6|z7|x100v?|fx3|gh\d|s5)\b"
                        r"(?:\s*(mark\s*(?:ii|iii|iv)|mk\s*(?:ii|iii|iv|[2-4])|ii|iii|iv|v|[2-5]))?(?![\w])")


def _k(s: str) -> str:
    return re.sub(r"\s+", " ", katla(s or "").translate(_ASCII)).strip()


def sonraki(sorgu: str) -> Optional[Dict]:
    """{'ad': görünen ad, 'desen': başlıkta aranacak düzenli ifade} ya da None."""
    q = _k(yazilis.sorgu_ortak(sorgu))
    for desen, bicim in SAYISAL:
        m = re.search(desen, q)
        if m:
            yeni = bicim.format(int(m.group(1)) + 1)
            # "iPhone 16" ararken "iPhone 16 Pro" da yeni nesildir; sürüm eki önemsiz
            ad = yeni.upper() if yeni.startswith("ps") else " ".join(
                "iPhone" if w == "iphone" else w.capitalize() if not re.search(r"\d", w) else w.upper()
                for w in yeni.split())
            return {"ad": ad, "sorgu": yeni,
                    "desen": r"(?<![\w])" + re.escape(yeni).replace(r"\ ", r"\s*") + r"(?![\d])"}
    m = ROMA_MODEL.search(q)
    if m:
        kod = re.sub(r"[\s-]", "", m.group(1))
        nesil = ROMA_RAKAM.get(re.sub(r"\s+", " ", m.group(2) or ""), (m.group(2) or "").strip())
        yeni = ROMA_SONRAKI.get(nesil)
        if not yeni:
            return None
        rakam = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6"}[yeni]
        kod_desen = r"[\s-]?".join(re.escape(c) for c in kod)
        return {"ad": f"{m.group(1).upper()} {yeni.upper()}", "sorgu": f"{m.group(1)} {yeni}",
                "desen": rf"(?<![\w]){kod_desen}\s*(?:{yeni}|mark\s*{yeni}|mk\s*{yeni}|mk\s*{rakam}|{rakam})(?![\w])"}
    return None


def notu(sorgu: str, ilanlar: List[Dict], akakce_adlari: Optional[List[str]] = None) -> Optional[Dict]:
    s = sonraki(sorgu)
    if not s:
        return None
    from .teklif import eleme_nedeni
    desen = re.compile(s["desen"])
    # Parça/aksesuar ("A7 IV uyumlu kafes") yeni nesil ilanı sayılmaz: aramanın kendi ayıklayıcısı kullanılır
    eslesen = [i for i in ilanlar if desen.search(_k(i.get("baslik") or "")) and not eleme_nedeni(i, s["sorgu"])]
    akakce = [a for a in (akakce_adlari or []) if desen.search(_k(a))]
    if len(eslesen) < 3 and not akakce:
        return None
    parca = []
    if len(eslesen) >= 3:
        med = f"{round(median(i['fiyat'] for i in eslesen)):,}".replace(",", ".")
        parca.append(f"ikinci elde {len(eslesen)} ilan, medyan {med} TL")
    if akakce:
        parca.append("Akakçe'de sıfırı da var")
    return {"nesil": s["ad"], "ilan": len(eslesen), "akakcede": bool(akakce),
            "medyan": round(median(i["fiyat"] for i in eslesen)) if len(eslesen) >= 3 else None,
            "metin": f"Daha yeni nesil {s['ad']} satışta: {'; '.join(parca)}. "
                     f"Aradığınız modelin fiyatı bu yüzden düşme eğiliminde olabilir."}
