"""En iyi teklif motoru (K-31).

Alıcı açısından "en makul en iyi teklif": her ilana 50 puandan başlanır, başlık ve açıklamadan
çıkarılan özellikler ile benzer ilanlara göre fiyat konumu artı/eksi puan ekler. Her puanın
Türkçe gerekçesi vardır. Yanlış model, aksesuar ve yüksek şüpheli ilanlar öneriye girmez.
"""

import math
import re
from statistics import median
from typing import Dict, List, Optional, Tuple

from . import supheli
from .fiyat import ceyrek, istatistik
from .normalize import hafiza_bul, katla, marka_bul, model_bul

TABAN = 50
MOTOR_SURUMU = 1  # puanlama kuralları değişince artırılır (dışa aktarımlar karşılaştırılabilsin)
_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def _katla(metin: str) -> str:
    """Eşleştirme için Türkçe harfleri ASCII'ye indirir ("değişti" → "degisti")."""
    return katla(metin).translate(_ASCII)


def tl_bicim(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " TL"
OLUMSUZLAR = (r"\s*(yok|yoktur|yoktu|bulunmuyor|bulunmamakta|olmayan|degil|mevcut degil)\b")


# (anahtar, kelime kökleri (katlanmış), puan, gerekçe)
HASARLAR = [
    ("ariza", ("arizali", "calismiyor", "sarj almiyor", "acilmiyor", "dokunmatik sorun", "dokunmatigi sorun",
               "ses gelmiyor", "kamera calismiyor", "wifi sorun", "sorunlu"), -30, "Arıza veya çalışmayan parça var"),
    ("kirik", ("kirik", "catlak", "kirildi", "kirilmis"), -25, "Ekran ya da kasa kırık/çatlak"),
    ("pil_sisme", ("sisme", "sismis", "siskin"), -20, "Batarya şişmesi var"),
    ("ekran", ("olu piksel", "ekran yanigi", "ekranda leke", "ekran lekesi", "ekranda cizgi", "yanik var",
               "ekranda golge", "piksel hatasi"), -15, "Ekran kusuru (ölü piksel, yanık, leke)"),
    ("deformasyon", ("deformasyon", "deforme", "egilme", "egik", "bukulme", "bukulmus", "ezik", "gocuk",
                     "darbe izi", "darbe almis"), -15, "Deformasyon, ezik veya darbe izi var"),
    ("degisen", ("ekrani degisti", "ekran degisti", "batarya degisti", "pil degisti", "degisen parca",
                 "orjinal degil", "orijinal degil", "servis gordu", "tamir gordu", "yan sanayi"), -8,
     "Parça değişmiş veya tamir görmüş"),
    ("cizik", ("cizik", "ciziklik", "kilcal", "sıyrık", "siyrik"), -6, "Çizik veya sıyrık var"),
]
TEMIZ = ("ciziksiz", "kiriksiz", "kusursuz", "sorunsuz", "hatasiz", "hicbir sorunu yok", "hicbir kusuru yok",
         "tertemiz", "jilet gibi", "sifir ayarinda")


def _hasar_bul(metin: str) -> Tuple[List[Tuple[str, int, str]], bool]:
    """Hasar bulguları ve 'olumsuzlanmış hasar' (ör. 'çizik yok') olup olmadığı."""
    bulgular, olumsuzlanan = [], False
    for anahtar, kokler, puan, gerekce in HASARLAR:
        var = False
        for kok in kokler:
            for m in re.finditer(re.escape(_katla(kok)), metin):
                son = m.end()
                kuyruk = metin[son:son + 22]
                if re.match(r"[\w']{0,5}" + OLUMSUZLAR, kuyruk) or re.match(r"(siz|suz)\b", kuyruk):
                    olumsuzlanan = True
                    continue
                if re.search(r"\b(hic|hicbir)\s+\w*\s*$", metin[max(0, m.start() - 15):m.start()]):
                    olumsuzlanan = True
                    continue
                var = True
                break
            if var:
                break
        if var:
            bulgular.append((anahtar, puan, gerekce))
    return bulgular, olumsuzlanan


def _garanti(metin: str) -> Optional[Tuple[int, str]]:
    if not re.search(r"garanti", metin):
        return None
    if re.search(r"garanti(si)?\s*(yok|bitti|bitmis|sona erdi|disi|kalmadi)|garantisiz", metin):
        return (-2, "Garantisi yok veya bitmiş")
    ay = re.search(r"(\d{1,2})\s*ay(lik)?\s*(daha\s*)?(garanti|garantisi)", metin) or \
        re.search(r"garanti(si)?[^.\n]{0,25}?(\d{1,2})\s*ay", metin)
    if ay:
        n = int(ay.group(1) if ay.re.pattern.startswith("(") else ay.group(2))
        return (10, f"Garantisi var ({n} ay)") if n >= 6 else (6, f"Garantisi var ({n} ay, kısa)")
    yil = re.search(r"(20[2-4]\d)\s*(yilina|'?e|'?a|sonuna)?\s*kadar\s*garanti", metin)
    if yil:
        return (9, f"Garantisi {yil.group(1)} yılına kadar")
    return (7, "Garantili")


OZELLIKLER = [
    # (desen, puan, gerekçe) — katlanmış metin üzerinde
    (r"faturasiz|faturasi yok", -4, "Faturası yok"),
    (r"faturali|faturasi (var|mevcut)|fatura(si)? ile|e-?fatura", 4, "Faturası var"),
    (r"kutusuz|kutusu yok", -2, "Kutusu yok"),
    (r"kutulu|kutusu (var|mevcut|ile|duruyor)|kutusuyla|full kutu|tam kutu", 3, "Kutusu var"),
    (r"yurt ?disi(ndan)? (cihaz|urun|imei)|imei kayitsiz|kayitsiz|kayit disi", -10, "Yurt dışı / kayıtsız cihaz"),
    (r"imei kayitli|kayitli cihaz|btk kayitli", 3, "IMEI kayıtlı"),
    (r"\b(s ?pen|kalem(i)? (var|dahil|hediye|ile)|kalemli)", 2, "Kalem dahil"),
    (r"klavye(li| dahil| hediye| ile)|kilif(li| dahil| hediye| ile)", 2, "Kılıf/klavye hediye"),
]
NOTLAR = [
    (r"takas", "Takas da kabul ediliyor"),
    (r"pazarlik", "Pazarlık payı var deniyor"),
]
AKSESUAR = re.compile(r"\b(kilif|ekran koruyucu|koruyucu cam|kapak|sarj aleti|adaptor|kablo|kalem ucu|"
                      r"yedek parca|anakart|lcd|ekran paneli|batarya|sadece kutu|kutusu satilik|stand)\b")
VARYANTLAR = ("ultra", "fe", "lite", "mini", "pro", "max", "plus", "+", "air", "edge")


def _pil(metin: str) -> Optional[Tuple[int, str]]:
    m = re.search(r"(pil|batarya)( sagligi| durumu| kapasitesi)?[^\d%\n]{0,12}%?\s*(\d{2,3})\b", metin) or \
        re.search(r"%\s*(\d{2,3})\s*(pil|batarya)", metin)
    if not m:
        return None
    n = int(m.group(3) if m.re.pattern.startswith("(pil") else m.group(1))
    if not 50 <= n <= 100:
        return None
    if n >= 90:
        return (4, f"Pil sağlığı %{n}")
    if n >= 85:
        return (1, f"Pil sağlığı %{n}")
    if n >= 80:
        return (-2, f"Pil sağlığı %{n}")
    return (-8, f"Pil sağlığı düşük (%{n})")


DURUM_PUANI = {"sifir": (8, "Sıfır / kutusu açılmamış"), "cok_iyi": (4, "Durumu çok iyi"),
               "orta": (-6, "Durumu orta"), "hasarli": (-20, "Hasarlı olarak belirtilmiş")}


def ozellik_puanlari(ilan: Dict) -> List[Dict]:
    """Başlık + açıklamadan artı/eksi maddeler (fiyat ve şüphe hariç)."""
    metin = _katla(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
    maddeler = []
    hasarlar, olumsuzlanan = _hasar_bul(metin)
    for _, puan, gerekce in hasarlar:
        maddeler.append({"puan": puan, "metin": gerekce, "tur": "hasar"})
    if not hasarlar and (olumsuzlanan or any(t in metin for t in TEMIZ)):
        maddeler.append({"puan": 6, "metin": "Kusursuz/çiziksiz deniyor", "tur": "durum"})
    durum = ilan.get("durum")
    if durum in DURUM_PUANI and not (durum in ("hasarli", "orta") and hasarlar) and not (durum == "cok_iyi" and not hasarlar and (olumsuzlanan or any(t in metin for t in TEMIZ))):
        p, g = DURUM_PUANI[durum]
        maddeler.append({"puan": p, "metin": g, "tur": "durum"})
    g = _garanti(metin)
    if g:
        maddeler.append({"puan": g[0], "metin": g[1], "tur": "garanti"})
    goruldu = set()
    for desen, puan, gerekce in OZELLIKLER:
        anahtar = gerekce.split()[0]
        if anahtar in goruldu:
            continue
        if re.search(desen, metin):
            goruldu.add(anahtar)
            maddeler.append({"puan": puan, "metin": gerekce, "tur": "ozellik"})
    p = _pil(metin)
    if p:
        maddeler.append({"puan": p[0], "metin": p[1], "tur": "pil"})
    for desen, gerekce in NOTLAR:
        if re.search(desen, metin):
            maddeler.append({"puan": 0, "metin": gerekce, "tur": "not"})
    if not (ilan.get("aciklama") or "").strip():
        maddeler.append({"puan": -2, "metin": "Açıklama okunmadı; durum bilinmiyor (ilanı açarsanız okunur)", "tur": "bilgi"})
    return maddeler


def _sorgu_kelimeleri(sorgu: str) -> List[str]:
    s = _katla(sorgu).replace("+", " plus ")
    return [w for w in re.split(r"[^\w]+", s) if w]


def eleme_nedeni(ilan: Dict, sorgu: str) -> Optional[str]:
    """İlan aranan ürün değilse nedenini döner."""
    baslik = _katla(ilan.get("baslik") or "")
    if AKSESUAR.search(baslik) and not re.search(r"\b(hediye|dahil|ile birlikte)\b", baslik):
        return "Aksesuar veya parça ilanı"
    sorgu_model = model_bul(sorgu, marka_bul(sorgu))
    if sorgu_model:
        if ilan.get("model") and ilan["model"] != sorgu_model:
            return f"Farklı model ({ilan['model']})"
        if not ilan.get("model"):
            # model okunamadıysa kelime kontrolü
            if not all(w in baslik.replace("+", " plus ") for w in _sorgu_kelimeleri(sorgu) if not w.isdigit() or len(w) > 1):
                return "Aranan model başlıkta yok"
    else:
        kelimeler = _sorgu_kelimeleri(sorgu)
        b = " " + baslik.replace("+", " plus ") + " "
        if not all(w in b for w in kelimeler):
            return "Aranan kelimeler başlıkta yok"
        fazla = [v for v in VARYANTLAR if v != "+" and re.search(rf"\b{v}\b", b) and v not in kelimeler]
        if fazla:
            return f"Farklı sürüm ({fazla[0]})"
    h = hafiza_bul(sorgu)
    if h and ilan.get("hafiza_gb") and ilan["hafiza_gb"] != h:
        return f"Farklı hafıza ({ilan['hafiza_gb']} GB)"
    return None


def _persentil(deger: float, degerler: List[float]) -> int:
    if not degerler:
        return 50
    return round(100 * sum(1 for d in degerler if d < deger) / len(degerler))


def degerlendir(ilanlar: List[Dict], sorgu: str, en_az_kiyas: int = 3) -> Dict:
    """Sorguya uyan ilanları puanlar; öneri, en ucuz uygun ilan ve sıralı liste döner."""
    adaylar, elenen = [], []
    for i in ilanlar:
        if i.get("para_birimi", "TRY") != "TRY" or not i.get("fiyat"):
            continue
        neden = eleme_nedeni(i, sorgu)
        if neden:
            if len(elenen) < 50 and (model_bul(sorgu) is None or i.get("model") or neden.startswith("Aksesuar")):
                elenen.append({"id": i.get("id"), "baslik": i.get("baslik"), "fiyat": i.get("fiyat"), "kaynak": i.get("kaynak"), "neden": neden})
            continue
        adaylar.append(dict(i))

    fiyatlar = [i["fiyat"] for i in adaylar]
    st = istatistik(fiyatlar) if fiyatlar else None
    gruplar: Dict[Optional[int], List[float]] = {}
    for i in adaylar:
        gruplar.setdefault(i.get("hafiza_gb"), []).append(i["fiyat"])

    kopyalar = supheli.kopya_haritasi(adaylar)
    kartlar = []
    for i in adaylar:
        maddeler = ozellik_puanlari(i)
        grup = gruplar.get(i.get("hafiza_gb")) or []
        if i.get("hafiza_gb") and len(grup) >= en_az_kiyas:
            kiyas, kiyas_adi = median(grup), f"{i['hafiza_gb']} GB ilanların medyanı"
        elif len(fiyatlar) >= en_az_kiyas:
            kiyas, kiyas_adi = median(fiyatlar), "tüm uygun ilanların medyanı"
            hafizalar = [x.get("hafiza_gb") for x in adaylar if x.get("hafiza_gb")]
            if i.get("hafiza_gb") and hafizalar:
                # Az ilanlı hafıza: her iki katı hafıza için %8 fark varsayılır (K-31)
                kiyas *= 1.08 ** math.log2(i["hafiza_gb"] / median(hafizalar))
                kiyas_adi = "tüm uygun ilanların hafızaya göre düzeltilmiş medyanı"
        else:
            kiyas, kiyas_adi = None, None
        fark = None
        if kiyas:
            fark = (i["fiyat"] - kiyas) / kiyas
            p = round(max(-25, min(30, -fark * 100)))
            yon = "altında" if fark < 0 else "üstünde"
            maddeler.insert(0, {"puan": p, "metin": f"Fiyat {kiyas_adi}nın %{abs(round(fark * 100))} {yon}",
                                "tur": "fiyat"})
        else:
            maddeler.insert(0, {"puan": 0, "metin": "Kıyas için yeterli benzer ilan yok", "tur": "fiyat"})
        # şüphe: fiyat kuralı için aykırılık bilgisi
        i["aykiri"] = "dusuk" if (fark is not None and fark <= -0.35) else None
        i["indirim"] = -fark if fark is not None else None
        sup = supheli.degerlendir(i, kopyalar)
        sup_bulgu = [b for b in sup["bulgular"] if b["kural"] != "aciklama"]
        sup_skor = min(100, sum(b["puan"] for b in sup_bulgu))
        if sup_skor:
            maddeler.append({"puan": -round(sup_skor * 0.6), "metin": "Şüphe: " + "; ".join(b["gerekce"] for b in sup_bulgu),
                             "tur": "supheli"})
        toplam = max(0, min(100, TABAN + sum(m["puan"] for m in maddeler)))
        hasarli = any(m["tur"] == "hasar" for m in maddeler)
        kartlar.append({
            "id": i["id"], "baslik": i.get("baslik"), "fiyat": i["fiyat"], "kaynak": i.get("kaynak"),
            "url": i.get("url"), "konum": i.get("konum"), "hafiza_gb": i.get("hafiza_gb"),
            "puan": toplam, "maddeler": maddeler, "fiyat_farki": round(fark * 100) if fark is not None else None,
            "persentil": _persentil(i["fiyat"], fiyatlar), "supheli": supheli.seviye(sup_skor),
            "uygun": supheli.seviye(sup_skor) != "yüksek", "hasarli": hasarli,
            "aciklama_var": bool((i.get("aciklama") or "").strip()),
        })

    kartlar.sort(key=lambda k: (-k["puan"], k["fiyat"]))
    uygunlar = [k for k in kartlar if k["uygun"]]
    oneri = uygunlar[0] if uygunlar else None
    temiz = [k for k in uygunlar if not k["hasarli"] and k["supheli"] == "düşük"]
    en_ucuz = min(temiz, key=lambda k: k["fiyat"]) if temiz else None
    kaynaklar: Dict[str, int] = {}
    for k in kartlar:
        kaynaklar[k["kaynak"]] = kaynaklar.get(k["kaynak"], 0) + 1
    return {
        "sorgu": sorgu,
        "model": model_bul(sorgu, marka_bul(sorgu)),
        "ilan_sayisi": len(kartlar),
        "istatistik": st,
        "oneri": oneri,
        "en_ucuz": en_ucuz if (en_ucuz and oneri and en_ucuz["id"] != oneri["id"]) else None,
        "liste": kartlar,
        "elenen": elenen,
        "kaynaklar": kaynaklar,
    }


def ozet_markdown(s: Dict, en_fazla: int = 10) -> str:
    """Skill ve komut satırı için Türkçe özet."""
    out = [f"# En iyi teklif: {s['sorgu']}", ""]
    if not s["liste"]:
        out.append("Uygun ilan yok. Önce `ara` veya `ekle` ile ilan toplayın.")
        return "\n".join(out)
    st = s["istatistik"]
    out.append(f"{s['ilan_sayisi']} uygun ilan; medyan {tl_bicim(st['medyan'])}, "
               f"aralık {tl_bicim(st['en_dusuk'])} – {tl_bicim(st['en_yuksek'])}.")
    def kart(k, etiket):
        satirlar = [f"## {etiket}: {k['baslik']} — {tl_bicim(k['fiyat'])} ({k['puan']}/100, {k['kaynak']})"]
        if k.get("url"):
            satirlar.append(k["url"])
        for m in sorted(k["maddeler"], key=lambda m: -abs(m["puan"])):
            isaret = "+" if m["puan"] > 0 else ("−" if m["puan"] < 0 else "·")
            satirlar.append(f"- {isaret}{abs(m['puan']) if m['puan'] else ''} {m['metin']}")
        return "\n".join(satirlar)
    if s["oneri"]:
        out += ["", kart(s["oneri"], "Önerilen")]
    if s["en_ucuz"]:
        out += ["", kart(s["en_ucuz"], "En ucuz kusursuz ilan")]
    out += ["", "## Sıralama"]
    for n, k in enumerate(s["liste"][:en_fazla], 1):
        out.append(f"{n}. {k['puan']}/100 — {tl_bicim(k['fiyat'])} — {k['baslik']} ({k['kaynak']})")
    if s["elenen"]:
        out += ["", f"Elenen {len(s['elenen'])} ilan (farklı model, aksesuar vb.)."]
    return "\n".join(out)


def agirliklar() -> Dict:
    """Dışa aktarım için motorun kuralları ve puanları (K-37)."""
    return {
        "motor_surumu": MOTOR_SURUMU,
        "taban": TABAN,
        "fiyat": {"yuzde_basina": 1, "en_cok_arti": 30, "en_cok_eksi": -25,
                  "hafiza_katsayisi_iki_kat": 1.08, "en_az_kiyas": 3},
        "hasar": {anahtar: {"puan": puan, "metin": gerekce, "kelimeler": list(kokler)}
                  for anahtar, kokler, puan, gerekce in HASARLAR},
        "temiz_ifade_puani": 6,
        "durum": {k: v[0] for k, v in DURUM_PUANI.items()},
        "ozellikler": [{"desen": d, "puan": p, "metin": m} for d, p, m in OZELLIKLER],
        "garanti": {"6_ay_ve_ustu": 10, "6_aydan_az": 6, "suresiz": 7, "yila_kadar": 9, "yok_bitti": -2},
        "pil": {"90_ve_ustu": 4, "85_89": 1, "80_84": -2, "80_alti": -8},
        "aciklama_yok": -2,
        "supheli_carpan": -0.6,
    }
