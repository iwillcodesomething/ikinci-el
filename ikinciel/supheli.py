"""V3 şüphe tespiti: kurallar, metin çelişkileri, kopya fotoğraf.

Her kural bir puan ve Türkçe gerekçe üretir. Skor 0–100; seviye düşük/orta/yüksek (K-19).
Satıcı hesabı bilgisi okunmadığı için "yeni hesap" kuralı yoktur (K-05).
"""

import re
from collections import defaultdict
from typing import Dict, List, Optional

from .foto import hamming
from .normalize import durum_bul, hafiza_bul, katla, model_bul, yil_bul

KALIP_IFADELER = [
    (("kapora", "kaparo", "ön ödeme", "önce ödeme", "peşin ödeme"), 20, "Önceden ödeme veya kapora isteniyor."),
    (("iban", "havale", "eft ile", "western union", "papara"), 15, "Ödeme için havale/IBAN geçiyor."),
    (("kargo ile gönderirim", "kargoyla gönderirim", "kargo ile gönderilir", "sadece kargo", "elden teslim yok"),
     15, "Yalnızca kargoyla satış; elden teslim yok."),
    (("sadece whatsapp", "whatsapp'tan yazın", "whatsappdan yazın", "wp den yazın", "telegram"),
     10, "Görüşmeyi platform dışına taşıma isteği."),
    (("yurt dışındayım", "yurtdışındayım", "askerdeyim", "şehir dışındayım", "başka şehirdeyim"),
     15, "Satıcı ulaşılamaz olduğunu söylüyor."),
    (("acil satılık", "acil nakit", "son fiyat bugün", "ilk gelen alır"), 5, "Acele ettirici ifade."),
    (("replika", "muadil", "a kalite", "birebir kopya", "1:1"), 25, "Ürün taklit olabilir."),
    (("faturasız", "kayıt dışı", "imei kayıtsız", "imeisi kayıtsız", "yurt dışı imei"), 15,
     "Fatura veya IMEI kaydı sorunu."),
]
FOTO_ESIGI = 6  # dHash Hamming uzaklığı


def seviye(skor: int) -> str:
    return "yüksek" if skor >= 50 else "orta" if skor >= 25 else "düşük"


def kalip_kurallari(ilan: Dict) -> List[Dict]:
    metin = katla(f"{ilan.get('baslik', '')}\n{ilan.get('aciklama', '')}")
    bulgular = []
    guvenli_teslim = bool(re.search(r"kimden\s*:?\s*magazadan|elden\s*(teslim|alabilir|satis|verilir)|"
                                    r"ofisimiz|magazamiz|dukkanimiz", metin.replace("ğ", "g")))
    for kelimeler, puan, gerekce in KALIP_IFADELER:
        eslesen = [k for k in kelimeler if katla(k) in metin]
        if "taklit" in gerekce:
            # "muadil ekran/pil" parça değişimidir (puanda ayrıca sayılır), ürünün taklit olduğu anlamına gelmez (K-49)
            eslesen = [k for k in eslesen if not (k == "muadil" and re.search(
                r"muadil\s*(ekran|pil|batarya|sarj|şarj|kablo|kilif|kılıf|kapak|parca|parça)", metin))]
        if eslesen and "havale" in gerekce and guvenli_teslim:
            # Mağaza ve elden teslim seçeneği varken havale yalnızca uzak alıcı için bir ödeme yolu (K-41)
            puan, gerekce = 4, "Havale geçiyor; ama mağaza/elden teslim seçeneği var"
        if eslesen:
            bulgular.append({"kural": "kalip", "puan": puan, "gerekce": f"{gerekce} (\"{eslesen[0]}\")"})
    return bulgular


SABLON_PARCALARI = [r"\b\d{1,2}(?:[.,]\d)?\s*in[cç]\b", r"\b\d{2}\s*-\s*\d{2}\s*mp\b", r"\b(var|yok)\b",
                    r"acele\s*edin|son\s*alan\s*kazan|toptan|s[iı]n[iı]rl[iı]\s*say[iı]da|son\s*\d\s*g[uü]n|f[iı]rsat\b"]


def sablon_kurallari(ilan: Dict, ilan_nolari: Optional[List[int]] = None) -> List[Dict]:
    """Başlığı sitenin özellik değerlerinden kurulmuş şablon ilan ("3 İnç Var Acele edin! 24 - 25 MP Fırsat") ve
    benzerlerinden çok eski ilan numarası: sahte/tuzak ilan olabilir (K-43)."""
    b = katla(ilan.get("baslik") or "")
    eslesen = sum(1 for d in SABLON_PARCALARI if re.search(d, b))
    acele = bool(re.search(SABLON_PARCALARI[-1], b))
    bulgular = []
    # "iPhone 15 128GB 6.1 inç garantisi var" ya da "15.6 inç SSD var" şablon değildir: acele ettirici kalıp ile
    # birlikte en az iki parça ya da üç parça gerekir (K-49)
    if (acele and eslesen >= 2) or eslesen >= 3:
        bulgular.append({"kural": "sablon", "puan": 50,
                         "gerekce": "Başlık özellik değerlerinden ve acele ettirici kalıplardan oluşuyor; şablon/sahte ilan olabilir."})
    no = re.search(r"-(\d{6,12})/detay", ilan.get("url") or "")
    if no and ilan_nolari and len(ilan_nolari) >= 8:
        from statistics import median as _med
        if int(no.group(1)) < 0.75 * _med(ilan_nolari):
            bulgular.append({"kural": "sablon", "puan": 15 if not eslesen else 25,
                             "gerekce": "İlan numarası benzerlerinden çok eski; yıllardır yayında duran ilan olabilir."})
    return bulgular


def celiski_kurallari(ilan: Dict) -> List[Dict]:
    baslik, aciklama = ilan.get("baslik") or "", ilan.get("aciklama") or ""
    if not aciklama:
        return [{"kural": "aciklama", "puan": 5, "gerekce": "Açıklama yok."}]
    bulgular = []
    hb, ha = hafiza_bul(baslik), hafiza_bul(aciklama)
    if hb and ha and hb != ha:
        bulgular.append({"kural": "celiski", "puan": 20, "gerekce": f"Başlıkta {hb} GB, açıklamada {ha} GB yazıyor."})
    mb, ma = model_bul(baslik), model_bul(aciklama)
    if mb and ma and mb != ma and not ma.startswith(mb) and not mb.startswith(ma):
        bulgular.append({"kural": "celiski", "puan": 20, "gerekce": f"Başlık ile açıklamadaki model farklı ({mb} / {ma})."})
    db, da = durum_bul(baslik), durum_bul(aciklama)
    if db in ("sifir", "cok_iyi") and da == "hasarli":
        bulgular.append({"kural": "celiski", "puan": 20, "gerekce": "Başlık kusursuz diyor, açıklamada hasar geçiyor."})
    yb, ya = yil_bul(baslik), yil_bul(aciklama)
    if ilan.get("km") is not None or ilan.get("yil"):
        if yb and ya and yb != ya:
            bulgular.append({"kural": "celiski", "puan": 15, "gerekce": f"Başlıkta {yb}, açıklamada {ya} model yılı var."})
    return bulgular


def fiyat_kurallari(ilan: Dict) -> List[Dict]:
    if ilan.get("aykiri") == "dusuk":
        indirim = ilan.get("indirim")
        ek = f" (beklenenden %{round(indirim * 100)} düşük)" if indirim else ""
        return [{"kural": "fiyat", "puan": 40, "gerekce": "Fiyat piyasanın çok altında" + ek + "."}]
    return []


def kopya_haritasi(ilanlar: List[Dict], fotolar: Optional[Dict[str, List[int]]] = None) -> Dict[str, List[Dict]]:
    """Farklı ilanlarda aynı fotoğraf adresi veya benzer algısal özet."""
    harita = defaultdict(list)
    adres = defaultdict(set)
    for i in ilanlar:
        for g in i.get("gorseller") or []:
            if isinstance(g, str) and g.startswith("http"):
                adres[g].add(i["id"])
    for g, idler in adres.items():
        if len(idler) > 1:
            stok = len(idler) >= 3
            for iid in idler:
                harita[iid].append({"kural": "foto", "puan": 30 if stok else 25,
                                    "gerekce": f"Aynı fotoğraf {len(idler) - 1} başka ilanda da var"
                                               + (" (stok/kopya fotoğraf olabilir)." if stok else ".")})
    if fotolar:
        ozetler = [(iid, o) for iid, liste in fotolar.items() for o in liste]
        benzer = defaultdict(set)
        for a in range(len(ozetler)):
            for b in range(a + 1, len(ozetler)):
                (ia, oa), (ib, ob) = ozetler[a], ozetler[b]
                if ia != ib and hamming(oa, ob) <= FOTO_ESIGI:
                    benzer[ia].add(ib)
                    benzer[ib].add(ia)
        for iid, digerleri in benzer.items():
            harita[iid].append({"kural": "foto", "puan": 25,
                                "gerekce": f"Fotoğraf {len(digerleri)} başka ilandaki fotoğrafa çok benziyor."})
    # aynı ilan için aynı türde birden çok foto bulgusu varsa en güçlüsü kalsın
    return {iid: [max(b, key=lambda x: x["puan"])] for iid, b in harita.items()}


def degerlendir(ilan: Dict, kopyalar: Optional[Dict[str, List[Dict]]] = None,
                ilan_nolari: Optional[List[int]] = None) -> Dict:
    bulgular = fiyat_kurallari(ilan) + kalip_kurallari(ilan) + celiski_kurallari(ilan) + sablon_kurallari(ilan, ilan_nolari)
    bulgular += (kopyalar or {}).get(ilan["id"], [])
    skor = min(100, sum(b["puan"] for b in bulgular))
    return {"skor": skor, "seviye": seviye(skor), "bulgular": bulgular}
