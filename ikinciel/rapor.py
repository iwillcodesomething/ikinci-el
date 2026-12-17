"""Sorgu eşleştirme ve Türkçe rapor."""

import re
from typing import Dict, List, Optional

from .fiyat import degerlendir, egilim, fiyat_dusurenler, istatistik
from .normalize import hafiza_bul, kucuk, marka_bul, model_bul

DURUM_ADLARI = {"sifir": "sıfır", "cok_iyi": "çok iyi", "iyi": "iyi", "orta": "orta", "hasarli": "hasarlı"}
RAPOR_ALANLARI = ("id", "kaynak", "url", "baslik", "fiyat", "model", "hafiza_gb", "durum", "yil", "km",
                  "konum", "beklenen_fiyat", "indirim", "aykiri", "firsat", "firsat_skoru", "segment")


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
    gecmis = gecmis or {}
    eslesen = [i for i in ilanlar if eslesir(i, sorgu)]
    degerli = degerlendir(eslesen)
    sonuc = {"sorgu": sorgu, "ilan_sayisi": len(eslesen), "tl_ilan_sayisi": len(degerli),
             "istatistik": None, "firsatlar": [], "supheli_dusuk": [], "aykiri_yuksek": [],
             "egilim": egilim(eslesen), "fiyat_dusurenler": fiyat_dusurenler(eslesen, gecmis), "ilanlar": []}
    if not degerli:
        return sonuc
    sonuc["istatistik"] = istatistik([i["fiyat"] for i in degerli])
    for i in sorted(degerli, key=lambda x: x["fiyat"]):
        kayit = {k: i.get(k) for k in RAPOR_ALANLARI}
        g = gecmis.get(i["id"]) or []
        if len(g) > 1:
            kayit["fiyat_gecmisi"] = g
        sonuc["ilanlar"].append(kayit)
        if i["aykiri"] == "dusuk":
            sonuc["supheli_dusuk"].append(kayit)
        elif i["aykiri"] == "yuksek":
            sonuc["aykiri_yuksek"].append(kayit)
        elif i["firsat"]:
            sonuc["firsatlar"].append(kayit)
    sonuc["firsatlar"].sort(key=lambda x: -x["firsat_skoru"])
    return sonuc


def tl(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " TL"


def _satir(i: Dict, firsat: bool = False) -> str:
    ek = [x for x in (
        f"{i['hafiza_gb']} GB" if i.get("hafiza_gb") else None,
        DURUM_ADLARI.get(i.get("durum") or "", None),
        str(i["yil"]) if i.get("yil") else None,
        f"{i['km']:,} km".replace(",", ".") if i.get("km") else None,
        i.get("konum"),
        i["kaynak"],
    ) if x]
    s = f"- **{tl(i['fiyat'])}**: {i['baslik']} ({', '.join(ek)})"
    if firsat and i.get("beklenen_fiyat"):
        s += f" | beklenen {tl(i['beklenen_fiyat'])}, %{round(i['indirim'] * 100)} altında, skor {i['firsat_skoru']}"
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
            out.append("- Not: 4'ten az ilan var; fırsat ve aykırı değer değerlendirmesi yapılmadı.")
    if a["firsatlar"]:
        out += ["", "## Fırsat olabilecek ilanlar", "",
                "Beklenen fiyat, aynı model ve hafızadaki ilanların medyanından durumuna göre hesaplandı.", ""]
        out += [_satir(i, firsat=True) for i in a["firsatlar"][:en_fazla]]
    if a["supheli_dusuk"]:
        out += ["", "## Piyasanın çok altında (dikkat)", "",
                "Fiyat istatistiksel olarak aykırı. Kapora, önce ödeme veya kargo ile gönderim gibi işaretlere dikkat edin.", ""]
        out += [_satir(i) for i in a["supheli_dusuk"][:en_fazla]]
    if a["aykiri_yuksek"]:
        out += ["", f"Piyasanın çok üstünde {len(a['aykiri_yuksek'])} ilan var; medyanı etkilemez."]
    if a["fiyat_dusurenler"]:
        out += ["", "## Fiyat düşürenler", ""] + [
            f"- {d['baslik']}: {tl(d['ilk'])} → {tl(d['son'])} (%{round(d['dusus'] * 100)})"
            for d in a["fiyat_dusurenler"][:en_fazla]]
    if len(a["egilim"]) >= 2:
        out += ["", "## Haftalık medyan", ""] + [
            f"- {e['hafta']}: {tl(e['medyan'])} ({e['adet']} ilan)" for e in a["egilim"]]
    out += ["", f"## En ucuz {min(en_fazla, len(a['ilanlar']))} ilan", ""] + [_satir(i) for i in a["ilanlar"][:en_fazla]]
    return "\n".join(out)
