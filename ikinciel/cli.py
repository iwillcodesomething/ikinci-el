"""Komut satırı: python -m ikinciel <komut>"""

import argparse
import json
import os
import sys
from urllib.parse import unquote
from typing import List, Optional

from . import eklenti
from .ayristir import metin_ayristir
from .cek import Cekici, EngelHatasi
from .depo import Depo
from .foto import FotoHatasi, dhash, ozet_metin, pillow_var
from .kaynaklar import CANLI_DENEME_TARIHI, KAYNAKLAR, KULLANICI, kaynak_bul
from .normalize import normalize
from .rapor import analiz, incele, incele_markdown, markdown


def _kaydet(depo: Depo, hamlar, kaynak: str, html_dizini: str = None) -> dict:
    """Ham ilanları kaydeder. Kayıtlı HTML'in yanındaki yerel fotoğrafların özetini çıkarır (K-18)."""
    sayac = {"yeni": 0, "fiyat_degisti": 0, "ayni": 0, "atlandi": 0, "idler": []}
    for h in hamlar:
        n = normalize(h, kaynak)
        if n is None:
            sayac["atlandi"] += 1
            continue
        sayac[depo.kaydet(n)] += 1
        sayac["idler"].append(n["id"])
        if html_dizini and pillow_var():
            for g in n["gorseller"]:
                if g.startswith(("http:", "https:", "data:")):
                    continue
                yol = os.path.normpath(os.path.join(html_dizini, unquote(g)))
                if os.path.isfile(yol):
                    try:
                        depo.foto_ekle(n["id"], ozet_metin(dhash(yol)))
                    except FotoHatasi:
                        pass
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
        if a.kaynak:
            adlar = a.kaynak.split(",")
        else:
            adlar = [k.ad for k in KAYNAKLAR.values() if k.arama_sablonu and k.canli != "engelli"]
            atlanan = [k.ad for k in KAYNAKLAR.values() if k.arama_sablonu and k.canli == "engelli"]
            if atlanan:
                print(f"Atlandı (canlı denemede siteler isteği reddetti): {', '.join(atlanan)}. "
                      f"Denemek için --kaynak ile seçin; olmazsa sayfayı kaydedip 'ekle' ile verin.")
        for ad in adlar:
            k = KAYNAKLAR.get(ad.strip())
            if not k:
                print(f"Bilinmeyen kaynak: {ad}", file=sys.stderr)
                continue
            if k.erisim == KULLANICI or not k.arama_sablonu:
                print(f"{k.ad}: otomatik toplanmaz. {k.not_}")
                continue
            url = k.arama_url(a.sorgu)
            if not url:
                print(f"{k.ad}: bu sorgu için adres kurulamadı. {k.not_}")
                continue
            hedefler.append((k.ad, url))
    engelli = 0
    for ad, url in hedefler:
        try:
            html = cekici.getir(url)
        except EngelHatasi as e:
            engelli += 1
            print(f"{ad}: ENGEL: {e}")
            continue
        print(_ozet(ad, _kaydet(depo, eklenti.ayristir(ad, html, url), ad)))
    depo.kapat()
    return 3 if hedefler and engelli == len(hedefler) else 0


def _girdileri_kaydet(depo: Depo, a) -> List[str]:
    girdiler = list(a.dosya or [])
    if a.metin:
        girdiler.append("-")
    if not girdiler:
        print("Dosya veya --metin gerekli.", file=sys.stderr)
        return None
    idler = []
    for g in girdiler:
        if g == "-":
            icerik = sys.stdin.read()
        else:
            with open(g, encoding="utf-8", errors="replace") as f:
                icerik = f.read()
        kaynak = a.kaynak or (kaynak_bul(a.url).ad if a.url else "diger")
        dizin = None
        if "<html" in icerik[:5000].lower() or "<script" in icerik[:20000].lower():
            hamlar = eklenti.ayristir(kaynak, icerik, a.url or "")
            dizin = os.path.dirname(os.path.abspath(g)) if g != "-" else None
        else:
            hamlar = metin_ayristir(icerik)
        sayac = _kaydet(depo, hamlar, kaynak, dizin)
        idler += sayac["idler"]
        print(_ozet(kaynak if g == "-" else f"{kaynak} ({g})", sayac))
    return idler


def komut_ekle(a) -> int:
    depo = Depo(a.db)
    idler = _girdileri_kaydet(depo, a)
    depo.kapat()
    return 2 if idler is None else 0


def komut_incele(a) -> int:
    depo = Depo(a.db)
    idler = _girdileri_kaydet(depo, a)
    if idler is None:
        depo.kapat()
        return 2
    tum = depo.ilanlar()
    fotolar = depo.foto_ozetleri()
    depo.kapat()
    harita = {i["id"]: i for i in tum}
    sonuclar = [incele(harita[i], tum, fotolar) for i in dict.fromkeys(idler) if i in harita]
    if not sonuclar:
        print("İlan okunamadı: başlık ve fiyat bulunamadı.")
        return 1
    if a.json:
        print(json.dumps(sonuclar, ensure_ascii=False, indent=2))
    else:
        print("\n\n".join(incele_markdown(x) for x in sonuclar))
    return 0


def komut_foto(a) -> int:
    depo = Depo(a.db)
    if a.ilan_id not in {i["id"] for i in depo.ilanlar()}:
        print(f"İlan bulunamadı: {a.ilan_id}", file=sys.stderr)
        depo.kapat()
        return 2
    kod = 0
    for yol in a.dosyalar:
        try:
            depo.foto_ekle(a.ilan_id, ozet_metin(dhash(yol)))
            print(f"{yol}: özet eklendi")
        except FotoHatasi as e:
            print(f"{yol}: {e}", file=sys.stderr)
            kod = 1
    depo.kapat()
    return kod


def komut_rapor(a) -> int:
    depo = Depo(a.db)
    ilanlar = depo.ilanlar()
    gecmis = {i["id"]: depo.gecmis(i["id"]) for i in ilanlar}
    fotolar = depo.foto_ozetleri()
    depo.kapat()
    sonuc = analiz(ilanlar, a.sorgu, gecmis, fotolar)
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        print(markdown(sonuc, a.en_fazla))
    return 0


def komut_en_iyi(a) -> int:
    from .teklif import degerlendir as teklif_degerlendir, ozet_markdown
    depo = Depo(a.db)
    ilanlar = depo.ilanlar()
    depo.kapat()
    sonuc = teklif_degerlendir(ilanlar, a.sorgu)
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        print(ozet_markdown(sonuc, a.en_fazla))
    return 0


def komut_yeniden_puanla(a) -> int:
    from . import aktarim
    from .teklif import ozet_markdown
    with open(a.dosya, encoding="utf-8") as f:
        sonuc = aktarim.yeniden_puanla(json.load(f))
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
        return 0
    print(f"Motor: dosyadaki {sonuc['eski_motor']} → güncel {sonuc['yeni_motor']}")
    if sonuc["farklar"]:
        print(f"Puanı değişen {len(sonuc['farklar'])} ilan:")
        for f in sonuc["farklar"]:
            print(f"- {f['baslik']} ({f['fiyat']:.0f} TL): {f['eski']} → {f['yeni']}")
    else:
        print("Puanı değişen ilan yok.")
    print()
    print(ozet_markdown(sonuc["sonuc"]))
    return 0


def komut_disa_aktar(a) -> int:
    from . import aktarim
    depo = Depo(a.db)
    ilanlar = depo.ilanlar()
    depo.kapat()
    veri = aktarim.disa_aktar(ilanlar, a.sorgu)
    with open(a.cikti + ".json", "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    with open(a.cikti + ".csv", "w", encoding="utf-8", newline="") as f:
        f.write(aktarim.csv_metni(veri))
    print(f"{a.cikti}.json ve {a.cikti}.csv yazıldı ({len(veri['kayitlar'])} kayıt).")
    return 0


def komut_kaynaklar(a) -> int:
    for k in KAYNAKLAR.values():
        yol = "yalnızca kullanıcı girdisi" if k.erisim == KULLANICI else "otomatik + kullanıcı girdisi"
        if k.canli == "calisiyor":
            yol += f" (canlı denemede çalıştı, {CANLI_DENEME_TARIHI})"
        elif k.canli == "engelli":
            yol += f" (canlı denemede site isteği reddetti, {CANLI_DENEME_TARIHI}; çoğunlukla kayıtlı sayfa gerekir)"
        ek = f" [eklenti: {os.path.basename(eklenti.YUKLU[k.ad].dosya)}]" if k.ad in eklenti.YUKLU else ""
        print(f"- {k.ad}: {yol}. {k.not_}{ek}")
    return 0


def komut_kaynak_test(a) -> int:
    with open(a.dosya, encoding="utf-8", errors="replace") as f:
        html = f.read()
    sonuc = eklenti.saglik(a.kaynak, html, a.url or "")
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        print(f"{sonuc['kaynak']}: {sonuc['durum']}. {sonuc['gecerli']}/{sonuc['ham']} ilan geçerli"
              f"{' (eklenti ayrıştırıcısı)' if sonuc['kanca'] else ' (genel ayrıştırıcı)'}.")
        for alan, oran in sonuc["kapsam"].items():
            print(f"  - {alan}: %{round(oran * 100)}")
    return 0 if sonuc["gecerli"] else 1


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="ikinciel", description="İkinci el ilan toplama ve analiz")
    p.add_argument("--db", default=None, help="SQLite yolu (varsayılan ~/.ikinciel/ilanlar.db)")
    p.add_argument("--eklenti-dizini", default=os.environ.get("IKINCIEL_EKLENTI_DIZINI"),
                   help="Eklenti .py dosyalarının dizini (varsayılan: IKINCIEL_EKLENTI_DIZINI, yoksa yüklenmez)")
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

    s = alt.add_parser("incele", help="Tek ilanı ekler, piyasayla karşılaştırır ve şüphe işaretlerini verir")
    s.add_argument("dosya", nargs="*")
    s.add_argument("--metin", action="store_true", help="Metni stdin'den oku")
    s.add_argument("--kaynak")
    s.add_argument("--url")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_incele)

    s = alt.add_parser("foto", help="Yerel fotoğrafların algısal özetini bir ilana ekler (Pillow gerekir)")
    s.add_argument("ilan_id")
    s.add_argument("dosyalar", nargs="+")
    s.set_defaults(f=komut_foto)

    s = alt.add_parser("rapor", help="Sorguya göre fiyat raporu")
    s.add_argument("sorgu")
    s.add_argument("--json", action="store_true")
    s.add_argument("--en-fazla", type=int, default=10)
    s.set_defaults(f=komut_rapor)

    s = alt.add_parser("en-iyi", help="Sorguya uyan ilanları puanlar, en iyi teklifi gerekçesiyle verir")
    s.add_argument("sorgu")
    s.add_argument("--json", action="store_true")
    s.add_argument("--en-fazla", type=int, default=10)
    s.set_defaults(f=komut_en_iyi)

    s = alt.add_parser("yeniden-puanla", help="Uygulamadan dışa aktarılan JSON'u güncel motorla yeniden puanlar")
    s.add_argument("dosya")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_yeniden_puanla)

    s = alt.add_parser("disa-aktar", help="Sorgunun puanlı sonucunu JSON + CSV olarak yazar")
    s.add_argument("sorgu")
    s.add_argument("--cikti", default="ikinci-el-sonuc")
    s.set_defaults(f=komut_disa_aktar)

    s = alt.add_parser("kaynaklar", help="Kaynakları ve erişim yollarını listeler")
    s.set_defaults(f=komut_kaynaklar)

    s = alt.add_parser("kaynak-test", help="Kayıtlı bir sayfanın kaynakla ne kadar iyi okunduğunu ölçer")
    s.add_argument("dosya")
    s.add_argument("--kaynak", required=True)
    s.add_argument("--url")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_kaynak_test)

    a = p.parse_args(argv)
    for hata in eklenti.yukle_dizin(a.eklenti_dizini):
        print(f"Eklenti atlandı: {hata}", file=sys.stderr)
    return a.f(a)
