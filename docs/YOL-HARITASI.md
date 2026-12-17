# Yol haritası

| Sürüm | Kapsam | Durum |
|---|---|---|
| V0 | Erişim tablosu, mimari, kararlar, yol haritası, SKILL.md taslağı | `v0-temel` dalı |
| V1 | Uçtan uca akış: topla (kibar çekici veya kayıtlı sayfa/yapıştırma) → normalize (marka, model, hafıza, durum, fiyat, yıl, km) → SQLite (fiyat geçmişiyle) → Türkçe rapor (medyan, çeyrekler, fırsat listesi) | `v1-akis` dalı (testli) |
| V2 | Fiyat analizi: aykırı değer (IQR ve MAD), duruma/hafızaya göre düzeltilmiş fırsat skoru, fiyat eğilimi | `v2-fiyat` dalı (testli) |
| V3 | Şüphe tespiti: algısal özetle (dHash) kopya/stok fotoğraf, başlık–açıklama–özellik çelişkisi, piyasanın çok altı fiyat, kalıp ifadeler ("kapora", "önce ödeme" vb.), tek ilan incelemesi (`incele`) | `v3-supheli` dalı (testli) |
| V4 | Eklenti arayüzü: yeni kaynak tek dosya ve kısa kayıtla eklenir; kaynak sağlık denetimi (`kaynak-test`) | `v4-eklenti` dalı (testli) |

Her sürüm: dal + taslak PR + fixture testleri + CI. Birleştirme Ekrem'in onayıyla.
