"""Ne kadara satarım (V21, K-81).

Kullanıcı kendi ürününü satarken aynı veri işe yarar. Ürünün durumu (garanti, fatura, kutu, hasar, deklanşör,
pil) motorun kendi okuyucusunun anladığı bir ilan metnine çevrilir ve aynı kurallarla puanlanır; fiyat dışındaki
puanı (kalite) açıklaması okunmuş ilanların ortanca kalitesiyle kıyaslanır; grubun fiyat çeyrekleri bu fark kadar
(puan başına %1, motorun fiyat kuralıyla aynı oran, en çok ±%10) düzeltilerek hızlı satış (alt çeyrek), olağan
(ortanca) ve sabırlı (üst çeyrek) fiyat çıkar. Kopyalanacak ilan metni taslağı kişisel bilgi içermez.
"""

import statistics
from typing import Dict, List, Optional

from . import kategori as kat_mod
from .teklif import TABAN, ozellik_puanlari, tl_bicim

EN_AZ_ILAN = 5
EN_COK_DUZELTME = 0.10


def _ceyrek(sirali: List[float], q: float) -> float:
    if len(sirali) == 1:
        return sirali[0]
    k = (len(sirali) - 1) * q
    a, b = int(k), min(int(k) + 1, len(sirali) - 1)
    return sirali[a] + (sirali[b] - sirali[a]) * (k - a)


def _yuvarla(x: float) -> int:
    adim = 50 if x < 5000 else 250 if x < 50000 else 1000
    return int(round(x / adim) * adim)


def durum_metni(urun: str, d: Dict) -> Dict:
    """Durum bilgisinden başlık ve açıklama (motorun okuyucusunun tanıdığı ifadelerle)."""
    parca, baslik_ek = [], []
    g = int(d.get("garanti_ay") or 0)
    if g > 0:
        parca.append(f"{g} ay garantisi var." if g < 12 else f"{g // 12} yıl garantili." if g % 12 == 0 else
                     f"{g} ay garantisi var.")
        baslik_ek.append("garantili")
    elif d.get("garanti_ay") == 0:
        parca.append("Garantisi bitti.")
    if d.get("fatura"):
        parca.append("Faturalı.")
    if d.get("kutu"):
        parca.append("Kutulu, kutusu mevcut.")
    h = d.get("hasar")
    if h == "yok":
        parca.append("Çiziksiz, kusursuz, hasarsız.")
        baslik_ek.append("kusursuz")
    elif h == "hafif":
        parca.append("Kasada hafif çizik var.")
    elif h == "var":
        parca.append("Kasada ezik ve çizik var.")
    if d.get("shutter"):
        parca.append(f"Deklanşör {int(d['shutter'])} çekimde.")
        baslik_ek.append(f"{int(d['shutter']):,} çekim".replace(",", "."))
    if d.get("pil"):
        parca.append(f"Pil sağlığı %{int(d['pil'])}.")
        baslik_ek.append(f"pil %{int(d['pil'])}")
    parca.append("Elden teslim, yerinde deneyebilirsiniz.")
    baslik = urun.strip() + (" " + ", ".join(baslik_ek) if baslik_ek else "")
    return {"baslik": baslik[:80], "aciklama": " ".join(parca)}


def _kalite(maddeler: List[Dict]) -> int:
    return max(0, min(100, TABAN + sum(m["puan"] for m in maddeler if m.get("tur") != "fiyat")))


def oner(sonuc: Dict, urun: str, durum: Dict) -> Dict:
    kat = sonuc.get("kategori") or kat_mod.kategori_bul(urun)
    metin = durum_metni(urun, durum)
    benim = _kalite(ozellik_puanlari({"baslik": metin["baslik"], "aciklama": metin["aciklama"]}, kat))
    hedef_grup = (sonuc.get("oneri") or {}).get("grup", "tek")
    kartlar = [k for k in sonuc.get("liste") or [] if k.get("grup", "tek") == hedef_grup and not k.get("model_belirsiz")
               and k.get("supheli") != "yüksek"]
    out = {"urun": urun, "kalite": benim, "ilan_sayisi": len(kartlar), "ilan_metni": metin}
    if len(kartlar) < EN_AZ_ILAN:
        out.update(durum="veri_az", metin=f"Veri az: bu aramada kıyaslanacak {len(kartlar)} ilan var (en az "
                                          f"{EN_AZ_ILAN} gerekir). Önce sahibinden'de aramayı açıp ilan toplayın.")
        return out
    # Kalite karşılaştırması yalnızca açıklaması okunmuş ilanlarla (okunmamışın durumu bilinmiyor); fiyat dağılımı
    # bütün ilanlardan. İlan fiyatı ile kalite arasında güvenilir bir eğri kurulamadı (sorulan fiyatlar dağınık,
    # 1.x denemelerinde iyi durumdaki ilanlar daha ucuz da çıkabiliyordu); bu yüzden motorun fiyat kuralıyla aynı
    # oran kullanılır: kalite farkı puan başına %1, en çok ±%10.
    okunmus = [_kalite(k["maddeler"]) for k in kartlar if k.get("aciklama_var")]
    orta_q = statistics.median(okunmus) if len(okunmus) >= 3 else TABAN
    carpan = 1 + max(-EN_COK_DUZELTME, min(EN_COK_DUZELTME, (benim - orta_q) / 100))
    fiyatlar = sorted(k["fiyat"] for k in kartlar)
    fark = round((carpan - 1) * 100)
    kaynak = f"{len(fiyatlar)} ilanın fiyatı" + (f", ürününüzün durumu ortalamadan iyi: %{fark:+d}".replace("%+", "%+")
                                                 if fark > 0 else f", durum farkı: %{fark}" if fark < 0 else "")
    hizli, olagan, sabirli = (_yuvarla(_ceyrek(fiyatlar, q) * carpan) for q in (0.25, 0.5, 0.75))
    en_ucuz = fiyatlar[0]
    out.update(durum="tamam", hizli=hizli, olagan=olagan, sabirli=sabirli, kaynak=kaynak,
               en_ucuz_rakip=_yuvarla(en_ucuz),
               fark_yuzde=fark,
               metin=(f"Hızlı satış {tl_bicim(hizli)}, olağan {tl_bicim(olagan)}, sabırlı {tl_bicim(sabirli)} "
                      f"({kaynak}). Şu an en ucuz benzer ilan {tl_bicim(en_ucuz)}."))
    return out
