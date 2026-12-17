# ikinci-el

Türkiye'deki ikinci el ilan pazarlarındaki ilanları toplayan, karşılaştıran ve inceleyen bir Claude skill'i. Ücretli API'ye bağlı değildir; yerel Python betikleriyle çalışır.

## Ne yapar

- İlanları toplar: izin verilen kaynaklardan kibar çekiciyle, diğerlerinden kullanıcının kaydettiği sayfa veya yapıştırdığı metinle.
- Normalleştirir: marka, model, hafıza, durum, fiyat (TL), araçlar için yıl ve km.
- SQLite'ta saklar ve fiyat geçmişini tutar.
- Türkçe rapor üretir: fiyat aralığı (medyan, çeyrekler), fırsat ilanları, piyasanın çok altındaki şüpheli fiyatlar.

## Kaynaklar ve kullanım şartları

| Site | Yol | Not |
|---|---|---|
| sahibinden.com | Yalnızca kullanıcı girdisi | Otomatik erişim hesap kısıtlamasına yol açıyor, bot koruması güçlü. |
| arabam.com | Yalnızca kullanıcı girdisi | Üyelik sözleşmesi md. 6.2 toplu ulaşma ve kopyalamayı yasaklıyor. |
| Facebook Marketplace | Yalnızca kullanıcı girdisi | Giriş zorunlu. |
| letgo | Otomatik + kullanıcı girdisi | Şartları kullanıcı kontrol etmeli. |
| Dolap | Otomatik + kullanıcı girdisi | Şartları kullanıcı kontrol etmeli. |
| Gardrops | Otomatik + kullanıcı girdisi | Şartları kullanıcı kontrol etmeli. |
| hepsiburada, n11, Getmobil | Otomatik + kullanıcı girdisi | Şartları kullanıcı kontrol etmeli. |

Ayrıntı ve kaynaklar: [docs/ERISIM.md](docs/ERISIM.md).

Skill her durumda robots.txt'e uyar, dürüst bir User-Agent kullanır, CAPTCHA ve bot korumasını aşmaz, giriş gerektiren sayfaya girmez, alan adı başına 5 saniyede bir istekle sınırlıdır ve satıcıların kişisel verisini saklamaz.

## Belgeler

- [Mimari](docs/MIMARI.md)
- [Kararlar](docs/KARARLAR.md)
- [Yol haritası](docs/YOL-HARITASI.md)
- [SKILL.md](SKILL.md)

## Lisans

MIT
