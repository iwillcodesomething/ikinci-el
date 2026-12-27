"""Aramada yazan durum sözcükleri (K-90): "sony a7 iii düşük shutter", "dji osmo pocket 3 kutulu".

Durum sözcüğü model adının parçası değildir ve ilanı elemez. Aramadan ayrılır, her ilanda ayrıca denetlenir:
- Özelliği yazan uygun ilan varsa öneri onların en iyisidir.
- Hiçbirinde yazmıyorsa ürünün olağan önerisi verilir ve eşleşmeyen özellik söylenir.
"""

import re
from functools import lru_cache
from typing import Dict, List, Tuple

from .normalize import katla

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
DUSUK_CEKIM = 20_000  # "düşük shutter": 200 bin ömürlü gövdenin %10'u; ilanlardaki "düşük shutter" yazımı da sayılır
_YOK = r"(?!\W{0,3}(?:yok|degil|bitti|bitmis|sona erdi|kalmadi|kayip))"

# ad → (aramadaki yazım, ilandaki kanıt)
OZELLIKLER = {
    "düşük shutter": (r"(?:dusuk|az) (?:shutter|shuter|deklansor|cekim)(?:li| sayili)?|(?:shutter|cekim)i? (?:dusuk|az)",
                      r"(?:dusuk|az) (?:shutter|shuter|deklansor|cekim)"),
    "çiziksiz": (r"ciziksiz|cizik siz|cizgisiz|hatasiz|kusursuz|sorunsuz|tertemiz",
                 r"ciziksiz|cizik\w* yok|hatasiz|kusursuz|sorunsuz|tertemiz|cok temiz|sifir (?:gibi|ayarinda)|sifirdan farksiz|10/10"),
    "sıfır ayarında": (r"sifir (?:ayarinda|gibi)|sifirdan farksiz|yeni gibi|az kullanilmis",
                       r"sifir (?:gibi|ayarinda|sayilir)|0 (?:gibi|ayarinda)|sifirdan farksiz|yeni gibi|(?:cok )?az kullanil\w*|tertemiz"),
    "sıfır": (r"sifir(?: kapali kutu)?|kapali kutu",
              r"sifir(?! ?(?:gibi|ayar(?:in)?da|sayilir|niyetine|tadinda)|dan)|kapali kutu|kutusu acilmamis|acilmamis"),
    "kutulu": (r"(?:full |tam )?kutulu|kutusuyla|full kutu|kutusu ile", r"kutulu|kutusu (?:var|mevcut|ile|duruyor)|kutusuyla|(?:full|tam) kutu"),
    "faturalı": (r"faturali", r"faturali|fatura(?:si)? (?:var|mevcut|ile)|e-?fatura"),
    "garantili": (r"garantili|garantisi (?:var|devam eden|suren)", r"garanti(?:li|si|)\b" + _YOK),
    "takaslı": (r"takasli|takas olur", r"takasli|takas (?:olur|olabilir|yapilir|imkani|evet)"),
}
_AYIR = {ad: re.compile(rf"(?<![a-z0-9])(?:{d[0]})(?![a-z0-9])") for ad, d in OZELLIKLER.items()}
_KANIT = {ad: re.compile(rf"(?<![a-z0-9])(?:{d[1]})") for ad, d in OZELLIKLER.items()}
_OLUMSUZ = re.compile(r"garantisiz|faturasiz|kutusuz|takas(?:a kapali| yok| olmaz)|garanti(?:si)?\W+(?:yok|bitti|bitmis)")


def _k(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


@lru_cache(maxsize=2_000)
def ozellik_ayir(sorgu: str) -> Tuple[Tuple[str, ...], str]:
    """("dji osmo pocket 3 kutulu") → (("kutulu",), "dji osmo pocket 3"). Yalnızca belirli bir model aranıyorsa ayrılır;
    "kutulu lego" gibi tür aramaları eski yoldan gider."""
    from .tur import marka, marka_sorgusu_mu, tur_sorgusu_mu
    from .yazilis import model_kodu_var
    s = _k(sorgu)
    if len(s) != len(sorgu or "") or tur_sorgusu_mu(sorgu or ""):
        return (), sorgu
    adlar, kalan = [], sorgu
    for ad, d in _AYIR.items():
        m = d.search(_k(kalan))
        if m:
            adlar.append(ad)
            kalan = re.sub(r"\s+", " ", kalan[:m.start()] + " " + kalan[m.end():]).strip(" -,/")
    # Belirli bir ürün kalmalı: model kodu ("a7 iii") ya da marka + seri adı ("volta vsm"); "garantili volta" marka aramasıdır
    if not adlar or not (model_kodu_var(_k(kalan)) or
                         (marka(_k(kalan)) and not marka_sorgusu_mu(kalan) and not tur_sorgusu_mu(kalan))):
        return (), sorgu
    return tuple(adlar), kalan


def ilan_ozellikleri(ilan: Dict, aranan: Tuple[str, ...]) -> List[str]:
    """Aranan özelliklerden ilanın başlığında ya da açıklamasında yazanlar."""
    from .teklif import shutter_sayilari
    metin = _k(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
    out = []
    for ad in aranan:
        var = any(not _OLUMSUZ.match(metin, m.start()) for m in _KANIT[ad].finditer(metin))
        if ad == "düşük shutter":
            sayilar = shutter_sayilari(metin)
            var = max(sayilar) <= DUSUK_CEKIM if sayilar else var
        if ad == "sıfır":
            # Açıklamada "sıfır kutulu almıştım" geçen kullanılmış ürün sıfır değildir: başlık ya da motorun okuduğu durum
            var = ilan.get("durum") == "sifir" or bool(_KANIT[ad].search(_k(ilan.get("baslik") or "")))
        if var:
            out.append(ad)
    return out
