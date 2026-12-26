# Önerinin doğruluğu

Ölçüm aracı: `python araclar/dogruluk.py [set dosyası]`. Setler `tests/fixtures/` altında; doğru cevaplar elle yazılmıştır.

## 1. Geliştirme seti (dogruluk.json, 18 arama)
Ekrem'in gerçek taramalarından (Sony yedeği, iPhone 17 Pro Max, DJI, elektrikli scooter). Yanlış önerilerin nedenleri bu aramalarda bulunup düzeltildiği için bağımsız değildir.

| Motor | Doğru |
|---|---|
| 10 (2.6.0) | 12/18 |
| 11 (2.6.1) | 13/18 |
| 12 (2.7.0) | 18/18 |

## 2. Bağımsız set (dogruluk_bagimsiz.json, 13 arama) — 2026-12-26
Motor 12 donduruldu; düzeltmelerde hiç kullanılmamış 13 arama seçildi. Doğru cevaplar motor çalıştırılmadan, yalnızca ham ilanlara (başlık, fiyat) bakılarak yazıldı ve ölçümden önce commit'lendi (3b30ab7). Bir aramada birden çok ilan doğru kabul edilebilir (ör. en ucuz üç gövde); A7 II için kural yazıldı (model, set değil, 10–24 bin TL).

**İlk ölçüm (değiştirilmeden): 13/13 doğru.**

| Kategori | Arama | Sonuç |
|---|---|---|
| Fotoğraf makinesi | sony a7c ii, sony a7r ii, sony a7 ii | 3/3 |
| Fotoğraf (yalnızca aksesuar var, öneri olmamalı) | sony a6300, sony a7r v | 2/2 |
| Drone / aksiyon kamerası | dji osmo pocket 4, dji neo 2, dji osmo action 6, dji avata 360, dji osmo pocket 2, dji osmo nano | 6/6 |
| Elektrikli scooter | segway ninebot f2, xiaomi mi scooter 3 | 2/2 |

Hata bulunmadığı için motor değiştirilmedi. Set artık regresyon testi (test_dogruluk) olarak da kullanılıyor; ileride bu sete bakılarak yapılan bir düzeltmeden sonra bağımsız sayılmaz.

Sınırlar:
- Telefon için bağımsız ölçüm yok: elimizdeki tek telefon taraması (iPhone 17 Pro Max) geliştirme setinde kullanıldı.
- Araç, beyaz eşya ve mobilya için gerçek tarama yok; bu kategoriler ölçülmedi.
- DJI ve scooter taramalarında ilan açıklamaları yok (CSV'den); öneri yalnızca başlık ve fiyatla seçildi.

## 3. Örnek veriyle sınama (gerçek tarama değil)
`tab_s10plus.txt` (9 elle yazılmış ilan), "galaxy tab s10+ 256gb". Önceden yazılan cevap: öneri 31.000, 32.500 ya da 34.000 olmalı; kaporalı 18.000, hasarlı, ekranı değişmiş, Ultra, 512 GB ve kılıf ilanı olmamalı. Sonuç: 32.500 (faturalı, kutulu, garantili, pil %97). Doğru.
