"""Aramada yazan durum sözcükleri (K-90): "sony a7 iii düşük shutter", "dji osmo pocket 3 kutulu".

Durum sözcüğü model adının parçası değildir ve ilanı elemez. Aramadan ayrılır, her ilanda ayrıca denetlenir:
- Özelliği yazan uygun ilan varsa öneri onların en iyisidir.
- Hiçbirinde yazmıyorsa ürünün olağan önerisi verilir ve eşleşmeyen özellik söylenir.
- Kanıt ilanın özellik tablosu, başlığı ve açıklamasıdır; tablodaki alan adı ("Garanti") değil değeri ("Garantisi Yok") okunur (K-91).
"""

import re
from functools import lru_cache
from typing import Dict, List, Tuple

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


def _yaziyor(ad: str, metin: str) -> bool:
    """Bilinen özellikte kanıt deseni; serbest sözde ("değişensiz", "pil 100") sözcüklerin yan yana geçmesi."""
    if ad in _KANIT:
        return bool(_KANIT[ad].search(metin))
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
