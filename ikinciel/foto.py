"""Algısal fotoğraf özeti (dHash). Pillow isteğe bağlıdır (K-17)."""

from typing import Optional


class FotoHatasi(Exception):
    pass


def pillow_var() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def dhash(yol: str, boyut: int = 8) -> int:
    """Fark özeti: gri tonlu (boyut+1)×boyut küçültmede yan yana piksel karşılaştırması."""
    try:
        from PIL import Image
    except ImportError as e:
        raise FotoHatasi("Fotoğraf özeti için Pillow gerekli: python -m pip install pillow") from e
    try:
        with Image.open(yol) as img:
            g = img.convert("L").resize((boyut + 1, boyut), Image.LANCZOS)
            p = list(g.getdata())
    except OSError as e:
        raise FotoHatasi(f"Fotoğraf okunamadı: {yol}") from e
    bitler = 0
    for y in range(boyut):
        for x in range(boyut):
            sol, sag = p[y * (boyut + 1) + x], p[y * (boyut + 1) + x + 1]
            bitler = (bitler << 1) | (1 if sol > sag else 0)
    return bitler


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def ozet_metin(o: int) -> str:
    return f"{o:016x}"


def ozet_sayi(s: str) -> Optional[int]:
    try:
        return int(s, 16)
    except (TypeError, ValueError):
        return None


# ---------------- Fotoğraf kimliği (V16, K-76): ek ağ isteği olmadan kopya fotoğraf ----------------
import re as _re
from urllib.parse import urlparse as _urlparse

YER_TUTUCU = _re.compile(r"placeholder|no-?image|no-?photo|nophoto|noimage|blank|spacer|lazy|loading|logo|icon|badge|"
                         r"sprite|avatar|default", _re.I)
BOYUT_ONEKI = _re.compile(r"^(thmb|lthmb|thumb|thumbnail|x\d+|big|mid|small|large|medium|t|s|m|l|org|orj)_", _re.I)
BOYUT_SONEKI = _re.compile(r"(_|-)(\d{2,4}x\d{2,4}|thumb|small|large|medium|big)$", _re.I)


def foto_kimligi(adres: str):
    """Aynı fotoğrafın farklı boyutlu adreslerini (küçük resim, büyük resim) tek kimliğe indirir; yer tutucu,
    simge ve data: adreslerinde None döner. Site CDN'inin alt alan adı (i0, i1…) kimliğe girmez."""
    if not isinstance(adres, str) or not adres.startswith(("http://", "https://", "//")):
        return None
    p = _urlparse(adres if not adres.startswith("//") else "https:" + adres)
    yol = p.path.lower()
    if not _re.search(r"\.(jpe?g|png|webp|avif)$", yol) or YER_TUTUCU.search(yol):
        return None
    dizin, _, ad = yol.rpartition("/")
    kok, _, uzanti = ad.rpartition(".")
    kok = BOYUT_SONEKI.sub("", BOYUT_ONEKI.sub("", kok))
    if len(kok) < 6:  # "1.jpg", "foto.jpg": kimlik olamayacak kadar genel
        return None
    alan = ".".join(p.netloc.lower().split(".")[-2:])
    return f"{alan}{dizin}/{kok}"
