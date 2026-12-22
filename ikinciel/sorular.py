"""Satıcıya sorulacaklar (V13, K-73).

İlanda yazmayan ama fiyatı ya da alım kararını değiştiren bilgiler için sıralı soru listesi ve kopyalanacak hazır
mesaj. Uygulama mesaj göndermez; kullanıcı metni kopyalayıp sitenin kendi mesajlaşmasında kullanır. İlanda yazan
bilgi sorulmaz. Sorular kategoriye göre değişir (fotoğraf makinesi, telefon/tablet, dizüstü, konsol, genel).
"""

import re
from typing import Dict, List, Optional

from .teklif import _garanti, _katla, shutter_sayilari

EN_COK = 7


def _var(desen: str, metin: str) -> bool:
    return bool(re.search(desen, metin))


def sorular(kart: Dict, ilan: Optional[Dict] = None, kategori: str = "genel") -> List[Dict]:
    """kart: puanlanmış ilan kartı (teklif.degerlendir). ilan: depodaki ham ilan (açıklama için).
    Dönen her madde: {kod, soru, neden}. Öncelik sırasıyla, en çok EN_COK + teklif sorusu."""
    ilan = ilan or {}
    metin = _katla(f"{kart.get('baslik') or ilan.get('baslik') or ''}\n{ilan.get('aciklama') or ''}")
    aciklama_var = bool(ilan.get("aciklama")) or bool(kart.get("aciklama_var"))
    s: List[Dict] = []

    def ekle(kod, soru, neden):
        s.append({"kod": kod, "soru": soru, "neden": neden})

    guven = kart.get("guven") or {}
    if guven.get("seviye") in ("orta", "dikkat") and \
            any(re.search(r"kapora|havale|site disi|guvenli odeme|hediye kart|kripto|kargo", _katla(n))
                for n in guven.get("nedenler") or []):  # "iyi": mağaza/elden teslim seçeneği zaten var
        ekle("odeme", "Ürünü elden ya da sitenin güvenli ödeme sistemiyle alabilir miyim?",
             "İlanda kapora, havale ya da site dışı ödeme geçiyor; bunlar dolandırıcılıkta sık görülür.")
    if not aciklama_var:
        ekle("aciklama", "Ürünün genel durumu nasıl; çizik, ezik ya da arıza var mı?",
             "İlanın açıklaması okunmadı; hasar bilgisi yok.")
    g = _garanti(metin)
    if kategori == "arac":
        g = g or (0, "")  # araçta garanti/fatura soruları yerine Tramer ve ekspertiz
    if g is None:
        ekle("garanti", "Garantisi var mı, varsa ne zamana kadar ve fatura üzerinde mi?",
             "Garanti yazmıyor; garanti süresi değeri belirgin şekilde değiştirir.")
    elif "süresi yazmıyor" in g[1] or g[1] == "Garantisi var":
        ekle("garanti_sure", "Garantisi ne zamana kadar geçerli?", "Garanti var ama süresi yazmıyor.")
    if kategori != "arac" and not _var(r"fatura", metin):
        ekle("fatura", "Faturası var mı?", "Garanti ve kayıt için fatura gerekir; ilanda yazmıyor.")

    if kategori == "fotograf":
        if not shutter_sayilari(metin):
            ekle("shutter", "Deklanşör (çekim) sayısı kaç? Ekran görüntüsünü gönderebilir misiniz?",
                 "Deklanşör ömrü fiyatı en çok etkileyen bilgi; ilanda yazmıyor.")
        if not _var(r"sensor|leke|toz", metin):
            ekle("sensor", "Sensörde leke, çizik ya da ölü piksel var mı?", "Sensör hasarı sonradan pahalıya çıkar.")
        if not _var(r"lens|objektif|body|govde", metin):
            ekle("lens", "Fiyata lens dahil mi, yoksa yalnızca gövde mi?", "İlanda setin içeriği belli değil.")
    elif kategori in ("telefon", "tablet"):
        if not _var(r"pil (sagligi|durumu|kapasite)|batarya (sagligi|durumu|kapasite)|%\s?\d{2}|\d{2}\s?%|"
                    r"pil(i)? (degis|yeni)", metin):
            ekle("pil", "Pil sağlığı yüzde kaç?", "Pil durumu yazmıyor; düşük pil yakın masraf demek.")
        if not _var(r"imei|kayitli|kayitsiz|e-?devlet|btk|yurt ?disi|turkiye (cihazi|garantili)", metin):
            ekle("kayit", "Cihaz Türkiye'de IMEI kayıtlı mı?", "Kayıtsız cihaz bir süre sonra şebekeye kapanır.")
        if not _var(r"degis(en|me|ti)|orijinal|parca|servis", metin):
            ekle("parca", "Ekran, kasa ya da pil değişti mi; serviste açıldı mı?",
                 "Değişen parça bilgisi yok; orijinal olmayan parça değeri düşürür.")
        ekle("hesap", "Hesaptan (iCloud/Google) çıkış yapılıp fabrika ayarlarına döndürüldü mü?",
             "Hesap kilidi kalan cihaz kullanılamaz.")
    elif kategori == "dizustu":
        if not _var(r"pil|batarya|dongu|cycle", metin):
            ekle("pil", "Pil döngü sayısı ve sağlığı nedir?", "Dizüstü pili pahalı bir parça; ilanda yazmıyor.")
        if not _var(r"piksel|ekran (temiz|sorunsuz|kusursuz)", metin):
            ekle("ekran", "Ekranda ölü piksel, leke ya da çizik var mı?", "Ekran durumu yazmıyor.")
    elif kategori == "arac":
        from . import arac as _arac
        if _arac.tramer_bul(metin) is None:
            ekle("tramer", "Tramer (hasar) kaydı var mı, varsa tutarı ne kadar?", "Hasar kaydı fiyatı en çok etkileyen bilgi.")
        h = _arac.hasar_bul(metin)
        if "boyali" not in h or "degisen" not in h:
            ekle("boya", "Boyalı ya da değişen parça var mı? Ekspertiz raporu paylaşabilir misiniz?",
                 "Boya-değişen bilgisi eksik.")
        if _arac.km_bul(ilan, metin) is None:
            ekle("km", "Aracın kilometresi kaç?", "Kilometre yazmıyor.")
        if not _var(r"bakim|servis", metin):
            ekle("bakim", "Bakımları nerede yapıldı, kayıtları var mı?", "Bakım geçmişi yazmıyor.")
        ekle("ekspertiz_izni", "Aracı istediğim bir ekspertize götürebilir miyim?", "Bağımsız kontrol en güvenli yol.")
    elif kategori == "konsol":
        if not _var(r"kol|kumanda|controller|gamepad", metin):
            ekle("kumanda", "Kaç kumanda dahil, kumandalarda kayma (drift) var mı?", "Kutu içeriği belli değil.")
        ekle("hesap", "Oyun hesabınızın konsolla bağlantısı kaldırıldı mı?", "Bağlı hesap sonradan sorun çıkarır.")

    if kategori != "arac" and not _var(r"kutu", metin):
        ekle("kutu", "Kutusu ve orijinal aksesuarları (şarj aleti, kablo) duruyor mu?", "Kutu içeriği yazmıyor.")
    if kategori != "arac" and \
            not _var(r"hasar|cizik|kirik|darbe|dus(me|tu)|sivi|kusursuz|temiz|sorunsuz|tertemiz|sifir gibi", metin):
        ekle("hasar", "Düşme, darbe ya da sıvı teması oldu mu?", "Hasar durumu yazmıyor.")
    if not _var(r"elden|yerinde (gor|dene|test)|gelip (gor|al|dene)", metin):
        ekle("elden", "Elden teslim ve yerinde deneme mümkün mü?", "Ürünü almadan çalışırken görmek en güvenli yol.")
    s = s[:EN_COK]
    t = kart.get("teklif_araligi") or {}
    if t.get("durum") == "oner":
        alt = f"{int(t['alt']):,}".replace(",", ".")
        ekle("teklif", f"{alt} TL'ye satar mısınız?",
             f"Önerilen teklif aralığının alt ucu (%{t.get('indirim')} pazarlık payıyla).")
    return s


def mesaj(liste: List[Dict]) -> str:
    """Kopyalanacak kısa, kibar mesaj (kullanıcının ağzından)."""
    if not liste:
        return ""
    satirlar = ["Merhaba, ilanınızla ilgileniyorum. Birkaç sorum olacak:"]
    sorular_ = [x for x in liste if x["kod"] != "teklif"]
    for n, x in enumerate(sorular_, 1):
        satirlar.append(f"{n}. {x['soru']}")
    teklif = next((x for x in liste if x["kod"] == "teklif"), None)
    if teklif:
        satirlar.append(teklif["soru"])
    satirlar.append("Teşekkürler.")
    return "\n".join(satirlar)
