"""Kullanıcının kendi açtığı sayfadan ilan çıkarma (uygulama içi tarayıcı, K-29).

- satici_temizle(html): satıcıya ait görünen küçük alt ağaçları (ad, telefon, profil,
  mağaza kutusu) HTML'den siler. Ayrıştırma bu temizlenmiş HTML üzerinde yapılır.
- kartlar(html, taban_url): arama sonuç sayfasındaki ilan kartlarını bulur. Siteye özel
  seçici yerine genel kural kullanılır: içinde tek fiyat, bir başlık ve bir bağlantı olan
  en küçük öğe bir ilan kartıdır.

Bu modül ağ isteği yapmaz; yalnızca kullanıcının ekranda gördüğü sayfanın HTML'ini okur.
"""

import re
from html.parser import HTMLParser
from typing import Dict, List, Optional
from urllib.parse import urljoin

from .ayristir import FIYAT_DESENI

SATICI_DESENI = re.compile(
    r"seller|sat[ıi]c[ıi]|user(?!-?select)|\buye|üye|owner|"
    r"profile|profil|phone|telefon|contact|ileti[sş]im|member|store-?info|ma[gğ]aza|avatar",
    re.I,
)
SATICI_EN_FAZLA_METIN = 400  # bundan uzun metni olan öğe sayfa çerçevesi olabilir; silinmez
BOS_ETIKETLER = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
                 "param", "source", "track", "wbr"}
ATLANAN = {"script", "style", "noscript", "svg", "template"}
KART_ETIKETLERI = {"a", "li", "tr", "article", "div", "section"}
BASLIK_IPUCU = re.compile(r"title|baslik|başlık|name", re.I)
KONUM_IPUCU = re.compile(r"location|konum|adres|address|city", re.I)


class Dugum:
    __slots__ = ("etiket", "oz", "cocuklar", "bas", "son", "ebeveyn")

    def __init__(self, etiket, oz, bas, ebeveyn):
        self.etiket, self.oz, self.bas, self.ebeveyn = etiket, oz, bas, ebeveyn
        self.cocuklar: list = []
        self.son: Optional[int] = None

    def ipucu(self) -> str:
        return " ".join(str(self.oz.get(k) or "") for k in ("class", "id", "data-aut-id", "data-testid", "itemprop"))

    def parcalar(self) -> List[tuple]:
        """(metin, ipucu zinciri) parçaları."""
        out = []
        for c in self.cocuklar:
            if isinstance(c, str):
                if c.strip():
                    out.append((re.sub(r"\s+", " ", c).strip(), self))
            elif c.etiket not in ATLANAN:
                out += c.parcalar()
        return out

    def metin(self) -> str:
        return " ".join(p for p, _ in self.parcalar())

    def baglantilar(self) -> List["Dugum"]:
        out = [self] if self.etiket == "a" and self.oz.get("href") else []
        for c in self.cocuklar:
            if not isinstance(c, str):
                out += c.baglantilar()
        return out

    def dugumler(self):
        yield self
        for c in self.cocuklar:
            if not isinstance(c, str):
                yield from c.dugumler()


class _Agac(HTMLParser):
    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.html = html
        self._satirlar = [0]
        for m in re.finditer("\n", html):
            self._satirlar.append(m.end())
        self.kok = Dugum("#kok", {}, 0, None)
        self._yigin = [self.kok]

    def _ofset(self) -> int:
        satir, sutun = self.getpos()
        return self._satirlar[satir - 1] + sutun

    def handle_starttag(self, tag, attrs):
        d = Dugum(tag, {k: (v or "") for k, v in attrs}, self._ofset(), self._yigin[-1])
        self._yigin[-1].cocuklar.append(d)
        if tag not in BOS_ETIKETLER:
            self._yigin.append(d)

    def handle_startendtag(self, tag, attrs):
        d = Dugum(tag, {k: (v or "") for k, v in attrs}, self._ofset(), self._yigin[-1])
        self._yigin[-1].cocuklar.append(d)

    def handle_endtag(self, tag):
        for i in range(len(self._yigin) - 1, 0, -1):
            if self._yigin[i].etiket == tag:
                bas = self._ofset()
                kapanis = self.html.find(">", bas)
                self._yigin[i].son = (kapanis + 1) if kapanis >= 0 else None
                del self._yigin[i:]
                return

    def handle_data(self, data):
        self._yigin[-1].cocuklar.append(data)


def agac(html: str) -> Dugum:
    p = _Agac(html)
    p.feed(html)
    p.close()
    return p.kok


def _satici_mi(d: Dugum) -> bool:
    ip = d.ipucu()
    return bool(ip.strip()) and bool(SATICI_DESENI.search(ip)) and len(d.metin()) <= SATICI_EN_FAZLA_METIN


def satici_temizle(html: str) -> str:
    """Satıcıya ait görünen küçük öğeleri siler (en dıştakiler; iç içe olanlar tek kez)."""
    araliklar = []

    def gez(d: Dugum):
        for c in d.cocuklar:
            if isinstance(c, str):
                continue
            if c.son is not None and c.etiket not in ATLANAN and _satici_mi(c):
                araliklar.append((c.bas, c.son))
            else:
                gez(c)

    gez(agac(html))
    if not araliklar:
        return html
    out, onceki = [], 0
    for bas, son in sorted(araliklar):
        if bas < onceki:
            continue
        out.append(html[onceki:bas])
        onceki = son
    out.append(html[onceki:])
    return "".join(out)


def _fiyatlar(metin: str) -> set:
    return {(m.group(1) or m.group(2)) for m in FIYAT_DESENI.finditer(metin)}


def _ipucunda(sahip: Dugum, kart: Dugum, desen) -> bool:
    """Metnin sahibi ile kart arasındaki öğelerden birinin ipucu deseni taşıyor mu?"""
    d = sahip
    while d is not None and d is not kart:
        if desen.search(d.ipucu()):
            return True
        d = d.ebeveyn
    return False


def _gorseller(d: Dugum, taban_url: str, en_cok: int = 3) -> List[str]:
    """Kartta zaten yüklenen küçük resimlerin adresleri (V16, K-76): ek istek yapılmaz, yalnızca adres saklanır.
    Tembel yüklemede asıl adres data-src / data-original içindedir; yer tutucular atılır."""
    from .foto import foto_kimligi
    out: List[str] = []
    for x in d.dugumler():
        if x.etiket not in ("img", "source"):
            continue
        for anahtar in ("data-src", "data-original", "data-lazy", "src", "srcset", "data-srcset"):
            v = str(x.oz.get(anahtar) or "").strip().split(",")[0].split(" ")[0]
            if not v or v.startswith("data:"):
                continue
            v = urljoin(taban_url, v) if taban_url else v
            if foto_kimligi(v) and v not in out:
                out.append(v)
                break
        if len(out) >= en_cok:
            break
    return out


def _kart_bilgisi(d: Dugum, taban_url: str) -> Optional[Dict]:
    metin = d.metin()
    if not (10 <= len(metin) <= 600):
        return None
    fiyatlar = _fiyatlar(metin)
    if len(fiyatlar) != 1:
        return None
    linkler = [a for a in d.baglantilar() if not a.oz["href"].startswith(("#", "javascript:", "tel:", "mailto:"))]
    if not linkler:
        return None
    parcalar = [(p, sahip) for p, sahip in d.parcalar() if not FIYAT_DESENI.search(p) and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]{2}", p)]
    if not parcalar:
        return None
    ipuclu = [p for p, sahip in parcalar if _ipucunda(sahip, d, BASLIK_IPUCU)]
    baslik = max(ipuclu or [p for p, _ in parcalar], key=len)
    if len(baslik) < 4:
        return None
    konum = next((p for p, sahip in parcalar if _ipucunda(sahip, d, KONUM_IPUCU)), None)
    baslik_linki = next((a for a in linkler if baslik in a.metin()), linkler[0])
    return {
        "baslik": baslik,
        "fiyat_ham": next(iter(fiyatlar)),
        "para_birimi": "TRY",
        "aciklama": "",
        "url": urljoin(taban_url, baslik_linki.oz["href"]) if taban_url else baslik_linki.oz["href"],
        "gorseller": _gorseller(d, taban_url),
        "durum_ham": "",
        "konum": konum,
    }


def kartlar(html: str, taban_url: str = "") -> List[Dict]:
    """Arama sonuç sayfasındaki ilan kartları. Satıcı öğeleri önce silinir."""
    kok = agac(satici_temizle(html))
    adaylar = {}
    for d in kok.dugumler():
        if d.etiket in KART_ETIKETLERI and d.etiket not in ATLANAN:
            bilgi = _kart_bilgisi(d, taban_url)
            if bilgi:
                adaylar[id(d)] = (d, bilgi)
    # En küçük adaylar: içinde başka aday olmayanlar
    sonuc, gorulen = [], set()
    for d, bilgi in adaylar.values():
        if any(id(x) in adaylar for x in d.dugumler() if x is not d):
            continue
        anahtar = bilgi["url"] or (bilgi["baslik"], bilgi["fiyat_ham"])
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(bilgi)
    return sonuc


SONRAKI_METINLER = {"sonraki", "sonraki sayfa", "sonraki »", "»", "›", ">", "next", "ileri"}


def sonraki_sayfa(html: str, taban_url: str) -> Optional[str]:
    """Sayfalamadaki 'sonraki sayfa' bağlantısı (rel=next veya Sonraki/›/aria-label)."""
    kok = agac(html)
    for d in kok.dugumler():
        if d.etiket == "link" and "next" in (d.oz.get("rel") or "").lower() and d.oz.get("href"):
            return urljoin(taban_url, d.oz["href"])
    for d in kok.dugumler():
        if d.etiket != "a" or not d.oz.get("href") or d.oz["href"].startswith(("#", "javascript:")):
            continue
        etiket = " ".join((d.oz.get(k) or "") for k in ("rel", "aria-label", "title", "class")).lower()
        metin = d.metin().strip().lower()
        if "next" in (d.oz.get("rel") or "").lower() or metin in SONRAKI_METINLER or "sonraki" in etiket:
            return urljoin(taban_url, d.oz["href"])
    return None
