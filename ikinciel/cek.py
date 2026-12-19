"""Kibar çekici: robots.txt, hız sınırı, önbellek, engel tespiti.

Kapatılabilen bir koruma yoktur (K-03). Engel görülünce yeniden deneme yapılmaz (K-04).
"""

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from typing import Callable, Optional, Tuple
from urllib.parse import urlparse

from . import __version__
from .kaynaklar import KULLANICI, kaynak_bul
from .robots import Robots

USER_AGENT = f"ikinci-el-skill/{__version__} (+https://github.com/iwillcodesomething/ikinci-el)"
VARSAYILAN_ARALIK = 5.0  # saniye, alan adı başına
VARSAYILAN_ONBELLEK_SURESI = 6 * 3600

ENGEL_DURUM_KODLARI = {401, 403, 407, 429, 503}
ENGEL_ISARETLERI = (
    "captcha", "cf-chl", "challenge-platform", "just a moment", "attention required",
    "are you a robot", "otomatik erişim", "olağan dışı erişim", "robot olmadığınızı",
    "px-captcha", "datadome", "challenge validation", "bot protection", "bir dakika lütfen", "bir dakika lutfen",
)
GIRIS_ISARETLERI = ("/login", "/giris", "/uye-girisi", "/secure/login", "checkpoint")

# (url) -> (durum_kodu, son_url, govde_bytes)
HttpGet = Callable[[str], Tuple[int, str, bytes]]


class EngelHatasi(Exception):
    """Kaynak bu çalıştırmada kullanılamaz; kullanıcı girdisine geçilmeli."""


class AgHatasi(EngelHatasi):
    """Siteye hiç bağlanılamadı (ağ yok, DNS, zaman aşımı veya ortam engeli)."""


AG_MESAJI = ("{host} adresine bağlanılamadı ({neden}). Bu ortamda internet erişimi olmayabilir. "
             "Sayfayı tarayıcıdan kaydedip 'ekle' ile verin veya ilan metnini yapıştırın.")


def _urllib_get(url: str) -> Tuple[int, str, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.geturl(), r.read(5_000_000)
    except urllib.error.HTTPError as e:
        return e.code, url, e.read(200_000) if e.fp else b""


class Cekici:
    def __init__(self, onbellek_dizini: Optional[str] = None, aralik: float = VARSAYILAN_ARALIK,
                 onbellek_suresi: int = VARSAYILAN_ONBELLEK_SURESI, http_get: Optional[HttpGet] = None,
                 saat: Callable[[], float] = time.monotonic, uyu: Callable[[float], None] = time.sleep):
        self.onbellek_dizini = onbellek_dizini or os.path.expanduser("~/.ikinciel/onbellek")
        self.aralik = max(aralik, VARSAYILAN_ARALIK)  # sınır gevşetilemez
        self.onbellek_suresi = onbellek_suresi
        self.http_get = http_get or _urllib_get
        self.saat, self.uyu = saat, uyu
        self._son_istek = {}
        self._robots = {}
        self._host_aralik = {}

    # --- yardımcılar ---
    def _bekle(self, host: str) -> None:
        son = self._son_istek.get(host)
        if son is not None:
            kalan = self._host_aralik.get(host, self.aralik) - (self.saat() - son)
            if kalan > 0:
                self.uyu(kalan)
        self._son_istek[host] = self.saat()

    def _onbellek_yolu(self, url: str) -> str:
        return os.path.join(self.onbellek_dizini, hashlib.sha256(url.encode()).hexdigest() + ".json")

    def _onbellekten(self, url: str) -> Optional[str]:
        yol = self._onbellek_yolu(url)
        try:
            with open(yol, encoding="utf-8") as f:
                kayit = json.load(f)
        except (OSError, ValueError):
            return None
        if time.time() - kayit.get("zaman", 0) > self.onbellek_suresi:
            return None
        return kayit.get("govde")

    def _onbellege(self, url: str, govde: str) -> None:
        os.makedirs(self.onbellek_dizini, exist_ok=True)
        with open(self._onbellek_yolu(url), "w", encoding="utf-8") as f:
            json.dump({"url": url, "zaman": time.time(), "govde": govde}, f)

    def robots_izin(self, url: str) -> bool:
        p = urlparse(url)
        kok = f"{p.scheme}://{p.netloc}"
        if kok not in self._robots:
            self._bekle(p.netloc)
            try:
                durum, _, govde = self.http_get(kok + "/robots.txt")
            except Exception as e:
                raise AgHatasi(AG_MESAJI.format(host=p.netloc, neden=type(e).__name__)) from e
            if durum >= 500 or durum in (401, 403):
                rp = Robots(hepsi_yasak=True)  # emin olunamıyorsa çekme
            elif durum >= 400:
                rp = Robots(hepsi_izinli=True)  # robots.txt yok: standart gereği serbest
            else:
                rp = Robots(govde.decode("utf-8", "replace"))
            self._robots[kok] = rp
            gecikme = rp.gecikme(USER_AGENT)
            if gecikme and gecikme > self.aralik:
                self._host_aralik[p.netloc] = min(gecikme, 60.0)  # Crawl-delay daha kibarsa uy
        return self._robots[kok].izin(USER_AGENT, url)

    # --- ana işlev ---
    def getir(self, url: str) -> str:
        kaynak = kaynak_bul(url)
        if kaynak.erisim == KULLANICI:
            raise EngelHatasi(f"{kaynak.ad}: otomatik erişim kapalı. {kaynak.not_}")
        if urlparse(url).scheme not in ("http", "https"):
            raise EngelHatasi("Yalnızca http/https adresleri çekilir.")
        onceki = self._onbellekten(url)
        if onceki is not None:
            return onceki
        if not self.robots_izin(url):
            raise EngelHatasi(f"robots.txt bu adrese izin vermiyor: {url}")
        self._bekle(urlparse(url).netloc)
        try:
            durum, son_url, govde_b = self.http_get(url)
        except Exception as e:
            raise AgHatasi(AG_MESAJI.format(host=urlparse(url).netloc, neden=type(e).__name__)) from e
        govde = govde_b.decode("utf-8", "replace")
        if durum in ENGEL_DURUM_KODLARI:
            raise EngelHatasi(f"Site isteği reddetti (HTTP {durum}). Sayfayı tarayıcıdan kaydedip 'ekle' ile verin.")
        if any(i in son_url.lower() for i in GIRIS_ISARETLERI):
            raise EngelHatasi("Site giriş sayfasına yönlendirdi; giriş gerektiren sayfalar çekilmez.")
        kucuk = govde[:200_000].lower()
        if any(i in kucuk for i in ENGEL_ISARETLERI):
            raise EngelHatasi("Sayfada CAPTCHA veya bot koruması var; aşılmaz. Sayfayı tarayıcıdan kaydedip 'ekle' ile verin.")
        if durum >= 400:
            raise EngelHatasi(f"HTTP {durum}")
        self._onbellege(url, govde)
        return govde
