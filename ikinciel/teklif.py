"""En iyi teklif motoru (K-31).

Alıcı açısından "en makul en iyi teklif": her ilana 50 puandan başlanır, başlık ve açıklamadan
çıkarılan özellikler ile benzer ilanlara göre fiyat konumu artı/eksi puan ekler. Her puanın
Türkçe gerekçesi vardır. Yanlış model, aksesuar ve yüksek şüpheli ilanlar öneriye girmez.
"""

import math
import re
from bisect import bisect_left
from functools import lru_cache
from statistics import median
from typing import Dict, List, Optional, Tuple

from . import alanlar as alan_mod, deger as deger_mod, egilim as egilim_mod, kategori as kat_mod, pazarlik, renk as renk_mod, supheli, tur as tur_mod, yazilis
from . import dislama as dis_mod, istek as istek_mod, objektif as obj_mod, ozellik as ozellik_mod, secenek as secenek_mod
from .fiyat import ceyrek, istatistik
from .normalize import SIFIR_GIBI, hafiza_bul, sifir_degil, katla, marka_bul, model_bul

TABAN = 50
MOTOR_SURUMU = 24  # puanlama kuralları değişince artırılır (dışa aktarımlar karşılaştırılabilsin)
_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


@lru_cache(maxsize=50_000)
def _katla_onbellek(metin: str) -> str:
    return katla(metin).translate(_ASCII)


def _katla(metin: str) -> str:
    """Eşleştirme için Türkçe harfleri ASCII'ye indirir ("değişti" → "degisti"). Aynı metin (başlık, açıklama)
    bir puanlamada onlarca kez katlanıyordu; önbellekli (V10, K-70)."""
    return _katla_onbellek(metin or "")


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
                     "darbe izi", "darbe almis", "darbeler", "darbe var", "ufak darbe", "vuruk", "kasada darbe"), -15, "Deformasyon, ezik veya darbe izi var"),
    ("ekran_degisim", ("ekrani degisti", "ekran degisti", "ekrani degismis", "ekran degismis", "ekran degisimi",
                       "ekrani degistirildi", "ekran yenilendi", "yan sanayi ekran", "muadil ekran", "oled degil"), -14,
     "Ekranı değişmiş (orijinal ekran olmayabilir)", {"telefon", "tablet", "saat"}),
    ("degisen", ("ekrani degisti", "ekran degisti", "batarya degisti", "pil degisti", "degisen parca",
                 "orjinal degil", "orijinal degil", "servis gordu", "tamir gordu", "yan sanayi"), -8,
     "Parça değişmiş veya tamir görmüş"),
    ("cizik", ("cizik", "ciziklik", "kilcal", "sıyrık", "siyrik"), -6, "Çizik veya sıyrık var"),
]
TEMIZ = ("ciziksiz", "kiriksiz", "kusursuz", "sorunsuz", "hatasiz", "hicbir sorunu yok", "hicbir kusuru yok",
         "tertemiz", "jilet gibi", "sifir ayarinda")


def _hasar_bul(metin: str, kat: str = "genel") -> Tuple[List[Tuple[str, int, str]], bool]:
    """Hasar bulguları ve 'olumsuzlanmış hasar' (ör. 'çizik yok') olup olmadığı."""
    bulgular, olumsuzlanan = [], False
    for kayit in HASARLAR:
        anahtar, kokler, puan, gerekce = kayit[:4]
        if len(kayit) > 4 and kat not in kayit[4]:
            continue
        if anahtar == "degisen" and any(b[0] == "ekran_degisim" for b in bulgular):
            # ekran değişimi zaten ayrı sayıldı: aynı ifade ikinci kez "parça değişmiş" sayılmaz
            kokler = tuple(k for k in kokler if "ekran" not in k)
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


GARANTI_EGRISI = [(3, 5), (6, 7), (12, 9), (24, 12)]  # ay sınırının altı → puan; 24 ay ve üstü 14 (K-42)


def _garanti_puani(ay: int) -> int:
    for sinir, puan in GARANTI_EGRISI:
        if ay < sinir:
            return puan
    return 14


def _garanti(metin: str) -> Optional[Tuple[int, str]]:
    """Garanti; süre yazıyorsa süreye göre ölçeklenir: 3 aydan az +5, 3–5 ay +7, 6–11 ay +9, 1 yıl +12, 2 yıl+ +14."""
    metin = re.sub(r"garanti(?=\s+kimden)", "", metin)  # ilan tablosunda boş bırakılmış alan (K-91)
    if not re.search(r"garanti", metin):
        return None
    if re.search(r"garanti(si)?\s*(yok|bitti|bitmis|sona erdi|disi|kalmadi)|garantisiz", metin):
        return (-2, "Garantisi yok veya bitmiş")
    ay = re.search(r"(\d{1,2})\s*ay(lik)?\s*(daha\s*)?(garanti|garantisi)", metin) or \
        re.search(r"(\d{1,2})\s*ay\b[^.\n]{0,35}garanti", metin) or \
        re.search(r"garanti(si)?[^.\n]{0,25}?(\d{1,2})\s*ay\b", metin)
    if ay:
        n = int(ay.group(1) if ay.re.pattern.startswith("(") else ay.group(2))
        if 0 < n <= 36:
            return (_garanti_puani(n), f"Garantisi var ({n} ay)")
    sure = re.search(r"(\d)\s*yil(lik)?\s*(daha\s*)?(sony\s*|resmi\s*|turkiye\s*|eurasia\s*)*(garanti|garantisi)", metin) or \
        re.search(r"garanti(si)?[^.\n]{0,25}?(\d)\s*yil", metin) or \
        re.search(r"(\d)\s*yil(lik)?\s+(?:(?:magaza|firma|sirket|dukkan|servis|bayi)\w*\s+(?:tarafindan\s+|olarak\s+)?)"
                  r"(garanti|garantisi)", metin)
    if sure:
        n = int(sure.group(1) if sure.re.pattern.startswith("(") else sure.group(2))
        if 0 < n <= 5:
            return (_garanti_puani(12 * n), f"Garantisi var ({n} yıl)")
    yil = re.search(r"(20[2-4]\d)\s*(yilina|'?e|'?a|sonuna)?\s*kadar\s*garanti", metin)
    if yil:
        from datetime import date
        kalan = (int(yil.group(1)) - date.today().year) * 12 + 6
        return (_garanti_puani(max(1, kalan)), f"Garantisi {yil.group(1)} yılına kadar")
    if re.search(r"ithalatci[^.\n]{0,15}garanti", metin) and not re.search(r"(apple|resmi) turkiye", metin):
        # İthalatçı garantisi üreticinin Türkiye garantisi değildir (yurt dışı cihazlarda yaygın, K-50)
        return (5, "İthalatçı garantili, süresi yazmıyor")
    if re.search(r"(resmi|turkiye|distributor|eurasia)[^.\n]{0,15}garanti", metin):
        return (8, "Resmi (Türkiye) garantili, süresi yazmıyor")
    if re.search(r"garanti(si)?\s*(devam|suruyor)", metin):
        return (7, "Garantisi devam ediyor, süresi yazmıyor")
    return (6, "Garantili, süresi yazmıyor")


# Kullanışlı ekstralar (fotoğraf makinesi ve genel): satıcının değer kattığı aksesuarlar; toplam en çok +6 (K-42)
EKSTRALAR = [
    (r"(yedek|ekstra|ilave|ek|fazladan|2|iki|3|uc)\s*(adet\s*)?(orijinal\s*|orjinal\s*)?(batarya|pil)\b"
     r"|\b[2-4]\s*x\s*[a-z0-9-]*\s*(batarya|pil)|\b(batarya|pil)lar", 3, "yedek batarya"),
    (r"sarj (aleti|cihazi|unitesi|istasyonu|adaptoru)|harici sarj|dual sarj|cift sarj", 1, "şarj aleti"),
    (r"\bcanta(si|li|siyla)?\b", 1, "çanta"),
    (r"hafiza karti|sd kart|\bsd\b.{0,10}kart|sandisk|lexar", 1, "hafıza kartı"),
    (r"\bcage\b|\bkafes|smallrig", 2, "kafes (cage)"),
    (r"\bgimbal|\btripod|\bfiltre", 1, "ek ekipman"),
]


def _ekstralar(metin: str) -> Optional[Tuple[int, str]]:
    bulunan, toplam = [], 0
    for desen, puan, ad in EKSTRALAR:
        if re.search(desen, metin):
            bulunan.append(ad)
            toplam += puan
    if not bulunan:
        return None
    return (min(6, toplam), "Ekstralar: " + ", ".join(bulunan))


OZELLIKLER = [
    # (desen, puan, gerekçe) — katlanmış metin üzerinde
    (r"faturasiz|faturasi yok", -4, "Faturası yok"),
    (r"faturali|faturasi (var|mevcut)|fatura(si)? ile|e-?fatura", 4, "Faturası var"),
    (r"kutusuz|kutusu yok", -2, "Kutusu yok"),
    (r"kutulu|kutusu (var|mevcut|ile|duruyor)|kutusuyla|full kutu|tam kutu|kutusu[^.\n]{0,30}mevcut", 3, "Kutusu var"),
    (r"yurt ?disi(ndan)? (cihaz|urun|imei)|imei kayitsiz|kayitsiz|kayit disi", -10, "Yurt dışı / kayıtsız cihaz"),
    (r"imei kayitli|kayitli cihaz|btk kayitli", 3, "IMEI kayıtlı", "imei"),
    (r"\b(s ?pen|kalem(i)? (var|dahil|hediye|ile)|kalemli)", 2, "Kalem dahil", "kalem"),
    (r"klavye(li| dahil| hediye| ile)|kilif(li| dahil| hediye| ile)", 2, "Kılıf/klavye hediye", "kilif"),
]
NOTLAR = [
    (r"takas", "Takas da kabul ediliyor"),
    (r"pazarlik", "Pazarlık payı var deniyor"),
]
# Türkçe ekleriyle: "kılıfı", "kablosu", "adaptörü", "standı" (K-50)
AKSESUAR = re.compile(r"\b(kilif(?!l[iu]\b)\w{0,3}|ekran koruyucu\w{0,2}|koruyucu cam|temperli cam|kapak\w{0,3}|"
                      r"sarj (aleti|cihazi|kablosu|adaptoru|bas\w*|standi)|adaptor\w{0,2}|kablo\w{0,3}|kalem ucu|"
                      r"yedek parca|anakart|lcd|ekran paneli|sadece batarya|sadece kutu|"
                      r"kutusu satilik|stand(?!l[iu]\b)\w{0,2}|lens koruyucu|kamera koruyucu|airtag kilif|kordon\w{0,2}|"
                      r"powerbank|magsafe (cuzdan|sarj|kilif)\w*|kafes(?!l[iu]\b)\w{0,3}|cage|l ?braket\w{0,3}|braket\w{0,3})\b")
# "… + Orijinal MagSafe Kılıf", "kılıf hediye": aksesuar ürünle birlikte veriliyor, ilan ürünün kendisi
AKSESUAR_EK = re.compile(r"((?<![0-9a-z])\+|\bile\b|hediye|dahil|birlikte|yaninda|veriyorum|verilecek)")


# Başlığın sonundaki "aksesuar", "aksesuar seti": satılan şey aksesuardır ("DJI Osmo Action 5 Pro Aksesuar Seti",
# "Osmo Pocket 3 Aksesuar"). Önünde "+", "ile", "ve", "hediye", "full", "ekstra" varsa ürünle birlikte veriliyordur
# ("Combo + Ekstra Aksesuarlar", "Full+Full aksesuar"); "aksesuarlı", "aksesuarlarıyla" eşleşmez (K-85).
AKSESUAR_SONDA = re.compile(r"\baksesuar(lari|lar|i)?(\s+(seti|set|paketi|paket|kiti|kit))?\W*$")
AKSESUAR_SONDA_EK = re.compile(r"((?<![0-9a-z])\+|\b(ile|ve|hediye\w*|dahil|full|ful|ekstra\w*|ek|tum|butun|"
                               r"birlikte|yaninda)\b)")


def aksesuar_mi(baslik_katli: str) -> bool:
    # "SmallRig A7R V / A7 IV / A7S III Kafes": üç ve daha çok modele uyumlu ürün aksesuardır (K-67)
    if baslik_katli.count("/") >= 2 and len(set(m.group(0) for m in BASKA_MODEL.finditer(baslik_katli))) >= 3:
        return True
    son = AKSESUAR_SONDA.search(baslik_katli)
    if son and not AKSESUAR_SONDA_EK.search(baslik_katli[:son.start()][-30:]):
        return True
    m = AKSESUAR.search(baslik_katli)
    if not m:
        return False
    if m.group(0).startswith(("kafes", "cage", "braket", "l braket", "lbraket")) and \
            re.search(r"\b(body|govde|makine\w*|kamera ile)\b", baslik_katli):
        return False  # "A7 III body ve kafes": makine kafesiyle birlikte satılıyor
    once, sonra = baslik_katli[:m.start()], baslik_katli[m.end():m.end() + 25]
    if AKSESUAR_EK.search(once[-30:]) or re.search(r"^\s*(\w+\s+){0,2}(hediye|dahil|ile birlikte|verilecek)", sonra):
        return False
    return True
VARYANTLAR = ("ultra", "fe", "lite", "mini", "pro", "max", "plus", "+", "air", "edge", "ti", "super", "xt", "xtx")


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




def _sayi(metin: str, carpan: Optional[str]) -> int:
    n = float(metin.replace(".", "").replace(",", "."))
    return int(n * (1000 if carpan and carpan.strip() in ("k", "bin") else 1))


def shutter_sayilari(metin: str) -> List[int]:
    """Metindeki tüm deklanşör sayıları (sırayla). sahibinden'in "Çekim Sayısı" alanı ile açıklama farklı
    olabilir: "Çekim Sayısı 3.000" ama açıklamada "Shutter 119K" (K-59)."""
    sayi = r"(\d{1,3}(?:[.]\d{3})+|\d{1,6}(?:,\d)?)"
    kelime = r"(?:shutter|shuter|deklansor|deklanşör|cekim|çekim|klik)"
    desenler = (r"(?:cekim|çekim|shutter|deklansor)\s*sayisi\s*:?\s*" + sayi + r"\s*(k\b|bin\b)?",
                sayi + r"\s*(k|bin)?\s*" + kelime,
                kelime + r"\s*:?\s*" + sayi + r"\s*(k\b|bin\b)?")
    bulunan = []
    for desen in desenler:
        for m in re.finditer(desen, metin):
            ham, carpan = m.group(1), m.group(2)
            if carpan and carpan.strip() == "k" and ham in ("4", "6", "8") and re.search(r"(cekim|çekim)", m.group(0)):
                continue  # "4K çekim": video çözünürlüğü, deklanşör değil
            n = _sayi(ham, carpan)
            if 100 <= n <= 1_000_000:
                bulunan.append((m.start(), n))
    return [n for _, n in sorted(bulunan)]


def _shutter(metin: str) -> Optional[Tuple[int, str]]:
    """Fotoğraf makinesi deklanşör sayısı: "2081 shutter", "61 bin shutter", "shutter 22k",
    "13900 çekimde", "Çekim Sayısı 22.000" (sahibinden özellik alanı). Birden çok farklı sayı yazıyorsa
    yüksek olan kullanılır ve çelişki belirtilir (alan 3.000, açıklama 119 bin: 119 bin)."""
    sayilar = shutter_sayilari(metin)
    if not sayilar:
        return None
    n = max(sayilar)
    en_az = min(sayilar)
    celiski = en_az * 1.5 < n
    omur = shutter_omru(metin)
    oran = n / omur
    # K-55: deklanşör, kalan ömre göre değer. Ömrün %15'i (200 bin ömürde 30 bin) nötr; her %1 fazla kullanım
    # yarım puan (≈ medyanın %0,5'i) düşürür: 75.600 çekim (ömrün %38'i) ≈ −11, 13.900 (%7) ≈ +4.
    puan = max(SHUTTER_EN_AZ, min(SHUTTER_EN_COK, round((SHUTTER_NOTR - oran) * 50)))
    if celiski:
        puan = min(puan, 0)  # ilanda iki farklı sayı: düşük olana güvenilmez, artı puan verilmez
    etiket = f"{n:,}".replace(",", ".")
    ek = f"; tahmini ömrün %{yuzde_iyelik(round(oran * 100))}"
    if celiski:
        ek += f"; ilanda {f'{en_az:,}'.replace(',', '.')} de yazıyor, yüksek olan alındı"
    if oran <= SHUTTER_NOTR:
        return (puan, f"Shutter sayısı düşük ({etiket}{ek})")
    if oran <= 0.25:
        return (puan, f"Shutter sayısı orta ({etiket}{ek})")
    return (puan, f"Shutter sayısı yüksek ({etiket}{ek})")


# Üreticilerin verdiği yaklaşık deklanşör ömrü (çekim). Bilinmeyen modelde 150 bin.
SHUTTER_OMURLERI = [
    (r"\b(a7\s?(c|iii|iv|r\w*|s\w*)|a7c\s?ii|a9\w*|a1\b|zv-?e1\b|eos r[356]\w*|r5|r6|z ?[67]\w*|z8|z9|"
     r"x-?t[345]|x-?h\d|gfx\w*|s5\w*|gh[56]|5d\w*|6d\w*|d8\d0|d7[5-9]0)", 200_000),
    (r"\b(a6[0-7]\d0|zv-?e10|r10|r50|r100|rp\b|z50|zfc|z30|x-?s10|x-?t[23]0|x-?e\d|90d|80d|d7[0-9]00|d500)", 150_000),
    (r"\b(\d{3,4}d\b|d3\d{3}|d5\d{3}|m50|m6\b|a5\d{3}|a3\d{3})", 100_000),
]
SHUTTER_NOTR = 0.15
SHUTTER_EN_COK, SHUTTER_EN_AZ = 5, -20


def yuzde_iyelik(n: int) -> str:
    """'%7'si', '%30'u', '%38'i': sayının Türkçe okunuşuna göre iyelik eki."""
    birler = {1: "i", 2: "si", 3: "ü", 4: "ü", 5: "i", 6: "sı", 7: "si", 8: "i", 9: "u"}
    onlar = {1: "u", 2: "si", 3: "u", 4: "ı", 5: "si", 6: "ı", 7: "i", 8: "i", 9: "ı"}
    if n % 100 == 0:
        return f"{n}'ü" if n else "0'ı"
    ek = birler[n % 10] if n % 10 else onlar[(n // 10) % 10]
    return f"{n}'{ek}"


def shutter_omru(metin: str) -> int:
    for desen, omur in SHUTTER_OMURLERI:
        if re.search(desen, metin):
            return omur
    return 150_000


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


def ozellik_puanlari(ilan: Dict, kat: str = "genel") -> List[Dict]:
    """Başlık + açıklamadan artı/eksi maddeler (fiyat ve şüphe hariç). kat: ürün kategorisi (K-48)."""
    metin = _katla(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
    maddeler = []
    if kat == "arac":  # V15 (K-75): yıl, km, Tramer, boya/değişen; elektronik kuralları uygulanmaz
        from . import arac as arac_mod
        maddeler = arac_mod.puanlar(ilan, metin)
        g = _garanti(metin)
        if g:
            maddeler.append({"puan": g[0], "metin": g[1], "tur": "garanti"})
        for desen, gerekce in NOTLAR:
            if re.search(desen, metin):
                maddeler.append({"puan": 0, "metin": gerekce, "tur": "not"})
        dusus = egilim_mod.ilan_dususu(ilan.get("fiyat_gecmisi") or [])
        if dusus:
            maddeler.append({"puan": 0, "metin": f"Fiyatı düşürülmüş: {tl_bicim(dusus['ilk'])} → {tl_bicim(dusus['son'])} "
                                                f"({dusus['kez']} kez, ilk kayıt {dusus['ilk_zaman']})", "tur": "gecmis"})
        if not (ilan.get("aciklama") or "").strip():
            maddeler.append({"puan": -2, "metin": "Açıklama okunmadı; hasar kaydı bilinmiyor", "tur": "bilgi"})
        return maddeler
    hasarlar, olumsuzlanan = _hasar_bul(metin, kat)
    for _, puan, gerekce in hasarlar:
        maddeler.append({"puan": puan, "metin": gerekce, "tur": "hasar"})
    ozel = kat_mod.ozel_puanlar(metin, kat)
    # Kategoriye özel hasar (ekran değişimi, iCloud kilidi...) varken "kusursuz" artısı verilmez
    hasarlar = hasarlar + [("ozel", m["puan"], m["metin"]) for m in ozel if m["tur"] == "hasar"]
    if not hasarlar and (olumsuzlanan or any(t in metin for t in TEMIZ)):
        maddeler.append({"puan": 6, "metin": "Kusursuz/çiziksiz deniyor", "tur": "durum"})
    durum = ilan.get("durum")
    if durum == "sifir":
        # "sıfır gibi/niyetine", "sıfır aldım", "Durumu İkinci El": kullanılmış üründür (K-42)
        durum = sifir_degil(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}") or durum
    if durum in DURUM_PUANI and not (durum in ("hasarli", "orta") and hasarlar) and not (durum == "cok_iyi" and not hasarlar and (olumsuzlanan or any(t in metin for t in TEMIZ))):
        p, g = DURUM_PUANI[durum]
        maddeler.append({"puan": p, "metin": g, "tur": "durum"})
    g = _garanti(metin)
    if g:
        maddeler.append({"puan": g[0], "metin": g[1], "tur": "garanti"})
    goruldu = set()
    for kayit in OZELLIKLER:
        desen, puan, gerekce = kayit[:3]
        if len(kayit) > 3 and not kat_mod.kural_acik(kayit[3], kat):
            continue
        anahtar = gerekce.split()[0]
        if anahtar in goruldu:
            continue
        if re.search(desen, metin):
            goruldu.add(anahtar)
            maddeler.append({"puan": puan, "metin": gerekce, "tur": "ozellik"})
    p = _pil(metin) if kat_mod.kural_acik("pil", kat) else None
    if p:
        maddeler.append({"puan": p[0], "metin": p[1], "tur": "pil"})
    for fonk, tur in ((_shutter, "shutter"), (_yas, "yas"), (_ekstralar, "ekstra")):
        if tur == "shutter" and not kat_mod.kural_acik("shutter", kat):
            continue
        sonuc = fonk(metin)
        if sonuc:
            maddeler.append({"puan": sonuc[0], "metin": sonuc[1], "tur": tur})
    maddeler.extend(ozel)
    for desen, gerekce in NOTLAR:
        if re.search(desen, metin):
            maddeler.append({"puan": 0, "metin": gerekce, "tur": "not"})
    dusus = egilim_mod.ilan_dususu(ilan.get("fiyat_gecmisi") or [])
    if dusus:
        # Puan değiştirmez (fiyat zaten kıyasta); pazarlık payı ve izleme için bilgi (V1, K-61)
        maddeler.append({"puan": 0, "metin": f"Fiyatı düşürülmüş: {tl_bicim(dusus['ilk'])} → {tl_bicim(dusus['son'])} "
                                            f"({dusus['kez']} kez, ilk kayıt {dusus['ilk_zaman']})", "tur": "gecmis"})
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


@lru_cache(maxsize=2_000)
def _sorgu_kelimeleri_t(sorgu: str) -> tuple:
    s = arti_ayir(_katla(sorgu))
    return tuple(w for w in re.split(r"[^\w]+", s) if w)


def _sorgu_kelimeleri(sorgu: str) -> List[str]:
    return list(_sorgu_kelimeleri_t(sorgu or ""))


def _esnek(kelime: str) -> str:
    """'a7c' için 'A 7 C', 'A7-C', 'a.7c' gibi yazımları da yakalayan desen (harf-rakam karışık kelimeler)."""
    return r"(?<![a-z0-9])" + r"[\s\-.]?".join(re.escape(c) for c in kelime) + r"(?![0-9]{2})"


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
                   r"(?![\w.,])(?!\s*(mm|gb|tb|adet|yil|ay|x\b|inc|inç|in\b|mp|\"|cm|kg|gun))", degis, metin)
    return metin


@lru_cache(maxsize=2_000)
def _kod_markasi(sorgu: str) -> Optional[str]:
    """Model numarası kısaltmayla yazılan markalar (scooter, ev aleti…). Telefon ve kamerada "SM-", "a7" kodun kendisidir."""
    return tur_mod.marka(tur_mod.k(sorgu)) if kat_mod.kategori_bul(sorgu) in ("bisiklet", "genel", "ev_aleti") else None


_GENEL_SOZ = {"telefon", "telefonu", "cep", "akilli", "gb", "tb", "gblik", "renk", "renkli", "model", "marka", "plus", "ve", "ile", "icin", "bir", "5g", "4g"}


def _serbest_soz(sorgu: str) -> Tuple[Tuple[str, ...], str]:
    """Telefon modeli tanınınca ilan modelinden denetlenir, aramada kalan sözler ("değişensiz", "pil 100") hiç okunmuyordu.
    Modelin, hafızanın ve rengin dışında kalan söz ayrılır: yazan ilan öne geçer, yoksa bulunamadığı söylenir (K-91)."""
    model = model_bul(sorgu or "")
    if not model or kat_mod.kategori_bul(sorgu) != "telefon" or aksesuar_sorgusu(renk_mod.renk_ayir(sorgu)[1]):
        return (), sorgu
    kalan = renk_mod.renk_ayir(sorgu)[1]
    bilinen = set(_sorgu_kelimeleri(model)) | OPSIYONEL_KELIMELER | _GENEL_SOZ | SURUM_PENCERE_KELIME | {"iphone"}
    sozler: List[str] = []
    for w in _sorgu_kelimeleri(re.sub(r"(?i)\b\d+\s*(gb|tb)\b", " ", kalan)):
        if w in bilinen or re.sub(r"[^0-9]", "", model) == w:
            continue
        sozler.append(w)
    if not sozler or not re.search(r"[a-z]", " ".join(sozler)):
        return (), sorgu
    # Sözcükler aramadaki yazılışıyla çıkarılır; model, hafıza ve renk yerinde kalır
    cikan = [w for w in sorgu.split() if _sorgu_kelimeleri(w) and all(x in sozler for x in _sorgu_kelimeleri(w))]
    sade = " ".join(w for w in sorgu.split() if w not in cikan)
    return ((" ".join(cikan),), sade) if cikan and model_bul(sade) == model else ((), sorgu)


# Ürünün ya da satışın durumunu anlatan Türkçe ekler: "pazarlıksız", "hediyeli", "öğrenciden". Model adı bu ekleri almaz (K-95)
_DURUM_EKI = re.compile(r"[a-z]{3,}(?:s[iu]z|l[iu])|[a-z]{5,}(?:[dt][ae]n)")
_DURUM_SOZU = {"orijinal", "orjinal", "saglam", "hediye", "kargo", "elden", "nakit", "kapora"}
_BOS_SOZ = {"sadece", "yalnizca", "only", "acele", "kelepir", "temiz", "satilik", "ucuz", "uygun", "firsat", "hesapli"}  # ürünü anlatmaz
_EK_DEGIL = {"diskli", "disksiz", "motorlu", "lensli", "lenssiz", "objektifli", "objektifsiz", "kitli", "gimbalsiz", "tripodlu", "hucresel", "simli"}


def _belirli_urun(sorgu: str) -> bool:
    """Model kodu ("sony a7c") ya da marka + seri adı ("dji neo") yazan arama."""
    return yazilis.model_kodu_var(_katla(sorgu)) or \
        bool(tur_mod.marka(tur_mod.k(sorgu)) and not tur_mod.marka_sorgusu_mu(sorgu) and not tur_mod.tur_sorgusu_mu(sorgu))


def _durum_sozu(sorgu: str) -> Tuple[Tuple[str, ...], str]:
    """Telefon dışındaki üründe tanınmayan tek söz bütün ilanları eliyordu ("sony a7c takassız" → 0 ilan). Durum anlatan söz modelden
    ayrılır, telefonda olduğu gibi yazan ilan öne geçer, yoksa bulunamadığı söylenir (K-95). Model ya da nesil olabilecek söz ayrılmaz."""
    if not sorgu or kat_mod.kategori_bul(sorgu) == "telefon" or tur_mod.tur_sorgusu_mu(sorgu) or \
            aksesuar_sorgusu(renk_mod.renk_ayir(sorgu)[1]) or not _belirli_urun(sorgu):
        return (), sorgu
    renkler = renk_mod.renk_ayir(sorgu)[1].split()
    cikan, bos = [], []
    for w in sorgu.split():
        k = _katla(w).strip(".,!-")
        if k in _BOS_SOZ:
            bos.append(w)
            continue
        if k in _DURUM_SOZU:
            cikan.append(w)
            continue
        if k in _EK_DEGIL or k in tur_mod.NITELEYICI or k in tur_mod.KUME_DOLGU or tur_mod.marka(k) or w not in renkler:
            continue
        if _DURUM_EKI.fullmatch(k):
            cikan.append(w)
    sade = " ".join(w for w in sorgu.split() if w not in cikan + bos)
    return (tuple(cikan), sade) if cikan + bos and _belirli_urun(sade) else ((), sorgu)


def aramayi_coz(sorgu: str, basliklar: Tuple[str, ...] = ()) -> Tuple[Tuple[str, ...], str]:
    """Yazılan arama → (durum sözcükleri, ortak biçimdeki arama). "dji pocket 3 kutulu" → (("kutulu",), "dji pocket 3").
    basliklar: taranan başlıklar (katlanmış); "dji neo 3 batarya" içindeki 3'ün adet mi model numarası mı olduğunu gösterir (K-98)."""
    sorgu = istek_mod.urun(sorgu)
    sorgu = re.sub(r"(?i)%\s?(\d{2,3})\s+(pil|batarya)\w*|(pil|batarya)\w*\s+%\s?(\d{2,3})",
                   lambda m: f"pil {m.group(1) or m.group(4)}", sorgu)  # "%100 pil" = "pil 100" (K-93)
    adet, sorgu = ozellik_mod.adet_ayir(sorgu, basliklar)
    olcu, sorgu = ozellik_mod.olculer(sorgu)
    nitel, sorgu = ozellik_mod.tur_sozleri(sorgu)
    nitel = tuple(dict.fromkeys(adet + olcu + nitel))
    ilk, sade = ozellik_mod.ozellik_ayir(sorgu)
    s = yazilis.sorgu_ortak(sade)
    sonra, kalan = ozellik_mod.ozellik_ayir(s)  # rakamı sözcükle yazılmış model ("a7 üç kutulu") ancak şimdi tanınır
    if sonra:
        s = yazilis.sorgu_ortak(kalan)
    ilk = nitel + tuple(o for o in ilk if o not in nitel)
    ozellikler = ilk + tuple(o for o in sonra if o not in ilk)
    soz, s = _serbest_soz(s)
    ozellikler += soz
    soz, s = _durum_sozu(s)
    ozellikler += soz
    if s and _kod_markasi(s):
        k = _katla(s)
        d = yazilis.kod_sadelestir(k, _kod_markasi(s))
        s = d if d != k else s
    return ozellikler, s


def baslik_hazirla(baslik: str, sorgu: str) -> str:
    """Eşleştirme için başlık: Türkçe katlama, + ayrımı, 'alpha 7c' → 'a7c', aralıklı model yazımı, nesil."""
    b = _katla(baslik)
    if kat_mod.kategori_bul(sorgu) in ("fotograf", "lens"):
        b = b.replace("+", " + ")  # "A6400+16-50", "a73+35 mm": makinelerin "plus" sürümü yok, "+" hep "ile"dir (K-92)
    b = arti_ayir(b)
    # "17 e simli", "e-fatura": "e" bir model harfi (17e) değil, sonraki kelimenin parçasıdır (K-88)
    b = re.sub(r"(?<![a-z0-9])e[\s-]+(?=(sim|fatura|devlet|arsiv))", "e", b)
    # Yazılış farkları (nesil, seri adı, sürüm adı, sayı sözcükleri) aramayla aynı işlevden geçer (K-89)
    b = yazilis.ilan_metni(b, kat_mod.kategori_bul(sorgu) in ("fotograf", "lens"))
    qw = _sorgu_kelimeleri(sorgu)
    b = yazilis.ilan_kodu(b, qw, _kod_markasi(sorgu))
    # Başlıkta yanlış yazılmış seri adı: "dji osmo aciton 3" (K-91)
    b = yazilis.seri_duzelt(b, qw)
    for w1, w2 in zip(qw, qw[1:]):
        # "air 2s" aramasında "AIR2S", "mini 4" aramasında "mini4" (K-87)
        if re.fullmatch(r"[a-z]{2,}", w1) and re.match(r"\d", w2):
            b = re.sub(rf"\b{re.escape(w1)}{re.escape(w2)}(?![a-z0-9])", f"{w1} {w2}", b)
    for w in qw:
        if re.search(r"\d", w) and re.search(r"[a-z]", w) and len(w) <= 8:
            b = re.sub(_esnek(w), w, b)
    return " " + _nesil(b) + " "


BELIRSIZ = "Model başlıkta yok"
SURUM_PENCERE_KELIME = set(("ultra", "fe", "lite", "mini", "pro", "max", "plus", "air", "edge", "ti", "super", "xt",
                            "xtx", "ii", "iii", "iv"))
SERI_DISI = {"sifir", "temiz", "satilik", "acil", "az", "kullanilmis", "orijinal", "orjinal", "yeni", "garantili",
             "hatasiz", "kutulu", "faturali", "body", "govde", "kit", "set", "tertemiz", "model", "marka", "ve", "ile", "icin", "the"}


# "DEVİR 15", "pil 92", "%93": sayı bir ölçümün değeridir, model numarası değildir (K-88)
OLCU_ONCE = re.compile(r"(%|\b(devir\w*|dongu\w*|cycle|pil\w*|batarya\w*|sarj\w*|saglik|sagligi|shutter|deklansor|cekim|"
                       r"taksit|garanti\w*|menzil\w*|hiz|son|km|fiyat|yas))\s*[:=%]?\s*$")
SURE_SONRA = r"\s*(ay|aylik|gun|gunluk|yil|yillik|hafta|haftalik|saat|saatlik|adet|tane|defa|kez|kere|taksit|devir|dongu|bataryali|pilli)\b"  # "Avata 2 … (3 bataryalı)" Avata 3 değildir (K-95)
BIRIM_SONRA = r"\s*(gb|tb|mah|mp|w|watt|v|volt|km|kg|tl|bin|inc|inch|hz|fps|mm|cm)\b"


def sayi_model_mi(b: str, w: str, sorgu: str = "", aralik: bool = True, birim: bool = False, harf: bool = False) -> bool:
    """Sorgudaki sayı başlıkta model numarası olabilecek biçimde geçiyor mu? Süre/adet ("13 ay", "3 adet"), ölçüm
    ("devir 15", "%93") ve ondalık sayının parçası ("6.5 inç" içindeki 5) sayılmaz (K-87, K-88).
    aralik: "28-70" gibi aralıklar geçerli mi (objektif); birim: ardından ölçü birimi gelen sayı da elensin mi;
    harf: harfe bitişik yazım ("mini4") geçerli mi."""
    ondalik = bool(re.search(rf"\d[.,]{w}(?!\d)|(?<!\d){w}[.,]\d", _katla(sorgu)))
    on, arka = (r"(?<![0-9])", r"(?![0-9])") if harf else (r"(?<![a-z0-9])", r"(mm)?(?![a-z0-9])")
    for m in re.finditer(on + re.escape(w) + arka, b):
        once, sonra = b[:m.start()], b[m.end():]
        if not ondalik and (re.search(r"\d[.,]$", once) or re.match(r"[.,]\d(?!\d)", sonra)):
            continue
        if re.match(SURE_SONRA, sonra) or (birim and re.match(BIRIM_SONRA + r"|\s*\"", sonra)):
            continue
        if re.search(r"[(+|/,]\s*$", once) and re.match(r"\s*(batarya|pil|kumanda|lens|objektif|filtre)", sonra):
            continue  # "Avata 2 Fly More Combo (3 Pil)", "+ 2 batarya": yanında verilenlerin sayısı (K-95)
        # "scooter 5 10 defa binildi", "4-5 yaş", "14 15 günlük": aralığın ilk sayısı ("action 4 2 aylık" değil)
        ar = re.match(r"(\s*-\s*|\s+)(\d{1,3})(?=" + SURE_SONRA + r"|\s*yas\b)", sonra)
        if ar and w.isdigit() and ("-" in ar.group(1) or int(ar.group(2)) == int(w) + 1 or
                                   (int(ar.group(2)) > int(w) and re.match(r"\s*(defa|kez|kere)\b", sonra[ar.end():]))):
            continue
        if not aralik and (re.match(r"\s*-\s*\d", sonra) or re.search(r"\d-$", once)):
            continue
        surum = re.match(r"\s*([a-z]+)", sonra)
        if OLCU_ONCE.search(once) and not (surum and surum.group(1) in SURUM_PENCERE_KELIME):
            continue
        return True
    return False


# Aramanın kendisi bir aksesuar ya da parçaysa ("iphone 17 pro max kılıf", "dji mini 4 pro batarya"): aranan parça →
# ilanda geçebilecek yazımlar. "-lı/-li" eki ("kılıflı", "bataryalı") ürünün kendisini anlatır (K-88).
AKSESUAR_ADLARI = {
    "kilif": r"(kilif|kapak|kapag)", "kapak": r"(kapak|kapag|kilif)", "koruyucu": r"(koruyucu|temperli cam|kirilmaz cam)",
    "cam": r"(koruyucu|temperli cam|kirilmaz cam)", "kablo": r"(kablo)",
    "sarj": r"(sarj (alet|cihaz|adaptor|unite|stand|istasyon|hub|kablo)|adaptor)", "adaptor": r"(adaptor|sarj (alet|cihaz))",
    "kordon": r"(kordon|kayis)", "kayis": r"(kordon|kayis)", "batarya": r"(batarya|pil|aku)", "pil": r"(batarya|pil)",
    "aku": r"(aku|batarya)", "kumanda": r"(kumanda|controller)", "pervane": r"(pervane|propeller)", "filtre": r"(filtre)",
    "kafes": r"(kafes|cage)", "cage": r"(kafes|cage)", "lastik": r"(lastik|lastig)",
    "grip": r"(grip)", "canta": r"(canta)",
}
_AKS_SORGU = re.compile(r"\b(kilif|kapak|kapag|ekran koruyucu|koruyucu|temperli cam|kirilmaz cam|kablo|sarj (?:alet|cihaz|"
                        r"adaptor|unite|stand|istasyon|kablo)|adaptor|kordon|kayis|batarya|pil|aku|kumanda|pervane|filtre|"
                        r"kafes|cage|lastik|lastig|(?:battery )?grip|canta)(?!l[iu]\b)[a-z]{0,4}(\s+(seti|set|orijinal|orjinal|sifir))?\s*$")


@lru_cache(maxsize=2_000)
def aksesuar_sorgusu(sorgu: str) -> Optional[Tuple[str, str]]:
    """("iphone 17 pro max kılıf") → (parçanın başlıktaki deseni, "iphone 17 pro max"). Yalnızca bir cihazın parçası
    aranıyorsa; tek başına "akü" ya da "su filtresi" olağan ürün aramasıdır."""
    s = _katla(renk_mod.renk_ayir(sorgu or "")[1]).strip()
    m = _AKS_SORGU.search(s)
    if not m:
        return None
    cihaz = s[:m.start()].strip()
    if not cihaz or not (re.search(r"\d", cihaz) or model_bul(cihaz, marka_bul(cihaz)) or
                         (tur_mod.marka(tur_mod.k(cihaz)) and len(cihaz.split()) > 1)):
        return None
    ad = m.group(1)
    kok = {"kapag": "kapak", "lastig": "lastik"}.get(ad) or next(a for a in AKSESUAR_ADLARI if a in ad)
    return AKSESUAR_ADLARI[kok], cihaz


def aksesuar_ilani_mi(baslik: str, desen: str, cihaz: str) -> bool:
    """Başlıkta aranan parça satılan şeyin kendisi mi? "+ kılıf", "kılıf hediye", "kılıflı", "pil %92" değildir."""
    b = _katla(baslik)
    if COMBO.search(b):
        return False
    for m in re.finditer(rf"\b{desen}(?!l[iu]\b)[a-z]{{0,5}}\b", b):
        once, sonra = b[:m.start()], b[m.end():]
        if AKSESUAR_EK.search(once[-30:]) or re.search(r"^\s*((\w+\s+){0,2}(hediye\w*|dahil|ile birlikte|verilecek)|var\b|mevcut)", sonra):
            continue
        if re.match(r"\W*(%|\d{1,3}\b(?!\s*(adet|tane|mah|wh|w|v|volt|ah)\b)|saglig\w*|durum\w*|degis\w*|omru|suresi|sorunsuz)", sonra) and \
                re.search(r"batarya|pil|aku", m.group(0)):
            continue
        sayi = re.search(r"\b(\d+)\s*$", once)
        if sayi and sayi.group(1) not in _katla(cihaz).split():
            continue  # "3 batarya": ürünle birlikte verilenlerin sayısı
        return True
    return False


# Seri adının numarasız hali ("dji avata", "dji neo") aranırken "Avata 2", "Avata 360" başka modeldir (K-88)
SERI_KATEGORILERI = {"fotograf", "genel", "konsol", "saat", "kulaklik", "bisiklet", "telefon", "tablet"}


@lru_cache(maxsize=2_000)
def _seri_sozcugu(sorgu: str) -> Optional[str]:
    """Rakamsız model aramasının son sözcüğü ("dji avata" → avata); tür, marka ya da rakamlı aramada None."""
    q = _sorgu_kelimeleri(sorgu)
    if not q or any(re.search(r"\d", w) for w in q) or tur_mod.tur_sorgusu_mu(sorgu) or tur_mod.marka_sorgusu_mu(sorgu) \
            or model_bul(sorgu, marka_bul(sorgu)) or kat_mod.kategori_bul(sorgu) not in SERI_KATEGORILERI:
        return None
    cekirdek = [w for w in q if w not in OPSIYONEL_KELIMELER and not tur_mod.marka(w)]
    son = cekirdek[-1] if cekirdek else ""
    if len(son) < 3 or tur_mod.kok(son) in tur_mod.TUR_KOKLERI or (len(cekirdek) > 1 and son in SURUM_PENCERE_KELIME):
        return None
    return son


def seri_numarasi(baslik: str, sorgu: str) -> Optional[str]:
    """Numarasız seri aramasında başlıktaki seri adının hemen ardındaki model numarası ("avata 360" → "360")."""
    son = _seri_sozcugu(sorgu)
    if not son:
        return None
    m = re.search(rf"(?<![a-z0-9]){re.escape(son)}[\s-]?(?!\d+(gb|tb|w|v|k|mm|cm|mp|hz|kg|ah)(?![a-z]))(\d{{1,3}}[a-z]{{0,2}}|x\d)(?![a-z0-9]|[.,']\d|')"
                  rf"(?!{SURE_SONRA}|{BIRIM_SONRA}|\s*(%|\"|(batarya|pil)l[iu]\b))", baslik_hazirla(baslik, sorgu))
    return m.group(2) if m else None


NESIL_EKI = re.compile(r"[\s-]*(?:(?:s|r|c)[\s-]?(?:ii|iii|iv|v|[2-5])?|ii|iii|iv|v|[2-5]|m[2-5]|(?:mark|mk)\s?(?:ii|iii|iv|v|[2-5])|iki|uc|dort)(?![a-z0-9/]|[.,]\d|\s*(?:adet|ad|tane|ay|aylik|"
                       r"yil|yillik|gun|gunluk|x|batarya|pil|lens\w*|objektif\w*|bin|k)\b)")


def _nesil_eki(b: str, son: str) -> Optional[str]:
    """Tek rakamlı makine kodunun ("a7") ardındaki nesil/seri eki: "a7 3", "a7-II", "a7 SII" başka modeldir (K-88)."""
    if not re.fullmatch(r"[a-z]{1,2}\d", son):
        return None
    m = re.search(rf"(?<![a-z0-9]){re.escape(son)}(?![a-z0-9])", b)
    e = NESIL_EKI.match(b[m.end():]) if m else None
    return e.group(0).strip(" -") if e else None


def _aciklamada_surum(ac: str, sorgu: str) -> Optional[str]:
    """Başlıkta model yokken açıklamadaki model adının ardında sorguda olmayan sürüm/nesil ("Model Alpha a7 II")."""
    q = _nesil(" ".join(_sorgu_kelimeleri(sorgu))).split()
    son = q[-1]
    for m in re.finditer(rf"(?<![a-z0-9]){re.escape(son)}(?![a-z0-9])", ac):
        pencere = ac[m.end():m.end() + 12]
        f = re.match(r"\s*-?\s*(ii|iii|iv|pro|max|plus|mini|ultra|lite|air)\b", pencere)
        ek = f.group(1) if f else _nesil_eki(ac[m.start():m.end() + 12], son)
        if ek and ek not in q:
            return ek
    return None


def _aciklamada_var(ac: str, q: List[str]) -> bool:
    """Açıklama aranan modeli yazıyor mu? Kısa numara ve nesil ("3", "iii") modelin önceki sözcüğünün ardında geçmeli:
    "3 adet batarya" ya da başka bir modelin "iii"si kanıt değildir (K-89)."""
    onceki = None
    for w in q:
        kisa = w in ("ii", "iii", "iv", "v", "vi", "vii") or (w.isdigit() and len(w) <= 2)
        if kisa and onceki and re.search(r"[a-z]", onceki) and not (w.isdigit() and tur_mod.marka(onceki)):
            desen = rf"(?<![a-z0-9]){re.escape(onceki)}[\s\-]*{w}(?![a-z0-9])"
        else:
            desen = rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])"
        if not re.search(desen, ac):
            return False
        onceki = w
    return True


def _aciklama_celiskisi(ac: str, sorgu: str) -> Optional[str]:
    """Satıcının açıklamada yazdığı ilk gövde aranandan farklıysa o gövde: metin "Sony A7 S2 satılıktır", Model alanı "a7 II"
    olan ilan A7 II sayılmaz. "a7s ii'ye geçmek için" satılan ürünü anlatmaz. Tek rakamlı gövde kodlarında denetlenir (K-90)."""
    aranan = _GOVDE_ADI.search(yazilis.ilan_metni(_katla(sorgu)))
    ilk = next((m for m in _GOVDE_ADI.finditer(ac) if not _BASKA_GOVDE.match(ac, m.end())), None)
    if aranan and ilk and ilk.group(1)[0] == aranan.group(1)[0] and ilk.group(0).split() != aranan.group(0).split():
        return ilk.group(0)
    return None


_GOVDE_ADI = re.compile(r"(?<![a-z0-9])(a[179][crs]?|z[5-9]|r[1356])(?:\s(?:vii|vi|iv|v|iii|ii))?(?![a-z0-9])")
_BASKA_GOVDE = re.compile(r"[\s'’]*(?:y[ea]|[ea]|[dt][ea]n|il[ea]|gibi|ic[iı]n|alaca\w*|ald[iı]\w*|gec\w*|yukselt\w*|takas\w*)(?![a-z])")


def _marka_kaniti(b: str, q: List[str]) -> bool:
    """Sorgudaki marka başlıkta yoksa ürünü ayırt eden başka kanıt gerekir: harfli model kodu (a7c, m365), seri adı
    (pocket, avata), bitişik geçen ad + numara ("mini 4", "4 pro") ya da odak aralığı. "xiaomi scooter 5" aramasında yalnızca "scooter" ve "5" kanıt değildir (K-88)."""
    def genel(w):
        return tur_mod.kok(w) in tur_mod.TUR_KOKLERI or w in tur_mod.TUR_KOKLERI or w in tur_mod.DOLGU or \
            (w in tur_mod.NITELEYICI and w not in SURUM_PENCERE_KELIME)
    ayirt = [w for w in q if not tur_mod.marka(w) and not genel(w)]
    for w in ayirt:
        if re.search(r"[a-z]", w) and w not in SURUM_PENCERE_KELIME and re.search(rf"(?<![a-z0-9]){re.escape(w)}", b):
            return True
    return any(re.search(rf"(?<![a-z0-9]){re.escape(x)}[\s-]+{re.escape(y)}(?![a-z0-9])", b) for x, y in zip(ayirt, ayirt[1:]))


def _baska_numara(b: str, numara: str) -> Optional[str]:
    """Başlıktaki "numara + sürüm" adlarının hiçbiri aranan numara değilse o adı döner ("17 pro max")."""
    adlar = re.findall(r"(?<![a-z0-9.,])(\d{1,2})\s+(pro max|pro|plus|max|mini|ultra|air|lite|fe)(?![a-z0-9])", b)
    if adlar and all(n != numara for n, _ in adlar):
        return " ".join(adlar[0])
    return None


def _ek_olarak_mi(baslik: str, sorgu: str) -> Optional[str]:
    """Sorgunun asıl kelimeleri başlıkta ilk kez "ile/+" sonrasında geçiyor ve öncesinde başka bir model kodu varsa
    o modeli döner (aranan ürün ek olarak veriliyor)."""
    b = baslik_hazirla(baslik, sorgu)
    cekirdek = [w for w in _sorgu_kelimeleri(sorgu) if w not in OPSIYONEL_KELIMELER and not tur_mod.marka(w)]
    konum = [m.start() for w in cekirdek for m in [re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", b)] if m]
    if not cekirdek or len(konum) < len(cekirdek):
        return None
    once = b[:min(konum)]
    m = re.search(r"\bile\b", once)
    if not m:
        return None
    ana = once[:m.start()]
    kod = re.search(r"\b([a-z]+\s?\d+[a-z0-9]*(\s(pro|max|plus|mini|ii|iii|iv))?)\b", ana)
    return kod.group(1).strip() if kod and not set(kod.group(1).split()) & set(cekirdek) else None


def _hediye_mi(baslik: str, sorgu: str) -> Optional[str]:
    """"yanında iPhone 8 hediyeli": aranan ürün başka bir ürünün hediyesi (K-87)."""
    if re.search(r"hediye", _katla(sorgu)):
        return None
    b = baslik_hazirla(baslik, sorgu)
    cekirdek = [w for w in _sorgu_kelimeleri(sorgu) if w not in OPSIYONEL_KELIMELER and not tur_mod.marka(w)]
    if not cekirdek:
        return None
    son = cekirdek[-1]
    for m in re.finditer(rf"(?<![a-z0-9]){re.escape(son)}(?![a-z0-9])", b):
        if re.match(r"\W*(\w+\W+){0,1}(hediye\w*|bonus)\b|\W{0,2}dahil\b", b[m.end():]) or \
                re.search(r"\byaninda\W+(\w+\W+){0,2}$", b[:m.start()]):
            return "başka bir ürün (aranan hediye olarak veriliyor)"
    return None


def _fazla_surum(b: str, sorgu: str) -> Optional[str]:
    """Aranan son model kelimesinin (hafıza/renk değil) hemen ardındaki iki kelimede sorguda olmayan sürüm adı."""
    q = [w for w in _sorgu_kelimeleri(sorgu) if not re.fullmatch(r"\d+(gb|tb)", w) and w not in OPSIYONEL_KELIMELER]
    if not q:
        return None
    son = q[-1]
    m = re.search(rf"(?<![a-z0-9]){re.escape(son)}(?![a-z0-9])", b)
    if not m:
        return None
    sonra = re.split(r"\s(?:ile|ve|veya)\s|[,|(/]|\s-\s", b[m.end():])[0].split()[:2]
    return next((w for w in sonra if w in SURUM_PENCERE_KELIME and w not in q), None)


def _tek_harf_farki(a: str, b: str) -> bool:
    """İki kelime en çok bir harf ekleme, silme ya da değiştirme kadar mı farklı?"""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a[i:] == b[i + 1:] or (len(a) == len(b) and a[i + 1:] == b[i + 1:])


def _sayi_onu_baska_seri(b: str, q: List[str]) -> Optional[str]:
    """Sorgudaki rakamlı kelimenin başlıkta hemen önündeki kelime sorguda olmayan bir seri adıysa onu döner."""
    for w in q:
        if not re.search(r"\d", w):
            continue
        m = re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", b)
        if not m:
            continue
        onceki = re.findall(r"[a-z]+", b[:m.start()])
        if not onceki or not re.search(rf"\b{onceki[-1]}\s*$", b[:m.start()]):
            return None
        o = onceki[-1]
        if any(_tek_harf_farki(o, x) for x in q if len(x) >= 6):
            return None  # "Nineboot E2", "Seqway E2": markanın yazım hatası (K-88)
        if re.fullmatch(r"[a-z]{2,}l[iu]", o):
            return None  # "Gripli A7iii", "kafesli a7c": birlikte verileni anlatan sıfat, seri adı değil (K-92)
        if re.match(r"sh?[aeu]t+[aeiu]r|deklansor|cekim|garanti|taksit|takas", o):
            return None  # "7505 SHUTTERDA A7C": ölçüm sözcüğü, seri adı değil (K-90)
        if len(o) > 2 and o not in q and o not in OPSIYONEL_KELIMELER and o not in SERI_DISI \
                and o not in tur_mod.DOLGU and not tur_mod.marka(o) and o not in SURUM_PENCERE_KELIME:
            return o
        return None
    return None
BASKA_MODEL = re.compile(r"\b(?![0-9]+(gb|tb|mp|mm|tl|inc|ay|aylik|yil|yillik|gun)\b)([a-z]+[0-9]+[a-z0-9]*|[0-9]+[a-z]+[a-z0-9]*)\b")


# ---- V10 (K-70): aynı ilan aynı aramada her ekran yenilemesinde yeniden ayıklanıp puanlanıyordu. Sonuç yalnızca
# ilanın metin alanlarına ve aramaya bağlı olduğu için önbelleklenir (fiyat ve kıyas her seferinde yeniden hesaplanır).
_ELEME_ONBELLEK: Dict[tuple, Optional[str]] = {}
_OZELLIK_ONBELLEK: Dict[tuple, List[Dict]] = {}
ONBELLEK_SINIRI = 60_000


def _anahtar(i: Dict) -> tuple:
    return (i.get("id"), i.get("baslik"), i.get("url"), i.get("model"), i.get("hafiza_gb"), i.get("aciklama"),
            i.get("durum"), i.get("kaynak"))


def _eleme_onbellekli(i: Dict, sorgu: str) -> Optional[str]:
    a = (sorgu,) + _anahtar(i)
    if a not in _ELEME_ONBELLEK:
        if len(_ELEME_ONBELLEK) > ONBELLEK_SINIRI:
            _ELEME_ONBELLEK.clear()
        _ELEME_ONBELLEK[a] = eleme_nedeni(i, sorgu)
    return _ELEME_ONBELLEK[a]


def _ozellik_onbellekli(i: Dict, kat: str) -> List[Dict]:
    gecmis = tuple((g["fiyat"], g["zaman"]) for g in i.get("fiyat_gecmisi") or [])
    a = (kat, gecmis) + _anahtar(i)
    if a not in _OZELLIK_ONBELLEK:
        if len(_OZELLIK_ONBELLEK) > ONBELLEK_SINIRI:
            _OZELLIK_ONBELLEK.clear()
        _OZELLIK_ONBELLEK[a] = ozellik_puanlari(i, kat)
    return [dict(m) for m in _OZELLIK_ONBELLEK[a]]  # maddeler sonradan değiştiriliyor (deklanşör TL karşılığı)


def eleme_nedeni(ilan: Dict, sorgu: str, parca: bool = True) -> Optional[str]:
    """İlan aranan ürün değilse nedenini döner. Sorgudaki renk ve aksesuar adı modelden ayrı denetlenir (K-88).
    parca=False: başlıkta parça/aksesuar adı geçmesi tek başına eleme nedeni sayılmaz (K-92)."""
    sorgu = aramayi_coz(sorgu)[1]
    renkler, sade = renk_mod.renk_ayir(sorgu or "")
    aks = aksesuar_sorgusu(sade)
    if aks:
        if not aksesuar_ilani_mi(ilan.get("baslik") or "", *aks):
            return "Aranan aksesuar değil (ilan cihazın kendisi ya da başka bir parça)"
        neden = _model_eleme(ilan, aks[1], aksesuar=True)
        if neden == BELIRSIZ:
            neden = "Aranan model başlıkta yok"
    else:
        objektif, govde = obj_mod.objektif_ayir(sade)
        neden = _model_eleme(ilan, govde, parca=parca)
        if objektif and (not neden or (neden == BELIRSIZ and (ilan.get("aciklama") or "").strip())):
            # Gövde tutuyor: aranan objektif ilanda ayrıca aranır (K-90)
            neden = obj_mod.eleme(ilan, objektif, neden == BELIRSIZ) or neden
        sade = govde
    if renkler and not neden:
        ir = renk_mod.ilan_renkleri(ilan, sade, bool(aks))
        if ir and not (ir & renkler):
            return f"Farklı renk ({', '.join(sorted(ir))})"
    return neden


_TAKLIT = re.compile(r"(?<![a-z0-9])(replika\w*|imitasyon\w*|cakma|birebir kopya\w*|a kalite kopya)(?![a-z0-9])(?!\W{1,3}(?:degil|satmi|yok))")
_ANDROIDLI = re.compile(r"(?<![a-z0-9])android\s*(?:islemci|tabanli|sistem|yazilim|isletim)\w*(?!\W{1,3}(?:degil|yok))")


def _taklit(ilan: Dict, sorgu: str) -> Optional[str]:
    """Satıcının taklit olduğunu yazdığı ilan ürünün en ucuzu gibi öne çıkar: "yurt dışı" aramasında önerilen 45.000 TL'lik
    "iPhone 17 Pro max"ın açıklamasında "Android işlemcili" yazıyordu (K-91)."""
    metin = _katla(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
    m = _TAKLIT.search(metin) or (_ANDROIDLI.search(metin) if marka_bul(sorgu) == "apple" else None)
    return m.group(0) if m and not _TAKLIT.search(_katla(sorgu)) else None


PARCA_NEDENI = ("Aksesuar veya parça ilanı", "Parça veya aksesuar ilanı")
# Fiyatı ne olursa olsun satılanın parça, aksesuar ya da uyumlu ürün olduğunu söyleyen sözler (K-92)
_ACIK_PARCA = re.compile(
    r"\b(uyumlu\w*|icin|yedek\w*|sadece|yalnizca|yalniz|anakart\w*|lcd|panel\w*|gimbal\w*|motor\w*|controller|kumanda\w*|"
    r"alici|verici|transceiver|kasasi|bos kutu\w*|kutusu|parca\w*|aksesuar (set|paket|kit)\w*|aksesuar\w*\W*$)\b|aksesuar\w*\W*$")
# Kıyasının bu orandan pahalı ilan "en mantıklı" diye önerilmez (K-95). Eldeki 14 setin doğru önerilerinde en büyük fark %43
# ("faturalı garantili"), yanlışlarda en küçüğü %83'tür ("512 silver": 80.000 TL'lik telefona 146.199 TL)
COK_PAHALI = 0.5
URUN_FIYATI = 0.7  # aynı aramadaki güvenilir ilanların ortancasına oranı


def _acik_urun_mu(ilan: Dict, sorgu: str) -> bool:
    """Parça sözü ya da komşu kategori yüzünden elenen ilanın başlığı aranan ürünü açıkça satıyor mu? Fiyat ayrıca bakılır."""
    b = _katla(ilan.get("baslik") or "")
    if _ACIK_PARCA.search(b) or b.count("/") >= 2:
        return False
    if re.search(r"\bile takas|,.*,.*\btakas", b):
        return False  # "Volta vsm, elektrikli bisiklet, scooter takas olur": satılanın hangisi olduğu belli değil
    if kat_mod.kategori_bul(sorgu) == "fotograf":
        # "Sony E 11mm Lens (FX30, A6700, A6400)": objektif adından sonra gelen gövdeler uyum bilgisidir
        govde = kat_mod.GOVDE.search(b)
        obj = re.search(r"\b(lens|objektif)\w*|\b\d{2,3}\s*mm\b", b)
        if govde and obj and obj.start() < govde.start():
            return False
    return True


def _model_eleme(ilan: Dict, sorgu: str, aksesuar: bool = False, parca: bool = True) -> Optional[str]:
    """aksesuar: aranan şey sorgudaki cihazın parçası; cihaz ilanı ayıklayıcıları (parça, set, ek ürün) uygulanmaz."""
    baslik = _katla(ilan.get("baslik") or "")
    if not _sorgu_kelimeleri(sorgu or ""):
        # Boş sorgu (tüm kayıtların dışa aktarımı, yedek): model eleme yapılmaz (eskiden IndexError veriyordu, K-49)
        return "Aksesuar veya parça ilanı" if aksesuar_mi(baslik) else None
    if re.search(r"\bkiral(ik|ama|iktir)\b|\bkiraya\b", baslik) or "kiralik" in (ilan.get("url") or "").split("/ilan/")[-1][:60]:
        return "Kiralık ilan; satış değil"
    mk = tur_mod.marka_sorgusu_mu(sorgu)
    if mk:
        return marka_eleme_nedeni(ilan, mk)
    if tur_mod.tur_sorgusu_mu(sorgu):
        return tur_eleme_nedeni(ilan, sorgu)
    if kat_mod.kategori_bul(sorgu) == "arac":
        from . import arac as arac_mod
        neden = arac_mod.eleme(ilan, _katla(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}"))
        if neden:
            return neden
    if parca and not aksesuar and aksesuar_mi(baslik) and not aksesuar_mi(_katla(sorgu)):
        return "Aksesuar veya parça ilanı"
    taklit = _taklit(ilan, sorgu)
    if taklit:
        return f"Taklit ürün ilanı ({taklit})"
    # Başlığında çalışmadığı yazan ilan ("Bakımlık / Eksik Parçalı", "arızalı", "parça olarak") çalışır ürün
    # aramasında tek öneri olmaz; arızalı aranıyorsa elenmez (K-87)
    ar = ARIZALI_BASLIK.search(baslik)
    if ar and not ARIZALI_BASLIK.search(_katla(sorgu)) and not re.match(r"\W{0,3}(degil|yok)\b", baslik[ar.end():]):
        return f"Çalışmayan / bakımlık ürün ({ar.group(0)})"
    # Objektif aramasında makine + objektif seti başka üründür: "sony 28-70" aramasında "Sony A7 III + 28-70 kit"
    # (65.000 TL) öneri oluyordu. "A7 serisine uyumlu" gibi yazımlar objektifin kendisidir (K-86)
    if not aksesuar and kat_mod.kategori_bul(sorgu) == "lens" and not kat_mod.GOVDE.search(_katla(sorgu)):
        # Başlık "Sony 28-70" olsa da sahibinden'in Model alanı makineyi yazar ("Model Alpha a7 III")
        mdl = re.search(r"\bmodel\s+(?:alpha\s+|sony\s+|canon\s+|nikon\s+)?(\S+(?:\s+\S+)?)",
                        _katla(ilan.get("aciklama") or ""))
        # "E-Mount" objektifin yuvasını yazar; başlıkta "+", "set", "body" varsa gövdeli settir (K-87)
        uyum = re.search(r"\b(uyumlu|icin|mount|montaj)\b", baslik) and \
            not re.search(r"\+|\bset\b|\bseti\b|\bbody\b|\bgovde\b|\bkit\b|\bile\b", baslik)
        # "Sony E 11mm Lens (FX30, A6700, A6400, A6500)": objektif adından sonra sayılan gövdeler uyum listesidir (K-88)
        govdeler = list(kat_mod.GOVDE.finditer(baslik))
        obj = re.search(r"\b(lens|objektif)\w*", baslik)
        uyum = uyum or (obj and len({g.group(0) for g in govdeler}) >= 2 and obj.end() <= govdeler[0].start() and
                        not re.search(r"\bile\b|\bset\b|\bbody\b|\bgovde\b", baslik))
        if (govdeler and not uyum) or \
                (mdl and kat_mod.GOVDE.search(mdl.group(1)) and "fotograf-makinesi" in (ilan.get("url") or "")):
            return "Fotoğraf makinesiyle set; aranan yalnızca objektif"
    if parca and not aksesuar and not tur_mod.parca_mi(sorgu, []):
        # Ortak parça ayıklayıcı (K-54): "DJI Neo 2 alıcı-verici", "iPhone 13 ekranı", "A7C bataryası"
        p = tur_mod.parca_mi(ilan.get("baslik") or "", _sorgu_kelimeleri(sorgu), kat_mod.kategori_bul(sorgu),
                             model_aramasi=True) or \
            tur_mod.yalniz_parca_mi(ilan.get("baslik") or "", _sorgu_kelimeleri(sorgu))
        if p:
            return f"Parça veya aksesuar ilanı ({p})"
    # Sorgudaki marka başlıkta hiç geçmiyor ve başlık başka bir markayla başlıyorsa başka üründür: "xiaomi 4 lite"
    # aramasında "Segway Ninebot C2 Lite" yalnızca "lite" kelimesi tuttuğu için öneri oluyordu (K-86)
    qm = tur_mod.marka(tur_mod.k(sorgu))
    if qm:
        bk = tur_mod.k(ilan.get("baslik") or "")
        im = tur_mod.marka(bk)
        if im and im != qm and not any(re.search(rf"(?<![a-z0-9]){re.escape(y)}(?![a-z0-9])", bk)
                                       for y in tur_mod.MARKALAR[qm] if len(y) > 2):
            return f"Farklı marka ({im})"
    # "DJI OSMO ACTION 4 + DJI MIC MINI": aranan ürün başka bir modelin yanında ek olarak veriliyor (K-87)
    yan = None if aksesuar else _ek_olarak_mi(ilan.get("baslik") or "", sorgu) or _hediye_mi(ilan.get("baslik") or "", sorgu)
    if yan:
        return f"Aranan ürün ek olarak veriliyor; ilanın ana ürünü {yan}"
    sorgu_model = model_bul(sorgu, marka_bul(sorgu))
    if sorgu_model:
        if ilan.get("model") and ilan["model"] != sorgu_model:
            return f"Farklı model ({ilan['model']})"
        if ilan.get("model"):
            # Model çözümleyici bazı sürüm adlarını tanımıyor ("iphone 17 air" → iphone 17): sorgudaki sürüm adı
            # başlıkta da geçmeli (K-87)
            bh = baslik_hazirla(ilan.get("baslik") or "", sorgu)
            yok_s = [w for w in _sorgu_kelimeleri(sorgu) if w in SURUM_PENCERE_KELIME and
                     not re.search(rf"(?<![a-z0-9]){w}(?![a-z0-9])", bh)]
            if yok_s:
                return f"Aranan sürüm başlıkta yok ({', '.join(yok_s)})"
        if not ilan.get("model"):
            # model okunamadıysa kelime kontrolü
            b = baslik_hazirla(ilan.get("baslik") or "", sorgu)
            # "RAPTIC KILIFLI TERTEMİZ 17 PRO MAX": marka/seri adı ("iphone", "galaxy") yazmayabilir (K-50)
            # "17-32 inç" bir aralık, "13 ay garantili" süredir; sayı model numarası sayılmaz (K-87)
            if not all(sayi_model_mi(b, w, sorgu, aralik=False, birim=True) if w.isdigit() else
                       re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", b)
                       for w in _sorgu_kelimeleri(sorgu) if (not w.isdigit() or len(w) > 1)
                       and w not in OPSIYONEL_KELIMELER | {"iphone"}):
                return "Aranan model başlıkta yok"
            # Tek haneli model numarası ("xiaomi 4 lite", "mi 3") da başlıkta olmalı; harfe bitişik yazım ("mini4")
            # kabul. Yoksa "C2 Lite", "Lite 3" yalnızca "lite" tuttuğu için öneri olabiliyordu (K-86)
            tek_hane = [w for w in _sorgu_kelimeleri(sorgu) if w.isdigit() and len(w) == 1]
            if tek_hane and not all(sayi_model_mi(b, w, sorgu, aralik=False, birim=True, harf=True) for w in tek_hane):
                return "Aranan model numarası başlıkta yok"
            # "17 PRO MAX … DEVİR 15": başlık kendi modelini başka numarayla yazıyor (K-88)
            for w in _sorgu_kelimeleri(sorgu):
                baska_n = _baska_numara(b, w) if w.isdigit() and len(w) <= 2 else None
                if baska_n:
                    return f"Farklı model ({baska_n})"
            # Başlıkta marka yazmadığı için model okunamadı ("17 PRO MAX 256GB"): aranan son model kelimesinin
            # hemen ardındaki sürüm adı ("pro", "max", "plus", "mini") sorguda yoksa başka modeldir (K-87)
            fazla = _fazla_surum(b, sorgu)
            if fazla:
                return f"Farklı sürüm ({fazla})"
            # Sorgudaki "numara + sürüm" ("14 pro max") başlıkta bitişik geçmeli: "17 PROMAX ... 14 15 GÜNLÜK"
            # ilanında 14, pro ve max ayrı ayrı geçiyordu (K-87)
            qk = [w for w in _sorgu_kelimeleri(sorgu) if w not in OPSIYONEL_KELIMELER | {"iphone"}]
            for n, w in enumerate(qk):
                ek_s = []
                for x in qk[n + 1:]:
                    if x not in SURUM_PENCERE_KELIME:
                        break
                    ek_s.append(x)
                if w.isdigit() and ek_s and not re.search(
                        rf"(?<![a-z0-9]){w}\s+" + r"\s+".join(ek_s) + r"(?![a-z0-9])", b):
                    return f"Aranan model başlıkta yok ({w} {' '.join(ek_s)})"
    else:
        q = _nesil(" ".join(_sorgu_kelimeleri(sorgu))).split()
        beden = kat_mod.sorgu_yapilandirmasi(sorgu, kat_mod.kategori_bul(sorgu)).get("beden")
        if beden:
            # Sorgudaki numara/beden model kelimesi değil; aşağıda yapılandırma olarak denetlenir (K-53)
            q = [w for w in q if w != str(beden).lower().replace(".", "")] or q
        if kat_mod.kategori_bul(sorgu) == "arac":
            # V15 (K-75): model yılı başlıkta değil ilanın Yıl alanında olabilir; marka başlıkta yazmayabilir
            from . import arac as arac_mod
            qy = kat_mod.sorgu_yapilandirmasi(sorgu, "arac").get("yil")
            if qy:
                q = [w for w in q if w != str(qy)] or q
                iy = arac_mod.yil_bul(ilan, _katla(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}"))
                if iy and iy != qy:
                    return f"Farklı model yılı ({iy})"
            if any(arac_mod.MODEL.search(w) for w in q):
                q = [w for w in q if not arac_mod.MARKA.fullmatch(w)] or q
        b = baslik_hazirla(ilan.get("baslik") or "", sorgu)
        if "xiaomi" in q and "mi" in q and re.search(r"\bxiaomi\b", b):
            q = [w for w in q if w != "mi"]  # "Mi" Xiaomi'nin kısaltmasıdır: "Xiaomi Pro 2" = "Xiaomi Mi Pro 2" (K-92)
        # Numarasız seri aramasında ("dji avata") numaralı model ("Avata 360") başka üründür (K-88)
        kardes = seri_numarasi(ilan.get("baslik") or "", sorgu)
        if kardes:
            return f"Farklı model ({_seri_sozcugu(sorgu)} {kardes})"
        # "sony 28-70" aramasında "28-70mm" yazımı aynı objektiftir, "70mm" farklı sürüm sayılmaz (K-86)
        eksik = [w for w in q if not (sayi_model_mi(b, w, sorgu) if w.isdigit() else
                                      re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", b))]
        # "Nineboot e2": markanın yazım hatalı bir adı geçiyorsa markanın diğer adları ("segway") aranmaz (K-88)
        if qm and any(tur_mod.marka(w) == qm for w in q) and any(
                _tek_harf_farki(w, x) for w in tur_mod.MARKALAR[qm] if len(w) >= 6 for x in re.findall(r"[a-z]{5,}", b)):
            eksik = [w for w in eksik if tur_mod.marka(w) != qm]
        # Marka ve seri adı ("Canon", "EOS", "Sony", "Alpha") başlıkta yazmayabilir: model kodu geçiyorsa yeter (K-48)
        if eksik and any(re.search(r"\d", w) for w in q) and all(w in OPSIYONEL_KELIMELER for w in eksik):
            eksik = []
            # Seri adı yazılmamış olabilir ama başlık sayının önüne başka bir seri adı koyuyorsa başka üründür:
            # "dji osmo 360" aramasında "DJI Avata 360" (drone) öneri oluyordu (K-87)
            baska = None if aksesuar else _sayi_onu_baska_seri(b, q)
            if baska:
                return f"Farklı model ({baska})"
            if qm and tur_mod.marka(tur_mod.k(ilan.get("baslik") or "")) != qm and \
                    not _marka_kaniti(b, q):
                return f"Aranan marka başlıkta yok ({qm})"
        if not eksik and qm and not aksesuar and not _AKS_SORGU.search(_katla(sorgu)):
            # Başlık aynı markanın adı belli başka bir ürününü satıyor, aranan ad yalnızca niteleme olarak geçiyor:
            # "dji fpv" aramasında "DJI Goggles N3 FPV Drone Gözlüğü" (K-88)
            kb, qb = tur_mod.kume_bilgisi(ilan.get("baslik") or ""), tur_mod.kume_bilgisi(sorgu)
            adlar = [w for w in (qb["anahtar"] or "").split()[1:] if len(w) >= 3 and w.isalpha()
                     and w not in SURUM_PENCERE_KELIME]
            # Başlığın kendi modeli aramanın içindeyse ("mi pro 2" ⊂ "mi pro 2 mercedes amg") başka ürün değildir (K-90)
            aranan = set(re.findall(r"[a-z]+|\d+", tur_mod.k(" ".join(q))))
            if set((kb["anahtar"] or "").split()) <= aranan | {kb["marka"]}:
                adlar = []
            if adlar and kb["marka"] == qb["marka"] and re.search(r"\d", kb["anahtar"] or "") and \
                    not any(w in kb["anahtar"].split() for w in adlar):
                return f"Farklı model ({kb['ad']})"
        if eksik:
            ek = next((m.group(0) for w in eksik for m in [re.search(rf"(?<![a-z0-9]){re.escape(w)}[a-z]{{1,3}}\b", b)] if m), None)
            if ek:
                return f"Farklı sürüm ({ek})"
            # Başlıkta başka bir model kodu yoksa ("7 aylık sıfır gibi sony garantili") ilan elenmez:
            # model bilinmiyor sayılır, açıklama okununca doğrulanır (K-41).
            if not BASKA_MODEL.search(b) and kat_mod.yol_uyumlu(ilan.get("url") or "", kat_mod.kategori_bul(sorgu)):
                # Başlıkta aynı markanın başka bir modeli yazıyorsa ("DJI Pocket 4", "Xiaomi Pro 2") belirsiz değil (K-54)
                kb, qb = tur_mod.kume_bilgisi(ilan.get("baslik") or ""), tur_mod.kume_bilgisi(sorgu)
                if kb["anahtar"] and qb["anahtar"] and kb["marka"] == qb["marka"] and kb["anahtar"] != qb["anahtar"] \
                        and re.search(r"\d", kb["anahtar"]):
                    return f"Farklı model ({kb['ad']})"
                return BELIRSIZ
            return f"Aranan kelime başlıkta yok ({', '.join(eksik)})"
        if not aksesuar and kat_mod.kategori_bul(sorgu) == "fotograf":
            # "Sony A7M2 - Tamron 70-300mm Di III RXD": "iii" objektifin adında geçiyor, gövdenin nesli değil (K-94)
            for g, n in zip(q, q[1:]):
                if n in yazilis.ROMA.values() and re.fullmatch(yazilis.GOVDE_KODU, g) and \
                        not re.search(rf"(?<![a-z0-9]){re.escape(g)}[\s\-–.(]*{n}(?![a-z0-9])", b):
                    baska = re.search(rf"(?<![a-z0-9]){re.escape(g)} (ii|iii|iv|v|vi)(?![a-z0-9])", b)
                    return f"Farklı sürüm ({g.upper()} {baska.group(1).upper()})" if baska else "Aranan model başlıkta yok"
        if aksesuar and len(q) > 1 and re.search(r"\d", q[-2]) and q[-1] in ("ii", "iii", "iv", "v") and \
                not re.search(rf"(?<![a-z0-9]){re.escape(q[-2])}[\s-]*{q[-1]}(?![a-z0-9])", b):
            return "Aranan model başlıkta yok"  # "A7 IV/A7S III kafesi": a7 ve iii ayrı modellerin parçası
        # Sorgudaki sayının hemen önünde sorguda olmayan sürüm adı: "xiaomi scooter 4" aramasında "Mi Pro 4" (K-87)
        for w in q:
            if w.isdigit():
                mo = re.search(rf"\b([a-z]+)\s+{w}(?![a-z0-9])(?!\s*-\s*\d)", b)
                if mo and mo.group(1) in SURUM_PENCERE_KELIME and mo.group(1) not in q:
                    return f"Farklı sürüm ({mo.group(1)} {w})"
        # Sürüm/nesil yalnızca aranan model kelimesinin hemen ardında aranır ("a7c ii", "m3 pro"); aksesuar adlarına
        # bakılmaz. Sorguda son kelimeden önce geçen sürüm adı ("macbook pro m3") ardındaki "pro"yu (M3 Pro) kapsamaz.
        son = q[-1]
        m = re.search(rf"(?<![a-z0-9]){re.escape(son)}(?![a-z0-9])", b)
        pencere = re.split(r"\s(ile|ve|veya)\s|[,|(/]|\s-\s", b[m.end():m.end() + 16])[0] if m else ""
        if kat_mod.kategori_bul(sorgu) == "fotograf":
            # "A7S II 35 M 1.8 FE LENS": odaktan sonrası objektifin adıdır (K-90)
            pencere = re.split(r"(?<![a-z0-9])\d{2,3}\s*(?:-\s*\d{2,3}\s*)?m{0,2}(?![a-z0-9])", pencere)[0]
        fazla = [v for v in VARYANTLAR + ("ii", "iii", "iv") if v != "+" and re.search(rf"\b{re.escape(v)}\b", pencere)
                 and (v not in q or re.search(r"\d", son))]
        if fazla:
            return f"Farklı sürüm ({fazla[0].upper() if fazla[0] in ('ii', 'iii', 'iv') else fazla[0]})"
        ek = _nesil_eki(b, son) if kat_mod.kategori_bul(sorgu) == "fotograf" else None
        if ek:
            return f"Farklı sürüm ({son.upper()} {ek.upper()})"
    h = hafiza_bul(sorgu)
    if h and ilan.get("hafiza_gb") and ilan["hafiza_gb"] != h:
        return f"Farklı hafıza ({ilan['hafiza_gb']} GB)"
    # Sorguda yazan yapılandırma (tablette Wi-Fi/hücresel, dizüstünde işlemci ve RAM) ilanda farklıysa (K-48)
    kat = kat_mod.kategori_bul(sorgu)
    istenen = {a: v for a, v in kat_mod.sorgu_yapilandirmasi(sorgu, kat).items() if a != "hafiza"}
    if istenen:
        y = kat_mod.yapilandirma(ilan, kat)
        for alan, deger in istenen.items():
            if y.get(alan) and y[alan] != deger:
                return f"Farklı yapılandırma ({kat_mod.seviye_adi((alan,), y)})"
    return None


def _tur_kokleri(sorgu: str) -> List[str]:
    return [w for w in tur_mod.sorgu_cozumle(sorgu)["kelimeler"]
            if tur_mod.kok(w) in tur_mod.TUR_KOKLERI or w in tur_mod.TUR_KOKLERI]


def marka_eleme_nedeni(ilan: Dict, mk: str) -> Optional[str]:
    """Yalnızca marka araması ("dji", "xiaomi"): başlıkta marka yoksa başka aramanın ilanıdır; parça, aksesuar ve
    takas ilanları elenir. Kalanlar modellerine ayrılır, tek bir genel öneri yapılmaz (K-54)."""
    baslik = ilan.get("baslik") or ""
    bk = tur_mod.k(baslik)
    if not any(re.search(rf"(?<![a-z0-9]){re.escape(y)}(?![a-z0-9])", bk) for y in tur_mod.MARKALAR[mk]):
        return "Aranan marka başlıkta yok"
    kb = tur_mod.kume_bilgisi(baslik)
    kokler = [mk] + ((kb["anahtar"] or "").split()[1:])
    p = tur_mod.parca_mi(baslik, kokler)
    if p:
        return f"Parça veya aksesuar ilanı ({p})"
    if aksesuar_mi(_katla(baslik)) or tur_mod.parca_yolu_mu(ilan.get("url") or ""):
        return "Aksesuar veya parça ilanı"
    return None


def tur_eleme_nedeni(ilan: Dict, sorgu: str) -> Optional[str]:
    """Ürün türü araması ("elektrikli scooter", "robot süpürge"): başlık kelimesi birebir aranmaz (K-54).
    Parça/aksesuar, takas/alım ilanı ve olumsuzlanan özellik elenir; kelimeler Türkçe ekleriyle, eş anlamlılarıyla
    ya da sahibinden kategori yolunda aranır. Başlıkta ve yolda yoksa açıklamaya bakılır; açıklama okunmamışsa ilan
    "model belirsiz" kalır (medyana girmez, açılıp doğrulanınca değerlendirilir)."""
    c = tur_mod.sorgu_cozumle(sorgu)
    baslik = ilan.get("baslik") or ""
    url = ilan.get("url") or ""
    kokler = _tur_kokleri(sorgu)
    sorgu_parca = tur_mod.parca_mi(sorgu, []) or aksesuar_mi(_katla(sorgu))
    if not sorgu_parca:
        p = tur_mod.parca_mi(baslik, kokler, kat_mod.kategori_bul(sorgu)) or tur_mod.tur_parcasi_mi(baslik, kokler)
        if p:
            return f"Parça veya aksesuar ilanı ({p})"
        if aksesuar_mi(_katla(baslik)):
            return "Aksesuar veya parça ilanı"
        if tur_mod.parca_yolu_mu(url, kat_mod.kategori_bul(sorgu)):
            return "Parça/aksesuar kategorisinde"
    if tur_mod.takas_mi(baslik, kokler):
        return "Takas ya da alım ilanı; satılan şey aranan ürün değil"
    bk = tur_mod.k(baslik)
    yol = tur_mod.url_yolu(url)
    ac = tur_mod.k(ilan.get("aciklama") or "")
    kat = kat_mod.kategori_bul(sorgu)
    _, alt_set = tur_mod._alt_tur_seti(sorgu, kat)
    alt_desenler = [d for _, _, d, _ in alt_set]
    aranan = []
    for w in c["kelimeler"]:
        if tur_mod.olumsuz(w, bk) or tur_mod.olumsuz(w, ac[:400]):
            return f"Aranan özellik yok ({w} değil)"
        if w in tur_mod.DOLGU or any(re.search(d, w) for d in alt_desenler):
            continue  # alt türü belirleyen kelime ("çocuk", "robot", "oyun") alt tür adımında denetlenir
        kw = tur_mod.kok(w)
        tur_kelimesi = kw in tur_mod.TUR_KOKLERI or w in tur_mod.TUR_KOKLERI
        if tur_kelimesi and kw in tur_mod.GENEL_BAS and len(c["kelimeler"]) > 1:
            continue  # "kahve makinesi": "makine" tek başına aranmaz
        if tur_kelimesi or kw in tur_mod.ZORUNLU_NITELEYICI:
            aranan.append(w)
    if c["marka"]:
        aranan.append(c["marka"])
    eksik = [w for w in aranan if not (tur_mod.kelime_var(w, bk) or tur_mod.kelime_var(w, yol)
                                       or (w == c["marka"] and tur_mod.marka(bk + " " + yol) == w))]
    if eksik:
        if ac.strip():
            hala = [w for w in eksik if not tur_mod.kelime_var(w, ac) and not (w == c["marka"] and tur_mod.marka(ac) == w)]
            if hala:
                return f"Aranan kelime ilanda yok ({', '.join(hala)})"
        elif kat_mod.yol_uyumlu(url, kat):
            return BELIRSIZ
        else:
            return f"Aranan kelime ilanda yok ({', '.join(eksik)})"
    # Sorguda yazan yapılandırma (inç, beden, jant...) ilanda farklıysa
    istenen = {a: v for a, v in kat_mod.sorgu_yapilandirmasi(sorgu, kat).items() if a != "hafiza"}
    if istenen:
        y = kat_mod.yapilandirma(ilan, kat)
        for alan, deger in istenen.items():
            if y.get(alan) and y[alan] != deger:
                return f"Farklı yapılandırma ({kat_mod.seviye_adi((alan,), y)})"
    return None


ARIZALI_BASLIK = re.compile(r"\b(arizali|bakimlik|bakim isteyen|tamirlik|tamir isteyen|parcalik|hurda|calismayan|"
                            r"calismaz|eksik parcali|parca olarak|parca icin|parcaya)\b")


OPSIYONEL_KELIMELER = {"sony", "canon", "nikon", "fujifilm", "fuji", "panasonic", "olympus", "apple", "samsung",
                       "galaxy", "lenovo", "asus", "hp", "dell", "msi", "acer", "huawei", "xiaomi", "eos", "alpha",
                       "lumix", "dji", "osmo", "ninebot", "gopro", "playstation", "sonyalpha", "nintendo", "microsoft", "google"}


def _persentil(deger: float, degerler: List[float]) -> int:
    if not degerler:
        return 50
    # sıralı listede ikili arama (eskiden her kart için bütün liste sayılıyordu: O(n²), K-70)
    sirali = degerler if getattr(degerler, "_sirali", False) else sorted(degerler)
    return round(100 * bisect_left(sirali, deger) / len(sirali))


class _SiraliListe(list):
    _sirali = True


SET_DESENI = re.compile(r"(?<!\d)\d{2,3}(\s*-\s*\d{2,3})?\s*mm\b|(?<!\d)\d{2,3}\s*-\s*\d{2,3}(?!\d)(?!\s*(inc|inç|mp|\"|cm))"
                        r"|\blens\b|\blensi\b|lens\b|\bobjektif|\bkit\b")
KIT_LENSLER = {"28-60", "16-50", "18-55", "14-42", "15-45", "28-70", "18-105", "18-135", "16-50mm"}
PREMIUM_LENS = re.compile(r"\b(sigma|tamron|samyang|viltrox|zeiss|tokina|laowa|sirui|7artisans|gm|g master)\b|f\s*/?\s*1[.,][2-4]\b")
COMBO = re.compile(r"\bcombo\b|fly ?more|adventure|creator|vlog combo|\bful+ (paket|set)\b|ekstrali (ful+ )?paket|"
                   r"\bpaket\b|smart combo")
GRUP_SIRASI = {"tek": 0, "kit": 1, "ek_lens": 2, "kayitsiz": 3}
GRUP_ADI = {"tek": "gövde / tek ürün", "kit": "kit lensli set", "ek_lens": "ek/premium lensli set",
            "kayitsiz": "yurt dışı / kayıtsız"}


def set_turu(baslik: str) -> str:
    """'tek' (gövde), 'kit' (tek kit lensi: 28-60, 16-50…) veya 'ek_lens' (birden çok, sabit ya da premium lens)."""
    b = _katla(baslik)
    if not SET_DESENI.search(b):
        # "Fly More Combo", "Adventure Combo", "Creator Combo", "full paket": paket ilanı, gövdeyle kıyaslanmaz (K-54)
        # "Standard Combo": üreticinin temel paketi (gövde); "Vlog/Creator/Fly More" gibi genişletilmiş paket değil (K-87)
        if re.search(r"\bstandar[dt]\s*(combo|paket)\b", b):
            return "tek"
        return "kit" if COMBO.search(b) else "tek"
    zumlar = {f"{x}-{y}" for x, y in re.findall(r"(?<!\d)(\d{2,3})\s*-\s*(\d{2,3})(?!\d)(?!\s*(?:inc|inç|mp|\"|cm))", b)}
    sabitler = [x for x in re.findall(r"(?<!\d)(\d{2,3})\s*mm", b) if not any(x in z.split("-") for z in zumlar)]
    if PREMIUM_LENS.search(b) or sabitler or len(zumlar) > 1:
        return "ek_lens"
    if zumlar:
        return "kit" if zumlar <= KIT_LENSLER else "ek_lens"
    return "kit" if re.search(r"\bkit\b", b) else "ek_lens"  # "lens dahil" (hangi lens belli değil)
# Sitenin kendi meta açıklaması gerçek ilan açıklaması değildir ("... alışverişte ilk adres sahibinden.com'da").
META_ACIKLAMA = re.compile(r"ilk adres sahibinden|sahibinden\.com'?da|alisveriste ilk adres", re.I)
DUSUK_FIYAT_ORANI = 0.3  # medyanın %30'unun altı: aksesuar, parça ya da kapora


# Detay (açıklama) okununca bir ilanın kazanabileceği en yüksek toplam artı (K-42, K-48 sınır hesabı):
# kategoriye göre kategori.EN_COK_ARTI (fotoğraf makinesi 49, telefon/tablet 55, dizüstü 54 ...).


def en_cok_arti(sorgu: str) -> int:
    return kat_mod.EN_COK_ARTI[kat_mod.kategori_bul(sorgu)]


def ust_sinir(kart: Dict, sorgu: str) -> int:
    """İlanın açıklaması okununca ulaşabileceği en yüksek puan. Açıklaması okunmuşsa puanın kendisi."""
    if kart.get("aciklama_var"):
        return kart["puan"]
    kazanilan = sum(m["puan"] for m in kart["maddeler"] if m["puan"] > 0 and m["tur"] not in ("fiyat", "supheli"))
    bilgi = sum(-m["puan"] for m in kart["maddeler"] if m["tur"] == "bilgi" and m["puan"] < 0)
    return min(100, kart["puan"] + bilgi + max(0, en_cok_arti(sorgu) - kazanilan))


def normalize_fiyat(ham: Dict) -> Optional[float]:
    from .normalize import fiyat_coz
    return fiyat_coz(ham.get("fiyat_ham", ham.get("fiyat")))


def hafiza_adi(gb: int) -> str:
    return f"{gb // 1024} TB" if gb >= 1024 else f"{gb} GB"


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
    # Model kuralları değişince eski kayıtlar da güncellensin ("17 promax" → "iphone 17 pro max", K-50)
    i["model"] = model_bul(i.get("baslik") or "", i.get("marka")) or i.get("model")
    if META_ACIKLAMA.search(i.get("aciklama") or ""):
        i["aciklama"] = ""
    i["hafiza_gb"] = hafiza_bul(i.get("baslik") or "") or hafiza_bul(i.get("aciklama") or "") or \
        (yazilis.ciplak_hafiza(i.get("baslik")) if i["model"] else None)
    if i.get("durum") == "sifir":
        i["durum"] = sifir_degil(f"{i.get('baslik') or ''}\n{i.get('aciklama') or ''}") or "sifir"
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


def degerlendir(ilanlar: List[Dict], sorgu: str, en_az_kiyas: int = 3, kriterler: Optional[Dict] = None) -> Dict:
    """Sorguya uyan ilanları puanlar; öneri, en ucuz uygun ilan ve sıralı liste döner.
    kriterler: kişinin isteğe bağlı "Benim için önemli" seçimleri (K-52); boşsa olağan puanlama."""
    # Aramada yazan bütçe ve şehir, "Benim için önemli" ölçütleri gibi uygulanır; yalnızca bu arama için (K-93)
    istek = istek_mod.ayir(sorgu)
    secenekler = secenek_mod.ayir(istek.urun)[1]
    if not secenekler:
        return _degerlendir(ilanlar, sorgu, istek, en_az_kiyas, kriterler)
    return _secenekleri_birlestir(sorgu, secenekler, [_degerlendir(ilanlar, s, istek._replace(urun=s), en_az_kiyas, kriterler) for s in secenekler])


def _secenekleri_birlestir(sorgu: str, secenekler: Tuple[str, ...], sonuclar: List[Dict]) -> Dict:
    """ "sony a7c veya a7 iii": her seçenek kendi ilanlarıyla kıyaslandı; en iyi önerisi olan seçenek sonucun temelidir (K-97).
    Diğer seçeneklerin ilanları kendi puanlarıyla listeye eklenir."""
    def sira(n):
        o = sonuclar[n]["oneri"]
        # Kıyası olmayan önerinin puanında fiyat payı yoktur; açıklaması okunmamış telefon da okunmuşun önüne geçmez
        return (bool(o), bool(o and not (o.get("dogrulanmadi") and sonuclar[n]["kategori"] in kat_mod.DOGRULANMIS_ONERI)),
                bool(o and o["kiyas"]), o["puan"] if o else len(sonuclar[n]["liste"]), -(o["fiyat"] if o else 0), -n)
    en = max(range(len(sonuclar)), key=sira)
    s = dict(sonuclar[en], sorgu=sorgu)
    s["secenekler"] = [{"sorgu": q, "ilan_sayisi": r["ilan_sayisi"], "secildi": n == en and bool(r["oneri"]),
                        "oneri": {a: r["oneri"][a] for a in ("id", "baslik", "fiyat", "puan", "kiyas", "fiyat_farki")} if r["oneri"] else None}
                       for n, (q, r) in enumerate(zip(secenekler, sonuclar))]
    liste = list(s["liste"])
    var = {k["id"] for k in liste}
    ek: List[Dict] = []
    for n, r in enumerate(sonuclar):
        if n != en:
            yeni = [k for k in r["liste"] if k["id"] not in var]
            var |= {k["id"] for k in yeni}
            ek += yeni
    ek.sort(key=lambda k: (k["model_belirsiz"], GRUP_SIRASI[k["grup"]], k["renk_belirsiz"], -k["puan"], k["fiyat"]))
    bas = 1 if s["oneri"] else 0
    s["liste"] = liste[:bas] + sorted(liste[bas:] + ek, key=lambda k: (k["model_belirsiz"], GRUP_SIRASI[k["grup"]], k["renk_belirsiz"], -k["puan"], k["fiyat"]))
    s["ilan_sayisi"] = len(s["liste"])
    s["elenen"] = [e for e in s["elenen"] if e["id"] not in var]
    s["olasi_birinci_okunmadi"] = list(dict.fromkeys(x for r in [sonuclar[en]] + sonuclar for x in r["olasi_birinci_okunmadi"]))
    s["kaynaklar"] = {}
    for k in s["liste"]:
        s["kaynaklar"][k["kaynak"]] = s["kaynaklar"].get(k["kaynak"], 0) + 1
    return s


def _degerlendir(ilanlar: List[Dict], sorgu: str, istek, en_az_kiyas: int = 3, kriterler: Optional[Dict] = None) -> Dict:
    """Tek bir ürünün değerlendirmesi; istek: aramada yazan bütçe, şehir ve ölçütler."""
    from . import kriter as kriter_mod
    kriterler = kriter_mod.birlestir(kriterler, istek)
    adaylar, elenen = [], []
    # Renk ve aksesuar adı modelin parçası değildir; eleme özgün sorguyla, kategori/kıyas sade sorguyla yapılır (K-88)
    # Yazılış farkları önce ortak biçime gelir: "a7 3", "a7m3", "alpha 7 iii" aynı aramadır (K-89)
    sorgu_yazilan = sorgu
    ozellikler, sorgu = aramayi_coz(sorgu, tuple(_katla(i.get("baslik") or "") for i in ilanlar) if re.search(r"\d", sorgu) else ())
    sorgu_ham = sorgu
    menzil = next((int(o.split()[0]) for o in ozellikler if o.endswith(" km menzil")), None)
    if menzil and not kriterler.get("menzil_min"):
        kriterler = dict(kriterler, menzil_min=menzil)  # daha kısa menzil yazan ilan elenir, yazmayan kalır (K-97)
    renkler, sorgu = renk_mod.renk_ayir(sorgu or "")
    aks = aksesuar_sorgusu(sorgu)
    # "a7 iii samyang 35mm": gövde ve objektif ayrı denetlenir; kategori, kıyas ve açıklama denetimi gövdeyle yapılır (K-90)
    objektif, sorgu = (None, sorgu) if aks else obj_mod.objektif_ayir(sorgu)
    kat = "genel" if aks else kat_mod.kategori_bul(sorgu)
    kardesler: List[Dict] = []
    urun_olabilir: List[tuple] = []
    baska_hafiza = 0

    ayiklanan: Dict[str, int] = {}

    def ele(i, neden):
        tur_ = ("parca" if neden.startswith(("Parça", "Aksesuar")) else "takas" if neden.startswith("Takas")
                else "alt_tur" if neden.startswith("Farklı tür") else "fiyat" if neden.startswith("Fiyat")
                else "diger")
        ayiklanan[tur_] = ayiklanan.get(tur_, 0) + 1
        if len(elenen) < 80 and (model_bul(sorgu) is None or i.get("model") or not neden.startswith("Aranan")):
            elenen.append({"id": i.get("id"), "baslik": i.get("baslik"), "fiyat": i.get("fiyat"),
                           "kaynak": i.get("kaynak"), "neden": neden})

    for i in ilanlar:
        if i.get("para_birimi", "TRY") != "TRY" or not i.get("fiyat"):
            continue
        i = _metin_duzelt(i)
        neden = _eleme_onbellekli(i, sorgu_ham) or _eski_mi(i) or \
            ("Fiyat gerçek değil (yer tutucu sayı)" if yazilis.yer_tutucu_fiyat(i["fiyat"]) else None)
        i["model_belirsiz"] = False
        if neden == BELIRSIZ:
            aciklama = i.get("aciklama") or ""
            if aciklama.strip():
                # Açıklama okundu: model orada (ör. sahibinden "Model Alpha a7C") geçiyorsa aday, geçmiyorsa elenir
                # Satıcı metinde başka modelden söz edebilir ("bunu satıp A7CR alacağım"); tablodaki Model alanı esastır (K-95)
                tablo = "" if tur_mod.tur_sorgusu_mu(sorgu) else alan_mod.alan(aciklama, "model")
                tablo = f"{alan_mod.alan(aciklama, 'marka')} {tablo}" if yazilis.model_kodu_var(tablo) else ""
                ac = baslik_hazirla(tablo or aciklama, sorgu)
                q = _nesil(" ".join(_sorgu_kelimeleri(sorgu))).split()
                if _aciklamada_var(ac, q):
                    ek = None if tur_mod.tur_sorgusu_mu(sorgu) else _aciklamada_surum(ac, sorgu) or _aciklama_celiskisi(ac, sorgu)
                    neden = f"Farklı sürüm (açıklamada {ek})" if ek else None
                else:
                    neden = "Aranan model başlıkta ve açıklamada yok"
            else:
                neden = None
                i["model_belirsiz"] = True
        if neden and neden.startswith(PARCA_NEDENI) and not aks and _acik_urun_mu(i, sorgu) and \
                eleme_nedeni(i, sorgu_ham, parca=False) is None:
            urun_olabilir.append((i, neden))  # fiyatına bakılınca karar verilir (K-92)
            continue
        if neden:
            baska_hafiza += neden.startswith("Farklı hafıza")
            if neden.startswith("Farklı model") and _seri_sozcugu(sorgu) and seri_numarasi(i.get("baslik") or "", sorgu):
                kardesler.append(i)
            if model_bul(sorgu) is None or i.get("model") or neden.startswith("Aksesuar"):
                ele(i, neden)
            continue
        adaylar.append(i)

    # Seri araması ("dji avata"): numarasız modelin hiç ilanı yok ama numaralı modeller (Avata 2, Avata 360) var. Tek
    # genel öneri yapılmaz; marka aramasındaki gibi modele göre liste verilir (K-88)
    marka_modu = tur_mod.marka_sorgusu_mu(sorgu)
    istek_elenen = istek_belirsiz = 0
    konum_var = any(i.get("konum") for i in adaylar)
    # "Sony A7C - Smallrig Kafes" 43.000 TL: yanında verilen parça başlıkta geçiyor diye ürün elenmez. Kanıt fiyattır:
    # aynı üründen en az 5 güvenilir ilan varsa ve fiyat onların ortancasına yakınsa ilan ürünün kendisidir (K-92)
    guvenilir = [i["fiyat"] for i in adaylar if not i["model_belirsiz"]]
    urun_alt = URUN_FIYATI * median(guvenilir) if len(guvenilir) >= 5 and not marka_modu \
        and not tur_mod.tur_sorgusu_mu(sorgu) else None
    for i, neden in urun_olabilir:
        if urun_alt and i["fiyat"] >= urun_alt:
            adaylar.append(i)
        else:
            ele(i, neden)
    if kardesler and not marka_modu and all(i["model_belirsiz"] for i in adaylar):
        seri_marka = tur_mod.marka(tur_mod.k(sorgu))
        if seri_marka:
            marka_modu, adaylar = seri_marka, kardesler
            kimlikler = {i.get("id") for i in kardesler}
            elenen = [e for e in elenen if e["id"] not in kimlikler]
            ayiklanan["diger"] = max(0, ayiklanan.get("diger", 0) - len(kardesler))

    # Kategori: adaylar çoğunlukla aynı kategorideyse (ör. dijital fotoğraf makinesi) başka kategoridekiler elenir
    # ("NB A7C monitör ayağı" bilgisayar-monitor, "A7C SmallRig Cage" fotograf-kamera-aksesuarlar).
    kalan = []
    for i in adaylar:
        i["kategori"] = kategori(i)
        if kat != "genel" and kat_mod.aksesuar_yolu_mu(i["kategori"]):
            ele(i, f"Aksesuar/parça kategorisinde ({i['kategori'].replace('-', ' ')})")
        else:
            kalan.append(i)
    adaylar = kalan
    tur_modu = tur_mod.tur_sorgusu_mu(sorgu)
    istenen_alt = tur_mod.sorgu_alt_turu(sorgu, kat) if tur_modu else None
    alt_hepsi = kriterler.get("alt_tur") == "hepsi"
    if tur_modu:
        # Alt tür (K-54): çocuk scooterı, hoverboard, elektrikli motosiklet, ofis bilgisayarı… aranan alt türle aynı
        # medyana girmez. Varsayılan: aranan alt tür dışındakiler elenir; "Diğer türleri de göster" seçiliyse
        # kalırlar ama kendi alt türleriyle kıyaslanır.
        kalan = []
        for i in adaylar:
            i["alt_tur"] = tur_mod.ilan_alt_turu(i, sorgu, kat)
            if istenen_alt and i["alt_tur"] != istenen_alt and not alt_hepsi:
                ele(i, f"Farklı tür ({tur_mod.alt_tur_adi(i['alt_tur'], sorgu, kat)})")
            else:
                kalan.append(i)
        adaylar = kalan
    sayac: Dict[str, int] = {}
    for i in adaylar if not (tur_modu or marka_modu) else []:
        # Tür aramasında aynı ürün birkaç kategoride olabilir (scooter: kickscooter, sıra dışı sporlar, oyuncak);
        # kategori ayıklaması parça/alt tür adımlarıyla yapılır
        if i["kategori"] and not i["model_belirsiz"]:
            sayac[i["kategori"]] = sayac.get(i["kategori"], 0) + 1
    if sayac:
        baskin, adet = max(sayac.items(), key=lambda x: x[1])
        if adet >= 3 and adet >= 0.5 * sum(sayac.values()):
            kalan = []
            for i in adaylar:
                # Ürün komşu kategoriye konmuş olabilir ("Sony A6400" video kamera altında); modeli açıkça yazıp ürün
                # fiyatı isteyen ilan kalır. Üst sınır "RTX 4070'li bilgisayar" gibi daha büyük ürünler içindir (K-92)
                komsu = urun_alt and i["fiyat"] >= urun_alt and not i["model_belirsiz"] and _acik_urun_mu(i, sorgu) and \
                    (i["fiyat"] <= 1.5 * urun_alt / URUN_FIYATI or (kat == "fotograf" and set_turu(i.get("baslik") or "") != "tek"))
                if i["kategori"] and i["kategori"] != baskin and not komsu:
                    ele(i, f"Farklı kategori ({i['kategori'].replace('-', ' ')})")
                else:
                    kalan.append(i)
            adaylar = kalan
    # Aşırı düşük fiyat: aksesuar, parça veya kapora (medyanın %30'u altı)
    if not (tur_modu or marka_modu) and len([i for i in adaylar if not i["model_belirsiz"]]) >= 5:
        med = median(i["fiyat"] for i in adaylar if not i["model_belirsiz"])
        kalan = []
        for i in adaylar:
            if i["fiyat"] < DUSUK_FIYAT_ORANI * med:
                ele(i, f"Fiyat medyanın %{round(100 * i['fiyat'] / med)}'i; aksesuar, parça veya kapora olabilir")
            else:
                kalan.append(i)
        adaylar = kalan

    # Lensli set: gövdeyle aynı medyana kıyaslanmaz. Kit lensli setler (28-60 vb.) kendi aralarında, ek/premium
    # lensli setler (85mm, Sigma, birden çok lens) ayrı grupta kıyaslanır (yalnızca telefon/tablet dışı aramalarda).
    set_kontrol = (not aks and kat_mod.kural_acik("set", kat) and model_bul(sorgu, marka_bul(sorgu)) is None
                   and not objektif and not SET_DESENI.search(_katla(sorgu))) or bool(marka_modu)
    for i in adaylar:
        i["grup"] = set_turu(i.get("baslik") or "") if set_kontrol else "tek"
        i["set"] = i["grup"] != "tek"

    for i in adaylar:
        i["yapilandirma"] = kat_mod.yapilandirma(i, kat)
        if marka_modu:
            kb = tur_mod.kume_bilgisi(i.get("baslik") or "")
            i["kume_ad"] = kb["ad"]
            i["yapilandirma"].update({"kume": kb["anahtar"], "paket": i["grup"]})
        if tur_modu:
            metin = f"{i.get('baslik') or ''}\n{i.get('aciklama') or ''}"
            mk, km = tur_mod.kume_bul(i.get("baslik") or "")
            if kat in ("telefon", "tablet", "konsol", "saat") and i.get("model"):
                mk, km = (mk or i["model"].split()[0]), i["model"]
            i["yapilandirma"].update({"tur": tur_mod.alt_tur_adi(i["alt_tur"], sorgu, kat), "kume": km, "marka": mk})
            if kat == "bisiklet":
                i["yapilandirma"]["guc"] = tur_mod.guc_sinifi(metin)
        if i["yapilandirma"].get("kayit") == "kayitsiz":
            # Yurt dışı / pasaport kayıtlı / süresi biten telefon ayrı ürün sayılır: kendi grubunda kıyaslanır,
            # önerilmez (K-50)
            i["grup"], i["set"] = "kayitsiz", False
    # Aranan hafıza hiçbir ilanda yazmıyor, aynı modelin başka hafızalı ilanları var ("iphone 17 pro max 128gb"): hafızası
    # yazmayan ilanı önermek tahmin olur (K-90)
    hafiza_yok = hafiza_bul(sorgu)
    if hafiza_yok and (any(i.get("hafiza_gb") == hafiza_yok for i in adaylar) or baska_hafiza < 3):
        hafiza_yok = None
    bilinen = [i for i in adaylar if not i["model_belirsiz"]]
    # Yapılandırma kıyas grupları (K-48): seviye → anahtar → fiyatlar (yalnızca tek ürün/gövde ilanları)
    seviye_gruplari = []
    seviyeler = [tuple(x) for x in kat_mod.KIYAS_SEVIYELERI.get(kat, [])]
    if tur_modu:
        # Tür aramasında: önce aynı alt tür + marka/model kümesi, sonra alt tür + kategori yapılandırması, motor
        # gücü (özellik tabanlı yedek), marka, en son yalnızca alt tür (K-54)
        seviyeler = [("tur", "kume")] + [("tur",) + s_ for s_ in seviyeler] + \
            ([("tur", "guc")] if kat == "bisiklet" else []) + [("tur", "marka"), ("tur",)]
    if marka_modu:
        # Marka aramasında her model kendi içinde (combo/paketler ayrı) kıyaslanır; modeller arası kıyas yok (K-54)
        seviyeler = [("kume", "paket"), ("kume",)]
    for alanlar in seviyeler:
        g: Dict[tuple, List[float]] = {}
        for i in bilinen:
            if (i["grup"] == "tek" or (marka_modu and i["grup"] == "kit")) and \
                    all(i["yapilandirma"].get(a) for a in alanlar):
                g.setdefault(tuple(i["yapilandirma"][a] for a in alanlar), []).append(i["fiyat"])
        seviye_gruplari.append((alanlar, g))
    # Türün içinde fiyatlar çok ayrışıyorsa (drone: 6.000 TL'lik Neo ile 180.000 TL'lik Mavic) modelin yeterli ilanı yokken
    # türün medyanıyla kıyas yapılmaz; ucuz model "çok uygun", pahalı model "çok pahalı" görünürdü (K-94)
    tek_f = sorted(i["fiyat"] for i in bilinen if i["grup"] == "tek") if tur_modu else []
    cok_ayrisik = len(tek_f) >= 10 and tek_f[9 * len(tek_f) // 10] > 5 * tek_f[len(tek_f) // 10]
    if cok_ayrisik:
        seviye_gruplari = seviye_gruplari[:1]
    grup_fiyat = {g: [i["fiyat"] for i in bilinen if i["grup"] == g] for g in GRUP_SIRASI}
    ana = grup_fiyat["tek"]
    fiyatlar = [i["fiyat"] for i in bilinen]
    st = _log_istatistik(ana or fiyatlar)
    setler = grup_fiyat["kit"] + grup_fiyat["ek_lens"]

    # V6: yapılandırma katsayıları (iki katı hafıza/RAM/ekran başına fiyat çarpanı) tek ürün ilanlarından
    deger_havuzu = [i for i in bilinen if i["grup"] == "tek"] or bilinen
    deger_katsayilari = {a: deger_mod.katsayi(deger_havuzu, a) for a in deger_mod.ALANLAR
                         if a == "hafiza" or a in {x for s_ in kat_mod.KIYAS_SEVIYELERI.get(kat, []) for x in s_} or
                         (a == "ekran" and kat in ("tv", "monitor"))}
    deger_ortalari = deger_mod.ortalar(deger_havuzu, deger_katsayilari)
    kopyalar = supheli.kopya_haritasi(adaylar)
    guven_baglami = supheli.baglam_hazirla(adaylar)
    ilan_nolari = [int(m.group(1)) for i in adaylar for m in [re.search(r"-(\d{6,12})/detay", i.get("url") or "")] if m]
    kartlar = []
    fiyatlar_sirali = _SiraliListe(sorted(fiyatlar))
    for i in adaylar:
        maddeler = _ozellik_onbellekli(i, kat)
        set_uygun = not i["model_belirsiz"]
        yapilandirma_notu = None
        if i["model_belirsiz"]:
            maddeler.append({"puan": 0, "metin": "Model başlıkta yok; ilan açılıp açıklamada doğrulanınca öneriye girer",
                             "tur": "bilgi"})
        i["renk_belirsiz"] = bool(renkler) and not renk_mod.ilan_renkleri(i, sorgu, bool(aks))
        if i["renk_belirsiz"]:
            # Renk hiç yazmıyor: ilan elenmez, fiyat kıyasında kalır; açılıp rengi okunmadan önerilmez (K-88)
            set_uygun = False
            maddeler.append({"puan": 0, "metin": f"Renk yazmıyor (aranan: {', '.join(sorted(renkler))}); ilan açılıp "
                             "rengi doğrulanınca öneriye girer", "tur": "bilgi"})
        if hafiza_yok and not i.get("hafiza_gb"):
            set_uygun = False
            maddeler.append({"puan": 0, "metin": f"Hafıza yazmıyor; aranan {hafiza_adi(hafiza_yok)} hiçbir ilanda yok, "
                             "doğrulanmadan önerilmez", "tur": "bilgi"})
        if i["grup"] == "kayitsiz":
            maddeler.append({"puan": 0, "metin": "Yurt dışı / kayıtsız cihaz: Türkiye'de kayıtlı cihazlarla kıyaslanmaz, "
                             "önerilmez (kayıt harcı ya da hattın kapanması fiyatı değiştirir)", "tur": "bilgi"})
        elif "kayit" in i["yapilandirma"] and i["yapilandirma"]["kayit"] is None and (i.get("aciklama") or "").strip():
            maddeler.append({"puan": 0, "metin": "Kayıt durumu (Türkiye / yurt dışı) yazmıyor; almadan önce sorun",
                             "tur": "not"})
        if i["grup"] == "kit" and not marka_modu:
            if len(grup_fiyat["kit"]) >= en_az_kiyas:
                kiyas, kiyas_adi = median(grup_fiyat["kit"]), "kit lensli set ilanlarının medyanı"
            else:
                # Aranan ürünün hiç tek/gövde ilanı yoksa ("DJI Mini 3 Pro Combo" tek ilan) set fiyat kıyası olmadan
                # önerilebilir; ilan açılıp doğrulanır. Tek ilan varsa öneri ondan seçilir (K-87)
                kiyas, kiyas_adi = None, None
                set_uygun = set_uygun and not ana
        elif i["grup"] == "kayitsiz":
            if len(grup_fiyat["kayitsiz"]) >= en_az_kiyas:
                kiyas, kiyas_adi = median(grup_fiyat["kayitsiz"]), "yurt dışı / kayıtsız ilanların medyanı"
            else:
                kiyas, kiyas_adi = None, None
            set_uygun = False
        elif i["grup"] == "ek_lens":
            # Lens değeri ilandan ilana çok değişir (50mm f1.8 ile 50mm f1.2 arasında kat kat fark): fiyat kıyası
            # yapılmaz, öneriye girmez; listede ayrı grupta durur.
            kiyas, kiyas_adi = None, None
            set_uygun = False
        else:
            temel = [] if ((tur_modu and (alt_hepsi or cok_ayrisik)) or marka_modu) else (ana or fiyatlar)
            kiyas = None
            for alanlar, g in seviye_gruplari:
                if marka_modu and i["grup"] != "tek" and "paket" not in alanlar:
                    continue  # combo/paket gövdeyle aynı medyana girmez
                anahtar = tuple(i["yapilandirma"].get(a) for a in alanlar)
                if all(anahtar) and len(g.get(anahtar, [])) >= en_az_kiyas:
                    kiyas = median(g[anahtar])
                    kiyas_adi = f"{kat_mod.seviye_adi(alanlar, i['yapilandirma'])} ilanların medyanı"
                    break
            if kiyas:
                pass
            elif len(temel) >= en_az_kiyas:
                kiyas = median(temel)
                kiyas_adi = "gövde/tek ürün ilanlarının medyanı" if setler else "tüm uygun ilanların medyanı"
                # Az ilanlı yapılandırma: medyan ilanın hafızasına/RAM'ine/ekranına göre düzeltilir; katsayı
                # ilanlardan öğrenilir, yeterli veri yoksa varsayılan (V6, K-66; eskiden sabit %8, K-31)
                kiyas, duz_notlar = deger_mod.duzelt(kiyas, i, deger_ortalari, deger_katsayilari)
                if duz_notlar:
                    kiyas_adi = "tüm uygun ilanların yapılandırmaya göre düzeltilmiş medyanı"
                    yapilandirma_notu = deger_mod.not_metni(duz_notlar)
            else:
                kiyas, kiyas_adi = None, None
        fark = None
        if kiyas:
            for m in maddeler:
                if m["tur"] == "shutter" and m["puan"] and m["metin"].endswith(")"):
                    # Puan ≈ medyanın yüzdesi: TL karşılığı da yazılır (K-55)
                    tl = round(abs(m["puan"]) / 100 * kiyas / 100) * 100
                    m["metin"] = m["metin"][:-1] + f"; ≈ {tl_bicim(tl)} {'değer kaybı' if m['puan'] < 0 else 'artı değer'})"
            fark = (i["fiyat"] - kiyas) / kiyas
            p = round(max(-25, min(30, -fark * 100)))
            yon = "altında" if fark < 0 else "üstünde"
            maddeler.insert(0, {"puan": p, "metin": f"Fiyat {kiyas_adi}nın %{abs(round(fark * 100))} {yon}"
                                + (f" ({yapilandirma_notu})" if yapilandirma_notu else ""), "tur": "fiyat"})
        elif i["grup"] == "kayitsiz":
            maddeler.insert(0, {"puan": 0, "metin": "Yurt dışı / kayıtsız; kıyas için yeterli benzer ilan yok",
                                "tur": "fiyat"})
        elif i["grup"] == "ek_lens":
            maddeler.insert(0, {"puan": 0, "metin": "Ek/premium lensli set; lens değeri ilana göre çok değiştiği için "
                                "fiyat kıyaslanmadı, öneriye alınmadı", "tur": "fiyat"})
        elif i["set"]:
            maddeler.insert(0, {"puan": 0, "metin": "Kit lensli set; kıyas için yeterli benzer set yok", "tur": "fiyat"})
        else:
            maddeler.insert(0, {"puan": 0, "metin": "Kıyas için yeterli benzer ilan yok", "tur": "fiyat"})
        if (tur_modu or marka_modu) and fark is not None and fark <= -0.65 and i["grup"] == "tek":
            # Kendi grubunun üçte birinden ucuz: parça, aksesuar ya da kapora (K-54)
            ele(i, f"Fiyat kendi grubunun medyanının %{round(100 * (1 + fark))}'i; parça, aksesuar ya da kapora olabilir")
            continue
        if fark is not None and fark <= (-0.75 if aks else -0.5) and not (i.get("aciklama") or "").strip():
            # Öz denetim (K-54): yarı fiyatına ilan açıklaması okunmadan önerilmez; açılıp okununca değerlendirilir
            set_uygun = False
            maddeler.append({"puan": 0, "metin": "Fiyat kendi grubunun yarısından az; parça ya da kapora olmadığı "
                             "açıklama okununca doğrulanır, o zamana kadar önerilmez", "tur": "bilgi"})
        # şüphe: fiyat kuralı için aykırılık bilgisi
        i["aykiri"] = "dusuk" if (fark is not None and fark <= -0.35) else None
        i["indirim"] = -fark if fark is not None else None
        sup = supheli.degerlendir(i, kopyalar, ilan_nolari, guven_baglami)
        sup_bulgu = [b for b in sup["bulgular"] if b["kural"] != "aciklama"]
        sup_skor = min(100, sum(b["puan"] for b in sup_bulgu))
        if sup_skor:
            maddeler.append({"puan": -round(sup_skor * 0.6), "metin": "Şüphe: " + "; ".join(b["gerekce"] for b in sup_bulgu),
                             "tur": "supheli"})
        if kriterler:
            neden_k = kriter_mod.uygula({"maddeler": maddeler, "fiyat": i["fiyat"], "grup": i["grup"],
                                         "supheli": supheli.seviye(sup_skor), "hafiza_gb": i.get("hafiza_gb")},
                                        i, kriterler)
            if neden_k:
                istek_elenen += bool(re.match(r"Kriteriniz: (?:bütçe|en az [\d.]+ TL|şehir|garanti en az|güç en)" + ("|Kriteriniz: deklanşör" if istek.shutter else "")
                                              + ("|Kriteriniz: pil sağlığı" if istek.pil else ""), neden_k))
                ele(i, neden_k)
                continue
        # "yurt dışı olmasın", "turuncu hariç", "kafessiz": taşıdığı bilinen ilan elenir, bilgi yazmayan kalır (K-96)
        dis_durum = [(x, dis_mod.tasiyor(i, x, sorgu)) for x in istek.dis]
        tasinan = [x.ad for x, v in dis_durum if v]
        if tasinan:
            istek_elenen += 1
            ele(i, f"İstemediğiniz özellik: {', '.join(tasinan)}")
            continue
        dis_belirsiz = [x.ad for x, v in dis_durum if v is None]
        # Aramada yazılan deklanşör, garanti ya da pil ölçütü ilanda yazmıyorsa ilan listede kalır ama önerilmez (K-94)
        eksik_olcut = kriter_mod.belirsizler(maddeler, istek, i)
        if eksik_olcut:
            set_uygun = False
            istek_belirsiz += 1
            maddeler.append({"puan": 0, "metin": f"{', '.join(eksik_olcut).capitalize()} yazmıyor; aradığınız ölçüte uyduğu "
                             "doğrulanmadan önerilmez", "tur": "bilgi"})
        if istek.sehir and not i.get("konum"):
            maddeler.append({"puan": 0, "metin": f"Konum yazmıyor; {istek.sehir} şehrinde olduğu doğrulanmadı", "tur": "bilgi"})
        ilan_ozellik = ozellik_mod.ilan_ozellikleri(i, ozellikler) if ozellikler else []
        toplam = max(0, min(100, TABAN + sum(m["puan"] for m in maddeler)))
        hasarli = any(m["tur"] == "hasar" for m in maddeler)
        kartlar.append({
            "id": i["id"], "baslik": i.get("baslik"), "fiyat": i["fiyat"], "kaynak": i.get("kaynak"),
            "url": i.get("url"), "konum": i.get("konum"), "hafiza_gb": i.get("hafiza_gb"),
            "puan": toplam, "maddeler": maddeler, "fiyat_farki": round(fark * 100) if fark is not None else None,
            "persentil": _persentil(i["fiyat"], fiyatlar_sirali), "supheli": supheli.seviye(sup_skor),
            "uygun": supheli.seviye(sup_skor) != "yüksek" and set_uygun, "hasarli": hasarli,
            "aciklama_var": bool((i.get("aciklama") or "").strip()), "set": i["set"], "kategori": i.get("kategori"),
            "grup": i["grup"], "grup_adi": GRUP_ADI[i["grup"]] if set_kontrol else "tek ürün",
            "model_belirsiz": i["model_belirsiz"], "renk_belirsiz": i["renk_belirsiz"],
            "yapilandirma": {a: v for a, v in i["yapilandirma"].items() if v},
            "tur_sorgusu": tur_modu, "model_adi": i.get("kume_ad"),
            "kiyas": round(kiyas) if kiyas else None,
            "fiyat_dususu": egilim_mod.ilan_dususu(i.get("fiyat_gecmisi") or []),
            "guven": sup["guven"], "ozellikler": ilan_ozellik, "olcut_belirsiz": eksik_olcut, "dis_belirsiz": dis_belirsiz,
        })

    # Sıra: önce gövde/tek ürün (öneri en başta), sonra kit lensli setler, sonra ek lensli setler; model belirsizler sonda
    kartlar.sort(key=lambda k: (k["model_belirsiz"], GRUP_SIRASI[k["grup"]], k["renk_belirsiz"], -k["puan"], k["fiyat"]))
    # Teklif aralığı (V2, K-62): puanı değiştirmez; kartta "Önerilen teklif" olarak görünür
    pazarlik.hepsine_uygula(kartlar, {i["id"]: i for i in ilanlar}, _katla)
    pahali = []
    # Parça aramasında ("scooter motoru") kıyas grubu değişik parçalardır; farkı pahalılık göstermez
    parca_aramasi = bool(aks) or aksesuar_mi(_katla(sorgu)) or bool(tur_mod.parca_mi(sorgu, []))
    for k in kartlar:
        if k["kiyas"] and not parca_aramasi and k["fiyat"] > (1 + COK_PAHALI) * k["kiyas"]:
            k["cok_pahali"], k["teklif_araligi"] = True, None  # 149.999 TL'lik ilana "146.250 TL teklif edin" denmez
            if k["uygun"]:
                pahali.append(k)
    uygunlar = [k for k in kartlar if k["uygun"] and not k.get("cok_pahali")]
    if istek.sehir and konum_var:
        # Taramada konum okunuyorsa konumu yazmayan ilan (ör. internet mağazası) aranan şehirde diye önerilmez (K-93)
        uygunlar = [k for k in uygunlar if k["konum"]]
    tekler = [k for k in uygunlar if k["grup"] == "tek"]
    set_adaylari = [k for k in uygunlar if k["grup"] == "kit"]
    havuz = tekler or uygunlar
    # Sorguda hafıza yazıyorsa ("iphone 17 pro max 512gb") öneri hafızası doğrulanmış ilandan seçilir: hafızası
    # yazmayan ucuz ilan 512 GB medyanına göre "çok ucuz" puanı alıp öneri oluyordu, büyük olasılıkla 256 GB'tı (K-86)
    h_sorgu = hafiza_bul(sorgu)
    if h_sorgu and any(k.get("hafiza_gb") == h_sorgu for k in havuz):
        havuz = [k for k in havuz if k.get("hafiza_gb") == h_sorgu]
    elif h_sorgu and not istek.dis and (istek_elenen or istek_belirsiz or pahali) and any(i.get("hafiza_gb") == h_sorgu for i in adaylar):
        havuz = []  # 512 GB ilanların hepsi bütçenin üstünde: hafızası yazmayan ucuz telefon 512 GB diye önerilmez (K-93)
    if objektif and objektif.diyafram and any(obj_mod.diyafram_dogrulandi(k["baslik"] or "", objektif) for k in havuz):
        havuz = [k for k in havuz if obj_mod.diyafram_dogrulandi(k["baslik"] or "", objektif)]
    if "yurt dışı" in ozellikler:
        # Yurt dışı cihaz olağan aramada önerilmez (K-50); burada kullanıcı onu istiyor. Kendi grubunun medyanıyla kıyaslanır (K-91)
        yd = [k for k in kartlar if k["grup"] == "kayitsiz" and k["supheli"] != "yüksek" and not k["model_belirsiz"]
              and not k["olcut_belirsiz"] and not k.get("cok_pahali") and "yurt dışı" in k["ozellikler"] and (not h_sorgu or k.get("hafiza_gb") == h_sorgu)]
        havuz = yd or havuz
    ozellik_pahali = False
    if ozellikler and havuz:
        # Aranan durum sözcüklerini ("kutulu", "düşük shutter") en çok yazan ilanların en iyisi (K-90)
        if any(ozellik_mod.somut_mu(o) for o in ozellikler) and not any(k["ozellikler"] for k in havuz):
            # "dji neo 2 kumandalı": özelliği yazan ilan paket/kit grubundaysa öneri oradan seçilir (K-91)
            havuz = [k for k in uygunlar if k["ozellikler"] and k["grup"] != "ek_lens"
                     and (not h_sorgu or k.get("hafiza_gb") in (h_sorgu, None))] or havuz
        en_cok = max(len(k["ozellikler"]) for k in havuz)
        yazan = [k for k in havuz if len(k["ozellikler"]) == en_cok]
        # "sony a7 iii 4k", "a7c 24 mp": ölçü modelin bütün ilanlarında aynıdır; yazıyor diye %20'den fazla ödenmez (K-98)
        if not tur_modu and set(yazan[0]["ozellikler"]) <= set(ozellik_mod.olculer(istek.urun)[0]) and yazan[0]["fiyat"] > 1.2 * havuz[0]["fiyat"]:
            ozellik_pahali = True
        else:
            havuz = yazan
    if istek.dis and havuz:
        # İstenmeyeni taşımadığı belli olan ilan varsa öneri ondan seçilir; yoksa bilginin yazmadığı söylenir (K-96)
        # Takas, çizik gibi ek bilgilerde bunun için %20'den fazla ödenmez.
        kimlik = dis_mod.kimlik_adlari(istek.dis)
        en_az = min(sum(x in kimlik for x in k["dis_belirsiz"]) for k in havuz)
        havuz = [k for k in havuz if sum(x in kimlik for x in k["dis_belirsiz"]) == en_az]
        en_az = min(len(k["dis_belirsiz"]) for k in havuz)
        belli = [k for k in havuz if len(k["dis_belirsiz"]) == en_az]
        if belli[0]["fiyat"] <= 1.2 * havuz[0]["fiyat"]:
            havuz = belli
    oneri = (havuz or [None])[0]
    if oneri and oneri["kiyas"] is None and not marka_modu:
        # Kıyas için yeterli ilan yokken puanda fiyat payı yoktur; 1 puan önde ama %20 pahalı ilan öneri oluyordu. Fiyat farkı,
        # fiyat maddesiyle aynı oranda (%1 = 1 puan) burada sayılır; %10'dan az fark ve şüpheli yarı fiyat sıralamayı değiştirmez (K-90)
        yakin = [k for k in havuz if k["kiyas"] is None and k["aciklama_var"] == oneri["aciklama_var"] and
                 (k is oneri or oneri["fiyat"] / 2 <= k["fiyat"] <= oneri["fiyat"] * 0.9)]
        en_uygun = max(yakin, key=lambda k: (k["puan"] - 100 * (k["fiyat"] / oneri["fiyat"] - 1), -k["fiyat"]))
        havuz = [en_uygun] + [k for k in havuz if k is not en_uygun]
        oneri = en_uygun
    if marka_modu:
        oneri = None  # farklı ürünler arasında tek genel öneri yapılmaz; modele göre liste (K-54)
    if kat in kat_mod.DOGRULANMIS_ONERI and oneri and not oneri["aciklama_var"]:
        # Telefon/tablette kayıt durumu, iCloud ve ekran değişimi açıklamada yazar: öneri açıklaması okunmuş ilandan
        # seçilir; okunmamış daha yüksek puanlılar "olası birinci" kalır ve önce açılır (K-50)
        okunmus = [k for k in havuz if k["aciklama_var"]]
        if okunmus:
            oneri = okunmus[0]
    if oneri:
        kartlar.remove(oneri)
        kartlar.insert(0, oneri)
    en_iyi_set = set_adaylari[0] if (tekler and set_adaylari) else None
    # "Yurt dışı / kayıtsız kabul ederim": kayıtsızlar kendi grubunda; en iyisi kayıtlı öneriyle yan yana (K-52)
    kayitsiz_kabul = kriterler.get("kayitsiz") == "kabul_ederim"
    en_iyi_kayitsiz = None
    if kayitsiz_kabul:
        ky = [k for k in kartlar if k["grup"] == "kayitsiz" and k["supheli"] != "yüksek" and not k["model_belirsiz"]
              and not k["olcut_belirsiz"] and not k.get("cok_pahali")]
        ky.sort(key=lambda k: (not k["aciklama_var"], -k["puan"], k["fiyat"]))
        en_iyi_kayitsiz = ky[0] if ky and not (oneri and oneri["grup"] == "kayitsiz") else None
    # Sınır hesabı: açıklaması okunmamış hangi ilan, okununca kendi grubunun en iyisini geçebilir? (K-42)
    en_iyi_puan = {}
    if oneri:
        en_iyi_puan[oneri["grup"]] = oneri["puan"]
    if en_iyi_kayitsiz:
        en_iyi_puan["kayitsiz"] = en_iyi_kayitsiz["puan"]
    for k in kartlar:
        if k["uygun"] and k["grup"] not in en_iyi_puan:
            en_iyi_puan[k["grup"]] = k["puan"]
    olasi = []
    for k in kartlar:
        k["ust_sinir"] = ust_sinir(k, sorgu_ham if aks else sorgu)
        if k["aciklama_var"] or k["grup"] == "ek_lens" or k["supheli"] == "yüksek" or \
                (k["grup"] == "kayitsiz" and not kayitsiz_kabul and "yurt dışı" not in ozellikler):
            continue
        hedef = en_iyi_puan.get(k["grup"], en_iyi_puan.get("tek", 0))
        if marka_modu:
            # Marka aramasında her modelin kendi birincisi: o modelde okunmuş en iyi ilanı geçebilecek olanlar
            anahtar = (k.get("yapilandirma") or {}).get("kume")
            hedef = max([x["puan"] for x in kartlar if x["aciklama_var"] and x["uygun"]
                         and (x.get("yapilandirma") or {}).get("kume") == anahtar and x["grup"] == k["grup"]] or [0])
        if k["ust_sinir"] > hedef or (k is oneri):
            olasi.append(k["id"])
    if oneri and not oneri["aciklama_var"]:
        # Açıklaması okunmamış ilan önerilirse güven düşük: kullanıcı ilanı açıp doğrulamalı (detay okunur)
        oneri = dict(oneri, dogrulanmadi=True)
        kartlar[0] = oneri
    temiz = [k for k in (tekler or uygunlar) if not k["hasarli"] and k["supheli"] == "düşük"]
    en_ucuz = min(temiz, key=lambda k: k["fiyat"]) if temiz else None
    istek_ozeti = None
    if any(istek[1:]):
        istek_ozeti = {"sehir": istek.sehir, "yazilan": kriter_mod.ozet({a: v for a, v in kriter_mod.birlestir({}, istek).items()}, kat),
                       "elenen": istek_elenen, "belirsiz": istek_belirsiz,
                       "belirsiz_ad": [ad for ad, v in (("deklanşör sayısı", istek.shutter), ("garanti süresi", istek.garanti),
                                                        ("pil sağlığı", istek.pil), ("güç (watt)", istek.guc or istek.guc_ust)) if v],
                       "oneri_yok": not oneri and not marka_modu,
                       "istenmeyen": [x.ad for x in istek.dis], "istenmeyen_belirsiz": oneri["dis_belirsiz"] if oneri else [],
                       "konum_belirsiz": bool(istek.sehir and oneri and not oneri["konum"])}
    # Fiyatı yüzünden önerilmeyen ilan: hiç öneri yoksa ya da aranan özelliği yalnızca o yazıyorsa nedeni söylenir (K-95)
    yok_ozellik = [o for o in ozellikler if oneri and o not in oneri["ozellikler"]]
    pahali = [k for k in pahali if not oneri or any(o in k["ozellikler"] for o in yok_ozellik)] if not marka_modu else []
    en_az_pahali = min(pahali, key=lambda k: k["fiyat"]) if pahali else None
    # Uygun ilan çıkmadıysa: aramadaki hangi söz hiçbir başlıkta geçmiyor?
    bilinmeyen_soz = []
    if not oneri and not marka_modu and not aks and not any(not k["model_belirsiz"] for k in kartlar):
        basliklar = " ".join(_katla(i.get("baslik") or "") for i in ilanlar)
        bilinmeyen_soz = [w for w in _sorgu_kelimeleri(sorgu) if re.fullmatch(r"[a-z]{3,}", w) and not tur_mod.marka(w) and w not in basliklar]
    kaynaklar: Dict[str, int] = {}
    for k in kartlar:
        kaynaklar[k["kaynak"]] = kaynaklar.get(k["kaynak"], 0) + 1
    return {
        "sorgu": sorgu_yazilan,
        "ozellik": list(ozellikler),  # aramada yazan durum sözcükleri (K-90)
        "ozellik_yok": yok_ozellik,
        "ozellik_pahali": ozellik_pahali,  # ölçüyü yazan ilan var ama belirgin pahalı
        "cok_pahali": {"adet": len(pahali), **{a: en_az_pahali[a] for a in ("id", "baslik", "fiyat", "kiyas", "fiyat_farki")}} if en_az_pahali else None,
        "bilinmeyen_soz": bilinmeyen_soz,
        "secenekler": None,  # "a7c veya a7 iii": her seçeneğin önerisi (K-97)
        "hafiza_yok": hafiza_yok,
        # Aramada yazan bütçe/şehir (K-93): ne anlaşıldı, uyan öneri yoksa kaç ilan bu yüzden elendi, konum doğrulanamadı mı
        "istek": istek_ozeti,
        "renk": sorted(renkler),  # aramada yazan renk aileleri; boşsa renk aranmadı (K-88)
        "kategori": kat,
        "kategori_adi": kat_mod.KATEGORI_ADI[kat],
        "model": model_bul(sorgu, marka_bul(sorgu)),
        "oneri_dogrulanmadi": bool(oneri and oneri.get("dogrulanmadi")),
        # Açıklaması okunmamış, okununca birinci olabilecek ilanlar; 0 ise öneri sınır hesabıyla kesin (K-42)
        "olasi_birinci_okunmadi": olasi,
        "ilan_sayisi": len(kartlar),
        "istatistik": st,
        "oneri": oneri,
        "en_ucuz": en_ucuz if (en_ucuz and oneri and en_ucuz["id"] != oneri["id"]) else None,
        "en_iyi_set": en_iyi_set,
        "en_iyi_kayitsiz": en_iyi_kayitsiz,
        "kriterler": kriter_mod.ozet(kriterler, kat),
        # Ürün türü araması (K-54): model kodu yok; parça/takas/alt tür ayıklandı, kümeyle kıyaslandı
        "tur_sorgusu": tur_modu,
        "marka_sorgusu": marka_modu,
        "modeller": _modeller(kartlar, en_az_kiyas) if marka_modu else None,
        "ayiklanan": ayiklanan,
        "aranan_alt_tur": tur_mod.alt_tur_adi(istenen_alt, sorgu, kat) if (tur_modu and istenen_alt) else None,
        "liste": kartlar,
        "elenen": elenen,
        "kaynaklar": kaynaklar,
    }


def _modeller(kartlar: List[Dict], en_az_kiyas: int) -> List[Dict]:
    """Marka araması için modele göre özet: model, ilan sayısı, medyan, en iyi teklif (açıklaması okunmuş olan ve
    henüz okunmamış en güçlü aday ayrı)."""
    gruplar: Dict[str, List[Dict]] = {}
    for k in kartlar:
        a = (k.get("yapilandirma") or {}).get("kume")
        if a:
            gruplar.setdefault(a, []).append(k)
    out = []
    for a, ks in gruplar.items():
        adlar: Dict[str, int] = {}
        for k in ks:
            if k.get("model_adi"):
                adlar[k["model_adi"]] = adlar.get(k["model_adi"], 0) + 1
        ad = max(adlar.items(), key=lambda x: (x[1], len(x[0])))[0] if adlar else a
        tek = [k for k in ks if k["grup"] == "tek"]
        siralı = sorted([k for k in ks if k["uygun"] or k["grup"] == "kit"], key=lambda k: (-k["puan"], k["fiyat"]))
        okunmus = [k for k in siralı if k["aciklama_var"] and k["supheli"] != "yüksek"]
        en_iyi = okunmus[0] if okunmus else None
        aday = siralı[0] if siralı else None
        out.append({
            "anahtar": a, "ad": ad, "adet": len(ks), "tek_adet": len(tek), "combo_adet": len(ks) - len(tek),
            "medyan": median([k["fiyat"] for k in tek]) if len(tek) >= en_az_kiyas else None,
            "en_ucuz": min(k["fiyat"] for k in ks),
            "en_iyi": {x: en_iyi[x] for x in ("id", "baslik", "fiyat", "puan", "url", "grup_adi")} if en_iyi else None,
            "en_guclu_aday": {x: aday[x] for x in ("id", "baslik", "fiyat", "puan", "url", "aciklama_var", "grup_adi")}
            if aday and aday is not en_iyi else None,
        })
    out.sort(key=lambda m: (-m["adet"], m["ad"]))
    return out[:40]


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
        "hasar": {h[0]: {"puan": h[2], "metin": h[3], "kelimeler": list(h[1]),
                         "kategoriler": sorted(h[4]) if len(h) > 4 else "hepsi"} for h in HASARLAR},
        "temiz_ifade_puani": 6,
        "durum": {k: v[0] for k, v in DURUM_PUANI.items()},
        "ozellikler": [{"desen": o[0], "puan": o[1], "metin": o[2],
                        "kategoriler": sorted(kat_mod.KURALLAR[o[3]]) if len(o) > 3 else "hepsi"} for o in OZELLIKLER],
        "kategori_en_cok_arti": dict(kat_mod.EN_COK_ARTI),
        "kategori_kurallari": {k: sorted(v) for k, v in kat_mod.KURALLAR.items()},
        "kiyas_seviyeleri": {k: [list(x) for x in v] for k, v in kat_mod.KIYAS_SEVIYELERI.items()},
        "garanti": {"3_aydan_az": 5, "3_5_ay": 7, "6_11_ay": 9, "12_23_ay": 12, "24_ay_ve_ustu": 14,
                    "resmi_suresiz": 8, "devam_suresiz": 7, "suresiz": 6, "yok_bitti": -2},
        "ekstralar": {ad: puan for _, puan, ad in EKSTRALAR} | {"en_cok": 6},
        "pil": {"90_ve_ustu": 4, "85_89": 1, "80_84": -2, "80_alti": -8},
        "aciklama_yok": -2,
        "shutter": {"yontem": "kalan ömür: (0,15 − çekim/ömür) × 50 puan", "notr_oran": SHUTTER_NOTR,
                    "en_cok": SHUTTER_EN_COK, "en_az": SHUTTER_EN_AZ, "varsayilan_omur": 150_000},
        "urun_yasi": {"6_ay_ve_alti": 3, "12_ay_ve_alti": 1},
        "dusuk_fiyat_orani": DUSUK_FIYAT_ORANI,
        "lensli_set_ayri_kiyas": True,
        "supheli_carpan": -0.6,
    }
