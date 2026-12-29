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

# V11–V18 (2026-12-22)

V1–V10 main'de (1.18.0). İkinci tur: önce telefondaki geri bildirimi hızlı toplamak, sonra skill ile uygulamayı eşitlemek, alım öncesi ve sonrası adımları eklemek, araç kapsamı ve kararlı 2.0.0. Kurallar aynı: her sürüm kendi dalında ve taslak PR'ında, önizleme APK aynı bağlantıda ve aynı sertifikayla; main'e birleştirme ve yayın Ekrem'in onayıyla. Bot koruması aşılmaz, satıcı bilgisi saklanmaz, dış API yok.

## V11 · Teşhis dosyası ve geri bildirim turu (1.19.0)
**Neden:** Telefonda görülen bir hatayı düzeltmek için şimdiye kadar tam dışa aktarım (ilan metinleriyle) gerekiyordu.

**Neler var:** Ayarlar'da "Teşhis dosyası oluştur": sürüm, cihaz ve Android sürümü, ayarlar, kayıt sayıları, son aramaların tarama sayaçları ve öz denetim maddeleri, tarayıcı olayları, ayrıştırma uyarılarının yalnızca yapı ipuçları (class adları, boyut) ve yakalanan motor hataları (hata türü, dosya ve satır). İlan başlığı, açıklaması, ilan adresi, satıcı bilgisi ve HTML parçası yazılmaz; dosya yazılmadan önce bunu bir denetim süzgecinden geçirir. Motor çağrılarındaki hatalar artık kaydedilir. Telefon denemesinden gelen her hata bir regresyon testiyle ara sürüm olarak eklenir.

**Kabul:** Teşhis dosyası denetimden geçer (testte başlık, açıklama, telefon ve ilan adresi içeren depoyla). Yakalanan hata türü ve satırıyla görünür.

## V12 · Skill ile uygulamanın eşitlenmesi (1.20.0)
**Neden:** V1–V10'un özellikleri yalnızca uygulamada; skill (CLI) eski çıktıyı veriyor.

**Neler var:** CLI'ye eğilim, teklif aralığı, güven, favori, karşılaştırma ve izleme farkı komutları. SKILL.md güncellenir.

**Kabul:** Aynı fikstürde uygulama ve CLI aynı öneriyi, puanı, teklif aralığını ve güven seviyesini verir.

## V13 · Satıcıya sorulacaklar (1.21.0)
**Neden:** İlanda yazmayan ama fiyatı değiştiren bilgiler (garanti süresi, deklanşör, pil, fatura, kutu, hasar) alım öncesi sorulmalı.

**Neler var:** Önerilen ve favori ilan için eksik bilgilere göre sıralı soru listesi ve "Kopyala". Uygulama satıcıya mesaj göndermez.

**Kabul:** İlanda yazan bilgi sorulmaz; kategoriye göre sorular değişir.

## V14 · Teslim kontrol listesi ve "Aldım" kaydı (1.22.0)
**Neden:** Alım anında kontrol edilecekler kategoriye göre değişir; alınan fiyat da tasarruf kıyası için gerekir.

**Neler var:** Kategoriye göre teslim kontrol listesi (işaretlenebilir). "Aldım": ödenen fiyat ve tarih kaydedilir; o günkü medyana ve en iyi sıfır teklife göre tasarruf gösterilir. Alınan ilan önerilerden çıkar.

**Kabul:** Liste kategoriye göre değişir; tasarruf kaydedilen fiyattan hesaplanır ve yedekte taşınır.

## V15 · Araç kapsamı (1.23.0)
**Neden:** Vasıta ilanlarının değeri yıl, kilometre ve hasar kaydına bağlı; şu anki kurallar elektronik için.

**Neler var:** Yıl, km, Tramer tutarı, boyalı/değişen parça, ağır hasar kaydı ayrıştırılır; kıyas aynı model ve yıl aralığında, km'ye göre düzeltilir. Gerçek vasıta sayfası örneği gelene kadar ayrıştırıcı sentetik fikstürle test edilir.

**Kabul:** Sentetik fikstürde ağır hasar kaydı ve yüksek Tramer öneriden düşer; km düzeltmesi sınırlıdır.

## V16 · Kopya ve stok fotoğraf tespiti (1.24.0)
**Neden:** Aynı fotoğrafın farklı ilanlarda kullanılması dolandırıcılık işaretidir.

**Neler var:** Zaten yüklenen sayfalardaki fotoğraf adreslerinden ve (varsa) yerel önbellekten benzerlik; farklı satıcı ve fiyatlı ilanlarda aynı fotoğraf güven sinyali olur. Ek ağ isteği yapılmaz.

**Kabul:** Aynı fotoğraf farklı fiyatlı iki ilanda işaretlenir; mağazanın kendi ilanları sayılmaz.

## V17 · Tablet ve erişilebilirlik (1.25.0)
**Neden:** Galaxy Tab S10+ geniş ekranında tek sütun boş kalıyor.

**Neler var:** Geniş ekranda iki sütun (liste ve seçili ilan), yazı boyutu ayarına uyum, dokunma alanları en az 48 dp, ekran okuyucu etiketleri.

**Kabul:** 600 dp üstünde iki sütun; erişilebilirlik denetiminde etiketsiz düğme kalmaz.

## V18 · Kararlı sürüm (2.0.0)
**Neden:** 1.x boyunca birikenleri tek kararlı sürümde toplamak.

**Neler var:** KABUL.md baştan denetlenir, değişiklik günlüğü yazılır, taslak release hazırlanır (yayın Ekrem'in onayıyla).

**Kabul:** Bütün testler geçer; KABUL.md'de telefonda denenmemiş satırlar ayrıca listelenir.

## Durum (2026-12-22)
- V11 (1.19.0): teşhis dosyası ve motor hata kaydı uygulandı. Telefonda: dosyanın oluşup seçilen klasöre kaydedilmesi.
- V12 (1.20.0): skill komutları uygulamayla eşit (aynı fikstürde aynı sonuç testli). Uygulamada görünür değişiklik yok.
- V13 (1.21.0): satıcıya sorulacaklar ve "Mesajı kopyala". Telefonda: kart görünümü, kopyalama, Favoriler → Sorular.
- V14 (1.22.0): teslim kontrol listesi ve "Aldım" kaydı. Telefonda: işaretlerin kalması, Aldım penceresi (fiyat sorusu), Aldıklarım listesi.
- V15 (1.23.0): araç kapsamı (sentetik fikstürle). Telefonda: bir vasıta araması (ör. "fiat egea 2018") ve dışa aktarımı; sahibinden vasıta sayfa alanlarının okunması için bu dışa aktarım gerekli.
- V16 (1.24.0): kopya fotoğraf, fotoğraf adresinden (ek istek yok). Telefonda: bir taramanın dışa aktarımında "gorseller" alanının dolu gelmesi.
- V17 (1.25.0): tablet iki sütun ve erişilebilirlik. Tab S10+'ta (dikey ve yatay) ve telefonda büyük yazıyla denenmeli.
- V18 (2.0.0): kararlı sürüm hazır (sürüm notu, değişiklik günlüğü, kabul denetimi). Yayın Ekrem'in onayıyla: birleştirme sonrası Actions → yayin.

# V19 ve sonrası (2026-12-22)

Ekrem: "olabildiğince iş yapsınlar", "beklemeden geliştirmeye devam etsinler". Yalnızca gerçekten değer katan fikirler; fikir biterse yol haritası biter. Kurallar aynı: her sürüm kendi dalında, yığılı taslak PR'da; birleştirme ve yayın Ekrem'in onayıyla.

## V19 · Yayından kalkmış ilanları ayıklama (2.1.0)
**Neden:** Depodaki eski ilan, sitede artık yoksa da öneri olabiliyordu; kullanıcı açınca "ilan yayında değil" görür.

**Neler var:** Tam bir taramada (sitedeki bütün ilanlar görüldü, kullanıcı filtresi yok) görülmeyen ve fiyat aralığı içindeki ilan, ya da 21 günden uzun süredir görülmeyen ilan "yayından kalkmış" sayılır; puanlamaya girmez, ayrı listede gösterilir.

**Kabul:** Eksik, filtreli ya da fiyat aralığı dışı taramada karar verilmez; saat dilimi farkı yanlış karar vermez.

## V20 · Hedef fiyat alarmı (2.2.0)
**Neden:** Kullanıcı çoğu zaman belli bir fiyatın altına inmesini bekler.

**Neler var:** Aramaya hedef fiyat ve en düşük puan; tarama ya da izleme kontrolünde bu şartı sağlayan (kalkmamış, şüpheli olmayan) ilan çıkarsa sonuçta vurgulanır ve izleme bildiriminde yazar.

**Kabul:** Şartı sağlamayan ilan alarm vermez; aynı ilan için alarm bir kez verilir.

## V21 · "Ne kadara satarım" (2.3.0)
**Neden:** Aynı veri, kullanıcının kendi ürününü satarken de işe yarar.

**Neler var:** Ürün ve durumu (garanti, kutu, hasar, deklanşör/pil) girilince aynı grup ilanlarından hızlı satış, olağan ve sabırlı satış fiyatı; puan kuralları tersine çevrilmeden aynı maddelerle düzeltme. Kopyalanacak ilan metni taslağı (kişisel bilgi içermez).

**Kabul:** Fiyatlar kıyas grubunun çeyrekleriyle tutarlı; az ilanda "veri az" denir.

## V22 · İki modeli karşılaştırma (2.4.0)
**Neden:** "A7C mi A7 III mü" gibi kararlar iki ayrı arama arasında gidip gelmeyi gerektiriyor.

**Neler var:** İki aramanın en iyi teklifi, medyanı, ilan sayısı, sıfır fiyatı, eğilimi ve fiyat farkı yan yana; ağa gitmeden depodaki ilanlarla.

**Kabul:** İki aramanın sonuçları tek başlarına çalıştırılanlarla aynı.

## Durum (V19+)
- V19 (2.1.0): yayından kalkmış ilanlar. V20 (2.2.0): hedef fiyat alarmı ve izleme bildirimi düzeltmesi.
- V21 (2.3.0): ne kadara satarım.
- V22 (2.4.0): iki modeli karşılaştırma. Bu turun fikirleri bitti; sonraki sürümler telefon denemelerinden gelecek düzeltmeler olacak.

# V23 ve sonrası (üçüncü tur, 2026-12-23)
Ekrem (ana kanaldan): "olabildiğince iş yapsınlar", "vları gerekirse beni beklemeden geliştirmeye devam etsinler". Önce daha önce ertelenen iki fikir; sonra yalnızca gerçekten değer katan bir fikir varsa.

## V23 · Canlı izleme (2.5.0)
**Neden:** Çok aranan modellerde iyi ilan saatler içinde satılıyor; 6/12/24 saatlik hatırlatma geç kalabilir.

**Neler var:** Kullanıcı başlatınca en yeni ilanlar sayfası seçilen aralıkla (en az 5 dk) yeniden okunur; medyanın altında yeni/ucuzlayan ilan, hedef fiyat ya da daha iyi öneri çıkınca bildirim. Kalıcı bildirim, süre sonu, engelde durma ve geri çekilme.

**Kabul:** İlk kontrol bildirmez; pahalı yeni ilan varsayılan modda bildirim vermez; engelde durur.

## V24 · Cihazdaki fiyat hafızası (2.6.0)
**Neden:** Sokakta, bir arkadaşta ya da başka bir sitede görülen fiyatı hemen değerlendirmek; taramadan, ağa gitmeden.

**Neler var:** Cihazın hatırladığı modeller (son medyan, en düşük, ilan sayısı, tarih, eğilim) tek sayfada; "Bu fiyat iyi mi?" kayıtlı ilanlara göre yüzdelik yer ve medyan farkı; eski veriye uyarı; model başına silme.

**Kabul:** Ağa gitmez; sonuç ekranıyla aynı medyan; veri yoksa ya da eskiyse açıkça söyler.

## Durum (V23+)
- V23 (2.5.0): canlı izleme.
- V24 (2.6.0): cihazdaki fiyat hafızası ve "Bu fiyat iyi mi?".
- V25 (2.6.1): eski dışa aktarımlarla doğruluk denetimi; aksesuar başlığı düzeltmesi.
- 2.7.0: doğruluk seti (18 gerçek arama, 2.6.1'de 13/18, şimdi 18/18) ve uygulamanın ilk kararlı sürümü.
- 2.7.1: denetimde bulunan 9 yanlış öneri giderildi; iki yeni turda ilk ölçüm 43/49 ve 30/36 (K-88).
- 2.7.2: parça adı, bozuk yazım ya da komşu kategori yüzünden elenen gerçek ilanlar listeye alındı (K-92).
- 2.7.3: arama kutusuna yazılan bütçe, şehir ve sohbet sözleri ölçüt olarak anlaşılır (K-93). Deklanşör, garanti süresi ve pil yüzdesi de (K-94). Kıyasının %50'den fazla üstündeki ilan önerilmez, tanınmayan söz ilanları elemez, yazılan motor gücü denetlenir (K-95).
- 2.7.4: "olmasın", "hariç", "istemiyorum", "kafessiz" gibi sözler istenmeyeni anlatır; onu taşıyan ilan önerilmez (K-96). "en ucuz", "kameralı" gibi sözler öneriyi yok etmez, fiyat aralığı ve "veya" okunur (K-97). Adet, ölçü ve "e-scooter" yazımı model adına karışmaz (K-98).
