"""Sorgu eşleştirme ve Türkçe rapor."""

import re
from typing import Dict, List, Optional

from .fiyat import degerlendir, egilim, fiyat_dusurenler, istatistik
from . import supheli, yazilis
from .normalize import hafiza_bul, katla, marka_bul, model_bul

DURUM_ADLARI = {"sifir": "sıfır", "cok_iyi": "çok iyi", "iyi": "iyi", "orta": "orta", "hasarli": "hasarlı"}
RAPOR_ALANLARI = ("id", "kaynak", "url", "baslik", "fiyat", "model", "hafiza_gb", "durum", "yil", "km",
                  "konum", "beklenen_fiyat", "indirim", "aykiri", "firsat", "firsat_skoru", "segment")


def eslesir(ilan: Dict, sorgu: str) -> bool:
    sorgu = yazilis.sorgu_ortak(sorgu)  # "ayfon 17", "a7 3" (K-89)
    model = model_bul(sorgu, marka_bul(sorgu))
    hafiza = hafiza_bul(sorgu)
    if model:
        if ilan.get("model") != model:
            return False
    else:
        kelimeler = [w for w in re.split(r"\W+", katla(sorgu)) if len(w) > 1]
        metin = katla(ilan.get("baslik", ""))
        metin += " " + yazilis.ilan_metni(metin)
        if not all(w in metin for w in kelimeler):
            return False
    return not hafiza or ilan.get("hafiza_gb") == hafiza


def analiz(ilanlar: List[Dict], sorgu: str, gecmis: Optional[Dict[str, List[Dict]]] = None,
           fotolar: Optional[Dict[str, List[int]]] = None) -> Dict:
    gecmis = gecmis or {}
    eslesen = [i for i in ilanlar if eslesir(i, sorgu)]
    degerli = degerlendir(eslesen)
    kopyalar = supheli.kopya_haritasi(ilanlar, fotolar)  # kopya foto tüm depoda aranır
    sonuc = {"sorgu": sorgu, "ilan_sayisi": len(eslesen), "tl_ilan_sayisi": len(degerli),
             "istatistik": None, "firsatlar": [], "supheli_dusuk": [], "aykiri_yuksek": [],
             "egilim": egilim(eslesen), "fiyat_dusurenler": fiyat_dusurenler(eslesen, gecmis), "supheli": [], "ilanlar": []}
    if not degerli:
        return sonuc
    sonuc["istatistik"] = istatistik([i["fiyat"] for i in degerli])
    for i in sorted(degerli, key=lambda x: x["fiyat"]):
        kayit = {k: i.get(k) for k in RAPOR_ALANLARI}
        kayit["suphe"] = supheli.degerlendir(i, kopyalar)
        if kayit["suphe"]["skor"] >= 25:
            sonuc["supheli"].append(kayit)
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
    sonuc["supheli"].sort(key=lambda x: -x["suphe"]["skor"])
    # şüphesi yüksek ilan fırsat listesinde kalmasın
    sonuc["firsatlar"] = [f for f in sonuc["firsatlar"] if f["suphe"]["skor"] < 50]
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
    if a.get("supheli"):
        out += ["", "## Şüphe işaretleri", "",
                "Bunlar uyarıdır, kanıt değildir. Ödemeyi ürünü görmeden yapmayın.", ""]
        for i in a["supheli"][:en_fazla]:
            s = i["suphe"]
            out.append(_satir(i) + f" | şüphe: {s['seviye']} ({s['skor']})")
            out += [f"  - {b['gerekce']}" for b in s["bulgular"]]
    kalan = [i for i in a["supheli_dusuk"] if i not in a.get("supheli", [])]
    if kalan:
        out += ["", "## Piyasanın çok altında (dikkat)", ""] + [_satir(i) for i in kalan[:en_fazla]]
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


def incele(ilan: Dict, tum_ilanlar: List[Dict], fotolar: Optional[Dict[str, List[int]]] = None) -> Dict:
    """Tek ilanın piyasa karşılaştırması ve şüphe değerlendirmesi ("bu ilan değer mi?")."""
    if ilan.get("model"):
        benzer = [i for i in tum_ilanlar if i.get("model") == ilan["model"]
                  and (not ilan.get("hafiza_gb") or i.get("hafiza_gb") == ilan["hafiza_gb"])]
    else:
        kelimeler = [w for w in re.split(r"\W+", katla(ilan["baslik"])) if len(w) > 2][:3]
        benzer = [i for i in tum_ilanlar if all(w in katla(i.get("baslik", "")) for w in kelimeler)]
    if ilan["id"] not in {i["id"] for i in benzer}:
        benzer.append(ilan)
    degerli = {i["id"]: i for i in degerlendir(benzer)}
    bu = degerli.get(ilan["id"], dict(ilan))
    return {"ilan": {k: bu.get(k) for k in RAPOR_ALANLARI},
            "karsilastirilan": len(benzer) - 1,
            "suphe": supheli.degerlendir(bu, supheli.kopya_haritasi(tum_ilanlar, fotolar))}


def incele_markdown(s: Dict) -> str:
    i, sp = s["ilan"], s["suphe"]
    out = [f"## {i['baslik']}", "", f"- Fiyat: **{tl(i['fiyat'])}**"]
    if s["karsilastirilan"] >= 3 and i.get("beklenen_fiyat"):
        fark = round(i["indirim"] * 100)
        yon = f"%{fark} altında" if fark > 0 else f"%{-fark} üstünde" if fark < 0 else "aynı seviyede"
        out.append(f"- Beklenen fiyat: {tl(i['beklenen_fiyat'])}; bu ilan beklenenin {yon} "
                   f"({s['karsilastirilan']} benzer ilanla karşılaştırıldı).")
        if i.get("firsat"):
            out.append(f"- Fırsat skoru: {i['firsat_skoru']}")
    else:
        out.append(f"- Karşılaştırma için yeterli benzer ilan yok ({s['karsilastirilan']}). Önce aynı model için ilan toplayın.")
    out.append(f"- Şüphe: **{sp['seviye']}** ({sp['skor']}/100)")
    out += [f"  - {b['gerekce']}" for b in sp["bulgular"]]
    return "\n".join(out)
