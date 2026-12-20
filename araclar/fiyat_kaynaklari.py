"""Sıfır fiyat kaynaklarını yoklar (GitHub Actions'ta çalışır, K-43).

Skill'in kibar çekicisini kullanır: robots.txt, alan adı başına 5 sn, önbellek, dürüst User-Agent; engelde
yeniden deneme yok. Her site için robots kararı, arama sayfasının yapısı (JSON-LD türleri, fiyat sayısı,
taksit ifadeleri) ve ilk ürün sayfasının yapısı yazdırılır. Kişisel veri yazdırılmaz.
"""

import json
import os
import re
import sys
from urllib.parse import urljoin, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ikinciel.cek import USER_AGENT, Cekici, EngelHatasi  # noqa: E402

SORGU = "sony a7c"
SITELER = {
    "akakce": ("https://www.akakce.com/arama/?q={q}", r'href="(/[^"]*-fiyati,\d+\.html)"'),
    "cimri": ("https://www.cimri.com/arama?q={q}", r'href="(/[^"]*?-(?:fiyatlari|en-ucuz)[^"]*)"'),
    "epey": ("https://www.epey.com/ara/{q}/", r'href="(https://www\.epey\.com/[a-z-]+/[^"]+\.html)"'),
}


def yapi(html):
    jsonld = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I)
    turler, teklif = [], 0
    for b in jsonld:
        turler += re.findall(r'"@type"\s*:\s*"([A-Za-z]+)"', b)
        teklif += len(re.findall(r'"price"\s*:', b))
    taksit = sorted(set(m.strip() for m in re.findall(r"[^<>]{0,40}(?:taksit|vade)[^<>]{0,40}", html, re.I)))[:12]
    fiyat = len(re.findall(r"\d{1,3}(?:\.\d{3})+(?:,\d{2})?\s*(?:TL|₺)", html))
    return {"baslik": (re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I) or [None, ""])[1].strip()[:120],
            "boyut": len(html), "jsonld_turleri": sorted(set(turler))[:15], "jsonld_price": teklif,
            "tl_fiyat_sayisi": fiyat, "taksit_ifadeleri": taksit,
            "next_data": "__NEXT_DATA__" in html}


def main():
    c = Cekici()
    sonuc = {}
    for ad, (sablon, urun_deseni) in SITELER.items():
        url = sablon.format(q=SORGU.replace(" ", "+") if "?" in sablon else SORGU.replace(" ", "-"))
        s = {"url": url}
        try:
            s["robots_izin"] = c.robots_izin(url)
            html = c.getir(url)
            s["arama"] = yapi(html)
            urunler = [urljoin(url, u) for u in re.findall(urun_deseni, html)]
            urunler = [u for u in dict.fromkeys(urunler) if "a7c" in u.lower()][:3]
            s["urun_adresleri"] = urunler
            if urunler:
                s["urun_robots_izin"] = c.robots_izin(urunler[0])
                urun_html = c.getir(urunler[0])
                s["urun"] = yapi(urun_html)
                os.makedirs("ornekler", exist_ok=True)
                with open(f"ornekler/{ad}_urun.html", "w", encoding="utf-8") as f:
                    f.write(urun_html)
                with open(f"ornekler/{ad}_arama.html", "w", encoding="utf-8") as f:
                    f.write(html)
                if os.environ.get("ORNEK_YAZDIR"):
                    # İş günlüğünden okunabilsin diye sıkıştırılmış örnek (artefakt indirilemeyen ortamlar için)
                    import base64
                    import gzip
                    for tur, icerik in (("urun", urun_html), ("arama", html)):
                        b = base64.b64encode(gzip.compress(icerik.encode())).decode()
                        for i in range(0, len(b), 3000):
                            print(f"ORNEK|{ad}|{tur}|{i // 3000}|{b[i:i + 3000]}")
        except EngelHatasi as e:
            s["engel"] = str(e)[:200]
        except Exception as e:  # ağ hatası vb.
            s["hata"] = f"{type(e).__name__}: {e}"[:200]
        sonuc[ad] = s
        print(f"::notice title=fiyat-kaynagi {ad}::{json.dumps(s, ensure_ascii=False)[:3500]}")
    with open("fiyat-kaynaklari.json", "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)
    print(json.dumps(sonuc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
