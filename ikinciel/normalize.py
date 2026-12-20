"""Ham ilanı ortak biçime getirir; kişisel veriyi maskeler (K-05)."""

import hashlib
import re
from typing import Any, Dict, Optional

TR_KUCUK = str.maketrans("İIÇĞÖŞÜ", "iıçğöşü")


def kucuk(s: str) -> str:
    return (s or "").translate(TR_KUCUK).lower()


def katla(s: str) -> str:
    """Eşleştirme için: Türkçe küçük harf + ı/i farkını yok say ("IBAN" ile "iban" eşleşsin)."""
    return kucuk(s).replace("ı", "i")


# --- kişisel veri ---
TELEFON = re.compile(r"(?:\+?90[\s.-]?|0)?\(?5\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}")
EPOSTA = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def maskele(metin: str) -> str:
    if not metin:
        return ""
    return EPOSTA.sub("[gizlendi]", TELEFON.sub("[gizlendi]", metin))


# --- fiyat ---
def fiyat_coz(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    s = re.sub(r"[^\d.,]", "", str(v))
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        tam, _, ond = s.rpartition(",")
        s = s.replace(",", "") if len(ond) == 3 else tam.replace(",", "") + "." + ond
    elif s.count(".") >= 1:
        tam, _, ond = s.rpartition(".")
        if len(ond) == 3 or s.count(".") > 1:
            s = s.replace(".", "")
    try:
        f = float(s)
    except ValueError:
        return None
    return f if f > 0 else None


def para_coz(v: Optional[str]) -> str:
    k = kucuk(v or "TRY")
    if k in ("try", "tl", "₺", "trl", "lira", ""):
        return "TRY"
    return k.upper()


# --- özellikler ---
HAFIZA = re.compile(r"(\d{1,4})\s*(gb|tb)\b", re.IGNORECASE)
YIL = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
KM = re.compile(r"(\d{1,3}(?:[.\s]\d{3})+|\d{3,7})\s*km\b", re.IGNORECASE)

DURUMLAR = [
    ("hasarli", ("hasarlı", "arızalı", "kırık", "çatlak", "parça için", "yedek parça", "çalışmıyor",
                 "damaged", "broken")),
    ("sifir", ("sıfır", "kutusu açılmamış", "jelatinli", "newcondition", "yeni ürün", "garantili sıfır")),
    ("cok_iyi", ("yeni gibi", "kusursuz", "çok temiz", "tertemiz", "çizik yok", "çiziksiz", "az kullanılmış",
                 "likenew", "refurbishedcondition", "yenilenmiş")),
    ("orta", ("orta", "çizikler var", "çizik var", "yıpranmış", "usedcondition_fair")),
    ("iyi", ("iyi", "temiz", "ikinci el", "kullanılmış", "usedcondition")),
]

MARKALAR = {
    "apple": ("iphone", "ipad", "macbook", "apple"),
    "samsung": ("samsung", "galaxy"),
    "xiaomi": ("xiaomi", "redmi", "poco"),
    "huawei": ("huawei",),
    "oppo": ("oppo",),
    "google": ("pixel",),
    "sony": ("playstation", "ps5", "ps4", "sony"),
    "nintendo": ("nintendo", "switch"),
}

MODEL_DESENLERI = [
    # Tabletler telefon desenlerinden önce: "Galaxy Tab S10+" telefon S10+ sanılmasın.
    ("samsung", re.compile(r"(?:galaxy\s*)?tab\s*(s|a)\s?(\d{1,2})\s*(ultra|\+|plus|fe\+?|lite)?(?![\w])", re.I),
     lambda m: "galaxy tab " + kucuk(m.group(1)) + m.group(2) + {"plus": "+", "+": "+"}.get(kucuk(m.group(3) or ""), (" " + kucuk(m.group(3))) if m.group(3) else "")),
    ("apple", re.compile(r"ipad\s*(pro|air|mini)?\s*(\d{1,2}(?:[.,]\d)?)?", re.I),
     lambda m: "ipad" + (" " + kucuk(m.group(1)) if m.group(1) else "") + (" " + m.group(2).replace(",", ".") if m.group(2) else "")),
    ("apple", re.compile(r"iphone\s*(\d{1,2}|x[rs]?|se)\s*(pro\s*max|pro|plus|mini|max|e)?", re.I),
     lambda m: "iphone " + kucuk(m.group(1)) + (" " + re.sub(r"\s+", " ", kucuk(m.group(2))) if m.group(2) else "")),
    ("samsung", re.compile(r"(?:galaxy\s*)?\b(s|a|m|note)\s?(\d{1,3})\s*(ultra|\+|plus|fe|edge)?(?![\w])", re.I),
     lambda m: "galaxy " + kucuk(m.group(1)) + m.group(2) + {"plus": "+", "+": "+"}.get(kucuk(m.group(3) or ""), (" " + kucuk(m.group(3))) if m.group(3) else "")),
    ("samsung", re.compile(r"(?:galaxy\s*)?z\s*(fold|flip)\s*(\d)", re.I),
     lambda m: "galaxy z " + kucuk(m.group(1)) + m.group(2)),
    ("xiaomi", re.compile(r"(redmi\s*note|redmi|poco|xiaomi)\s*(\w?\d{1,2})\s*(pro\+|pro|ultra|lite)?", re.I),
     lambda m: kucuk(re.sub(r"\s+", " ", m.group(1))) + " " + kucuk(m.group(2)) + (" " + kucuk(m.group(3)) if m.group(3) else "")),
    ("google", re.compile(r"pixel\s*(\d{1,2})\s*(pro\s*xl|pro|a)?", re.I),
     lambda m: "pixel " + m.group(1) + (" " + kucuk(m.group(2)) if m.group(2) else "")),
    ("sony", re.compile(r"\b(ps[45])\s*(slim|pro|digital)?", re.I),
     lambda m: kucuk(m.group(1)) + (" " + kucuk(m.group(2)) if m.group(2) else "")),
]


def marka_bul(metin: str) -> Optional[str]:
    k = kucuk(metin)
    for marka, kelimeler in MARKALAR.items():
        if any(re.search(r"\b" + re.escape(w) + r"\b", k) for w in kelimeler):
            return marka
    return None


def model_bul(baslik: str, marka: Optional[str] = None) -> Optional[str]:
    marka = marka or marka_bul(baslik)
    for m_marka, desen, bicim in MODEL_DESENLERI:
        if marka and m_marka != marka:
            continue
        m = desen.search(baslik)
        if m and not marka and m_marka == "samsung" and "galaxy" not in kucuk(baslik):
            # "a5" gibi belirsiz eşleşmeleri önle; yalnızca S20–S30 kabul edilir
            if not (kucuk(m.group(1)) == "s" and 20 <= int(m.group(2)) <= 30):
                continue
        if m:
            return f"{m_marka} {bicim(m)}".strip()
    return None


# "64GB hafıza kartı", "Sandisk 128GB" cihazın depolaması değildir.
KART_YAKINI = re.compile(r"kart|card|\bsd\b|micro ?sd|sandisk|lexar|kingston|flash|usb|bellek|harici", re.I)


def hafiza_bul(metin: str) -> Optional[int]:
    metin = metin or ""
    for m in HAFIZA.finditer(metin):
        yakin = metin[max(0, m.start() - 20):m.end() + 30]
        if KART_YAKINI.search(yakin):
            continue
        n = int(m.group(1)) * (1024 if kucuk(m.group(2)) == "tb" else 1)
        if n in (16, 32, 64, 128, 256, 512, 1024, 2048):
            return n
    return None


# "sıfır gibi", "sıfırdan farksız", "sıfır sayılır" kullanılmış ürünlerdir: sıfır değil, çok iyi.
SIFIR_GIBI = re.compile(
    r"s[iı]f[iı]r\s*(gibi|ayar[iı]nda|kalitesinde|kadar|say[iı]l[iı]r|say[iı]labilir|durumunda|nite?li[gğ]inde|niyetine|tad[iı]nda)"
    r"|s[iı]f[iı]rdan\s*(fark(s[iı]z|[iı] yok)|ay[iı]rt edilemez|kalma)")
# "nisan ayında sıfır kutulu garantili aldım": geçmişte sıfır alınmış, şimdi kullanılmış (K-42)
SIFIR_ALINMIS = re.compile(
    r"s[iı]f[iı]r(ken)?\s+(\w+\s+){0,3}(ald[iı]m|al[iı]nd[iı]|al[iı]nm[iı][sş]|ald[iı][gğ][iı]m|olarak ald[iı]m)"
    r"|s[iı]f[iı]r\s+ald[iı]")
# sahibinden özellik alanı: "Durumu İkinci El" ilanın sıfır olmadığını kesin söyler
IKINCI_EL_ALANI = re.compile(r"durumu\s*:?\s*(i|ı)kinci\s*el")


def sifir_degil(metin: str) -> Optional[str]:
    """Metinde 'sıfır' geçse de ürün sıfır değilse yeni durum ('cok_iyi' veya 'iyi'), değilse None."""
    k = katla(metin or "")
    if IKINCI_EL_ALANI.search(k) or SIFIR_ALINMIS.search(k):
        return "cok_iyi" if SIFIR_GIBI.search(k) else "iyi"
    if SIFIR_GIBI.search(k):
        return "cok_iyi"
    return None


def durum_bul(*metinler: str) -> Optional[str]:
    k = katla(" ".join(m for m in metinler if m)).replace("https://schema.org/", "").replace("http://schema.org/", "")
    if IKINCI_EL_ALANI.search(k) or SIFIR_ALINMIS.search(k):
        k = re.sub(r"s[iı]f[iı]r\w*", " ", k)
    k = SIFIR_GIBI.sub(" yeni gibi ", k)
    for ad, kelimeler in DURUMLAR:
        if any(katla(w) in k for w in kelimeler):
            return ad
    return None


def yil_bul(metin: str, ham=None) -> Optional[int]:
    if ham:
        m = YIL.search(str(ham))
        if m:
            return int(m.group(1))
    m = YIL.search(metin or "")
    return int(m.group(1)) if m else None


def km_bul(metin: str, ham=None) -> Optional[int]:
    if ham is not None:
        f = fiyat_coz(ham)
        if f:
            return int(f)
    m = KM.search(metin or "")
    return int(re.sub(r"\D", "", m.group(1))) if m else None


def url_duzelt(url: Optional[str]) -> Optional[str]:
    """Aynı ilanın mobil/masaüstü adresi tek kayıt olsun: m. → www., parça (#) atılır; ilan sayfasında sorgu atılır."""
    if not url:
        return url
    from urllib.parse import urlsplit, urlunsplit
    p = urlsplit(str(url).strip())
    host = p.netloc
    if host.startswith("m."):
        host = "www." + host[2:]
    sorgu = "" if "/ilan/" in p.path else p.query
    return urlunsplit((p.scheme, host, p.path, sorgu, ""))


def ilan_kimligi(kaynak: str, url: Optional[str], baslik: str, aciklama: str) -> str:
    anahtar = f"{kaynak}|{url}" if url else f"{kaynak}|{kucuk(baslik)}|{kucuk(aciklama)[:300]}"
    return hashlib.sha256(anahtar.encode()).hexdigest()[:16]


def normalize(ham: Dict[str, Any], kaynak: str) -> Optional[Dict[str, Any]]:
    baslik = maskele(str(ham.get("baslik") or "").strip())[:300]
    fiyat = fiyat_coz(ham.get("fiyat_ham"))
    if not baslik or fiyat is None:
        return None
    aciklama = maskele(str(ham.get("aciklama") or ""))[:5000]
    tum = f"{baslik}\n{aciklama}"
    marka = marka_bul(baslik) or marka_bul(aciklama)
    model = model_bul(baslik, marka)
    if model and not marka:
        marka = model.split()[0]
    url = url_duzelt(ham.get("url"))
    return {
        "id": ilan_kimligi(kaynak, url, baslik, aciklama),
        "kaynak": kaynak,
        "url": url,
        "baslik": baslik,
        "fiyat": fiyat,
        "para_birimi": para_coz(ham.get("para_birimi")),
        "marka": marka,
        "model": model,
        "hafiza_gb": hafiza_bul(baslik) or hafiza_bul(aciklama),
        "durum": durum_bul(str(ham.get("durum_ham") or ""), baslik, aciklama),
        "yil": yil_bul(baslik, ham.get("yil_ham")),
        "km": km_bul(tum, ham.get("km_ham")),
        "konum": (str(ham["konum"]).strip()[:80] if ham.get("konum") else None),
        "aciklama": aciklama,
        "gorseller": [g for g in (ham.get("gorseller") or []) if isinstance(g, str)][:20],
        "ilan_tarihi": str(ham["tarih"])[:40] if ham.get("tarih") else None,
    }
