"""İlan sayfasının özellik tablosu (K-91).

Sahibinden'de açıklamanın altındaki tablo tek satıra iner: "… Alındığı Yer Yurt dışı Garanti Garantisi Yok Kimden Takas Evet".
Alan ADI kanıt değildir: "Garanti" sözü geçiyor diye ilan garantili sayılmaz. Tablo, satıcının serbest metninden ayrılır ve
her alan kendi değeriyle okunur.
"""

import re
from functools import lru_cache
from typing import Dict, Tuple

from .normalize import katla

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_BAS = re.compile(r"(?<![a-z0-9])ilan tarihi\s+\d")
_ADLAR = ("ilan tarihi", "ilan no", "alindigi yer", "garanti", "kimden", "takas", "durumu", "renk", "marka", "model",
          "depolama kapasitesi", "dahili hafiza", "ekran boyutu", "cekim sayisi", "cozunurluk", "on kamera", "kamera",
          "isletim sistemi", "ram bellegi", "hafiza")
_AD = re.compile(r"(?<![a-z0-9])(" + "|".join(sorted(_ADLAR, key=len, reverse=True)) + r")(?![a-z0-9])\s*:?")


@lru_cache(maxsize=20_000)
def ayir(aciklama: str) -> Tuple[str, Tuple[Tuple[str, str], ...]]:
    """Açıklama → (serbest metin, ((alan, değer), …)); ikisi de katlanmış. Tablo yoksa alanlar boştur."""
    k = katla(aciklama or "").translate(_ASCII)
    son = None
    for son in _BAS.finditer(k):
        pass
    if son is None:
        return k, ()
    tablo = k[son.start():]
    parcalar = list(_AD.finditer(tablo))
    alanlar: Dict[str, str] = {}
    for m, sonraki in zip(parcalar, parcalar[1:] + [None]):
        alanlar.setdefault(m.group(1), tablo[m.end():sonraki.start() if sonraki else len(tablo)].strip())
    return k[:son.start()], tuple(alanlar.items())


def alan(aciklama: str, ad: str) -> str:
    """Alanın değeri; alan yoksa ya da boşsa ""."""
    return dict(ayir(aciklama or "")[1]).get(ad, "")
