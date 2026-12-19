"""robots.txt yorumlayıcı (RFC 9309).

Standart kütüphanedeki urllib.robotparser '*' ve '$' joker karakterlerini desteklemez;
bu yüzden 'Disallow: /*?q=*' gibi kurallar görmezden gelinir. Bu modül kuralları
Google/RFC 9309 anlamıyla uygular: en uzun eşleşen kural kazanır, eşitlikte Allow.
"""

import re
from typing import List, Optional, Tuple
from urllib.parse import unquote, urlparse


def _desen(yol: str):
    kacis = "".join(".*" if c == "*" else re.escape(c) for c in yol)
    if kacis.endswith(r"\$"):
        kacis = kacis[:-2] + "$"
    return re.compile(kacis)


class Robots:
    def __init__(self, metin: str = "", hepsi_izinli: bool = False, hepsi_yasak: bool = False):
        self.hepsi_izinli, self.hepsi_yasak = hepsi_izinli, hepsi_yasak
        self.gruplar: List[Tuple[List[str], List[Tuple[bool, str]], Optional[float]]] = []
        ajanlar, kurallar, gecikme, kural_goruldu = [], [], None, False
        for satir in metin.splitlines():
            satir = satir.split("#", 1)[0].strip()
            if ":" not in satir:
                continue
            anahtar, deger = (x.strip() for x in satir.split(":", 1))
            anahtar = anahtar.lower()
            if anahtar == "user-agent":
                if kural_goruldu:
                    self.gruplar.append((ajanlar, kurallar, gecikme))
                    ajanlar, kurallar, gecikme, kural_goruldu = [], [], None, False
                ajanlar.append(deger.lower())
            elif anahtar in ("allow", "disallow"):
                kural_goruldu = True
                if deger:
                    kurallar.append((anahtar == "allow", deger))
            elif anahtar == "crawl-delay":
                kural_goruldu = True
                try:
                    gecikme = float(deger)
                except ValueError:
                    pass
        if ajanlar:
            self.gruplar.append((ajanlar, kurallar, gecikme))

    def _grup(self, ajan: str):
        urun = ajan.split("/")[0].lower()
        secilen = [g for g in self.gruplar if urun in g[0]]
        if not secilen:
            secilen = [g for g in self.gruplar if "*" in g[0]]
        kurallar = [k for g in secilen for k in g[1]]
        gecikmeler = [g[2] for g in secilen if g[2] is not None]
        return kurallar, (max(gecikmeler) if gecikmeler else None)

    def izin(self, ajan: str, url: str) -> bool:
        return self.karar(ajan, url)[0]

    def karar(self, ajan: str, url: str) -> Tuple[bool, Optional[str]]:
        """(izin, belirleyici kural) döner."""
        if self.hepsi_yasak:
            return False, "robots.txt okunamadı (5xx/401/403)"
        if self.hepsi_izinli:
            return True, None
        p = urlparse(url)
        yol = unquote(p.path or "/") + (("?" + unquote(p.query)) if p.query else "")
        kurallar, _ = self._grup(ajan)
        en_iyi = None  # (uzunluk, izin, kural)
        for izinli, desen in kurallar:
            if _desen(unquote(desen)).match(yol):
                aday = (len(desen), izinli, ("Allow: " if izinli else "Disallow: ") + desen)
                if en_iyi is None or aday[0] > en_iyi[0] or (aday[0] == en_iyi[0] and izinli):
                    en_iyi = aday
        return (True, None) if en_iyi is None else (en_iyi[1], en_iyi[2])

    def gecikme(self, ajan: str) -> Optional[float]:
        if self.hepsi_izinli or self.hepsi_yasak:
            return None
        return self._grup(ajan)[1]
