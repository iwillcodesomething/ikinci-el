"""Arama kutusuna ürün adıyla birlikte yazılan istek: bütçe, şehir ve sohbet sözleri (K-93).

"iphone 17 pro max 50.000 tl altı izmir" → aranan ürün "iphone 17 pro max", bütçe en çok 50.000 TL, şehir İzmir.
Bütçe ve şehir model adında aranmaz; "Benim için önemli" ölçütleri gibi uygulanır ve yalnızca o arama için geçerlidir,
kayıtlı seçimler değişmez. Bütçe sayılması için sayının yanında "tl/bin" gibi bir para sözü ya da "altı, en fazla" gibi bir
sınır sözü gerekir; bunlar yoksa yalnızca "40.000", "45k" gibi tutar olduğu belli yazımlar sayılır. "a7 iii", "512", "28-70", "2024 model" bütçe değildir.
Deklanşör ("20 bin shutter altı"), garanti süresi ("6 ay garantili") ve pil yüzdesi ("pil 95 üstü") de ölçüttür (K-94).
"""

import re
from functools import lru_cache
from typing import List, NamedTuple, Optional, Tuple

_HARF = str.maketrans("çğıöşüâîûÇĞİIÖŞÜÂÎÛ’‘`´", "cgiosuaiucgiiosuaiu''''")


class Istek(NamedTuple):
    urun: str                   # aramanın kalan, ürünü anlatan bölümü (yazıldığı gibi)
    en_cok: Optional[int]
    en_az: Optional[int]
    sehir: Optional[str]
    shutter: Optional[int] = None  # en çok deklanşör sayısı (K-94)
    garanti: Optional[int] = None  # en az garanti süresi, ay
    pil: Optional[int] = None      # en az pil sağlığı, %
    guc: Optional[int] = None      # en az güç, watt (K-95)
    guc_ust: Optional[int] = None  # en çok güç, watt
    dis: tuple = ()                # istenmeyenler: dislama.Dis (K-96)


def _duz(s: str) -> str:
    """Uzunluğu değişmeden katlar; bulunan yerler yazılan metinden kesilebilir."""
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in s.translate(_HARF))


# ---------------- bütçe ----------------
_EK = r"(?:'?(?:n?[iu]n|y?[iua]|y?e|d[ae]n?|t[ae]n?|n?[ae]|lik|luk))?"
_RAKAM = r"(\d{1,3}(?:[. ]\d{3})+(?!\d)|\d+(?:[.,]\d{1,2})?(?!\d))(?:'(?:y?[ae]|n?[iu]n|d[ae]n?))?"
_SAYI = r"(?<![a-z0-9.,/-])" + _RAKAM
_KAT = r"(?:\s*(bin|k|milyon|mn)" + _EK + r")?"
_PARA = r"(?:\s*(tl|₺|lira|try)" + _EK + r")?"
# Paranın değil başka bir ölçünün sınırı: "10 bin shutter altı", "en fazla 5000 km", "20 bin mah"
_OLCU = (r"(?!\s*(?:km|kilometre|mah|gb|tb|mm|mp|inc|shutter|shuter|deklansor|cekim|kare|watt?|w|volt|v|devir|dongu|m?hz|rpm|adet|ay|yil|gun|model|"
         r"btu|kg|litre|saat|cc|hp|dpi|pil)(?![a-z]))")
_TUTAR = _SAYI + _KAT + _PARA + r"(?![a-z0-9])" + _OLCU
# "17 pro max 50 bin": "max" modelin adıdır
_ONCE_COK = r"(?:en (?:fazla|cok|yuksek)|(?<!pro )(?<!promax )(?:maks|max)(?:imum)?|azami|ust (?:sinir|limit)i?|butce(?:m|si)?(?: en (?:fazla|cok))?)\s*:?\s*"
_ONCE_AZ = r"(?:en (?:az|dusuk)|min(?:imum)?|asgari|alt (?:sinir|limit)i?)\s*:?\s*"
_SONRA_COK = (r"\s*(?:(?:ve |ya da |veya )?alt[iı](?:nda(?:ki)?|na)?|(?:ve )?asagisi?|(?:kadar|civari(?:nda)?|gecmesin|gecmeyen|asmasin|asmayan)|"
              r"(?:daha )?(?:ucuz|dusuk|asagi|az)|(?:maks|max)(?:imum)?|en (?:fazla|cok)|butce(?:m|li|yle|si|mle)?(?: var)?)(?![a-z])")
_SONRA_AZ = r"\s*(?:(?:ve |ya da |veya )?(?:ustu(?:nde(?:ki)?|ne)?|uzeri(?:nde)?|yukari(?:si)?)|(?:daha )?(?:pahali|yuksek))(?![a-z])"
_ARALIK = re.compile(_SAYI + _KAT + _PARA + r"(\s*(?:-|–|ile|ila|ve)\s*|\s+)" + _RAKAM + _KAT + _PARA + r"(?![a-z0-9])" + _OLCU +
                     r"(\s*(?:arasi(?:nda(?:ki)?)?|araligi(?:nda)?))?(?![a-z])")
_COK = [re.compile(r"(?<![a-z0-9])" + _ONCE_COK + _TUTAR + "(?:" + _SONRA_COK + ")?"), re.compile(_TUTAR + _SONRA_COK)]
_AZ = [re.compile(r"(?<![a-z0-9])" + _ONCE_AZ + _TUTAR + "(?:" + _SONRA_AZ + ")?"), re.compile(_TUTAR + _SONRA_AZ)]
_YALIN = re.compile(_TUTAR)  # "sony a7c 40000 tl": sınır sözü yok ama para sözü var, harcanabilecek tutardır
EN_AZ_SAYI = 1000  # para sözü yazılmadan bundan küçük sayı bütçe sayılmaz ("en fazla 45", "16 altı")


def _tutar(sayi: str, kat: Optional[str], para: Optional[str]) -> Optional[int]:
    if re.fullmatch(r"\d{1,3}(?:[. ]\d{3})+", sayi):
        n = float(re.sub(r"[. ]", "", sayi))
    else:
        n = float(sayi.replace(",", "."))
    n *= {"bin": 1_000, "k": 1_000, "milyon": 1_000_000, "mn": 1_000_000}.get(kat or "", 1)
    if kat == "k" and n >= 1_000_000:
        return None  # "i9 14900k": işlemci adı
    if not kat and not para and (n < EN_AZ_SAYI or 1990 <= n <= 2040):
        return None  # model numarası ya da yıl olabilir
    return int(n) if 100 <= n < 100_000_000 else None


def _kes(ham: str, bas: int, son: int) -> str:
    return re.sub(r"\s+", " ", f"{ham[:bas]} {ham[son:]}").strip()


def _yalin_aralik(ham: str, s1: str, k1: Optional[str], ayrac: str, s2: str) -> bool:
    """Para sözü olmadan yazılmış aralık: "55000-60000", "55000 60000", "55.000 - 60.000" (K-97). İki sayı da yuvarlak tutar olmalı;
    çizgiyle en az 3.000 ("sony 6400-6600", "i5 10400-12400", "3000-3600 mhz" değil), boşlukla en az 10.000."""
    if k1 or _tutar_olamaz(_duz(ham)):
        return False
    a, b = _tutar(s1, None, "tl"), _tutar(s2, None, "tl")
    en_az = 3_000 if ayrac.strip() else 10_000
    return bool(a and b and a != b and min(a, b) >= en_az and max(a, b) <= 5 * min(a, b) and not a % 500 and not b % 500)


def _butce_ayir(ham: str) -> Tuple[str, Optional[int], Optional[int]]:
    cok = az = None
    m = _ARALIK.search(_duz(ham))
    while m:
        s1, k1, p1, ayrac, s2, k2, p2, arasi = m.groups()
        if not (arasi or k2 or p2) and _yalin_aralik(ham, s1, k1, ayrac, s2):
            a, b = _tutar(s1, k1, "tl"), _tutar(s2, None, "tl")
            return _kes(ham, *m.span()), max(a, b), min(a, b)
        # "28-70", "rtx 4070 20.000 tl": yan yana iki sayı tek başına fiyat aralığı değildir
        if (arasi or k2 or p2) and (ayrac.strip() or k1 or p1):
            a, b = _tutar(s1, k1 or k2, p1 or p2), _tutar(s2, k2, p2)
            if a and b and a < b:
                return _kes(ham, *m.span()), b, a
        m = _ARALIK.search(_duz(ham), m.start() + len(s1))  # "ipad air 5 10-15 bin": aralık ikinci sayıdan başlayabilir
    for desenler, ust in ((_COK, True), (_AZ, False)):
        for d in desenler:
            for m in d.finditer(_duz(ham)):
                n = _tutar(*m.groups()[:3])
                if n:
                    ham = _kes(ham, *m.span())
                    cok, az = (n, az) if ust else (cok, n)
                    break
            if (cok if ust else az):
                break
    if not cok and not az:
        for m in _YALIN.finditer(_duz(ham)):
            if m.group(3) or m.group(2) in ("bin", "milyon", "mn"):
                n = _tutar(*m.groups()[:3])
                if n:
                    return _kes(ham, *m.span()), n, None
    return ham, cok, az


# Sayının tutar değil kapasite, ayar ya da güç olduğu ürünler: "anker powerbank 20.000", "vestel klima 12000", "18k altın kolye"
_TUTAR_DEGIL = re.compile(r"(?<![a-z])(?:power ?bank|klima|projeksiyon|jenerator|lumen|tasinabilir sarj)")
_MADEN = re.compile(r"(?<![a-z])(?:altin|gumus|gold)")


def _tutar_olamaz(d: str) -> bool:
    """d: katlanmış arama. "gümüş" ve "altın" markalı üründe renktir ("iphone 17 pro max gümüş 60000"), kolyede ağırlık ve ayar taşır (K-97)."""
    from .tur import marka
    return bool(_TUTAR_DEGIL.search(d) or (_MADEN.search(d) and not marka(d)))


# ---------------- ürünün durumu: deklanşör, garanti süresi, pil (K-94) ----------------
_SHUTTER = r"(?:shutt?er|shuter|sutter|deklansor|cekim|perde)(?:'?(?:l[iu]k?|dan|den|da|de|[iu]n|i|u))?(?: sayi(?:si|li)?)?(?![a-z])"
_SINIR_COK = r"(?:en (?:fazla|cok)|maks(?:imum)?|max(?:imum)?|azami)"
_SINIR_AZ = r"(?:en az|min(?:imum)?|asgari)"
_ALTI = (r"(?:\s*(?:(?:ve |veya )?(?:daha )?(?:alt[iı](?:nda(?:ki)?|na)?|asagi(?:si|da)?|az|dusuk)|kadar|(?:gec|as)me(?:sin|yen)|as(?:masin|mayan)|"
         r"civari(?:nda)?|" + _SINIR_COK + r")(?: olan| olsun)?(?![a-z]))")
_USTU = r"(?:\s*(?:\+|(?:ve |veya )?(?:daha )?(?:ustu(?:nde(?:ki)?|ne)?|uzeri(?:nde(?:ki)?)?|yukari(?:si|da)?|fazla(?:si)?|yuksek)(?: olan| olsun)?(?![a-z])))"
_ADET = r"(?<![a-z0-9.,/-])(?:\d{1,3}(?:\.\d{3})?(?:\s*(?:bin|k))?\s*[-–]\s*)?(\d{1,3}(?:[. ]\d{3})+(?!\d)|\d+(?:[.,]\d)?(?!\d))(?:'(?:y?[ae]|n?[iu]n|d[ae]n?))?(?:\s*(bin|k)" + _EK + r")?(?![a-z0-9])"
_PARASIZ = r"(?!\s*(?:tl|₺|lira)(?![a-z]))"
_ON = r"(?<![a-z0-9])"
# "20 bin shutter altı", "en fazla 30000 shutter", "20 binin altında shutter"; sınır sözü yoksa da sayı üst sınırdır
_SHUTTER_ONCE = re.compile(rf"(?:{_ON}{_SINIR_COK}\s*)?{_ADET}{_PARASIZ}({_ALTI})?\s*{_SHUTTER}{_ALTI}?")
_SHUTTER_SONRA = re.compile(rf"{_ON}(?:{_SINIR_COK}\s*)?{_SHUTTER}\s*:?\s*(?:{_SINIR_COK}\s*)?{_ADET}{_PARASIZ}{_ALTI}?")
_GARANTI = r"garanti(?:si|li|lisi)?(?: suresi)?(?: olan| olsun| kalan| var| devam eden)?(?![a-z])"
_SURE = r"(?<![a-z0-9.,/-])(\d{1,2})\s*(ay|yil|sene)(?:lik)?(?![a-z])"
_GARANTILER = [re.compile(rf"(?:{_ON}{_SINIR_AZ}\s*)?{_SURE}(?:\s*(?:daha|ve uzeri|uzeri|ustu|resmi|magaza|turkiye|distributor|apple|sony|samsung|xiaomi))*\s*{_GARANTI}"),
               re.compile(rf"{_ON}{_GARANTI}\s*:?\s*(?:{_SINIR_AZ}\s*)?{_SURE}{_USTU}?")]
_PIL = r"(?:pil|batarya)(?:i|li|si|in)?(?: (?:sagligi|durumu|yuzdesi|kapasitesi))?"
_YUZDE = r"(?:%\s*|yuzde\s*)?(?<![0-9.,a-z-])(100|[5-9]\d)(?!\d|[.,]\d)(?:'(?:y?[ae]|n?[iu]n|d[ae]n?))?(?![a-z])"
_PILLER = [re.compile(rf"(?:{_ON}{_SINIR_AZ}\s*)?(?<![a-z0-9]){_PIL}\s*:?\s*(?:{_SINIR_AZ}\s*)?{_YUZDE}(?!\s*(?:mah|ah|wh|w|adet|ay|gun)(?![a-z])){_USTU}?"),
           re.compile(rf"(?:{_ON}{_SINIR_AZ}\s*)?{_YUZDE}{_USTU}?\s*{_PIL}(?![a-z]){_USTU}?")]
PIL_KATEGORILERI = {"telefon", "tablet", "dizustu", "saat"}  # pil yüzdesi okunan ürünler; "np-fz100 pil", "powerbank" değil


def _shutter_ayir(ham: str) -> Tuple[str, Optional[int]]:
    d = _duz(ham)

    def sayi(m, k):
        n = _tutar(m.group(k), m.group(k + 1), "tl")
        return n if n and 300 <= n <= 1_000_000 else None
    once = next((m for m in _SHUTTER_ONCE.finditer(d) if sayi(m, 1)), None)
    sonra = next((m for m in _SHUTTER_SONRA.finditer(d) if sayi(m, 1)), None)
    if once and sonra:
        # "40 bin altı shutter 20 bin": ilk sayı bütçedir. "sony 6400 shutter 20 bin": 6400 modeldir
        model = not once.group(2) and once.group(1).isdigit() and re.fullmatch(r"[1-9]\d{3}", once.group(1))
        once = None if once.group(3) or model else once
    m = once or sonra
    if not m or (m is once and re.search(r"(?<![a-z])(?:sony|alpha|alfa|canon|nikon) $", d[:m.start(1)]) and not m.group(2)):
        return ham, None  # "canon 1300 shutter": sayı modelin adı olabilir
    return _kes(ham, *m.span()), sayi(m, 1)


def _garanti_ayir(ham: str) -> Tuple[str, Optional[int]]:
    for desen in _GARANTILER:
        m = desen.search(_duz(ham))
        if m:
            ay = int(m.group(1)) * (1 if m.group(2) == "ay" else 12)
            if 1 <= ay <= 60:
                return _kes(ham, *m.span()), ay
    return ham, None


def _pil_ayir(ham: str) -> Tuple[str, Optional[int]]:
    from .kategori import kategori_bul
    for desen in _PILLER:
        m = desen.search(_duz(ham))
        if m:
            kalan = _kes(ham, *m.span())
            return (kalan, int(m.group(1))) if kategori_bul(kalan) in PIL_KATEGORILERI else (ham, None)
    return ham, None


# "elektrikli scooter 500w", "350 watt", "en fazla 250w": yazılan güç en az, sınır sözü varsa en çok değerdir (K-95)
_GUC = re.compile(rf"{_ON}(?:(?:motor )?gucu )?(?:(?:({_SINIR_COK})|{_SINIR_AZ})\s*)?(?<![0-9.,/-])(\d{{2,4}}|\d\.\d{{3}})\s*(?:watt?|vat|w)"
                  rf"(?:'?(?:l[iu]k|[iu]n|[td]an))?(?:(?!\s*{_SINIR_COK}\s*\d)({_ALTI})|{_USTU})?(?:\s*(?:motor(?:lu|u)?|gucunde|gucu|guclu)(?![a-z]))*(?![a-z0-9])")
_GUC_YOK = {"telefon", "tablet", "dizustu", "masaustu", "ekran_karti", "islemci", "fotograf", "lens", "monitor", "tv"}


def _guc_ayir(ham: str) -> Tuple[str, Optional[int], Optional[int]]:
    from .kategori import AKSESUAR_SORGU, kategori_bul
    m = _GUC.search(_duz(ham))
    if not m or AKSESUAR_SORGU.search(_duz(ham)):
        return ham, None, None  # "65w şarj aleti": sayı ürünün adıdır, başlıkta aranır
    kalan = _kes(ham, *m.span())
    if not kalan or kategori_bul(kalan) in _GUC_YOK:
        return ham, None, None
    n, ust = int(m.group(2).replace(".", "")), bool(m.group(1) or m.group(3))
    m2 = _GUC.search(_duz(kalan))
    if m2 and bool(m2.group(1) or m2.group(3)) != ust:  # "en az 350w en fazla 800w"
        n2, kalan = int(m2.group(2).replace(".", "")), _kes(kalan, *m2.span())
        return (kalan, n2, n) if ust else (kalan, n, n2)
    return (kalan, None, n) if ust else (kalan, n, None)


def _yalin_tutar(ham: str) -> Tuple[str, Optional[int]]:
    """Para ve sınır sözü olmadan yazılmış tutar: "sony a7c 40.000", "s24 ultra 45k", aramanın sonunda "iphone 17 pro max 50000".
    Noktalı binlik en az 2.000; "k" en az 15 ("4k", "8k", "12k" görüntü boyutudur); yalın sayı aramanın sonunda, en az 10.000,
    bine tam bölünüyor ve kalan bölümde model numarası varsa ("rtx 4070", "i5 12500", "rolex 126610" tutar değildir)."""
    d = _duz(ham)
    if _tutar_olamaz(d):
        return ham, None
    for m in _YALIN.finditer(d):
        sayi, kat, _ = m.groups()
        n = _tutar(sayi, kat, "tl")
        noktali = not kat and re.fullmatch(r"\d{1,3}(?:\.\d{3})+", sayi)
        yalin = not kat and sayi.isdigit() and m.end() == len(d) and re.search(r"\d", d[:m.start()])
        if n and ((noktali and n >= 2_000) or (kat == "k" and n >= 15_000) or (yalin and n >= 10_000 and n % 1_000 == 0)):
            return _kes(ham, *m.span()), n
    return ham, None


# ---------------- şehir ----------------
SEHIRLER = ("Adana Adıyaman Afyonkarahisar Ağrı Aksaray Amasya Ankara Antalya Ardahan Artvin Aydın Balıkesir Bartın Batman Bayburt Bilecik "
            "Bingöl Bitlis Bolu Burdur Bursa Çanakkale Çankırı Çorum Denizli Diyarbakır Düzce Edirne Elazığ Erzincan Erzurum Eskişehir "
            "Gaziantep Giresun Gümüşhane Hakkari Hatay Iğdır Isparta İstanbul İzmir Kahramanmaraş Karabük Karaman Kars Kastamonu Kayseri "
            "Kilis Kırıkkale Kırklareli Kırşehir Kocaeli Konya Kütahya Malatya Manisa Mardin Mersin Muğla Muş Nevşehir Niğde Ordu Osmaniye "
            "Rize Sakarya Samsun Siirt Sinop Sivas Şanlıurfa Şırnak Tekirdağ Tokat Trabzon Tunceli Uşak Van Yalova Yozgat Zonguldak").split()
_SEHIR = {_duz(s): s for s in SEHIRLER}
_SEHIR.update({"afyon": "Afyonkarahisar", "antep": "Gaziantep", "maras": "Kahramanmaraş", "urfa": "Şanlıurfa", "izmit": "Kocaeli", "adapazari": "Sakarya"})
_ORTAK_AD = {"van", "ordu", "batman", "mus", "agri", "usak", "kars", "aydin", "tokat"}  # başka anlamı da olan adlar: yalnızca ekle ("van'da")
_S_EK = r"(?:'?(?:d[ae]n?(?:ki)?|t[ae]n?(?:ki)?)|(?: ili| sehri)?(?: ic(?:i|inde)))"
_SEHIR_DESEN = re.compile(r"(?<![a-z0-9'])(" + "|".join(sorted(_SEHIR, key=len, reverse=True)) + rf")({_S_EK})?(?![a-z0-9'])")


_SEHIR_VEYA = re.compile(rf"(?<![a-z0-9'])(?:{'|'.join(_SEHIR)}){_S_EK}?(\s*(?:,|/|\s(?:veya|veyahut|ya da|yada|ve)\s)\s*)(?=(?:{'|'.join(_SEHIR)}){_S_EK}?(?![a-z0-9']))")


def _sehir_ayir(ham: str) -> Tuple[str, Optional[str]]:
    bulunan: List[str] = []
    m = _SEHIR_VEYA.search(_duz(ham))
    while m:  # "ankara veya izmir": bağlaç ürün adında kalmasın
        ham = f"{ham[:m.start(1)]} {ham[m.end(1):]}"
        m = _SEHIR_VEYA.search(_duz(ham))
    while True:
        m = next((m for m in _SEHIR_DESEN.finditer(_duz(ham)) if m.group(2) or m.group(1) not in _ORTAK_AD), None)
        if not m or not _kes(ham, *m.span()):
            return ham, ", ".join(bulunan) or None
        ham = _kes(ham, *m.span())
        if _SEHIR[m.group(1)] not in bulunan:
            bulunan.append(_SEHIR[m.group(1)])


# ---------------- sohbet sözleri ----------------
# Ürünü anlatmayan dilek: motor zaten en uygun ilanı arıyor. Tür aramasında ("en ucuz elektrikli scooter") tek böyle söz öneriyi yok ediyordu (K-97)
_DILEK = (r"en (?:ucuz|uygun|hesapli|ekonomik|kaliteli|guzel|iyi|populer|cok satan|cok tercih edilen|dusuk fiyatli)(?:[iu]|(?:lar|ler)[iu]?)?(?: fiyat(?:li|a|lar\w*)?)?|"
          r"(?:cok )?(?:uygun|ucuz|hesapli|makul|iyi) fiyat(?:li|a|tan|lar\w*)?|fiyat[ /-]performans\w*|f/p|"
          r"fiyat(?:i|lari|lar)?(?: (?:uygun|ucuz|makul)(?: olan| olsun)?)?|hesapli|ekonomik|butce dostu|kaliteli(?: bir)?|(?:iyi|guzel)(?: bir)?(?! durum)|"
          r"(?:(?:ucuz|uygun|temiz) )?bir(?: adet| tane)?(?! (?:ay|yil|hafta|gun|kez|kere|sahip\w*|el)(?![a-z]))|populer|cok satan(?:lar)?|baslangic (?:icin|seviyesi\w*|olarak|modeli)|(?:yeni )?baslayan(?:lar)?(?: icin)?|acemi(?:ler)?(?: icin)?|"
          r"(?:model|cesit|ilan)leri|ilanlari|tavsiyesi?|onerilen|onerileri")
_SOHBET = re.compile(
    r"(?<![a-z0-9'])(?:(?:satin )?alma(?:k|yi)?(?: (?:istiyorum|isterim|istiyom|dusunuyorum|planliyorum|lazim))|(?:satin )?al(?:acagim|icam|acam)|"
    r"ariyorum|ariyom|bakiyorum|istiyorum|lazim|gerekiyor|var mi(?:dir)?|bul(?:ur musun)?|"
    r"oner(?:ir misin|isi)?|goster(?:ir misin)?|(?:fiyat(?:i|lari|lar)? )?ne kadar|kac (?:para|tl|lira)|sahibinden(?:\.com|\.com'?da)?|letgo(?:'?da)?|"
    r"butce(?:m|si)?(?: var)?|civarinda|lutfen|acil(?:en)?|bana|" + _DILEK + r")(?![a-z0-9'])")


_E_ARAC = re.compile(r"(?<![a-z0-9])e[ -]?(?:(scooter|skuter|skoter|kick ?scooter)|(bike|bisiklet))(?![a-z0-9])")


def _e_arac(ham: str) -> str:
    """"e-scooter", "escooter", "ebike": elektrikli scooter ve elektrikli bisikletin kısa yazımı (K-98)."""
    m = _E_ARAC.search(_duz(ham))
    if not m:
        return ham
    on = "" if "elektrikli" in _duz(ham) else "elektrikli "
    return f"{ham[:m.start()]}{on}{'scooter' if m.group(1) else 'bisiklet'}{ham[m.end():]}"


@lru_cache(maxsize=2_000)
def ayir(sorgu: str) -> Istek:
    """Aramayı ürün, bütçe ve şehre ayırır. Ayrılacak bir şey yoksa ya da ürün kalmıyorsa arama olduğu gibi döner."""
    ham = re.sub(r"\s+", " ", sorgu or "").strip()
    from . import dislama
    kalan, dis = dislama.ayir(_e_arac(ham))  # önce: "yurt dışı olmasın", "50 bin üstü olmasın" sonraki adımlarda tersine okunmasın (K-96)
    kalan, shutter = _shutter_ayir(kalan)
    kalan, garanti = _garanti_ayir(kalan)
    kalan, pil = _pil_ayir(kalan)
    kalan, guc, guc_ust = _guc_ayir(kalan)
    kalan, cok, az = _butce_ayir(kalan)
    kalan, sehir = _sehir_ayir(kalan)
    d = re.sub(r"\s+", " ", _duz(kalan))
    m = _SOHBET.search(d)
    while m:
        kalan = _kes(kalan, *m.span())
        m = _SOHBET.search(_duz(kalan))
    kalan = re.sub(r"^[\s,;:.–-]+|[\s,;:–?!.-]+$", "", kalan)
    if not cok and not az:
        kalan, cok = _yalin_tutar(kalan)
    from . import secenek
    kalan = secenek.ayir(kalan)[0]  # "ankara veya izmir", "mavi ya da gümüş" ayrılınca boşta kalan bağlaç (K-97)
    if not re.search(r"[a-zA-Z0-9]", _duz(kalan)) or kalan == ham:
        return Istek(sorgu or "", None, None, None)
    return Istek(kalan, cok, az, sehir, shutter, garanti, pil, guc, guc_ust, dis)


def urun(sorgu: str) -> str:
    """Siteye ve eşleştirmeye giden metin: bütçe, şehir ve sohbet sözleri olmadan aranan ürün."""
    return ayir(sorgu).urun
