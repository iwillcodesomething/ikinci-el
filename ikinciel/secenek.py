"""Seçenekli arama: "sony a7c veya a7 iii", "iphone 17 pro max 256 ya da 512", "xiaomi veya segway scooter" (K-97).

"veya" aranan bir özellik değildir. Arama seçeneklerine ayrılır, her seçenek kendi başına değerlendirilir; böylece her model kendi
ilanlarıyla kıyaslanır. Öneri, seçeneklerin önerileri arasında en yüksek puanlı olandır. Kural ürüne bağlı değildir: ikinci seçenekte
yazılmayan marka ve seri adı, model numarasının yeri eşleştirilerek birinciden tamamlanır.
"""

import re
from functools import lru_cache
from typing import List, Optional, Tuple

BAGLAC = r"(?:veya|veyahut|yahut|ya da|yada)"
_BOL = re.compile(rf"\s*,?\s+{BAGLAC}\s+(?:da\s+)?")
_UC = re.compile(rf"^(?:{BAGLAC}\s+)+|(?:\s+{BAGLAC})+$")
_YA_YA = re.compile(r"(?<![a-z0-9])ya (?!da )(.+?) ya (?:da )?(?=\S)")
_HAFIZA = re.compile(r"(?:(?:64|128|256|512)(?: ?gb)?|[12] ?tb)$")
_HAFIZA_BAS = re.compile(r"(?:(?:64|128|256|512)(?: ?gb)?|[12] ?tb)(?![a-z0-9])")
_ROMA = re.compile(r"i{1,3}|iv|vi{0,2}")
EN_COK = 4


def _d(s: str) -> str:
    from .istek import _duz
    return _duz(s)


def _marka(w: str) -> Optional[str]:
    from .tur import k, marka
    return marka(k(w))


def _yalniz_marka(s: str) -> bool:
    from .tur import marka_sorgusu_mu
    return bool(marka_sorgusu_mu(s))


def _tur_mu(s: str) -> bool:
    from .tur import tur_sorgusu_mu
    return tur_sorgusu_mu(s)


def _markasiz(s: str) -> str:
    from .tur import TUR_KOKLERI
    return " ".join(w for w in s.split() if _d(w) in TUR_KOKLERI or not _marka(w))


def _renk_mi(once: str, sonra: str) -> bool:
    """İki yanı da renk mi: "gümüş ya da mavi 512"? Motor birden çok rengi zaten "biri yeter" diye okur."""
    from .renk import renk_ayir
    r1, k1 = renk_ayir(once)
    if not r1 or _d(once).endswith(_d(k1).split()[-1]):
        return False  # renk seçeneğin sonunda değil
    for n in (3, 2, 1):
        bas = " ".join(sonra.split()[:n])
        r2, k2 = renk_ayir(f"{once} {bas}")
        if len(r2) > len(r1) and _d(k2) == _d(k1):
            return True
    return False


def _ekler(s: str) -> Tuple[str, List[str]]:
    """Seçeneğin modelden sonraki ortak ekleri: hafıza, renk ve özellik. (kalan, ekler)"""
    from .ozellik import ozellik_ayir
    from .renk import renk_ayir
    ekler: List[str] = []
    adlar, kalan = ozellik_ayir(s)
    if adlar:
        ekler.append(" ".join(adlar))
    _, renksiz = renk_ayir(kalan)
    if renksiz != kalan:
        ekler.append(" ".join(w for w in kalan.split() if w not in renksiz.split()))
        kalan = renksiz
    m = re.search(rf"(?<![a-z0-9]){_HAFIZA.pattern}", _d(kalan))
    if m and re.search(r"\d", kalan[:m.start()]):
        ekler.insert(0, kalan[m.start():])
        kalan = kalan[:m.start()].strip()
    return kalan, ekler


def _yalniz_ozellik(s: str) -> bool:
    from .ozellik import _AYIR
    d = _d(s)
    return any(x.fullmatch(d) for x in _AYIR.values())


def _tamamla(ilk: str, s: str) -> str:
    """İkinci seçeneğin yazılmayan başını birinciden alır: ("sony a7c", "a7 iii") → "sony a7 iii", ("dji osmo pocket 3", "action 4") →
    "dji osmo action 4", ("iphone 17 pro max", "16 pro") → "iphone 16 pro"."""
    if any(_marka(w) for w in s.split()[:2]) or (_tur_mu(s) and len(s.split()) > 1):
        return s
    a, bas = _d(ilk).split(), _d(s).split()[0]
    yazilan = ilk.split()
    yer = None
    if _HAFIZA_BAS.match(_d(s)):
        yer = len(a)  # "256 turuncu ya da 512 mavi": model aynı
    elif re.fullmatch(r"\d{2,3}-\d{2,3}(?:mm)?|\d{2,3}mm", bas):  # "a7 iii 24-70 veya 28-75"
        yer = next((n for n, w in enumerate(a) if re.fullmatch(r"\d{2,3}(?:-\d{2,3})?(?:mm)?", w) and n > 1), len(a))
    elif bas in a:
        yer = a.index(bas)
    elif _ROMA.fullmatch(bas):
        yer = next((n for n, w in enumerate(a) if n and _ROMA.fullmatch(w)), len(a))
    elif bas.isdigit():
        yer = next((n for n, w in enumerate(a) if w.isdigit()), None)
    elif re.search(r"\d", bas):  # model kodu: "a7", "m3", "s23"
        yer = next((n for n, w in enumerate(a) if re.search(r"\d", w)), None)
    else:
        rakam = next((n for n, w in enumerate(a) if n > 1 and re.match(r"\d", w)), None)
        yer = rakam - 1 if rakam else len(a) - 1
        while yer > 1 and rakam and a[yer - 1] in ("pro", "mini", "max", "plus", "ultra"):
            yer -= 1
    if yer is None:
        yer = next((n for n, w in enumerate(a) if not _marka(w)), len(a)) if _marka(a[0]) else 0
    return " ".join(yazilan[:yer] + [s]).strip()


@lru_cache(maxsize=2_000)
def ayir(urun: str) -> Tuple[str, Tuple[str, ...]]:
    """Bütçesi ve şehri ayrılmış aramadan seçenekler. (bağlacı temizlenmiş arama, seçenekler); tek ürün aranıyorsa seçenekler boştur."""
    ham = re.sub(r"\s+", " ", urun or "").strip()
    d = _d(ham)
    if not re.search(rf"(?<![a-z0-9]){BAGLAC}(?![a-z0-9])", d) and not _YA_YA.search(d):
        return urun, ()
    m = _YA_YA.search(d)
    if m:  # "ya a7c ya a7 iii"
        ham = f"{ham[:m.start()]}{ham[m.start(1):m.end(1)]} veya {ham[m.end():]}"
    m = _UC.search(_d(ham))
    while m:
        ham = (ham[:m.start()] + ham[m.end():]).strip()
        m = _UC.search(_d(ham))
    parcalar, son = [], 0
    for m in _BOL.finditer(_d(ham)):
        parcalar.append(ham[son:m.start()])
        son = m.end()
    parcalar.append(ham[son:])
    if len(parcalar) > 1:  # "a7c, a7 iii veya a7 ii"
        parcalar = [x for p in parcalar[:-1] for x in re.split(r"\s*,\s+", p)] + parcalar[-1:]
    parcalar = [p.strip(" ,") for p in parcalar if p.strip(" ,")]
    # Renk ve özellik seçenekleri ayrı ürün değildir; bağlaç kalkar
    birlesik = parcalar[:1]
    for p in parcalar[1:]:
        if _renk_mi(birlesik[-1], p) or _yalniz_ozellik(p):
            birlesik[-1] = f"{birlesik[-1]} {p}"
        else:
            birlesik.append(p)
    if len(birlesik) < 2:
        return birlesik[0] if birlesik else urun, ()
    ilk, sonuncu = birlesik[0], birlesik[-1]
    secenekler: List[str] = []
    if all(_HAFIZA.search(_d(p)) for p in birlesik[:-1]) and all(_HAFIZA_BAS.match(_d(p)) for p in birlesik[1:]):
        # "iphone 17 pro max 256 ya da 512 gümüş": yalnızca hafıza değişir
        kok = ilk[:_HAFIZA.search(_d(ilk)).start()].strip()
        ek = sonuncu[_HAFIZA_BAS.match(_d(sonuncu)).end():].strip()
        degerler = [ilk[len(kok):].strip()] + [p[:_HAFIZA_BAS.match(_d(p)).end()] for p in birlesik[1:]]
        secenekler = [f"{kok} {v} {ek}".strip() for v in degerler]
    elif _yalniz_marka(ilk) and not _yalniz_marka(sonuncu):
        # "xiaomi veya segway scooter", "canon ya da nikon fotoğraf makinesi": ortak söz sonda
        ek = _markasiz(sonuncu)
        secenekler = [f"{p} {ek}" if _yalniz_marka(p) and _tur_mu(ek) else p for p in birlesik]
    elif all(_yalniz_marka(p) for p in birlesik[1:]) and _tur_mu(_markasiz(ilk)):
        # "elektrikli scooter xiaomi veya segway": ortak söz başta
        secenekler = [ilk] + [f"{p} {_markasiz(ilk)}" for p in birlesik[1:]]
    else:
        sade, ekler = _ekler(sonuncu) if not _tur_mu(sonuncu) else (sonuncu, [])
        ilk_sade = _ekler(ilk)[0] if not _tur_mu(ilk) else ilk
        secenekler = [ilk] + [_tamamla(ilk_sade, p) for p in birlesik[1:]]
        for n, s in enumerate(secenekler[:-1]):  # "a7c veya a7 iii kutulu": sondaki ek hepsi içindir
            if ekler and not _ekler(s)[1]:
                secenekler[n] = " ".join([s] + ekler)
    tek = list(dict.fromkeys(re.sub(r"\s+", " ", s).strip() for s in secenekler if s.strip()))[:EN_COK]
    return (tek[0], ()) if len(tek) < 2 else (" veya ".join(tek), tuple(tek))


def sorgular(sorgu: str) -> Tuple[str, ...]:
    """Yazılan aramadaki seçenekler, tam arama olarak ("sony a7c", "sony a7 iii"); seçenek yoksa boş."""
    from .istek import urun
    return ayir(urun(sorgu))[1]


def site_metni(sorgu: str) -> str:
    """Siteye giden arama: siteler "veya" bilmez, ilk seçenek aranır. Tür aramasındaki nitelikler ("100 kg taşıyan"), ölçü ve
    adet ("2 bataryalı") de gitmez; başlıkta pek geçmez."""
    from .kategori import kategori_bul
    from .istek import urun
    from .ozellik import adet_ayir, olculer, tur_sozleri
    s = sorgular(sorgu)
    metin = adet_ayir(s[0] if s else urun(sorgu))[1]
    olcu, sade = olculer(metin)
    # "9 kg çamaşır makinesi", "12000 btu klima", "18v matkap": ev aletinde ölçü ürünün adıdır, başlıkta yazar
    if olcu and (kategori_bul(metin) == "bisiklet" or not any(re.search(r" (?:kg|litre|BTU|volt|inç)$", o) for o in olcu)):
        metin = sade
    return tur_sozleri(metin)[1]
