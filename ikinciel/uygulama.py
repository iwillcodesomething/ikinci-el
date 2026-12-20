"""Android uygulamasının Python köprüsü (K-28).

Kotlin tarafı yalnızca bu modülün işlevlerini çağırır; analiz motoru skill'le aynıdır.
Her işlev kullanıcıya gösterilecek basit HTML döndürür (TextView için).
"""

import html as _html
import json
import os
import re
from typing import Dict, List

from . import eklenti
from .ayristir import FIYAT_DESENI, metin_ayristir
from .cek import Cekici, EngelHatasi
from .cli import _kaydet
from .depo import Depo
from .kaynaklar import KAYNAKLAR, KULLANICI, kaynak_bul
from .rapor import analiz, incele, incele_markdown, markdown
from .sayfa import kartlar, satici_temizle

_AYAR = {"db": None, "onbellek": None}
URL_DESENI = re.compile(r"https?://[^\s<>\"']+")

KAYNAK_SECENEKLERI = ["otomatik"] + [k for k in KAYNAKLAR if k != "diger"] + ["diger"]


def baslat(veri_dizini: str) -> str:
    os.makedirs(veri_dizini, exist_ok=True)
    _AYAR["db"] = os.path.join(veri_dizini, "ilanlar.db")
    _AYAR["onbellek"] = os.path.join(veri_dizini, "onbellek")
    return _AYAR["db"]


def _depo() -> Depo:
    if not _AYAR["db"]:
        raise RuntimeError("baslat() çağrılmadı")
    return Depo(_AYAR["db"])


# --- basit Markdown → HTML (TextView için) ---
def md_html(md: str) -> str:
    out = []
    for satir in md.splitlines():
        s = _html.escape(satir)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"`(.+?)`", r"<tt>\1</tt>", s)
        if s.startswith("# "):
            out.append(f"<h3>{s[2:]}</h3>")
        elif s.startswith("## "):
            out.append(f"<h4>{s[3:]}</h4>")
        elif re.match(r"^\s+- ", s):
            out.append("&nbsp;&nbsp;&nbsp;◦ " + s.strip()[2:] + "<br>")
        elif s.startswith("- "):
            out.append("• " + s[2:] + "<br>")
        elif s.strip():
            out.append(s + "<br>")
        else:
            out.append("<br>")
    return "".join(out)


def _mesaj(metin: str) -> str:
    return md_html(metin)


def paylasim_coz(metin: str) -> Dict:
    """Paylaşılan metinden bağlantıyı, kaynağı ve fiyat olup olmadığını çıkarır."""
    metin = metin or ""
    m = URL_DESENI.search(metin)
    url = m.group(0).rstrip(".,;)") if m else None
    kalan = (metin[:m.start()] + metin[m.end():]).strip() if m else metin.strip()
    return {
        "url": url,
        "kaynak": kaynak_bul(url).ad if url else None,
        "metin": kalan,
        "fiyat_var": bool(FIYAT_DESENI.search(kalan)),
    }


def _kaynak(secim: str, cozum: Dict) -> str:
    if secim and secim != "otomatik":
        return secim
    return cozum.get("kaynak") or "diger"


def _kaydet_ve_incele(hamlar: List[Dict], kaynak: str) -> str:
    depo = _depo()
    try:
        sayac = _kaydet(depo, hamlar, kaynak)
        tum = depo.ilanlar()
        fotolar = depo.foto_ozetleri()
    finally:
        depo.kapat()
    harita = {i["id"]: i for i in tum}
    sonuclar = [incele(harita[i], tum, fotolar) for i in dict.fromkeys(sayac["idler"]) if i in harita]
    if not sonuclar:
        return _mesaj("İlan okunamadı: başlık ve fiyat bulunamadı. Başlığı, fiyatı ve açıklamayı birlikte yapıştırın.")
    return md_html("\n\n".join(incele_markdown(s) for s in sonuclar))


def incele_girdi(metin: str, kaynak_secimi: str = "otomatik") -> str:
    """Paylaşılan veya yapıştırılan ilanı inceler."""
    c = paylasim_coz(metin)
    kaynak = _kaynak(kaynak_secimi, c)
    if c["fiyat_var"]:
        tek = not re.search(r"^\s*-{3,}\s*$", c["metin"], re.M)
        hamlar = metin_ayristir(c["metin"], tek_ilan=tek)
        for h in hamlar:
            h["url"] = h.get("url") or c["url"]
        return _kaydet_ve_incele(hamlar, kaynak)
    if c["url"]:
        k = kaynak_bul(c["url"])
        if k.erisim == KULLANICI or k.canli == "engelli":
            return _mesaj(
                f"**{k.ad}** bağlantısı tek başına okunamıyor. İki yol var:\n"
                f"- Ana ekrandaki **{k.ad if k.ad in ('letgo', 'sahibinden') else 'Tarayıcı'}** düğmesiyle sayfayı uygulamada açıp **Bu ilanı incele**'ye basın.\n"
                f"- Ya da ilandaki başlık, fiyat ve açıklamayı kopyalayıp buraya yapıştırın.")
        try:
            sayfa = Cekici(onbellek_dizini=_AYAR["onbellek"]).getir(c["url"])
        except EngelHatasi as e:
            return _mesaj(f"{k.ad}: {e}")
        return _kaydet_ve_incele(eklenti.ayristir(k.ad, satici_temizle(sayfa), c["url"]), k.ad)
    return _mesaj("Metinde fiyat veya bağlantı bulunamadı. İlanın başlığını, fiyatını ve açıklamasını yapıştırın.")


def ekle_girdi(metin: str, kaynak_secimi: str = "otomatik") -> str:
    """Bir veya birden çok ilanı (--- ile ayrılmış) listeye ekler."""
    c = paylasim_coz(metin)
    hamlar = metin_ayristir(metin)
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, _kaynak(kaynak_secimi, c))
    finally:
        depo.kapat()
    return _mesaj(f"{s['yeni']} yeni, {s['fiyat_degisti']} fiyatı değişen, {s['ayni']} değişmeyen ilan kaydedildi; "
                  f"{s['atlandi']} parça okunamadı (fiyat yok).")


def rapor(sorgu: str) -> str:
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        gecmis = {i["id"]: depo.gecmis(i["id"]) for i in ilanlar}
        fotolar = depo.foto_ozetleri()
    finally:
        depo.kapat()
    return md_html(markdown(analiz(ilanlar, sorgu, gecmis, fotolar)))


def getmobil_ara(sorgu: str) -> str:
    url = KAYNAKLAR["getmobil"].arama_url(sorgu)
    if not url:
        return _mesaj("Getmobil yalnızca telefonlarda çalışır; sorguya marka ve model yazın (ör. **iphone 13 128gb**).")
    try:
        sayfa = Cekici(onbellek_dizini=_AYAR["onbellek"]).getir(url)
    except EngelHatasi as e:
        return _mesaj(f"Getmobil: {e}")
    depo = _depo()
    try:
        s = _kaydet(depo, eklenti.ayristir("getmobil", sayfa, url), "getmobil")
    finally:
        depo.kapat()
    ozet = f"Getmobil: {s['yeni']} yeni, {s['fiyat_degisti']} fiyatı değişen, {s['ayni']} değişmeyen ilan.\n\n"
    return md_html(ozet) + rapor(sorgu)


# --- uygulama içi tarayıcı (K-29): yalnızca kullanıcının açtığı sayfa ---
def _html_coz(sayfa_html: str) -> str:
    """WebView evaluateJavascript sonucu JSON dizgesi olarak gelir; düz HTML de kabul edilir."""
    if sayfa_html.startswith('"'):
        try:
            return json.loads(sayfa_html)
        except ValueError:
            pass
    return sayfa_html


def sayfa_incele(sayfa_html: str, url: str) -> str:
    """Kullanıcının açtığı tek ilan sayfasını inceler."""
    k = kaynak_bul(url)
    temiz = satici_temizle(_html_coz(sayfa_html))
    hamlar = eklenti.ayristir(k.ad, temiz, url)[:1]
    for h in hamlar:  # "Başlık - sahibinden.com" gibi site ekini at
        h["baslik"] = re.sub(r"\s+[-|–]\s+[\w.-]+\.(com|net|org)(\.tr)?\s*$", "", str(h.get("baslik") or ""))
        h["url"] = h.get("url") or url
    if not hamlar:
        return _mesaj("Bu sayfada ilan bulunamadı. Bir ilanın kendi sayfasını açıp tekrar deneyin.")
    return _kaydet_ve_incele(hamlar, k.ad)


def sayfa_toplu_ekle(sayfa_html: str, url: str) -> str:
    """Kullanıcının açtığı arama sonuç sayfasındaki ilanları listeye ekler (yalnızca o sayfa)."""
    k = kaynak_bul(url)
    hamlar = kartlar(_html_coz(sayfa_html), url)
    if len(hamlar) < 2:
        return _mesaj("Bu sayfada ilan listesi bulunamadı. Arama sonuçları sayfasını açıp tekrar deneyin; "
                      "tek ilan için **Bu ilanı incele**'yi kullanın.")
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, k.ad)
    finally:
        depo.kapat()
    return _mesaj(f"{k.ad}: bu sayfadan {len(hamlar)} ilan okundu; {s['yeni']} yeni, {s['fiyat_degisti']} fiyatı değişen, "
                  f"{s['ayni']} değişmeyen. Fiyat raporu için ana ekranda modeli yazıp **Fiyat raporu**'na basın.")


def ilan_sayisi() -> int:
    depo = _depo()
    try:
        return len(depo.ilanlar())
    finally:
        depo.kapat()
