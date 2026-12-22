"""Teslim kontrol listesi ve "Aldım" kaydı (V14, K-74).

Kontrol listesi alım anında yerinde bakılacakları kategoriye göre verir; işaretler yerel dosyada tutulur.
"Aldım": ödenen fiyat ve tarih kaydedilir, o günkü kıyas medyanına ve en iyi sıfır teklifin bugünkü değerine göre
tasarruf hesaplanır. Alınan ilan bir daha önerilmez.
"""

from typing import Dict, List, Optional

ORTAK_BAS = [
    ("kimlik", "Satıcıyla açık ve kalabalık bir yerde buluşun; ödemeyi ürünü denedikten sonra yapın."),
    ("fatura", "Fatura ve garanti belgesindeki seri numarası ürünün üzerindekiyle aynı mı?"),
]
ORTAK_SON = [
    ("kutu", "Kutu içeriği ilanda yazanla aynı mı (şarj aleti, kablo, aksesuarlar)?"),
    ("dis", "Kasada ezik, çatlak, vida izi (açılmış olabilir) var mı?"),
    ("odeme", "Ödemeyi elden ya da sitenin güvenli ödemesiyle yapın; kapora göndermeyin."),
]
KATEGORI = {
    "fotograf": [
        ("shutter", "Deklanşör sayısını makinenin menüsünden ya da bir fotoğrafın bilgisinden kontrol edin."),
        ("sensor", "Kapalı objektifle ve beyaz duvara f/16'da çekip sensörde leke/ölü piksel arayın."),
        ("odak", "Otomatik odak, görüntü sabitleme ve video kaydı çalışıyor mu?"),
        ("tuslar", "Bütün tuşlar, kadranlar, ekran dokunmatiği ve vizör çalışıyor mu?"),
        ("yuva", "Kart yuvası, pil kapağı ve bağlantı noktaları sağlam mı? Pil şarj tutuyor mu?"),
        ("lens", "Lensin camında çizik, mantar ya da toz var mı? Bağlantı yuvası (mount) aşınmış mı?"),
    ],
    "telefon": [
        ("imei", "*#06# ile IMEI'yi görün; kutu ve faturadakiyle aynı mı, e-Devlet'te kayıtlı mı?"),
        ("pil", "Ayarlar'dan pil sağlığına bakın."),
        ("hesap", "iCloud/Google hesabından çıkılmış ve cihaz sıfırlanmış mı? Sizin önünüzde sıfırlansın."),
        ("ekran", "Ekranda ölü piksel, gölge, dokunmatik ölü bölge var mı? Yüz/parmak izi tanıma çalışıyor mu?"),
        ("kamera", "Bütün kameralar, hoparlör, mikrofon, şebeke ve Wi-Fi çalışıyor mu?"),
        ("parca", "Ayarlar'da 'orijinal olmayan parça' uyarısı var mı?"),
    ],
    "tablet": [
        ("hesap", "Hesaptan çıkılmış ve cihaz sıfırlanmış mı? Sizin önünüzde sıfırlansın."),
        ("pil", "Pil sağlığına ve şarj olup olmadığına bakın."),
        ("ekran", "Ekranda ölü piksel, gölge, dokunmatik ölü bölge var mı?"),
        ("kalem", "Kalem ve klavye (varsa) eşleşiyor ve çalışıyor mu?"),
        ("imei", "Hücreselse IMEI kaydını kontrol edin."),
    ],
    "dizustu": [
        ("pil", "Pil döngü sayısı ve sağlığı (macOS: Sistem Bilgisi, Windows: powercfg /batteryreport)."),
        ("ekran", "Ekranda ölü piksel, leke, menteşe boşluğu var mı?"),
        ("klavye", "Bütün tuşlar, dokunmatik yüzey, kamera, hoparlör ve bağlantı noktaları çalışıyor mu?"),
        ("hesap", "Kilitli bir hesap (Apple Kimliği, BIOS şifresi, şirket yönetimi) kalmış mı?"),
        ("isinma", "Birkaç dakika çalıştırın; fan sesi ve ısınma normal mi?"),
    ],
    "konsol": [
        ("acilis", "Konsol açılıyor, disk/oyun çalıştırıyor mu? Fan sesi normal mi?"),
        ("kumanda", "Kumandalarda kayma (drift) ve tuş arızası var mı?"),
        ("hesap", "Satıcının hesabı konsoldan kaldırılmış mı?"),
        ("ban", "Çevrimiçi bağlanıyor mu (yasaklı konsol olmasın)?"),
    ],
    "arac": [
        ("ekspertiz", "Bağımsız bir ekspertize götürün; boya, değişen ve şasi kontrolü raporla görülsün."),
        ("tramer", "Tramer (hasar) kaydını e-Devlet ya da Sigorta Bilgi Merkezi'nden kendiniz sorgulayın."),
        ("sasi", "Ruhsattaki şasi ve motor numarası araçtakilerle aynı mı?"),
        ("km", "Kilometre servis ve muayene kayıtlarıyla tutarlı mı?"),
        ("borc", "Araçta rehin, haciz, vergi ya da trafik cezası borcu var mı? Satış noterde yapılır."),
        ("surus", "Soğuk motorla çalıştırıp deneme sürüşü yapın; vites, fren, direksiyon ve klima çalışıyor mu?"),
    ],
    "saat": [
        ("eslesme", "Saat sıfırlanmış ve önceki telefondan ayrılmış mı?"),
        ("sensor", "Nabız ve diğer sensörler ölçüm yapıyor mu? Kordon ve kilit sağlam mı?"),
        ("pil", "Pil sağlığı ve şarj çalışıyor mu?"),
    ],
}


def kontrol_listesi(kategori: str, isaretli: Optional[List[str]] = None) -> List[Dict]:
    isaretli = set(isaretli or [])
    maddeler = ORTAK_BAS + KATEGORI.get(kategori, []) + ORTAK_SON
    return [{"kod": k, "madde": m, "isaretli": k in isaretli} for k, m in maddeler]


def tasarruf(odenen: float, medyan: Optional[float], sifir_bugunku: Optional[float]) -> Dict:
    """Pozitif sayı tasarruftur. Medyan: o günkü aynı grup kıyas medyanı; sıfır: en iyi sıfır teklifin bugünkü değeri."""
    d = {"medyana_gore": round(medyan - odenen) if medyan else None,
         "sifira_gore": round(sifir_bugunku - odenen) if sifir_bugunku else None}
    parca = []
    for anahtar, ad in (("medyana_gore", "ikinci el medyanına"), ("sifira_gore", "en iyi sıfır teklife")):
        v = d[anahtar]
        if v is not None:
            tl = f"{abs(v):,}".replace(",", ".")
            parca.append(f"{ad} göre {tl} TL {'tasarruf' if v >= 0 else 'fazla'}")
    d["metin"] = ("Aldınız: " + "; ".join(parca) + ".") if parca else "Aldınız; karşılaştırılacak fiyat yoktu."
    return d
