"""Pazarlık payı ve teklif fiyatı önerisi (yol haritası V2, K-62).

İkinci el ilanlarda istenen fiyatın biraz altına teklif vermek olağandır. Aralık, ilanın kendi fiyatından
taban bir indirimle başlar ve ilandaki işaretlerle genişler ya da daralır:
- "son fiyat", "pazarlık yok" yazıyorsa daralır; "pazarlık payı var" yazıyorsa genişler,
- fiyatı daha önce düşürülmüşse ve ilan uzun süredir yayındaysa satıcı istekli sayılır, genişler,
- mağaza ilanları daha az esnektir, daralır,
- fiyat zaten kendi grubunun medyanının epey altındaysa küçük teklif önerilir.
Alt sınır: aynı gruptaki en ucuz benzer ilanın %90'ı; teklif bundan aşağı önerilmez (satıcıyı kırmamak ve
gerçekçi kalmak için). Sonuçlar 250 TL'ye yuvarlanır.
"""

import re
from datetime import date, datetime
from typing import Dict, List, Optional

TABAN = 0.05
AYLAR = {"ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6, "temmuz": 7, "agustos": 8,
         "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12}
SON_FIYAT = re.compile(r"son fiyat|pazarlik (yok|yapilmaz|olmaz|kabul edilmez)|pazarliksiz|net fiyat|indirim yok")
PAZARLIK_VAR = re.compile(r"pazarlik (payi )?(var|olur|yapilir|mevcut)|makul teklif|teklife acik|teklif verin")
MAGAZA = re.compile(r"kimden magazadan|magazamiz|magazamizda|firmamiz|faturali satis|bayi")


def _yuvarla(x: float, adim: int = 250) -> int:
    return int(round(x / adim) * adim)


def ilan_yasi(ilan: Dict, metin: str, bugun: Optional[date] = None, ilk_gorulme_de: bool = True) -> Optional[int]:
    """İlanın kaç gündür yayında olduğu: sahibinden'in "İlan Tarihi 07 Aralık 2026" alanı, yoksa (izin verilirse)
    uygulamanın ilanı ilk gördüğü gün. İlk görülme yalnızca alt sınırdır: depo yeni kurulduysa her ilan "yeni" görünür."""
    bugun = bugun or date.today()
    m = re.search(r"ilan tarihi\s*(\d{1,2})\s+([a-z]+)\s+(20\d\d)", metin)
    if m and m.group(2) in AYLAR:
        try:
            return max(0, (bugun - date(int(m.group(3)), AYLAR[m.group(2)], int(m.group(1)))).days)
        except ValueError:
            pass
    ilk = ilan.get("ilk_gorulme") if ilk_gorulme_de else None
    if ilk:
        try:
            return max(0, (bugun - datetime.fromisoformat(ilk).date()).days)
        except ValueError:
            return None
    return None


def teklif_araligi(kart: Dict, ilan: Dict, metin: str, en_ucuz_benzer: Optional[float],
                   bugun: Optional[date] = None) -> Optional[Dict]:
    """kart: teklif.degerlendir kartı; metin: katlanmış başlık + açıklama."""
    fiyat = kart["fiyat"]
    kiyas = kart.get("kiyas")
    if not fiyat or not kiyas:
        return None
    d, gerekce = TABAN, ["İkinci elde olağan pazarlık payı %5"]
    if SON_FIYAT.search(metin):
        d, gerekce = 0.02, ["İlanda son fiyat / pazarlık yok yazıyor"]
    elif PAZARLIK_VAR.search(metin):
        d += 0.03
        gerekce.append("ilanda pazarlık payı var yazıyor (+%3)")
    dusus = kart.get("fiyat_dususu")
    if dusus:
        ek = min(0.03, 0.01 * dusus["kez"])
        d += ek
        gerekce.append(f"fiyatı {dusus['kez']} kez düşürülmüş, satıcı istekli (+%{round(ek * 100)})")
    yas = ilan_yasi(ilan, metin, bugun)
    if yas is not None and yas >= 30:
        d += 0.02
        gerekce.append(f"{yas} gündür yayında (+%2)")
    if MAGAZA.search(metin):
        d -= 0.02
        gerekce.append("mağaza ilanı, esneklik az (−%2)")
    oran = fiyat / kiyas
    if oran <= 0.85:
        d = min(d, 0.03)
        gerekce.append(f"fiyat zaten grubunun medyanının %{round((1 - oran) * 100)} altında; küçük teklif")
    d = max(0.0, min(d, 0.12))
    alt, ust = fiyat * (1 - d), fiyat * (1 - d / 2)
    if en_ucuz_benzer:
        taban = 0.9 * en_ucuz_benzer
        if alt < taban:
            alt = min(fiyat, taban)
            gerekce.append("alt sınır en ucuz benzer ilanın %90'ı")
    alt, ust = _yuvarla(alt), _yuvarla(max(ust, alt))
    if ust >= fiyat or d < 0.01:
        return {"durum": "pazarlik_yok", "alt": fiyat, "ust": fiyat, "indirim": 0,
                "metin": "Pazarlık payı yok sayılır; fiyat teklif edilebilir.", "gerekce": gerekce}
    return {"durum": "oner", "alt": alt, "ust": ust, "indirim": round(d * 100),
            "metin": f"Önerilen teklif {alt:,}–{ust:,} TL".replace(",", "."), "gerekce": gerekce}


def hepsine_uygula(kartlar: List[Dict], ilan_harita: Dict[str, Dict], katla, bugun: Optional[date] = None) -> None:
    """Her karta teklif aralığı ekler. En ucuz benzer: aynı grup ve aynı model kümesindeki en düşük fiyat."""
    en_ucuz: Dict[tuple, float] = {}
    for k in kartlar:
        a = (k.get("grup"), k.get("model_adi"))
        en_ucuz[a] = min(en_ucuz.get(a, k["fiyat"]), k["fiyat"])
    for k in kartlar:
        i = ilan_harita.get(k["id"]) or {}
        metin = katla(f"{i.get('baslik') or ''}\n{i.get('aciklama') or ''}")
        k["teklif_araligi"] = teklif_araligi(k, i, metin, en_ucuz.get((k.get("grup"), k.get("model_adi"))), bugun)
