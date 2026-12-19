# Mimari

```
kullanıcı isteği ("S25+ için en uygun fiyat")
        │
     SKILL.md   Claude hangi komutu çalıştıracağını buradan okur
        │
  python -m ikinciel <komut>
        │
  kaynaklar.py   yerleşik site kaydı: alan adı, arama şablonu, erişim yolu
  eklenti.py     dış kaynak eklentileri, ayrıştırma kancası, sağlık denetimi (V4)
  cek.py         kibar çekici: robots.txt, hız sınırı, önbellek, engel tespiti
  ayristir.py    HTML/metin → JSON-LD, gömülü JSON, OpenGraph, düz metin → ham ilan
  normalize.py   marka, model, hafıza, durum, fiyat (TL), yıl, km; kişisel veri maskeleme
  depo.py        SQLite: ilanlar + fiyat_gecmisi + foto_ozetleri
  fiyat.py       dayanıklı istatistik, aykırı değer, fırsat skoru, eğilim (V2)
  supheli.py     şüphe kuralları, metin çelişkisi, kopya fotoğraf (V3)
  foto.py        dHash algısal özet (Pillow isteğe bağlı)
  rapor.py       sorgu raporu ve tek ilan incelemesi, Türkçe Markdown veya JSON
```

## Veri akışı

1. **Toplama.** İki giriş yolu vardır. `ara`: otomatik izinli kaynağın arama sayfası kibar çekiciyle istenir. `ekle`: kullanıcının tarayıcıdan kaydettiği HTML veya yapıştırdığı metin okunur. İkisi de aynı ayrıştırıcıya gider.
2. **Ayrıştırma.** Sıra: JSON-LD → gömülü JSON → OpenGraph → düz metin. Yalnızca ilan alanları okunur; satıcı alanlarına bakılmaz.
3. **Normalleştirme.** "12.500,00 TL" → 12500; "256GB" → 256, "1 TB" → 1024. Durum 5 sınıf: sifir, cok_iyi, iyi, orta, hasarli. Model anahtarı bilinen kalıplardan çıkar (ör. `samsung galaxy s25+`, `apple iphone 15 pro`).
4. **Depolama.** İlan kimliği = kaynak + ilan adresi (yoksa başlık + açıklama) özeti. Aynı ilan farklı fiyatla tekrar görülürse fiyat geçmişine satır eklenir.
5. **Rapor.** Sorgu aynı normalleştiriciden geçer; eşleşen ilanlardan medyan, çeyrekler, en düşük–en yüksek, fırsat ve şüpheli düşük fiyat listeleri üretilir.

## Engel davranışı

`cek.py` şu durumlarda `EngelHatasi` fırlatır: kaynak yalnızca kullanıcı girdisine açık, robots.txt izin vermiyor, giriş sayfasına yönlendirme, 401/403/429/503, CAPTCHA/Cloudflare işareti. Skill bu durumda kullanıcıdan kayıtlı sayfa veya metin ister.

## Genişletme

Yerleşik kaynaklar `ikinciel/kaynaklar.py` içindedir. Yeni site, kodu değiştirmeden tek dosyalık bir eklentiyle eklenir: [EKLENTI](EKLENTI.md).
