"""Aramada yazan durum sözcükleri (K-90): "sony a7 iii düşük shutter", "dji osmo pocket 3 kutulu".

Durum sözcüğü model adının parçası değildir ve ilanı elemez. Aramadan ayrılır, her ilanda ayrıca denetlenir:
- Özelliği yazan uygun ilan varsa öneri onların en iyisidir.
- Hiçbirinde yazmıyorsa ürünün olağan önerisi verilir ve eşleşmeyen özellik söylenir.
- Kanıt ilanın özellik tablosu, başlığı ve açıklamasıdır; tablodaki alan adı ("Garanti") değil değeri ("Garantisi Yok") okunur (K-91).
"""

import re
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from . import alanlar
from .normalize import katla

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
DUSUK_CEKIM = 20_000  # "düşük shutter": 200 bin ömürlü gövdenin %10'u; ilanlardaki "düşük shutter" yazımı da sayılır
# Kanıttan sonra gelen olumsuzluk: "garantisi yok", "faturası mevcut değil", "kutusu bulunmuyor"
_YOK = (r"(?!\W{0,3}(?:(?:su an|maalesef|mevcut|var|suresi|kapsaminda)\W{1,3})?(?:yok|degil|bitti|bitmis|biten|sona erdi|doldu|dolmus|kalmadi|"
        r"kayip|bulunm[au]|mevcut degil|disi(?![a-z])))")
# Dükkânın hizmet sözü ilandaki ürünün garantisi değildir ("cihazlarınız için garantili yazılım desteği")
_SOZDE = r"(?!\s*(?:teknik servis|yazilim|hizmet|olan urunlerimiz))"

# ad → (aramadaki yazım, ilandaki kanıt)
OZELLIKLER = {
    "düşük shutter": (r"(?:dusuk|az) (?:shutter|shuter|deklansor|cekim)(?:li| sayili)?|(?:shutter|cekim)i? (?:dusuk|az)",
                      r"(?:dusuk|az) (?:shutter|shuter|deklansor|cekim)"),
    "çiziksiz": (r"ciziksiz|cizik siz|cizgisiz|hatasiz|kusursuz|sorunsuz|tertemiz",
                 r"ciziksiz|cizik\w* yok|hatasiz|kusursuz|sorunsuz|tertemiz|cok temiz|sifir (?:gibi|ayarinda)|sifirdan farksiz|10/10"),
    "sıfır ayarında": (r"sifir (?:ayarinda|gibi)|sifirdan farksiz|yeni gibi|az kullanilmis",
                       r"sifir (?:gibi|ayarinda|sayilir)|0 (?:gibi|ayarinda)|sifirdan farksiz|yeni gibi|(?:cok )?az kullanil\w*|tertemiz"),
    "sıfır": (r"sifir(?: kapali kutu)?|kapali kutu",
              r"sifir(?! ?(?:gibi|ayar(?:in)?da|sayilir|niyetine|tadinda|al[iı]n|ald[iı]|emsal)|dan)|kapali kutu|kutusu acilmamis|acilmamis"),
    "kutulu": (r"(?:full |tam )?kutulu|kutusuyla|full kutu|kutusu ile",
               r"kutulu|kutusu(?: |\W{1,3})(?:var|mevcut|ile|duruyor|bende)" + _YOK + r"|kutusuyla|(?:full|tam) kutu|"
               r"kutu(?:su)?\W{0,3}(?:ve )?fatura(?:si)?\W{0,3}(?:var|mevcut|tam|full|duruyor)" + _YOK),
    # "Türkiye garantili" iki şey ister: önce yurt içi ayrılır, "garantili" kalır
    "yurt içi": (r"yurt ?ici|(?:tr|turkiye) cihaz\w*|(?:apple )?(?:tr|turkiye)(?= garanti)|tr",
                 r"yurt ?ici|(?:tr|turkiye) (?:cihaz|garanti|urun)|apple (?:tr|turkiye)"),
    "yurt dışı": (r"yurt ?disi\w*|y\.? ?d\.?|kayitsiz", r"yurt ?disi|y\.? ?d(?![a-z0-9])|kayitsiz"),
    "çift e-sim": (r"(?:cift|2|iki|dual) e[ -]?sim(?:li)?", r"(?:cift|2|iki|dual) e[ -]?sim"),
    "çift sim": (r"(?:cift|2|iki|dual) (?:(?:fiziki|fiziksel|nano) )?(?:sim|hat)(?:li)?(?: kart(?:li)?)?|cift fiziki",
                 r"(?:cift|2|iki|dual) (?:(?:fiziki|fiziksel|nano) )?(?:sim|hat)(?!\w* ?(?:li )?model\w*imiz)|cift fiziki(?! sim)"),
    "fiziki sim": (r"(?:tek )?(?:fiziki|fiziksel) (?:sim|hat)(?:li)?(?: kart(?:li)?)?",
                   r"(?:fiziki|fiziksel) (?:sim|hat)(?!\w* ?(?:li )?model\w*imiz)" + _YOK + r"|(?:1|bir|tek|cift) (?:fiziki|sim)"),
    "faturalı": (r"faturali", r"faturali(?! satis)|fatura(?:si)?\W{0,3}(?:var|mevcut|ile|tam|full|duruyor)" + _YOK + r"|e-?fatura" + _YOK),
    "garantili": (r"garantili|garantisi (?:var|devam eden|suren)", r"garanti(?:lid?i?r?|l|si|)(?![a-z])" + _YOK + _SOZDE),
    "takassız": (r"takassiz|takas(?:i)? (?:yok|olmaz|olmasin|istemiyorum)", r"takassiz|takas\w{0,3}\W{1,3}(?:\w+\W+)?(?:yok|olmaz|yapilmaz|yapmiyor\w*|istemi\w+|"
                 r"dusunm\w+|kabul (?:etm|edilm)\w+|yollamayin|teklif etmeyin\w*)"),
    "pazarlıksız": (r"pazarliksiz|pazarlik(?:i)? yok", r"pazarliksiz|pazarlik\w{0,3}\W{1,3}(?:\w+\W+)?(?:yok|olmaz|dusunm\w+|maalesef|yapilmaz)|son fiyat"),
    "pazarlıklı": (r"pazarlikli|pazarlik (?:var|olur|payi)|pazarliga acik",
                   r"pazarlikli|pazarlig\w* acik|pazarlik\w{0,3}\W{1,3}(?:\w+\W+)?(?:var|olur|yapilir|yapilabilir|konusulabilir|payi(?! (?:yok|maalesef))|mumkun)"),
    "takaslı": (r"takasli|takas olur", r"takasli|takas (?:olur|olabilir|yapilir|imkani|evet|mevcut)" + _YOK),
    "kumandalı": (r"(?<!uzaktan )kumandali", r"kumanda(?:li|si|)(?![a-z])" + _YOK),
    # Satıcı türü taranan ilanlarda ayrı bir alan değil; dükkân olduğunu kendisi yazan ilan öne geçer (K-93)
    "mağazadan": (r"(?:magaza|dukkan)(?:dan|si|)", r"(?:magaza|dukkan|sube|firma)(?:miz|miz[a-z]+|lar[iı]miz[a-z]*)(?![a-z])"),
    "çantalı": (r"cantali", r"canta(?:li|si|)(?![a-z])" + _YOK),
}
# Yalnızca telefonda anlamlı olanlar; "tr", "yd", "çift hat" başka üründe model adının ya da başka bir sözün parçası olabilir
TELEFONDA = ("yurt içi", "yurt dışı", "çift e-sim", "çift sim", "fiziki sim")
# Bunların açık yazılışı her üründe aynı anlamdadır: "sony a7c yurt içi garantili" (K-95)
_HER_URUNDE = {"yurt içi": re.compile(r"(?<![a-z0-9])(?:yurt ?ici|turkiye(?= garanti))(?![a-z0-9])"),
               "yurt dışı": re.compile(r"(?<![a-z0-9])yurt ?disi\w*(?![a-z0-9])")}
# Tür aramasında da ayrılanlar: başlıkta pek yazmaz, başlıkta aranınca bütün ilanlar eleniyordu ("elektrikli scooter
# takassız", "garantili elektrikli scooter"). "kutulu" ve "faturalı" başlıkta yazar, eski yoldan aranır (K-95)
TURDE = {"kumandalı", "garantili", "takaslı", "takassız", "pazarlıklı", "pazarlıksız", "mağazadan"}
# Satıcının övgüsü değil doğrulanabilir bilgi: gövde ilanlarında yazmıyorsa paket/kit ilanındaki kanıt da sayılır
SOMUT = {"kumandalı", "çantalı", "kutulu", "faturalı", "garantili", "takaslı"}
# İlanın özellik tablosundaki karşılığı: ad → (alan, olumlu değer, olumsuz değer). Tablo dolduysa serbest metne bakılmaz:
# dükkânlar her ilana "cihazlarımız mağaza garantilidir" yazıp tabloda "Garantisi Yok" seçiyor (K-91)
ALANDAN = {
    "garantili": ("garanti", r"var|garantili|yil|ay\b", r"yok|garantisiz"),
    "takaslı": ("takas", r"evet|var", r"hayir|yok"),
    "takassız": ("takas", r"hayir|yok", r"evet|var"),
    "mağazadan": ("kimden", r"magaza|galeri|kurumsal|yetkili", r"sahib"),
    "yurt içi": ("alindigi yer", r"yurt ?ici|turkiye", r"yurt ?disi"),
    "yurt dışı": ("alindigi yer", r"yurt ?disi", r"yurt ?ici|turkiye"),
}
# Başlığı bunun tersini söyleyen ilan ("… YD", tabloda "Yurt içi") kanıt sayılmaz
TERSI = {"yurt içi": "yurt dışı", "yurt dışı": "yurt içi"}
_AYIR = {ad: re.compile(rf"(?<![a-z0-9])(?:{d[0]})(?![a-z0-9])") for ad, d in OZELLIKLER.items()}
_KANIT = {ad: re.compile(rf"(?<![a-z0-9])(?:{d[1]})") for ad, d in OZELLIKLER.items()}


def _k(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


@lru_cache(maxsize=2_000)
def ozellik_ayir(sorgu: str) -> Tuple[Tuple[str, ...], str]:
    """("dji osmo pocket 3 kutulu") → (("kutulu",), "dji osmo pocket 3"). Yalnızca belirli bir model aranıyorsa ayrılır;
    "kutulu lego" gibi tür aramaları eski yoldan gider."""
    from .kategori import kategori_bul
    from .tur import marka, marka_sorgusu_mu, tur_sorgusu_mu
    from .yazilis import model_kodu_var
    s = _k(sorgu)
    if len(s) != len(sorgu or "") or tur_sorgusu_mu(sorgu or ""):
        return (), sorgu
    adlar, kalan = [], sorgu
    telefon = kategori_bul(sorgu or "") == "telefon"
    for ad, d in _AYIR.items():
        if ad in TELEFONDA and not telefon:
            if ad not in _HER_URUNDE:
                continue
            d = _HER_URUNDE[ad]
        m = d.search(_k(kalan))
        if m:
            adlar.append(ad)
            kalan = re.sub(r"\s+", " ", kalan[:m.start()] + " " + kalan[m.end():]).strip(" -,/")
    # Belirli bir ürün kalmalı: model kodu ("a7 iii") ya da marka + seri adı ("volta vsm"); "garantili volta" marka aramasıdır
    if not adlar or not (model_kodu_var(_k(kalan)) or
                         (marka(_k(kalan)) and not marka_sorgusu_mu(kalan) and not tur_sorgusu_mu(kalan)) or
                         (set(adlar) <= TURDE and tur_sorgusu_mu(kalan))):  # "kumandalı drone" (K-94)
        return (), sorgu
    return tuple(adlar), kalan


# ---------------- tür aramasında ürünü niteleyen söz (K-97) ----------------
_KM = r"(?:km|kilometre)(?:'?(?:lik|ye|ye kadar|den fazla))?"
_AZ = r"(?:(?:en az|min(?:imum)?) )?"
_OLCULER = [  # (aramadaki yazım, özelliğin adı)
    (re.compile(rf"(?<![a-z0-9.,]){_AZ}(\d{{1,3}}) ?{_KM}(?: (?:ve )?(?:ustu|uzeri))? (?:yol )?(?:menzil\w*|gid\w+|yol\w*|surus\w*)(?![a-z0-9])"), "{} km menzil"),
    (re.compile(rf"(?<![a-z0-9])menzil[a-z]* {_AZ}(\d{{1,3}})(?: ?{_KM})?(?: (?:ve )?(?:ustu|uzeri))?(?: olan)?(?![a-z0-9])"), "{} km menzil"),
    (re.compile(rf"(?<![a-z0-9.,]){_AZ}(\d{{2,3}}) ?(?:kg|kilo)(?:luk|ya kadar|'?a kadar)?(?: agirlik)?(?: (?:tasi\w*|kapasite\w*|yuk\w*|kaldir\w*|cek\w*))+(?![a-z0-9])"), "{} kg taşıma"),
    (re.compile(r"(?<![a-z0-9.,])((?:4|8|2\.7|5\.[1-4])) ?k(?![a-z0-9])"), "{}k"),
    (re.compile(r"(?<![a-z0-9.,])(\d+(?:[.,]\d+)?) ?volt(?:luk)?(?![a-z0-9])"), "{} volt"),
    (re.compile(r"(?<![a-z0-9.,])(\d+) ?(?:mp|megapiksel)(?:li)?(?![a-z0-9])"), "{} MP"),
    (re.compile(r"(?<![a-z0-9.,])(\d{2,3}) ?(?:km ?/ ?(?:h|s|sa|saat)|kmh|km ?sa(?:at)?|km(?:'?(?:lik))? hiz\w*)(?: hiz\w*)?(?: yapan)?(?![a-z0-9])"), "{} km/sa"),
    (re.compile(rf"(?<![a-z0-9.,])(\d+) ?{_KM}(?![a-z0-9])"), "{} km"),
    (re.compile(r"(?<![a-z0-9.,])(\d{1,2}(?:[.,]\d)?) ?(?:inch|inc|\"|'')(?:lik|li)?(?: (?:teker|tekerlek|jant|lastik)\w*)?(?![a-z0-9])"), "{} inç"),
    (re.compile(r"(?<![a-z0-9.,])(\d+(?:[.,]\d+)?) ?v(?![a-z0-9])"), "{} volt"),
    (re.compile(r"(?<![a-z0-9.,])(\d{1,3}(?:[.,]\d)?) ?(?:kg|kilo)(?:lik|luk)?(?: agirli\w*)?(?![a-z0-9])"), "{} kg"),
    (re.compile(r"(?<![a-z0-9.,])(\d+(?:[.,]\d+)?) ?(?:litre|lt)(?:lik|li)?(?![a-z0-9])"), "{} litre"),
    (re.compile(r"(?<![a-z0-9.,])(\d{4,5}) ?btu(?:lik|luk|lu)?(?![a-z0-9])"), "{} BTU"),
    (re.compile(r"(?<![a-z0-9.,])(\d+) ?(?:dk|dakika)(?:lik)?(?: \w*(?:ucus|ucan|sure)\w*)*(?![a-z0-9])"), "{} dakika"),
]
_NITEL_EK = re.compile(r"[a-z]{3,}(?:l[iu]k?|s[iu]z)|[a-z]{2,}(?:[aeiu]bilen|y[ae]n|iden|eken|ucan|utan|isan|olan)|[a-z]{4,}(?:[dt][ae]n)")
_SIFAT = {"hafif", "uzun", "genis", "yuksek", "dusuk", "profesyonel", "amator", "yeni", "saglam", "modern", "sik", "kompakt", "tasinabilir", "portatif",
          "sessiz", "buyuk", "guclu", "hizli", "dayanikli", "sade", "renkli", "farkli", "cift", "orijinal", "yerli"}


def _sorgu_parca_mi(sorgu: str) -> bool:
    """Parça ya da aksesuar araması: "elektrikli scooter batarya", "42v şarj aleti"; ölçü o parçanın adıdır."""
    from .teklif import _katla, aksesuar_mi, aksesuar_sorgusu
    from .tur import parca_mi
    return bool(parca_mi(sorgu, []) or aksesuar_mi(_katla(sorgu)) or aksesuar_sorgusu(sorgu) or re.search(r"(?<![a-z])(?:batarya|pil|aku|kumanda|sarj)(?![a-z])", _k(sorgu)))


def _yapi(sorgu: str) -> tuple:
    """Aramadaki ayrı denetlenen yapılandırma ("55 inç televizyon", "26 jant") ve alt tür; ölçü bunlardan biriyse özellik sayılmaz."""
    from . import kategori as kat_mod, tur
    kat = kat_mod.kategori_bul(sorgu)
    return kat, kat_mod.sorgu_yapilandirmasi(sorgu, kat), tur.sorgu_alt_turu(sorgu, kat) if tur.tur_sorgusu_mu(sorgu) else None


@lru_cache(maxsize=2_000)
def olculer(sorgu: str) -> Tuple[Tuple[str, ...], str]:
    """("elektrikli scooter 25 km hız") → (("25 km/sa",), "elektrikli scooter"); ("sony a7c 24 mp") → (("24 MP",), "sony a7c").
    Sayı + ölçü sözü modelin parçası değildir: yazan ilan öne geçer, yazan yoksa söylenir (K-98)."""
    from .teklif import _belirli_urun
    from .tur import tur_sorgusu_mu
    from .yazilis import model_kodu_var
    if not sorgu or len(_k(sorgu)) != len(sorgu) or _sorgu_parca_mi(sorgu):
        return (), sorgu
    yapi = _yapi(sorgu)
    if yapi[0] == "telefon":
        return (), sorgu
    adlar, kalan = [], sorgu
    for desen, ad in _OLCULER:
        m = desen.search(_k(kalan))
        if not m:
            continue
        yeni = re.sub(r"\s+", " ", f"{kalan[:m.start()]} {kalan[m.end():]}").strip(" -,/")
        tur_mu = tur_sorgusu_mu(yeni)
        if not tur_mu and (not _belirli_urun(yeni) or (ad == "{}k" and not model_kodu_var(_k(yeni))) or  # "dji mini 4k" modelin adıdır
                           (ad == "{} inç" and yapi[0] != "bisiklet")):  # "macbook air 13 inç", "ipad 11 inç"
            continue
        y = _yapi(yeni)
        ayri = y[:2] != yapi[:2] or (tur_sorgusu_mu(sorgu) and y[2] != yapi[2])
        if ayri and not (ad == "{} inç" and yapi[0] == "bisiklet" and y[2] == yapi[2]):
            continue
        adlar.append(ad.format(m.group(1).replace(",", ".")))
        if not ayri:  # scooterda "10 inç": başka ölçü yazan ilan yine elenir, yazmayan söylenir
            kalan = yeni
    return tuple(adlar), kalan


# Ürünle birlikte verilen, sayılabilen parçalar
_ADETLIK = {"batarya": r"batarya|pil|aku", "kumanda": r"kumanda", "şarj aleti": r"sarj (?:aleti|cihazi)", "hafıza kartı": r"hafiza karti?", "kol": r"kol",
            "kordon": r"kordon|kayis", "filtre": r"filtre", "lens": r"lens|objektif"}
_SAYI_SOZU = {"iki": 2, "cift": 2, "uc": 3, "dort": 4, "bes": 5}
_ADET_DESEN = re.compile(rf"(?<![a-z0-9.,])(?:([2-9])|({'|'.join(_SAYI_SOZU)})|((?:(?:1|bir) (?:adet )?)?(?:yedek|ekstra|ilave|ek)))(?: ?(?:adet|tane|x))?(?: (?:yedek|orijinal|orjinal|ekstra))? ?"
                         rf"({'|'.join(_ADETLIK.values())})(l[iu])?(?![a-z0-9])")
_CESIT = re.compile(r"(?<![a-z0-9])([a-z]{3,}l[iu]) (kumanda|motor|koltuk|sele)(?:l[iu])?(?![a-z0-9])")


def adet_ayir(sorgu: str, basliklar: Tuple[str, ...] = ()) -> Tuple[Tuple[str, ...], str]:
    """("sony a7c 2 bataryalı") → (("2 batarya",), "sony a7c"); ("dji mini 4 pro ekranlı kumanda") → (("ekranlı kumanda",), "dji mini 4 pro").
    Adet sayısı model nesli değildir (K-98). Model kodu yazılmış aramada sayı adettir. "dji neo 2 batarya", "dji osmo action 4 batarya" gibi
    aramada sayı modelin adı olabilir: taranan başlıklarda o numaralı model varsa parça araması olarak kalır, yoksa adettir."""
    from .teklif import _belirli_urun
    from .tur import tur_sorgusu_mu
    from .yazilis import model_kodu_var
    d = _k(sorgu or "")
    if len(d) != len(sorgu or ""):
        return (), sorgu

    def kalan_(m, yerine=""):
        s = re.sub(r"\s+", " ", f"{sorgu[:m.start()]} {yerine} {sorgu[m.end():]}").strip(" -,/+")
        temiz = re.sub(r"\s+", " ", f"{sorgu[:m.start()]} {sorgu[m.end():]}").strip(" -,/+")
        return s if (tur_sorgusu_mu(temiz) or _belirli_urun(temiz)) and not _sorgu_parca_mi(temiz) else None
    for m in _ADET_DESEN.finditer(d):
        rakam, soz, yedek, parca, li = m.groups()
        ad = next(a for a, p in _ADETLIK.items() if re.fullmatch(p, parca))
        kalan = kalan_(m, "lensli" if ad == "lens" else "")
        if not kalan or (yedek and not li and " " not in yedek):  # "dji neo yedek batarya" parçanın kendisidir
            continue
        once = d[:m.start()].split()
        # Her makinede batarya vardır, "bataryalı" ancak sayıyla anlam taşır; "dji neo 2 kumandalı", "sony a7c 2 lensli" ise modelin özelliğidir
        sayilir = ad in ("batarya", "kol")
        if rakam and once and not tur_sorgusu_mu(kalan) and not (sayilir and model_kodu_var(d[:m.start()].strip())):
            seri = re.escape(once[-1])
            numarali = sum(bool(re.search(rf"(?<![a-z0-9]){seri}[ -]?{rakam}(?![0-9])(?!\s*(?:adet|tane|{parca}))", b)) for b in basliklar)
            yalin = sum(bool(re.search(rf"(?<![a-z0-9]){seri}(?![a-z0-9])(?!\W*\d)", b)) for b in basliklar)
            if not basliklar or (numarali and not (sayilir and li and yalin >= 3)):
                continue
        n = int(rakam) if rakam else _SAYI_SOZU.get(soz)
        return () if ad == "lens" else (f"{n} {ad}" if n else f"yedek {ad}",), kalan
    m = _CESIT.search(d)
    if m and m.group(1) != "uyumlu" and not any(x.fullmatch(m.group(1)) for x in _AYIR.values()):
        kalan = kalan_(m)
        if kalan and not re.search(r"(?<![a-z])(?:rc|controller)(?![a-z])", _k(kalan)):  # "dji rc 2 ekranlı kumanda": aranan kumandanın kendisi
            return (f"{sorgu[m.start(1):m.end(1)]} {m.group(2)}",), kalan
    return (), sorgu


def somut_mu(ad: str) -> bool:
    """Doğrulanabilir bilgi: gövde ilanlarında yazmıyorsa paket ilanındaki kanıt da sayılır ("3 bataryalı" combo)."""
    return ad in SOMUT or bool(re.fullmatch(rf"(?:\d|yedek) (?:{'|'.join(_ADETLIK)})|\w+ kumanda", ad))


@lru_cache(maxsize=2_000)
def tur_sozleri(sorgu: str) -> Tuple[Tuple[str, ...], str]:
    """("kameralı drone") → (("kameralı",), "drone"); ("elektrikli scooter 40 km menzil") → (("40 km menzil",), "elektrikli scooter").
    Tür aramasında tanınmayan söz başlıkta aranınca bütün ilanlar eleniyordu. Yapısından nitelik olduğu belli söz (ek almış sıfat, ölçü,
    "… için") ayrılır: yazan ilan öne geçer, yoksa söylenir. Marka ya da seri adı olabilecek söz ayrılmaz (K-97)."""
    from .renk import renk_ayir
    from .tur import DOLGU, NITELEYICI, TUR_KOKLERI, kok, marka, marka_sorgusu_mu, tur_sorgusu_mu
    if not sorgu or len(_k(sorgu)) != len(sorgu) or tur_sorgusu_mu(sorgu) or marka_sorgusu_mu(sorgu):
        return (), sorgu
    adlar: List[str] = []
    kalan = sorgu
    for desen, ad in _OLCULER:
        m = desen.search(_k(kalan))
        if m:
            adlar.append(ad.format(m.group(1).replace(",", ".")))
            kalan = re.sub(r"\s+", " ", f"{kalan[:m.start()]} {kalan[m.end():]}").strip(" -,/")
    renksiz = set(_k(renk_ayir(kalan)[1]).split())
    ws, tut, soz = kalan.split(), [], []  # soz: art arda gelen niteleyen sözler ("uzun pilli")
    for n, w in enumerate(ws):
        d = _k(w).strip(".,!-")
        sonra = [_k(x) for x in ws[n + 1:n + 3]]
        icin = sonra[:1] == ["icin"]
        ikili = sonra[1:] == ["icin"] and re.fullmatch(r"[a-z]{3,}[iu]", sonra[0])  # "video çekimi için kamera"
        if d == "icin" and soz and soz[-1][0] == n - 1:
            continue
        if (d in DOLGU or d in ("inc", "inch", "numara", "beden", "jant", "litre", "lt", "kg", "gb", "tb") or d in NITELEYICI or d in TUR_KOKLERI or kok(d) in TUR_KOKLERI or kok(d) in NITELEYICI or marka(d) or re.search(r"\d", d) or _k(w) not in renksiz):
            tut.append(w)
            continue
        if not (d in _SIFAT or _NITEL_EK.fullmatch(d) or icin or ikili):
            return (), sorgu  # marka, seri ya da başka bir ürün adı olabilir
        if soz and soz[-1][0] == n - 1 and (icin or _k(soz[-1][1].split()[-1]) in _SIFAT):
            soz[-1] = (n, f"{soz[-1][1]} {w}")
        else:
            soz.append((n, w))
    kalan = " ".join(tut)
    if not (adlar or soz) or not tur_sorgusu_mu(kalan):
        return (), sorgu
    return tuple([w for _, w in soz] + adlar), kalan


_BIRIM = {"volt": r"v(?:olt)?", "MP": r"(?:mp|megapiksel)", "km": r"(?:km|kilometre)", "dakika": r"(?:dk|dakika)", "inç": r"(?:inch|inc|\"|''|”)", "kg": r"(?:kg|kilo)", "litre": r"(?:litre|lt|l)", "BTU": r"btu"}


def _olcu_yaziyor(ad: str, metin: str) -> Optional[bool]:
    """Ölçülü özelliğin kanıtı; ad ölçülü değilse None."""
    from .tur import menzil
    m = re.fullmatch(r"(\d+) km menzil", ad)
    if m:
        return (menzil(metin) or 0) >= int(m.group(1))
    m = re.fullmatch(r"(\d+) kg taşıma", ad)
    if m:
        return any(int(x.group(1) or x.group(2)) >= int(m.group(1)) for x in re.finditer(
            r"(?<!\d)(\d{2,3}) ?(?:kg|kilo)\w{0,3}\W{1,3}(?:\w+\W+)?(?:tasi|kapasite|yuk|kadar)|(?:tasi\w*|kapasite\w*|yuk\w*)\W{1,3}(?:\w+\W+)?(\d{2,3}) ?(?:kg|kilo)", metin))
    m = re.fullmatch(r"([\d.]+)k", ad)
    if m:
        return bool(re.search(rf"(?<![a-z0-9.,]){re.escape(m.group(1))} ?k(?![a-z0-9])" + (r"|(?<![a-z])u(?:ltra )?hd(?![a-z])" if ad == "4k" else ""), metin))
    m = re.fullmatch(r"(\d+) km/sa", ad)
    if m:
        return any(int(x.group(1) or x.group(2)) >= int(m.group(1)) for x in re.finditer(
            r"(?<![\d.,])(\d{2,3}) ?(?:km ?/ ?(?:h|s)|kmh|km ?sa|km\w{0,4} hiz)|hiz\w*\W{1,3}(\d{2,3}) ?km", metin))
    m = re.fullmatch(r"(\d|yedek) (batarya|kumanda|şarj aleti|hafıza kartı|kol|kordon|filtre)", ad)
    if m:
        p, en_az = _ADETLIK[m.group(2)], 2 if m.group(1) == "yedek" else int(m.group(1))
        if en_az == 2 and re.search(rf"(?<![a-z])(?:yedek|ekstra|ilave) (?:\w+ )?(?:{p})|\+ ?1 (?:\w+ )?(?:{p})", metin):
            return True
        return any(int(x.group(1) or x.group(3) or _SAYI_SOZU[x.group(2)]) >= en_az for x in re.finditer(
            rf"(?<![a-z0-9.,])(?:([1-9])|({'|'.join(_SAYI_SOZU)}))(?: ?(?:adet|tane|x|li|lu))?(?: (?:yedek|orijinal|orjinal|ekstra))?(?: [a-z-]*\d+[a-z]*)? ?(?:{p})(?!\w* ?%)|"
            rf"(?<![a-z])(?:{p})[a-z]{{0,5}}\W{{1,3}}([1-9]) ?(?:adet|tane|x)", metin))
    m = re.fullmatch(r"([a-z]{3,}l[iu]) (kumanda|motor|koltuk|sele)", _k(ad))
    if m:
        return bool(re.search(rf"(?<![a-z0-9]){m.group(1)}\W{{1,3}}{m.group(2)}", metin))
    m = re.fullmatch(r"([\d.]+) (volt|MP|km|dakika|inç|kg|litre|BTU)", ad)
    return bool(re.search(rf"(?<![\d.,]){re.escape(m.group(1)).replace(chr(92) + '.', '[.,]')} ?{_BIRIM[m.group(2)]}(?![a-z])", metin)) if m else None


def _yaziyor(ad: str, metin: str) -> bool:
    """Bilinen özellikte kanıt deseni; serbest sözde ("değişensiz", "pil 100") sözcüklerin yan yana geçmesi."""
    if ad in _KANIT:
        return bool(_KANIT[ad].search(metin))
    olcu = _olcu_yaziyor(ad, metin)
    if olcu is not None:
        return olcu
    pil = re.fullmatch(r"(?:pil|batarya) (\d{2,3})", _k(ad))
    if pil:  # "pil 100", "%100 pil", "pil sağlığı: %100" aynı bilgidir (K-93)
        n = pil.group(1)
        return bool(re.search(rf"(?<![a-z])(?:pil|batarya)(?: sagligi| durumu)?\W{{0,4}}{n}(?!\d)|(?<!\d){n}\W{{0,3}}(?:pil|batarya)(?![a-z])", metin))
    li = re.fullmatch(r"([a-z]{3,})l[iu]", _k(ad))
    if li:  # "kafesli" sözünü "kafes dahil", "+ kafes" yazan ilan da karşılar (K-95)
        g = li.group(1)
        return bool(re.search(rf"(?<![a-z0-9]){g}l[iu](?![a-z])|(?<![a-z0-9]){g}\w{{0,3}}\W{{1,3}}(?:var|dahil|hediye|ile|mevcut)(?![a-z])|(?:\+|\bile|\bve)\s*{g}(?![a-z])", metin))
    sozler = [re.escape(w) for w in re.findall(r"\w+", _k(ad))]
    return bool(sozler) and bool(re.search(r"(?<![a-z0-9])" + r"\W{1,3}".join(sozler) + r"(?![a-z0-9])" + _YOK, metin))


def ilan_ozellikleri(ilan: Dict, aranan: Tuple[str, ...]) -> List[str]:
    """Aranan özelliklerden ilanın tablosunda, başlığında ya da açıklamasında yazanlar."""
    from .teklif import shutter_sayilari
    baslik = _k(ilan.get("baslik") or "")
    serbest, tablo = alanlar.ayir(ilan.get("aciklama") or "")
    tablo = dict(tablo)
    metin = f"{baslik}\n{serbest}"
    out = []
    for ad in aranan:
        var = _yaziyor(ad, metin)
        alan, olumlu, olumsuz = ALANDAN.get(ad, ("", "", ""))
        deger = tablo.get(alan, "")
        if deger and re.search(olumsuz, deger):
            var = False
        elif deger and re.search(olumlu, deger):
            var = True
        ters = TERSI.get(ad)
        if var and ters and _yaziyor(ters, baslik) and not _yaziyor(ad, baslik):
            var = False
        if ad == "düşük shutter":
            sayilar = shutter_sayilari(_k(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}"))
            var = max(sayilar) <= DUSUK_CEKIM if sayilar else var
        if ad == "sıfır":
            # Açıklamada "sıfır kutulu almıştım" geçen kullanılmış ürün sıfır değildir: başlık ya da motorun okuduğu durum
            var = ilan.get("durum") == "sifir" or _yaziyor(ad, baslik)
        if var:
            out.append(ad)
    return out
