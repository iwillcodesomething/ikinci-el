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
from .normalize import SIFIR_GIBI, hafiza_bul, katla, marka_bul, model_bul

TABAN = 50
MOTOR_SURUMU = 2  # puanlama kuralları değişince artırılır (dışa aktarımlar karşılaştırılabilsin)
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
    sure = re.search(r"(\d)\s*yil(lik)?\s*(daha\s*)?(garanti|garantisi)", metin) or \
        re.search(r"garanti(si)?[^.\n]{0,25}?(\d)\s*yil", metin)
    if sure:
        n = int(sure.group(1) if sure.re.pattern.startswith("(") else sure.group(2))
        return (10, f"Garantisi var ({n} yıl)")
    yil = re.search(r"(20[2-4]\d)\s*(yilina|'?e|'?a|sonuna)?\s*kadar\s*garanti", metin)
    if yil:
        return (9, f"Garantisi {yil.group(1)} yılına kadar")
    if re.search(r"(resmi|turkiye|distributor|ithalatci)[^.\n]{0,15}garanti", metin):
        return (8, "Resmi (Türkiye) garantili")
    if re.search(r"garanti(si)?\s*(devam|suruyor|var)", metin):
        return (8, "Garantisi devam ediyor")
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


def _shutter(metin: str) -> Optional[Tuple[int, str]]:
    """Fotoğraf makinesi deklanşör sayısı ("2081 shutter", "shutter sayısı: 12.000")."""
    m = re.search(r"(\d{1,3}(?:[.,]\d{3})+|\d{2,6})\s*(k\s*)?(shutter|deklansor|deklanşör)", metin) or \
        re.search(r"(shutter|deklansor|deklanşör)\s*(sayisi|sayi)?\s*:?\s*(\d{1,3}(?:[.,]\d{3})+|\d{2,6})\s*(k\b)?", metin)
    if not m:
        return None
    if m.re.pattern.startswith("(\\d"):
        n = int(re.sub(r"\D", "", m.group(1))) * (1000 if m.group(2) else 1)
    else:
        n = int(re.sub(r"\D", "", m.group(3))) * (1000 if m.group(4) else 1)
    if n <= 5000:
        return (5, f"Az kullanılmış ({n} shutter)")
    if n <= 20000:
        return (3, f"Shutter sayısı düşük ({n})")
    if n <= 50000:
        return (0, f"Shutter sayısı {n}")
    if n <= 100000:
        return (-3, f"Shutter sayısı yüksek ({n})")
    return (-8, f"Shutter sayısı çok yüksek ({n})")


def _yas(metin: str) -> Optional[Tuple[int, str]]:
    """Ürünün yaşı: "2 aylık", "7 aylık", "1 yıllık" (garanti süresi değilse)."""
    m = re.search(r"(\d{1,2})\s*(aylik|yillik)(?!\s*(daha\s*)?(garanti|kullanim garanti))", metin)
    if not m:
        return None
    ay = int(m.group(1)) * (12 if m.group(2) == "yillik" else 1)
    if not 0 < ay <= 60:
        return None
    etiket = f"{m.group(1)} {'aylık' if m.group(2) == 'aylik' else 'yıllık'}"
    if ay <= 6:
        return (3, f"Yeni sayılır ({etiket})")
    if ay <= 12:
        return (1, f"Bir yıldan yeni ({etiket})")
    return (0, f"Ürün {etiket}")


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
    if durum == "sifir" and SIFIR_GIBI.search(metin):
        durum = "cok_iyi"  # "sıfır gibi" kullanılmış üründür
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
    for fonk, tur in ((_shutter, "shutter"), (_yas, "yas")):
        sonuc = fonk(metin)
        if sonuc:
            maddeler.append({"puan": sonuc[0], "metin": sonuc[1], "tur": tur})
    for desen, gerekce in NOTLAR:
        if re.search(desen, metin):
            maddeler.append({"puan": 0, "metin": gerekce, "tur": "not"})
    if not (ilan.get("aciklama") or "").strip():
        maddeler.append({"puan": -2, "metin": "Açıklama okunmadı; durum bilinmiyor (ilanı açarsanız okunur)", "tur": "bilgi"})
    return maddeler


VARYANT_ARTI = ("pro", "fe", "max", "ultra", "note")


def arti_ayir(metin: str) -> str:
    """'+' işaretini sürüm (S24+, Pro+) ile 'ile' (A7C + lens, a7c+samyang) arasında ayırır.

    Rakamdan hemen sonra gelen + ve pro+/fe+ sürümdür ("plus"); boşluklu ya da harften sonra gelen + "ile"dir.
    """
    def degis(m):
        once = m.group(1)
        if once and (once[-1].isdigit() or once.lower() in VARYANT_ARTI):
            return f"{once} plus "
        return f"{once or ''} ile "
    return re.sub(r"(\w*)\+", lambda m: degis(m) if m.group(1) else " ile ", metin)


def _sorgu_kelimeleri(sorgu: str) -> List[str]:
    s = arti_ayir(_katla(sorgu))
    return [w for w in re.split(r"[^\w]+", s) if w]


def _esnek(kelime: str) -> str:
    """'a7c' için 'A 7 C', 'A7-C', 'a.7c' gibi yazımları da yakalayan desen (harf-rakam karışık kelimeler)."""
    return r"(?<![a-z0-9])" + r"[\s\-.]?".join(re.escape(c) for c in kelime) + r"(?![0-9])"


ROMA = {"2": "ii", "3": "iii", "4": "iv", "5": "v", "ii": "ii", "iii": "iii", "iv": "iv",
        "mark ii": "ii", "mark iii": "iii", "mark iv": "iv", "mk2": "ii", "mk3": "iii", "mkii": "ii", "mkiii": "iii"}
_NESIL = r"(mark\s*(?:ii|iii|iv)|mk\s*(?:ii|iii|[2-4])|iii|ii|iv|[2-5])"


def _nesil(metin: str) -> str:
    """Harf-rakam-harf model kelimesinden sonraki nesli tek biçime getirir: a7c2, a7cii, a7c 2, a7c mark ii → 'a7c ii'."""
    def degis(m):
        n = re.sub(r"\s+", " ", m.group(2))
        n = n.replace("mk ", "mk")
        return f"{m.group(1)} {ROMA.get(n, n)}"
    # bitişik: a7c2, a7cii (yalnızca harfle biten model kelimesinde)
    metin = re.sub(r"\b([a-z]+\d+[a-z]+?)(ii|iii|iv|[2-5])(?![\w])", degis, metin)
    # ayrık: "a7c 2" (arkasından rakam/mm/gb gelmezse), "a7c ii", "a7c mark ii"
    metin = re.sub(r"\b([a-z]+\d+[a-z]+)[\s\-]+" + _NESIL +
                   r"(?![\w.,])(?!\s*(mm|gb|tb|adet|yil|ay|x\b))", degis, metin)
    return metin


def baslik_hazirla(baslik: str, sorgu: str) -> str:
    """Eşleştirme için başlık: Türkçe katlama, + ayrımı, 'alpha 7c' → 'a7c', aralıklı model yazımı, nesil."""
    b = arti_ayir(_katla(baslik))
    b = re.sub(r"\b(alpha|ilce)\s*-?\s*(?=\d)", "a", b)
    for w in _sorgu_kelimeleri(sorgu):
        if re.search(r"\d", w) and re.search(r"[a-z]", w) and len(w) <= 8:
            b = re.sub(_esnek(w), w, b)
    return " " + _nesil(b) + " "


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
            b = baslik_hazirla(ilan.get("baslik") or "", sorgu)
            if not all(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", b)
                       for w in _sorgu_kelimeleri(sorgu) if not w.isdigit() or len(w) > 1):
                return "Aranan model başlıkta yok"
    else:
        q = _nesil(" ".join(_sorgu_kelimeleri(sorgu))).split()
        b = baslik_hazirla(ilan.get("baslik") or "", sorgu)
        eksik = [w for w in q if not re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", b)]
        if eksik:
            ek = next((m.group(0) for w in eksik for m in [re.search(rf"(?<![a-z0-9]){re.escape(w)}[a-z]{{1,3}}\b", b)] if m), None)
            return f"Farklı sürüm ({ek})" if ek else "Aranan kelimeler başlıkta yok"
        # Sürüm/nesil yalnızca aranan model kelimesinin hemen ardında aranır ("a7c ii"); aksesuar adlarına bakılmaz.
        son = q[-1]
        m = re.search(rf"(?<![a-z0-9]){re.escape(son)}(?![a-z0-9])", b)
        pencere = re.split(r"\s(ile|ve|veya)\s|[,|(/]|\s-\s", b[m.end():m.end() + 16])[0] if m else ""
        fazla = [v for v in VARYANTLAR + ("ii", "iii", "iv") if v != "+" and re.search(rf"\b{re.escape(v)}\b", pencere) and v not in q]
        if fazla:
            return f"Farklı sürüm ({fazla[0].upper() if fazla[0] in ('ii', 'iii', 'iv') else fazla[0]})"
    h = hafiza_bul(sorgu)
    if h and ilan.get("hafiza_gb") and ilan["hafiza_gb"] != h:
        return f"Farklı hafıza ({ilan['hafiza_gb']} GB)"
    return None


def _persentil(deger: float, degerler: List[float]) -> int:
    if not degerler:
        return 50
    return round(100 * sum(1 for d in degerler if d < deger) / len(degerler))


SET_DESENI = re.compile(r"\b\d{2,3}(\s*-\s*\d{2,3})?\s*mm\b|\blens\b|\blensi\b|\bobjektif|\bkit\b")
# Sitenin kendi meta açıklaması gerçek ilan açıklaması değildir ("... alışverişte ilk adres sahibinden.com'da").
META_ACIKLAMA = re.compile(r"ilk adres sahibinden|sahibinden\.com'?da|alisveriste ilk adres", re.I)
DUSUK_FIYAT_ORANI = 0.3  # medyanın %30'unun altı: aksesuar, parça ya da kapora


def normalize_fiyat(ham: Dict) -> Optional[float]:
    from .normalize import fiyat_coz
    return fiyat_coz(ham.get("fiyat_ham", ham.get("fiyat")))


def _slug(metin: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", arti_ayir(_katla(metin)).replace(" ile ", " plus ")).strip("-")


def kategori(ilan: Dict) -> Optional[str]:
    """İlan adresindeki kategori yolu (sahibinden: '/ilan/ikinci-el-ve-sifir-alisveris-<kategori>-<başlık>-<no>')."""
    url = ilan.get("url") or ""
    m = re.search(r"/ilan/([a-z0-9-]+)", url)
    if not m:
        return None
    yol = m.group(1)
    bas = _slug(ilan.get("baslik") or "").split("-")[:2]
    if not bas or not bas[0]:
        return None
    i = yol.find("-" + "-".join(bas))
    if i <= 0:
        return None
    k = yol[:i]
    return re.sub(r"^(ikinci-el-ve-sifir-alisveris|vasita|emlak|yedek-parca-aksesuar-donanim-tuning)-", "", k) or None


def _metin_duzelt(i: Dict) -> Dict:
    """Eski kayıtları güncel kurallarla düzeltir (dışa aktarımı yeniden puanlarken de geçerli)."""
    i = dict(i)
    if META_ACIKLAMA.search(i.get("aciklama") or ""):
        i["aciklama"] = ""
    i["hafiza_gb"] = hafiza_bul(i.get("baslik") or "") or hafiza_bul(i.get("aciklama") or "")
    if i.get("durum") == "sifir" and SIFIR_GIBI.search(_katla(f"{i.get('baslik') or ''} {i.get('aciklama') or ''}")):
        i["durum"] = "cok_iyi"
    return i


ESKI_GUN = 45  # yerel fiyat hafızası: bu kadar gündür görülmeyen ilan satılmış sayılır, medyana girmez


def _eski_mi(i: Dict) -> Optional[str]:
    son = i.get("son_gorulme")
    if not son:
        return None
    from datetime import datetime, timezone
    try:
        gun = (datetime.now(timezone.utc) - datetime.fromisoformat(son)).days
    except ValueError:
        return None
    return f"{gun} gündür görülmedi; satılmış olabilir" if gun > ESKI_GUN else None


def _log_istatistik(fiyatlar: List[float]) -> Optional[Dict]:
    """Medyan ve çeyrekler; aykırı sınırları logaritmik ölçekte (alt sınır negatif çıkmasın)."""
    if not fiyatlar:
        return None
    st = istatistik(fiyatlar)
    if len(fiyatlar) >= 4:
        lg = [math.log(f) for f in fiyatlar]
        q1, q3 = ceyrek(lg, 0.25), ceyrek(lg, 0.75)
        st["alt_sinir"] = round(math.exp(q1 - 1.5 * (q3 - q1)))
        st["ust_sinir"] = round(math.exp(q3 + 1.5 * (q3 - q1)))
    return st


def degerlendir(ilanlar: List[Dict], sorgu: str, en_az_kiyas: int = 3) -> Dict:
    """Sorguya uyan ilanları puanlar; öneri, en ucuz uygun ilan ve sıralı liste döner."""
    adaylar, elenen = [], []

    def ele(i, neden):
        if len(elenen) < 80 and (model_bul(sorgu) is None or i.get("model") or not neden.startswith("Aranan")):
            elenen.append({"id": i.get("id"), "baslik": i.get("baslik"), "fiyat": i.get("fiyat"),
                           "kaynak": i.get("kaynak"), "neden": neden})

    for i in ilanlar:
        if i.get("para_birimi", "TRY") != "TRY" or not i.get("fiyat"):
            continue
        i = _metin_duzelt(i)
        neden = eleme_nedeni(i, sorgu) or _eski_mi(i)
        if neden:
            if model_bul(sorgu) is None or i.get("model") or neden.startswith("Aksesuar"):
                ele(i, neden)
            continue
        adaylar.append(i)

    # Kategori: adaylar çoğunlukla aynı kategorideyse (ör. dijital fotoğraf makinesi) başka kategoridekiler elenir
    # ("NB A7C monitör ayağı" bilgisayar-monitor, "A7C SmallRig Cage" fotograf-kamera-aksesuarlar).
    for i in adaylar:
        i["kategori"] = kategori(i)
    sayac: Dict[str, int] = {}
    for i in adaylar:
        if i["kategori"]:
            sayac[i["kategori"]] = sayac.get(i["kategori"], 0) + 1
    if sayac:
        baskin, adet = max(sayac.items(), key=lambda x: x[1])
        if adet >= 3 and adet >= 0.5 * sum(sayac.values()):
            kalan = []
            for i in adaylar:
                if i["kategori"] and i["kategori"] != baskin:
                    ele(i, f"Farklı kategori ({i['kategori'].replace('-', ' ')})")
                else:
                    kalan.append(i)
            adaylar = kalan
    # Aşırı düşük fiyat: aksesuar, parça veya kapora (medyanın %30'u altı)
    if len(adaylar) >= 5:
        med = median(i["fiyat"] for i in adaylar)
        kalan = []
        for i in adaylar:
            if i["fiyat"] < DUSUK_FIYAT_ORANI * med:
                ele(i, f"Fiyat medyanın %{round(100 * i['fiyat'] / med)}'i; aksesuar, parça veya kapora olabilir")
            else:
                kalan.append(i)
        adaylar = kalan

    # Lensli set / kit: çıplak gövdeyle aynı medyana kıyaslanmaz (yalnızca telefon/tablet dışı aramalarda)
    set_kontrol = model_bul(sorgu, marka_bul(sorgu)) is None and not SET_DESENI.search(_katla(sorgu))
    for i in adaylar:
        i["set"] = bool(set_kontrol and SET_DESENI.search(_katla(i.get("baslik") or "")))

    ana = [i["fiyat"] for i in adaylar if not i["set"]]
    fiyatlar = [i["fiyat"] for i in adaylar]
    st = _log_istatistik(ana or fiyatlar)
    gruplar: Dict[Tuple, List[float]] = {}
    for i in adaylar:
        gruplar.setdefault((i["set"], i.get("hafiza_gb")), []).append(i["fiyat"])
    setler = [i["fiyat"] for i in adaylar if i["set"]]

    kopyalar = supheli.kopya_haritasi(adaylar)
    kartlar = []
    for i in adaylar:
        maddeler = ozellik_puanlari(i)
        set_uygun = True
        if i["set"]:
            if len(setler) >= en_az_kiyas:
                kiyas, kiyas_adi = median(setler), "lensli set ilanlarının medyanı"
            else:
                kiyas, kiyas_adi, set_uygun = None, None, False
        else:
            grup = gruplar.get((False, i.get("hafiza_gb"))) or []
            temel = ana or fiyatlar
            if i.get("hafiza_gb") and len(grup) >= en_az_kiyas:
                kiyas, kiyas_adi = median(grup), f"{i['hafiza_gb']} GB ilanların medyanı"
            elif len(temel) >= en_az_kiyas:
                kiyas = median(temel)
                kiyas_adi = "gövde/tek ürün ilanlarının medyanı" if setler else "tüm uygun ilanların medyanı"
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
        elif i["set"]:
            maddeler.insert(0, {"puan": 0, "metin": "Lensli set; kıyas için yeterli set ilanı yok, öneriye alınmadı",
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
            "uygun": supheli.seviye(sup_skor) != "yüksek" and set_uygun, "hasarli": hasarli,
            "aciklama_var": bool((i.get("aciklama") or "").strip()), "set": i["set"], "kategori": i.get("kategori"),
        })

    kartlar.sort(key=lambda k: (-k["puan"], k["fiyat"]))
    uygunlar = [k for k in kartlar if k["uygun"]]
    # Aranan şey gövde/tek ürünse öneri gövdelerden; en iyi lensli set ayrıca gösterilir.
    tekler = [k for k in uygunlar if not k["set"]]
    set_adaylari = [k for k in uygunlar if k["set"]]
    oneri = (tekler or uygunlar or [None])[0]
    en_iyi_set = set_adaylari[0] if (tekler and set_adaylari) else None
    if oneri and not oneri["aciklama_var"]:
        # Açıklaması okunmamış ilan önerilirse güven düşük: kullanıcı ilanı açıp doğrulamalı (detay okunur)
        oneri = dict(oneri, dogrulanmadi=True)
    temiz = [k for k in (tekler or uygunlar) if not k["hasarli"] and k["supheli"] == "düşük"]
    en_ucuz = min(temiz, key=lambda k: k["fiyat"]) if temiz else None
    kaynaklar: Dict[str, int] = {}
    for k in kartlar:
        kaynaklar[k["kaynak"]] = kaynaklar.get(k["kaynak"], 0) + 1
    return {
        "sorgu": sorgu,
        "model": model_bul(sorgu, marka_bul(sorgu)),
        "oneri_dogrulanmadi": bool(oneri and oneri.get("dogrulanmadi")),
        "ilan_sayisi": len(kartlar),
        "istatistik": st,
        "oneri": oneri,
        "en_ucuz": en_ucuz if (en_ucuz and oneri and en_ucuz["id"] != oneri["id"]) else None,
        "en_iyi_set": en_iyi_set,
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
        if s.get("oneri_dogrulanmadi"):
            out.append("Not: Bu ilanın açıklaması okunmadı; almadan önce ilanı açıp hasar ve garantiyi kontrol edin.")
    if s["en_ucuz"]:
        out += ["", kart(s["en_ucuz"], "En ucuz kusursuz ilan")]
    if s.get("en_iyi_set"):
        out += ["", kart(s["en_iyi_set"], "En iyi lensli set")]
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
        "shutter": {"5000_alti": 5, "20000_alti": 3, "50000_alti": 0, "100000_alti": -3, "ustu": -8},
        "urun_yasi": {"6_ay_ve_alti": 3, "12_ay_ve_alti": 1},
        "dusuk_fiyat_orani": DUSUK_FIYAT_ORANI,
        "lensli_set_ayri_kiyas": True,
        "supheli_carpan": -0.6,
    }
