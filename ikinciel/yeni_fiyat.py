"""Sıfır fiyat katmanı (K-44): fiyat karşılaştırma sitelerinden yeni ürün fiyatı, taksit ve vade farkı.

Ekrem: "akakçe gibi yerlerdeki fiyatları da çekip kıyaslayabilmeli ... taksit seçenekleri ve vade farkı ...
sadece 2. eli değerlendirmek yanlış olur."

- Kaynak: Akakçe. robots.txt arama ve ürün sayfalarına izin veriyor (canlı yoklama 2026-12-20); skill'in kibar
  çekicisiyle okunur (robots, 5 sn, 6 saat önbellek, dürüst kimlik). Cimri ve Epey robots ile kapalı.
- Arama sayfası: ürün başına en düşük fiyat. Ürün sayfası: satıcı başına fiyat, kargo ve taksit kampanyaları.
- Taksit: peşin fiyat, taksit sayısı, vade farkı ve bugünkü değer (aylık fırsat maliyeti varsayımıyla).
- Karar: ikinci el öneri ile en iyi sıfır teklif etkin maliyetle ve garanti farkıyla karşılaştırılır.
"""

import html as _html
import json
import re
from typing import Dict, List, Optional
from urllib.parse import quote_plus, urljoin

AKAKCE_ARAMA = "https://www.akakce.com/arama/?q={q}"
YENI_GARANTI_AY = 24           # Türkiye'de yeni ürün yasal garanti süresi
VARSAYILAN_AYAR = {
    "aylik_oran": 0.03,        # paranın aylık fırsat maliyeti (mevduat/enflasyon varsayımı); kullanıcı değiştirebilir
    "garanti_ay_degeri": 0.004,  # eksik her garanti ayı yeni fiyatın %0,4'ü değerinde (24 ay ≈ %9,6)
    "sifir_marji": 0.05,       # sıfırın etkin maliyeti ikinci elin garanti farkıyla düzeltilmiş fiyatının %5 yakınındaysa "Sıfır al"
}


def _tl(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " TL"


# ---------------- ayrıştırma ----------------
def _ozellikler(html: str) -> str:
    """Akakçe sayfasındaki gömülü bileşen verisi (props="...") ve JSON-LD; HTML kaçışları çözülmüş."""
    return _html.unescape(html)


def arama_ayristir(html: str, taban: str = "https://www.akakce.com/") -> List[Dict]:
    """Arama sayfası: [{ad, en_dusuk, satici_sayisi, url, kategori}] (ürün başına en düşük fiyat).

    Her ürün kendi kaydı içinde okunur ('{"code":[0,' ile başlayan parça); bir ürünün adı ile başka bir ürünün
    adresi karışmasın (1.4.0'da "A7C Body" adı USB hub adresiyle eşleşmişti, K-45)."""
    h = _ozellikler(html)
    urunler, gorulen = [], set()
    for parca in re.split(r'(?=\{"code":\[0,\d+\])', h)[1:]:
        parca = parca[:3000]
        fiyat = re.search(r'"price":\[0,([\d.]+)\]', parca)
        ad = re.search(r'"name":\[0,"([^"]+)"\]', parca)
        url = re.search(r'"url":\[0,"(/[^"]+-fiyati,\d+\.html)"\]', parca)
        if not (fiyat and ad and url):
            continue
        tam = urljoin(taban, url.group(1))
        if tam in gorulen:
            continue
        gorulen.add(tam)
        sayi = re.search(r'"countOfPrices":\[0,(\d+)\]', parca)
        urunler.append({"ad": ad.group(1), "en_dusuk": float(fiyat.group(1)),
                        "satici_sayisi": int(sayi.group(1)) if sayi else None, "url": tam,
                        "kategori": url.group(1).strip("/").split("/")[0]})
    return urunler


TAKSIT_SIFIR_FARK = re.compile(r"(pe[sş]in fiyat[iı]na|vade fark[iı]?s[iı]z|faizsiz|komisyonsuz)\s*(\d{1,2})\s*taksit", re.I)
TAKSIT_TUTAR = re.compile(r"(\d{1,2})\s*[x×]\s*([\d.]+(?:,\d{1,2})?)\s*(tl|₺)", re.I)
TAKSIT_GENEL = re.compile(r"(\d{1,2})\s*taksit", re.I)


def taksitleri_coz(metinler: List[str], fiyat: float) -> List[Dict]:
    """Kampanya metinlerinden taksit planları: {ay, aylik, toplam, vade_farki, kaynak_metin}."""
    planlar = {}
    for t in metinler:
        for m in TAKSIT_SIFIR_FARK.finditer(t):
            n = int(m.group(2))
            if 2 <= n <= 36:
                planlar[(n, 0.0)] = {"ay": n, "aylik": round(fiyat / n, 2), "toplam": fiyat, "vade_farki": 0.0,
                                     "bilinen": True, "metin": t.strip()}
        for m in TAKSIT_TUTAR.finditer(t):
            n = int(m.group(1))
            aylik = float(m.group(2).replace(".", "").replace(",", "."))
            if 2 <= n <= 36 and aylik > 0:
                toplam = n * aylik
                planlar[(n, round(toplam / fiyat - 1, 4))] = {"ay": n, "aylik": aylik, "toplam": round(toplam, 2),
                                                             "vade_farki": round(toplam / fiyat - 1, 4),
                                                             "bilinen": True, "metin": t.strip()}
        if not TAKSIT_SIFIR_FARK.search(t) and not TAKSIT_TUTAR.search(t):
            for m in TAKSIT_GENEL.finditer(t):
                n = int(m.group(1))
                if 2 <= n <= 36 and (n, None) not in planlar:
                    # Vade farkı yazmıyor: hesaplanamaz, yalnızca bilgi olarak gösterilir
                    planlar[(n, None)] = {"ay": n, "aylik": None, "toplam": None, "vade_farki": None,
                                          "bilinen": False, "metin": t.strip()}
    return sorted(planlar.values(), key=lambda p: (not p["bilinen"], -p["ay"]))


def urun_ayristir(html: str, url: str = "") -> Dict:
    """Ürün sayfası: {ad, teklifler: [{satici, fiyat, kargo, toplam_pesin, taksitler, metinler}]}."""
    h = _ozellikler(html)
    ad = None
    m = re.search(r'"@type":"ProductGroup".*?"name":"([^"]+)"', h) or re.search(r'"h1":\[0,"([^"]+)"\]', h)
    if m:
        ad = m.group(1)
    teklifler, gorulen = [], set()
    # Gömülü satıcı kayıtları: her biri '"pgCode":[0,...' ile başlar; fiyat, satıcı, kargo, kampanya metinleri içerir
    parcalar = re.split(r'(?=\{"pgCode":\[0,)', h)
    for p in parcalar[1:]:
        p = p[:4000]
        satici = re.search(r'"vdName":\[0,"([^"]+)"\]', p)
        fiyat = re.search(r'"price":\[0,([\d.]+)\]', p)
        if not satici or not fiyat:
            continue
        kargo = re.search(r'"shipPrice":\[0,([\d.]+)\]', p)
        metinler = re.findall(r'"type":\[0,"Installment"\],"text":\[0,"([^"]+)"\]', p)
        slogan = re.search(r'"sloganText":\[0,"([^"]+)"\]', p)
        if slogan:
            metinler.append(slogan.group(1))
        f, k = float(fiyat.group(1)), float(kargo.group(1)) if kargo else 0.0
        anahtar = (satici.group(1), f)
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        teklifler.append({"satici": satici.group(1), "fiyat": f, "kargo": k, "toplam_pesin": f + k,
                          "metinler": list(dict.fromkeys(metinler)),
                          "taksitler": taksitleri_coz(metinler, f + k)})
    if not teklifler:
        # Yedek: JSON-LD teklifleri (taksit bilgisi olmadan)
        for blok in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
            try:
                veri = json.loads(blok)
            except ValueError:
                continue
            for o in ((veri.get("offers") or {}).get("offers") or []) if isinstance(veri, dict) else []:
                try:
                    f = float(o.get("price"))
                except (TypeError, ValueError):
                    continue
                s = (o.get("seller") or {}).get("name") or "?"
                if (s, f) not in gorulen:
                    gorulen.add((s, f))
                    teklifler.append({"satici": s, "fiyat": f, "kargo": 0.0, "toplam_pesin": f, "metinler": [],
                                      "taksitler": []})
    teklifler.sort(key=lambda t: t["toplam_pesin"])
    return {"ad": ad, "url": url, "teklifler": teklifler}


# ---------------- taksit değerlendirmesi ----------------
def bugunku_deger(aylik: float, ay: int, oran: float) -> float:
    """Bir ay sonra başlayan eşit taksitlerin bugünkü değeri."""
    if oran <= 0:
        return aylik * ay
    return aylik * (1 - (1 + oran) ** -ay) / oran


def teklif_degerlendir(t: Dict, oran: float) -> Dict:
    """Peşin ve her bilinen taksit planı için bugünkü değer; en düşük etkin maliyet."""
    pesin = t["toplam_pesin"]
    en_iyi = {"tur": "peşin", "etkin": pesin, "plan": None}
    planlar = []
    for p in t.get("taksitler") or []:
        if not p["bilinen"]:
            planlar.append(dict(p, bugunku_deger=None))
            continue
        bd = round(bugunku_deger(p["aylik"], p["ay"], oran), 2)
        planlar.append(dict(p, bugunku_deger=bd))
        if bd < en_iyi["etkin"]:
            en_iyi = {"tur": f"{p['ay']} taksit", "etkin": bd, "plan": p}
    return dict(t, planlar=planlar, etkin_maliyet=round(en_iyi["etkin"], 2), en_iyi_odeme=en_iyi["tur"],
                taksit_kazanci=round(pesin - en_iyi["etkin"], 2))


# ---------------- eşleştirme ve karar ----------------
def _grup_ve_uygun(ad: str, sorgu: str) -> Optional[str]:
    """Ürün adı aranan modelin kendisi mi? Model kelimesi adda tam geçmeli (A7C; "A 7 Port", A7C II, A7CR değil)."""
    from .yazilis import sorgu_ortak
    sorgu = sorgu_ortak(sorgu)
    from . import teklif
    neden = teklif.eleme_nedeni({"baslik": ad, "model": None}, sorgu)
    if neden:  # "Model başlıkta yok" dahil: sıfır üründe model adda yazmalı
        return None
    from . import kategori
    set_var = kategori.kural_acik("set", kategori.kategori_bul(sorgu)) and \
        teklif.model_bul(sorgu, teklif.marka_bul(sorgu)) is None
    return teklif.set_turu(ad) if set_var else "tek"


# Akakçe ürün adresinin ilk parçası kategoridir ("/cep-telefonu/en-ucuz-...", "/sarj-kablosu/..."). Aksesuar
# kategorisindeki ürün ("iPhone 17 Pro Max ... Şarj Kablosu") sıfır cihaz sayılmaz (K-50).
AKAKCE_KATEGORI = {"telefon": r"cep-telefonu", "tablet": r"tablet", "dizustu": r"laptop|notebook|dizustu",
                   "fotograf": r"fotograf-makinesi|aynasiz|dslr|video-kamera|aksiyon-kamera",
                   "konsol": r"oyun-konsol|konsol", "saat": r"akilli-saat|akilli-bileklik|saat",
                   "ekran_karti": r"ekran-karti", "islemci": r"islemci", "masaustu": r"masaustu|bilgisayar|all-in-one|mini-pc",
                   "lens": r"objektif|lens", "kulaklik": r"kulaklik|hoparlor|soundbar|ses-sistemi",
                   "tv": r"televizyon|tv", "monitor": r"monitor",
                   "ev_aleti": r"supurge|kahve|fritoz|airfryer|mutfak|blender|utu|sac|beyaz-esya|klima|buzdolabi|camasir|bulasik",
                   "bisiklet": r"bisiklet|scooter", "koleksiyon": r"lego|oyuncak|figur|koleksiyon",
                   "giyim": r"ayakkabi|sneaker|giyim|mont|ceket|canta|bot|terlik"}
AKSESUAR_KATEGORI = re.compile(r"kablo|kilif|koruyucu|sarj|adaptor|powerbank|aksesuar|batarya|tripod|canta|stand|"
                               r"kordon|kayis|lens-kapag|filtre|hafiza-karti|bellek|kulaklik|yedek-parca")


def kategori_uygun(url: str, sorgu: str) -> bool:
    from .yazilis import sorgu_ortak
    sorgu = sorgu_ortak(sorgu)
    from urllib.parse import urlparse
    from . import kategori
    yol = (urlparse(url or "").path or "").strip("/").split("/")
    if len(yol) < 2:
        return True  # kategori bilinmiyor
    k = yol[0]
    beklenen = AKAKCE_KATEGORI.get(kategori.kategori_bul(sorgu))
    if beklenen and re.search(beklenen, k):
        return True
    if AKSESUAR_KATEGORI.search(k):
        return False
    return not beklenen


def yapilandirma_uyar(ad: str, oneri: Optional[Dict], sorgu: str) -> bool:
    """Sıfır ürün önerinin yapılandırmasıyla (hafıza, tablette bağlantı, dizüstünde işlemci/RAM) çelişmiyor mu?
    Ürün adında yazmayan alan çelişki sayılmaz (K-48)."""
    from .yazilis import sorgu_ortak
    sorgu = sorgu_ortak(sorgu)
    from . import kategori
    from .normalize import hafiza_bul
    if not oneri:
        return True
    kat = kategori.kategori_bul(sorgu)
    y_oneri = dict(oneri.get("yapilandirma") or {})
    if oneri.get("hafiza_gb"):
        y_oneri["hafiza"] = oneri["hafiza_gb"]
    y_urun = kategori.yapilandirma({"baslik": ad, "hafiza_gb": hafiza_bul(ad)}, kat)
    for alan in ("hafiza", "baglanti", "cip", "ram"):
        if y_oneri.get(alan) and y_urun.get(alan) and y_oneri[alan] != y_urun[alan]:
            return False
    return True


def _garanti_ay(kart: Dict) -> Optional[int]:
    for m in kart.get("maddeler") or []:
        if m.get("tur") != "garanti":
            continue
        a = re.search(r"\((\d+) ay\)", m["metin"])
        y = re.search(r"\((\d+) yıl\)", m["metin"])
        if a:
            return int(a.group(1))
        if y:
            return 12 * int(y.group(1))
        if "yok" in m["metin"] or "bitmiş" in m["metin"]:
            return 0
        return 6  # "garantili" ama süre yazmıyor: kısa kabul edilir
    return 0


# Sıfır teklif akla yatkınlığı (K-59): A7 III için Pttavm'de 2.149 TL'lik teklif (aksesuar/hatalı ilan) "Sıfır al"
# kararı verdirdi. Sıfır ürün, ikinci el ortancasının %40'ından ya da aynı ürünün diğer tekliflerinin
# ortancasının %50'sinden ucuzsa karşılaştırmaya alınmaz.
SIFIR_IKINCI_EL_ALT_ORAN = 0.40
SIFIR_TEKLIF_ALT_ORAN = 0.50


def _medyan(degerler: List[float]) -> Optional[float]:
    d = sorted(x for x in degerler if x)
    if not d:
        return None
    n = len(d)
    return d[n // 2] if n % 2 else (d[n // 2 - 1] + d[n // 2]) / 2


def _ikinci_el_ortasi(ikinci_el: Dict) -> Optional[float]:
    oneri = ikinci_el.get("oneri") or {}
    for anahtar in ("kiyas", "grup_medyan", "medyan"):
        if oneri.get(anahtar):
            return float(oneri[anahtar])
    st = ikinci_el.get("istatistik") or {}
    if st.get("medyan"):
        return float(st["medyan"])
    return float(oneri["fiyat"]) if oneri.get("fiyat") else None


def _teklif_supheli(fiyat: float, urun_ortasi: Optional[float], ikinci_el_orta: Optional[float]) -> Optional[str]:
    if ikinci_el_orta and fiyat < SIFIR_IKINCI_EL_ALT_ORAN * ikinci_el_orta:
        return (f"ikinci el ortancasının ({_tl(ikinci_el_orta)}) %{round(100 * fiyat / ikinci_el_orta)}'i; "
                f"sıfır ürün bu kadar ucuz olmaz")
    if urun_ortasi and fiyat < SIFIR_TEKLIF_ALT_ORAN * urun_ortasi:
        return f"aynı ürünün diğer tekliflerinin ortancasının ({_tl(urun_ortasi)}) yarısından ucuz"
    return None


def karsilastir(ikinci_el: Dict, urunler: List[Dict], sorgu: str, ayar: Optional[Dict] = None) -> Optional[Dict]:
    """İkinci el öneri ile en iyi sıfır teklifin karşılaştırması (aynı grup: gövde ile gövde, kit ile kit)."""
    ayar = dict(VARSAYILAN_AYAR, **(ayar or {}))
    oneri = ikinci_el.get("oneri")
    hedef_grup = (oneri or {}).get("grup", "tek")
    adaylar = []
    atlanan = []
    elenen = []
    ikinci_el_orta = _ikinci_el_ortasi(ikinci_el)
    for u in urunler:
        if _grup_ve_uygun(u.get("ad") or "", sorgu) != hedef_grup or not kategori_uygun(u.get("url"), sorgu):
            continue
        if not yapilandirma_uyar(u.get("ad") or "", oneri, sorgu):
            atlanan.append(u.get("ad"))
            continue
        teklifler = u.get("teklifler") or []
        orta = _medyan([t["toplam_pesin"] for t in teklifler])
        for t in teklifler:
            neden = _teklif_supheli(t["toplam_pesin"], orta, ikinci_el_orta)
            if neden:
                elenen.append({"satici": t.get("satici"), "toplam_pesin": t["toplam_pesin"], "neden": neden})
                continue
            adaylar.append(dict(teklif_degerlendir(t, ayar["aylik_oran"]), urun=u.get("ad"), urun_url=u.get("url")))
    if not adaylar and elenen:
        return {"karar": None, "en_iyi": None, "elenen_teklifler": elenen,
                "neden": "Akakçe'deki sıfır teklifler ikinci el fiyatlarına göre inanılmayacak kadar ucuz "
                         "(aksesuar ya da hatalı ilan olabilir); karşılaştırma yapılmadı."}
    if not adaylar:
        if atlanan:
            return {"karar": None, "en_iyi": None,
                    "neden": "Akakçe'de okunan sıfır ürün önerinin yapılandırmasından farklı (" +
                             ", ".join(str(a)[:50] for a in atlanan[:2]) + "); aynı yapılandırma bulunamadı."}
        return None
    adaylar.sort(key=lambda t: t["etkin_maliyet"])
    en_iyi = adaylar[0]
    en_ucuz_pesin = min(adaylar, key=lambda t: t["toplam_pesin"])
    sonuc = {
        "kaynak": "akakce",
        "grup": hedef_grup,
        "en_iyi": en_iyi,
        "en_ucuz_pesin": en_ucuz_pesin if en_ucuz_pesin is not en_iyi else None,
        "teklif_sayisi": len(adaylar),
        "ilk_teklifler": adaylar[:5],
        "elenen_teklifler": elenen,
        "varsayimlar": ayar,
    }
    if oneri:
        g = _garanti_ay(oneri) or 0
        eksik = max(0, YENI_GARANTI_AY - g)
        garanti_degeri = round(eksik * ayar["garanti_ay_degeri"] * en_iyi["etkin_maliyet"], 2)
        duzeltilmis = oneri["fiyat"] + garanti_degeri
        fark = round(en_iyi["etkin_maliyet"] - duzeltilmis, 2)
        sifir_al = en_iyi["etkin_maliyet"] <= duzeltilmis * (1 + ayar["sifir_marji"])
        sonuc.update({
            "ikinci_el_fiyat": oneri["fiyat"], "ikinci_el_garanti_ay": g, "garanti_farki_degeri": garanti_degeri,
            "ikinci_el_duzeltilmis": round(duzeltilmis, 2), "fark": fark, "karar": "sifir" if sifir_al else "ikinci_el",
            "ozet": (f"Sıfır al: en iyi sıfır teklif ({en_iyi['satici']}, {en_iyi['en_iyi_odeme']}) bugünkü değerle "
                     f"{_tl(en_iyi['etkin_maliyet'])}; ikinci el öneri {_tl(oneri['fiyat'])} + eksik {eksik} ay garanti "
                     f"≈ {_tl(duzeltilmis)}. Fark %{abs(round(100 * fark / duzeltilmis))} içinde."
                     if sifir_al else
                     f"İkinci el al: öneri {_tl(oneri['fiyat'])}, en iyi sıfır teklif ({en_iyi['satici']}, "
                     f"{en_iyi['en_iyi_odeme']}) bugünkü değerle {_tl(en_iyi['etkin_maliyet'])}. Eksik {eksik} ay "
                     f"garantinin değeri ({_tl(garanti_degeri)}) eklenince bile ikinci el {_tl(fark)} daha ucuz."),
        })
    return sonuc


def akakce_arama_url(sorgu: str) -> str:
    from .istek import urun
    return AKAKCE_ARAMA.format(q=quote_plus(urun(sorgu)))
