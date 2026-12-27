"""Aramada yazan renk (K-88). Ders: "iphone 17 pro max turuncu" aramasında rengi yazmayan bir ilan öneriliyordu.

Renk model adının parçası değildir: aramadan ayrılır, ilanın rengi başlıktan ya da sahibinden'in "Renk" alanından okunur.
- Rengi farklı yazan ilan elenir.
- Rengi hiç yazmayan ilan listede kalır ama açılıp doğrulanmadan önerilmez.
"""

import re
from functools import lru_cache
from typing import Dict, FrozenSet, Optional, Tuple

from .normalize import katla

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_EK = r"(?:s?[iu]|li|lu)?"  # "mavisi", "turuncusu", "siyahı", "siyah renkli"

# aile → (aramada ve ilanda geçen Türkçe yazımlar, yalnızca elektronik aramasında renk sayılan yazımlar)
AILELER = {
    "siyah": (r"siyah", r"black|gece yarisi|midnight"),
    "beyaz": (r"beyaz", r"white|yildiz isigi|starlight"),
    "gri": (r"gri|antrasit|fume", r"gr[ae]y|grafit|graphite"),
    "gümüş": (r"gumus", r"silver"),
    "mavi": (r"mavi", r"blue"),
    "lacivert": (r"lacivert", r"abis|navy|deep blue"),
    "turuncu": (r"turuncu", r"orange|kozmik"),
    "kırmızı": (r"kirmizi|bordo", r"red"),
    "yeşil": (r"yesil", r"green"),
    "pembe": (r"pembe", r"pink"),
    "mor": (r"mor|lila", r"purple|lavanta"),
    "sarı": (r"sari", r"yellow"),
    "altın": (r"", r"altin|gold"),
    "kahverengi": (r"kahverengi", r"brown"),
    "bej": (r"bej|krem", r""),
    "doğal titanyum": (r"", r"(?:dogal|naturel|natural) titan(?:yum|ium)"),
    "çöl titanyum": (r"", r"(?:col|desert) titan(?:yum|ium)"),
}
ELEKTRONIK = {"telefon", "tablet", "saat", "dizustu", "kulaklik"}
# Bu türlerde renk sözcüğü marka/ürün adı olabilir ("Mavi jean", "kırmızı Ferrari maket"): eski kelime eşleşmesi sürer
RENK_YOK = {"giyim", "koleksiyon"}
ADI_RENKLI = re.compile(r"\bbeyaz\s+esya|\bsiyah\W+beyaz\b")
# Üreticinin renk adı ile satıcının yazdığı farklıdır: 17 Pro Max'in "Gümüş"ü "beyaz", "Abis"i "mavi/lacivert" yazılır
ELEKTRONIK_YAKIN = {"beyaz": "gümüş", "lacivert": "mavi"}
NITELER = r"(?:kozmik|abis|derin|koyu|acik|uzay|gece|mat|parlak|metalik|titanyum|titanium|deep|space|cosmic)"
SONEK = r"(?:titanyum|titanium|renk\w*)"
# Renk ürünün değil yanındaki aksesuarın rengiyse sayılmaz: "turuncu kılıf hediyeli"
AKSESUAR_RENGI = r"(?!\W+(?:\w+\W+)?(?:kilif|kapak|kordon|kayis|canta)\w*)"


def _k(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


def _desen(aile: str, elektronik: bool) -> Optional[str]:
    tr, ek = AILELER[aile]
    secenek = "|".join(x for x in (tr, ek if elektronik else "") if x)
    return rf"\b(?:{secenek}){_EK}\b" if secenek else None


@lru_cache(maxsize=4_000)
def _aileler(metin_k: str, elektronik: bool, aksesuar: bool) -> FrozenSet[str]:
    out = set()
    for a in AILELER:
        d = _desen(a, elektronik)
        if d and re.search(d + ("" if aksesuar else AKSESUAR_RENGI), metin_k):
            out.add(ELEKTRONIK_YAKIN.get(a, a) if elektronik else a)
    return frozenset(out)


@lru_cache(maxsize=2_000)
def renk_ayir(sorgu: str) -> Tuple[FrozenSet[str], str]:
    """("iphone 17 pro max turuncu") → ({"turuncu"}, "iphone 17 pro max"). Renk yoksa (boş küme, sorgunun kendisi)."""
    from .kategori import kategori_bul
    bos = (frozenset(), sorgu)
    s = _k(sorgu)
    kat = kategori_bul(sorgu or "")
    if kat in RENK_YOK or ADI_RENKLI.search(s):
        return bos
    elektronik = kat in ELEKTRONIK
    aileler = _aileler(s, elektronik, True)
    if not aileler:
        return bos
    renkler = "|".join(d[2:-2] for d in (_desen(a, elektronik) for a in AILELER) if d)
    # Kelimeler tek tek katlanır; katlama harf sayısını değiştirmediği için konumlar özgün sorguyla aynıdır
    if len(s) != len(sorgu):
        sorgu = s
    kalan, son = [], 0
    for m in re.finditer(rf"\b(?:{NITELER}\s+)*(?:{renkler})(?:\s+{SONEK})*\b", s):
        kalan.append(sorgu[son:m.start()])
        son = m.end()
    kalan = re.sub(r"\s+", " ", " ".join(kalan + [sorgu[son:]])).strip(" -,/")
    return (aileler, kalan) if re.search(r"\w", kalan) else bos


def ilan_renkleri(ilan: Dict, sorgu: str, aksesuar: bool = False) -> FrozenSet[str]:
    """İlanın yazdığı renkler: başlık ve sahibinden'in "Renk Turuncu" alanı. Hiç yazmıyorsa boş küme."""
    from .kategori import kategori_bul
    elektronik = kategori_bul(sorgu or "") in ELEKTRONIK
    out = set(_aileler(_k(ilan.get("baslik") or ""), elektronik, aksesuar))
    m = re.search(r"\brenk\s*:?\s*([a-z]+(?:\s[a-z]+)?)", _k(ilan.get("aciklama") or ""))
    if m:
        out |= _aileler(m.group(1), elektronik, True)
    return frozenset(out)
