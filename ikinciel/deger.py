"""Yapılandırmaya göre değer (yol haritası V6, K-66).

Aynı yapılandırmada (ör. 256 GB) en az 3 ilan yoksa ilan, bütün tek ürün ilanlarının medyanıyla kıyaslanır ve
medyan ilanın yapılandırmasına göre düzeltilir. Eskiden yalnızca hafıza için sabit "iki katı hafıza = %8" vardı
(K-31). Artık katsayı depodaki ilanlardan öğrenilir: her değeri (128, 256, 512 GB) en az 3 ilanlı en az iki grup
varsa log(medyan) ~ log2(değer) doğrusunun eğimi kullanılır; yoksa kategori varsayılanı. Katsayı makul aralığa
sıkıştırılır (yanlış eşleşmiş birkaç ilan uç bir değer üretmesin).
"""

import math
from statistics import median
from typing import Callable, Dict, List, Optional, Tuple

# alan: (varsayılan iki katı katsayısı, en az, en çok, ad)
ALANLAR = {
    "hafiza": (1.08, 1.03, 1.35, "hafıza"),
    "ram": (1.10, 1.0, 1.40, "RAM"),
    "ekran": (1.60, 1.1, 2.50, "ekran boyutu"),
}
EN_AZ_GRUP_ILAN = 3
TAM_GUVEN_ILAN = 40  # öğrenilen katsayı bu kadar ilanla tam ağırlık alır; azsa varsayılana doğru çekilir


def _deger(i: Dict, alan: str) -> Optional[float]:
    if alan == "hafiza":
        v = i.get("hafiza_gb") or (i.get("yapilandirma") or {}).get("hafiza")
    else:
        v = (i.get("yapilandirma") or {}).get(alan)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def katsayi(ilanlar: List[Dict], alan: str) -> Tuple[float, bool, int]:
    """(iki katı başına fiyat çarpanı, ilanlardan öğrenildi mi, kullanılan grup sayısı)."""
    varsayilan, en_az, en_cok, _ = ALANLAR[alan]
    gruplar: Dict[float, List[float]] = {}
    for i in ilanlar:
        v = _deger(i, alan)
        if v:
            gruplar.setdefault(v, []).append(i["fiyat"])
    yeterli = {v: f for v, f in gruplar.items() if len(f) >= EN_AZ_GRUP_ILAN}
    noktalar = [(math.log2(v), math.log(median(f))) for v, f in yeterli.items()]
    if len(noktalar) < 2:
        return varsayilan, False, len(noktalar)
    mx = sum(x for x, _ in noktalar) / len(noktalar)
    my = sum(y for _, y in noktalar) / len(noktalar)
    pay = sum((x - mx) * (y - my) for x, y in noktalar)
    payda = sum((x - mx) ** 2 for x, _ in noktalar)
    if payda == 0:
        return varsayilan, False, len(noktalar)
    # Az veride öğrenilen eğim gürültülüdür: varsayılana doğru büzülür (ağırlık = ilan sayısı / 40)
    w = min(1.0, sum(len(f) for f in yeterli.values()) / TAM_GUVEN_ILAN)
    k = math.exp(w * (pay / payda) + (1 - w) * math.log(varsayilan))
    return max(en_az, min(en_cok, k)), True, len(noktalar)


def ortalar(havuz: List[Dict], alanlar) -> Dict[str, Optional[float]]:
    """Her alanın havuzdaki ortanca değeri (bir kez hesaplanır; ilan başına hesaplamak O(n²) idi, K-70)."""
    sonuc = {}
    for alan in alanlar:
        degerler = [d for d in (_deger(x, alan) for x in havuz) if d]
        sonuc[alan] = median(degerler) if len(degerler) >= EN_AZ_GRUP_ILAN else None
    return sonuc


def duzelt(kiyas: float, ilan: Dict, orta_degerler: Dict[str, Optional[float]],
           katsayilar: Dict[str, Tuple[float, bool, int]]) -> Tuple[float, List[Dict]]:
    """Genel medyanı ilanın yapılandırmasına göre düzeltir. Döner: (düzeltilmiş kıyas, açıklamalar)."""
    notlar = []
    for alan, (k, ogrenildi, _) in katsayilar.items():
        v = _deger(ilan, alan)
        orta = orta_degerler.get(alan)
        if not v or not orta:
            continue
        if v == orta:
            continue
        carpan = k ** math.log2(v / orta)
        yeni = kiyas * carpan
        notlar.append({"alan": alan, "ad": ALANLAR[alan][3], "deger": v, "orta": orta, "katsayi": round(k, 3),
                       "ogrenildi": ogrenildi, "tl": round(yeni - kiyas)})
        kiyas = yeni
    return kiyas, notlar


def not_metni(notlar: List[Dict]) -> str:
    parcalar = []
    for n in notlar:
        isaret = "+" if n["tl"] >= 0 else "−"
        tl = f"{abs(n['tl']):,}".replace(",", ".")
        kaynak = "ilanlardan öğrenildi" if n["ogrenildi"] else "varsayılan"
        parcalar.append(f"{n['ad']} için {isaret}{tl} TL (iki katı ≈ %{round((n['katsayi'] - 1) * 100)}, {kaynak})")
    return "; ".join(parcalar)
