# Kabul listesi

Her sürüm yayımlanmadan önce bu listedeki her madde ya otomatik testle ya da telefon denemesiyle doğrulanır.
"Test" sütunu maddeyi sınayan dosyayı, "Telefon" sütunu gerçek sitede denenmesi gerekip gerekmediğini gösterir.

## 1. Tarama bütünlüğü

| Madde | Test | Telefon |
|---|---|---|
| Liste sayfaları 50'lik ve fiyata göre artan açılır | test_uygulama | evet |
| Site aynı sayfayı tekrar gösterirse "liste bitti" denmez; sayfalama hatası yazılır, durulur | test_a7c_regresyon_6 | evet |
| Aynı sayfanın yeniden okunması (yükleme, kaydırma) yeni sayfa ya da yeni istek sayılmaz | test_a7c_regresyon_6 | hayır |
| Sitenin toplam ilan sayısı okunur; görülen tekil ilan bundan azsa öneri "kesin değil" | test_a7c_regresyon_6, test_denetim | evet |
| Site sıralamayı uygulamazsa erken durma kapanır, en çok 10 sayfa okunur | test_a7c_regresyon_6 | evet |
| Aynı gün ikinci taramada sayfalar yeniden okunur (24 saatlik ziyaret kaydı sayfalamayı kesmez) | test_tarama | hayır |
| Bir taramada okunan sayfaya geri dönülmez (döngü yok) | test_tarama | hayır |
| Elle gezerken kaydırınca yeni yüklenen ilanlar okunur | — | evet |

## 2. Hiçbir iyi ilanı kaçırmama

| Madde | Test | Telefon |
|---|---|---|
| Açıklaması okunmamış her ilan için üst sınır kategoriye göre hesaplanır; sınır gerçek en yüksek artıdan az değildir | test_kategoriler (SinirTest) | hayır |
| Üst sınırı öneriyi geçebilen ilanlar "olası birinci" listesindedir ve sırayla açılır | test_teklif, test_a7c_regresyon_3 | evet |
| İki açılışta da okunamayan ilan ayrı bildirilir, kesinliği engellemez | test_a7c_regresyon_5 | hayır |
| Yeniden okuma (kaydırma) ikinci açılış sayılmaz | test_tarama | hayır |
| "Öneri kesin" yalnızca: sayfalama tam, görülen ≥ %90 site toplamı, okunmamış olası birinci yok | test_denetim | evet |

## 3. Engel yememe

| Madde | Test | Telefon |
|---|---|---|
| Doğrulama/403/429 görülünce otomatik gezme durur; 30 dk → 8 saat bekleme | — (Kotlin) | evet |
| Saatlik sınır (60 sayfa) isteğe bağlı, varsayılan kapalı; yavaş yanıtta aralık iki katına çıkar | — (Kotlin) | evet |
| Detay yalnızca olası birinciler için, taramada en çok 40 | test_uygulama | hayır |
| Akakçe: robots.txt, 5 sn, önbellek, en çok 4 istek; "body" araması yalnızca fotoğraf makinesinde | test_yeni_fiyat | hayır |

## 4. Akakçe eşleşmesi ve sıfır karşılaştırması

| Madde | Test | Telefon |
|---|---|---|
| Ürün kayıtları birbirine karışmaz; ad ve adres aranan modeli tam içerir | test_a7c_regresyon_5 | hayır |
| Kit ürün gövde önerisiyle karşılaştırılmaz | test_a7c_regresyon_5 | hayır |
| Sıfır ürün önerinin hafıza/yapılandırmasıyla çelişmez | test_kategoriler | evet (telefon/tablet) |
| Taksit, vade farkı ve bugünkü değer; eksik garanti değeri | test_yeni_fiyat | hayır |

## 5. Gruplama ve eleme

| Madde | Test | Telefon |
|---|---|---|
| Fotoğraf makinesi: gövde / kit lensli set / ek lensli set ayrı | test_teklif | hayır |
| Telefon: başka sürüm (Pro, Plus) ve başka hafıza elenir | test_kategoriler | evet |
| Tablet: Ultra/FE ve aynı adlı telefon elenir; "Galaxy" yazmayan "Tab S10+" kalır; Wi-Fi/hücresel ayrı kıyaslanır | test_kategoriler | evet |
| Dizüstü: RAM depolama sanılmaz; başka işlemci/seri elenir; kıyas aynı işlemci+RAM+depolamada | test_kategoriler | evet |
| Fotoğraf makinesi: marka/seri adı yazmayan başlık kalır; Mark II gibi nesil elenir | test_kategoriler | hayır |
| Konsol: Slim aynı, Digital ve Pro ayrı | test_kategoriler | hayır |
| Monitör standı gibi başka kategorideki ilan sayfa fiyat özetine ve medyana girmez | test_a7c_regresyon_6 | hayır |

## 6. Puanlama

| Madde | Test | Telefon |
|---|---|---|
| Her artı/eksinin Türkçe gerekçesi var | test_teklif | hayır |
| "Sıfır gibi", "sıfır aldım", "Durumu İkinci El" sıfır sayılmaz | test_a7c_regresyon_3 | hayır |
| Ekran değişimi iki kez sayılmaz | test_kategoriler | hayır |
| Şablon ilan yalnızca acele kalıbıyla ya da 3 parçayla; "6.1 inç garantisi var" şablon değil | test_tarama | hayır |
| "Muadil ekran" taklit ürün sayılmaz | test_tarama | hayır |

## 7. Arayüz

| Madde | Test | Telefon |
|---|---|---|
| "Tarama denetimi" kartı her sonuçta; uyarı yoksa "Öneri kesin" | test_denetim | evet |
| İlan kartında yapılandırma (işlemci, RAM, hafıza, bağlantı) görünür | — | evet |
| Boş sonuç, Akakçe hatası ve sıfır yok durumunda metin var, boş kart yok | test_a7c_regresyon_5 | evet |

## 8. Dışa aktarım, yedek, teşhis

| Madde | Test | Telefon |
|---|---|---|
| Dışa aktarım boş sorguyla da çalışır ("Tüm kayıtları dışa aktar") | test_tarama | hayır |
| Otomatik yedek yazılır (boş sorguda hata vermez); tarayıcı kapanınca da alınır | test_tarama | evet |
| Teşhis: sayfa kimlik kümeleri, adresler, süreler, olaylar, ayrıştırma uyarıları | test_denetim | hayır |
| Teşhiste satıcı adı, telefon, e-posta, profil bağlantısı yok | test_denetim | hayır |
| Altı A7C dışa aktarımı güncel motorla yeniden puanlanır | test_a7c_regresyon … _6 | hayır |
| Ürün türü araması ("elektrikli scooter", "robot süpürge"): parça, aksesuar, takas, kiralık ilan elenir | test_tur_aramasi | hayır |
| Tür aramasında çocuk ürünü, hoverboard, elektrikli motosiklet, ofis bilgisayarı aynı medyana girmez | test_tur_aramasi | hayır |
| Türkçe ekler ("scooterı", "süpürgesi") yeni sürüm sayılmaz; kategori yolundaki ürün elenmez | test_tur_aramasi | hayır |
| Her ilan kendi marka/modeliyle kıyaslanır; küme küçükse motor gücü ya da alt türle | test_tur_aramasi | hayır |
| Yalnızca marka araması ("dji"): tek genel öneri yok, modele göre liste; modele dokununca o modelin en iyisi | test_tur_aramasi | evet |
| Combo / paket ilanları gövdeyle aynı medyana girmez | test_tur_aramasi | hayır |
| Başka bir aramanın depodaki ilanları "model belirsiz" diye listeye karışmaz | test_tur_aramasi | hayır |
| Öz denetim: öneri parça başlıklı ya da kendi grubunun yarı fiyatından ucuzsa uyarır | test_tur_aramasi | hayır |
| 12 kategoride tür araması (bilgisayar, süpürge, kahve/çamaşır makinesi, kulaklık, TV, bebek arabası, koltuk, bisiklet, saat, fotoğraf makinesi, konsol) | test_tur_aramasi | hayır |
| Deklanşör kalan ömre göre puanlanır, TL karşılığı yazar (75.600 çekim ≈ −11, 13.900 ≈ +4) | test_a7c_regresyon_7 | hayır |
| CSV'nin başında tarama özeti (sürüm, istekler, okunan açıklama, okunmamış aday, sıfır fiyat, öz denetim) | test_a7c_regresyon_7, test_aktarim | hayır |
| Okunmamış aday varsa "Adayları aç" düğmesi otomatik gezmeyi en güçlü adaydan başlatır | test_a7c_regresyon_7 | evet |
| Deklanşör alanı ile açıklama çelişirse yüksek olan alınır, artı puan verilmez | test_sony_regresyon_8 | hayır |
| "1 yıl mağazamız tarafından garantilidir" 1 yıl garanti sayılır | test_sony_regresyon_8 | hayır |
| Akakçe'de ikinci el ortancasının %40'ından ucuz sıfır teklif elenir, "Sıfır al" kararı vermez | test_sony_regresyon_8 | hayır |
| Ara'ya yeniden basınca CSV özetindeki istek ve ilan sayıları kaybolmaz; arama büyük/küçük harfe duyarsız | test_sony_regresyon_8 | evet |
| Sabit hat ve 0850 numaraları maskelenir | test_sony_regresyon_8 | hayır |
| Arama geçmişinden tek arama ya da tümü silinir; kayıtlı ilanlar kalır | test_arama_gecmisi | evet |
| Günlük fiyat özeti saklanır; 7/30 günlük medyan eğilimi gösterilir, az ilanlı gün sayılmaz | test_y1_egilim | evet |
| Fiyatı düşürülmüş ilan kartında düşüş görünür; yedek fiyat geçmişini taşır | test_y1_egilim | evet |
| Önerilen ilan için teklif aralığı ve gerekçesi; "son fiyat" daraltır, uzun süre ve fiyat düşüşü genişletir; en ucuz benzerin %90'ının altına inmez | test_y2_pazarlik | evet |
| Favori ekle/çıkar; favoriden beri fiyat düşüşü; 2–3 ilan karşılaştırması aynı puanlamayla; yedek favorileri taşır | test_y3_favori | evet |
| İzleme 6/12/24 saat ya da kapalı; en yeni ilanlar adresi; fark özeti (yeni, ucuzlayan, öneri) | test_y4_izleme | evet (bildirim ve hatırlatma) |
| Güven özeti; dolandırıcılık kalıpları; bireysel kopya açıklama (mağaza hariç); yeniden açılan ilan; üç gerçek öneri "iyi" | test_y5_guven | hayır |
| Seyrek yapılandırma, ilanlardan öğrenilen (az veride büzülen, sınırlı) farkla düzeltilmiş medyanla kıyaslanır | test_y6_deger | hayır |
| Sıfır fiyat geçmişi ve sıfır–ikinci el farkı; yeni nesil notu (aksesuarlar sayılmaz); çok modelli kafes ayıklanır | test_y7_sifir_nesil | hayır |
| Widget özeti: boşken uyarı, izlenen arama önce, son bakılan yedek, marka araması yazılmaz | test_y8_widget | evet (widget görünümü) |
| Ayarlar sayfası verisi; fiyat eğilimi kayıtları silinir, ilanlar kalır; karşılama bir kez | test_y9_ayarlar | evet (sayfa ve karşılama) |
| 10.000 ilanda puanlama (O(n²) geri dönüşü yakalanır), önbellek sonucu değiştirmez; günlük bakım eski önbellek ve ziyaretleri siler | test_y10_performans | hayır |
| Teşhis dosyası: sürüm, cihaz, sayaçlar, öz denetim, olaylar, hatalar; ilan başlığı/açıklaması/adresi, telefon, e-posta, HTML parçası yok; denetimden geçer | test_y11_teshis | evet (dosya oluşturma ve klasöre kaydetme) |
| Motor hatası türü, işlevi ve yeriyle kaydedilir; mesajı yazılmaz | test_y11_teshis | hayır |
| Skill (CLI) ve uygulama aynı fikstürde aynı öneri, puan, teklif aralığı, güven, sıra ve denetim; favori, karşılaştırma, izleme farkı ve eğilim komutları | test_y12_cli_esitleme | hayır |
| Satıcıya sorulacaklar: ilanda yazan sorulmaz, kategoriye göre değişir, teklif sorusu aralığın alt ucuyla; mesaj kopyalanır, gönderilmez | test_y13_sorular | evet (kopyalama ve kart görünümü) |
| Teslim kontrol listesi kategoriye göre, işaretler saklanır; "Aldım" tasarrufu o günkü medyan ve sıfıra göre, alınan ilan önerilmez, yedekte taşınır | test_y14_teslim | evet (liste, Aldım penceresi, Aldıklarım) |
| Araç: yıl, km, Tramer, boya/değişen, ağır hasar ayrıştırılır; ağır hasar elenir, yüksek Tramer öneriden düşer, km düzeltmesi ±6; kıyas aynı yıl | test_y15_arac | evet (gerçek sahibinden vasıta sayfası gerekli) |
| Aynı fotoğraf (farklı boyut adresi) farklı fiyatlı iki ilanda işaretlenir; mağazanın kendi ilanları ve yeniden açılan ilan sayılmaz; yer tutucu atılır; ek istek yok | test_y16_foto | evet (gerçek sahibinden küçük resim adresleri) |
| 600 dp üstünde iki sütun ve seçili ilan paneli; döndürmede sayfa korunur; yazı ölçeğine uyum; 48 dp dokunma alanı; etiketsiz düğme ve giriş yok | test_y17_erisilebilirlik | evet (Tab S10+ dikey/yatay, TalkBack, büyük yazı) |
| Kararlı sürüm: sürüm notu var, değişiklik günlüğü güncel, kabul listesindeki test dosyaları var, karar numaraları tekil | test_y18_kararli | hayır |
| Yayından kalkmış ilan (tam taramada görülmeyen ya da 21 günden uzun süredir görülmeyen) önerilmez; eksik/filtreli taramada karar yok; saat dilimi doğru | test_y19_kalkan | evet (tam bir taramadan sonra) |
| Hedef fiyat: şartı sağlamayan (düşük puan, şüpheli, başka grup) alarm vermez; aynı ilan bir kez yeni; izleme bildirimi yeni/ucuzlayan/hedef sayılarıyla | test_y20_hedef | evet (izleme bildirimi) |
| Ne kadara satarım: hızlı ≤ olağan ≤ sabırlı, grubun çeyrekleriyle tutarlı (±%10 durum düzeltmesi), iyi durum daha pahalı, az ilanda "veri az", ilan metni motorca okunur ve kişisel bilgi içermez | test_y21_satis | evet (sayfa ve kopyalama) |
| Canlı izleme: ilk kontrol bildirmez; "önemli" modda yalnızca medyan altı yeni/ucuzlayan ilan, hedef ve daha iyi öneri bildirilir; en az 5 dk aralık; engel/403/429/giriş ve süre sonu durdurur; kayıtlı izlemeyi bozmaz | test_y23_canli | evet (bildirim, kalıcı bildirimden durdurma, uykuda gecikme) |
| Bu fiyat iyi mi: medyan sonuç ekranıyla aynı; ağa gitmez ve hiçbir şey yazmaz; ilan azsa son fiyat kaydı, 14 günden eski veriye uyarı, veri yoksa açıkça söyler; hafıza listesinde aynı ürünün farklı yazımı birleşir, ürün başına silme ilanlara dokunmaz | test_y24_hafiza | evet (sayfa ve silme) |
| Başlığı "aksesuar"/"aksesuar seti" ile biten ilan aksesuar sayılır ("+ ekstra aksesuarlar", "full aksesuar", "aksesuarlı" sayılmaz); DJI dışa aktarımında Action 5 Pro önerisi aksesuar seti değil; skill'de yanlış biçimli dosya iz yerine kısa hata | test_y25_aksesuar | hayır |
| Doğruluk seti: Ekrem'in gerçek taramalarından 18 aramada öneri elle belirlenen doğru öneriyle aynı (2.6.1'de 13/18); hafıza yazan aramada hafızası doğrulanmış öneri, çok seçenekli mağaza ilanı hafızasız, başka marka ve farklı tek haneli model numarası elenir, objektif aramasında makine seti elenir ("28-70mm" yazımı aynı objektif) | test_dogruluk | hayır |
| Bağımsız doğruluk seti (13 arama, cevaplar motor çalıştırılmadan yazıldı): ilk ölçüm 13/13; ayrıntı docs/DOGRULUK.md | test_dogruluk | hayır |
| İki model karşılaştırması tek başına aramalarla aynı öneri, puan, medyan ve ilan sayısını verir; dosya yazmaz; az ilanda uyarır | test_y22_kiyas | evet (karşılaştırma kartı) |

## Telefonda doğrulanacaklar (2.0.0 denetimi, 2026-12-22)

Otomatik testleri geçen ama gerçek sitede ya da telefonda henüz denenmemiş maddeler. Telefon denemesinden gelen her hata regresyon testiyle ara sürüm olur.

1. Liste sayfaları 50'lik ve fiyata göre artan açılır
2. Site aynı sayfayı tekrar gösterirse "liste bitti" denmez; sayfalama hatası yazılır, durulur
3. Sitenin toplam ilan sayısı okunur; görülen tekil ilan bundan azsa öneri "kesin değil"
4. Site sıralamayı uygulamazsa erken durma kapanır, en çok 10 sayfa okunur
5. Elle gezerken kaydırınca yeni yüklenen ilanlar okunur
6. Üst sınırı öneriyi geçebilen ilanlar "olası birinci" listesindedir ve sırayla açılır
7. "Öneri kesin" yalnızca: sayfalama tam, görülen ≥ %90 site toplamı, okunmamış olası birinci yok
8. Doğrulama/403/429 görülünce otomatik gezme durur; 30 dk → 8 saat bekleme
9. Saatlik sınır (60 sayfa) isteğe bağlı, varsayılan kapalı; yavaş yanıtta aralık iki katına çıkar
10. Sıfır ürün önerinin hafıza/yapılandırmasıyla çelişmez (telefon/tablet)
11. Telefon: başka sürüm (Pro, Plus) ve başka hafıza elenir
12. Tablet: Ultra/FE ve aynı adlı telefon elenir; "Galaxy" yazmayan "Tab S10+" kalır; Wi-Fi/hücresel ayrı kıyaslanır
13. Dizüstü: RAM depolama sanılmaz; başka işlemci/seri elenir; kıyas aynı işlemci+RAM+depolamada
14. "Tarama denetimi" kartı her sonuçta; uyarı yoksa "Öneri kesin"
15. İlan kartında yapılandırma (işlemci, RAM, hafıza, bağlantı) görünür
16. Boş sonuç, Akakçe hatası ve sıfır yok durumunda metin var, boş kart yok
17. Otomatik yedek yazılır (boş sorguda hata vermez); tarayıcı kapanınca da alınır
18. Yalnızca marka araması ("dji"): tek genel öneri yok, modele göre liste; modele dokununca o modelin en iyisi
19. Okunmamış aday varsa "Adayları aç" düğmesi otomatik gezmeyi en güçlü adaydan başlatır
20. Ara'ya yeniden basınca CSV özetindeki istek ve ilan sayıları kaybolmaz; arama büyük/küçük harfe duyarsız
21. Arama geçmişinden tek arama ya da tümü silinir; kayıtlı ilanlar kalır
22. Günlük fiyat özeti saklanır; 7/30 günlük medyan eğilimi gösterilir, az ilanlı gün sayılmaz
23. Fiyatı düşürülmüş ilan kartında düşüş görünür; yedek fiyat geçmişini taşır
24. Önerilen ilan için teklif aralığı ve gerekçesi; "son fiyat" daraltır, uzun süre ve fiyat düşüşü genişletir; en ucuz benzerin %90'ının altına inmez
25. Favori ekle/çıkar; favoriden beri fiyat düşüşü; 2–3 ilan karşılaştırması aynı puanlamayla; yedek favorileri taşır
26. İzleme 6/12/24 saat ya da kapalı; en yeni ilanlar adresi; fark özeti (yeni, ucuzlayan, öneri) (bildirim ve hatırlatma)
27. Widget özeti: boşken uyarı, izlenen arama önce, son bakılan yedek, marka araması yazılmaz (widget görünümü)
28. Ayarlar sayfası verisi; fiyat eğilimi kayıtları silinir, ilanlar kalır; karşılama bir kez (sayfa ve karşılama)
29. Teşhis dosyası: sürüm, cihaz, sayaçlar, öz denetim, olaylar, hatalar; ilan başlığı/açıklaması/adresi, telefon, e-posta, HTML parçası yok; denetimden geçer (dosya oluşturma ve klasöre kaydetme)
30. Satıcıya sorulacaklar: ilanda yazan sorulmaz, kategoriye göre değişir, teklif sorusu aralığın alt ucuyla; mesaj kopyalanır, gönderilmez (kopyalama ve kart görünümü)
31. Teslim kontrol listesi kategoriye göre, işaretler saklanır; "Aldım" tasarrufu o günkü medyan ve sıfıra göre, alınan ilan önerilmez, yedekte taşınır (liste, Aldım penceresi, Aldıklarım)
32. Araç: yıl, km, Tramer, boya/değişen, ağır hasar ayrıştırılır; ağır hasar elenir, yüksek Tramer öneriden düşer, km düzeltmesi ±6; kıyas aynı yıl (gerçek sahibinden vasıta sayfası gerekli)
33. Aynı fotoğraf (farklı boyut adresi) farklı fiyatlı iki ilanda işaretlenir; mağazanın kendi ilanları ve yeniden açılan ilan sayılmaz; yer tutucu atılır; ek istek yok (gerçek sahibinden küçük resim adresleri)
34. 600 dp üstünde iki sütun ve seçili ilan paneli; döndürmede sayfa korunur; yazı ölçeğine uyum; 48 dp dokunma alanı; etiketsiz düğme ve giriş yok (Tab S10+ dikey/yatay, TalkBack, büyük yazı)
