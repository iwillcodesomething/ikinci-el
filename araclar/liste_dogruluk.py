"""İlan düzeyinde ölçüm: aranan ürünün gerçek ilanları listede mi, parça ve başka modeller dışarıda mı? (K-92)

Kullanım: python3 araclar/liste_dogruluk.py [set.json]
"""

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import dogruluk  # noqa: E402
from ikinciel import teklif  # noqa: E402


def olc(dosya="liste_dogruluk.json"):
    """(doğru sayısı, toplam, hatalar) döner."""
    dogru, toplam, hatalar, onbellek = 0, 0, [], {}
    for s in json.loads((KOK / "tests" / "fixtures" / dosya).read_text(encoding="utf-8"))["sorular"]:
        if s["dosya"] not in onbellek:
            onbellek[s["dosya"]] = dogruluk._ilanlar(s["dosya"])
        ilanlar = onbellek[s["dosya"]]
        basliklar = {i["id"][-10:]: i["baslik"] for i in ilanlar}
        r = teklif.degerlendir(ilanlar, s["sorgu"])
        liste = {i["id"][-10:] for i in r["liste"] if not i["model_belirsiz"]}
        for ad, beklenen in (("urun", True), ("urun_degil", False)):
            for no in s[ad]:
                toplam += 1
                if (no in liste) == beklenen:
                    dogru += 1
                else:
                    hatalar.append(f"{s['sorgu']}: {'listede yok' if beklenen else 'listede olmamalı'}: {basliklar[no]}")
    return dogru, toplam, hatalar


if __name__ == "__main__":
    d, t, h = olc(*sys.argv[1:2])
    print("\n".join(f"✗ {x}" for x in h))
    print(f"motor {teklif.MOTOR_SURUMU}: {d}/{t} doğru")
