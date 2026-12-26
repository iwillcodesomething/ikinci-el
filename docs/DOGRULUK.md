# Önerinin doğruluğu

Ölçüm aracı: `python araclar/dogruluk.py [set dosyası]`. Setler `tests/fixtures/` altında; doğru cevaplar elle yazılmıştır.

## 1. Geliştirme seti (dogruluk.json, 18 arama)
Ekrem'in gerçek taramalarından (Sony yedeği, iPhone 17 Pro Max, DJI, elektrikli scooter). Yanlış önerilerin nedenleri bu aramalarda bulunup düzeltildiği için bağımsız değildir.

| Motor | Doğru |
|---|---|
| 10 (2.6.0) | 12/18 |
| 11 (2.6.1) | 13/18 |
| 12 (2.7.0 ilk hali) | 18/18 |
| 13 (K-87; denetimin 8 araması eklendi) | 26/26 |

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

## 3. Denetim bulguları (K-87) — 2026-12-26
Düzenli denetim aynı taramalarda 37 arama daha denedi; 7'sinde öneri yanlıştı (2.6.1'de de aynı). Hepsi ham ilanlarda doğrulandı ve genel kurallarla düzeltildi: "iphone 17 pro" ve "iphone 17" → 17 Pro Max; "dji osmo 360" → Avata 360 drone; "xiaomi scooter 4" → Mi Pro 2; "onvo rx4" → akü; "xiaomi m365" → bakımlık/eksik parçalı ilan; "tamron 28-75" → gövdeli set; sınırda: "osmo pocket 4p" → 39.000 (Standard Combo 30.000). Bu aramalar geliştirme setine eklendi. Bağımsız set 13/13 kaldı; ama düzeltmeler o setin taramalarından çıktığı için artık bağımsız sayılmaz.

## 4. Zor set (dogruluk_zor.json, 19 arama) — 2026-12-26
Motor 13 donduruldu; hiçbir sette ve düzeltmede kullanılmamış 19 arama özellikle zor seçildi: yakın modeller (14/16 Pro Max, Avata 2/360, C2/C2 Lite, F2/F2 Pro, A7R III, A7S III), yalnızca parça ya da aksesuar bulunan aramalar (A6000, A6500, G30, Mic Mini, Air 3), arızalı/sahte eşleşme tuzakları ("13 ay garantili", "14 15 günlük") ve gövdeli setler (16-50, 85mm). Doğru cevaplar motor çalıştırılmadan yazıldı ve ölçümden önce commit'lendi (cd84c2c). Denetimin 37 aramasının tam listesi elimde olmadığı için bazılarıyla çakışmış olabilir.

**İlk ölçüm (değiştirilmeden): 14/19 doğru.**

| Kategori | Doğru | Yanlışlar |
|---|---|---|
| Telefon | 1/3 | "iphone 14 pro max" → 17 Pro Max ("… 14 15 GÜNLÜK"); "iphone 13" → "13 ay garantili" 17 Pro Max |
| Drone / aksiyon kamerası | 2/5 | "dji mavic 3" → gimbal ve kamera parçası; "dji mic mini" → Action 4 + Mic Mini seti; "dji air 3" → uyumlu modelleri sayan kumanda |
| Scooter | 5/5 | — |
| Fotoğraf makinesi / objektif | 6/6 | — |

Beşi de genel kurallarla düzeltildi (K-87): numara ile sürüm başlıkta bitişik geçmeli ("14 pro max"); "13 ay", "15 günlük" süredir, model numarası değildir; "gimbal & kamera" drone parçasıdır; aranan ürün başlıkta ilk kez "+/ile" sonrasında geçiyor ve önünde başka model varsa ek olarak veriliyordur; başlığı "DJI RC…/kumanda" ile başlayan ilanın kendisi kumandadır; görünmez karakterler (yumuşak tire) kelimeyi bölmez. Düzeltmeden sonra 19/19; bu set de artık bağımsız değildir.

Sınırlar: araç, beyaz eşya ve mobilya için gerçek tarama yok. DJI, scooter ve telefon taramalarında açıklama yok; öneri başlık ve fiyatla seçiliyor ve "ilan açılınca doğrulanır" uyarısıyla gösteriliyor.

## 5. Telefon ve DJI taze tur (dogruluk_taze.json, 20 arama) — 2026-12-26
Zor setteki yanlışlar telefon ve DJI'de toplandığı için bu iki alanda bir tur daha yapıldı. Motor 13 donduruldu; hiçbir sette ve düzeltmede kullanılmamış 20 arama (telefon 10, DJI 10) seçildi: 18 Pro / 18 Pro Max, 17 Air, 15/12 Pro Max, iPhone 8, 16 Pro / 16 Plus, 256 GB ve 2 TB; Lito 1 / Lito X1, Flip, Mavic 4 Pro / Mavic 2 Pro, Pocket 3 Creator Combo, Action 3, Mini 3 Pro, Mic 3, Air 2S. Doğru cevaplar motor çalıştırılmadan yazıldı ve ölçümden önce commit'lendi (5c66295).

**İlk ölçüm (değiştirilmeden): 15/20 doğru** (telefon 8/10, DJI 7/10).

Yanlışlar:
- "iphone 17 air" → "İphone 17 pmax" (model çözümleyici "air"ı tanımıyor; "pmax" Pro Max sayılmıyordu).
- "iphone 8" → "… yanında iPhone 8 hediyeli" 17 Pro Max ilanı.
- "dji osmo action 3" → "ACTİON 4 3 ADET BATARYA" ("3 adet" model numarası sayıldı).
- "dji mini 3 pro" ve "dji air 2s" → öneri yok: tek ilan setti (Combo / Full Paket) ve 3'ten az set olduğu için önerilmiyordu; "AIR2S" bitişik yazımı da tanınmıyordu.

Düzeltmeler (genel): "pmax" Pro Max'tır; sorgudaki sürüm adı (air, plus, mini…) model aynı görünse de başlıkta aranır; aranan ürün "hediyeli/bonus" ya da hemen ardından "dahil" ile veriliyorsa ana ürün değildir; "adet/tane" ile biten sayı model numarası değildir; sorgudaki "harf + rakam" çifti başlıkta bitişik yazılabilir ("air 2s" ↔ "AIR2S", "mini 3" ↔ "MİNİ3"); aranan ürünün hiç tek/gövde ilanı yoksa set fiyat kıyası olmadan önerilebilir (tek ilan varsa öneri ondan seçilir). Düzeltme sırasında iki eski hata da çıktı: bağımsız setteki "dji osmo pocket 2" doğru sonucu kısmen yanlış nedene dayanıyordu ("Pocket 4 … 2 YIL GARANTİ" ilanı Pocket 2 sayılıp set kıyasına giriyordu; artık elenir, öneri set kuralıyla yine doğru); geliştirme setindeki "dji mini 3" etiketi ("Mini 3 ilanı yok") yanlıştı, "DJİ MİNİ3 DRONE" bir Mini 3'tür ve etiket düzeltildi. Sonra 20/20; set artık bağımsız değildir.

Kalan sınır: telefon ve DJI taramalarında anlamlı yeni arama neredeyse kalmadı. Telefon dosyasındaki ilanların çok büyük kısmı 17 Pro Max; DJI'de kalan modeller 1–2 ilanlık. Yeni ölçüm için yeni gerçek tarama gerekir.

## 6. Örnek veriyle sınama (gerçek tarama değil)
`tab_s10plus.txt` (9 elle yazılmış ilan), "galaxy tab s10+ 256gb". Önceden yazılan cevap: öneri 31.000, 32.500 ya da 34.000 olmalı; kaporalı 18.000, hasarlı, ekranı değişmiş, Ultra, 512 GB ve kılıf ilanı olmamalı. Sonuç: 32.500 (faturalı, kutulu, garantili, pil %97). Doğru.
