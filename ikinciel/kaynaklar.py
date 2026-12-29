"""Kaynak kaydı. Erişim yolları docs/ERISIM.md ile uyumlu tutulur."""

from dataclasses import dataclass
from typing import Optional
import re
from urllib.parse import quote, quote_plus, urlparse

from . import secenek

OTOMATIK = "otomatik"
KULLANICI = "yalnizca_kullanici_girdisi"


@dataclass(frozen=True)
class Kaynak:
    ad: str
    alan_adlari: tuple
    erisim: str
    arama_sablonu: Optional[str]  # {q}: sorgu (+ ile), {slug}: tireli küçük harf
    not_: str
    canli: str = ""  # son canlı denemenin sonucu: "calisiyor", "engelli" veya boş (denenmedi)

    def arama_url(self, sorgu: str) -> Optional[str]:
        if not self.arama_sablonu:
            return None
        sorgu = secenek.site_metni(sorgu)  # siteye bütçe, şehir ve sohbet sözleri gitmez (K-93); seçeneklerin ilki aranır (K-97)
        alanlar = {"q": quote_plus(sorgu), "slug": quote(_slug(sorgu)), "marka": "", "model": "", "kategori": ""}
        if "{marka}" in self.arama_sablonu or "{model}" in self.arama_sablonu:
            from .normalize import marka_bul, model_bul  # döngüsel içe aktarmayı önler
            marka = marka_bul(sorgu)
            model = model_bul(sorgu, marka) if marka else None
            if not marka or not model:
                return None  # kategori yolu kurulamıyor
            model = model[len(marka):].strip() if model.startswith(marka) else model
            tablet = model.startswith(("galaxy tab", "ipad"))
            alanlar.update(marka=quote(_slug(marka)), model=quote(_slug(model.replace("+", " plus"))),
                           kategori="tablet" if tablet else "cep-telefonu")
        return self.arama_sablonu.format(**alanlar)


def _slug(metin: str) -> str:
    metin = metin.replace("I", "ı").replace("İ", "i").lower()
    for a, b in zip("çğıöşü", "cgiosu"):
        metin = metin.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", metin).strip("-")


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
               "robots.txt /arama adresini yasaklıyor; /items/q-... yolu kullanılır.", "engelli"),
        Kaynak("dolap", ("dolap.com",), OTOMATIK, "https://dolap.com/ara?q={q}",
               "Arama şablonu doğrulanmadı.", "engelli"),
        Kaynak("gardrops", ("gardrops.com",), OTOMATIK, "https://www.gardrops.com/arama?q={q}",
               "Arama şablonu doğrulanmadı.", "engelli"),
        Kaynak("hepsiburada", ("hepsiburada.com",), OTOMATIK, "https://www.hepsiburada.com/ara?q={q}+ikinci+el",
               "Arama şablonu doğrulanmadı.", "engelli"),
        Kaynak("n11", ("n11.com",), OTOMATIK, "https://www.n11.com/arama?q={q}+yenilenmi%C5%9F",
               "Arama şablonu doğrulanmadı.", "engelli"),
        Kaynak("getmobil", ("getmobil.com",), OTOMATIK, "https://getmobil.com/satin-al/{kategori}/{marka}/{model}/",
               "robots.txt /ara... yollarını yasaklıyor; marka/model kategori sayfası kullanılır (yalnızca telefon).", "calisiyor"),
        Kaynak("diger", (), OTOMATIK, None, "Kayıtta olmayan site; yalnızca --url veya kullanıcı girdisi."),
    ]
}


CANLI_DENEME_TARIHI = "2026-12-19"


def kaynak_bul(ad_veya_url: str) -> Kaynak:
    """Ad veya URL'den kaynağı bulur; bulunamazsa 'diger' döner."""
    if ad_veya_url in KAYNAKLAR:
        return KAYNAKLAR[ad_veya_url]
    host = (urlparse(ad_veya_url).hostname or "").lower()
    for k in KAYNAKLAR.values():
        if any(host == a or host.endswith("." + a) for a in k.alan_adlari):
            return k
    return KAYNAKLAR["diger"]
