# Tasarım: tüm iyi ilanları bulmak, engel yememek (K-38, K-39)

## Sorun
2026-12-20'de sahibinden'de "A7C" aramasında 83 ilan vardı. Eski otomatik gezme bütün liste sayfalarını (20'lik) ve **her ilanın** detay sayfasını açıyordu. Bu yaklaşık 5 liste ve 83 detay, yani 88 istek demek. Site doğrulama sayfası gösterdi ve engelledi.

İki hedef birlikte:
1. **Kapsam:** en iyi teklifi sunan hiçbir ilan kaçmasın.
2. **Yük:** siteye olabildiğince az istek gitsin. Tespit atlatma yok.

## Gözlem
- En iyi teklif, fiyat ekseninde ucuz uçta durur. Fiyat puanın en güçlü bileşenidir (K-31).
- Medyanı hesaplamak için detay sayfası gerekmez; liste sayfasındaki fiyatlar yeter.
- Detay sayfası yalnızca puanı ±30 kadar oynatır (garanti, fatura, hasar…). Puanı bu kadar oynasa bile birinci olamayacak ilanın detayını açmak boşa istektir.

## Yöntem
1. **Doğru arama alanı.** Sorgu sahibinden'de `pagingSize=50&sorting=price_asc` ile açılır. Yerel hafızada en az 8 uygun fiyat varsa `price_min` (medyanın %30'u) da eklenir; aksesuarlar baştan gelmez. Eşleşme model eşanlamlılarını tanır ("A 7 C", "Alpha 7C", "ILCE-7C"). Bunun için ayrı sorgu atılmaz.
2. **Önce liste.** Liste sayfaları sırayla okunur. Sonraki sayfa bağlantısı yoksa sayfalama `pagingOffset` ile ilerletilir. Yeni ilan çıkmayan sayfada durulur.
3. **Erken durma (sınır hesabı).** Bir sayfanın en ucuz ilanı medyanın %15 üstündeyse, o fiyattaki bir ilanın ulaşabileceği en yüksek puan hesaplanır: fiyat puanı + 30 detay artısı. Bu puan mevcut önerinin altındaysa sonraki sayfalar okunmaz. Artan sıralamada sonraki sayfalar daha pahalı olduğu için onlar da birinci olamaz.
4. **Detay yalnızca adaylara.** Listeler bitince açıklaması okunmamış en iyi 10 uygun aday açılır. 24 saat içinde açılmış sayfa yeniden açılmaz.
5. **Geri çekilme.** Ayrıntılar K-38'de: yavaş yanıt, 403/429 ve doğrulama sayfasında tepki; artan bekleme; saatlik 60 sayfa sınırı isteğe bağlı, varsayılan kapalı (K-57).
6. **Ölçüm.** Dışa aktarımdaki `tarama` alanı liste/detay istek sayısını, okunan ilan sayısını ve durma nedenini yazar.

## A7C üzerinde karşılaştırma (tahmin)
| | Eski | Yeni |
|---|---|---|
| Liste isteği | ~5 (20'lik) | 2 (50'lik) |
| Detay isteği | 83 (her ilan) | en çok 10 |
| Toplam | ~88 | ~12 |
| Gereksiz sayfalar | monitör ayağı, cage vb. dahil | `price_min` ile dışarıda |

Sayılar tahmindir; gerçek sayı ilk yeni taramanın dışa aktarımında `tarama` alanında görünür.

## Sonraki adımlar (henüz yok)
- **Tazelik izleme:** kullanıcı açıkça açarsa, kayıtlı aramanın "en yeni" sıralı ilk sayfası belirli aralıklarla kontrol edilir. Yeni ilan potansiyel birinciyse bildirim gelir. Kendi oturumunda, saatlik bütçe içinde çalışır.
- **Kategori filtresi:** sahibinden kategori sayfası (ör. dijital fotoğraf makinesi) ile marka/model filtresi kullanılır. Başlığında model geçmeyen ilanlar da gelir. Kategori adresleri siteye özel olduğu için gerçek sayfa örneği gerekiyor.
- **Ek fiyat referansı:** robots.txt'in izin verdiği kaynaklardan (yenilenmiş cihaz satıcıları, fiyat karşılaştırma) GitHub Actions'ta periyodik model fiyat özeti üretilir ve repoda statik JSON olarak yayınlanır. Sunucu ya da API yok. Sıfır fiyat × değer kaybı eğrisi yedek tahmin olur. Bu, sahibinden'den sonra gelir; hangi kaynakların izin verdiği canlı denemeyle doğrulanacak.

## Kapsam dışı
IP değiştirme, tarayıcı kimliği veya parmak izi gizleme, insan taklidi tıklama/kaydırma, doğrulamayı otomatik geçme.
