"""Fiyat hafızası ve eğilim (yol haritası V1, K-61).

Her sonuç hesaplanınca aramanın o günkü özeti (kıyas medyanı, en düşük fiyat, ilan sayısı, öneri fiyatı) yerel
depoya yazılır; aynı gün yeniden hesaplanırsa üzerine yazılır. Eğilim, bugünkü medyanın 7 ve 30 gün önceki (ya da
o pencerenin başına en yakın) özetle karşılaştırılmasıdır. Az ilanlı günler (5'ten az) karşılaştırmaya girmez:
tarama yarım kaldıysa medyan yanıltıcı olur.
"""

from datetime import date, timedelta
from typing import Dict, List, Optional

EN_AZ_ILAN = 5
PENCERELER = (7, 30)


def _tl(x: float) -> str:
    return f"{round(x):,}".replace(",", ".") + " TL"


def gunluk_ozet(sonuc: Dict) -> Optional[Dict]:
    """Değerlendirme sonucundan günün özeti. Öneri yoksa (marka araması) ilanların medyanı kullanılır."""
    liste = sonuc.get("liste") or []
    if not liste:
        return None
    oneri = sonuc.get("oneri") or {}
    medyan = oneri.get("kiyas") or (sonuc.get("istatistik") or {}).get("medyan")
    tekler = [k["fiyat"] for k in liste if k.get("grup", "tek") == "tek" and not k.get("model_belirsiz")]
    return {
        "medyan": float(medyan) if medyan else None,
        "en_dusuk": float(min(tekler)) if tekler else None,
        "adet": len(tekler) or len(liste),
        "oneri": float(oneri["fiyat"]) if oneri.get("fiyat") else None,
    }


def _degisim(eski: float, yeni: float) -> float:
    return round(100 * (yeni - eski) / eski, 1) if eski else 0.0


def hesapla(ozetler: List[Dict], bugun: Optional[date] = None, en_az: int = EN_AZ_ILAN, ad: str = "Medyan") -> Dict:
    """ozetler: [{gun: 'YYYY-MM-DD', medyan, en_dusuk, adet, oneri}] eskiden yeniye. Sıfır fiyat geçmişi için
    en_az=1 ve ad="En iyi sıfır fiyat" ile de kullanılır (V7)."""
    bugun = bugun or date.today()
    gecerli = [o for o in ozetler if o.get("medyan") and (o.get("adet") or 0) >= en_az]
    if not gecerli:
        return {"durum": "yok", "metin": "Henüz fiyat eğilimi yok; birkaç gün tarayınca çıkar.", "gunler": []}
    son = gecerli[-1]
    son_gun = date.fromisoformat(son["gun"])
    oncekiler = [o for o in gecerli if date.fromisoformat(o["gun"]) < son_gun]
    sonuc = {"durum": "tamam", "gunler": [{"gun": o["gun"], "medyan": o["medyan"], "en_dusuk": o.get("en_dusuk")}
                                         for o in gecerli[-30:]], "son": son, "pencereler": {}}
    if not oncekiler:
        sonuc.update(durum="tek_gun", metin=f"İlk fiyat kaydı {son['gun']}; eğilim sonraki günlerde çıkar.")
        return sonuc
    metinler = []
    for w in PENCERELER:
        sinir = son_gun - timedelta(days=w)
        # pencerenin başına en yakın kayıt: sınırdan önceki en yeni, yoksa penceredeki en eski
        once = [o for o in oncekiler if date.fromisoformat(o["gun"]) <= sinir]
        ref = once[-1] if once else oncekiler[0]
        gun_farki = (son_gun - date.fromisoformat(ref["gun"])).days
        if w == 30 and gun_farki < 8:
            continue  # 30 günlük pencere için yeterince eski kayıt yok
        if any(p["ref_gun"] == ref["gun"] for p in sonuc["pencereler"].values()):
            continue
        d = _degisim(ref["medyan"], son["medyan"])
        sonuc["pencereler"][str(w)] = {"ref_gun": ref["gun"], "gun_farki": gun_farki, "medyan_degisim": d,
                                       "eski_medyan": ref["medyan"], "yeni_medyan": son["medyan"]}
        sure = f"son {gun_farki} günde"
        if abs(d) < 1:
            metinler.append(f"{ad} {sure} sabit ({_tl(son['medyan'])})")
        else:
            yon = "düştü" if d < 0 else "arttı"
            metinler.append(f"{ad} {sure} %{abs(d):g} {yon} ({_tl(ref['medyan'])} → {_tl(son['medyan'])})")
    ilk = sonuc["pencereler"].get("7") or next(iter(sonuc["pencereler"].values()))
    sonuc["yon"] = "dusuyor" if ilk["medyan_degisim"] <= -1 else "artiyor" if ilk["medyan_degisim"] >= 1 else "sabit"
    sonuc["metin"] = "; ".join(metinler) + "."
    return sonuc


def ilan_dususu(gecmis: List[Dict]) -> Optional[Dict]:
    """İlanın kendi fiyat geçmişinden düşüş: ilk fiyat, şimdiki fiyat, kaç kez düştü."""
    if not gecmis or len(gecmis) < 2:
        return None
    fiyatlar = [g["fiyat"] for g in gecmis]
    kez = sum(1 for a, b in zip(fiyatlar, fiyatlar[1:]) if b < a - 0.5)
    if not kez or fiyatlar[-1] >= max(fiyatlar) - 0.5:
        return None
    return {"ilk": max(fiyatlar), "son": fiyatlar[-1], "kez": kez, "ilk_zaman": gecmis[0]["zaman"][:10],
            "yuzde": round(100 * (max(fiyatlar) - fiyatlar[-1]) / max(fiyatlar))}
