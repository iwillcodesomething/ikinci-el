"""HTML veya düz metinden ham ilan çıkarır.

Sıra (K-07): JSON-LD → gömülü JSON → OpenGraph → düz metin.
Yalnızca ilan alanları okunur; satıcı bilgisine bakılmaz (K-05).
"""

import json
import re
from html import unescape
from html.parser import HTMLParser
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import urljoin

HamIlan = Dict[str, Any]

BASLIK_ANAHTARLARI = ("title", "name", "baslik", "productName", "adTitle")
FIYAT_ANAHTARLARI = ("price", "fiyat", "amount", "salePrice", "priceValue", "listPrice")
URL_ANAHTARLARI = ("url", "link", "href", "permalink", "slug")
ACIKLAMA_ANAHTARLARI = ("description", "aciklama", "desc")
KONUM_ANAHTARLARI = ("city", "il", "location", "addressLocality", "cityName")
GORSEL_ANAHTARLARI = ("image", "images", "photo", "photos", "imageUrl", "thumbnail")
TARIH_ANAHTARLARI = ("datePosted", "createdAt", "date", "publishDate", "tarih")
# Bu anahtarların altına hiç inilmez (kişisel veri).
YASAK_ALT_AGACLAR = {"seller", "user", "owner", "author", "contact", "phone", "telephone",
                     "email", "profile", "satici", "uye", "member", "store", "shop", "brand_owner"}


class _Toplayici(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.betikler: List[Dict[str, str]] = []
        self.meta: Dict[str, str] = {}
        self.metin: List[str] = []
        self.baslik = ""
        self._betik: Optional[Dict[str, str]] = None
        self._atla = 0
        self._title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self._betik = {"type": (a.get("type") or "").lower(), "id": a.get("id") or "", "govde": ""}
        elif tag in ("style", "noscript", "svg"):
            self._atla += 1
        elif tag == "meta":
            k = a.get("property") or a.get("name") or a.get("itemprop")
            if k and a.get("content") is not None:
                self.meta.setdefault(k.lower(), a["content"])
        elif tag == "title":
            self._title = True
        elif tag in ("br", "p", "div", "li", "tr", "h1", "h2", "h3"):
            self.metin.append("\n")

    def handle_endtag(self, tag):
        if tag == "script" and self._betik is not None:
            self.betikler.append(self._betik)
            self._betik = None
        elif tag in ("style", "noscript", "svg") and self._atla:
            self._atla -= 1
        elif tag == "title":
            self._title = False

    def handle_data(self, data):
        if self._betik is not None:
            self._betik["govde"] += data
        elif self._title:
            self.baslik += data
        elif not self._atla:
            self.metin.append(data)


def _ilk(d: dict, anahtarlar: Iterable[str]):
    for k in anahtarlar:
        if k in d and d[k] not in (None, "", [], {}):
            return d[k]
    return None


def _gorseller(v) -> List[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        u = _ilk(v, ("url", "contentUrl", "src"))
        return [u] if isinstance(u, str) else []
    if isinstance(v, list):
        sonuc = []
        for x in v:
            sonuc.extend(_gorseller(x))
        return sonuc[:20]
    return []


def _fiyat_ve_para(v, d: dict):
    para = d.get("priceCurrency") or d.get("currency")
    if isinstance(v, dict):
        para = v.get("currency") or v.get("priceCurrency") or para
        v = _ilk(v, ("value", "amount", "price", "formatted"))
    if isinstance(v, (list, tuple)):
        v = v[0] if v else None
    return v, para


def _jsonld_ilan(o: dict, taban: str) -> Optional[HamIlan]:
    tip = o.get("@type")
    tipler = tip if isinstance(tip, list) else [tip]
    if not any(t in ("Product", "Offer", "Vehicle", "Car", "IndividualProduct", "Thing") for t in tipler):
        return None
    teklif = o.get("offers")
    if isinstance(teklif, list):
        teklif = teklif[0] if teklif else None
    fiyat_kaynak = teklif if isinstance(teklif, dict) else o
    fiyat = fiyat_kaynak.get("price") or fiyat_kaynak.get("lowPrice")
    if fiyat is None or not o.get("name"):
        return None
    konum = None
    alan = teklif.get("availableAtOrFrom") if isinstance(teklif, dict) else None
    if isinstance(alan, dict):
        adres = alan.get("address") or {}
        if isinstance(adres, dict):
            konum = adres.get("addressLocality") or adres.get("addressRegion")
    teklif_d = teklif if isinstance(teklif, dict) else {}
    url = o.get("url") or teklif_d.get("url")
    return {
        "baslik": o.get("name"),
        "fiyat_ham": fiyat,
        "para_birimi": fiyat_kaynak.get("priceCurrency"),
        "aciklama": o.get("description") or "",
        "url": urljoin(taban, url) if url else None,
        "gorseller": _gorseller(o.get("image")),
        "durum_ham": str(o.get("itemCondition") or teklif_d.get("itemCondition") or ""),
        "konum": konum,
        "km_ham": (o.get("mileageFromOdometer") or {}).get("value") if isinstance(o.get("mileageFromOdometer"), dict) else None,
        "yil_ham": o.get("vehicleModelDate") or o.get("modelDate"),
    }


def _jsonld_gez(o, taban: str, cikti: List[HamIlan]) -> None:
    if isinstance(o, list):
        for x in o:
            _jsonld_gez(x, taban, cikti)
        return
    if not isinstance(o, dict):
        return
    ilan = _jsonld_ilan(o, taban)
    if ilan:
        cikti.append(ilan)
        return
    for k, v in o.items():
        if k in ("@graph", "itemListElement", "item", "mainEntity", "hasPart"):
            _jsonld_gez(v, taban, cikti)


def _gomulu_gez(o, taban: str, cikti: List[HamIlan], derinlik=0) -> None:
    if derinlik > 25 or len(cikti) > 500:
        return
    if isinstance(o, list):
        for x in o:
            _gomulu_gez(x, taban, cikti, derinlik + 1)
        return
    if not isinstance(o, dict):
        return
    baslik = _ilk(o, BASLIK_ANAHTARLARI)
    fiyat = _ilk(o, FIYAT_ANAHTARLARI)
    if isinstance(baslik, str) and len(baslik) >= 3 and fiyat is not None and not isinstance(fiyat, bool):
        fiyat, para = _fiyat_ve_para(fiyat, o)
        if fiyat is not None:
            url = _ilk(o, URL_ANAHTARLARI)
            konum = _ilk(o, KONUM_ANAHTARLARI)
            if isinstance(konum, dict):
                konum = _ilk(konum, ("city", "name", "cityName", "addressLocality"))
            cikti.append({
                "baslik": baslik,
                "fiyat_ham": fiyat,
                "para_birimi": para,
                "aciklama": _ilk(o, ACIKLAMA_ANAHTARLARI) if isinstance(_ilk(o, ACIKLAMA_ANAHTARLARI), str) else "",
                "url": urljoin(taban, url) if isinstance(url, str) else None,
                "gorseller": _gorseller(_ilk(o, GORSEL_ANAHTARLARI)),
                "durum_ham": str(_ilk(o, ("condition", "durum", "itemCondition")) or ""),
                "konum": konum if isinstance(konum, str) else None,
                "tarih": _ilk(o, TARIH_ANAHTARLARI),
            })
            return
    for k, v in o.items():
        if str(k).lower() in YASAK_ALT_AGACLAR:
            continue
        if isinstance(v, (dict, list)):
            _gomulu_gez(v, taban, cikti, derinlik + 1)


def html_ayristir(html: str, taban_url: str = "") -> List[HamIlan]:
    t = _Toplayici()
    t.feed(html)
    t.close()
    ilanlar: List[HamIlan] = []
    for b in t.betikler:
        if b["type"] == "application/ld+json":
            try:
                _jsonld_gez(json.loads(b["govde"]), taban_url, ilanlar)
            except ValueError:
                pass
    if not ilanlar:
        for b in t.betikler:
            if b["type"] == "application/json" or b["id"] in ("__NEXT_DATA__", "__NUXT_DATA__"):
                try:
                    _gomulu_gez(json.loads(b["govde"]), taban_url, ilanlar)
                except ValueError:
                    pass
    if not ilanlar:
        m = t.meta
        fiyat = m.get("product:price:amount") or m.get("og:price:amount") or m.get("price")
        baslik = m.get("og:title") or t.baslik.strip()
        if fiyat and baslik:
            ilanlar.append({
                "baslik": baslik,
                "fiyat_ham": fiyat,
                "para_birimi": m.get("product:price:currency") or m.get("og:price:currency"),
                "aciklama": m.get("og:description") or m.get("description") or "",
                "url": m.get("og:url") or taban_url or None,
                "gorseller": [m["og:image"]] if m.get("og:image") else [],
                "durum_ham": m.get("product:condition", ""),
                "konum": None,
            })
    if not ilanlar:
        duz = re.sub(r"[ \t]+", " ", unescape("".join(t.metin)))
        duz = re.sub(r"\n\s*\n+", "\n", duz).strip()
        ilanlar = metin_ayristir(duz, tek_ilan=True, varsayilan_baslik=t.baslik.strip())
        for i in ilanlar:
            i["url"] = i.get("url") or taban_url or None
    # Aynı ilanı iki kez saymayı önle
    gorulen, tekil = set(), []
    for i in ilanlar:
        k = (i.get("url"), str(i.get("baslik")), str(i.get("fiyat_ham")))
        if k not in gorulen:
            gorulen.add(k)
            tekil.append(i)
    return tekil


FIYAT_DESENI = re.compile(
    r"(?:(?:₺|TL|TRY)\s*(\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?))"
    r"|(?:(\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)\s*(?:₺|TL\b|TRY\b|lira))",
    re.IGNORECASE,
)


def metin_ayristir(metin: str, tek_ilan: bool = False, varsayilan_baslik: str = "") -> List[HamIlan]:
    """Yapıştırılan metin. Birden çok ilan '---' satırıyla ayrılır."""
    parcalar = [metin] if tek_ilan else re.split(r"^\s*-{3,}\s*$", metin, flags=re.MULTILINE)
    sonuc = []
    for p in parcalar:
        satirlar = [s.strip() for s in p.strip().splitlines() if s.strip()]
        if not satirlar:
            continue
        m = FIYAT_DESENI.search(p)
        if not m:
            continue
        baslik = varsayilan_baslik or satirlar[0]
        if tek_ilan and not varsayilan_baslik:
            baslik = satirlar[0]
        url = re.search(r"https?://\S+", p)
        sonuc.append({
            "baslik": baslik,
            "fiyat_ham": m.group(1) or m.group(2),
            "para_birimi": "TRY",
            "aciklama": "\n".join(satirlar[1:]) if not varsayilan_baslik else "\n".join(satirlar),
            "url": url.group(0) if url else None,
            "gorseller": [],
            "durum_ham": "",
            "konum": None,
        })
    return sonuc
