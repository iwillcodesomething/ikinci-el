# Yol haritası

| Sürüm | Kapsam | Durum |
|---|---|---|
| V0 | Erişim tablosu, mimari, kararlar, yol haritası, SKILL.md taslağı | `main` |
| V1 | Uçtan uca akış: topla (kibar çekici veya kayıtlı sayfa/yapıştırma) → normalize (marka, model, hafıza, durum, fiyat, yıl, km) → SQLite (fiyat geçmişiyle) → Türkçe rapor (medyan, çeyrekler, fırsat listesi) | `main` |
| V2 | Fiyat analizi: aykırı değer (IQR ve MAD), duruma/hafızaya göre düzeltilmiş fırsat skoru, fiyat eğilimi | `main` |
| V3 | Şüphe tespiti: algısal özetle (dHash) kopya/stok fotoğraf, başlık–açıklama–özellik çelişkisi, piyasanın çok altı fiyat, kalıp ifadeler ("kapora", "önce ödeme" vb.), tek ilan incelemesi (`incele`) | `main` |
| V4 | Eklenti arayüzü: yeni kaynak tek dosya ve kısa kayıtla eklenir; kaynak sağlık denetimi (`kaynak-test`) | `main` |
| 1.0.0 | Canlı deneme (GitHub Actions), robots.txt jokerleri, letgo/Getmobil yolları, temiz kurulum doğrulaması (Linux, macOS, Windows), skill zip'i ve GitHub Release | `main`, etiket `v1.0.0` |
| 1.1.0 | Android uygulaması (Kotlin + gömülü Python, Paylaş hedefi, uygulama içi tarayıcı, Getmobil arama), skill kullanılabilirlik düzeltmeleri | `v6-uygulama`, `v6-skill-kullanim` dalları |

Her sürüm: dal + PR + fixture testleri + CI. Birleştirme Ekrem'in onayıyla.

## 1.3.0 – sahibinden'den az istekle tam kapsam (K-38, K-39, K-40)
- [x] A7C testinden çıkan motor hataları: "+", nesil (II), aksesuar/kategori, lensli set, "sıfır gibi", aralıklı model yazımı, shutter/garanti/yaş, meta açıklama.
- [x] İstek bütçesi: önce liste (50'lik, fiyata göre artan), detay yalnızca en iyi 10 aday, 24 saat önbellek, öğrenilen `price_min`.
- [x] Erken durma: artan fiyatta sınır hesabıyla; birinci olabilecek ilan okunmadan kalmaz.
- [x] Geri çekilme: yavaş yanıtta aralık iki katı; doğrulama veya 403/429'da durma, artan bekleme (30 dk → 8 saat); saatlik 60 sayfa sınırı isteğe bağlı (K-57).
- [x] Tarayıcı: sayfa henüz çizilmemişse istek atmadan yeniden okuma; doğrulama geçilince liste kendiliğinden okunur; durum yazısı kendi satırında.
- [ ] Tazelik izleme (kayıtlı arama, "en yeni" ilk sayfa, bildirim).
- [ ] sahibinden kategori + marka/model filtresi (gerçek sayfa örneği gerekiyor).
- [ ] Ek fiyat referansı: izinli kaynaklardan Actions'ta statik fiyat tablosu; sıfır fiyat × değer kaybı.
