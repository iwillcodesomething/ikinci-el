"""Cihazdaki fiyat hafızası ve "Bu fiyat iyi mi?" (yol haritası V24, K-84).

Ağa gitmez: kayıtlı ilanlar (sonuç ekranıyla aynı hesap) ve günlük fiyat özetleri (V1, K-61) kullanılır.
Sokakta, bir arkadaşta ya da başka bir sitede görülen fiyatın, cihazın bildiği piyasaya göre nerede durduğunu söyler.
Ürünün durumu bilinmediği için karşılaştırma aynı gruptaki (ör. yalnızca gövde) ilanlarla yapılır ve bu açıkça yazılır.
"""

from datetime import date, datetime
from typing import Dict, List, Optional

EN_AZ_ILAN = 5        # bundan az ilanla medyan güvenilmez; hafızadaki son geçerli özet kullanılır
ESKI_GUN = 14         # verinin bu kadar günden eski olduğu yazılır (ilan fiyatları hızlı değişir)
SIFIRA_YAKIN = 0.95   # en iyi sıfır teklifin bu oranının üstü "sıfıra çok yakın"


def _tl(x: float) -> str:
    return f"{round(x):,}".replace(",", ".") + " TL"


def karar(fark_yuzde: float) -> Dict:
    """Medyana göre yüzde farktan kısa hüküm."""
    if fark_yuzde <= -10:
        return {"seviye": "cok_iyi", "ad": "Çok iyi fiyat"}
    if fark_yuzde <= -3:
        return {"seviye": "iyi", "ad": "İyi fiyat"}
    if fark_yuzde < 3:
        return {"seviye": "piyasa", "ad": "Piyasa fiyatı"}
    if fark_yuzde < 10:
        return {"seviye": "biraz_pahali", "ad": "Biraz pahalı"}
    return {"seviye": "pahali", "ad": "Pahalı"}


def _gun_farki(zaman: Optional[str], bugun: date) -> Optional[int]:
    if not zaman:
        return None
    try:
        g = datetime.fromisoformat(str(zaman).replace("Z", "+00:00")).date()
    except ValueError:
        try:
            g = date.fromisoformat(str(zaman)[:10])
        except ValueError:
            return None
    return max(0, (bugun - g).days)


def degerlendir(fiyat: float, sonuc: Dict, son_gorulmeler: Dict[str, str], ozetler: List[Dict],
                sifir: Optional[Dict] = None, bugun: Optional[date] = None) -> Dict:
    """fiyat: kullanıcının gördüğü fiyat. sonuc: teklif.degerlendir çıktısı (yazmadan). son_gorulmeler: ilan → son
    görülme. ozetler: aramanın günlük özetleri (eskiden yeniye). sifir: {"fiyat", "gun"} en iyi sıfırın son kaydı."""
    bugun = bugun or date.today()
    o = sonuc.get("oneri") or {}
    grup = o.get("grup") or "tek"
    st = sonuc.get("istatistik") or {}
    alt, ust = st.get("alt_sinir"), st.get("ust_sinir")
    grup_ilan = [k for k in sonuc.get("liste") or [] if k.get("grup", "tek") == grup and not k.get("model_belirsiz")
                 and k.get("supheli") != "yüksek" and (not alt or k["fiyat"] >= alt) and (not ust or k["fiyat"] <= ust)]
    medyan, kaynak, adet, yas = None, None, len(grup_ilan), None
    if o.get("kiyas") and adet >= EN_AZ_ILAN:
        medyan, kaynak = float(o["kiyas"]), "ilanlar"
        gunler = [g for g in (_gun_farki(son_gorulmeler.get(k["id"]), bugun) for k in grup_ilan) if g is not None]
        yas = min(gunler) if gunler else None
    else:
        gecerli = [z for z in ozetler if z.get("medyan") and (z.get("adet") or 0) >= EN_AZ_ILAN]
        if gecerli:
            z = gecerli[-1]
            medyan, kaynak, adet, yas = float(z["medyan"]), "hafiza", int(z["adet"]), _gun_farki(z["gun"], bugun)
    if not medyan:
        return {"durum": "veri_yok", "metin": "Bu ürün için cihazda yeterli veri yok (en az 5 ilan gerekir). "
                                                "Önce ürünü arayıp birkaç sayfa okutun; sonra ağa gitmeden değerlendirilir."}
    fark = round(100 * (fiyat - medyan) / medyan, 1)
    k = karar(fark)
    grup_adi = o.get("grup_adi") or "aynı tür"
    yon = "altında" if fark < 0 else "üstünde"
    satirlar = [f"{_tl(fiyat)}, medyandan ({_tl(medyan)}) %{abs(fark):g} {yon}."]
    sonuc_d = {"durum": "tamam", "fiyat": fiyat, "medyan": medyan, "fark_yuzde": fark, "kaynak": kaynak,
               "adet": adet, "yas_gun": yas, "grup_adi": grup_adi, **k}
    if kaynak == "ilanlar":
        daha_ucuz = sum(1 for x in grup_ilan if x["fiyat"] < fiyat)
        sonuc_d["daha_ucuz"] = daha_ucuz
        sonuc_d["en_dusuk"] = min(x["fiyat"] for x in grup_ilan)
        satirlar.append(f"Kayıtlı {adet} ilanın ({grup_adi}) {daha_ucuz} tanesi daha ucuz; en ucuzu "
                        f"{_tl(sonuc_d['en_dusuk'])}.")
        if o.get("fiyat") and o.get("puan") is not None:
            satirlar.append(f"Şu anki en iyi teklif: {_tl(o['fiyat'])} ({o['puan']} puan).")
    else:
        satirlar.append(f"Kayıtlı ilan az; {adet} ilanlı son fiyat kaydı kullanıldı.")
    if yas is not None and yas >= ESKI_GUN:
        sonuc_d["eski"] = True
        satirlar.append(f"Veri {yas} gün önce; fiyatlar değişmiş olabilir, bir tarama yapmanız iyi olur.")
    if sifir and sifir.get("fiyat"):
        sonuc_d["sifir"] = sifir["fiyat"]
        if fiyat >= SIFIRA_YAKIN * sifir["fiyat"]:
            satirlar.append(f"Bu fiyat en iyi sıfır teklife ({_tl(sifir['fiyat'])}, {sifir.get('gun')}) çok yakın; "
                            "sıfır almak daha mantıklı olabilir.")
        else:
            satirlar.append(f"En iyi sıfır teklif {_tl(sifir['fiyat'])} ({sifir.get('gun')}).")
    satirlar.append("Ürünün durumu (garanti, hasar, kutu) bilinmediği için yalnızca fiyata bakıldı.")
    sonuc_d["metin"] = " ".join(satirlar)
    sonuc_d["satirlar"] = satirlar
    return sonuc_d


def kume_anahtari(anahtar: str) -> str:
    """"a7c sony" ile "sony a7c" aynı ürün: kelime sırası önemsiz."""
    return " ".join(sorted(anahtar.split()))
