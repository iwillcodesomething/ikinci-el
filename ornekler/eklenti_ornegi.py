"""Örnek eklenti: kurgusal "ornekpazar.test" sitesi.

Kopyalayın, adını ve alan adını değiştirin, ardından:
    python -m ikinciel --eklenti-dizini ornekler kaynaklar
    python -m ikinciel --eklenti-dizini ornekler kaynak-test kayitli-sayfa.html --kaynak ornekpazar
"""

import re

from ikinciel.kaynaklar import OTOMATIK, Kaynak

KAYNAK = Kaynak(
    ad="ornekpazar",
    alan_adlari=("ornekpazar.test",),
    erisim=OTOMATIK,
    arama_sablonu="https://ornekpazar.test/ara?q={q}",
    not_="Örnek eklenti; gerçek bir site değil.",
)

KART = re.compile(
    r'<article class="ilan"[^>]*>.*?<a href="(?P<url>[^"]+)">(?P<baslik>[^<]+)</a>'
    r'.*?<span class="fiyat">(?P<fiyat>[^<]+)</span>'
    r'(?:.*?<span class="sehir">(?P<sehir>[^<]+)</span>)?.*?</article>',
    re.S,
)


def ayristir(html, url):
    """Site JSON-LD vermiyorsa ilan kartlarını doğrudan okur. Satıcı alanlarına bakmaz."""
    return [
        {
            "baslik": m["baslik"].strip(),
            "fiyat_ham": m["fiyat"],
            "para_birimi": "TRY",
            "aciklama": "",
            "url": m["url"] if m["url"].startswith("http") else "https://ornekpazar.test" + m["url"],
            "gorseller": [],
            "durum_ham": "",
            "konum": (m["sehir"] or "").strip() or None,
        }
        for m in KART.finditer(html)
    ]
