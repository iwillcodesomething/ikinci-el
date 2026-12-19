# Erişim tablosu

Son kontrol: 2026-12-17. Skill her durumda şu sınırları uygular: robots.txt'e uyar, dürüst bir User-Agent kullanır, CAPTCHA ve bot korumasını aşmaz, giriş gerektiren sayfaya girmez, hız sınırı ve önbellek kullanır, satıcının kişisel verisini saklamaz.

| Site | Kullanım şartları (tek satır) | Giriş | Bot koruması | Skill'deki yol |
|---|---|---|---|---|
| sahibinden.com | Otomatik erişim, kullanıcı şikâyetlerine göre hesap kısıtlamasına yol açıyor; site fiyat geçmişi eklentisini de engelledi. | Arama için gerekmez | Güçlü | **Yalnızca kullanıcı girdisi** (kayıtlı sayfa veya yapıştırılan metin) |
| arabam.com | Bireysel üyelik sözleşmesi md. 6.2: ilanlara toplu ulaşma, kopyalama ve başka veri tabanına aktarma yasak. | Gerekmez | Bilinmiyor | **Yalnızca kullanıcı girdisi** |
| Facebook Marketplace | Giriş zorunlu. | **Gerekir** | Güçlü | **Yalnızca kullanıcı girdisi** |
| letgo | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Bilinmiyor | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |
| Dolap | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Bilinmiyor | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |
| Gardrops | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Bilinmiyor | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |
| hepsiburada / n11 / Getmobil (yenilenmiş) | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Bilinmiyor | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |

## Notlar

- Bu tabloyu hazırlayan ortamın ağ ayarları bu sitelere doğrudan bağlantıya izin vermedi; robots.txt dosyaları buradan okunamadı. Skill her sitenin robots.txt dosyasını **çalışma anında** okur ve izin vermeyen yolu çekmez.
- "Otomatik": skill arama sayfasını bir kez kibarca ister. CAPTCHA, Cloudflare sayfası, 403 veya 429 görürse durur, tekrar denemez ve kullanıcıdan sayfayı tarayıcıdan kaydetmesini (Ctrl+S) ya da ilan metnini yapıştırmasını ister.
- "Yalnızca kullanıcı girdisi": kullanıcı ilanı kendi tarayıcısında açıp kaydeder veya metni kopyalar; skill o dosyayı/metni analiz eder.
- Hiçbir site için resmî, herkese açık ve ücretsiz bir ilan API'si veya RSS akışı bulunamadı.

## Kaynaklar

- arabam.com bireysel üyelik sözleşmesi: https://www.arabam.com/bireysel-uyelik-sozlesmesi
- sahibinden otomatik erişim kısıtlaması şikâyeti: https://www.sikayetvar.com/sahibinden/otomatik-erisim-uyarisi-nedeniyle-hesabim-kisitlandi
- sahibinden'in fiyat geçmişi eklentisini engellemesi: https://www.teknoblog.com/sahibinden-com-fiyat-gecmisini-gosteren-eklentiyi-engelliyor
