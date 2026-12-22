"""Araç (otomobil, motosiklet) kapsamı (V15, K-75).

Vasıta ilanının değeri yıl, kilometre ve hasar kaydına bağlıdır. Ayrıştırılanlar: model yılı, km, Tramer (hasar
kaydı) tutarı, boyalı / lokal boyalı / değişen parça sayısı, ağır hasar (pert, çekme belgeli) kaydı, bakım geçmişi.
Ağır hasar kayıtlı ilan öneriye girmez; yüksek Tramer büyük eksi alır. Kilometre, yaşına göre beklenen kullanıma
(yılda 15.000 km) göre sınırlı (±6) puanlanır. Fiyat kıyası aynı model ve aynı yıl, yoksa üç yıllık dönem içinde.

Gerçek sahibinden vasıta sayfası örneği henüz yok: ayrıştırıcı ilan metni ve sahibinden'in bilinen alan
adlarıyla (Yıl, KM, Ağır Hasar Kayıtlı, Boya-değişen) yazıldı, sentetik fikstürle test edilir.
"""

import re
from datetime import date
from typing import Dict, List, Optional

YILLIK_KM = 15000
KM_EN_COK = 6
ARAC = re.compile(r"\b(araba|otomobil|oto|motosiklet|motorsiklet|motor(?= ?\d{2,4} ?cc)|kamyonet|minibus|panelvan|"
                  r"traktor|vasita|sedan|hatchback|suv)\b")
# Türkiye'de yaygın modeller (marka yazılmadan da araç sayılsın): ikinci el aramalarında en çok geçenler
MODEL = re.compile(r"\b(egea|linea|doblo|fiorino|tipo|punto|palio|albea|clio|megane|fluence|symbol|captur|kadjar|"
                   r"taliant|duster|sandero|logan|lodgy|jogger|corolla|auris|yaris|c-?hr|rav4|hilux|civic|jazz|"
                   r"cr-?v|hr-?v|accent|i10|i20|i30|elantra|tucson|bayon|kona|getz|focus|fiesta|mondeo|kuga|"
                   r"puma|courier|transit|tourneo|ranger|golf|polo|passat|jetta|tiguan|t-?roc|caddy|transporter|"
                   r"octavia|superb|fabia|scala|kamiq|karoq|kodiaq|astra|corsa|insignia|mokka|crossland|"
                   r"grandland|qashqai|juke|micra|navara|ceed|rio|sportage|stonic|picanto|leon|ibiza|arona|"
                   r"ateca|toledo|c-?elysee|c3|c4|c5 aircross|berlingo|partner|rifter|clio|kangoo|trafic|"
                   r"model [3ysx]|togg t10x|t10x|serisi|series|cla|gla|glc|a180|a200|c180|c200|c220|e180|e200|"
                   r"e220|e250|320i|320d|318i|520i|520d|x1|x3|x5|a3|a4|a6|q2|q3|q5|xc40|xc60|xc90|s60|s90|"
                   r"cbr|cb ?\d{3}|mt-?\d{2}|r25|r6|nmax|xmax|pcx|forza|vespa|ninja|z ?\d{3,4}|duke|"
                   r"africa twin|tracer|tenere|versys)\b")
MARKA = re.compile(r"\b(fiat|tofas|renault|dacia|toyota|honda|hyundai|ford|volkswagen|vw|skoda|opel|nissan|kia|"
                   r"seat|citroen|peugeot|bmw|mercedes|audi|volvo|tesla|togg|chery|mg|byd|suzuki|mazda|mitsubishi|"
                   r"jeep|land rover|porsche|mini cooper|yamaha|kawasaki|ktm|ducati|bajaj|kymco|sym|cfmoto)\b")


def arac_sorgusu_mu(sorgu_katli: str) -> bool:
    if ARAC.search(sorgu_katli) or MODEL.search(sorgu_katli):
        return True
    # "honda 2018", "renault 150.000 km": marka + yıl/km
    return bool(MARKA.search(sorgu_katli) and re.search(r"\b(19[89]\d|20[0-3]\d)\b|\bkm\b", sorgu_katli))


def yil_bul(ilan: Dict, metin: str) -> Optional[int]:
    y = ilan.get("yil")
    try:
        y = int(y) if y else None
    except (TypeError, ValueError):
        y = None
    if not y:
        m = re.search(r"\b(19[89]\d|20[0-3]\d)\s*(model|mdl|yil|cikisli)\b", metin) or \
            re.search(r"\b(model|yil)\s*:?\s*(19[89]\d|20[0-3]\d)\b", metin) or \
            re.search(r"^\D{0,40}\b(19[89]\d|20[0-3]\d)\b", metin)
        if m:
            y = int(next(g for g in m.groups() if g and g.isdigit()))
    return y if y and 1980 <= y <= date.today().year + 1 else None


def km_bul(ilan: Dict, metin: str) -> Optional[int]:
    k = ilan.get("km")
    try:
        if k:
            return int(k)
    except (TypeError, ValueError):
        pass
    m = re.search(r"\b(\d{1,3}(?:[.]\d{3})+|\d{3,7})\s*(km|kilometre)\b", metin) or \
        re.search(r"\b(km|kilometre)\s*:?\s*(\d{1,3}(?:[.]\d{3})+|\d{3,7})\b", metin)
    if not m:
        return None
    s = next(g for g in m.groups() if g and g[0].isdigit())
    n = int(s.replace(".", ""))
    return n if n <= 2_000_000 else None


def _sayi(s: str) -> int:
    return int(s.replace(".", ""))


def tramer_bul(metin: str) -> Optional[int]:
    """Tramer (sigorta hasar kaydı) tutarı TL; 'tramer yok/kaydı yok' 0; yazmıyorsa None. "Ağır hasar kaydı yok"
    Tramer kaydı yok demek değildir."""
    m = re.search(r"tramer\w*\s*(kaydi|tutari|bedeli)?\s*:?\s*(\d{1,3}(?:[.]\d{3})+|\d{3,7})\s*(tl|₺)?", metin) or \
        re.search(r"(\d{1,3}(?:[.]\d{3})+|\d{3,7})\s*(tl|₺)?\s*(lik|luk)?\s*tramer", metin)
    if m:
        s = next(g for g in m.groups() if g and g[0].isdigit())
        return _sayi(s)
    if re.search(r"tramer(siz|i yok| kaydi yok| yok)|(?<!agir )hasar kaydi (yok|bulunmamaktadir|bulunmuyor)|"
                 r"(?<!agir )hasar kayitsiz", metin):
        return 0
    return None


_SAYI_KELIME = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8}


def _parca_sayisi(desen: str, metin: str) -> Optional[int]:
    m = re.search(r"\b(\d{1,2}|" + "|".join(_SAYI_KELIME) + r")\s*(parca|adet)?\s*" + desen, metin)
    if not m:
        return None
    s = m.group(1)
    return int(s) if s.isdigit() else _SAYI_KELIME[s]


def hasar_bul(metin: str) -> Dict:
    d: Dict = {}
    if re.search(r"agir hasar\w*\s*(kaydi\s*)?(yok|bulunmamaktadir|bulunmuyor|hayir)|"
                 r"agir hasar kayitli\s*:?\s*hayir", metin):
        d["agir_hasar"] = False
    elif re.search(r"agir hasar(li| kayitli| kaydi)|\bpert\b|hurda belge\w*|cekme belge\w*|ruhsat iptal", metin):
        d["agir_hasar"] = True
    if re.search(r"(boyasiz|boya yok|orijinal boya|hatasiz|degisensiz boyasiz)", metin):
        d["boyali"] = 0
    else:
        n = _parca_sayisi(r"boya(li|nmis|nmistir)?\b", metin)
        if n is not None:
            d["boyali"] = n
    n = _parca_sayisi(r"lokal boya\w*", metin)
    if n is not None:
        d["lokal"] = n
    elif re.search(r"lokal boya", metin):
        d["lokal"] = 1
    if re.search(r"(degisensiz|degisen yok|degisen parca yok|hatasiz)", metin):
        d["degisen"] = 0
    else:
        n = _parca_sayisi(r"degis(en|mis|ti)\b", metin)
        if n is not None:
            d["degisen"] = n
    return d


def yapilandirma(ilan: Dict, metin: str) -> Dict:
    y = yil_bul(ilan, metin)
    if not y:
        return {}
    bas = y - (y % 3)
    return {"yil": y, "yil_bandi": f"{bas}–{bas + 2}"}


def eleme(ilan: Dict, metin: str) -> Optional[str]:
    if hasar_bul(metin).get("agir_hasar"):
        return "Ağır hasar kayıtlı (pert / çekme belgeli); öneriye girmez"
    return None


def puanlar(ilan: Dict, metin: str, bugun: Optional[date] = None) -> List[Dict]:
    bugun = bugun or date.today()
    out: List[Dict] = []

    def ekle(puan, yazi, tur):
        out.append({"puan": puan, "metin": yazi, "tur": tur})

    fiyat = ilan.get("fiyat") or 0
    yil, km = yil_bul(ilan, metin), km_bul(ilan, metin)
    if km is not None and yil:
        yas = max(1, bugun.year - yil + 1)
        beklenen = YILLIK_KM * yas
        fark = (beklenen - km) / 10000  # her 10.000 km fark 1 puan
        p = int(max(-KM_EN_COK, min(KM_EN_COK, round(fark))))
        km_t = f"{km:,}".replace(",", ".")
        b_t = f"{beklenen:,}".replace(",", ".")
        ekle(p, f"{km_t} km; {yil} model için beklenen ≈ {b_t} km" +
             (" (az kullanılmış)" if p > 0 else " (çok kullanılmış)" if p < 0 else ""), "kullanim")
    elif km is None:
        ekle(-2, "Kilometre yazmıyor", "bilgi")
    t = tramer_bul(metin)
    if t is not None:
        sinir = max(50000, 0.15 * fiyat)
        if t == 0:
            ekle(4, "Tramer (hasar) kaydı yok", "durum")
        else:
            t_t = f"{t:,}".replace(",", ".")
            p = -3 if t <= 20000 else -8 if t <= sinir else -30
            ekle(p, f"Tramer kaydı {t_t} TL" + (" (yüksek)" if p == -30 else ""), "hasar")
    h = hasar_bul(metin)
    if h.get("boyali") == 0 and h.get("degisen") == 0:
        ekle(5, "Boyasız, değişensiz", "durum")
    else:
        if h.get("boyali"):
            ekle(-min(10, 2 * h["boyali"]), f"{h['boyali']} parça boyalı", "hasar")
        if h.get("lokal"):
            ekle(-min(4, h["lokal"]), f"{h['lokal']} parça lokal boyalı", "hasar")
        if h.get("degisen"):
            ekle(-min(16, 4 * h["degisen"]), f"{h['degisen']} parça değişen", "hasar")
        if h.get("boyali") == 0:
            ekle(2, "Boyasız", "durum")
        if h.get("degisen") == 0:
            ekle(2, "Değişensiz", "durum")
    if re.search(r"(yetkili )?servis bakimli|bakimlari (yetkili )?servis|bakimlari (tam|eksiksiz|zamaninda)|"
                 r"bakimi (yeni )?yapildi", metin):
        ekle(2, "Bakımları yapılmış", "ozellik")
    if re.search(r"\b(motor|sanziman|vites kutusu)\w*\s*(sorun\w*|arizali|yag (yakiyor|eksiltiyor)|ses yapiyor)", metin):
        ekle(-15, "Motor/şanzıman sorunu", "hasar")
    return out
