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

## Kullanım

Python 3.10+ yeterli, ek paket gerekmez.

```
python -m ikinciel kaynaklar
python -m ikinciel ara "galaxy s25+ 256gb" --kaynak letgo,dolap
python -m ikinciel ara --url "https://www.letgo.com/..."      # tarayıcıdaki arama adresi
python -m ikinciel ekle kayitli-sayfa.html --kaynak sahibinden
pbpaste | python -m ikinciel ekle --metin --kaynak arabam     # yapıştırılan metin, ilanlar '---' ile ayrılır
python -m ikinciel rapor "galaxy s25+ 256gb"                  # --json ile makine okunur çıktı
```

Testler: `python -m unittest discover -s tests -t .`

Claude skill olarak kullanmak için repoyu skill klasörüne kopyalayın; Claude `SKILL.md` dosyasını okuyarak komutları çalıştırır.

## Belgeler

- [Mimari](docs/MIMARI.md)
- [Kararlar](docs/KARARLAR.md)
- [Yol haritası](docs/YOL-HARITASI.md)
- [SKILL.md](SKILL.md)

## Lisans

MIT
