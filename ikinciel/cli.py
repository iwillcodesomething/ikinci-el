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


# ---------------- Uygulamayla eşit komutlar (V12, K-72) ----------------
def _uygulama(a):
    """Uygulamanın motorunu CLI veritabanıyla başlatır: kriterler, fiyat hafızası, eğilim, favoriler, izlemeler
    ve sıfır fiyat önbelleği veritabanının yanındaki klasörde tutulur (uygulamadaki dosyalarla aynı)."""
    from . import uygulama
    db = os.path.abspath(a.db or os.path.expanduser("~/.ikinciel/ilanlar.db"))
    uygulama.baslat(os.path.dirname(db), db)
    return uygulama


def _tl(x) -> str:
    from .teklif import tl_bicim
    return tl_bicim(x) if x is not None else "—"


def paket_markdown(p: dict, en_fazla: int = 10) -> str:
    """Uygulamanın sonuç ekranındaki bilgiler, skill için Türkçe metin olarak."""
    from .teklif import ozet_markdown
    s = p["sonuc"]
    out = [ozet_markdown(s, en_fazla)]
    o = s.get("oneri")
    ek = []
    if o:
        t = o.get("teklif_araligi") or {}
        if t.get("durum") == "oner":
            gerekce = t.get("gerekce")
            gerekce = "; ".join(gerekce) if isinstance(gerekce, list) else (gerekce or "")
            ek.append(f"- Önerilen teklif: {_tl(t['alt'])} – {_tl(t['ust'])} (%{t['indirim']} pazarlık)"
                      + (f": {gerekce}" if gerekce else ""))
        g = o.get("guven") or {}
        if g:
            nedenler = "; ".join(str(n) for n in g.get("nedenler") or [])
            artilar = ", ".join(g.get("artilar") or [])
            ek.append(f"- Güven: {g.get('seviye')}" + (f"; artılar: {artilar}" if artilar else "")
                      + (f"; nedenler: {nedenler}" if nedenler else ""))
        if o.get("fiyat_dususu"):
            d = o["fiyat_dususu"]
            ek.append(f"- Fiyatı düşürülmüş: {_tl(d.get('ilk'))} → {_tl(d.get('son'))}")
        if o.get("favori"):
            ek.append("- Favorilerde.")
    e = p.get("egilim") or {}
    if e.get("metin"):
        ek.append(f"- Fiyat eğilimi: {e['metin']}")
    z = p.get("sifir") or {}
    if z.get("ozet"):
        ek.append(f"- Sıfırla kıyas: {z['ozet']}")
    elif z.get("en_iyi"):
        b = z["en_iyi"]
        ek.append(f"- En iyi sıfır: {b.get('satici') or 'Akakçe'}, bugünkü değerle {_tl(b.get('etkin_maliyet'))}")
    elif z.get("neden"):
        ek.append(f"- Sıfır kıyas yok: {z['neden']}".replace("Ara'ya basınca Akakçe okunur",
                                                             "`en-iyi --sifir` ile Akakçe okunur"))
    if (p.get("sifir_egilim") or {}).get("metin"):
        ek.append(f"- Sıfır fiyat eğilimi: {p['sifir_egilim']['metin']}")
    if (p.get("nesil") or {}).get("metin"):
        ek.append(f"- Yeni nesil: {p['nesil']['metin']}")
    if (p.get("hedef") or {}).get("metin"):
        ek.append(f"- Hedef fiyat: {p['hedef']['metin']}")
    if (p.get("izleme") or {}).get("son_ozet"):
        ek.append(f"- İzleme: {p['izleme']['son_ozet'].get('metin')}")
    q = p.get("sorular") or {}
    if q.get("liste"):
        ek.append("- Satıcıya sorulacaklar: " + " ".join(f"({n}) {x['soru']}" for n, x in enumerate(q["liste"], 1)))
    uyarilar = [d for d in p.get("denetim") or [] if d.get("seviye") in ("uyari", "tamam")]
    for d in uyarilar:
        ek.append(f"- {'Uyarı' if d['seviye'] == 'uyari' else 'Denetim'}: {d['metin']}"
                  + (f" {d['ne_yapmali']}" if d.get("ne_yapmali") else ""))
    if ek:
        out += ["", "## Ayrıntılar"] + ek
    return "\n".join(out)


def komut_en_iyi(a) -> int:
    """Uygulamanın sonuç ekranıyla aynı hesap (kriterler, kesinlik, teklif aralığı, güven, eğilim, sıfır kıyas)."""
    u = _uygulama(a)
    if a.sifir:  # Akakçe sıfır fiyatları: robots.txt, 5 sn aralık, 6 saat önbellek, en çok 4 istek (K-44)
        d = u._sifir_cek(a.sorgu)
        if d.get("mesaj") and not a.json:
            print(f"Akakçe: {d['mesaj']}", file=sys.stderr)
    p = json.loads(u.sonuc(a.sorgu))
    if a.json:
        print(json.dumps(p if a.tam else p["sonuc"], ensure_ascii=False, indent=2))
    else:
        print(paket_markdown(p, a.en_fazla))
    return 0


def komut_egilim(a) -> int:
    u = _uygulama(a)
    p = json.loads(u.sonuc(a.sorgu))
    e, z = p.get("egilim") or {}, p.get("sifir_egilim") or {}
    if a.json:
        print(json.dumps({"egilim": e, "sifir_egilim": z}, ensure_ascii=False, indent=2))
        return 0
    print(f"İkinci el: {e.get('metin') or 'eğilim yok'}")
    if z:
        print(f"Sıfır: {z.get('metin')}")
    return 0


def komut_favori(a) -> int:
    u = _uygulama(a)
    if a.ilan_id:
        r = json.loads(u.favori_degistir(a.ilan_id, a.sorgu or ""))
        if r.get("hata"):
            print(r["hata"], file=sys.stderr)
            return 1
        print("Favorilere eklendi." if r.get("favori") else "Favorilerden çıkarıldı.")
        return 0
    r = json.loads(u.favoriler_listesi())
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    liste = r.get("favoriler") or []
    if not liste:
        print("Favori yok.")
    for f in liste:
        dusus = f" (eklendiğinden beri {_tl(f['ilk_fiyat'])} → {_tl(f['fiyat'])})" \
            if f.get("ilk_fiyat") and f.get("fiyat") and f["fiyat"] != f["ilk_fiyat"] else ""
        print(f"- {f.get('id')}: {f.get('baslik')} — {_tl(f.get('fiyat'))}{dusus}")
    return 0


def komut_karsilastir(a) -> int:
    u = _uygulama(a)
    r = json.loads(u.karsilastir(json.dumps(a.ilan_id), a.sorgu))
    if a.json or r.get("hata"):
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 1 if r.get("hata") else 0
    k = r["kartlar"]
    print(f"# Karşılaştırma: {r['sorgu']}")
    print("| | " + " | ".join(x["baslik"][:40] for x in k) + " |")
    print("|---|" + "---|" * len(k))
    print("| Fiyat | " + " | ".join(_tl(x["fiyat"]) for x in k) + " |")
    print("| Puan | " + " | ".join(str(x["puan"]) for x in k) + " |")
    print("| Teklif | " + " | ".join((f"{_tl(x['teklif_araligi']['alt'])}–{_tl(x['teklif_araligi']['ust'])}"
                                     if (x.get("teklif_araligi") or {}).get("durum") == "oner" else "—") for x in k) + " |")
    print("| Güven | " + " | ".join((x.get("guven") or {}).get("seviye") or "—" for x in k) + " |")
    for satir in r["satirlar"]:
        print(f"| {satir['ad']} | " + " | ".join(satir["degerler"]) + " |")
    for e in r["eksik"]:
        print(f"Bu aramada yok: {e['id']} ({e['neden']})")
    if r.get("en_iyi"):
        print(f"\nEn yüksek puan: {r['en_iyi']}")
    return 0


def komut_sorular(a) -> int:
    u = _uygulama(a)
    r = json.loads(u.satici_sorulari(a.ilan_id, a.sorgu or ""))
    if r.get("hata"):
        print(r["hata"], file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(r["mesaj"])
    return 0


def komut_hedef(a) -> int:
    u = _uygulama(a)
    r = json.loads(u.hedef_ayarla(a.sorgu, str(a.fiyat), str(a.puan or "")))
    if r.get("hata"):
        print(r["hata"], file=sys.stderr)
        return 1
    if not r["hedef"]:
        print("Hedef fiyat kaldırıldı.")
        return 0
    p = json.loads(u.sonuc(a.sorgu))
    print((p.get("hedef") or {}).get("metin") or "Hedef kaydedildi.")
    for x in (p.get("hedef") or {}).get("eslesen") or []:
        print(f"- {_tl(x['fiyat'])} · {x['puan']} puan · {x['baslik']}")
    return 0


def komut_sat(a) -> int:
    u = _uygulama(a)
    d = {"garanti_ay": a.garanti_ay, "fatura": a.fatura, "kutu": a.kutu, "hasar": a.hasar, "shutter": a.shutter,
         "pil": a.pil}
    r = json.loads(u.satis_fiyati(a.sorgu, json.dumps({k: v for k, v in d.items() if v not in (None, False)})))
    if r.get("hata"):
        print(r["hata"], file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(r["metin"])
    if r.get("durum") == "tamam":
        print(f"\nİlan metni taslağı:\n{r['ilan_metni']['baslik']}\n{r['ilan_metni']['aciklama']}")
    return 0


def komut_kiyasla(a) -> int:
    u = _uygulama(a)
    r = json.loads(u.modelleri_karsilastir(a.sorgu1, a.sorgu2))
    if r.get("hata"):
        print(r["hata"], file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    m = r["modeller"]
    print(f"# {m[0]['sorgu']} mı {m[1]['sorgu']} mı?")
    print("| | " + " | ".join(x["sorgu"] for x in m) + " |")
    print("|---|---|---|")
    print("| En iyi teklif | " + " | ".join(f"{_tl(x['oneri']['fiyat'])} ({x['oneri']['puan']} puan)" if x["oneri"]
                                            else "—" for x in m) + " |")
    print("| Medyan | " + " | ".join(_tl(x["medyan"]) for x in m) + " |")
    print("| İlan sayısı | " + " | ".join(str(x["ilan_sayisi"]) for x in m) + " |")
    print("| En iyi sıfır | " + " | ".join(_tl(x["sifir"]) for x in m) + " |")
    for z in r["ozet"]:
        print(f"- {z}")
    return 0


def komut_fiyat_sor(a) -> int:
    """Bu fiyat iyi mi? (V24, K-84): kayıtlı ilanlara göre, ağa gitmeden."""
    u = _uygulama(a)
    r = json.loads(u.fiyat_sor(a.sorgu, a.fiyat))
    if r.get("hata"):
        print(r["hata"], file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(f"# {r['sorgu']}: {r.get('ad', 'veri yok')}")
    for z in r.get("satirlar") or [r["metin"]]:
        print(f"- {z}")
    return 0


def komut_hafiza(a) -> int:
    """Cihazdaki fiyat hafızası (V24, K-84)."""
    u = _uygulama(a)
    r = json.loads(u.fiyat_hafizasi())
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    if not r["urunler"]:
        print("Henüz fiyat kaydı yok; önce `en-iyi` ile bir ürün arayın.")
        return 0
    print("| Ürün | Medyan | En düşük | İlan | Tarih | Eğilim |")
    print("|---|---|---|---|---|---|")
    for x in r["urunler"]:
        print(f"| {x['anahtar']} | {_tl(x['medyan'])} | {_tl(x['en_dusuk']) if x.get('en_dusuk') else '—'} | "
              f"{x.get('adet') or 0} | {x['gun']} | {x.get('egilim') or '—'} |")
    return 0


def komut_izle(a) -> int:
    """İzleme: arka planda sayfa çekilmez (K-64). --saat ile hatırlatma aralığı kaydedilir; --saat verilmezse, ilanlar
    yeni eklendikten sonra (ekle/ara) önceki kontrolle farkı yazar."""
    u = _uygulama(a)
    if a.saat is not None:
        r = json.loads(u.izleme_ayarla(a.sorgu, str(a.saat)))
        if r.get("hata"):
            print(r["hata"], file=sys.stderr)
            return 1
        print("İzleme kapatıldı." if not a.saat else f"{a.saat} saatte bir izleme kaydedildi.")
        if a.saat:
            print("Sayfalar arka planda çekilmez; bu adresi tarayıcıda açıp kaydedin, sonra `ekle` ve yeniden `izle <arama>`:")
            print(u.izleme_adresi(a.sorgu))
        return 0
    r = json.loads(u.izleme_tamamlandi(a.sorgu))
    if r.get("hata"):
        print(r["hata"], file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(r.get("metin") or r.get("hata") or json.dumps(r, ensure_ascii=False))
    for y in r.get("yeni") or []:
        print(f"- yeni: {y['baslik']} — {_tl(y['fiyat'])} ({y['puan']} puan)")
    for y in r.get("ucuzlayan") or []:
        print(f"- ucuzladı: {y['baslik']} {_tl(y['onceki_fiyat'])} → {_tl(y['fiyat'])}")
    return 0


def komut_yeniden_puanla(a) -> int:
    from . import aktarim
    from .teklif import ozet_markdown
    try:
        with open(a.dosya, encoding="utf-8") as f:
            sonuc = aktarim.yeniden_puanla(json.load(f))
    except (OSError, ValueError) as e:  # bozuk ya da başka biçimde dosya: iz yerine kısa açıklama (V25, K-85)
        print(f"Dosya yeniden puanlanamadı: {e}", file=sys.stderr)
        return 1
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
    s.add_argument("--tam", action="store_true", help="JSON'da uygulamanın bütün sonuç paketi (eğilim, sıfır, denetim)")
    s.add_argument("--sifir", action="store_true", help="Önce Akakçe'den sıfır fiyatları okur (en çok 4 istek)")
    s.add_argument("--en-fazla", type=int, default=10)
    s.set_defaults(f=komut_en_iyi)

    s = alt.add_parser("egilim", help="Aramanın günlük medyan ve sıfır fiyat eğilimi")
    s.add_argument("sorgu")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_egilim)

    s = alt.add_parser("favori", help="İlanı favoriye ekler/çıkarır; kimlik verilmezse favorileri listeler")
    s.add_argument("ilan_id", nargs="?")
    s.add_argument("--sorgu", default="")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_favori)

    s = alt.add_parser("karsilastir", help="2–3 ilanı aynı aramanın puanlamasıyla yan yana koyar")
    s.add_argument("sorgu")
    s.add_argument("ilan_id", nargs="+")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_karsilastir)

    s = alt.add_parser("sorular", help="Satıcıya sorulacaklar ve kopyalanacak mesaj (mesaj gönderilmez)")
    s.add_argument("ilan_id")
    s.add_argument("--sorgu", default="")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_sorular)

    s = alt.add_parser("hedef", help="Hedef fiyat alarmı: altına inen iyi ilanları gösterir (0 kaldırır)")
    s.add_argument("sorgu")
    s.add_argument("fiyat")
    s.add_argument("--puan", type=int, default=None)
    s.set_defaults(f=komut_hedef)

    s = alt.add_parser("sat", help="Ne kadara satarım: kendi ürününüz için satış fiyatı önerisi ve ilan metni")
    s.add_argument("sorgu")
    s.add_argument("--garanti-ay", type=int, default=None)
    s.add_argument("--fatura", action="store_true")
    s.add_argument("--kutu", action="store_true")
    s.add_argument("--hasar", choices=["yok", "hafif", "var"], default=None)
    s.add_argument("--shutter", type=int, default=None)
    s.add_argument("--pil", type=int, default=None)
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_sat)

    s = alt.add_parser("kiyasla", help="İki modeli yan yana karşılaştırır (ör. \"a7c\" \"a7 iii\")")
    s.add_argument("sorgu1")
    s.add_argument("sorgu2")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_kiyasla)

    s = alt.add_parser("fiyat-sor", help="Gördüğünüz fiyat iyi mi? Kayıtlı ilanlara göre, ağa gitmeden")
    s.add_argument("sorgu")
    s.add_argument("fiyat")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_fiyat_sor)

    s = alt.add_parser("hafiza", help="Cihazdaki fiyat hafızası: bilinen ürünlerin son medyanı ve eğilimi")
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_hafiza)

    s = alt.add_parser("izle", help="İzleme aralığını kaydeder (--saat) ya da son kontrolden beri farkı yazar")
    s.add_argument("sorgu")
    s.add_argument("--saat", type=int, choices=[0, 6, 12, 24], default=None)
    s.add_argument("--json", action="store_true")
    s.set_defaults(f=komut_izle)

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
