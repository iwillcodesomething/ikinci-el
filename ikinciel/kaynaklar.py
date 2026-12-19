"""Kaynak kaydı. Erişim yolları docs/ERISIM.md ile uyumlu tutulur."""

from dataclasses import dataclass
from typing import Optional
import re
from urllib.parse import quote, quote_plus, urlparse

OTOMATIK = "otomatik"
KULLANICI = "yalnizca_kullanici_girdisi"


@dataclass(frozen=True)
class Kaynak:
    ad: str
    alan_adlari: tuple
    erisim: str
    arama_sablonu: Optional[str]  # {q}: sorgu (+ ile), {slug}: tireli küçük harf
    not_: str

    def arama_url(self, sorgu: str) -> Optional[str]:
        if not self.arama_sablonu:
            return None
        slug = re.sub(r"[^\w]+", "-", sorgu.replace("I", "ı").replace("İ", "i").lower()).strip("-")
        return self.arama_sablonu.format(q=quote_plus(sorgu), slug=quote(slug))


KAYNAKLAR = {
    k.ad: k
    for k in [
        Kaynak("sahibinden", ("sahibinden.com",), KULLANICI, None,
               "Otomatik erişim hesap kısıtlamasına yol açıyor; kayıtlı sayfa veya metin kullanın."),
        Kaynak("arabam", ("arabam.com",), KULLANICI, None,
               "Üyelik sözleşmesi md. 6.2 toplu ulaşmayı yasaklıyor; kayıtlı sayfa veya metin kullanın."),
        Kaynak("facebook", ("facebook.com", "fb.com"), KULLANICI, None,
               "Giriş zorunlu; kayıtlı sayfa veya metin kullanın."),
        Kaynak("letgo", ("letgo.com",), OTOMATIK, "https://www.letgo.com/items/q-{slug}",
               "robots.txt /arama adresini yasaklıyor; /items/q-... yolu kullanılır."),
        Kaynak("dolap", ("dolap.com",), OTOMATIK, "https://dolap.com/ara?q={q}",
               "Arama şablonu doğrulanmadı."),
        Kaynak("gardrops", ("gardrops.com",), OTOMATIK, "https://www.gardrops.com/arama?q={q}",
               "Arama şablonu doğrulanmadı."),
        Kaynak("hepsiburada", ("hepsiburada.com",), OTOMATIK, "https://www.hepsiburada.com/ara?q={q}+ikinci+el",
               "Arama şablonu doğrulanmadı."),
        Kaynak("n11", ("n11.com",), OTOMATIK, "https://www.n11.com/arama?q={q}+yenilenmi%C5%9F",
               "Arama şablonu doğrulanmadı."),
        Kaynak("getmobil", ("getmobil.com",), OTOMATIK, "https://getmobil.com/arama/?q={q}",
               "Arama şablonu doğrulanmadı."),
        Kaynak("diger", (), OTOMATIK, None, "Kayıtta olmayan site; yalnızca --url veya kullanıcı girdisi."),
    ]
}


def kaynak_bul(ad_veya_url: str) -> Kaynak:
    """Ad veya URL'den kaynağı bulur; bulunamazsa 'diger' döner."""
    if ad_veya_url in KAYNAKLAR:
        return KAYNAKLAR[ad_veya_url]
    host = (urlparse(ad_veya_url).hostname or "").lower()
    for k in KAYNAKLAR.values():
        if any(host == a or host.endswith("." + a) for a in k.alan_adlari):
            return k
    return KAYNAKLAR["diger"]
