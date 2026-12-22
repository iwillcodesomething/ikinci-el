"""Yayından kalkmış (satılmış) ilanları ayıklama (V19, K-79).

Depoda kalan eski ilan, artık sitede olmasa da öneri olarak çıkabiliyordu. İki kural:

1. Tam tarama: sitenin toplam ilan sayısı kadar ilan görülmüş, sayfalama hatası yok ve sayfalarda fiyat aralığı
   dışında filtre yok. Bu taramanın fiyat aralığındaki bir ilan taramada görülmediyse ve son görülmesi tarama
   başlangıcından önceyse yayından kalkmıştır.
2. Uzun süredir görülmeme: ilan 21 günden uzun süredir hiçbir sayfada görülmedi ve arama o tarihten sonra en az bir
   kez tarandı.

Kalkan ilan puanlamaya girmez, ayrı bir listede gösterilir. Yalnızca sahibinden ilanları için (tarama sayaçları
sahibinden sayfalarından tutulur).
"""

from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional
from urllib.parse import parse_qs, urlparse
import re

UZUN_GUN = 21
TAM_ORAN = 0.98
# Fiyat aralığı ve sayfalama dışındaki parametreler kullanıcının filtresidir: o taramada görülmemek kalkmak değildir
SERBEST = {"pagingsize", "sorting", "pagingoffset", "query_text", "query_text_mf", "price_min", "price_max",
           "price_currency", "searchmeta", "viewtype"}


def _no(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    m = re.search(r"-(\d{6,12})(?:/detay)?/?$", urlparse(url).path) or re.search(r"/(\d{6,12})(?:/detay)?/?$",
                                                                                  urlparse(url).path)
    return m.group(1) if m else None


def _zaman(s) -> Optional[datetime]:
    """Depo son görülmeyi saat dilimli (UTC), tarama sayaçları yerel saatle yazar: ikisi de yerel saate indirilir."""
    try:
        z = datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None
    except ValueError:
        return None
    if z and z.tzinfo:
        z = z.astimezone().replace(tzinfo=None)
    return z


def tam_tarama(t: Dict) -> Optional[Dict]:
    """Tam taramaysa {baslangic, gorulen, alt, ust}; değilse None."""
    gorulen = t.get("gorulen")
    toplam = t.get("site_toplam")
    if not isinstance(gorulen, list) or not toplam or t.get("sayfalama_hatasi"):
        return None
    if len(gorulen) < TAM_ORAN * toplam:
        return None
    alt, ust = 0.0, float("inf")
    for s in t.get("sayfalar") or []:
        q = {k.lower(): v for k, v in parse_qs(urlparse(str(s.get("adres") or "")).query).items()}
        if set(q) - SERBEST:
            return None
        try:
            if q.get("price_min"):
                alt = max(alt, float(q["price_min"][0]))
            if q.get("price_max"):
                ust = min(ust, float(q["price_max"][0]))
        except ValueError:
            return None
    bas = _zaman(t.get("baslangic"))
    if not bas:
        return None
    return {"baslangic": bas, "gorulen": set(gorulen), "alt": alt, "ust": ust}


def bul(ilanlar: Iterable[Dict], taramalar: List[Dict], simdi: Optional[datetime] = None) -> Dict[str, str]:
    """{ilan_id: neden}. taramalar: aramanın şimdiki ve önceki tarama sayaçları."""
    simdi = simdi or datetime.now()
    tamlar = [x for x in (tam_tarama(t) for t in taramalar if t) if x]
    son_tarama = max((z for t in taramalar if t for z in [_zaman(t.get("son"))] if z), default=None)
    out: Dict[str, str] = {}
    for i in ilanlar:
        if i.get("kaynak") != "sahibinden" and not str(i.get("id", "")).startswith("sahibinden:"):
            continue
        son = _zaman(i.get("son_gorulme"))
        no = _no(i.get("url"))
        if not son or not no:
            continue
        for t in tamlar:
            if son < t["baslangic"] and no not in t["gorulen"] and t["alt"] <= (i.get("fiyat") or 0) <= t["ust"]:
                out[i["id"]] = (f"{t['baslangic']:%d.%m %H:%M} taramasında sitedeki bütün ilanlar görüldü, "
                                "bu ilan yoktu: yayından kalkmış ya da satılmış")
                break
        else:
            if son_tarama and son < simdi - timedelta(days=UZUN_GUN) and son_tarama > son + timedelta(days=1):
                out[i["id"]] = f"{(simdi - son).days} gündür hiçbir sayfada görülmedi; muhtemelen satıldı"
    return out
