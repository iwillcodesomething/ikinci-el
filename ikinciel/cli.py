"""Komut satırı: python -m ikinciel <komut>"""

import argparse
import json
import sys
from typing import List, Optional

from .ayristir import html_ayristir, metin_ayristir
from .cek import Cekici, EngelHatasi
from .depo import Depo
from .kaynaklar import KAYNAKLAR, KULLANICI, kaynak_bul
from .normalize import normalize
from .rapor import analiz, markdown


def _kaydet(depo: Depo, hamlar, kaynak: str) -> dict:
    sayac = {"yeni": 0, "fiyat_degisti": 0, "ayni": 0, "atlandi": 0}
    for h in hamlar:
        n = normalize(h, kaynak)
        if n is None:
            sayac["atlandi"] += 1
            continue
        sayac[depo.kaydet(n)] += 1
    return sayac


def _ozet(kaynak: str, sayac: dict) -> str:
    return (f"{kaynak}: {sayac['yeni']} yeni, {sayac['fiyat_degisti']} fiyatı değişen, "
            f"{sayac['ayni']} değişmeyen, {sayac['atlandi']} okunamayan ilan")


def komut_ara(a) -> int:
    depo, cekici = Depo(a.db), Cekici(onbellek_dizini=a.onbellek)
    hedefler = []
    if a.url:
        hedefler = [(kaynak_bul(u).ad, u) for u in a.url]
    else:
        if not a.sorgu:
            print("Sorgu veya --url gerekli.", file=sys.stderr)
            return 2
        adlar = a.kaynak.split(",") if a.kaynak else [k.ad for k in KAYNAKLAR.values() if k.arama_sablonu]
        for ad in adlar:
            k = KAYNAKLAR.get(ad.strip())
            if not k:
                print(f"Bilinmeyen kaynak: {ad}", file=sys.stderr)
                continue
            if k.erisim == KULLANICI or not k.arama_sablonu:
                print(f"{k.ad}: otomatik toplanmaz. {k.not_}")
                continue
            hedefler.append((k.ad, k.arama_url(a.sorgu)))
    engelli = 0
    for ad, url in hedefler:
        try:
            html = cekici.getir(url)
        except EngelHatasi as e:
            engelli += 1
            print(f"{ad}: ENGEL: {e}")
            continue
        print(_ozet(ad, _kaydet(depo, html_ayristir(html, url), ad)))
    depo.kapat()
    return 3 if hedefler and engelli == len(hedefler) else 0


def komut_ekle(a) -> int:
    depo = Depo(a.db)
    girdiler = list(a.dosya or [])
    if a.metin:
        girdiler.append("-")
    if not girdiler:
        print("Dosya veya --metin - gerekli.", file=sys.stderr)
        return 2
    for g in girdiler:
        if g == "-":
            icerik = sys.stdin.read()
        else:
            with open(g, encoding="utf-8", errors="replace") as f:
                icerik = f.read()
        kaynak = a.kaynak or "diger"
        if "<html" in icerik[:5000].lower() or "<script" in icerik[:20000].lower():
            hamlar = html_ayristir(icerik, a.url or "")
            if not a.kaynak and a.url:
                kaynak = kaynak_bul(a.url).ad
        else:
            hamlar = metin_ayristir(icerik)
        print(_ozet(kaynak if g == "-" else f"{kaynak} ({g})", _kaydet(depo, hamlar, kaynak)))
    depo.kapat()
    return 0


def komut_rapor(a) -> int:
    depo = Depo(a.db)
    ilanlar = depo.ilanlar()
    gecmis = {i["id"]: depo.gecmis(i["id"]) for i in ilanlar}
    depo.kapat()
    sonuc = analiz(ilanlar, a.sorgu, gecmis)
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        print(markdown(sonuc, a.en_fazla))
    return 0


def komut_kaynaklar(a) -> int:
    for k in KAYNAKLAR.values():
        yol = "yalnızca kullanıcı girdisi" if k.erisim == KULLANICI else "otomatik + kullanıcı girdisi"
        print(f"- {k.ad}: {yol}. {k.not_}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="ikinciel", description="İkinci el ilan toplama ve analiz")
    p.add_argument("--db", default=None, help="SQLite yolu (varsayılan ~/.ikinciel/ilanlar.db)")
    alt = p.add_subparsers(dest="komut", required=True)

    s = alt.add_parser("ara", help="Otomatik izinli kaynaklarda arama sayfasını çeker")
    s.add_argument("sorgu", nargs="?")
    s.add_argument("--kaynak", help="Virgülle ayrılmış kaynak adları")
    s.add_argument("--url", action="append", help="Tarayıcıdaki arama adresi (birden çok verilebilir)")
    s.add_argument("--onbellek", default=None, help="Önbellek dizini")
    s.set_defaults(f=komut_ara)

    s = alt.add_parser("ekle", help="Kayıtlı HTML sayfası veya yapıştırılan metni ekler")
    s.add_argument("dosya", nargs="*")
    s.add_argument("--metin", action="store_true", help="Metni stdin'den oku")
    s.add_argument("--kaynak", help="Kaynak adı (sahibinden, arabam, facebook, ...)")
    s.add_argument("--url", help="Kayıtlı sayfanın asıl adresi")
    s.set_defaults(f=komut_ekle)

    s = alt.add_parser("rapor", help="Sorguya göre fiyat raporu")
    s.add_argument("sorgu")
    s.add_argument("--json", action="store_true")
    s.add_argument("--en-fazla", type=int, default=10)
    s.set_defaults(f=komut_rapor)

    s = alt.add_parser("kaynaklar", help="Kaynakları ve erişim yollarını listeler")
    s.set_defaults(f=komut_kaynaklar)

    a = p.parse_args(argv)
    return a.f(a)
