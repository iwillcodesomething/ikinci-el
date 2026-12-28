"""Doğruluk ölçümü (K-86): Ekrem'in gerçek taramalarında motorun önerisi elle belirlenen doğru öneriyle aynı mı?

Kullanım: python araclar/dogruluk.py [dogruluk_bagimsiz.json]   (her vaka için doğru/yanlış ve toplam oran)
Vakalar tests/fixtures/dogruluk.json'da; test_dogruluk hepsinin doğru olmasını bekler.
"""

import json
import os
import re
import sys
import tempfile

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from ikinciel import aktarim, teklif, uygulama  # noqa: E402
from ikinciel.depo import Depo  # noqa: E402

FIKSTUR = os.path.join(KOK, "tests", "fixtures")


def _ilanlar(dosya: str):
    with open(os.path.join(FIKSTUR, dosya), encoding="utf-8") as f:
        j = json.load(f)
    return j["ilanlar"] if "ilanlar" in j else aktarim.ilanlari_cikar(j)


def olc(set_dosyasi: str = "dogruluk.json") -> dict:
    with open(os.path.join(FIKSTUR, set_dosyasi), encoding="utf-8") as f:
        vakalar = json.load(f)["vakalar"]
    sonuclar, yuklu = [], None
    for v in vakalar:
        if v["dosya"] != yuklu:
            d = tempfile.mkdtemp()
            db = Depo(os.path.join(d, "ilanlar.db"))
            try:
                for i in _ilanlar(v["dosya"]):
                    db.kaydet(dict(i))
            finally:
                db.kapat()
            uygulama.baslat(d)
            yuklu = v["dosya"]
        paket = json.loads(uygulama.sonuc(v["sorgu"]))
        s = paket["sonuc"]
        o = s.get("oneri") or {}
        hatalar = []
        if v.get("yok"):
            if o:
                hatalar.append("öneri olmamalıydı")
        elif not o:
            if not v.get("yok_kabul"):
                hatalar.append("öneri yok")
        else:
            if v.get("id") and not o["id"].endswith(v["id"]):
                hatalar.append("başka ilan")
            if v.get("hafiza") and o.get("hafiza_gb") != v["hafiza"]:
                hatalar.append(f"hafıza {o.get('hafiza_gb')}")
            bk = teklif._katla(o.get("baslik") or "")
            for d in ([v["degil"]] if isinstance(v.get("degil"), str) else v.get("degil") or []):
                if re.search(re.escape(d), bk):
                    hatalar.append(f"başlıkta \"{d}\"")
            if v.get("kabul") and not any(o["id"].endswith(x) for x in v["kabul"]):
                hatalar.append("kabul edilenlerden değil")
            if v.get("model") and not re.search(v["model"], bk):
                hatalar.append("model tutmuyor")
            if v.get("fiyat_min") and o["fiyat"] < v["fiyat_min"]:
                hatalar.append("fiyat çok düşük")
            if v.get("fiyat_max") and o["fiyat"] > v["fiyat_max"]:
                hatalar.append("fiyat yüksek")
        if v.get("uyari") and v["uyari"] not in " ".join(teklif._katla(m["metin"]) for m in paket.get("denetim") or []):
            hatalar.append(f"uyarı yok ({v['uyari']})")
        sonuclar.append({"dosya": v["dosya"], "sorgu": v["sorgu"], "dogru": not hatalar, "hatalar": hatalar,
                         "oneri": (o.get("baslik"), o.get("fiyat")) if o else None})
    dogru = sum(1 for x in sonuclar if x["dogru"])
    return {"vaka": len(sonuclar), "dogru": dogru, "oran": round(100 * dogru / len(sonuclar), 1), "sonuclar": sonuclar}


if __name__ == "__main__":
    r = olc(sys.argv[1] if len(sys.argv) > 1 else "dogruluk.json")
    for x in r["sonuclar"]:
        print(f"{'✓' if x['dogru'] else '✗'} {x['sorgu']:<28} {x['oneri']} {', '.join(x['hatalar'])}")
    print(f"\n{r['dogru']}/{r['vaka']} doğru (%{r['oran']})")
