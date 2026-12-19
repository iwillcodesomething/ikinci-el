"""Fiyat istatistiği ve Türkçe rapor."""

import re
from statistics import median
from typing import Dict, List, Optional

from .normalize import hafiza_bul, kucuk, marka_bul, model_bul

DURUM_ADLARI = {"sifir": "sıfır", "cok_iyi": "çok iyi", "iyi": "iyi", "orta": "orta", "hasarli": "hasarlı"}


def ceyrek(degerler: List[float], q: float) -> float:
    """Doğrusal enterpolasyonlu çeyrek (numpy 'linear' ile aynı)."""
    s = sorted(degerler)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * q
    a = int(k)
    b = min(a + 1, len(s) - 1)
    return s[a] + (s[b] - s[a]) * (k - a)


def eslesir(ilan: Dict, sorgu: str) -> bool:
    model = model_bul(sorgu, marka_bul(sorgu))
    hafiza = hafiza_bul(sorgu)
    if model:
        if ilan.get("model") != model:
            return False
    else:
        kelimeler = [w for w in re.split(r"\W+", kucuk(sorgu)) if len(w) > 1]
        metin = kucuk(ilan.get("baslik", ""))
        if not all(w in metin for w in kelimeler):
            return False
    return not hafiza or ilan.get("hafiza_gb") == hafiza


def analiz(ilanlar: List[Dict], sorgu: str, gecmis: Optional[Dict[str, List[Dict]]] = None) -> Dict:
    eslesen = [i for i in ilanlar if eslesir(i, sorgu)]
    tl = [i for i in eslesen if i["para_birimi"] == "TRY"]
    sonuc = {"sorgu": sorgu, "ilan_sayisi": len(eslesen), "tl_ilan_sayisi": len(tl),
             "istatistik": None, "firsatlar": [], "supheli_dusuk": [], "ilanlar": []}
    if not tl:
        return sonuc
    fiyatlar = [i["fiyat"] for i in tl]
    q1, q3 = ceyrek(fiyatlar, 0.25), ceyrek(fiyatlar, 0.75)
    iqr = q3 - q1
    alt_sinir = q1 - 1.5 * iqr if len(tl) >= 4 else None
    sonuc["istatistik"] = {"en_dusuk": min(fiyatlar), "q1": q1, "medyan": median(fiyatlar),
                           "q3": q3, "en_yuksek": max(fiyatlar), "iqr": iqr, "alt_sinir": alt_sinir}
    for i in sorted(tl, key=lambda x: x["fiyat"]):
        kayit = {k: i.get(k) for k in ("id", "kaynak", "url", "baslik", "fiyat", "model",
                                       "hafiza_gb", "durum", "yil", "km", "konum")}
        g = (gecmis or {}).get(i["id"]) or []
        if len(g) > 1:
            kayit["fiyat_gecmisi"] = g
        sonuc["ilanlar"].append(kayit)
        if alt_sinir is not None and i["fiyat"] < alt_sinir:
            sonuc["supheli_dusuk"].append(kayit)
        elif len(tl) >= 4 and i["fiyat"] <= q1 and i.get("durum") != "hasarli":
            sonuc["firsatlar"].append(kayit)
    return sonuc


def tl(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " TL"


def _satir(i: Dict) -> str:
    ek = [x for x in (
        f"{i['hafiza_gb']} GB" if i.get("hafiza_gb") else None,
        DURUM_ADLARI.get(i.get("durum") or "", None),
        str(i["yil"]) if i.get("yil") else None,
        f"{i['km']:,} km".replace(",", ".") if i.get("km") else None,
        i.get("konum"),
        i["kaynak"],
    ) if x]
    s = f"- **{tl(i['fiyat'])}**: {i['baslik']} ({', '.join(ek)})"
    if i.get("fiyat_gecmisi"):
        s += " | fiyat geçmişi: " + " → ".join(tl(g["fiyat"]) for g in i["fiyat_gecmisi"])
    if i.get("url"):
        s += f" [ilan]({i['url']})"
    return s


def markdown(a: Dict, en_fazla: int = 10) -> str:
    out = [f"# İkinci el raporu: {a['sorgu']}", ""]
    if not a["ilan_sayisi"]:
        out.append("Eşleşen ilan yok. Önce `ara` veya `ekle` ile ilan toplayın.")
        return "\n".join(out)
    st = a["istatistik"]
    out.append(f"Eşleşen ilan: {a['ilan_sayisi']} (TL: {a['tl_ilan_sayisi']})")
    if st:
        out += ["", "## Piyasa fiyatı", "",
                f"- Medyan: **{tl(st['medyan'])}**",
                f"- Ortadaki yarı (1.–3. çeyrek): {tl(st['q1'])} – {tl(st['q3'])}",
                f"- En düşük – en yüksek: {tl(st['en_dusuk'])} – {tl(st['en_yuksek'])}"]
        if a["tl_ilan_sayisi"] < 4:
            out.append("- Not: 4'ten az ilan var; fırsat ve şüphe değerlendirmesi yapılmadı.")
    if a["firsatlar"]:
        out += ["", "## Fırsat olabilecek ilanlar", ""] + [_satir(i) for i in a["firsatlar"][:en_fazla]]
    if a["supheli_dusuk"]:
        out += ["", "## Piyasanın çok altında (dikkat)", "",
                "Fiyat alt sınırın altında. Kapora isteme, kargo ile önce ödeme gibi dolandırıcılık işaretlerine dikkat edin.", ""]
        out += [_satir(i) for i in a["supheli_dusuk"][:en_fazla]]
    out += ["", f"## En ucuz {min(en_fazla, len(a['ilanlar']))} ilan", ""] + [_satir(i) for i in a["ilanlar"][:en_fazla]]
    return "\n".join(out)
