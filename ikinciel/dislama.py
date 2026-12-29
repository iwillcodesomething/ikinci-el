"""Aramada istenmeyen özellikler: "yurt dışı olmasın", "turuncu hariç", "xiaomi olmayan", "kafessiz" (K-96).

Dışlama sözünden önceki söz ürün adı ya da istenen özellik değildir. Aramadan çıkarılır ve ayrı tutulur; onu taşıdığı bilinen
ilan elenir. İlanda o bilgi yazmıyorsa ilan kalır, öneri olduğunda yazmadığı söylenir. Kural ürüne bağlı değildir: söz sırasıyla
bilinen özellik, renk, hafıza, şehir, objektif, paket ya da marka olarak okunur, hiçbiri değilse ilan metninde aranır.
"""

import re
from functools import lru_cache
from typing import Dict, List, NamedTuple, Optional, Tuple

from . import alanlar


class Dis(NamedTuple):
    tur: str   # ozellik | renk | hafiza | sehir | lens | paket | marka | parca | soz
    ad: str    # kullanıcıya gösterilen ad
    deger: str = ""


_SON = r"(?![a-z0-9'])"
_BAS = r"(?<![a-z0-9'])"
# "50 bin üstü olmasın" = "50 bin altı": sınırın olumsuzu öbür sınırdır
_SINIR_TERS = ((re.compile(rf"{_BAS}(?:ustu\w*|uzeri\w*|yukari\w*|(?:den |dan )?(?:daha )?(?:fazla|pahali|cok)(?:si)?) (?:olmasin|olmayan\w*|istemiyorum|cikmasin){_SON}"), "altı"),
               (re.compile(rf"{_BAS}(?:alti\w*|asagi\w*|(?:daha )?(?:az|dusuk)) (?:olmasin|olmayan\w*|istemiyorum|dusmesin){_SON}"), "üstü"))
_SAYIDAN_SONRA = re.compile(r"\d(?:[\d.,]|\s*(?:bin|k|tl|lira|gb|watt?|w|ay|yil|shutt?er|cekim|deklansor|pil)|\s|'?[td]en|'?[td]an|')*$")
# "kutu önemli değil": istenmeyen değil, fark etmeyen
_FARKETMEZ = re.compile(rf"{_BAS}(?:olmasa(?: da)? olur|(?:onemli|sart|gerekli|lazim) degil|onemsiz|fark ?et(?:mez|miyor)|gerek (?:yok|degil)|gerekmez|gerekmiyor){_SON}")
_OLUMSUZ = re.compile(
    rf"{_BAS}(?:(?:olan\w*|cikma|satin alma[ky]?|alma[ky]?) )?(?:olmasin(?:lar)?|olmayan(?:lar\w*|i)?|olmadan|olmaz|degil|haric(?:i|inde(?:ki(?:ler)?)?)?|"
    rf"disinda(?:ki(?:ler)?)?|istemiyorum|istemiyom|istemem|istenmiyor|bulunmasin|bulunmayan|cikmasin|icermesin|icermeyen|gelmesin|gosterme|"
    rf"baska){_SON}")
_DEN_BASKA = re.compile(rf"'?[dt][ae]n (?=baska{_SON})")
_SEHIR_DISI = re.compile(rf" (?:disi|disinda|disindan) (?:olmasin|istemiyorum|olmaz){_SON}")  # "ankara dışı olmasın": Ankara istenir
_PEKISTIR = re.compile(rf"{_BAS}(?:hic(?:bir)?|asla|kesinlikle|sakin) ")  # "hiç turuncu istemiyorum"
_ARTIK = re.compile(rf"{_BAS}(?:renk(?:li|te|ler\w*|ten)?|rengi|olsun|olani?){_SON}")  # "rengi turuncu olmasın", "turuncu dışındaki renkler"
_LENS_YOK = re.compile(rf"{_BAS}((?:kit )?(?:lens|objektif)\w*) yok{_SON}")
_CIFT = re.compile(rf"{_BAS}(kutu|garanti|fatura)(?:s?[iu])? olmayan(?:lar\w*|i)? (?=(?:olmasin|istemiyorum|istemem|haric|cikmasin){_SON})")
_NE_NE = re.compile(rf"{_BAS}ne (?:de )?(\w+(?: \w+)?) ne (?:de )?(\w+(?: \w+)?)(?: (?:olsun|istiyorum))?$")
_BAGLAC = re.compile(r"(?:\s*,|\s+(?:ve|veya|yada|ya da|ile|veyahut))\s*$")
_DOLGU = re.compile(r"\s+(?:renk\w*|rengi|marka\w*|model\w*|icin|telefon\w*|cihaz\w*|urun\w*|ilan\w*|olan\w*|olsun|hafiza\w*|depolama\w*)$")
_REZERV = re.compile(rf"{_BAS}(?:takas(?:i)?|pazarlik(?:i)?) (?:olmasin|olmaz|istemiyorum)$")  # "takassız" ve "pazarlıksız" özelliğidir (K-95)
_ONEMSIZ = {"pahali", "cok pahali", "kotu", "ucuz", "fiyati yuksek"}  # ölçülemeyen dilek; arama metninden çıkar

_LENS = r"(?:(?:kit|ek) )?(?:lens|objektif)(?:li|i|le)?|kitli"
_PAKET = r"(?:fly more |creator |adventure |full |ful )?(?:combo|set|kit|paket)(?:lu|li|i|u)?"
# "kafessiz", "çantasız": ürünün yanında verilen şey. Ürünün kendi türünü anlatanlar ("kablosuz", "torbasız", "disksiz") burada yok
PARCALAR = {"kafes": r"kafes|cage", "kilif": r"kilif", "grip": r"grip", "canta": r"canta", "kumanda": r"kumanda", "filtre": r"filtre",
            "tripod": r"tripod", "koltuk": r"koltuk", "sepet": r"sepet", "kordon": r"kordon|kayis"}
_PARCA_AD = {"kilif": "kılıf", "canta": "çanta"}
_PARCA = "|".join(PARCALAR) + "|cage|kayis"
_SIZ = re.compile(rf"{_BAS}(?:({_PARCA})|(lens|objektif|kit)|(combo|set|paket))s[iu]z( (?:olmasin|istemiyorum|haric))?{_SON}")
# "kutusu", "garantisi", "faturası" → özelliğin adı
_AD_OZELLIK = {"kutu": "kutulu", "fatura": "faturalı", "garanti": "garantili", "takas": "takaslı", "magaza": "mağazadan", "dukkan": "mağazadan",
               "ithal": "yurt dışı", "kayitsiz": "yurt dışı"}
_TERS_AD = {"kutusuz": "kutulu", "garantisiz": "garantili", "faturasiz": "faturalı"}


def _d(s: str) -> str:
    from .istek import _duz
    return _duz(s)


def _sehir_mi(d: str) -> bool:
    from .istek import _SEHIR
    m = _SEHIR_DISI.search(d)
    return bool(m) and d[:m.start()].split()[-1:] != [] and d[:m.start()].split()[-1] in _SEHIR


def _parca_adi(kok: str) -> Dis:
    k = {"cage": "kafes", "kayis": "kordon"}.get(kok, kok)
    return Dis("parca", _PARCA_AD.get(k, k), k)


def _bilinen(once: str, ham: str) -> Optional[Tuple[int, Optional[Dis]]]:
    """once: dışlama sözünden önceki katlanmış metin. Sonundaki bilinen sözün başladığı yer ve anlamı."""
    from . import ozellik, tur
    from .istek import _SEHIR
    from .objektif import URETICI
    m = re.search(rf"{_BAS}({'|'.join(_TERS_AD)})$", once)
    if m:  # "garantisiz olmasın": garantili istenir
        return m.start(), Dis("ters", _TERS_AD[m.group(1)])
    m = re.search(rf"{_BAS}(kutu|fatura|garanti|takas|magaza|dukkan|ithal|kayitsiz)(?:l[iu](?:k)?|s[iu]|dan|si|i)?$", once)
    if m:
        return m.start(), Dis("ozellik", _AD_OZELLIK[m.group(1)])
    en = None
    for ad, (sorgu_d, _) in ozellik.OZELLIKLER.items():
        if ad in ("takassız", "pazarlıksız"):
            continue
        m = re.search(rf"{_BAS}(?:{sorgu_d}|{'yurt ?disi?(?:ndan)?(?: (?:gelen|kayitli|alinma))?' if ad == 'yurt dışı' else 'zz'})$", once)
        if m and (en is None or m.start() < en[0]):
            en = (m.start(), Dis("ozellik", ad))
    if en:
        return en
    m = re.search(rf"{_BAS}(\d{{2,3}} ?[-/] ?\d{{2,3}}(?: ?mm)?|\d{{2,3}} ?mm)(?: (?:lens|objektif)\w*)?$", once)
    if m:  # "28-70 olmasın"
        return m.start(), Dis("soz", ham[m.start(1):m.end(1)])
    m = re.search(rf"{_BAS}({'|'.join(URETICI)})(?: [\d.,/-]+ ?(?:mm)?)? (?:lens|objektif)\w*$", once)
    if m:  # "tamron lens olmasın": objektif değil, o üretici istenmiyor
        return m.start(), Dis("soz", ham[m.start(1):m.end(1)])
    m = re.search(rf"{_BAS}(?:{_LENS})$", once)
    if m:
        return m.start(), Dis("lens", "lens")
    m = re.search(rf"{_BAS}(?:{_PAKET})$", once)
    if m:
        return m.start(), Dis("paket", ham[m.start():].strip().lower())
    m = re.search(rf"{_BAS}({_PARCA})(?:l[iu]|s?[iu])?$", once)
    if m:
        return m.start(), _parca_adi(m.group(1))
    m = re.search(rf"{_BAS}(?:(64|128|256|512) ?(?:gb|giga)?|([12]) ?(?:tb|tera))(?:'?l[iu]k)?$", once)
    if m:
        n = int(m.group(1) or 1024 * int(m.group(2)))
        if once[:m.start()].strip():
            return m.start(), Dis("hafiza", f"{n} GB" if n < 1024 else f"{n // 1024} TB", str(n))
    m = re.search(rf"{_BAS}({'|'.join(sorted(_SEHIR, key=len, reverse=True))})(?:'?[dt][ae]n?|'?[dt][ae]ki)?$", once)
    if m:
        return m.start(), Dis("sehir", _SEHIR[m.group(1)])
    son = re.search(r"\S+$", once)
    if son and tur.marka(tur.k(son.group())):
        return son.start(), Dis("marka", ham[son.start():].strip(), tur.marka(tur.k(son.group())))
    return None


def _renk(once: str, ham: str, sonra: str) -> Optional[Tuple[int, Dis]]:
    """Sondaki bir, iki ya da üç söz renk mi ("abis mavisi", "kozmik turuncu")? Aile adı telefonla diğer ürünlerde farklı olabilir."""
    from . import renk
    for n in (3, 2, 1):
        m = re.search(r"(?:(?<!\S)\S+ ?){%d}$" % n, once)
        if not m:
            continue
        urun = re.sub(r"\s+", " ", f"{ham[:m.start()]} {sonra}").strip()
        if not urun:
            continue
        aileler, kalan = renk.renk_ayir(f"{urun} {ham[m.start():].strip()}")
        onceki = renk.renk_ayir(urun)[0]
        if len(aileler - onceki) == 1 and (not onceki or n == 1) and _d(kalan) == _d(renk.renk_ayir(urun)[1]).strip(" -,/"):
            return m.start(), Dis("renk", next(iter(aileler - onceki)))
    return None


def _serbest(once: str, ham: str, sonra: str) -> Optional[Tuple[int, Dis]]:
    """Bilinmeyen söz: "çizik olmasın", "imei kapalı olmasın", "elektrikli scooter mi pro 2 olmasın"."""
    from . import tur
    from .teklif import SERI_DISI, SURUM_PENCERE_KELIME
    ws = [(m.start(), m.group()) for m in re.finditer(r"\S+", once)]
    if not ws:
        return None
    for n in range(min(4, len(ws)), 0, -1):  # kalan bir tür aramasıysa öncesindeki her şey istenmeyendir
        bas = ws[-n][0]
        if tur.tur_sorgusu_mu(f"{ham[:bas]} {sonra}".strip()):
            return bas, Dis("soz", ham[bas:].strip())
    if len(ws) > 1 and re.fullmatch(r"[ivx]+|\d{1,3}", ws[-1][1]):  # "dji neo, neo 2 değil", "sony a7 ii değil a7 iii": önündeki sözle modeldir
        return (ws[-2][0] if sonra else ws[-1][0]), Dis("soz", ham[ws[-2][0]:].strip())
    ilk = None
    for n, (bas, w) in enumerate(reversed(ws), 1):
        kalan = f"{once[:bas]} {_d(sonra)}".strip()
        onceki = ws[-n - 1][1] if n < len(ws) else ""
        if n > 3 or (n > 1 and w in SERI_DISI) or w in ("body", "govde") or re.search(r"\d", w) or tur.marka(tur.k(w)) or (w in tur.TUR_KOKLERI and w not in ("ekran", "kasa", "kamera")) or not re.search(r"[a-z]", kalan) or \
                (tur.marka(tur.k(onceki)) and not re.search(r"\d", kalan)):  # marka adından sonraki ilk söz seri adıdır ("dji neo")
            break
        if w in SURUM_PENCERE_KELIME:
            if ilk is None:
                ilk = bas  # "iphone 17 pro, max olmasın"
            break
        ilk = bas
    if ilk is None:
        if len(ws) < 2 or not re.fullmatch(r"(?=.*\d)[a-z0-9]+", ws[-1][1]) or not re.search(r"\d", once[:ws[-1][0]] + sonra):
            return None
        ilk = ws[-1][0]  # "sony a7c, a7c2 olmasın"
    return ilk, Dis("soz", ham[ilk:].strip())


@lru_cache(maxsize=2_000)
def ayir(sorgu: str) -> Tuple[str, Tuple[Dis, ...]]:
    """("iphone 17 pro max yurt dışı olmasın") → ("iphone 17 pro max", (Dis("ozellik", "yurt dışı"),))."""
    ham = re.sub(r"\s+", " ", sorgu or "").strip()
    d = _d(ham)
    for desen, yerine in _SINIR_TERS:
        for m in list(desen.finditer(d))[::-1]:
            if _SAYIDAN_SONRA.search(d[:m.start()]):
                ham = f"{ham[:m.start()]}{yerine}{ham[m.end():]}"
                d = _d(ham)
    m = _NE_NE.search(d)
    if m and m.start():
        ham = f"{ham[:m.start()]}{ham[m.start(1):m.end(1)]} ve {ham[m.start(2):m.end(2)]} olmasın"
    ham = _yaz(_CIFT, ham, lambda m: f"{m.group(1)}s{'u' if m.group(1) == 'kutu' else 'i'}z ")  # "garantisi olmayan istemiyorum"
    ham = _yaz(_DEN_BASKA, ham, lambda m: " ")
    ham = _yaz(_SEHIR_DISI, ham, lambda m: "") if _sehir_mi(_d(ham)) else ham
    ham = _yaz(_LENS_YOK, ham, lambda m: f"{m.group(1)} olmasin")
    if _OLUMSUZ.search(_d(ham)):
        ham = _yaz(_PEKISTIR, ham, lambda m: "")
    dis: List[Dis] = []
    ekle: List[str] = []
    for m in list(_SIZ.finditer(_d(ham)))[::-1]:
        if not m.group(4):  # "kafessiz olmasın": kafes istenir, dışlanacak bir şey yok
            dis.insert(0, _parca_adi(m.group(1)) if m.group(1) else Dis("lens", "lens") if m.group(2) else Dis("paket", m.group(3)))
        ham = f"{ham[:m.start()]} {ham[m.end():]}"
    ham = re.sub(r"\s+", " ", ham).strip()
    for _ in range(6):
        d = _d(ham)
        f = _FARKETMEZ.search(d)
        m = None if f else next((x for x in _OLUMSUZ.finditer(d) if not _REZERV.search(d[:x.end()])), None)
        if not f and not m:
            break
        x = f or m
        sonra = ham[x.end():].strip()
        kalan, bulunan = ham[:x.start()].strip(" ,"), []
        while True:
            dk = _DOLGU.sub("", _d(kalan)) if not bulunan or _DOLGU.search(_d(kalan)) else _d(kalan)
            aday = kalan[:len(dk)]
            b = _bilinen(dk, aday)
            if b is None or b[1].tur == "marka":
                b = _renk(dk, aday, sonra) or b
            if b is None and not bulunan:
                b = _serbest(dk, aday, sonra)
            if b is None or (bulunan and b[1].tur == "soz"):
                break
            bas, sey = b
            parcalar = re.split(r"\s*,\s*|\s+(?:ve|veya|yada|ya da|ile|veyahut)\s+", sey.ad) if sey.tur == "soz" else [sey.ad]
            if len(parcalar) > 1:  # "xiaomi ve onvo", "hasarlı veya çizik": her söz ayrı denetlenir
                bulunan += [(_bilinen(_d(x), x) or (0, Dis("soz", x)))[1] for x in reversed(parcalar) if x]
                kalan = kalan[:bas].strip(" ")
                break
            if not re.search(r"[a-z0-9]", _d(f"{kalan[:bas]} {sonra}")):
                break
            bulunan.append(sey)
            kalan = kalan[:bas].strip(" ")
            if _BAGLAC.search(_d(kalan)):
                kalan = kalan[:_BAGLAC.search(_d(kalan)).start()]
            else:  # "turuncu gümüş olmasın": bağlaçsız iki renk
                n = _bilinen(_d(kalan), kalan) or _renk(_d(kalan), kalan, sonra)
                if not n or n[1].tur != sey.tur or sey.tur not in ("renk", "marka", "hafiza"):
                    break
        if not bulunan:
            if re.search(r"[a-z0-9]", _d(sonra)) and not kalan:  # başta tek başına kalan söz
                ham = sonra
                continue
            break
        if not f:
            for s in reversed(bulunan):
                if s.tur == "ters":
                    ekle.append(s.ad)
                elif _d(s.ad) not in _ONEMSIZ and s not in dis:
                    dis.append(s)
        ham = re.sub(r"\s+", " ", f"{kalan} {sonra}").strip(" ,")
    if not dis and not ekle and _d(ham) == _d(re.sub(r"\s+", " ", sorgu or "").strip()):
        return sorgu or "", ()
    d = _ARTIK.search(_d(ham))
    while d and dis:
        ham = re.sub(r"\s+", " ", f"{ham[:d.start()]} {ham[d.end():]}").strip()
        d = _ARTIK.search(_d(ham))
    return " ".join([ham] + ekle), tuple(dis)


# Fiyatı ve ürünün ne olduğunu belirleyenler: taşımadığı bilinen ilan, daha pahalı olsa da bilinmeyenin önüne geçer
KIMLIK = {"renk", "hafiza", "marka", "sehir"}


def kimlik_adlari(dis: Tuple[Dis, ...]) -> set:
    return {x.ad for x in dis if x.tur in KIMLIK or x.ad == "yurt dışı"}


def _yaz(desen, ham: str, yeni) -> str:
    m = desen.search(_d(ham))
    return f"{ham[:m.start()]}{yeni(m)}{ham[m.end():]}" if m else ham


# ---------------- ilanda ----------------
_YOK_SONRA = re.compile(r"\W{0,3}(?:\w+\W{1,3}){0,2}?(?:yok|degil|bulunm[au]\w*|olmayan|olmadan|mevcut degil|gormemis)")
_SIZ_SONRA = re.compile(r"s[iu]z")


def _kok(w: str) -> str:
    k = re.sub(r"(?:l[iu]k?|s[iu]|l[ae]r[iu]?|(?<=[a-z]{4})[iu])$", "", w) if len(w) > 4 else w
    return k if len(k) >= 3 else w


def _gecer(sozler: List[str], metin: str) -> Optional[bool]:
    """Sözler yan yana geçiyorsa True, yalnızca olumsuz geçiyorsa ("çiziksiz", "hasar kaydı yok") False, hiç geçmiyorsa None."""
    desen = r"(?<![a-z0-9])" + r"\W{1,3}(?:\w+\W{1,3})?".join(re.sub(r"[gk]$", "[gk]", re.escape(_kok(w))) + (r"(?![a-z0-9])" if re.search(r"\d", w) or len(_kok(w)) < 4 else r"(?=[a-z]{0,8}(?![a-z]))")
                                              for w in sozler)
    sonuc = None
    for m in re.finditer(desen, metin):
        sonra = metin[m.end():]
        if _SIZ_SONRA.match(sonra) or _YOK_SONRA.match(re.sub(r"^[a-z]*", "", sonra)[:45]):
            sonuc = False if sonuc is None else sonuc
        else:
            return True
    return sonuc


def tasiyor(ilan: Dict, sey: Dis, sorgu: str) -> Optional[bool]:
    """İlan istenmeyen özelliği taşıyor mu? True: yazıyor, False: tersini yazıyor ya da taşımadığı belli, None: ilanda bilgi yok."""
    from . import ozellik, renk, tur
    from .teklif import COMBO, _katla
    baslik = ozellik._k(ilan.get("baslik") or "")
    serbest, tablo = alanlar.ayir(ilan.get("aciklama") or "")
    tablo = dict(tablo)
    if sey.tur == "ozellik":
        if sey.ad == "yurt dışı":
            if ilan.get("grup") == "kayitsiz" or re.search(r"yurt ?disi", tablo.get("alindigi yer", "")):
                return True
            if ozellik.ilan_ozellikleri(ilan, ("yurt içi",)) or (ilan.get("yapilandirma") or {}).get("kayit") == "kayitli":
                return False
            telefon = "kayit" in (ilan.get("yapilandirma") or {})
            if telefon and re.search(r"(?<![a-z0-9])(?:tr|turkiye)(?![a-z0-9])", baslik) and not ozellik.ilan_ozellikleri(ilan, ("yurt dışı",)):
                return False  # "17 pro max 512 TR", "… TÜRKİYE"
            var = ozellik.ilan_ozellikleri(ilan, ("yurt dışı",)) if telefon else re.search(r"yurt ?disi(?!\w* (?:degil|yok))", f"{baslik}\n{serbest}")
            return True if var else None
        if ozellik.ilan_ozellikleri(ilan, (sey.ad,)):
            return True
        alan, _, olumsuz = ozellik.ALANDAN.get(sey.ad, ("", "", ""))
        if alan and re.search(olumsuz, tablo.get(alan, "")):
            return False
        if sey.ad == "mağazadan" and "kimden" in tablo:
            return False
        ters = {"takaslı": "takassız", "pazarlıklı": "pazarlıksız"}.get(sey.ad)
        if ters and ozellik.ilan_ozellikleri(ilan, (ters,)):
            return False
        kok = {"kutulu": "kutu", "faturalı": "fatura", "garantili": "garanti"}.get(sey.ad)
        return False if kok and _gecer([kok], f"{baslik}\n{serbest}") is False else None
    if sey.tur == "renk":
        r = renk.ilan_renkleri(ilan, sorgu)
        return sey.ad in r if r else None
    if sey.tur == "hafiza":
        h = ilan.get("hafiza_gb")
        return h == int(sey.deger) if h else None
    if sey.tur == "sehir":
        konum = _katla(ilan.get("konum") or "")
        return _katla(sey.ad) in konum if konum else None
    if sey.tur == "lens":
        return ilan.get("grup") in ("kit", "ek_lens")
    if sey.tur == "paket":
        return ilan.get("grup") in ("kit", "ek_lens") or bool(COMBO.search(baslik)) or _gecer(re.findall(r"\w+", _d(sey.ad))[-1:], baslik) is True
    if sey.tur == "marka":
        im = tur.marka(tur.k(ilan.get("baslik") or "")) or tur.marka(tablo.get("marka", ""))
        return im == sey.deger if im else None
    if sey.tur == "parca":
        return bool(re.search(rf"(?<![a-z0-9])(?:{PARCALAR[sey.deger]})(?!s[iu]z)", baslik)) or ozellik._yaziyor(f"{sey.deger}li", serbest)
    sozler = re.findall(r"[\w.]+", ozellik._k(sey.ad))
    if not sozler:
        return None
    ad, durum = " ".join(sozler), tablo.get("durumu") or ("sifir" if ilan.get("durum") == "sifir" else "")
    if ad in ("ikinci el", "yenilenmis") and durum:
        return durum == ad
    b = _gecer(sozler, baslik)
    if b is not None:
        return b
    if re.search(r"\d", sey.ad):
        return False  # istenmeyen model başlıkta aranır; açıklamada adı geçen başka model ilanın kendisi değildir
    return _gecer(sozler, serbest)
