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
                "genel": "genel ürün"}

TABLET = re.compile(r"\b(ipad|tablet|matepad|mi ?pad|xiaomi pad|redmi pad|galaxy tab|tab ?[sa]\d|lenovo tab|"
                    r"surface (pro|go))\b")
DIZUSTU = re.compile(r"\b(macbook|laptop|notebook|dizustu|ultrabook|thinkpad|thinkbook|ideapad|yoga|legion|loq|"
                     r"zenbook|vivobook|expertbook|rog|tuf|xps|inspiron|latitude|vostro|alienware|omen|victus|"
                     r"pavilion|elitebook|probook|envy|spectre|aspire|nitro|predator|swift|tulpar|abra|semruk|"
                     r"surface laptop|katana|stealth|raider|galaxy book|matebook|redmibook)\b")
SAAT = re.compile(r"\b(watch|saat|band|fit ?\d|gear s\d)\b")
KONSOL = re.compile(r"\b(ps[345]|playstation|xbox|nintendo|switch|steam ?deck|rog ally|legion go)\b")
FOTOGRAF = re.compile(
    r"\b(fotograf makinesi|kamera|camera|dslr|aynasiz|mirrorless|gopro|insta ?360|dji|osmo|pocket \d|"
    r"eos|alpha|lumix|fujifilm|fuji|nikon|canon|olympus|om-?\d|pentax|leica|hasselblad|ricoh|"
    r"a7\w*|a6\d{3}|a9\w*|a1\b|zv-?\w+|rx\d+\w*|fx\d+|x-?t\d+|x-?s\d+|x-?h\d|x-?e\d|x100\w*|gfx|"
    r"r\d{1,2}\b|r\d{2,3}\b|\d{2,4}d\b|z ?\d{1,2}\b|z\d{2}\b|d\d{3,4}\b|gh\d|g\d{2,3}\b|s5\w*|fz\d+)\b")


@lru_cache(maxsize=256)
def kategori_bul(sorgu: str) -> str:
    """Sorgudan kategori. Belirsizse 'genel' (genel kurallar, lensli set gruplaması açık)."""
    k = _k(sorgu)
    if not k.strip():
        return "genel"
    if TABLET.search(k):
        return "tablet"
    if DIZUSTU.search(k):
        return "dizustu"
    if KONSOL.search(k):
        return "konsol"
    if SAAT.search(k):
        return "saat"
    model = model_bul(sorgu, marka_bul(sorgu))
    if model and re.search(r"iphone|galaxy (s|a|m|note|z)|redmi|poco|xiaomi|pixel|huawei|oppo", model):
        return "telefon"
    if re.search(r"\b(iphone|telefon|galaxy [sazm]\d|redmi|poco|pixel|honor|oneplus|realme|vivo|oppo|nothing phone)\b", k):
        return "telefon"
    if FOTOGRAF.search(k):
        return "fotograf"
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
    r"\b(abd|amerika|dubai|almanya|ingiltere|japonya|hong ?kong)\s*('?dan|'?den|cihaz\w*|model\w*|versiyon\w*)")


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
    if kat == "dizustu":
        y["cip"] = cip_bul(ilan.get("baslik") or "") or cip_bul(ilan.get("aciklama") or "")
        y["ram"] = ram_bul(ilan.get("baslik") or "") or ram_bul(ilan.get("aciklama") or "")
        y["ekran"] = ekran_bul(metin)
        y["gpu"] = ekran_karti_bul(metin)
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
        elif a == "cip":
            parcalar.append(str(v).upper() if str(v).startswith("m") else str(v))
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
    return {a: v for a, v in y.items() if v}


# ---------------- Kategoriye özel artı/eksi ----------------
OLUMSUZ = r"\s*(yok|yoktur|bulunmuyor|bulunmamakta|degil|mevcut degil)\b"


def _olumlu_mu(metin: str, m) -> bool:
    """Eşleşmenin hemen ardından 'yok/değil' gelmiyorsa ve önünde 'hiç' yoksa gerçektir."""
    kuyruk = metin[m.end():m.end() + 18]
    if re.match(r"[\w']{0,5}" + OLUMSUZ, kuyruk):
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
    if kat == "dizustu":
        d = _dongu(metin)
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


def kural_acik(kural: str, kat: str) -> bool:
    return kat in KURALLAR.get(kural, {kat})
DOGRULANMIS_ONERI = {"telefon", "tablet"}  # öneri açıklaması okunmuş ilandan seçilir (K-50)
# sahibinden ilan adresindeki kategori yolu aksesuar/parça ise ilan cihazın kendisi değildir (K-50):
# "cep-telefonu-aksesuar-aksesuar", "cep-telefonu-aksesuar-yedek-parca", "fotograf-kamera-aksesuarlar".
# Cihazın kendi yolu ("cep-telefonu-aksesuar-cep-telefonu") ortada "aksesuar" içerebilir; yalnızca son parça bakılır.
AKSESUAR_YOLU = re.compile(r"aksesuar(lar|lari)?$|yedek-parca$|kilif\w*$|kablo\w*$|sarj\w*$|ekran-koruyucu\w*$")


def aksesuar_yolu_mu(kategori_yolu: Optional[str]) -> bool:
    return bool(kategori_yolu) and bool(AKSESUAR_YOLU.search(kategori_yolu))
