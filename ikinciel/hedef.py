"""Hedef fiyat alarmı (V20, K-80).

Kullanıcı bir arama için hedef fiyat (ve isteğe bağlı en düşük puan) verir. Sonuçta ya da izleme kontrolünde bu
şartı sağlayan ilanlar vurgulanır; daha önce haber verilmemiş olan ilk kez görüldüğünde bildirimde yazar. Şüpheli,
güveni "dikkat" olan, kalkmış ya da kayıtsız/lensli set gibi ayrı gruptaki ilanlar alarm vermez.
"""

from typing import Dict, List, Optional

VARSAYILAN_PUAN = 55


def _tl(x: float) -> str:
    return f"{round(x):,}".replace(",", ".") + " TL"


def esleyenler(sonuc: Dict, hedef: Optional[Dict]) -> List[Dict]:
    if not hedef or not hedef.get("fiyat"):
        return []
    sinir, en_az = float(hedef["fiyat"]), int(hedef.get("puan") or VARSAYILAN_PUAN)
    oneri_grup = (sonuc.get("oneri") or {}).get("grup", "tek")
    out = []
    for k in sonuc.get("liste") or []:
        if k["fiyat"] > sinir or k["puan"] < en_az:
            continue
        if k.get("supheli") == "yüksek" or (k.get("guven") or {}).get("seviye") == "dikkat":
            continue
        if k.get("grup", "tek") not in ("tek", oneri_grup) or k.get("model_belirsiz"):
            continue
        out.append({"id": k["id"], "baslik": k.get("baslik"), "fiyat": k["fiyat"], "puan": k["puan"],
                    "url": k.get("url")})
    return sorted(out, key=lambda x: (x["fiyat"], -x["puan"]))


def degerlendir(sonuc: Dict, hedef: Optional[Dict]) -> Optional[Dict]:
    """{fiyat, puan, eslesen, yeni (daha önce bildirilmemiş kimlikler), metin}. hedef['bildirilen'] güncellenmez;
    çağıran isaretle() ile kaydeder."""
    if not hedef or not hedef.get("fiyat"):
        return None
    e = esleyenler(sonuc, hedef)
    bildirilen = set(hedef.get("bildirilen") or [])
    yeni = [x["id"] for x in e if x["id"] not in bildirilen]
    if e:
        metin = (f"Hedef {_tl(hedef['fiyat'])} altında {len(e)} ilan; en ucuzu {_tl(e[0]['fiyat'])} "
                 f"({e[0]['puan']} puan)." + (f" {len(yeni)} tanesi yeni." if yeni and len(yeni) < len(e) else ""))
    else:
        metin = f"Hedef {_tl(hedef['fiyat'])} (en az {hedef.get('puan') or VARSAYILAN_PUAN} puan): şartı sağlayan ilan yok."
    return {"fiyat": hedef["fiyat"], "puan": hedef.get("puan") or VARSAYILAN_PUAN, "eslesen": e, "yeni": yeni,
            "metin": metin}


def isaretle(hedef: Dict, idler: List[str]) -> None:
    hedef["bildirilen"] = sorted(set(hedef.get("bildirilen") or []) | set(idler))[-500:]
