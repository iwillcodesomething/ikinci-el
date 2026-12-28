"""Ürün kategorisi ve kategoriye özel kurallar (K-48).

Ekrem'in hedefi: ürün adını yaz, tek en iyi teklifi al. Bu yüzden kurallar sorgudan kendiliğinden seçilir:
telefon, tablet, dizüstü, fotoğraf makinesi, oyun konsolu, akıllı saat ya da genel. Her kategori için:
- hangi artı/eksi kuralların geçerli olduğu (deklanşör yalnızca fotoğraf makinesinde, iCloud kilidi telefonda...),
- açıklama okununca kazanılabilecek en yüksek artı (sınır hesabı, "hiçbir iyi ilanı kaçırmama"),
- fiyat kıyasının hangi yapılandırma içinde yapılacağı (hafıza, bağlantı, işlemci/RAM/SSD...),
- lensli set gruplamasının açık olup olmadığı.
"""

import re
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from .normalize import hafiza_bul, katla, marka_bul, model_bul, ram_bul

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def _k(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


KATEGORI_ADI = {"telefon": "telefon", "tablet": "tablet", "dizustu": "dizüstü bilgisayar",
                "fotograf": "fotoğraf makinesi / kamera", "konsol": "oyun konsolu", "saat": "akıllı saat",
                "masaustu": "masaüstü bilgisayar", "ekran_karti": "ekran kartı", "islemci": "işlemci",
                "lens": "objektif / lens", "kulaklik": "kulaklık / ses", "tv": "televizyon", "monitor": "monitör",
                "ev_aleti": "ev aleti", "bisiklet": "bisiklet / scooter", "mobilya": "mobilya",
                "koleksiyon": "koleksiyon / oyuncak", "giyim": "giyim / ayakkabı", "arac": "araç (otomobil / motosiklet)",
                "genel": "genel ürün"}

TABLET = re.compile(r"\b(ipad|tablet|matepad|mi ?pad|xiaomi pad|redmi pad|galaxy tab|tab ?[sa]\d|lenovo tab|"
                    r"surface (pro|go))\b")
DIZUSTU = re.compile(r"\b(macbook|laptop|notebook|dizustu|ultrabook|thinkpad|thinkbook|ideapad|yoga|legion|loq|"
                     r"zenbook|vivobook|expertbook|rog|tuf|xps|inspiron|latitude|vostro|alienware|omen|victus|"
                     r"pavilion|elitebook|probook|envy|spectre|aspire|nitro|predator|swift|tulpar|abra|semruk|"
                     r"surface laptop|katana|stealth|raider|galaxy book|matebook|redmibook)\b")
SAAT = re.compile(r"\b(watch|saat|band|fit ?\d|gear s\d)\b")
KONSOL = re.compile(r"\b(ps[345]|playstation|xbox|nintendo|switch|steam ?deck|rog ally|legion go|"
                    r"(oyun |el )konsol\w*|konsol(u|lar\w*)?(?!\s*masa))\b")
FOTOGRAF = re.compile(
    r"\b(fotograf makinesi|kamera|camera|dslr|aynasiz|mirrorless|gopro|insta ?360|dji(?! drone$)|osmo|pocket \d|"
    r"eos|alpha|lumix|fujifilm|fuji|nikon|canon|olympus|om-?\d|pentax|leica|hasselblad|ricoh|"
    r"a7\w*|a6\d{3}|a9\w*|a1\b|zv-?\w+|rx\d+\w*|fx\d+|x-?t\d+|x-?s\d+|x-?h\d|x-?e\d|x100\w*|gfx|"
    r"r\d{1,2}\b|r\d{2,3}\b|\d{2,4}d\b|z ?\d{1,2}\b|z\d{2}\b|d\d{3,4}\b|gh\d|g\d{2,3}\b|s5\w*|fz\d+)\b")


@lru_cache(maxsize=256)
def kategori_bul(sorgu: str) -> str:
    """Sorgudan kategori. Belirsizse 'genel' (genel kurallar, lensli set gruplaması açık)."""
    k = _k(sorgu)
    if not k.strip():
        return "genel"
    if AKSESUAR_SORGU.search(k):
        return "genel"  # aranan şeyin kendisi aksesuar (kılıf, kablo...): cihaz kuralları uygulanmaz (K-53)
    from . import arac as _arac
    if not re.search(r"\bbebek\b|\boyuncak\b|\bmaket\b|\bdiecast\b|\bhot ?wheels\b", k) and (
            _arac.ARAC.search(k) or (_arac.MARKA.search(k) and (_arac.MODEL.search(k) or _arac.arac_sorgusu_mu(k)))):
        return "arac"  # V15 (K-75): "ford puma 2020" giyim (puma), "yamaha r6" fotoğraf (r6) sayılmasın
    if TABLET.search(k):
        return "tablet"
    if DIZUSTU.search(k):
        return "dizustu"
    for ad, desen in GENIS_ONCE:
        if desen.search(k):
            return ad
    if KONSOL.search(k):
        return "konsol"
    if SAAT.search(k):
        return "saat"
    for ad, desen in GENIS_SONRA:
        if desen.search(k):
            return ad
    model = model_bul(sorgu, marka_bul(sorgu))
    if model and re.search(r"iphone|galaxy (s|a|m|note|z)|redmi|poco|xiaomi|pixel|huawei|oppo", model):
        return "telefon"
    if re.search(r"\b(iphone|telefon|galaxy [sazm]\d|redmi|poco|pixel|honor|oneplus|realme|vivo|oppo|nothing phone)\b", k):
        return "telefon"
    if LENS.search(k) and not GOVDE.search(k):
        return "lens"
    if FOTOGRAF.search(k):
        return "fotograf"
    if _arac.arac_sorgusu_mu(k):
        return "arac"
    return "genel"


# ---------------- Yapılandırma (fiyat kıyası aynı yapılandırma içinde) ----------------
def baglanti_bul(metin: str) -> Optional[str]:
    """Tablette hücresel (LTE/5G/SIM) ya da yalnızca Wi-Fi."""
    k = _k(metin)
    if re.search(r"\b(lte|4g|5g|cellular|hucresel|sim kart(li)?|simli|sim girisli|wifi ?\+ ?cellular)\b", k):
        return "hucresel"
    if re.search(r"\bwi-?fi\b|\bwifi\b", k):
        return "wifi"
    return None


# Telefonda kayıt durumu (K-50): yurt dışı / pasaport kaydı / süresi biten cihaz Türkiye'de kayıtlı cihazla
# kıyaslanmaz (kayıt harcı ya da hattın kapanması fiyatı başka bir ürün yapar).
KAYITLI = re.compile(
    r"alindigi yer\s*:?\s*yurt ?ici|(imei|e-?devlet|btk)\s*(kayitli|kaydi (var|yapil\w*)|kayit\w*\s*yapil\w*)|"
    r"kayitli (cihaz|telefon|imei)|(kayit|kayit ucreti|kayit harci|harc\w*)\s*(odendi|odenmis|yatirildi|yapildi)|"
    r"kaydi yapildi|kayit yaptirildi|apple turkiye|turkiye garanti\w*|\b(tr|turkiye)\s*(cihaz\w*|urun\w*|model\w*)\b|"
    r"\btr\b(?=\s*(\n|$))")
KAYITSIZ = re.compile(
    r"alindigi yer\s*:?\s*yurt ?disi|\by\.?\s?d\b|yurt ?disi\w*|kullanima acik|pasaport\w*|kayitsiz|kayit disi|"
    r"(imei|e-?devlet)\s*kaydi\s*(yok|yapilmadi)|kaydi yok|"
    r"sure(si)?\s*(bitik|bitti|doldu|dolmus|dolacak)|\d+\s*gun\s*(sonra|icinde)\s*(acik|kapan\w*)|kapanacak|"
    r"\b(abd|amerika|dubai|almanya|ingiltere|japonya|hong ?kong)\s*('?dan|'?den|cihaz\w*|model\w*|versiyon\w*|mense\w*)")


def kayit_bul(metin: str) -> Optional[str]:
    """'kayitli', 'kayitsiz' ya da None (yazmıyor). Kayıt harcı ödenmiş yurt dışı cihaz kayıtlıdır."""
    k = _k(metin)
    kayitli = KAYITLI.search(k)
    kayitsiz = _ilk(KAYITSIZ.pattern, k)
    if kayitli and (not kayitsiz or re.search(r"harc|kayit (ucreti|harci)|imei kayitli|e-?devlet kayitli|kaydi yapil", k)):
        return "kayitli"
    if kayitsiz:
        return "kayitsiz"
    return None


def cip_bul(metin: str) -> Optional[str]:
    """Dizüstü işlemcisi: 'm2', 'm3 pro', 'i7-12', 'ryzen7-6', 'ultra7'."""
    k = _k(metin)
    m = re.search(r"\bm([1-5])\s*(pro|max|ultra)?\b", k)
    if m and re.search(r"macbook|apple|\bmac\b|ipad|\bm[1-5]\s*(cip|chip|islemci)", k + " " + k):
        return "m" + m.group(1) + (" " + m.group(2) if m.group(2) else "")
    m = re.search(r"\bcore\s*ultra\s*([579])\b|\bultra\s*([579])\s*\d{3}", k)
    if m:
        return "ultra" + (m.group(1) or m.group(2))
    m = re.search(r"\bi([3579])[\s-]*(\d{4,5})[a-z]{0,2}\b", k)
    if m:
        nesil = m.group(2)[:2] if m.group(2).startswith("1") else m.group(2)[:1]
        return f"i{m.group(1)}-{nesil}"
    m = re.search(r"\bi([3579])\b[^.\n]{0,25}?(\d{1,2})\s*\.?\s*(nesil|gen)", k)
    if m:
        return f"i{m.group(1)}-{m.group(2)}"
    m = re.search(r"\bi([3579])\b", k)
    if m:
        return f"i{m.group(1)}"
    m = re.search(r"\bryzen\s*([3579])\s*(\d)(\d{3})", k)
    if m:
        return f"ryzen{m.group(1)}-{m.group(2)}"
    m = re.search(r"\bryzen\s*([3579])\b", k)
    if m:
        return f"ryzen{m.group(1)}"
    return None


def ekran_bul(metin: str) -> Optional[int]:
    m = re.search(r"\b(1[0-8])(?:[.,](\d))?\s*(inc|inch|\"|''|”)", _k(metin))
    return int(m.group(1)) if m else None


def ekran_karti_bul(metin: str) -> Optional[str]:
    m = re.search(r"\b(rtx|gtx|rx)\s*-?\s*(\d{3,4})\b", _k(metin))
    return f"{m.group(1)}{m.group(2)}" if m else None


def yapilandirma(ilan: Dict, kat: str) -> Dict:
    """İlanın yapılandırması (başlık öncelikli, sonra açıklama)."""
    metin = f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}"
    y = {"hafiza": ilan.get("hafiza_gb")}
    if kat == "tablet":
        y["baglanti"] = baglanti_bul(ilan.get("baslik") or "") or baglanti_bul(ilan.get("aciklama") or "")
    if kat == "telefon" or (kat == "tablet" and y.get("baglanti") == "hucresel"):
        y["kayit"] = kayit_bul(metin)
    if kat in ("dizustu", "masaustu"):
        y["cip"] = cip_bul(ilan.get("baslik") or "") or cip_bul(ilan.get("aciklama") or "")
        y["ram"] = ram_bul(ilan.get("baslik") or "") or ram_bul(ilan.get("aciklama") or "")
        y["ekran"] = ekran_bul(metin)
        y["gpu"] = ekran_karti_bul(metin)
    y.update(genis_yapilandirma(ilan, kat))
    return y


# Kıyas seviyeleri: en ayrıntılıdan genele; en az 3 benzer ilanı olan ilk seviye kullanılır.
KIYAS_SEVIYELERI = {
    "telefon": [("hafiza",)],
    "tablet": [("hafiza", "baglanti"), ("hafiza",)],
    "dizustu": [("cip", "ram", "hafiza", "gpu"), ("cip", "ram", "hafiza"), ("cip", "ram"), ("cip",)],
    "saat": [("hafiza",)],
    "konsol": [("hafiza",)],
    "fotograf": [],
    "genel": [("hafiza",)],
}
ALAN_ADI = {"hafiza": "GB", "baglanti": "", "cip": "", "ram": "GB RAM", "gpu": "", "ekran": "inç"}


def seviye_adi(alanlar: Tuple[str, ...], y: Dict) -> str:
    parcalar = []
    for a in alanlar:
        v = y.get(a)
        if a == "hafiza":
            parcalar.append(f"{v} GB")
        elif a == "ram":
            parcalar.append(f"{v} GB RAM")
        elif a == "baglanti":
            parcalar.append("hücresel" if v == "hucresel" else "Wi-Fi")
        elif a == "kayit":
            parcalar.append("kayıtlı" if v == "kayitli" else "kayıtsız/yurt dışı")
        elif a == "kume":
            parcalar.append(" ".join(w.upper() if re.search(r"\d", w) else w.capitalize() for w in str(v).split()))
        elif a == "cip":
            parcalar.append(str(v).upper() if str(v).startswith("m") else str(v))
        elif a in ALAN_BICIM:
            parcalar.append(ALAN_BICIM[a].format(v))
        else:
            parcalar.append(str(v).upper())
    return ", ".join(parcalar)


def sorgu_yapilandirmasi(sorgu: str, kat: str) -> Dict:
    """Sorguda açıkça yazan yapılandırma (bunlara uymayan ilan elenir)."""
    y = {"hafiza": hafiza_bul(sorgu)}
    if kat == "tablet":
        y["baglanti"] = baglanti_bul(sorgu)
    if kat == "dizustu":
        y["cip"] = cip_bul(sorgu)
        y["ram"] = ram_bul(sorgu)
    if kat == "arac":
        m = re.search(r"\b(19[89]\d|20[0-3]\d)\b", _k(sorgu))
        if m:
            y["yil"] = int(m.group(1))
    if kat in ("giyim", "tv", "monitor", "lens", "ekran_karti", "bisiklet"):
        g = genis_yapilandirma({"baslik": sorgu}, kat)
        for alan in ("beden", "inc", "mount", "vram", "jant"):
            if g.get(alan):
                y[alan] = g[alan]
        if kat == "giyim" and not y.get("beden"):
            # "nike air force 1 42": sondaki 34–48 arası sayı ayakkabı numarasıdır
            m = re.search(r"\b(3[4-9]|4[0-8])(?:[.,]5)?\s*$", _k(sorgu))
            if m:
                y["beden"] = m.group(0).strip().replace(",", ".")
    return {a: v for a, v in y.items() if v}


# ---------------- Kategoriye özel artı/eksi ----------------
OLUMSUZ = r"\s*(yok|yoktur|bulunmuyor|bulunmamakta|degil|mevcut degil)\b"


def _olumlu_mu(metin: str, m) -> bool:
    """Eşleşmenin hemen ardından 'yok/değil' gelmiyorsa ve önünde 'hiç' yoksa gerçektir."""
    kuyruk = metin[m.end():m.end() + 40]
    if re.match(r"[\w']{0,5}" + OLUMSUZ, kuyruk):
        return False
    # "madencilikte hiç kullanılmadı", "kaza yapılmadı", "darbe görmedi"
    if re.match(r"[\w']{0,5}\s*(hic\s+)?(\w+\s+)?(kullanilmadi|yapilmadi|olmadi|gormedi|girmedi|yasamadi|"
                r"kullanilmamis|gormemis|yasamamis|almadi|almamis)\b", kuyruk):
        return False
    if re.search(r"\b(hic|hicbir)\s+\w*\s*$", metin[max(0, m.start() - 15):m.start()]):
        return False
    return True


def _ilk(desen: str, metin: str):
    for m in re.finditer(desen, metin):
        if _olumlu_mu(metin, m):
            return m
    return None


def _dongu(metin: str) -> Optional[Tuple[int, str]]:
    """Dizüstü pil şarj döngüsü: "döngü sayısı 120", "87 döngü", "cycle count 300"."""
    m = re.search(r"(dongu|cycle)\s*(sayisi|count)?\s*:?\s*(\d{1,4})\b", metin) or \
        re.search(r"\b(\d{1,4})\s*(sarj\s*)?(dongu|cycle)", metin)
    if not m:
        return None
    n = int(m.group(3) if m.re.pattern.startswith("(dongu") else m.group(1))
    if not 0 <= n <= 3000:
        return None
    for sinir, puan in ((100, 4), (300, 2), (500, 0), (800, -3)):
        if n <= sinir:
            break
    else:
        puan = -6
    return (puan, f"Pil şarj döngüsü {n}" + (" (az)" if puan > 0 else " (çok)" if puan < 0 else ""))


def ozel_puanlar(metin: str, kat: str) -> List[Dict]:
    """Kategoriye özel maddeler; metin katlanmış (ASCII) başlık + açıklamadır."""
    return _ozel_temel(metin, kat) + genis_puanlar(metin, kat)


def _ozel_temel(metin: str, kat: str) -> List[Dict]:
    out: List[Dict] = []

    def ekle(puan, yazi, tur):
        out.append({"puan": puan, "metin": yazi, "tur": tur})

    if kat in ("telefon", "tablet", "saat"):
        kilit = _ilk(r"(icloud|apple ?id|google hesab\w*|frp|samsung hesab\w*|hesap)\s*(kilit\w*|kilidi var|"
                     r"acik kal\w*|kapatilamiyor|bagli kal\w*|takili)", metin)
        temiz = re.search(r"(icloud|hesap|frp)\w*\s*(kilidi\s*)?(yok|temiz|acik degil|kapali|cikis\w*|"
                          r"cikildi|sifirlandi)|(icloud|hesaplar)\w*\s*(dan|den)\s*cik", metin)
        if kilit:
            ekle(-40, "iCloud/hesap kilidi var (cihaz kullanılamayabilir)", "hasar")
        elif temiz:
            ekle(2, "iCloud/hesap kilidi yok deniyor", "ozellik")
        if _ilk(r"(face ?id|touch ?id|parmak izi)\s*(yok|calismiyor|arizali|gitti|gitmis|devre disi|bozuk)", metin):
            ekle(-20, "Face ID / parmak izi çalışmıyor", "hasar")
        if _ilk(r"ekran\w*\s+([\w']+\s+){1,3}(degis(ti|mis|tir|tirildi)\w*)", metin) and \
                not re.search(r"ekrani?\s*degis", metin):
            # "EKRANI APPLE'DAN SERVİSTEN DEĞİŞMİŞTİR": araya kelime giren ekran değişimi
            ekle(-14 if not re.search(r"apple|yetkili servis|orijinal", metin) else -8,
                 "Ekranı değişmiş" + (" (yetkili serviste, orijinal parça)" if re.search(r"apple|yetkili servis|orijinal", metin)
                                      else " (orijinal ekran olmayabilir)"), "hasar")
        if _ilk(r"(bilinmeyen|orijinal olmayan|orjinal olmayan)\s*(parca|ekran|pil|batarya)|parca gecmisi", metin):
            ekle(-10, "Bilinmeyen/orijinal olmayan parça uyarısı", "hasar")
        if re.search(r"true ?tone\s*(yok|calismiyor|kapali|gitti)", metin):
            ekle(-5, "True Tone çalışmıyor (ekran değişimi belirtisi)", "hasar")
        if re.search(r"pasaport(la|tan)?\s*(kayit|kayitli|ile kayit)|kayit suresi", metin):
            ekle(-6, "Pasaportla kayıtlı (süresi dolunca hat kapanabilir)", "ozellik")
    if kat in ("dizustu", "masaustu"):
        d = _dongu(metin) if kat == "dizustu" else None
        if d:
            ekle(d[0], d[1], "pil")
        if _ilk(r"(service battery|pil servis\w*|batarya servis\w*|pil uyari\w*|servis onerilir)", metin):
            ekle(-6, "Pil servis uyarısı veriyor", "hasar")
        if _ilk(r"(anakart|klavye|kasa|kapak|mentese|hoparlor)\s*(degisti|degismis|degistirildi)", metin):
            ekle(-8, "Parça değişmiş (anakart/klavye/kasa)", "hasar")
        if _ilk(r"(mentese|menteseler)\s*(kirik|gevsek|sorunlu)|(fan)\s*(sesli|gurultulu|arizali)", metin):
            ekle(-6, "Menteşe ya da fan sorunu", "hasar")
    if kat == "konsol":
        if re.search(r"(\b[2-4]|iki|uc|dort)\s*(adet\s*)?(orijinal\s*)?(kol|kontroller|controller|dualsense|joystick|joycon)"
                     r"|(ekstra|ilave|yedek|ikinci|fazladan)\s*(kol|kontroller|controller|dualsense|joycon)", metin):
            ekle(3, "Ek kol (kontroller)", "ekstra")
        if re.search(r"\bdrift\b|kayma yap|analog\s*kay", metin) and _ilk(r"drift|kayma|kay", metin):
            ekle(-5, "Kolda drift (kayma) var", "hasar")
        if re.search(r"\b\d{1,2}\s*(adet\s*)?oyun|oyun(lar)?\s*(hediye|dahil|ile)", metin):
            ekle(1, "Oyun dahil", "ekstra")
    return out


# Açıklama okununca kazanılabilecek en yüksek toplam artı (sınır hesabı; K-42, K-48).
# Ortak: garanti 14 + fatura 4 + kutu 3 + durum 8 + "kusursuz" 6 + yaş 3 + ekstralar 6 = 44
ORTAK_EN_COK = 14 + 4 + 3 + 8 + 6 + 3 + 6
EN_COK_ARTI = {
    "fotograf": ORTAK_EN_COK + 5,                   # deklanşör
    "telefon": ORTAK_EN_COK + 4 + 3 + 2 + 2 + 2,    # pil sağlığı, IMEI, kalem, kılıf/klavye, iCloud temiz
    "tablet": ORTAK_EN_COK + 4 + 3 + 2 + 2 + 2,
    "dizustu": ORTAK_EN_COK + 4 + 4 + 2,            # pil sağlığı, döngü, kılıf/klavye
    "konsol": ORTAK_EN_COK + 3 + 1,                 # ek kol, oyun (ekstralar sınırı ayrı)
    "saat": ORTAK_EN_COK + 4 + 2,
    "genel": ORTAK_EN_COK + 5 + 4 + 3 + 2 + 2,      # bilinmeyen ürün: tüm genel kurallar açık
}

# Hangi genel kural hangi kategoride geçerli (sınırın gerçekçi kalması için)
KURALLAR = {
    "shutter": {"fotograf", "genel"},
    "pil": {"telefon", "tablet", "dizustu", "saat", "genel"},
    "imei": {"telefon", "tablet", "genel"},
    "kalem": {"telefon", "tablet", "genel"},
    "kilif": {"telefon", "tablet", "dizustu", "genel"},
    "set": {"fotograf", "genel"},
}


# Kategori yolu uyumu (K-54): başlığında aranan kelime olmayan bir ilan ancak sahibinden kategori yolu aranan ürün
# türüne uyuyorsa "model belirsiz" sayılır (açıklama okununca doğrulanır). Uymuyorsa başka bir aramanın ilanıdır.
KATEGORI_YOLU = {
    "telefon": r"cep telefonu", "tablet": r"tablet", "dizustu": r"dizustu|notebook|laptop",
    "masaustu": r"masaustu|bilgisayar", "ekran_karti": r"bilgisayar|donanim|ekran kart", "islemci": r"bilgisayar|donanim|islemci",
    "fotograf": r"fotograf|kamera", "lens": r"fotograf|objektif|lens", "konsol": r"konsol|oyun",
    "saat": r"saat|giyilebilir", "kulaklik": r"kulaklik|ses|hoparlor|elektronik", "tv": r"televizyon|\btv\b|goruntu",
    "monitor": r"monitor|bilgisayar", "ev_aleti": r"ev elektronik|beyaz esya|ev alet|kucuk ev|supurge|mutfak",
    "bisiklet": r"bisiklet|scooter|elektrikli araclar|sira disi", "mobilya": r"mobilya|dekorasyon|ofis",
    "koleksiyon": r"koleksiyon|hobi|oyuncak|antika", "giyim": r"giyim|ayakkabi|moda",
}


def yol_uyumlu(url: str, kat: str) -> bool:
    from .tur import url_yolu
    desen = KATEGORI_YOLU.get(kat)
    return bool(desen and re.search(desen, url_yolu(url)))


def kural_acik(kural: str, kat: str) -> bool:
    return kat in KURALLAR.get(kural, {kat})
DOGRULANMIS_ONERI = {"telefon", "tablet"}  # öneri açıklaması okunmuş ilandan seçilir (K-50)
# sahibinden ilan adresindeki kategori yolu aksesuar/parça ise ilan cihazın kendisi değildir (K-50):
# "cep-telefonu-aksesuar-aksesuar", "cep-telefonu-aksesuar-yedek-parca", "fotograf-kamera-aksesuarlar".
# Cihazın kendi yolu ("cep-telefonu-aksesuar-cep-telefonu") ortada "aksesuar" içerebilir; yalnızca son parça bakılır.
AKSESUAR_YOLU = re.compile(r"aksesuar(lar|lari)?$|yedek-parca$|kilif\w*$|kablo\w*$|sarj\w*$|ekran-koruyucu\w*$")


def aksesuar_yolu_mu(kategori_yolu: Optional[str]) -> bool:
    return bool(kategori_yolu) and bool(AKSESUAR_YOLU.search(kategori_yolu))


# =====================================================================================================
# K-53: geniş ürün yelpazesi. Ekrem: "HEEER türlü denk gelebilecek olası ürünleri düşünerek yap".
# Her tür için: tanıma, yapılandırma (kıyas grubu), artı/eksi kuralları, sınır hesabı için en yüksek artı.
# Tanınmayan ürün "genel" kurallarla çalışır. Araçlar (otomobil, motosiklet) V15'ten beri kendi kurallarıyla (arac.py).
# =====================================================================================================
AKSESUAR_SORGU = re.compile(r"\b(kilif\w*|kablo(?!suz)\w*|sarj (aleti|cihazi|kablosu|adaptoru)|adaptor\w*|ekran koruyucu|"
                            r"temperli cam|kordon\w*|kayis\w*|lens kapag\w*|parasoley|powerbank)\b")
ARAC = re.compile(r"\b(araba|otomobil|motosiklet|motorsiklet|kamyonet|minibus|traktor)\b")
GOVDE = re.compile(r"\b(a7\w*|a6\d{3}|a9\w*|zv-?e?\d+\w*|eos (r\w*|\d+d)|r[5-8]\b|rp\b|z ?[5-9]\b|z\d{2}\b|x-?t\d+|"
                   r"x-?s\d+|x-?h\d|d\d{3,4}\b|gh\d|s5\w*|body|govde|fotograf makinesi)\b")
LENS = re.compile(r"\b(\d{1,3}(-\d{1,3})?\s*mm|objektif\w*|lens\b|sigma\b|tamron|samyang|viltrox|tokina|laowa|"
                  r"7artisans|sirui|ttartisan|f\s*/?\s*[1-5][.,]\d|"
                  # "sony 28-70", "canon 24-105": marka + odak aralığı, "mm" yazılmasa da objektiftir (K-86)
                  r"(sony|canon|nikon|fuji\w*|panasonic|lumix|olympus|om system)\s+(fe\s+|ef\s+|rf\s+|z\s+)?"
                  r"\d{2,3}\s*-\s*\d{2,3}\b)")
GENIS_ONCE = [
    ("masaustu", re.compile(r"\b(masaustu|oyun bilgisayari|gaming pc|toplama (pc|bilgisayar)|hazir sistem|"
                            r"all ?in ?one|imac|mac mini|mac studio|mac pro)\b")),
    ("ekran_karti", re.compile(r"\b(rtx ?\d{4}\w*|gtx ?\d{3,4}\w*|radeon|rx ?\d{3,4}\w*|arc a\d{3}|ekran karti|gpu)\b")),
    ("islemci", re.compile(r"\b(ryzen ?[3579] ?\d{4}\w*|core ?i[3579][- ]?\d{4,5}\w*|i[3579]-\d{4,5}\w*|"
                           r"core ultra ?\d|islemci|cpu)\b")),
]
GENIS_SONRA = [
    ("kulaklik", re.compile(r"\b(airpods\w*|kulaklik\w*|headphone\w*|earbud\w*|buds ?\w*|wh-?1000xm\d|wf-?1000xm\d|"
                            r"quietcomfort|qc ?\d{2}|beats|freebuds|soundcore|hoparlor|soundbar|jbl (tune|live|flip|"
                            r"charge|go)\w*|bose|marshall|sennheiser)\b")),
    ("mobilya", re.compile(r"\b(koltuk\w*|kanepe|masa(si)?|sandalye\w*|dolap\w*|yatak|baza|gardirop|sehpa|"
                           r"kitaplik|tv unitesi|berjer|yemek odasi|yatak odasi|ofis koltugu|komodin|konsol masa)\b")),
    ("tv", re.compile(r"\b(televizyon|tv|oled|qled|smart tv|android tv|google tv)\b")),
    ("monitor", re.compile(r"\b(monitor|monitoru)\b")),
    ("ev_aleti", re.compile(r"\b(supurge\w*|dyson|roborock|roomba|airfryer|air fryer|fritoz|kahve makinesi\w*|"
                            r"espresso|nespresso|delonghi|blender|mikser|camasir makinesi|bulasik makinesi|buzdolabi|"
                            r"firin|klima|utu|sac kurutma|airwrap|thermomix|tost makinesi|su sebili|nem alma)\b")),
    ("bisiklet", re.compile(r"\b(bisiklet\w*|scooter\w*|kickscooter|e-?scooter|ninebot|segway|e-?bike|mtb|bmx|"
                            r"patinet|hoverboard|kaykay|skateboard|longboard|m365|kugoo|navee|dualtron|kaabo|"
                            r"inokim|onvo|citymate|hifree|iscooter|hoverway|gotrax|crony|globber)\b")),
    ("koleksiyon", re.compile(r"\b(lego|figur\w*|funko|pokemon|kart koleksiyon\w*|pul|madeni para|hatira para|antika|"
                              r"plak|vinyl|koleksiyon\w*|hot ?wheels|diecast|maket)\b")),
    ("giyim", re.compile(r"\b(ayakkabi\w*|sneaker\w*|bot|cizme|terlik|mont|kaban|ceket|elbise|gomlek|pantolon|jean|"
                         r"kot|sweatshirt|hoodie|tisort|t-?shirt|etek|canta\w*|nike|adidas|new balance|jordan|yeezy|"
                         r"converse|vans|salomon|north face|puma|asics|timberland)\b")),
]

ALAN_BICIM = {"tur": "{}", "marka": "{} marka", "guc": "{} motor", "vram": "{} GB VRAM", "mount": "{} yuvası", "inc": "{} inç", "coz": "{}", "hz": "{} Hz",
              "jant": "{} jant", "beden": "beden {}", "yil": "{} model", "yil_bandi": "{} arası"}

MOUNT = [("e", r"\b(sony )?(fe|e[- ]?mount|e yuvasi)\b"), ("rf", r"\brf\b|\brf-?s\b"), ("ef", r"\bef\b|\bef-?s\b"),
         ("z", r"\bnikon z\b|\bz ?mount\b|\bz yuvasi\b"), ("f", r"\bnikon f\b|\baf-?s\b|\baf-?p\b"),
         ("x", r"\bfuji(film)? x\b|\bxf\b|\bx ?mount\b"), ("l", r"\bl ?mount\b"), ("m43", r"\bm ?4/3\b|micro four")]


def genis_yapilandirma(ilan: Dict, kat: str) -> Dict:
    baslik = _k(ilan.get("baslik") or "")
    metin = baslik + "\n" + _k(ilan.get("aciklama") or "")
    y: Dict = {}
    if kat == "ekran_karti":
        m = re.search(r"\b(\d{1,2})\s*gb\b", baslik) or re.search(r"\b(\d{1,2})\s*gb\s*(gddr\d\w*|vram|bellek)", metin)
        y["vram"] = int(m.group(1)) if m and 2 <= int(m.group(1)) <= 48 else None
    if kat == "masaustu":
        y["gpu"] = ekran_karti_bul(metin)
    if kat == "lens":
        for ad, desen in MOUNT:
            if re.search(desen, metin):
                y["mount"] = ad
                break
    if kat in ("tv", "monitor"):
        m = re.search(r"\b(\d{2,3})(?:[.,]\d)?\s*(inc\w*|inch|\"|''|”|ekran)", metin)
        y["inc"] = int(m.group(1)) if m and 15 <= int(m.group(1)) <= 120 else None
        c = re.search(r"\b(8k|4k|uhd|qhd|2k|fhd|full hd|1080p|1440p)\b", metin)
        if c:
            y["coz"] = {"uhd": "4k", "full hd": "fhd", "1080p": "fhd", "1440p": "qhd", "2k": "qhd"}.get(
                c.group(1), c.group(1)).upper()
        h = re.search(r"\b(\d{2,3})\s*hz\b", metin)
        y["hz"] = int(h.group(1)) if (h and kat == "monitor") else None
    if kat == "bisiklet":
        m = re.search(r"\b(\d{2}(?:[.,]5)?)\s*(jant|inc|\")", metin)
        y["jant"] = m.group(1).replace(",", ".") if m else None
    if kat == "arac":
        from . import arac as _arac
        y.update(_arac.yapilandirma(ilan, metin))
    if kat == "giyim":
        m = re.search(r"\b(\d{2}(?:[.,]5)?)\s*(numara|no\b|beden)|\b(numara|beden|eu)\s*:?\s*(\d{2}(?:[.,]5)?)\b", metin)
        if m:
            y["beden"] = (m.group(1) or m.group(4)).replace(",", ".")
        else:
            h = re.search(r"\b(xxs|xs|s|m|l|xl|xxl|xxxl|3xl)\s*beden|\bbeden\s*:?\s*(xxs|xs|s|m|l|xl|xxl|xxxl|3xl)\b", metin)
            if h:
                y["beden"] = (h.group(1) or h.group(2)).upper()
    return {a: v for a, v in y.items() if v}


KIYAS_SEVIYELERI.update({
    "masaustu": [("gpu", "cip", "ram"), ("gpu",), ("cip",)],
    "ekran_karti": [("vram",)],
    "islemci": [],
    "lens": [("mount",)],
    "kulaklik": [],
    "tv": [("inc", "coz"), ("inc",)],
    "monitor": [("inc", "hz"), ("inc",)],
    "ev_aleti": [],
    "bisiklet": [("jant",)],
    "mobilya": [],
    "koleksiyon": [],
    "giyim": [("beden",)],
    "arac": [("yil",), ("yil_bandi",)],
})


def _km_puani(metin: str) -> Optional[Tuple[int, str]]:
    m = re.search(r"\b(\d{1,3}(?:[.]\d{3})|\d{1,5})\s*km\b", metin) or re.search(r"\bkm\s*:?\s*(\d{1,3}(?:[.]\d{3})|\d{1,5})", metin)
    if not m:
        return None
    n = int(m.group(1).replace(".", ""))
    for sinir, puan in ((500, 3), (2000, 1), (5000, 0), (10000, -4)):
        if n <= sinir:
            break
    else:
        puan = -8
    return (puan, f"{n} km kullanılmış")


def genis_puanlar(metin: str, kat: str) -> List[Dict]:
    out: List[Dict] = []

    def ekle(puan, yazi, tur):
        out.append({"puan": puan, "metin": yazi, "tur": tur})

    if kat == "ekran_karti":
        if _ilk(r"(mining|madencilik|kazi|kripto)\w*", metin):
            ekle(-10, "Madencilikte (mining) kullanılmış", "hasar")
        if _ilk(r"(artifact|goruntu bozul\w*|ekrana goruntu gelmiyor|fan\w*\s*(sesli|arizali|calismiyor))", metin):
            ekle(-25, "Görüntü/fan arızası", "hasar")
    if kat == "islemci":
        if _ilk(r"(pin\w*\s*(egik|kirik|eksik)|egik pin|kirik pin)", metin):
            ekle(-25, "Pin eğik/kırık", "hasar")
        if re.search(r"\btray\b", metin):
            ekle(0, "Tray (kutusuz, fansız) işlemci", "not")
    if kat == "lens":
        if _ilk(r"(mantar|fungus|kuf)\w*", metin):
            ekle(-30, "Mercekte mantar (fungus)", "hasar")
        if _ilk(r"(ic(inde|te)? toz|toz (var|girmis))", metin):
            ekle(-3, "Mercek içinde toz", "hasar")
        if _ilk(r"(af|otofokus|odak|stabilizasyon|ois)\w*\s*(sorun\w*|arizali|calismiyor|kaciriyor)", metin):
            ekle(-25, "Odak/sabitleme sorunu", "hasar")
        if re.search(r"(parasoley|on ve arka kapak|kapaklari (var|mevcut|dahil))", metin):
            ekle(1, "Parasoley/kapaklar dahil", "ekstra")
    if kat == "kulaklik":
        if _ilk(r"(tek (kulaklik|taraf)|sadece (sol|sag)|(sol|sag) (kulaklik|taraf)?\s*(yok|eksik|calismiyor))", metin):
            ekle(-30, "Tek taraf / eksik kulaklık", "hasar")
        if _ilk(r"(pil|batarya|sarj) (omru|suresi)\s*(dus\w*|azal\w*|kisal\w*)", metin):
            ekle(-8, "Pil ömrü kısalmış", "hasar")
        if _ilk(r"(sarj kutusu|kutu)\s*(yok|eksik|kayip)", metin):
            ekle(-6, "Şarj kutusu yok", "hasar")
    if kat in ("tv", "monitor"):
        if _ilk(r"kumanda\w*\s*(yok|eksik|kayip)", metin):
            ekle(-2, "Kumandası yok", "ozellik")
        if _ilk(r"(ayak|ayaklari|stand)\w*\s*(yok|eksik|kirik)", metin):
            ekle(-3, "Ayağı yok/kırık", "ozellik")
        if re.search(r"duvar (aparati|aski)\w*\s*(dahil|hediye|ile|var)", metin):
            ekle(1, "Duvar aparatı dahil", "ekstra")
        if _ilk(r"(panel|ekran)\w*\s*(degisti|degismis|degistirildi)", metin):
            ekle(-10, "Paneli değişmiş", "hasar")
    if kat == "ev_aleti":
        if _ilk(r"(eksik (parca|aparat|baslik|uc)\w*|(aparat|baslik|parca)\w*\s*eksik)", metin):
            ekle(-8, "Eksik parça/aparat", "hasar")
        if _ilk(r"(batarya|pil|sarj)\w*\s*(zayif|cabuk bitiyor|omru azal\w*|dusuk)", metin):
            ekle(-8, "Batarya zayıf", "hasar")
        if _ilk(r"kirec\w*", metin):
            ekle(-3, "Kireçlenme", "hasar")
        if re.search(r"(aparat|baslik|parca)\w*\s*(tam|eksiksiz|komple)|tum (aparat|baslik)\w*", metin):
            ekle(2, "Aparatları eksiksiz", "ekstra")
    if kat == "bisiklet":
        k = _km_puani(metin)
        if k:
            ekle(k[0], k[1], "kullanim")
        if _ilk(r"(batarya|pil)\w*\s*(zayif|sisik|cabuk bitiyor|degisti|omru azal\w*)", metin):
            ekle(-8, "Batarya zayıf/değişmiş", "hasar")
        if _ilk(r"(fren|vites)\w*\s*(sorun\w*|ayarsiz|arizali)", metin):
            ekle(-4, "Fren/vites sorunu", "hasar")
        if _ilk(r"(kaza|devril)\w*", metin):
            ekle(-10, "Kaza geçirmiş", "hasar")
        if re.search(r"(bakimi (yeni )?yapildi|bakimli|servis bakimi)", metin):
            ekle(2, "Bakımı yapılmış", "ozellik")
    if kat == "mobilya":
        if _ilk(r"leke\w*", metin):
            ekle(-6, "Leke var", "hasar")
        if _ilk(r"(yirtik|sokuk|tuylen\w*|sarkma|cokme|cokmus)", metin):
            ekle(-8, "Yırtık/çökme", "hasar")
        if re.search(r"sigara (icilmeyen|icilmez)", metin):
            ekle(2, "Sigara içilmeyen ev", "ozellik")
        if re.search(r"(evcil hayvan (yok|olmayan)|hayvansiz ev)", metin):
            ekle(2, "Evcil hayvan olmayan ev", "ozellik")
        if re.search(r"(sokulmus|demonte|kurulum alici)", metin):
            ekle(0, "Sökülmüş/kurulum alıcıda", "not")
    if kat == "koleksiyon":
        if _ilk(r"(eksik (parca|kart|figur|aksesuar)\w*|(parca|kart)\w*\s*eksik)", metin):
            ekle(-10, "Eksik parça", "hasar")
        if re.search(r"(eksiksiz|tam set|komple|full set)", metin):
            ekle(3, "Eksiksiz/tam set", "ekstra")
        if re.search(r"(talimat|kitapcik)\w*\s*(var|dahil|mevcut)", metin):
            ekle(1, "Talimat/kitapçık dahil", "ekstra")
    if kat == "giyim":
        if re.search(r"(etiketli|etiketi (uzerinde|duruyor|sokulmedi))", metin):
            ekle(4, "Etiketli (hiç kullanılmamış)", "durum")
        elif re.search(r"(hic giyilmedi|giyilmedi|bir (kez|kere) giyildi|1 (kez|kere) giyildi)", metin):
            ekle(3, "Neredeyse hiç giyilmemiş", "durum")
        if _ilk(r"(leke|yirtik|sokuk|tuylen\w*|solma|soluk|aşınma|asinma|taban (yipran|asin)\w*)", metin):
            ekle(-6, "Leke/yırtık/aşınma", "hasar")
    return out


EN_COK_ARTI.update({
    "masaustu": ORTAK_EN_COK,
    "ekran_karti": ORTAK_EN_COK,
    "islemci": ORTAK_EN_COK,
    "lens": ORTAK_EN_COK + 1,
    "kulaklik": ORTAK_EN_COK + 4,              # pil sağlığı
    "tv": ORTAK_EN_COK + 1,
    "monitor": ORTAK_EN_COK + 1,
    "ev_aleti": ORTAK_EN_COK + 2 + 4,          # aparatlar, pil
    "bisiklet": ORTAK_EN_COK + 3 + 2 + 4,      # az km, bakım, pil
    "mobilya": ORTAK_EN_COK + 2 + 2,
    "koleksiyon": ORTAK_EN_COK + 3 + 1,
    "giyim": ORTAK_EN_COK + 4,                 # etiketli (ya da giyilmedi +3)
    "arac": 14 + 6 + 4 + 5 + 2,                # garanti, az km, Tramer yok, boyasız değişensiz, bakım
})
for _kural, _ekle in (("pil", {"kulaklik", "ev_aleti", "bisiklet"}),):
    KURALLAR[_kural] = KURALLAR[_kural] | _ekle
