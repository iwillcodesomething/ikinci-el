"""Kişisel kriterler: "Benim için önemli" (K-52).

İsteğe bağlıdır; hiçbir kriter seçilmezse motor bugünkü gibi çalışır. Her ürün türü için o türe uyan kriterler
gösterilir. Üç durumlu kriterler:
- "kabul_etmem": bu özelliği taşıyan ilan elenir (gerekçesi "Kriteriniz: …").
- "varsayilan": motorun olağan artı/eksi puanı.
- "onemli_degil": bu özelliğin eksi puanı sıfırlanır (ilan cezalandırılmaz).
Yurt dışı / kayıtsız için üçüncü durum "kabul_ederim"dir: kayıtsızlar kendi grubunda kıyaslanır ve en iyisi ayrı bir
kartta, kayıtlı öneriyle yan yana gösterilir (kayıtlı ilanların medyanına karışmaz).
Sayısal kriterler: bütçe (en çok TL), pil sağlığı alt sınırı, deklanşör / şarj döngüsü üst sınırı, en az depolama.
Metin kriterleri: şehir (ilan konumunda geçmeli), renk (başlık ya da açıklamada geçmeli).
Seçimler ürün türüne göre saklanır; değiştirince yeni istek atılmadan yeniden puanlanır.
"""

import json
import os
import re
from typing import Dict, List, Optional

from . import kategori as kat_mod, tur as tur_mod

UC_DURUM = ["kabul_etmem", "varsayilan", "onemli_degil"]

# (kimlik, ad, kategoriler (None = hepsi), açıklama, madde eşleşmesi)
UC_DURUMLU = [
    ("kayitsiz", "Yurt dışı / kayıtsız cihaz", {"telefon", "tablet"},
     "YD, pasaport kaydı, süresi biten IMEI", r"^Yurt dışı / kayıtsız|^Pasaportla kayıtlı"),
    ("ekran_degisim", "Ekranı değişmiş (sorunsuz olsa da)", {"telefon", "tablet", "saat", "dizustu"},
     "Ekran değişimi, True Tone yok", r"^Ekranı değişmiş|^True Tone"),
    ("parca_degisim", "Parça değişmiş / tamir görmüş", None,
     "Batarya, anakart, kasa değişimi; bilinmeyen parça", r"^Parça değişmiş|^Bilinmeyen/orijinal olmayan parça"),
    ("cizik", "Çizik / sıyrık", None, "Kozmetik çizikler", r"^Çizik veya sıyrık"),
    ("darbe", "Darbe / ezik / deformasyon", None, "Kasada darbe, ezik, eğilme", r"^Deformasyon"),
    ("faturasiz", "Faturasız", None, "Faturası olmayan ilan", r"^Faturası yok"),
    ("kutusuz", "Kutusuz", None, "Kutusu olmayan ilan", r"^Kutusu yok"),
    ("garantisiz", "Garantisi yok / bitmiş", None, "Garantisi biten ya da olmayan", r"^Garantisi yok"),
    ("takas", "Takas da isteyen ilan", None, "Takas teklifine açık ilanlar", r"^Takas"),
    ("mining", "Madencilikte kullanılmış", {"ekran_karti"}, "Kripto madenciliğinde çalışmış kart", r"^Madencilikte"),
    ("kaza", "Kaza geçirmiş", {"bisiklet"}, "Kaza/devrilme geçmişi", r"^Kaza"),
    ("leke", "Leke / yırtık", {"mobilya", "giyim"}, "Leke, yırtık, aşınma", r"^Leke|^Yırtık"),
    ("eksik_parca", "Eksik parça / aparat", {"ev_aleti", "koleksiyon"}, "Eksik başlık, aparat, parça",
     r"^Eksik parça"),
    ("supheli_orta", "Orta derece şüpheli ilan", None, "Havale, kapora, platform dışı iletişim", None),
    # Ürün türü aramasında (K-54): çocuk ürünü, hoverboard, ofis bilgisayarı gibi diğer alt türler. Varsayılan:
    # yalnızca aranan tür; "hepsi": diğerleri de listelenir ama kendi alt türleriyle kıyaslanır.
    ("alt_tur", "Diğer türler (çocuk, hoverboard, ofis modeli…)", None,
     "Ürün türü aramasında aranan türün dışındakiler", None),
]
SAYISAL = [
    ("butce", "Bütçe (en çok TL)", None, "TL"),
    ("pil_min", "Pil sağlığı en az (%)", {"telefon", "tablet", "dizustu", "saat", "kulaklik", "bisiklet"}, "%"),
    ("shutter_max", "Deklanşör sayısı en çok", {"fotograf"}, "çekim"),
    ("dongu_max", "Pil döngüsü en çok", {"dizustu"}, "döngü"),
    ("hafiza_min", "Depolama en az (GB)", {"telefon", "tablet", "dizustu", "konsol"}, "GB"),
    ("km_max", "Kilometre en çok", {"bisiklet"}, "km"),
    ("menzil_min", "Menzil en az", {"bisiklet"}, "km"),
]
METIN = [
    ("sehir", "Şehir (elden teslim için)", None, "ör. İstanbul, Ankara"),
    ("renk", "Renk", {"telefon", "tablet", "saat", "konsol", "dizustu"}, "ör. siyah, titanyum"),
]


def _uygun(kats, kat):
    return kats is None or kat in kats


def tanimlar(kat: str) -> List[Dict]:
    """Arayüz için bu ürün türündeki kriterler."""
    out = []
    for k, ad, kats, acik, _ in UC_DURUMLU:
        if _uygun(kats, kat):
            secenekler = (["kabul_etmem", "varsayilan", "kabul_ederim"] if k == "kayitsiz" else
                          ["varsayilan", "hepsi"] if k == "alt_tur" else UC_DURUM)
            out.append({"id": k, "ad": ad, "tur": "uc_durum", "aciklama": acik, "secenekler": secenekler})
    for k, ad, kats, birim in SAYISAL:
        if _uygun(kats, kat):
            out.append({"id": k, "ad": ad, "tur": "sayi", "birim": birim})
    for k, ad, kats, ipucu in METIN:
        if _uygun(kats, kat):
            out.append({"id": k, "ad": ad, "tur": "metin", "ipucu": ipucu})
    return out


# ---------------- saklama ----------------
def _yol(dizin: str) -> str:
    return os.path.join(dizin, "kriterler.json")


def oku(dizin: str, kat: str) -> Dict:
    try:
        with open(_yol(dizin), encoding="utf-8") as f:
            return (json.load(f) or {}).get(kat) or {}
    except (OSError, ValueError):
        return {}


def temizle(kat: str, gelen: Dict) -> Dict:
    """Yalnızca bu türdeki bilinen kriterler, makul değerlerle; varsayılanlar saklanmaz."""
    izinli = {t["id"]: t for t in tanimlar(kat)}
    out = {}
    for k, v in (gelen or {}).items():
        t = izinli.get(k)
        if not t or v in (None, "", "varsayilan"):
            continue
        if t["tur"] == "uc_durum" and v in t["secenekler"]:
            out[k] = v
        elif t["tur"] == "sayi":
            try:
                n = float(str(v).replace(".", "").replace(",", "."))
            except ValueError:
                continue
            if 0 < n < 10_000_000:
                out[k] = n
        elif t["tur"] == "metin":
            s = re.sub(r"\s+", " ", str(v)).strip()[:80]
            if s:
                out[k] = s
    return out


def kaydet(dizin: str, kat: str, gelen: Dict) -> Dict:
    try:
        with open(_yol(dizin), encoding="utf-8") as f:
            hepsi = json.load(f) or {}
    except (OSError, ValueError):
        hepsi = {}
    hepsi[kat] = temizle(kat, gelen)
    with open(_yol(dizin), "w", encoding="utf-8") as f:
        json.dump(hepsi, f, ensure_ascii=False)
    return hepsi[kat]


def ozet(kriterler: Dict, kat: str) -> List[str]:
    """Sonuç kartında ve dışa aktarımda gösterilecek etkin kriterler (sade Türkçe)."""
    adlar = {t["id"]: t for t in tanimlar(kat)}
    durum_adi = {"kabul_etmem": "kabul etmem", "onemli_degil": "önemli değil", "kabul_ederim": "kabul ederim",
                 "hepsi": "hepsini göster (ayrı kıyas)"}
    out = []
    for k, v in kriterler.items():
        t = adlar.get(k)
        if not t:
            continue
        if t["tur"] == "uc_durum":
            out.append(f"{t['ad']}: {durum_adi.get(v, v)}")
        elif t["tur"] == "sayi":
            out.append(f"{t['ad']}: {int(v):,}".replace(",", "."))
        else:
            out.append(f"{t['ad']}: {v}")
    if kriterler.get("butce_min"):  # yalnızca aramada yazılır, panelde yoktur (K-93)
        out.append(f"Fiyat en az: {int(kriterler['butce_min']):,} TL".replace(",", "."))
    if kriterler.get("garanti_min"):  # yalnızca aramada yazılır (K-94)
        out.append(f"Garanti süresi en az: {sure_adi(kriterler['garanti_min'])}")
    if kriterler.get("istenmeyen"):  # yalnızca aramada yazılır (K-96)
        out.append(f"İstenmeyen: {kriterler['istenmeyen']}")
    if kriterler.get("guc_min"):  # yalnızca aramada yazılır (K-95)
        out.append(f"Güç en az: {int(kriterler['guc_min'])} W")
    if kriterler.get("guc_max"):
        out.append(f"Güç en çok: {int(kriterler['guc_max'])} W")
    return out


def birlestir(kriterler: Optional[Dict], istek) -> Dict:
    """Kayıtlı ölçütlerle aramada yazılan bütçe ve şehri yalnızca bu arama için birleştirir (K-93). Kayıtlı seçim değişmez.
    Bütçede dar olan geçerlidir; aramada şehir yazıldıysa o arama için o şehir geçerlidir."""
    k = dict(kriterler or {})
    if istek.en_cok:
        k["butce"] = min(istek.en_cok, k["butce"]) if k.get("butce") else istek.en_cok
    if istek.en_az:
        k["butce_min"] = istek.en_az
    if istek.sehir:
        k["sehir"] = istek.sehir
    if istek.shutter:
        k["shutter_max"] = min(istek.shutter, k["shutter_max"]) if k.get("shutter_max") else istek.shutter
    if istek.pil:
        k["pil_min"] = max(istek.pil, k.get("pil_min") or 0)
    if istek.garanti:
        k["garanti_min"] = istek.garanti
    if istek.guc:
        k["guc_min"] = istek.guc
    if istek.guc_ust:
        k["guc_max"] = istek.guc_ust
    if istek.dis:
        k["istenmeyen"] = ", ".join(x.ad for x in istek.dis)
    return k


def sure_adi(ay: int) -> str:
    return f"{int(ay) // 12} yıl" if ay % 12 == 0 else f"{int(ay)} ay"


def belirsizler(maddeler, istek, ilan: Dict) -> List[str]:
    """Aramada yazılan ölçütlerden bu ilanda hiç yazmayanlar (K-94). Panelden seçilen ölçütte bilinmeyen ilan kalır ve
    önerilebilir; aramada açıkça istenen ölçütte bilinmeyen uyuyor sayılmaz, listede kalır ama önerilmez."""
    out = []
    if istek.shutter and _shutter(maddeler) is None:
        out.append("deklanşör sayısı")
    if istek.garanti and _garanti_ay(maddeler) is None:
        out.append("garanti süresi")
    if istek.pil and _pil(maddeler) is None:
        out.append("pil sağlığı")
    if (istek.guc or istek.guc_ust) and tur_mod.guc_watt(ilan) is None:
        out.append("güç (watt)")
    return out


# ---------------- uygulama ----------------
def _katla(s: str) -> str:
    return kat_mod._k(s)


def _pil(maddeler) -> Optional[int]:
    for m in maddeler:
        x = re.search(r"Pil sağlığı(?: düşük)? \(?%(\d+)", m["metin"])
        if x:
            return int(x.group(1))
    return None


def _garanti_ay(maddeler) -> Optional[int]:
    """Yazan garanti süresi (ay); "Garantisi yok" 0, süre yazmıyorsa None."""
    for m in maddeler:
        x = re.match(r"Garantisi var \((\d+) (ay|yıl)\)", m["metin"])
        if x:
            return int(x.group(1)) * (12 if x.group(2) == "yıl" else 1)
        if m["metin"].startswith("Garantisi yok"):
            return 0
    return None


def _shutter(maddeler) -> Optional[int]:
    return _sayi_madde(maddeler, r"Shutter sayısı \w+ \(([\d.]+)")


def _sayi_madde(maddeler, desen) -> Optional[int]:
    for m in maddeler:
        x = re.search(desen, m["metin"])
        if x:
            return int(x.group(1).replace(".", ""))
    return None


def uygula(kart: Dict, ilan: Dict, kriterler: Dict) -> Optional[str]:
    """Kartın maddelerini kriterlere göre düzeltir. Elenecekse gerekçeyi döner (kart değişmez sayılmaz)."""
    if not kriterler:
        return None
    metin = _katla(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
    for k, ad, _, _, desen in UC_DURUMLU:
        durum = kriterler.get(k)
        if not durum or durum == "varsayilan":
            continue
        if k == "alt_tur":
            continue  # teklif.degerlendir alt tür adımında uygulanır
        if k == "kayitsiz":
            var = kart.get("grup") == "kayitsiz"
        elif k == "supheli_orta":
            var = kart.get("supheli") in ("orta", "yüksek")
        else:
            var = any(re.search(desen, m["metin"]) for m in kart["maddeler"] if m["puan"] <= 0)
        if not var:
            continue
        if durum == "kabul_etmem":
            return f"Kriteriniz: {ad.lower()} kabul etmem"
        if durum == "onemli_degil" and desen:
            for m in kart["maddeler"]:
                if re.search(desen, m["metin"]) and m["puan"] < 0:
                    m["metin"] += f" (sizin için önemli değil, {m['puan']} yok sayıldı)"
                    m["puan"] = 0
    if kriterler.get("butce") and kart["fiyat"] > kriterler["butce"]:
        return f"Kriteriniz: bütçe {int(kriterler['butce']):,} TL".replace(",", ".")
    if kriterler.get("butce_min") and kart["fiyat"] < kriterler["butce_min"]:
        return f"Kriteriniz: en az {int(kriterler['butce_min']):,} TL".replace(",", ".")
    if kriterler.get("hafiza_min") and kart.get("hafiza_gb") and kart["hafiza_gb"] < kriterler["hafiza_min"]:
        return f"Kriteriniz: en az {int(kriterler['hafiza_min'])} GB depolama"
    p = _pil(kart["maddeler"])
    if kriterler.get("pil_min") and p is not None and p < kriterler["pil_min"]:
        return f"Kriteriniz: pil sağlığı en az %{int(kriterler['pil_min'])}"
    s = _shutter(kart["maddeler"])
    if kriterler.get("shutter_max") and s is not None and s > kriterler["shutter_max"]:
        return f"Kriteriniz: deklanşör en çok {int(kriterler['shutter_max']):,}".replace(",", ".")
    g = _garanti_ay(kart["maddeler"])
    if kriterler.get("garanti_min") and g is not None and g < kriterler["garanti_min"]:
        return f"Kriteriniz: garanti en az {sure_adi(kriterler['garanti_min'])}"
    if kriterler.get("guc_min") or kriterler.get("guc_max"):
        w = tur_mod.guc_watt(ilan)
        if w is not None and kriterler.get("guc_min") and w < 0.95 * kriterler["guc_min"]:
            return f"Kriteriniz: güç en az {int(kriterler['guc_min'])} W (ilanda {w} W)"
        if w is not None and kriterler.get("guc_max") and w > kriterler["guc_max"]:
            return f"Kriteriniz: güç en çok {int(kriterler['guc_max'])} W (ilanda {w} W)"
    d = _sayi_madde(kart["maddeler"], r"Pil şarj döngüsü (\d+)")
    if kriterler.get("dongu_max") and d is not None and d > kriterler["dongu_max"]:
        return f"Kriteriniz: pil döngüsü en çok {int(kriterler['dongu_max'])}"
    km = _sayi_madde(kart["maddeler"], r"^(\d+) km kullanılmış")
    if kriterler.get("km_max") and km is not None and km > kriterler["km_max"]:
        return f"Kriteriniz: en çok {int(kriterler['km_max'])} km"
    if kriterler.get("menzil_min"):
        from .tur import menzil
        mz = menzil(f"{ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
        if mz is not None and mz < kriterler["menzil_min"]:
            return f"Kriteriniz: menzil en az {int(kriterler['menzil_min'])} km (ilanda {mz} km)"
    if kriterler.get("sehir"):
        sehirler = [_katla(x).strip() for x in re.split(r"[,/;]| ve ", kriterler["sehir"]) if x.strip()]
        konum = _katla(ilan.get("konum") or "")
        if konum and sehirler and not any(s in konum for s in sehirler):
            return f"Kriteriniz: şehir ({kriterler['sehir']})"
    if kriterler.get("renk"):
        renkler = [_katla(x).strip() for x in re.split(r"[,/;]| veya ", kriterler["renk"]) if x.strip()]
        if renkler and (ilan.get("aciklama") or "").strip() and not any(r in metin for r in renkler):
            return f"Kriteriniz: renk ({kriterler['renk']})"
    return None


def fiyat_ust_siniri(kriterler: Dict) -> Optional[int]:
    """Bütçe girildiyse sahibinden aramasına en yüksek fiyat olarak eklenir (daha az sayfa, daha az istek)."""
    b = (kriterler or {}).get("butce")
    return int(b) if b else None
