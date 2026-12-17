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
