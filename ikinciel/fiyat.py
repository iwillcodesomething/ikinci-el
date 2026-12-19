"""V2 fiyat analizi: dayanıklı istatistik, aykırı değer, fırsat skoru, eğilim."""

from collections import defaultdict
from datetime import datetime
from statistics import median
from typing import Dict, List, Optional

# Duruma göre beklenen fiyat çarpanı ("iyi" = 1). KARARLAR K-14.
DURUM_KATSAYI = {"sifir": 1.12, "cok_iyi": 1.04, "iyi": 1.0, "orta": 0.90, "hasarli": 0.65, None: 1.0}
MIN_SEGMENT = 4          # segment istatistiği için en az ilan
FIRSAT_ESIGI = 0.08      # beklenen fiyatın en az %8 altı
ROBUST_Z_ESIGI = 3.5     # MAD tabanlı z


def ceyrek(degerler: List[float], q: float) -> float:
    """Doğrusal enterpolasyonlu çeyrek (numpy 'linear' ile aynı)."""
    s = sorted(degerler)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * q
    a = int(k)
    b = min(a + 1, len(s) - 1)
    return s[a] + (s[b] - s[a]) * (k - a)


def istatistik(fiyatlar: List[float]) -> Dict:
    med = median(fiyatlar)
    q1, q3 = ceyrek(fiyatlar, 0.25), ceyrek(fiyatlar, 0.75)
    mad = median([abs(f - med) for f in fiyatlar])
    yeterli = len(fiyatlar) >= MIN_SEGMENT
    return {"adet": len(fiyatlar), "en_dusuk": min(fiyatlar), "q1": q1, "medyan": med, "q3": q3,
            "en_yuksek": max(fiyatlar), "iqr": q3 - q1, "mad": mad,
            "alt_sinir": q1 - 1.5 * (q3 - q1) if yeterli else None,
            "ust_sinir": q3 + 1.5 * (q3 - q1) if yeterli else None}


def _robust_z(f: float, st: Dict) -> Optional[float]:
    if st["adet"] < 5 or st["mad"] <= 0:
        return None
    return (f - st["medyan"]) / (1.4826 * st["mad"])


def aykiri(f: float, st: Dict) -> Optional[str]:
    """'dusuk', 'yuksek' veya None. IQR veya robust z ölçütlerinden biri yeterli."""
    if st["alt_sinir"] is None:
        return None
    z = _robust_z(f, st)
    if f < st["alt_sinir"] or (z is not None and z < -ROBUST_Z_ESIGI):
        return "dusuk"
    if f > st["ust_sinir"] or (z is not None and z > ROBUST_Z_ESIGI):
        return "yuksek"
    return None


def segment_anahtari(i: Dict):
    return (i.get("model"), i.get("hafiza_gb"))


def degerlendir(ilanlar: List[Dict]) -> List[Dict]:
    """Her ilana beklenen fiyat, indirim, aykırılık ve fırsat bilgisi ekler (kopya döner)."""
    tl = [dict(i) for i in ilanlar if i.get("para_birimi") == "TRY"]
    if not tl:
        return []
    gruplar = defaultdict(list)
    for i in tl:
        gruplar[segment_anahtari(i)].append(i)
    def esdeger(i, k_med):
        # "iyi" duruma çevrilmiş fiyat: durum farkı aykırılığı etkilemesin
        return i["fiyat"] * k_med / DURUM_KATSAYI.get(i.get("durum"), 1.0)

    k_genel = median([DURUM_KATSAYI.get(i.get("durum"), 1.0) for i in tl])
    st_genel = istatistik([esdeger(i, k_genel) for i in tl])
    for grup in gruplar.values():
        if len(grup) >= MIN_SEGMENT:
            kullan, segment = grup, "model+hafıza"
            k_med = median([DURUM_KATSAYI.get(i.get("durum"), 1.0) for i in grup])
            st = istatistik([esdeger(i, k_med) for i in grup])
        else:
            kullan, segment, k_med, st = tl, "tüm eşleşenler", k_genel, st_genel
        for i in grup:
            k = DURUM_KATSAYI.get(i.get("durum"), 1.0)
            beklenen = st["medyan"] * k / k_med
            i["beklenen_fiyat"] = round(beklenen, 2)
            i["indirim"] = round((beklenen - i["fiyat"]) / beklenen, 4)
            i["aykiri"] = aykiri(esdeger(i, k_med), st)
            i["segment"] = segment
            i["firsat"] = (st["alt_sinir"] is not None and i["aykiri"] is None
                           and i.get("durum") != "hasarli" and i["indirim"] >= FIRSAT_ESIGI)
            i["firsat_skoru"] = max(0, min(100, round(i["indirim"] * 200))) if i["firsat"] else 0
    return tl


def egilim(ilanlar: List[Dict], min_adet: int = 3) -> List[Dict]:
    """İlk görülme haftasına göre medyan fiyat; yalnızca yeterli ilanı olan haftalar."""
    haftalar = defaultdict(list)
    for i in ilanlar:
        t = i.get("ilk_gorulme")
        if not t or i.get("para_birimi") != "TRY":
            continue
        try:
            y, w, _ = datetime.fromisoformat(t).isocalendar()
        except ValueError:
            continue
        haftalar[f"{y}-H{w:02d}"].append(i["fiyat"])
    return [{"hafta": h, "adet": len(f), "medyan": median(f)}
            for h, f in sorted(haftalar.items()) if len(f) >= min_adet]


def fiyat_dusurenler(ilanlar: List[Dict], gecmis: Dict[str, List[Dict]]) -> List[Dict]:
    sonuc = []
    for i in ilanlar:
        g = gecmis.get(i["id"]) or []
        if len(g) > 1 and g[-1]["fiyat"] < g[0]["fiyat"]:
            sonuc.append({"id": i["id"], "baslik": i["baslik"], "ilk": g[0]["fiyat"], "son": g[-1]["fiyat"],
                          "dusus": round((g[0]["fiyat"] - g[-1]["fiyat"]) / g[0]["fiyat"], 4)})
    return sorted(sonuc, key=lambda x: -x["dusus"])
