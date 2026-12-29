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
| 14 (K-88) | 26/26 |
| 15 (K-89) | 26/26 |
| 16 (K-90) | 26/26 |
| 17 (K-91) | 26/26 |
| 18 (K-92) | 26/26 |
| 19 (K-93) | 26/26 |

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

## 6. İkinci denetim ve iki yeni tur (K-88, motor 14) — 2026-12-27
2.7.0 yayımlandıktan sonra denetim aynı taramalarda 70 arama daha denedi. Cevapları önceden yazılmadığı için bu bir oran değildir; bildirilen 9 açık yanlışın hepsi yeniden üretildi ve genel kurallarla düzeltildi:

| Arama | 2.7.0 önerisi | Motor 14 |
|---|---|---|
| iphone 15 | 17 Pro Max ("DEVİR 15") | öneri yok (taramada iPhone 15 yok) |
| iphone 14 | 17 Pro Max ("DEVİR 14 15 GÜNLÜK") | öneri yok (taramada iPhone 14 yok) |
| iphone 17e | "devir 17 e simli" | öneri yok (17e ilanı yok) |
| xiaomi scooter 5 | Hover-1 6.5" | öneri yok (bu model yok) |
| dji fpv | Goggles N3 gözlük | öneri yok (yalnızca gözlük ve kumanda var) |
| iphone 17 pro max turuncu | rengi başlıkta yazmayan 51.000 TL'lik ilan | aynı ilan; açıklamasındaki Renk alanı "Turuncu" |
| iphone 17 pro max mavi | aynı turuncu ilan | "17 PRO MAX ABİS" 58.999 TL |
| iphone 17 pro max gümüş | aynı turuncu ilan | "… PİL 100 GÜMÜŞ RENK" 57.500 TL |
| iphone 17 pro max kılıf | 46.750 TL'lik telefon | 250 TL'lik kılıf |

"dji avata" için karar: numarasız ad ilk nesil Avata'dır; taramada yok. Avata 2 ile Avata 360 farklı ürünler olduğundan aralarından tek öneri yapılmaz, marka aramasındaki gibi "Modele göre" listesi verilir. İlk nesil ilanı varsa öneri ondan seçilir.

**Dördüncü tur (dogruluk_dorduncu.json, 49 arama).** Düzeltmeler bitip motor dondurulduktan (b8abf8b) sonra cevaplar ham ilanlara bakılarak yazıldı ve motor çalıştırılmadan commit'lendi (2d4a81b). Renk, aksesuar/parça, numarasız seri ve yakın model ağırlıklıdır. **İlk ölçüm: 43/49** (öneri beklenen 31/35, öneri olmaması gereken 12/14). Aynı sette 2.7.0: 32/49.

Yanlışlar: "dji neo batarya" → "BATARYA 3 DOLUM" yazan drone; "segway ninebot e2" → öneri yok ("Nineboot" yazım hatası); "sony a7" ve "sony a7s" → açıklamasında "Model Alpha a7 II / a7S II" yazan başlıksız ilan; "sony a7 iii kafes" → doğru ürün ama 2.500 TL'lik yerine 3.500 TL'lik; "sony 11mm" → öneri yok (uyumlu gövdeleri sayan objektif ilanı set sanıldı). Düzeltmeden sonra 49/49; set artık bağımsız değildir.

**Beşinci tur (dogruluk_besinci.json, 36 arama).** Motor yeniden donduruldu (30c1fbc), cevaplar önce commit'lendi (55a4d5e). **İlk ölçüm: 30/36** (öneri beklenen 20/25, öneri olmaması gereken 10/11). Aynı sette 2.7.0: 27/36.

Yanlışlar: "dji osmo action 4 batarya" → "3 ADET BATARYA VAR" yazan kamera; "segway c2 lite" → markası yazmayan 8.000 TL'lik ilan (6.000 TL'lik dururken); "onvo şarj aleti" ve "sony a7 ii grip" → öneri yok; "sony a7s iii kafes" → A7S III yazmayan kafes; "crony m365" → öneri yok. "segway c2 lite" ve "onvo şarj aleti" 2.7.0'da doğruydu, bu dalda bozulmuştu. İlk beşi düzeltildi. "crony m365" etiketi hatalıydı: tek ilan "M365 Max"; "E2 Plus" ile aynı kurala göre ayrı sürümdür, etiket ölçümden sonra "öneri olmaması da doğru" diye değiştirildi. Sonra 36/36; set artık bağımsız değildir ve beşinci turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.

Sınırlar:
- Aramalar aynı dört gerçek taramadan seçildi. Denetimin 70 aramasının tam listesi elimde olmadığı için bazıları çakışmış olabilir.
- İki turdaki 85 aramanın 25'inde doğru cevap "öneri yok"tur; bu cevap daha kolaydır, oranlar bu yüzden ayrı verildi.
- Aramalar zor seçildi; oranlar olağan bir kullanıcının aramalarını temsil etmez.
- DJI, scooter ve telefon ilanlarının çoğunda açıklama yok; renk çoğu ilanda yalnızca başlıktan okunabiliyor.
- Araç, beyaz eşya ve mobilya hâlâ hiç ölçülmedi. Bu taramalarda yalın model araması neredeyse kalmadı; yeni ölçüm için yeni gerçek tarama gerekir.

## 7. Örnek veriyle sınama (gerçek tarama değil)
`tab_s10plus.txt` (9 elle yazılmış ilan), "galaxy tab s10+ 256gb". Önceden yazılan cevap: öneri 31.000, 32.500 ya da 34.000 olmalı; kaporalı 18.000, hasarlı, ekranı değişmiş, Ultra, 512 GB ve kılıf ilanı olmamalı. Sonuç: 32.500 (faturalı, kutulu, garantili, pil %97). Doğru.

## 8. Eş yazılışlar (K-89, motor 15) — 2026-12-27
2.7.1 için yapılan denetimde (44 arama, cevapları önceden yazılmış: 26/44; aynı aramalarda 2.7.0 27/44) yanlışların ortak nedeni bulundu: başlıktaki yazılışlar düzeltiliyor, aramadaki düzeltilmiyordu. Aynı ürünü başka türlü yazmak başka bir ilanı, bazen başka bir ürünü öneriyordu ("sony a7 3" → A7 II, "iphone 17 pro max 512" → 256 GB). Bildirilen örneklerin hepsi yeniden üretildi ve giderildi.

**Altıncı tur (dogruluk_yazilis.json, 81 arama).** Motor donduruldu (4d8a7bb), aynı ürünlerin denetimde, testlerde ve düzeltmede kullanılmamış yazılışları seçildi, cevaplar motor çalıştırılmadan yazılıp commit'lendi (b78413d). **İlk ölçüm: 67/81** (öneri beklenen 64/78, öneri olmaması gereken 3/3). Aynı sette 2.7.1: 25/81, 2.7.0: 27/81.

Yanlışlar: "sonny a7 iii", "sony a7 3. nesil", "dji poket 3", "dji goggles 3 gözlük", "segway f-2", "nave v50" → öneri yok; "sony a7.3", "sony a7iii aynasız", "6400 sony", "apple 17 pro max", "dji aksiyon 4", "dji osma action 4" → doğru ürün ama en iyi ilan değil; "iphone 17 pro maxx" → 17 Pro; "iphone 14 pm" → ilk etikette gözden kaçan, kasası değişmiş bir 14 Pro Max (etiket ölçümden sonra düzeltildi). Düzeltmeden sonra 81/81; set artık bağımsız değildir.

**Yedinci tur (dogruluk_yedinci.json, 56 arama).** Motor yeniden donduruldu (f2b6b21), cevaplar önce commit'lendi (e546fc4). **İlk ölçüm: 49/56** (öneri beklenen 48/55, öneri olmaması gereken 1/1). Aynı sette 2.7.1: 23/56, 2.7.0: 26/56.

Yanlışlar: "makine sony a7 iii", "soni a7c", "iphone 17 max pro", "fantom 3" → öneri yok; "sony a7 iii full frame" → daha pahalı ilan; "iphone 17 pro max yarım tera" ve "… 1000 gb" → 256 GB. Düzeltmeden sonra 56/56.

Sınırlar:
- Yedinci turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.
- Bu iki tur yazılış farkını ölçer: ürünlerin çoğu önceki setlerde de vardı, doğru ilanları biliniyordu. Yeni ürünlerdeki doğruluğu göstermez.
- Yazılışlar bilerek bozuk ve alışılmadık seçildi; olağan aramaların oranı değildir.
- Seçilen hafıza ya da renkte ilan yoksa ve ilanda bu bilgi yazmıyorsa öneri yine de hafızası bilinmeyen bir ilan olabilir.
- Araç, beyaz eşya ve mobilyada gerçek tarama yok; ölçülmedi.

## 9. Gövde + objektif, durum sözcüğü, kısaltmalı numara (K-90, motor 16) — 2026-12-27
Birleşmiş motor 15'in denetiminde (69 arama, cevapları önceden yazılmış: 59/69; aynı aramalarda 2.7.0 55/69) kalan yanlışların çoğu "ilan varken öneri yok"tu: "sony a7 ii samyang 35mm", "sony a6400 18-105", "onvo 006", "… düşük shutter / çiziksiz / kutulu / garantili". "iphone 17 pro max 128gb" ise hafızası bilinmeyen bir ilanı öneriyordu. Bildirilen örneklerin hepsi ana dalda yeniden üretildi ve giderildi.

"sony a7 iii sigma 24-70" için not: 85.950 TL'lik ilan artık listede, öneri 77.000 TL'lik ilan. 39.499 TL'lik ilan listede görünür ama önerilmez: fiyatı grubun ortancasının yarısından düşük ve açıklaması okunmamış.

**Sekizinci tur (dogruluk_sekizinci.json, 63 arama).** Motor donduruldu (144a012); denetimde, testlerde ve düzeltmede kullanılmamış aramalar seçildi, cevaplar motor çalıştırılmadan ham başlık ve fiyatlardan yazılıp commit'lendi (a8c8b7e). **İlk ölçüm: 54/63** (öneri beklenen 48/57, öneri olmaması gereken 6/6). Aynı sette birleşmiş motor 15: 40/63, 2.7.0: 37/63.

Yanlışlar:
- "sony a7 iii 24-70 gm" ve "sony a7 iii 35mm f1.4 gm" → GM olmayan objektif; "sony a7 iii 50mm f1.4" → diyaframı yazmayan "50mm FE II".
- "sony a7 ii 24-70 f4" → satıcının açıklamada A7 S2 dediği, Model alanı A7 II olan ilan.
- "sony a7s ii 35mm" → öneri yok ("35 M 1.8 FE" içindeki "FE" gövde sürümü sanıldı); "volta vsm garantili" → öneri yok (model kodu rakamsız).
- "sony a7 ii düşük shutter", "sony a7s ii takaslı", "dji osmo action 5 pro faturalı" → motor değil etiket hatalıydı ya da tartışmalıydı: ilk ikisinin modeli ve özelliği yalnızca açıklamada yazıyordu, sonuncuda faturalı tek ilan 24.500 TL'lik geniş paketti. Üç etiket ölçümden sonra değiştirildi, nedenleri sette yazılı.

Düzeltmeden sonra 63/63; set artık bağımsız değildir.

Sınırlar:
- Sekizinci turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.
- Set bu tür aramalara özel seçildi; olağan aramaların oranı değildir. Setli ilanların çoğunda doğru cevap tek ilandır.
- Durum sözcüğü ilanın kendi sözüdür ("kutulu", "7.400 shutter"); doğru olup olmadığı denetlenmez. DJI ve scooter ilanlarında açıklama olmadığından yalnızca başlıkta yazan görülür.
- Araç, beyaz eşya ve mobilyada gerçek tarama yok; ölçülmedi.

## 10. İlanın özellik tablosu ve tanınmayan sözler (K-91, motor 17) — 2026-12-27
Birleşmiş motor 16'nın denetiminde (61 arama: 52, aynı aramalarda 2.7.0: 43) "iphone 17 pro max garantili" araması tablosunda "Garantisi Yok" yazan ilanı "garantili" diye önerdi; "yurt dışı" ile "yurt içi" aynı ilanı verdi; "çift sim" tek fiziki SIM'li ilanı önerdi. Hepsi yeniden üretildi. İkincinin nedeni denetimin gördüğünden genişti: telefon modeli tanınınca aramada kalan her söz ("değişensiz", "pil 100", hatta "zzz") hiçbir uyarı olmadan yok sayılıyordu.

**Dokuzuncu tur (dogruluk_dokuzuncu.json, 35 arama).** Motor donduruldu (a868ab7), cevaplar motor çalıştırılmadan ham başlık, tablo ve fiyatlardan yazılıp commit'lendi (91394db). **İlk ölçüm: 27/35** (öneri beklenen 26/34, öneri olmaması gereken 1/1). Aynı sette birleşmiş motor 16: 14/35, 2.7.0: 14/35.

Motorun yanlışları (5):
- "512gb takaslı" ve "512gb 1 yıl garantili" → başlığı "… GARANTİLİ PİL 89" biten ilan pil satışı sanılıp eleniyordu. Aynı hata iPhone taramasında 40 telefonu olağan aramalarda da eliyordu; bu denetimlerde görülmemişti.
- "kapalı kutu yurt dışı" → açıklamasında "Android işlemcili" yazan 45.000 TL'lik taklit telefon. Taklit olduğunu yazan ilan artık elenir.
- "sony a7c faturalı" → "faturalı satışlar için arayın" diyen dükkân ilanı.
- "dji osmo pocket 3 garantili" → garantiyi yazan ilanlar paket olduğu için özelliği yazmayan gövde.

Kalan 3 arama ("1tb yurt dışı", "çift e-sim yurt dışı", "faturalı garantili") motorun değil etiketin eksiğiydi: özelliği yalnızca tabloda ya da açıklamada yazan uygun ilan gözden kaçmıştı. Toplam 6 etiket ölçümden sonra değişti (biri, taklit telefonu kabul ettiği için daraltıldı); nedenleri sette yazılı. Düzeltmeden sonra 35/35; set artık bağımsız değildir.

Sınırlar:
- Dokuzuncu turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.
- Tablo yalnızca açıklaması okunmuş ilanda vardır: iPhone taramasında 31, Sony yedeğinde 152 ilan. Diğerlerinde başlığa bakılır.
- "Garantili seri" yazan ve tablosu okunmamış ilan garantili sayılır; garantinin sürdüğü ilan açılınca doğrulanır.
- Tanınmayan söz ilanda yan yana aranır; başka sözcükle anlatılmışsa ("parça değişimi yok") bulunamadı denir.

## 11. Yanlışlıkla elenen gerçek ilanlar (K-92, motor 18) — 2026-12-28
2.7.1 denetimi önerinin değil listenin eksiğini buldu: yedi olağan aramada 17 gerçek ürün ilanı parça adı, bozuk yazılmış söz, "+" ya da komşu kategori yüzünden eleniyordu. Hepsi yeniden üretildi; 16'sı listeye döndü. "Sorunsuz Pro 2 Scooter" markası yazmadığı için bilerek dışarıda kaldı. Denenen 81 aramanın hiçbirinde öneri değişmedi, listeden ilan çıkmadı; 14 aramada listeye ilan eklendi.

**İlan düzeyinde ölçüm (liste_dogruluk.json, 11 arama, 249 etiket).** Araç: `python araclar/liste_dogruluk.py`. Motor donduruldu (2819f21); düzeltmede kullanılmamış modellerin (A7C II, A7S II/III, A7R II/III, Neo, Neo 2, Avata 2, Action 4, Action 6, Pocket 4) başlığında serisi geçen ilanları başlık ve fiyata bakılarak "ürün" (111) ya da "ürün değil" (138) diye etiketlendi ve motor çalıştırılmadan commit'lendi (fd5571c). **İlk ölçüm: 247/249. 2.7.1 aynı sette: 247/249.**

Yani bu modellerde düzeltme ne kazandırdı ne kaybettirdi: 2.7.1'in elediği gerçek ilan yalnızca bir taneydi ve parça olan 138 ilandan fazladan giren olmadı. Düzeltmenin kazancı yalnızca bildirilen ilanlarla ve testlerle gösterildi, bağımsız olarak ölçülmedi.

Kalan iki yanlış iki sürümde de aynı, bu işte düzeltilmedi:
- "sony a7r ii" → "Sony A7 AR II Body Tertemiz" (yazım hatası) listede yok.
- "dji osmo pocket 4" → "DJI OSMO POCKET 4 P VLOG COMBO" listede; "4 P" ayrı yazılınca 4P olduğu anlaşılmıyor.

Sınırlar:
- Fiyat kanıtı en az 5 güvenilir ilan ister; az ilanlı aramada başlığında parça adı geçen ürün elenmeye devam eder.
- Ortancanın %70'inden ucuz gerçek ürün, başlığında "+" ya da "ile" olmadan parça adı geçiyorsa yine elenir.
- Yalnızca marka ya da tür aramasında ("dji", "elektrikli scooter") fiyat kanıtı kullanılmaz.

## 12. Aramaya yazılan bütçe, şehir ve sohbet sözleri (K-93, motor 19) — 2026-12-28
2.7.2 denetimi "40 bin altı", "ankara", "almak istiyorum" gibi sözlerin ya sessizce yok sayıldığını ya da öneriyi tamamen engellediğini buldu. Bildirilen aramaların hepsi yeniden üretildi ve giderildi.

| Set | 2.7.2 | İlk ölçüm | Bu sürümde |
|---|---|---|---|
| Onuncu tur (dogruluk_onuncu.json, 51 arama) | 15/51 | 50/51 | 50/51 |
| On birinci tur (dogruluk_on_birinci.json, 28 arama) | 7/28 | 26/28 | 28/28 |

**Onuncu tur bağımsız değildir.** Cevaplar motor değişmeden önce yazılıp commit'lendi (ac227cb), ama ayrıştırıcı yazılırken bu setin aramalarının nasıl bölündüğüne de bakıldı ve oradaki hatalar düzeltildi. Kalan yanlış "sony a7 iii 10 bin shutter altı": çekim sayısı bütçe sanılmıyor, ama sınır olarak da uygulanmıyor ve öneri çıkmıyor (2.7.2'de de öyle).

**On birinci tur bağımsızdır.** Motor donduruldu (bf0de1d), başka yazılışlarla 28 arama ve cevapları motor çalıştırılmadan yazılıp commit'lendi (b2eea57). Motorun iki yanlışı vardı:
- "512gb 50 bin altı" → 512 GB'ların hepsi bütçenin üstündeyken hafızası yazmayan 48.000 TL'lik telefon önerildi. Artık öneri yapılmaz.
- "lazım acil" → "acil" sözü ayrılmamıştı.

Önceki on arama seti tam doğru, ilan düzeyindeki ölçüm 247/249 kaldı; eski 81 aramanın hiçbirinde öneri ya da liste değişmedi.

Sınırlar:
- On birinci turdaki iki düzeltme bağımsız olarak ölçülmedi.
- Konum yalnızca iPhone taramasında var ve ilanların neredeyse hepsi Ankara'dan; başka şehirde gerçek ürün ilanı bulunan bir tarama yok. O durum yalnızca örnek veriyle sınandı.
- İlçe adı ("çankaya") şehir gibi süzülmez.
- Para ve sınır sözü olmadan yazılan tutar ("sony a7c 40.000", "s24 ultra 45k") ölçümden sonra eklendi; yalnızca örnek ve karşı örnek testleriyle denetlendi. Model numarası olmayan aramada yalın sayı ("elektrikli scooter 10000") bütçe sayılmaz.
- Siteye giden adres testle denetlendi, telefonda denenmedi.

## 13. Aramaya yazılan deklanşör, garanti süresi ve pil; objektif sözü; drone (K-94, motor 20) — 2026-12-28
| Set | 2.7.2 | Motor 19 (yayımlanmamış 2.7.3) | Motor 20 ilk ölçüm | Bu sürümde |
|---|---|---|---|---|
| On ikinci tur (dogruluk_on_ikinci.json, 33 arama) | 2/33 | 4/33 | ölçülmedi | 33/33 |
| On üçüncü tur (dogruluk_on_ucuncu.json, 28 arama) | 3/28 | 7/28 | 25/28 | 28/28 |

**On ikinci tur bağımsız değildir:** bildirilen aramaları içerir, cevaplar motor değişmeden yazıldı ama motor bu sete bakılarak düzeltildi. Üç cevabım eksikti ve sonradan genişletildi: başlığında A7C yazmayan 3.000 çekimlik ilan, %96 pilli 51.000 TL'lik iPhone ve "a7 ii lensli" için uygun diğer ilanlar.

**On üçüncü tur bağımsızdır.** Motor donduruldu (c5cd6a4), 28 arama ve cevapları motor çalıştırılmadan yazılıp commit'lendi. Üç yanlış vardı:
- "25k shutterdan az" → ek tanınmadı, öneri çıkmadı. Düzeltildi.
- "kumandalı drone" → durum sözcüğü tür aramasında ayrılmıyordu. Düzeltildi.
- "pil 97 ve üstü" → %97 pilli 512 GB iPhone (64.000 TL) önerildi. Ölçüte uyuyor; cevap listesi 60.000 TL'de kesilmişti, listeye eklendi.

On birinci tura kadarki eski setler tam doğru, ilan düzeyindeki ölçüm 247/249 kaldı. Onuncu turda iki satır değişti: eskiden çıkmayan "10 bin shutter altı" önerisi artık çıkıyor; "%95 pil"in cevabı "en az" anlamına göre güncellendi. Eski 81 aramanın önerisi değişmedi; "a7 iii" ve "a7 ii" listelerinden nesli objektif adından okunan ya da başka model olan 6 ilan çıktı.

Sınırlar:
- On üçüncü turdaki düzeltmeler bağımsız olarak ölçülmedi.
- Pil yüzdesi yazan Türkiye kayıtlı iPhone ilanlarının çoğunda açıklama okunmamış; öneri bu durumda "açıklaması okunmadı" uyarısıyla gelir.
- Mağazanın "ürünlerimiz 6 ay–1 yıl garantilidir" gibi genel sözü süre olarak okunur.
- "garantili elektrikli scooter" gibi durum sözcüklü tür aramaları hâlâ öneri vermeyebilir (motor 21'de giderildi, §14).
- "drone" araması farklı modelleri tek öneride birleştirir; modeli yazmak daha doğru sonuç verir.

## 14. Kıyasın çok üstündeki tek ilan, tanınmayan sözler, motor gücü (K-95, motor 21) — 2026-12-28
| Set | 2.7.2 | Motor 20 (yayımlanmamış 2.7.3) | Motor 21 ilk ölçüm | Bu sürümde |
|---|---|---|---|---|
| On dördüncü tur (dogruluk_on_dorduncu.json, 34 arama) | 7/34 | 9/34 | 31/34 | 34/34 |

**Fiyat sınırı nasıl seçildi:** eldeki 14 setin 538 aramasında öneri verilen ve kıyası olan 328 sonuç fiyat farkına göre sıralandı. Doğru önerilerde en büyük fark %43 ("faturalı garantili"), sonra %30 ("2 TB") ve %22 idi. Yanlışlar %83'ten başlıyordu ("512 silver", "lacivert 512", "1tb turuncu"). Arada örnek yok; sınır %50 seçildi.

**On dördüncü tur bağımsızdır.** Motor donduruldu (31ebc53), 34 arama ve cevapları motor çalıştırılmadan yazılıp commit'lendi (3a44c28). Beş arama başka modele kaymaması gereken karşı örnektir (a7 iv, a7 v, a6600, avata 3, mavic 3 pro). Üç yanlış vardı:
- "dji avata 3 acele" → Avata 2 önerildi; başlıktaki "(3 bataryalı)" model numarası sanıldı. "dji avata 3" yalın yazıldığında aynı hata eski sürümlerde de vardı. Düzeltildi.
- "sony a6400 pazarlıklı" → açıklamasında "pazarlık yapılabilir" yazan 33.000 TL'lik ilan önerildi. Doğru; cevap listesi eksikti, genişletildi.
- "sony a7 ii sahibinden sadece body" → yanında tutma kolu verilen 16.999 TL'lik gövde önerildi. Etiket gereğinden dardı, genişletildi.

**Değişen eski etiket:** dördüncü turdaki "iphone 17 pro max 1tb turuncu" daha önce 139.999 TL'lik yenilenmiş ilanı doğru sayıyordu. İlan kıyasının %103 üstünde; yeni cevap "öneri yok, nedeni söylenir". Diğer 13 set ve ilan düzeyindeki ölçüm (247/249) değişmedi.

Sınırlar:
- On dördüncü turdan sonraki düzeltme bağımsız olarak ölçülmedi.
- Fiyat denetimi kıyas ister; benzeri üçten az olan ilanda çalışmaz. Parça aramalarında kapalıdır.
- Scooter ilanlarının çoğunda güç yazmıyor (152 ilan); aramaya güç yazılınca seçenek azalır.
- "xiaomi mi pro 4 350w" gibi "scooter" yazmayan aramada ürün telefon sanılabildiği için güç ayrılmaz.
- "çocuk scooter 150w" araması çocuk ürünü olduğunu yazmayan bir scooter'ı önerebilir; güç yazılmadan da türü yazmayan ilanlar listeye giriyor.

## 15. İstenmeyen özellikler (K-96, motor 22) — 2026-12-29
| Set | 2.7.3 | Motor 22 ilk ölçüm | Bu sürümde |
|---|---|---|---|
| On beşinci tur (dogruluk_on_besinci.json, 33 arama) | 5/33 | 29/33 | 33/33 |

**On beşinci tur bağımsızdır.** Motor donduruldu (3b248e5), 33 arama ve cevapları motor çalıştırılmadan yazılıp commit'lendi (4399be6). İkisi ("çiziksiz hatasız", "garantisiz") eski davranışı koruyan karşı örnektir. Dört yanlış vardı:
- "hiç turuncu istemiyorum" → "hiç" aranan özellik sayıldı. Düzeltildi.
- "sony a7 ii 28-70 olmasın" → odak aralığı istenmeyen olarak ayrılmadı, öneri çıkmadı. Düzeltildi.
- "512 yurt dışından gelen değil" → nereden geldiği yazmayan 59.000 TL'lik ilan, bu bilginin olmadığı söylenerek önerildi; başlığında "TR" yazan ilan varken onun seçilmesi gerekirdi. Düzeltildi.
- "drone avata hariç" → "DJI Neo (batarya 3 dolum)" önerildi. Doğru; başlığında "batarya" geçtiği için etiketim yanlıştı, düzeltildi.

Eski 15 set tam doğru, ilan düzeyindeki ölçüm 247/249 kaldı.

Sınırlar:
- On beşinci turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.
- Taramalardaki ilanların çoğunda açıklama okunmamış. "çizik olmasın" gibi bir arama bu ilanlarda doğrulanamaz; öneri böyleyse söylenir.
- Aramada iki dışlama biçimi karışınca ("a7 iii ama kit olmayan, kafesli olan") sonuç denenmedi.

## 16. Olağan arama sözleri, fiyat aralığı ve seçenekli arama (K-97, motor 23) — 2026-12-29
| Set | Motor 22 | Motor 23 ilk ölçüm | Bu sürümde |
|---|---|---|---|
| On altıncı tur (dogruluk_on_altinci.json, 21 arama) | 4/21 | 17/21 | 21/21 |

**On altıncı tur bağımsızdır.** Motor donduruldu (3e66cd0), 21 arama ve cevapları motor çalıştırılmadan yazılıp commit'lendi (94aeb1d). Bu dört taramada kullanılmamış arama azaldığı için set küçük tutuldu. Dört yanlış vardı:
- "60000-70000 gümüş" → "gümüş" maden sanıldı, aralık okunmadı. Düzeltildi.
- "ucuz bir fotoğraf makinesi" → "bir" sözü öneriyi yok etti. Düzeltildi.
- "video çekimi için kamera" → iki sözcüklü amaç tanınmadı. Düzeltildi.
- "beyaz veya turuncu" → önerilen ilanın başlığında renk yok, tablosunda "Turuncu" yazıyor. Öneri doğru, etiketim yanlıştı, düzeltildi.

Eski 16 set tam doğru, ilan düzeyindeki ölçüm 247/249 kaldı.

Sınırlar:
- On altıncı turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.
- "en ucuz iphone", "iphone" gibi yalnızca marka araması sayılır: tek öneri yerine modele göre liste verilir.
- "titan drone" gibi marka ya da seri adı olabilecek tanınmayan söz ayrılmaz; ilan yoksa öneri yapılmaz ve hangi sözün geçmediği söylenir.

## 17. Adet, ölçü ve "e-scooter" yazımı (K-98, motor 24) — 2026-12-29
| Set | Motor 23 | Motor 24 ilk ölçüm | Bu sürümde |
|---|---|---|---|
| On yedinci tur (dogruluk_on_yedinci.json, 18 arama) | 2/18 | 14/18 | 18/18 |

**On yedinci tur bağımsızdır.** Motor donduruldu (171a0a7), 18 arama ve cevapları motor çalıştırılmadan yazılıp commit'lendi (9b025ad). Dört yanlış vardı, dördü de düzeltildi:
- "sony a7c yedek bataryalı" → ilandaki "2x fz100 batarya" yazımı kanıt sayılmadı. Bu aramanın etiketi de daraltıldı: kabul edilen iki ilandan biri tek batarya veriyordu.
- "sony a7 iii 4k" → 4K yazan 50.000 TL'lik ilan önerildi; 4K bu modelin bütün ilanlarında ortaktır.
- "dji neo 2 1 yedek batarya" → "1 yedek" okunmadı.
- "elektrikli scooter 20 kg ağırlık" → "ağırlık" sözü öneriyi yok etti.

Eski 17 set tam doğru, ilan düzeyindeki ölçüm 247/249 kaldı.

Sınırlar:
- On yedinci turdan sonraki düzeltmeler bağımsız olarak ölçülmedi.
- Scooter ilanlarının çoğunda teker ölçüsü, ağırlık ve hız yazmıyor; öneri böyleyse söylenir.
- "dji neo 2 batarya" hem parça hem adet okunabilir; taramada Neo 2 ilanı varsa parça araması sayılır.
