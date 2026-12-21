"""Kayıtlı arama izleme ve değişiklik özeti (yol haritası V4, K-64).

sahibinden bot koruması kullandığı için arka planda sessiz sayfa çekilmez. İzleme şöyle çalışır: kullanıcı bir
aramayı 6/12/24 saatte bir izlemeye alır; zamanı gelince telefon yerel bildirim gösterir; dokununca en yeni
ilanlar sayfası uygulama içi tarayıcıda açılır ve olağan biçimde okunur. Okuma bitince bu modül önceki
kontrolle bugünkü sonucu karşılaştırır: yeni ilanlar, fiyatı düşenler, önerinin değişip değişmediği.
Yayından kalkan ilan, yalnızca bir sayfa okunduğu için güvenilir tespit edilemez; listelenmez.
"""

from typing import Dict, List, Optional

SAATLER = (6, 12, 24)


def anlik(sonuc: Dict) -> Dict:
    """Karşılaştırma için sonucun özeti: tek ürün grubundaki ilanların fiyatları ve öneri."""
    o = sonuc.get("oneri") or {}
    return {"fiyatlar": {k["id"]: k["fiyat"] for k in sonuc.get("liste") or []},
            "oneri": {"id": o.get("id"), "fiyat": o.get("fiyat"), "puan": o.get("puan"), "baslik": o.get("baslik")}
            if o else None}


def _tl(x: float) -> str:
    return f"{round(x):,}".replace(",", ".") + " TL"


def fark(onceki: Optional[Dict], simdi: Dict, sonuc: Dict) -> Dict:
    if not onceki:
        return {"ilk": True, "yeni": [], "ucuzlayan": [], "oneri_degisti": False, "daha_iyi": False,
                "metin": "İzleme başladı; sonraki kontrolden itibaren yeni ve ucuzlayan ilanlar burada görünür."}
    harita = {k["id"]: k for k in sonuc.get("liste") or []}
    eski = onceki.get("fiyatlar") or {}
    yeni = [harita[i] for i in simdi["fiyatlar"] if i not in eski]
    ucuz = [dict(harita[i], onceki_fiyat=eski[i]) for i, f in simdi["fiyatlar"].items()
            if i in eski and f < eski[i] - 0.5]
    oo, so = onceki.get("oneri") or {}, simdi.get("oneri") or {}
    degisti = bool(so.get("id")) and so.get("id") != oo.get("id")
    daha_iyi = degisti and (not oo.get("puan") or (so.get("puan") or 0) > oo["puan"] or
                            (so.get("fiyat") or 0) < (oo.get("fiyat") or 0))
    parca = []
    if yeni:
        en_ucuz = min(yeni, key=lambda k: k["fiyat"])
        parca.append(f"{len(yeni)} yeni ilan (en ucuzu {_tl(en_ucuz['fiyat'])})")
    if ucuz:
        parca.append(f"{len(ucuz)} ilanın fiyatı düştü")
    if daha_iyi:
        parca.append(f"yeni öneri: {so.get('baslik')} · {_tl(so['fiyat'])} ({so.get('puan')} puan)")
    elif degisti:
        parca.append("öneri değişti")
    metin = ("Son kontrolden beri: " + "; ".join(parca) + ".") if parca else "Son kontrolden beri değişiklik yok."
    return {"ilk": False, "yeni": [{"id": k["id"], "baslik": k["baslik"], "fiyat": k["fiyat"], "puan": k["puan"]}
                                   for k in sorted(yeni, key=lambda k: -k["puan"])[:10]],
            "ucuzlayan": [{"id": k["id"], "baslik": k["baslik"], "fiyat": k["fiyat"], "onceki_fiyat": k["onceki_fiyat"]}
                          for k in ucuz[:10]],
            "oneri_degisti": degisti, "daha_iyi": daha_iyi, "metin": metin,
            "yeni_sayisi": len(yeni), "ucuzlayan_sayisi": len(ucuz)}
