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
