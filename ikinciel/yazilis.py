"""Yazılışları ortak biçime getirir (K-89). Ders: "sony a7 iii", "a7 3", "a73", "a7m3", "alpha 7 iii" aynı makinedir ama
her biri başka bir ilanı öneriyordu; "a7 3" araması A7 II önerdi. Başlıklar düzeltiliyor, arama düzeltilmiyordu.

Kural: arama da ilan da eşleştirmeden ÖNCE aynı işlevlerden geçer. Kurallar ürüne değil yazım türüne göredir:
1. marka adının okunuşu ve yazım hatası ("ayfon", "şaomi", "samsng"),
2. makine gövdesinin önündeki seri adı ("alpha 7c", "ILCE-7M3", "α7", "sony 6400" → a7c, a7m3, a7, a6400),
3. nesil ("mark 3", "mk3", "m3", "III", "3", bitişik "a73") → Roma rakamı,
4. sözcükle biten serilerde nesil ("Avata II", "2. nesil", "mini beş") → rakam,
5. sürüm adı ("promax", "pro-max", "pro maks", "17pro"),
6. birimsiz yazılan depolama ("17 pro max 512") ve odak/diyafram ("85 1.8", "85mm f/1.8"),
7. model kodunun yanındaki tür adı ve ilan sözleri ("a7 iii fotoğraf makinesi", "ikinci el mini 4 pro drone").
Arama kutusundaki metin değişmez; yalnızca eşleştirme bu biçimi kullanır.
"""

import re
from functools import lru_cache
from typing import Optional

from . import istek
from .normalize import MARKALAR as _TELEFON_MARKALARI
from .normalize import katla, surum_adlari

ROMA = {2: "ii", 3: "iii", 4: "iv", 5: "v", 6: "vi", 7: "vii"}
_ROMA_TERS = {v: k for k, v in ROMA.items()}
_ROMA = r"(?:vii|vi|iv|v|iii|ii)"
_ASCII = str.maketrans("çğöşüâîû", "cgosuaiu")

# Okunuşuyla yazılan markalar; tek harflik yazım hataları ayrıca _marka_duzelt ile bulunur
_OKUNUS = [
    (r"a[iy]fon|a[iy]phone?|[iı]fon|i[\s-]phone", "iphone"), (r"ip(?=\s?1\d\b)", "iphone"), (r"[sş][ae]?[iy]?aomi|xiomi|xaomi|[sş]ayomi", "xiaomi"),
    (r"semsung|samsun(?=\s+(?:galaxy|[saz]\d))", "samsung"), (r"huavei|huwei|hauwei", "huawei"),
    (r"play\s?station\s*(?=[345]\b)|ps\s+(?=[345]\b)|pleysteysin\s*(?=[345]\b)", "ps"), (r"go\s+pro(?=\s*(?:hero|\d|max))", "gopro"),
    (r"insta\s+360", "insta360"), (r"air\s+pods?|erpods", "airpods"), (r"mac\s+book|makbuk", "macbook"),
    (r"electric(?=\s+scooter)", "elektrikli"), (r"dgi|djı|d\.?j\.?i\.?(?=\s)", "dji"), (r"mavik", "mavic"), (r"dron", "drone"), (r"fantom(?=\s*\d)", "phantom"), (r"soni(?=\s+(?:a?\d|a[179]|alpha|alfa))", "sony"),
    (r"aksiyon(?=\s*[3-9]\b)", "action"), (r"osma(?=\s+(?:action|pocket|poket|mobile|\d))", "osmo"), (r"po[ck]et(?=\s*\d)", "pocket"),
]
_OKUNUS = [(re.compile(rf"(?<![a-z0-9])(?:{d})" + ("" if d.endswith(")") else r"(?![a-z])")), y) for d, y in _OKUNUS]

# Makine gövdesi kodu: arkasından gelen sayı neslidir ("a7 3", "a7c 2", "r6 mark ii", "5d mark iv", "zv-e10 ii")
GOVDE_KODU = r"(?:a[179][crs]?|r[1356]|z[5-9]|gh[4-7]|g9|s[159]|zv-?e10?|[1567]d|rx100|rx10|rx1r|g[5179]x|x-?[ts]\d0|om-?[15]|e-?m[15])"
FOTO_BAGLAMI = re.compile(r"\b(sony|canon|nikon|panasonic|lumix|olympus|fuji\w*|eos|alpha|alfa|ilce|cyber-?shot|a[179][crs]\w*|"
                          r"a7(?![2-5]\b)\w*|zv-?e\w*|rx10\w*|gh\d|g\dx|\w+\s*(mark|mk)\s*([ivx]+|\d)|fotograf|aynasiz|body|govde)\b|α")
# "a73", "s5": telefon markasıyla yazılmışsa telefondur
TELEFON_BAGLAMI = re.compile(r"\b(samsung|galaxy|redmi|xiaomi|oppo|vivo|huawei|honor|realme|poco|telefon)\b")
# Sayının neslin kendisi değil ölçü/adet olduğu yerler ("a7 3 batarya", "a7 2 adet", "a7 3 bin shutter", "a7 4k")
_SAYI_DEGIL = (r"(?![a-z0-9/]|[.,]\d|\s*(?:adet|ad|tane|ay|aylik|yil|yillik|gun|gunluk|hafta|x|batarya\w*|pil\w*|lens\w*|"
               r"objektif\w*|sarj\w*|bin|k|mm|gb|tb|mp|cm|kg|inc|taksit\w*|kez|kere|defa|\+)(?![a-z]))")
_NESIL_ACIK = re.compile(rf"(?<![a-z0-9])({GOVDE_KODU})[\s.\-]*(?:(?:mark|mk)[\s.\-]*({_ROMA}|[2-7])|({_ROMA})|m([2-7]))(?![a-z0-9])")
_NESIL_AYRIK = re.compile(rf"(?<![a-z0-9])({GOVDE_KODU})(?:\s*[-.]\s*|\s+)([2-7])(?:\s*\.?\s*(?:nesil|jenerasyon|kusak|kuşak)(?![a-z])|{_SAYI_DEGIL})")
# Bitişik "a73", "a7c2", "z62", "r52": nokta kadar kısa kodlarda; "z50", "r10", "a99" kendi başına modeldir
_NESIL_BITISIK = re.compile(r"(?<![a-z0-9])(a[179][crs]?|z[67]|r[56])([2-5])(?![a-z0-9])")

# Nesli rakamla yazılan, adı sözcük olan seriler
SERI = (r"(?:mini|air|pro|neo|avata|action|pocket|scooter|mavic|phantom|inspire|hero|watch|ultra|buds|airpods|flip|fold|pixel|ps|"
        r"lite|nano|mobile|flow|goggles|mic|se|switch|ipad|quest|kindle|max|essential)")
_SAYI_SOZCUK = {"bir": 1, "iki": 2, "üç": 3, "uc": 3, "dört": 4, "dort": 4, "beş": 5, "bes": 5, "altı": 6, "alti": 6, "yedi": 7,
                "sekiz": 8, "dokuz": 9}
_ONLAR = {"on": 10, "yirmi": 20, "otuz": 30}
_SOZ = "|".join(sorted(_SAYI_SOZCUK, key=len, reverse=True))
_SAYI_SOZ = rf"(?:(on|yirmi|otuz)\s*({_SOZ})?|({_SOZ}))"
_SURUM_ONU = r"(?=\s*(?:pro|max|plus|ultra|mini|lite|air|fe)(?![a-z]))"
_SURUM = r"(?:pro max|pro|plus|max|mini|air|ultra|e)"


def _sayi(m) -> str:
    g = m.groups()[-3:]
    n = _ONLAR.get(g[0] or "", 0) + _SAYI_SOZCUK.get(g[1] or g[2] or "", 0)
    return str(n)


def _sozcuk_sayi(s: str) -> str:
    """"mini beş pro" → "mini 5 pro", "iphone on yedi" → "iphone 17". Yalnızca seri/marka adının ardında ya da sürüm
    adının önünde: "iki kapılı dolap", "ayak altı" olduğu gibi kalır."""
    if not re.search(rf"(?<![a-zçöşü])(?:{_SOZ}|on|yirmi|otuz)", s):
        return s
    s = re.sub(rf"(?<![a-z0-9])((?:iphone|galaxy|{SERI}|{GOVDE_KODU})\s+){_SAYI_SOZ}(?![a-zçğöşü]|\s*(?:adet|tane|ay|yil|gun|batarya|pil|lens)\w*)",
               lambda m: m.group(1) + _sayi(m), s)
    return re.sub(rf"(?<![a-zçğöşü0-9]){_SAYI_SOZ}{_SURUM_ONU}", _sayi, s)


def _govde_adi(s: str) -> str:
    """Seri adı + sayı → gövde kodu: "alpha 7c", "ilce-7m3", "α7", "sony 7 iii", "sony 6400", "a-6400" → a7c, a7m3, a7…"""
    s = re.sub(r"(?<![a-z0-9])(?:(?:alpha|alfa|ilce)\s*-?\s*|α\s*-?\s*)a?(?=\d)", "a", s)
    s = re.sub(r"(?<![a-z0-9])a\s*[-.]?\s*(?=[56]\d{3}(?![0-9]))", "a", s)
    s = re.sub(r"\bsony\s+(?=[56]\d{3}\b)", "sony a", s)
    s = re.sub(rf"\bsony\s+(?=[179](?:[crs](?![a-z])|[crs]?[\s-]*(?:mark|mk|{_ROMA}(?![a-z]))|[crs]?m[2-5](?![a-z0-9])))", "sony a", s)
    # "a 7 iii", "a-7c", "a.7", "a7 c", "a7-r iii"
    s = re.sub(r"(?<![a-z0-9.,])a[\s.\-]{1,3}(?=[79](?![0-9.,]|\s*(?:adet|ay|yil|gun|bin)))", "a", s)
    return re.sub(rf"(?<![a-z0-9])(a[79])[\s\-]+([crs])(?=[\s\-]*(?:{_ROMA}|mark|mk|m?[2-5])?(?![a-z0-9]))", r"\1\2", s)


def govde_nesli(s: str) -> str:
    """Fotoğraf makinesi neslini tek biçime getirir: "a7 3", "a73", "a7m3", "a7 mark 3", "a7-III" → "a7 iii"."""
    s = _govde_adi(s)
    # "A7|||", "A7 lll": Roma rakamı yerine dik çizgi ya da küçük L (K-88)
    s = re.sub(r"(?<=[a-z]\d)[\s-]*([|l]{2,3})(?![a-z0-9|])", lambda m: " " + "i" * len(m.group(1)), s)

    def degis(m):
        n = next(g for g in m.groups()[1:] if g)
        return f"{m.group(1)} {ROMA[int(n)] if n.isdigit() else n}"
    s = _NESIL_ACIK.sub(degis, s)
    s = _NESIL_BITISIK.sub(degis, s)
    return _NESIL_AYRIK.sub(degis, s)


def _seri_nesli(s: str) -> str:
    """Adı sözcük olan seride nesil rakamla: "avata ii" → "avata 2", "airpods pro 2. nesil" → "airpods pro 2"."""
    s = re.sub(rf"(?<![a-z0-9])({SERI})\s+(ii|iii|iv)(?![a-z0-9])", lambda m: f"{m.group(1)} {_ROMA_TERS[m.group(2)]}", s)
    s = re.sub(rf"(?<![a-z0-9])({SERI})\s*\(?(?:(\d)(?:\s*\.\s*|\s+|nd\s*|rd\s*|th\s*)(?:nesil|jenerasyon|kusak|kuşak|gen(?:eration)?)|(ikinci|üçüncü|ucuncu)\s+nesil)\)?(?![a-z])",
               lambda m: f"{m.group(1)} {m.group(2) or (2 if m.group(3) == 'ikinci' else 3)}", s)
    s = re.sub(rf"(?<![a-z0-9])({SERI}\s+\d)\s+s(?![a-z0-9'’])", r"\1s", s)  # "air 2 s"
    # Üst seri adı asıl adın önünde fazladandır: "mavic air 2" = "air 2" ("alpha a7" gibi)
    return re.sub(r"(?<![a-z0-9])mavic\s+(?=(?:air|mini)\s*\d)", "", s)


def odak(s: str) -> str:
    """Objektifte odak ve diyafram: "85 1.8", "85 mm f/1,8", "85mm 1.8" → "85mm f1.8"."""
    s = re.sub(r"(?<![a-z0-9.,])(\d{2,3})\s+(?=\d{2,3}\s*mm\b)", r"\1-", s)  # "28 70 mm"
    s = re.sub(r"(?<![a-z0-9.,])(\d{2,3})\s*mm\b", r"\1mm", s)
    s = re.sub(r"(?<![a-z0-9])f\s*[/:.]?\s*(\d)[.,](\d)", r"f\1.\2", s)
    return re.sub(r"(?<![a-z0-9.,])((?:\d{2,3}\s*-\s*)?\d{2,3})(?:mm)?[\s/\-]+f?([1-6])[.,](\d)(?![0-9])", r"\1mm f\2.\3", s)


def ilan_metni(metin: str, foto: bool = True) -> str:
    """Katlanmış ilan başlığı/açıklaması → ortak biçim. foto: fotoğraf makinesi/objektif araması mı ("a73" telefon da olabilir)."""
    for d, y in _OKUNUS:
        metin = d.sub(y, metin)
    metin = _seri_nesli(_sozcuk_sayi(surum_adlari(metin)))
    return odak(govde_nesli(metin)) if foto else metin


_BILINEN = sorted({"iphone", "samsung", "galaxy", "xiaomi", "huawei", "macbook", "airpods", "playstation", "nintendo", "ninebot", "segway",
                   "panasonic", "fujifilm", "olympus", "insta360", "roborock", "philips", "siemens", "arcelik", "vestel", "lenovo",
                   "garmin", "amazfit", "sennheiser", "marshall", "logitech", "nespresso", "microsoft"} |
                  {w for v in _TELEFON_MARKALARI.values() for w in v if len(w) >= 6 and w != "switch"})


_SURUM_ADI = {"pro", "max", "plus", "mini", "ultra", "lite"}
# Yazım hatası düzeltilen uzun seri adları; "magic" ~ "mavic", "swatch" ~ "switch" gibi gerçek adlarla karışanlar yok
_BILINEN += ["pocket", "action", "avata", "phantom", "inspire", "goggles", "scooter"]


def _yakin(a: str, b: str) -> bool:
    """Tek harf eksik, fazla ya da farklı; ya da yan yana iki harf yer değiştirmiş."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        f = [i for i in range(len(a)) if a[i] != b[i]]
        return len(f) == 1 or (len(f) == 2 and f[1] == f[0] + 1 and a[f[0]] == b[f[1]] and a[f[1]] == b[f[0]])
    if len(a) > len(b):
        a, b = b, a
    i = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a[i:] == b[i + 1:]


_SERI_ADLARI = ("pocket", "action", "phantom", "inspire", "goggles", "scooter")
_SERI_BENZERI = {"socket", "rocket", "packet", "locket", "auction", "faction", "scouter"}


def seri_duzelt(b: str, kelimeler) -> str:
    """Aranan seri adı başlıkta yoksa ve numaranın hemen önünde bir harf farkla yazılmışsa düzeltilir: "aciton 3" → "action 3"."""
    for ad in _SERI_ADLARI:
        if ad in kelimeler and not re.search(rf"(?<![a-z]){ad}(?![a-z])", b):
            b = re.sub(r"(?<![a-z0-9])[a-z]{5,8}(?=\s*\d)",
                       lambda m: ad if m.group(0) not in _SERI_BENZERI and _yakin(m.group(0), ad) else m.group(0), b, count=1)
    return b


def _marka_duzelt(s: str) -> str:
    """Aramadaki yazım hatalı uzun marka adı ("samsng", "xiaomı", "iphnoe"), çift basılan harf ("sonny", "maxx") ve markanın
    kısa yazımı ("nave" → "navee"). Kısa adlar ("canon" ~ "canyon") tek harf farkıyla düzeltilmez."""
    from .tur import MARKALAR as TUR_MARKALARI

    def degis(m):
        w = m.group(0).translate(_ASCII)
        if w in _BILINEN or w in _SURUM_ADI:
            return m.group(0)
        for ad, yazimlar in TUR_MARKALARI.items():
            if w == ad:
                return m.group(0)
            if w in yazimlar:
                return ad if len(w) >= 4 and ad.isalpha() and _yakin(w, ad) else m.group(0)
        tek = re.sub(r"(.)\1", r"\1", w)
        if tek != w and (tek in TUR_MARKALARI or tek in _SURUM_ADI):
            return tek
        if len(w) < 5:
            return m.group(0)
        aday = [b for b in _BILINEN if w[0] == b[0] and _yakin(w, b)]
        return aday[0] if len(aday) == 1 else m.group(0)
    return re.sub(r"(?<![a-zçğöşü0-9])[a-zçğöşü]{4,12}(?![a-zçğöşü])", degis, s) if len(s.split()) > 1 or re.search(r"\d", s) else s


_CIHAZ = re.compile(r"\b(iphone|ipad|galaxy|samsung|redmi|xiaomi|poco|pixel|huawei|oppo|realme|honor|macbook|tab s\d)\b")


# Aramanın başında ya da sonunda ürünün ne olduğunu söyleyen söz: "sony a7 iii fotoğraf makinesi", "dji mini 4 pro drone"
_FOTO_SOZU = re.compile(r"makin|kamera|camera|aynasiz|full ?frame|body|govde")  # yalnızca fotoğraf/kamera aramasında ayrılır
_TUR_SOZU = (r"(?:(?:(?:dijital|aynasiz|full ?frame|aksiyon) )*(?:fotograf makin[ea](?:si)?|kamera(?:si)?|camera)|(?:foto(?:graf)? )?makin[ea](?:si)?|full ?frame|aynasiz|(?:vr )?gozlu[kg]u?|(?:only |sadece |yalniz(?:ca)? )?(?:body|govde(?:si)?)(?: only)?|drone?u?|"
             r"(?:akilli |cep )?telefonu?|(?:(?:elektrikli|katlanir|katlanabilir) )*(?:kick)?scooteri?|tablet(?:i)?|akilli saati?|saati?|"
             r"(?:kablosuz |bluetooth )?kulaklik|laptop|notebook|dizustu(?: bilgisayar)?|(?:oyun )?konsolu?|(?:robot |dikey |sarjli )*supurge(?:si)?)")
_TUR_SON = re.compile(rf"^(.*?\S) ({_TUR_SOZU})$")
_TUR_BAS = re.compile(rf"^({_TUR_SOZU}) (\S.*)$")
_ILAN_SOZU = re.compile(r"(?<![a-z0-9.])(?:ikinci el|2 ?\.? ?el|ilk el(?:den)?|ilk sahibi(?:nden)?|satilik|only|sadece|yalnizca|acele|kelepir|hesapli|firsat|kampanyali?|indirimli|en ucuz|en uygun|ucuz|uygun fiyatli|uygun|temiz|kullanilmis|"
                        r"fiyat(?:i|lari|lar)?)(?![a-z0-9])")
_MODEL_KODU = re.compile(r"(?<![a-z0-9.,])(?!\d+(?:gb|tb|mm|inc|inch|w|v|kg|lt|l|cm|hz|mah|ah)\b)[a-z-]*\d+[a-z0-9]*(?!\s*(?:gb|tb|inc|inch|numara|beden|jant|kg|"
                         r"litre|lt|watt|w|v|cm|mm|hz|yas|kisilik)\b)(?![a-z0-9.,])")


def model_kodu_var(s: str) -> bool:
    return bool(_MODEL_KODU.search(s))


def _kisaltma(h: str, marka_adi: str) -> bool:
    return h[0] == marka_adi[0] and h[1] in marka_adi[1:]


def kod_sadelestir(sorgu: str, marka_adi: Optional[str]) -> str:
    """Aramada markanın iki harfli kısaltması ve sıfırla doldurulmuş numara: "onvo ov-006" → "onvo ov6", "onvo 006" → "onvo 6"."""
    if not marka_adi or len(marka_adi) < 4 or not re.search(r"\d", sorgu):
        return sorgu
    s = re.sub(r"(?<![a-z0-9])([a-z]{2})[\s-]*0*([1-9]\d{0,2}[a-z]?)(?![a-z0-9])",
               lambda m: m.group(1) + m.group(2) if _kisaltma(m.group(1), marka_adi) else m.group(0), sorgu)
    return re.sub(r"(?<![a-z0-9.,])0+([1-9]\d?[a-z]?)(?![a-z0-9.,])", r"\1", s)


def ilan_kodu(b: str, kelimeler, marka_adi: Optional[str]) -> str:
    """Başlıktaki kısaltmalı numarayı aramadaki biçime getirir: "6" aranırken "OV006", "ov6" aranırken "Onvo 06" ve "OV-006"."""
    if not marka_adi or len(marka_adi) < 4:
        return b
    for w in kelimeler:
        m = re.fullmatch(r"([a-z]{2})?([1-9]\d{0,2}[a-z]?)", w)
        if not m:
            continue
        h, n = m.group(1), re.escape(m.group(2))
        if h and _kisaltma(h, marka_adi):
            b = re.sub(rf"(?<![a-z0-9])(?:{h}[\s-]*0*|(?<={marka_adi}\s)0*|(?<={marka_adi}\sscooter\s)0*){n}(?![a-z0-9])", w, b)
        elif not h:
            b = re.sub(rf"(?<![a-z0-9])(?:([a-z]{{2}})[\s-]*0*|0+){n}(?![a-z0-9.,])",
                       lambda x: w if not x.group(1) or _kisaltma(x.group(1), marka_adi) else x.group(0), b)
    return b


def _tur_sozunu_ayir(s: str) -> str:
    """Model kodu yazılı aramada tür adı ve "ikinci el", "temiz" gibi sözler ayırt edici değildir: başlıkta aranmaz.
    Tür adı çıkınca arama başka bir ürüne dönüyorsa ("xiaomi 4 pro scooter" → telefon) numaranın önüne alınır."""
    from .kategori import kategori_bul
    from .tur import tur_sorgusu_mu
    duz = s.translate(_ASCII)
    if len(duz) != len(s) or not _MODEL_KODU.search(duz) or tur_sorgusu_mu(s):
        return s
    ilk = duz = re.sub(r"\s+", " ", duz)
    duz = re.sub(r"\s+", " ", _ILAN_SOZU.sub(" ", duz)).strip()
    for desen, ad, kalan in ((_TUR_SON, 2, 1), (_TUR_BAS, 1, 2)):
        m = desen.match(duz)
        if not m or not _MODEL_KODU.search(m.group(kalan)):
            continue
        kat = kategori_bul(m.group(kalan))
        if _FOTO_SOZU.search(m.group(ad)) and kat != "fotograf":
            continue  # "bosch serie 6 çamaşır makinesi", "xiaomi 360 güvenlik kamerası": tür adı ürünün parçasıdır
        if kat == kategori_bul(duz):
            duz = m.group(kalan)
        elif desen is _TUR_SON and "scooter" in m.group(ad):
            n = _MODEL_KODU.search(m.group(1))
            duz = f"{m.group(1)[:n.start()]}{m.group(2).split()[-1]} {m.group(1)[n.start():]}".strip()
    return duz if duz != ilk and _MODEL_KODU.search(duz) else s


def _marka_basa(s: str) -> str:
    """Marka sonda yazılmışsa başa alınır: "6400 sony", "17 pro max iphone" (sıra ürünü değiştirmez)."""
    from .tur import marka
    bas, _, son = s.rpartition(" ")
    if not bas or not son.isalpha() or not marka(son) or marka(bas) or not _MODEL_KODU.search(bas):
        return s
    return _govde_adi(f"{son} {bas}")


@lru_cache(maxsize=2_000)
def sorgu_ortak(sorgu: str) -> str:
    """Aramanın eşleştirmede kullanılan ortak biçimi. Değiştirecek bir şey yoksa metin olduğu gibi döner."""
    ham = istek.urun(sorgu)  # bütçe, şehir ve "almak istiyorum" gibi sözler ürün adı değildir (K-93)
    s = re.sub(r"\s+", " ", katla(ham)).strip()
    if not s:
        return ham
    ilk = s
    s = re.sub(r"(?<=[a-z0-9])['’](?:[a-zçğöşü]{1,4})\b", "", s)  # "iphone 17'nin"
    s = _marka_duzelt(s)
    # Bitişik ad + numara: "iphone17", "mini4pro", "avata2" ("insta360" adın kendisi; "a7c", "ps5" kısa koddur)
    s = re.sub(r"(?<![a-z0-9])(?!insta360|ilce|ddr|lpddr)([a-z]{3,})(\d+)(?=(?:pro|max|plus|mini|ultra|promax|lite|[a-z]?(?![a-z])))", r"\1 \2", s)
    duz = s.translate(_ASCII)
    foto = bool(FOTO_BAGLAMI.search(duz)) and not TELEFON_BAGLAMI.search(duz)
    s = re.sub(r"\s+", " ", ilan_metni(s, foto)).strip()
    # "m 365", "e 2", "v 50": tek harf + sayı aynı model kodudur ("iphone x 256" değil)
    s = re.sub(r"(?<![a-z0-9])(?!x )([a-z])[ -](\d{1,4})(?![a-z0-9.,]|\s*(?:adet|gb|tb|ay|yil))", r"\1\2", s)
    if foto:  # "sony 28 70": odak aralığı
        s = re.sub(r"\b(sony|canon|nikon|fuji\w*|sigma|tamron|panasonic)((?: (?:fe|ef|rf|z|e))?) (\d{2}) (\d{2,3})(?![a-z0-9.,])",
                   lambda m: f"{m.group(1)}{m.group(2)} {m.group(3)}-{m.group(4)}" if int(m.group(3)) < int(m.group(4)) else m.group(0), s)
    s = _marka_basa(_tur_sozunu_ayir(s))
    s = re.sub(r"(?<![a-z0-9])apple (?=iphone|1[1-9](?![0-9.,]))", "", s) if re.search(r"apple iphone", s) else \
        re.sub(rf"(?<![a-z0-9])apple (?=1[1-9](?:\s?{_SURUM})?(?![a-z0-9.,]))", "iphone ", s)
    # Marka yazılmadan "17 pro max", "13 mini": numara + sürüm adıyla başlayan arama iPhone'dur
    if re.match(rf"1[1-9]\s?{_SURUM}(?![a-z0-9])(?!\s*(?:inc|inch))", s) and not re.search(
            r"xiaomi|redmi|poco|honor|oneplus|realme|scooter|macbook|ipad|dji|samsung|galaxy|pixel|oppo|vivo", s):
        s = "iphone " + s
    s = re.sub(r"(?<![a-z0-9.,])(\d+) (gb|tb)(?![a-z])", r"\1\2", s)
    if _CIHAZ.search(s):
        # Birimsiz depolama: "17 pro max 512", "s24 ultra 256", "1 tera"
        s = re.sub(r"(?<![\d/])(64|128|256|512)\s*(?:g|giga|gigabyte|gib)?(?![a-z0-9/]|\s*(?:gb|tb|/))", r"\1gb", s)
        s = re.sub(r"(?<![a-z0-9])([12])\s*(?:tera|terabyte|t)(?![a-z])", r"\1tb", s)
        s = re.sub(r"(?<![a-z0-9.,])(?:1024\s*(?:gb)?|1000\s*gb)(?![a-z0-9])", "1tb", s)
        s = re.sub(r"(?<![a-z0-9.,])(?:2048|2000)\s*gb(?![a-z0-9])", "2tb", s)
        s = re.sub(r"(?<![a-z0-9])(?:yarim|yarım|0[.,]5)\s*(?:tb|tera\w*)(?![a-z])", "512gb", s)
    s = re.sub(r"\s+", " ", s).strip()
    return ham if s == ilk else s


def ciplak_hafiza(baslik: str):
    """Telefon başlığında birimi yazılmamış depolama ("17 Pro Max 256 Turuncu") → GB. İki farklı değer varsa None."""
    b = katla(baslik or "")
    d = {int(x) for x in re.findall(r"(?<![\d.,/+])(128|256|512)(?![\d.,/]|\s*(?:tl|lira|devir|dongu|döngü|adet)\b)", b)}
    d |= {1024 * int(x) for x in re.findall(r"(?<![a-z0-9.,])([12])\s*tera", b)}
    return d.pop() if len(d) == 1 else None


def yer_tutucu_fiyat(fiyat) -> bool:
    """9.999.999, 1.111.111, 123.456: satıcı fiyat yazmamış. 99.999 gibi vitrin fiyatları gerçek olabilir."""
    try:
        s = str(int(fiyat))
    except (TypeError, ValueError, OverflowError):
        return False
    return (len(s) >= 7 and len(set(s)) == 1) or (len(s) >= 6 and set(s) == {"1"}) or s in ("12345", "123456", "1234567", "12345678")
