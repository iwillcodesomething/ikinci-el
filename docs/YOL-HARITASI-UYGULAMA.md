# Uygulama yol haritası (V1–V10)

Ekrem, 2026-12-21: "bu uygulama daha nasıl geliştirilebilir neler eklenebilir v1 v2 v3 v4 diye düşün ve v10a kadar bir yol haritası yaz ve gece boyunca çalışıp v10u bitirmeye çalış."

Amaç değişmedi: aranan ürün için **tek en iyi alımı** hızlı bulmak, en iyi ilanı kaçırmamak, engellenmemek, ücretli API kullanmamak.

Sabit sınırlar her sürümde geçerlidir:
- CAPTCHA ya da bot koruması aşılmaz.
- Tarayıcı ya da kimlik taklidi yapılmaz.
- Giriş gerektiren sayfalar okunmaz.
- Satıcının adı, telefonu ve profil bağlantısı kaydedilmez.
- Engel çıkınca bekleme (backoff) sürer.

Her sürüm kendi dalında ve taslak PR'ında hazırlanır, testleriyle birlikte önizleme APK'sına çıkar. Ana dala birleştirme Ekrem'in onayıyla olur.

| Yol haritası | Uygulama sürümü | Konu |
|---|---|---|
| V1 | 1.9.0 | Fiyat hafızası ve eğilim |
| V2 | 1.10.0 | Pazarlık payı ve teklif fiyatı önerisi |
| V3 | 1.11.0 | Favoriler ve yan yana karşılaştırma |
| V4 | 1.12.0 | Kayıtlı arama izleme ve değişiklik özeti |
| V5 | 1.13.0 | İlan güven sinyalleri (kişisel veri olmadan) |
| V6 | 1.14.0 | Yapılandırmaya göre değer (hafıza, RAM, beden farkının TL karşılığı) |
| V7 | 1.15.0 | Sıfır fiyat geçmişi ve yeni nesil etkisi |
| V8 | 1.16.0 | Ana ekran widget'ı |
| V9 | 1.17.0 | Karşılama, yardım, ayarlar sayfası, arayüz cilası |
| V10 | 1.18.0 | Performans, pil ve genel denetim |

## V1 · Fiyat hafızası ve eğilim (1.9.0)
**Neden:** Bugün ucuz görünen fiyat, geçen haftaya göre pahalı olabilir. Uygulama her taramayı unutuyor.

**Neler var:**
- Her arama için günlük fiyat özeti yerel olarak tutulur: medyan, en düşük, ilan sayısı ve öneri fiyatı.
- Sonuç ekranında eğilim gösterilir, ör. "Son 7 günde medyan %4 düştü" ya da "30 günde %6 arttı".
- İlanın kendi fiyat geçmişi okunur: fiyatı düşürülmüş ilanda "Fiyatı düştü: 42.000 → 38.500 (2 kez)" yazar.
- Dışa aktarımda eğilim alanları ve CSV özetinde "fiyat_egilimi" satırı yer alır.

**Kabul:**
- İki farklı günün taramasından eğilim hesaplanır; tek gün varken "henüz eğilim yok" yazar.
- Fiyatı düşen ilan kartında düşüş görünür.
- Testler sabit zaman verisiyle çalışır.

## V2 · Pazarlık payı ve teklif fiyatı önerisi (1.10.0)
**Neden:** En iyi ilanı bulmak işin yarısı; ne kadar teklif verileceği öbür yarısı.

**Neler var:**
- Önerilen ilan için "teklif aralığı" hesaplanır. Dayanağı kendi grubunun medyanı ve en ucuz benzerleridir.
- Aralığı etkileyenler: ilanın ne kadar süredir yayında olduğu, fiyatının kaç kez düştüğü, "pazarlık payı var" ya da "son fiyat" yazması, mağaza ya da bireysel satıcı olması, takas kabulü.
- Kartta "Önerilen teklif: 36.000–37.000 TL" ve kısa gerekçesi yazar.
- Fiyat zaten medyanın çok altındaysa teklif önerilmez; "fiyat zaten iyi" yazar.

**Kabul:**
- "Son fiyat" yazan ilanda aralık daralır.
- Uzun süredir yayında olan ve fiyatı düşmüş ilanda aralık genişler.
- Önerilen teklif hiçbir zaman ilanın en ucuz benzerinin %10'undan fazla altına inmez.

## V3 · Favoriler ve yan yana karşılaştırma (1.11.0)
**Neden:** Karar çoğu zaman 2–3 ilan arasında verilir.

**Neler var:**
- Her ilan kartında yıldız var; favoriler arama değişse de kalır.
- "Karşılaştır" ile 2–3 ilan tek tabloda görünür: fiyat, puan, garanti, deklanşör ya da pil, hasar, şüphe, teklif aralığı.
- Favorideki ilanın fiyatı düşerse sonuç ekranında belirtilir.

**Kabul:** Favoriler yedeğe girer ve içe aktarımla geri gelir. Karşılaştırma tablosu aynı motor puanını kullanır.

## V4 · Kayıtlı arama izleme ve değişiklik özeti (1.12.0)
**Neden:** "En iyi ilanı kaçırmamak", yeni ilanı erken görmek demektir.

**Sınır:** sahibinden'in bot koruması yüzünden arka planda sessiz sayfa çekmek ne mümkün ne de doğru. İzleme bu yüzden kullanıcının açtığı uygulama içi tarayıcıyla çalışır.

**Neler var:**
- Bir aramayı izlemeye alma ve sıklık seçimi (6, 12 ya da 24 saatte bir). Varsayılan kapalıdır.
- Zamanı gelince yerel bildirim gelir: "a7c için yeni tarama zamanı". Dokununca en yeni ilanlar sayfası açılır ve olağan hızla okunur.
- Taramadan sonra değişiklik özeti çıkar: yeni ilanlar, fiyatı düşenler ve önerinin değişip değişmediği. (Yayından kalkan ilan tek sayfadan güvenilir anlaşılamadığı için çıkarıldı.)
- Önceki öneriden daha iyi bir ilan çıkarsa sonuç bildirimi ayrı gönderilir.

**Kabul:** Değişiklik özeti iki tarama arasındaki farktan doğru hesaplanır. Bildirim izni yoksa uyarı gösterilir. İzleme kapalıyken hiçbir bildirim kurulmaz.

## V5 · İlan güven sinyalleri, kişisel veri olmadan (1.13.0)
**Neden:** Çok ucuz ilanların bir kısmı kapora dolandırıcılığıdır.

**Neler var:** Var olan şüphe kurallarına şunlar eklenir:
- İlanın yaşı: çok yeni ve çok ucuz ilan riskli sayılır.
- Aynı açıklamanın başka fiyatlarla tekrar tekrar yayınlanması.
- "Kapora", "kargo ile gönderirim, önce ödeme", "yurt dışındayım" gibi ifadeler.
- Kısa ömürlü ilan: yayından kalkıp yeniden açılması.

Kartta tek satırlık "Güven" özeti ve "neden" listesi görünür. Satıcı adı, telefonu ve profili hiçbir koşulda kullanılmaz.

**Kabul:** Kapora metinli sentetik ilan "yüksek şüphe" olur. Normal mağaza ilanı etkilenmez.

## V6 · Yapılandırmaya göre değer (1.14.0)
**Neden:** 256 GB'lık telefonla 128 GB'lığı, 16 GB RAM'li dizüstüyle 8 GB'lığı aynı medyanla kıyaslamak yanlış. Ayrı medyan için de yeterli ilan olmayabilir.

**Neler var:**
- Depodaki ilanlardan, yapılandırma farkının TL karşılığı öğrenilir (ör. 128→256 GB ≈ +X TL). Yöntem: aynı modelde iki yapılandırmanın medyan farkı, yeterli ilan yoksa kategori varsayılanı.
- İlan kendi yapılandırmasına düzeltilmiş medyanla kıyaslanır. Kartta "256 GB için +3.000 TL düzeltildi" yazar.
- Kapsam: telefon/tablet hafızası, dizüstü RAM/SSD, kıyafet bedeni yok sayılır, TV ekran boyutu.

**Kabul:** Düzeltme yalnızca en az 3+3 ilan varsa öğrenilir. Az veride kategori varsayılanına döner ve bunu yazar.

## V7 · Sıfır fiyat geçmişi ve yeni nesil etkisi (1.15.0)
**Neden:** Sıfır fiyat düşüyorsa ikinci el de düşer. Yeni nesil çıktıysa eski model ucuzlar.

**Neler var:**
- Akakçe'den okunan en iyi sıfır fiyat günlük saklanır ve eğilimi gösterilir.
- Aranan modelin daha yeni nesli depoda ya da Akakçe aramasında görüldüyse not düşülür. Örnek: "A7C II de satışta; A7C fiyatları bu yüzden düşüyor olabilir."
- Sıfır/ikinci el farkı zamanla izlenir.

**Kabul:** Ek ağ isteği yoktur; yalnızca zaten okunan sayfalar saklanır. Nesil tespiti bilinen kalıplarla (II/III/IV, 2/3, mark) test edilir.

## V8 · Ana ekran widget'ı (1.16.0)
**Neden:** İzlenen arama için uygulamayı açmadan durumu görmek.

**Neler var:** İzlenen ilk aramanın önerisi (fiyat, puan), eğilim oku ve son tarama zamanı. Dokununca uygulama o aramayla açılır. Widget veriyi yalnızca yerel olarak okur, ağ kullanmaz.

**Kabul:** Widget veri yokken "Henüz tarama yok" gösterir. Tarama bitince güncellenir.

## V9 · Karşılama, yardım, ayarlar, arayüz cilası (1.17.0)
**Neden:** Ayarlar dağınık (hız, saatlik sınır, kriterler, oran), ilk açılışta ne yapılacağı belli değil.

**Neler var:**
- İlk açılışta üç adımlık kısa karşılama: ürünü yazın, sahibinden'i açın, "Adayları aç".
- Tek bir "Ayarlar" sayfası: gezme hızı, saatlik sınır, izleme, fırsat maliyeti oranı, yedek klasörü, verileri silme seçenekleri.
- Kısa yardım: puan nasıl hesaplanıyor, neden "kesin değil" yazıyor.
- Boş ve hata durumlarının metinleri gözden geçirilir.

**Kabul:** Bütün ayarlar tek yerden değişir. Karşılama bir kez görünür ve yardım sayfasından yeniden açılabilir.

## V10 · Performans, pil ve genel denetim (1.18.0)
**Neden:** Depo büyüdükçe (binlerce ilan) her ekran yenilemesinde bütün ilanlar yeniden puanlanıyor.

**Neler var:**
- Sorguya uymayan ilanları erken eleyen ön süzgeç.
- Açıklamadan çıkarılan özelliklerin ilan başına önbelleği.
- 10.000 ilanlık depoda puanlama süresi ölçülür ve hedefin altında tutulur.
- Eski ziyaret ve önbellek kayıtları temizlenir.
- Son olarak bütün modüller ve kabul listesi baştan denetlenir.

**Kabul:** 10.000 ilanlık sentetik depoda bir arama, geliştirme makinesinde 2 saniyenin altında puanlanır. Bütün testler geçer.

## Sonraya kalanlar (bu yol haritasında yok)
- Fotoğraftan hasar tespiti: cihaz üzerinde güvenilir ve hafif bir model gerekir; şimdilik yalnızca fotoğraf benzerliği (kopya ilan) kullanılıyor.
- Başka siteler (letgo, Dolap): bot koruması ve robots kuralları nedeniyle yalnızca kullanıcının açtığı sayfalar okunabiliyor; bu değişmedi.

## Durum (2026-12-21)
V1–V10 uygulandı (1.9.0–1.18.0, PR #17–#26, her biri bir öncekinin üstüne). Ölçülen performans: 10.000 ilanlık depoda en ağır arama 1,9 sn (geliştirme makinesi). Telefonda denenmesi gerekenler: izleme bildirimi ve hatırlatmalar, widget, ayarlar sayfası, karşılama, favori/karşılaştırma ekranları.
