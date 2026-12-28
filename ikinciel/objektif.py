"""Gövde + objektif araması (K-90): "sony a7 iii samyang 35mm", "a6400 18-105", "a7 ii viltrox 85mm f1.8".

Arama iki parçaya ayrılır. Gövde olağan model denetiminden geçer; objektif başlıkta ayrıca aranır: üretici ("samyang"),
odak ("35mm", "24-70") ve yazıyorsa diyafram. Objektifin kendi ekleri ("FE", "II", "DG DN") gövdenin sürümü sayılmaz.
"""

import re
from functools import lru_cache
from typing import Dict, List, NamedTuple, Optional, Tuple

from .normalize import katla

_ASCII = str.maketrans("çğıöşüâîû×", "cgiosuaiux")
URETICI = ("samyang", "sigma", "tamron", "viltrox", "zeiss", "tokina", "laowa", "sirui", "7artisans", "ttartisan", "meike", "yongnuo",
           "rokinon", "voigtlander")
GOVDE_MARKASI = ("sony", "canon", "nikon", "fujifilm", "fuji", "panasonic", "lumix", "olympus")
_U = "|".join(URETICI)
_ODAK = re.compile(r"(?<![a-z0-9.,])(\d{2,3})(?:\s*[-/x]\s*|\s+)(\d{2,3})(?:\s*\.?\s*mm(?![a-z])|(?![0-9a-z]))"  # 24-70, 24/70, 24 70 mm
                   r"|(?<![a-z0-9.,])(\d{2,3})\s*\.?\s*m(?:m(?![a-z])|(?=\s+f?\s*/?\s*\d[.,]\d))|(?<![a-z0-9.,])(\d{2,3})(?=\s+f\s*/?\s*\d)")
_DIYAFRAM = re.compile(r"^\s*(?:\w+\s+){0,3}?(?:[ft]?\s*[/.]?\s*([1-9][.,]\d)|[ft]\s*[/.]?\s*([24568]))(?![0-9])")
_EK = r"(?:lens(?:li|i|le)?|objektif(?:li)?|af|fe|oss|gm|g|art|dg|dn|di|iii|ii|g2|rf|ef|ef-?s|e|z|nikkor|usm|pz|vxd|rxd|stm|macro|makro|kit|set|seti|ve|ile|\+)"


# Odak ve üretici yazmadan "yanında objektifi olsun" demenin yolları: "lensli", "objektifli", "lens dahil", "kitli lens", "kit lensiyle" (K-94)
_LENS_SOZU = (r"(?:\+|ve|ile)?\s*(kit(?:li)?(?: (?:lens|objektif)(?:li|i|iyle)?)?|(?:lens|objektif)(?:li|iyle|le)?)"
              r"(?:\s+(?:set[i]?|dahil|ile|ile birlikte|birlikte|olan|olsun|kit))?")


class Objektif(NamedTuple):
    uretici: Optional[str]
    odak: Optional[str]      # "35" ya da "24-70"
    diyafram: Optional[str]  # "1.8"
    tur: Optional[str]       # odak yazmıyorsa: "kit" ("a6400 kit lens"), "lensli"
    gm: bool = False         # Sony'nin üst serisi: "24-70 gm" ile kit "24-70" fiyatça kat kat farklıdır


_GM = re.compile(r"(?<![a-z0-9])(?:gm|g master)(?![a-z])|\dgm(?![a-z])")


def _k(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


def kod_ac(s: str) -> str:
    """Sony objektif kodu ve bitişik aralık: "SELP18105G" → "sony 18-105mm", "SEL35F18" → "sony 35mm f1.8", "2870mm" → "28-70mm"."""
    s = re.sub(r"(?<![a-z0-9])selp?\s?(\d{2,3})f(\d)(\d)\w*", r"sony \1mm f\2.\3", s)
    s = re.sub(r"(?<![a-z0-9])selp?\s?(\d{2})(\d{2,3})(?![0-9])(gm|g|z|oss|le)?\d?(?![a-z0-9])",
               lambda m: f"sony {m.group(1)}-{m.group(2)}mm" + (" gm" if m.group(3) == "gm" else ""), s)
    s = re.sub(r"(?<![a-z0-9])sel\s?(\d{3})(\d{3})(?![0-9])\w*", r"sony \1-\2mm", s)
    return re.sub(r"(?<![a-z0-9.,])([1-9]\d)(\d{2,3})\s*mm\b", lambda m: f"{m.group(1)}-{m.group(2)}mm"
                  if int(m.group(1)) < int(m.group(2)) else m.group(0), s)


def _odak_adi(m) -> Optional[str]:
    if m.group(1):
        a, b = int(m.group(1)), int(m.group(2))
        return f"{a}-{b}" if 7 <= a < b <= 800 else None
    n = int(m.group(3) or m.group(4))
    return str(n) if 7 <= n <= 800 else None


def objektifler(metin: str) -> List[Objektif]:
    """Metinde sayılan objektifler. Üretici, odağın aynı parçasında ("+", "/", "," arası) kendisinden önceki en yakın
    üreticidir; önünde yoksa ardındaki ("35 mm tamron lens"). Gövdenin markası ("Sony A73 Tamron 35mm") sayılmaz."""
    from .yazilis import GOVDE_KODU
    s = kod_ac(_k(metin))
    s = re.sub(rf"(?<![a-z0-9])(?:{'|'.join(GOVDE_MARKASI)})(?=[\s\-]+(?:alpha\s*|alfa\s*|eos\s*)?{GOVDE_KODU})", " ", s)
    out = []
    odaklar = [(m, _odak_adi(m)) for m in _ODAK.finditer(s)]
    odaklar = [(m, o) for m, o in odaklar if o]
    for n, (m, odak) in enumerate(odaklar):
        sol_sinir = max([odaklar[n - 1][0].end() if n else 0] + [x.end() for x in re.finditer(r"[+,&|(]|\bve\b|\bile\b", s[:m.start()])])
        sag_sinir = odaklar[n + 1][0].start() if n + 1 < len(odaklar) else len(s)
        d = re.search(r"[+,&|](?!\d)|\bve\b|\bile\b", s[m.end():sag_sinir])
        sag = s[m.end():m.end() + d.start() if d else sag_sinir]
        ad = r"(?<![a-z0-9])(" + _U + "|" + "|".join(GOVDE_MARKASI) + r")(?![a-z0-9])"
        once = re.findall(ad, s[sol_sinir:m.start()])
        sonra = re.search(ad, sag)
        dy = _DIYAFRAM.match(sag)
        out.append(Objektif(once[-1] if once else sonra.group(1) if sonra else None, odak,
                            (dy.group(1) or dy.group(2)).replace(",", ".") if dy else None, None, bool(_GM.search(s[sol_sinir:m.start()] + " " + sag))))
    return out


@lru_cache(maxsize=2_000)
def objektif_ayir(sorgu: str) -> Tuple[Optional[Objektif], str]:
    """("sony a7 iii samyang 35mm f1.8") → (Objektif("samyang", "35", "1.8"), "sony a7 iii"). Gövde yoksa (yalnızca objektif
    aranıyor) ya da objektif yoksa (None, sorgu)."""
    from .yazilis import FOTO_BAGLAMI, GOVDE_KODU
    s = kod_ac(_k(sorgu))
    g = re.search(rf"(?<![a-z0-9])(?:{GOVDE_KODU}|a[56]\d{{3}}|z\d{{2}}|r\d{{1,3}}|x-?[tshe]\d{{1,2}}|d\d{{2,4}}|\d{{2,4}}d)"
                  r"(?:\s+(?:vii|vi|iv|v|iii|ii))?(?![a-z0-9])", s)
    if not g or not FOTO_BAGLAMI.search(s) or re.search(r"\b(?:uyumlu|icin|kafes|grip|batarya|kilif|canta|filtre)\b", s):
        return None, sorgu
    marka = re.search(rf"(?<![a-z0-9])({'|'.join(GOVDE_MARKASI)})\s+(?:alpha\s+|eos\s+)?$", s[:g.start()])
    bas = marka.start() if marka else g.start()
    kalan = (s[:bas] + " " + s[g.end():]).strip()
    liste = objektifler(kalan)
    ur = re.search(rf"(?<![a-z0-9])({_U})(?![a-z0-9])", kalan)
    if liste:
        ob = liste[0]
    elif ur:
        ob = Objektif(ur.group(1), None, None, None)
    else:
        m = re.fullmatch(_LENS_SOZU, kalan)
        return (Objektif(None, None, None, "kit" if "kit" in m.group(1) else "lensli"), s[bas:g.end()].strip()) if m else (None, sorgu)
    # Kalan sözler yalnızca objektifi anlatmalı; tanınmayan söz varsa ("a7 iii sigma 24-70 lens hood") eski yol
    artik = _ODAK.sub(" ", kalan)
    artik = re.sub(rf"(?<![a-z0-9])(?:{_U}|{'|'.join(GOVDE_MARKASI)}|{_EK})(?![a-z0-9])|[ft]\s*/?\s*\d(?:[.,]\d)?|(?<!\d)\d[.,]\d(?!\d)|[+/,&-]", " ", artik)
    return (None, sorgu) if artik.strip() else (ob, s[bas:g.end()].strip())


def _uyar(aranan: Objektif, o: Objektif) -> bool:
    if (aranan.odak and aranan.odak != o.odak) or (aranan.gm and not o.gm):
        return False
    if aranan.diyafram and o.diyafram and float(aranan.diyafram) != float(o.diyafram):
        return False
    if not aranan.uretici or aranan.uretici == o.uretici:
        return True
    return aranan.uretici in GOVDE_MARKASI and o.uretici is None


def diyafram_dogrulandi(baslik: str, aranan: Objektif) -> bool:
    """Aranan diyafram başlıkta yazıyor mu? Yazan varken yazmayan ("50mm FE II") öne geçmez."""
    return any(o.diyafram and _uyar(aranan, o) for o in objektifler(baslik))


def eleme(ilan: Dict, aranan: Objektif, belirsiz: bool = False) -> Optional[str]:
    """İlanda aranan objektif yoksa nedeni. Başlıkta hiç objektif yazmıyorsa açıklamaya bakılır."""
    from .teklif import set_turu
    baslik = ilan.get("baslik") or ""
    if aranan.tur:
        t = set_turu(baslik)
        return None if (t == "kit" if aranan.tur == "kit" else t != "tek") else "Aranan objektif başlıkta yok"
    adi = " ".join(x for x in (aranan.uretici, f"{aranan.odak}mm" if aranan.odak else None,
                               f"f{aranan.diyafram}" if aranan.diyafram else None) if x)
    liste = objektifler(baslik)
    if aranan.odak:
        if any(_uyar(aranan, o) for o in liste):
            return None
    elif re.search(rf"(?<![a-z0-9]){aranan.uretici}(?![a-z0-9])", _k(baslik)):
        return None
    # Açıklama ancak başlık "lensli/set" diyorsa ya da modeli hiç yazmıyorsa kanıttır: gövde ilanının açıklaması başka lensi anabilir
    if not liste and (belirsiz or set_turu(baslik) != "tek") and any(_uyar(aranan, o) for o in objektifler(ilan.get("aciklama") or "")) and aranan.odak:
        return None
    return f"Aranan objektif ilanda yok ({adi})"
