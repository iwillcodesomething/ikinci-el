"""Gerçek sitelerde canlı deneme (GitHub Actions'ta çalışır).

Skill'in kendi kibar çekicisini kullanır: robots.txt, alan adı başına 5 sn, önbellek,
dürüst User-Agent. Engel görülürse yeniden denenmez. Satıcı verisi yazdırılmaz;
yalnızca ilan başlığı/fiyatı ve sayfa yapısı (anahtar adları) raporlanır.

Kullanım: python araclar/canli_deneme.py [--json cikti.json] [--kaynak letgo,dolap]
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ikinciel import eklenti  # noqa: E402
from ikinciel.cek import USER_AGENT, Cekici, EngelHatasi, _urllib_get  # noqa: E402
from ikinciel.kaynaklar import KAYNAKLAR, OTOMATIK  # noqa: E402
from ikinciel.normalize import normalize  # noqa: E402

SORGULAR = {"gardrops": "nike", "dolap": "nike"}
VARSAYILAN_SORGU = "iphone 13"


class Kaydedici:
    def __init__(self):
        self.son = None
        self.robots = {}

    def __call__(self, url):
        durum, son_url, govde = _urllib_get(url)
        self.son = (durum, son_url, len(govde))
        if url.endswith("/robots.txt"):
            satirlar = govde.decode("utf-8", "replace").splitlines()
            self.robots[urlparse(url).netloc] = [
                x.strip() for x in satirlar
                if x.lower().startswith(("user-agent", "disallow", "allow", "crawl-delay"))
            ][:20]
        return durum, son_url, govde


def _listeler(o, yol="$", cikti=None, derinlik=0):
    """5+ sözlükten oluşan listelerin yolunu ve ilk öğenin anahtarlarını bulur (değer yazmaz)."""
    if cikti is None:
        cikti = []
    if derinlik > 12:
        return cikti
    if isinstance(o, list):
        sozlukler = [x for x in o if isinstance(x, dict)]
        if len(sozlukler) >= 5:
            cikti.append(f"{yol}[{len(o)}]: {','.join(list(sozlukler[0].keys())[:25])}")
        for i, x in enumerate(o[:3]):
            _listeler(x, f"{yol}[{i}]", cikti, derinlik + 1)
    elif isinstance(o, dict):
        for k, v in o.items():
            _listeler(v, f"{yol}.{k}", cikti, derinlik + 1)
    return cikti


def _yapi(html):
    y = {}
    y["baslik"] = (re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I) or [None, ""])[1].strip()[:120]
    y["jsonld"] = len(re.findall(r'type=["\']application/ld\+json', html, re.I))
    y["jsonld_turleri"] = sorted(set(re.findall(r'"@type"\s*:\s*"([A-Za-z]+)"', html)))[:15]
    y["next_data"] = "__NEXT_DATA__" in html
    y["diger_durum"] = [k for k in ("__NUXT__", "__INITIAL_STATE__", "__PRELOADED_STATE__", "__APOLLO_STATE__",
                                    "window.__", "application/json") if k in html]
    yollar = Counter()
    for h in re.findall(r'href=["\'](/[^"\'#?]*)', html):
        parcalar = [p for p in h.split("/") if p]
        if parcalar:
            yollar["/" + parcalar[0] + "/"] += 1
    y["baglanti_onekleri"] = yollar.most_common(8)
    listeler = []
    for m in re.finditer(r'<script[^>]*(?:id=["\']__NEXT_DATA__["\']|type=["\']application/json["\'])[^>]*>(.*?)</script>',
                         html, re.S | re.I):
        try:
            listeler += _listeler(json.loads(m.group(1)))
        except ValueError:
            pass
    y["json_listeleri"] = listeler[:8]
    return y


def ana_sayfa_yoklama(cekici, kok, sorgu):
    """Arama yasaksa: ana sayfadaki arama formu ve izinli yol örnekleri (yalnızca yollar)."""
    try:
        html = cekici.getir(kok)
    except Exception as e:
        return {"hata": str(e)[:200]}
    formlar = re.findall(r"<form[^>]*action=[\"']([^\"']*)[\"'][^>]*>(.*?)</form>", html, re.S | re.I)
    form_ozet = [(act, re.findall(r'<input[^>]*name=["\']([^"\']+)', ic)[:5]) for act, ic in formlar[:5]]
    kelime = sorgu.split()[0].lower()
    yollar = sorted({h for h in re.findall(r'href=["\'](/[^"\'#]*)', html) if kelime in h.lower()})[:15]
    izinli = [y for y in yollar if cekici.robots_izin(kok.rstrip("/") + y)]
    return {"formlar": form_ozet, "sorgu_gecen_yollar": yollar, "izinli": izinli, "yapi": _yapi(html)}


def dene(ad, cekici, kaydedici):
    k = KAYNAKLAR[ad]
    sorgu = SORGULAR.get(ad, VARSAYILAN_SORGU)
    url = k.arama_url(sorgu)
    s = {"kaynak": ad, "sorgu": sorgu, "url": url}
    try:
        s["robots_izin"] = cekici.robots_izin(url)
        html = cekici.getir(url)
    except EngelHatasi as e:
        s["durum"] = "engel"
        s["neden"] = str(e)
        s["http"] = kaydedici.son
        if not s.get("robots_izin"):
            p = urlparse(url)
            rp = cekici._robots.get(f"{p.scheme}://{p.netloc}")
            if rp is not None:
                s["robots_kural"] = rp.karar(USER_AGENT, url)[1]
            s["ana_sayfa"] = ana_sayfa_yoklama(cekici, f"{p.scheme}://{p.netloc}/", sorgu)
        return s
    except Exception as e:  # ağ hatası vb.
        s["durum"] = "hata"
        s["neden"] = f"{type(e).__name__}: {e}"[:300]
        return s
    s["http"] = kaydedici.son
    s["yapi"] = _yapi(html)
    ham = eklenti.ayristir(ad, html, url)
    gecerli = []
    for h in ham:
        n = normalize(h, ad)
        if n and n.get("baslik") and n.get("fiyat"):
            gecerli.append(n)
    s["ham"] = len(ham)
    s["gecerli"] = len(gecerli)
    s["ornek"] = [f"{n['baslik'][:60]} | {n['fiyat']:.0f} TL" for n in gecerli[:3]]
    s["durum"] = "tamam" if len(gecerli) >= 3 else ("zayif" if gecerli else "okunamadi")
    return s


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--json")
    p.add_argument("--kaynak")
    p.add_argument("--onbellek", default=".onbellek-canli")
    a = p.parse_args()
    ek = [] if a.kaynak else [("getmobil", "galaxy tab s9")]  # tablet kategorisi denemesi
    adlar = a.kaynak.split(",") if a.kaynak else [k.ad for k in KAYNAKLAR.values()
                                                   if k.erisim == OTOMATIK and k.arama_sablonu]
    kaydedici = Kaydedici()
    cekici = Cekici(onbellek_dizini=a.onbellek, http_get=kaydedici)
    sonuclar = []
    for ad, ek_sorgu in [(x, None) for x in adlar] + ek:
        if ek_sorgu:
            SORGULAR[ad] = ek_sorgu
        s = dene(ad, cekici, kaydedici)
        sonuclar.append(s)
        ozet = f"{s['durum']} | gecerli={s.get('gecerli', 0)}/{s.get('ham', 0)} | http={s.get('http')}"
        govde = json.dumps(s, ensure_ascii=False)
        print(f"== {ad}: {ozet}\n{govde}\n")
        if os.environ.get("GITHUB_ACTIONS"):
            msg = govde.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
            print(f"::notice title=canli {ad}::{msg[:3800]}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(sonuclar, f, ensure_ascii=False, indent=2)
    ozet_yolu = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet_yolu:
        with open(ozet_yolu, "a", encoding="utf-8") as f:
            f.write("| Kaynak | Durum | Geçerli ilan |\n|---|---|---|\n")
            for s in sonuclar:
                f.write(f"| {s['kaynak']} | {s['durum']} | {s.get('gecerli', 0)} |\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
