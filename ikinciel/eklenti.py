"""V4 eklenti arayüzü (K-20).

Eklenti, tek bir .py dosyasıdır ve şunları tanımlar:

    from ikinciel.kaynaklar import Kaynak, OTOMATIK, KULLANICI
    KAYNAK = Kaynak("ornek", ("ornek.com",), OTOMATIK, "https://ornek.com/ara?q={q}", "Kısa not")

    def ayristir(html: str, url: str) -> list:   # isteğe bağlı
        ...  # ham ilan sözlükleri: baslik, fiyat_ham, para_birimi, aciklama, url, gorseller, durum_ham, konum

Kurallar:
- Eklenti ağ isteği yapmaz; istekleri her zaman cek.Cekici yapar (robots.txt, hız sınırı, engel tespiti).
- Eklenti, yerleşik bir kaynağın adını veya alan adını ele geçiremez; yalnızca kullanıcı girdisine
  açık yerleşik kaynaklar (sahibinden, arabam, facebook) eklentiyle otomatiğe çevrilemez.
- Eklentiler yalnızca kullanıcının açıkça verdiği dizinden yüklenir: --eklenti-dizini veya
  IKINCIEL_EKLENTI_DIZINI. Varsayılan olarak hiçbir dış kod çalışmaz.
"""

import importlib.util
import os
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from .ayristir import HamIlan, html_ayristir
from .kaynaklar import KAYNAKLAR, Kaynak

AyristirKancasi = Callable[[str, str], List[HamIlan]]


class EklentiHatasi(Exception):
    pass


@dataclass
class Eklenti:
    kaynak: Kaynak
    ayristir: Optional[AyristirKancasi]
    dosya: str


YUKLU: Dict[str, Eklenti] = {}
_YERLESIK = dict(KAYNAKLAR)  # eklentilerden önceki hâl


def _cakisma(k: Kaynak) -> Optional[str]:
    if k.ad in _YERLESIK:
        return f"'{k.ad}' adı yerleşik bir kaynağa ait"
    for y in _YERLESIK.values():
        ortak = set(y.alan_adlari) & set(k.alan_adlari)
        if ortak:
            return f"{', '.join(sorted(ortak))} alan adı yerleşik '{y.ad}' kaynağına ait"
    for e in YUKLU.values():
        if e.kaynak.ad == k.ad or set(e.kaynak.alan_adlari) & set(k.alan_adlari):
            return f"'{e.dosya}' eklentisiyle çakışıyor"
    return None


def yukle_dosya(yol: str) -> Eklenti:
    ad = "ikinciel_eklenti_" + os.path.splitext(os.path.basename(yol))[0]
    spec = importlib.util.spec_from_file_location(ad, yol)
    if spec is None or spec.loader is None:
        raise EklentiHatasi(f"{yol}: yüklenemedi")
    modul = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(modul)
    except Exception as e:  # eklenti hatası skill'i durdurmasın
        raise EklentiHatasi(f"{yol}: {type(e).__name__}: {e}") from e
    k = getattr(modul, "KAYNAK", None)
    if not isinstance(k, Kaynak):
        raise EklentiHatasi(f"{yol}: KAYNAK = Kaynak(...) tanımı yok")
    if not k.alan_adlari:
        raise EklentiHatasi(f"{yol}: en az bir alan adı gerekli")
    if k.arama_sablonu and "{q}" not in k.arama_sablonu:
        raise EklentiHatasi(f"{yol}: arama şablonu {{q}} içermeli")
    neden = _cakisma(k)
    if neden:
        raise EklentiHatasi(f"{yol}: {neden}")
    kanca = getattr(modul, "ayristir", None)
    if kanca is not None and not callable(kanca):
        raise EklentiHatasi(f"{yol}: ayristir bir fonksiyon olmalı")
    e = Eklenti(k, kanca, yol)
    YUKLU[k.ad] = e
    KAYNAKLAR[k.ad] = k
    return e


def yukle_dizin(dizin: Optional[str]) -> List[str]:
    """Dizindeki eklentileri yükler; hata mesajlarını döner (yüklenebilenler yüklenir)."""
    hatalar = []
    if not dizin:
        return hatalar
    if not os.path.isdir(dizin):
        return [f"Eklenti dizini yok: {dizin}"]
    for ad in sorted(os.listdir(dizin)):
        if ad.endswith(".py") and not ad.startswith("_"):
            try:
                yukle_dosya(os.path.join(dizin, ad))
            except EklentiHatasi as e:
                hatalar.append(str(e))
    return hatalar


def sifirla() -> None:
    """Testler için: yalnızca yerleşik kaynaklara dön."""
    YUKLU.clear()
    KAYNAKLAR.clear()
    KAYNAKLAR.update(_YERLESIK)


def ayristir(kaynak_ad: str, html: str, url: str = "") -> List[HamIlan]:
    """Kaynağın kancası varsa önce onu, sonuç boşsa genel ayrıştırıcıyı kullanır."""
    e = YUKLU.get(kaynak_ad)
    if e and e.ayristir:
        try:
            sonuc = [h for h in (e.ayristir(html, url) or []) if isinstance(h, dict)]
        except Exception:
            sonuc = []
        if sonuc:
            return sonuc
    return html_ayristir(html, url)


def saglik(kaynak_ad: str, html: str, url: str = "") -> Dict:
    """Kayıtlı bir sayfanın bu kaynakla ne kadar iyi okunduğunu ölçer."""
    from .normalize import normalize

    hamlar = ayristir(kaynak_ad, html, url)
    ilanlar = [n for n in (normalize(h, kaynak_ad) for h in hamlar) if n]
    alanlar = ("model", "hafiza_gb", "durum", "konum", "url", "gorseller", "aciklama")
    kapsam = {a: (round(sum(1 for i in ilanlar if i.get(a)) / len(ilanlar), 2) if ilanlar else 0.0) for a in alanlar}
    return {"kaynak": kaynak_ad, "ham": len(hamlar), "gecerli": len(ilanlar),
            "kanca": bool(YUKLU.get(kaynak_ad) and YUKLU[kaynak_ad].ayristir),
            "kapsam": kapsam, "durum": "sağlıklı" if ilanlar else "okunamadı"}
