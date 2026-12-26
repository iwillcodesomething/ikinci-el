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
    # V5 (K-65): bilinen dolandırıcılık kalıpları
    (("hediye kartı", "google play kart", "steam kart", "itunes kart", "kripto ile", "usdt"), 30,
     "Ödeme hediye kartı ya da kriptoyla isteniyor."),
    (("param güvende dışında", "güvenli ödeme dışında", "site dışından", "siteden bağımsız"), 25,
     "Sitenin güvenli ödeme sistemi dışına çıkılması isteniyor."),
    (("kargo parası önden", "sigorta ücreti", "gümrük ücreti", "kargo sigortası"), 20,
     "Önden kargo/sigorta/gümrük ücreti isteniyor."),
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
    """Farklı ilanlarda aynı fotoğraf (V16, K-76: aynı fotoğrafın farklı boyutlu adresleri tek kimlik) veya benzer
    algısal özet. Sayılmayanlar: iki ilan da mağazanınsa (mağaza kendi ürün fotoğrafını tekrar kullanır) ve aynı
    başlık ±%2 fiyatla yeniden açılmış ilan (o ayrı bir güven kuralı)."""
    from .foto import foto_kimligi
    harita = defaultdict(list)
    adres = defaultdict(set)
    bilgi = {i["id"]: i for i in ilanlar}
    for i in ilanlar:
        for g in i.get("gorseller") or []:
            k = foto_kimligi(g)
            if k:
                adres[k].add(i["id"])

    def magaza(i):
        return MAGAZA_MI(_a(f"{i.get('baslik') or ''} {i.get('aciklama') or ''}"))

    def ayni_ilan(a, b):
        return _a(a.get("baslik") or "").strip() == _a(b.get("baslik") or "").strip() and \
            abs((a.get("fiyat") or 0) - (b.get("fiyat") or 0)) <= 0.02 * max(a.get("fiyat") or 1, 1)

    sayac = defaultdict(set)
    for g, idler in adres.items():
        if len(idler) < 2:
            continue
        for iid in idler:
            bu = bilgi[iid]
            for diger in idler - {iid}:
                o = bilgi[diger]
                if (magaza(bu) and magaza(o)) or ayni_ilan(bu, o):
                    continue
                sayac[iid].add(diger)
    for iid, digerleri in sayac.items():
        stok = len(digerleri) >= 2
        harita[iid].append({"kural": "foto", "puan": 25 if stok else 20,
                            "gerekce": f"Aynı fotoğraf {len(digerleri)} başka ilanda da var"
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


# ---------------- V5 güven sinyalleri (K-65): kişisel veri kullanılmaz ----------------
_ASCII = str.maketrans("çğöşüâîû", "cgosuaiu")


def _a(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


def _aciklama_izi(aciklama: str) -> Optional[str]:
    """Rakamlar ve boşluklar atılmış açıklama başı: aynı metni farklı fiyatla yeniden yayınlayanı yakalar."""
    t = re.sub(r"[\d\s.,:;!?\-+/()]+", " ", _a(aciklama)).strip()
    return t[:240] if len(t) >= 80 else None


def MAGAZA_MI(metin: str) -> bool:
    return bool(re.search(r"kimden\s*:?\s*magazadan|magazamiz|magazamizda|dukkanimiz|ofisimiz|firmamiz", metin))


def baglam_hazirla(ilanlar: List[Dict]) -> Dict:
    """Bütün adaylar üzerinden: aynı açıklamanın farklı fiyatlı kopyaları ve kalkıp yeniden açılan ilanlar."""
    izler = defaultdict(list)
    for i in ilanlar:
        iz = _aciklama_izi(i.get("aciklama") or "")
        if iz:
            izler[iz].append(i)
    kopya = {}
    for grup in izler.values():
        fiyatlar = {round(i["fiyat"]) for i in grup}
        if len(grup) >= 2 and len(fiyatlar) >= 2 and not any(
                MAGAZA_MI(_a(f"{i.get('baslik') or ''} {i.get('aciklama') or ''}")) for i in grup):
            for i in grup:
                kopya[i["id"]] = len(grup) - 1
    basliklar = defaultdict(list)
    for i in ilanlar:
        basliklar[re.sub(r"\W+", " ", _a(i.get("baslik"))).strip()].append(i)
    yeniden = set()
    for grup in basliklar.values():
        if len(grup) < 2:
            continue
        for a in grup:
            for b in grup:
                if a is b or not a.get("son_gorulme") or not b.get("ilk_gorulme"):
                    continue
                # Aynı başlık tek başına yetmez ("Sony A7 III Body" çok yaygın): açıklama da aynı olmalı
                iz = _aciklama_izi(a.get("aciklama") or "")
                if iz and iz == _aciklama_izi(b.get("aciklama") or "") and \
                        abs(a["fiyat"] - b["fiyat"]) <= 0.02 * a["fiyat"] and a["son_gorulme"] < b["ilk_gorulme"]:
                    yeniden.add(b["id"])
    return {"aciklama_kopya": kopya, "yeniden": yeniden}


def guven_kurallari(ilan: Dict, baglam: Optional[Dict]) -> List[Dict]:
    from .pazarlik import ilan_yasi
    bulgular = []
    metin = _a(f"{ilan.get('baslik', '')}\n{ilan.get('aciklama', '')}")
    yas = ilan_yasi(ilan, metin, ilk_gorulme_de=False)  # yalnızca sitenin ilan tarihi: yeni depoda her ilan "yeni" olurdu
    if yas is not None and yas <= 2 and ilan.get("aykiri") == "dusuk" and (ilan.get("indirim") or 0) >= 0.25:
        bulgular.append({"kural": "guven", "puan": 15, "gerekce": f"{yas} günlük ilan ve piyasanın çok altında."})
    if baglam:
        n = baglam.get("aciklama_kopya", {}).get(ilan["id"])
        if n:
            bulgular.append({"kural": "guven", "puan": 10,
                             "gerekce": f"Aynı açıklama {n} başka ilanda farklı fiyatla yayında."})
        if ilan["id"] in baglam.get("yeniden", set()):
            bulgular.append({"kural": "guven", "puan": 10,
                             "gerekce": "Aynı başlık ve fiyatla daha önce yayından kalkmış bir ilan var; yeniden açılmış olabilir."})
    return bulgular


def META_DISI(aciklama) -> bool:
    a = (aciklama or "").strip()
    return bool(a) and not re.search(r"ilk adres sahibinden|sahibinden\.com'?da|alisveriste ilk adres", _a(a))


def guven_ozeti(ilan: Dict, bulgular: List[Dict]) -> Dict:
    """Kartta tek satır: artı işaretler (mağaza, fatura, garanti, elden teslim) ve şüphe bulguları."""
    metin = _a(f"{ilan.get('baslik', '')}\n{ilan.get('aciklama', '')}")
    arti = []
    if MAGAZA_MI(metin):
        arti.append("mağaza")
    if re.search(r"faturali|faturasi (var|mevcut)|e-?fatura", metin):
        arti.append("faturalı")
    if re.search(r"elden\s*(teslim|alabilir|satis|verilir)|gelip (gorebilir|alabilir)|yerinde (gorebilir|test)", metin):
        arti.append("elden teslim")
    if re.search(r"garanti", metin) and not re.search(r"garanti(si)?\s*(yok|bitti|bitmis)|garantisiz", metin):
        arti.append("garanti")
    skor = min(100, sum(b["puan"] for b in bulgular))
    sev = "dikkat" if skor >= 50 else "orta" if skor >= 25 else "iyi" if (arti or not bulgular) else "orta"
    if sev == "iyi" and not META_DISI(ilan.get("aciklama")):
        # Açıklaması okunmamış ilan için "iyi" denemez: şüphe bulunmaması bakılmadığı içindir (K-87)
        sev = "bilinmiyor"
    nedenler = [b["gerekce"] for b in sorted(bulgular, key=lambda b: -b["puan"])[:3]]
    return {"seviye": sev, "artilar": arti, "nedenler": nedenler}


def degerlendir(ilan: Dict, kopyalar: Optional[Dict[str, List[Dict]]] = None,
                ilan_nolari: Optional[List[int]] = None, baglam: Optional[Dict] = None) -> Dict:
    bulgular = fiyat_kurallari(ilan) + kalip_kurallari(ilan) + celiski_kurallari(ilan) + sablon_kurallari(ilan, ilan_nolari)
    bulgular += guven_kurallari(ilan, baglam)
    bulgular += (kopyalar or {}).get(ilan["id"], [])
    skor = min(100, sum(b["puan"] for b in bulgular))
    return {"skor": skor, "seviye": seviye(skor), "bulgular": bulgular,
            "guven": guven_ozeti(ilan, [b for b in bulgular if b["kural"] != "aciklama"])}
