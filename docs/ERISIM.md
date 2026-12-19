# Erişim tablosu

Son kontrol: 2026-12-19 (canlı deneme aşağıda). Skill her durumda şu sınırları uygular: robots.txt'e uyar, dürüst bir User-Agent kullanır, CAPTCHA ve bot korumasını aşmaz, giriş gerektiren sayfaya girmez, hız sınırı ve önbellek kullanır, satıcının kişisel verisini saklamaz.

| Site | Kullanım şartları (tek satır) | Giriş | Bot koruması | Skill'deki yol |
|---|---|---|---|---|
| sahibinden.com | Otomatik erişim, kullanıcı şikâyetlerine göre hesap kısıtlamasına yol açıyor; site fiyat geçmişi eklentisini de engelledi. | Arama için gerekmez | Güçlü | **Yalnızca kullanıcı girdisi** (kayıtlı sayfa veya yapıştırılan metin) |
| arabam.com | Bireysel üyelik sözleşmesi md. 6.2: ilanlara toplu ulaşma, kopyalama ve başka veri tabanına aktarma yasak. | Gerekmez | Bilinmiyor | **Yalnızca kullanıcı girdisi** |
| Facebook Marketplace | Giriş zorunlu. | **Gerekir** | Güçlü | **Yalnızca kullanıcı girdisi** |
| letgo | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. robots.txt `/arama?` yolunu yasaklıyor, `/items/q-...` yoluna izin veriyor. | Gerekmez | Var (doğrulama sayfası) | Otomatik (`/items/q-...`) + kullanıcı girdisi |
| Dolap | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Bilinmiyor | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |
| Gardrops | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Bilinmiyor | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |
| hepsiburada / n11 | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. | Gerekmez | Var | Otomatik (robots.txt'e bağlı) + kullanıcı girdisi |
| Getmobil (yenilenmiş telefon) | Şartlar bu ortamdan okunamadı; kullanıcı kontrol etmeli. robots.txt `/ara` ile başlayan yolları yasaklıyor. | Gerekmez | Görülmedi | Otomatik (marka/model kategori sayfası) + kullanıcı girdisi |

## Canlı deneme (2026-12-19, GitHub Actions sunucusundan)

`araclar/canli_deneme.py`, `canli-deneme` iş akışında skill'in kendi çekicisiyle çalıştı (robots.txt, 5 sn, önbellek, dürüst User-Agent, engelde yeniden deneme yok).

| Site | Sonuç | Okunan ilan |
|---|---|---|
| Getmobil | Çalışıyor. Kategori sayfasındaki JSON-LD ilan listesi okundu. | 12/12 geçerli (iPhone 13) |
| letgo | Arama sayfası yerine bot doğrulama sayfası ("Challenge Validation") döndü; aşılmadı. | 0 |
| Dolap | robots.txt isteğine HTTP 403; robots.txt okunamayınca çekim yapılmaz. | 0 |
| Gardrops | robots.txt isteğine HTTP 403. | 0 |
| hepsiburada | robots.txt isteğine HTTP 403. | 0 |
| n11 | robots.txt isteğine HTTP 403. | 0 |

Engeller büyük olasılıkla veri merkezi IP'lerine yönelik; ev bağlantısından sonuç farklı olabilir, bu ortamdan denenemedi. Engel olan sitelerde skill durur ve kayıtlı sayfa veya yapıştırılan metin ister; bu yol testlerle doğrulanmıştır.

## Notlar

- Bu tabloyu hazırlayan ortamın ağ ayarları bu sitelere doğrudan bağlantıya izin vermedi; robots.txt dosyaları buradan okunamadı. Skill her sitenin robots.txt dosyasını **çalışma anında** okur ve izin vermeyen yolu çekmez.
- "Otomatik": skill arama sayfasını bir kez kibarca ister. CAPTCHA, Cloudflare sayfası, 403 veya 429 görürse durur, tekrar denemez ve kullanıcıdan sayfayı tarayıcıdan kaydetmesini (Ctrl+S) ya da ilan metnini yapıştırmasını ister.
- "Yalnızca kullanıcı girdisi": kullanıcı ilanı kendi tarayıcısında açıp kaydeder veya metni kopyalar; skill o dosyayı/metni analiz eder.
- Hiçbir site için resmî, herkese açık ve ücretsiz bir ilan API'si veya RSS akışı bulunamadı.

## Kaynaklar

- arabam.com bireysel üyelik sözleşmesi: https://www.arabam.com/bireysel-uyelik-sozlesmesi
- sahibinden otomatik erişim kısıtlaması şikâyeti: https://www.sikayetvar.com/sahibinden/otomatik-erisim-uyarisi-nedeniyle-hesabim-kisitlandi
- sahibinden'in fiyat geçmişi eklentisini engellemesi: https://www.teknoblog.com/sahibinden-com-fiyat-gecmisini-gosteren-eklentiyi-engelliyor
