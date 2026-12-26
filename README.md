# ikinci-el

Türkiye'deki ikinci el ilan pazarlarındaki ilanları toplayan, karşılaştıran ve inceleyen bir Claude skill'i. Ücretli API'ye bağlı değildir; yerel Python betikleriyle çalışır.

## Ne yapar

- İlanları toplar: izin verilen kaynaklardan kibar çekiciyle, diğerlerinden kullanıcının kaydettiği sayfa veya yapıştırdığı metinle.
- Normalleştirir: marka, model, hafıza, durum, fiyat (TL), araçlar için yıl ve km.
- SQLite'ta saklar ve fiyat geçmişini tutar.
- Türkçe rapor üretir: fiyat aralığı (medyan, çeyrekler), duruma göre fırsat skoru, aykırı fiyatlar, fiyat düşürenler, haftalık eğilim.
- Şüphe işaretlerini bulur: piyasanın çok altı fiyat, kapora/önce ödeme gibi kalıplar, başlık–açıklama çelişkisi, kopya veya stok fotoğraf.

## Kaynaklar ve kullanım şartları

| Site | Yol | Not |
|---|---|---|
| sahibinden.com | Yalnızca kullanıcı girdisi | Otomatik erişim hesap kısıtlamasına yol açıyor, bot koruması güçlü. |
| arabam.com | Yalnızca kullanıcı girdisi | Üyelik sözleşmesi md. 6.2 toplu ulaşma ve kopyalamayı yasaklıyor. |
| Facebook Marketplace | Yalnızca kullanıcı girdisi | Giriş zorunlu. |
| letgo | Otomatik + kullanıcı girdisi | Canlı denemede bot doğrulaması çıktı; çoğunlukla kayıtlı sayfa gerekir. |
| Getmobil | Otomatik + kullanıcı girdisi | Canlı denemede çalıştı (yenilenmiş telefon, marka/model sayfası). |
| Dolap, Gardrops, hepsiburada, n11 | Otomatik + kullanıcı girdisi | Canlı denemede robots.txt'e erişim reddedildi; çoğunlukla kayıtlı sayfa gerekir. |

Ayrıntı ve kaynaklar: [docs/ERISIM.md](docs/ERISIM.md).

Skill her durumda robots.txt'e uyar, dürüst bir User-Agent kullanır, CAPTCHA ve bot korumasını aşmaz, giriş gerektiren sayfaya girmez, alan adı başına 5 saniyede bir istekle sınırlıdır ve satıcıların kişisel verisini saklamaz.

## Kurulum

1. [Releases](https://github.com/iwillcodesomething/ikinci-el/releases/latest) sayfasından `ikinci-el-skill-<sürüm>.zip` dosyasını indirin (aynı sayfada Android uygulaması `ikinci-el.apk` de var).
2. Claude'da Settings → Capabilities → Skills bölümünden zip'i yükleyin; ya da zip'i açıp `ikinci-el` klasörünü skill klasörünüze (ör. `~/.claude/skills/`) kopyalayın.
3. Komutları `ikinci-el` klasörünün içinde `python3 -m ikinciel ...` ile ya da her yerden `python3 <klasör>/calistir.py ...` ile çalıştırın. Python 3.10+ yeterli, ek paket gerekmez (fotoğraf karşılaştırması için isteğe bağlı: `pip install pillow`).

## Android uygulaması

Galaxy S25+ gibi Android 10+ telefonlarda çalışır; analiz motoru skill'le aynıdır, dış API kullanmaz.

- İndir: [ikinci-el.apk](https://github.com/iwillcodesomething/ikinci-el/releases/latest/download/ikinci-el.apk) (her zaman son kararlı sürüm; telefonda açın, bilinmeyen kaynaklara izin verin; eski sürümün üzerine aynı imzayla kurulur).
- Geliştirme önizlemesi: [ikinci-el.apk (önizleme)](https://github.com/iwillcodesomething/ikinci-el/releases/download/uygulama-onizleme/ikinci-el.apk). Ana dal ve v* dallarındaki her değişiklikte yeniden derlenir; denenmemiş özellikler içerebilir.
- **Ara:** ürünü yazın (ör. "Galaxy Tab S10+"). Getmobil arka planda taranır; sahibinden ve letgo düğmeleri aramayı uygulama içi tarayıcıda açar. Açtığınız sonuç ve ilan sayfaları kendiliğinden okunur.
- **En iyi teklif:** her ilan gerekçeli artı/eksi puan alır (hasar, garanti, fatura, kutu, pil, fiyatın ortalamaya göre yeri, şüphe). En üstte önerilen ilan, altında en ucuz kusursuz ilan, fiyat dağılımı ve puan sıralaması. Ağırlıklar: [KARARLAR K-31](docs/KARARLAR.md).
- **Otomatik gez (isteğe bağlı, kapalı başlar):** açarsanız tarayıcı sonuç sayfalarını ve en güçlü adayların ilan sayfalarını kendisi açar; hızı siz seçersiniz (10, 6 veya 4 sn aralık; son seçim hatırlanır); uygulamadan çıksanız da bildirimle arka planda sürer, bildirimden durdurulur; doğrulama çıkınca durur ve bildirim gönderir. Saatlik sınır isteğe bağlıdır. Site bunu kural dışı sayabilir, risk kullanıcıdadır (K-34).
- **Öneri kartı:** puan dökümü, önerilen teklif aralığı (pazarlık), güven satırı (mağaza, fatura, kapora gibi işaretler), fiyat düşüşü.
- **Fiyat eğilimi ve sıfırla karşılaştırma:** son 7/30 günde medyanın ve en iyi sıfır fiyatın değişimi, daha yeni nesil satışta mı.
- **Favoriler ve karşılaştırma:** 2–3 ilanı tek tabloda karşılaştırma.
- **Aramayı izle:** 6/12/24 saatte bir hatırlatma; dokununca en yeni ilanlar okunur ve yeni/ucuzlayan ilanlar özetlenir. Arka planda sayfa açılmaz.
- **Ana ekran widget'ı:** izlenen aramanın önerisi ve eğilimi.
- **Satıcıya sorulacaklar:** ilanda yazmayan bilgiler için hazır mesaj; kopyalanır, uygulama göndermez.
- **Teslim listesi ve "Aldım":** alırken bakılacaklar; ödenen fiyatla tasarruf hesabı.
- **Araçlar:** yıl, km, Tramer, boya/değişen; ağır hasar kayıtlı ilan önerilmez.
- **Tablet:** geniş ekranda iki sütun; yazı boyutu ve TalkBack desteği.
- **Ne kadara satarım:** kendi ürününüz için satış fiyatı önerisi ve ilan metni taslağı.
- **Canlı izleme:** "Aramayı izle" kartında Başlat: en yeni ilanlar seçtiğiniz aralıkla (en az 5 dk) yeniden okunur, medyanın altında yeni ilan çıkınca bildirim gelir; süre dolunca durur.
- **Bu fiyat iyi mi?:** bir yerde gördüğünüz fiyatı, telefonun daha önce okuduğu ilanlara göre ağa gitmeden değerlendirir; telefonun hatırladığı ürünlerin son fiyatları tek sayfada.
- **İki modeli karşılaştırma:** "A mı B mi" kararı için en iyi teklifler ve medyanlar yan yana.
- **Teşhis dosyası:** Ayarlar → Sorun bildirimi. Sürüm, cihaz, sayaçlar ve hatalar; ilan metni ve satıcı bilgisi yazılmaz.
- **Ayarlar ve Yardım:** sayfanın altındaki bağlantılardan. Değişiklik günlüğü: docs/DEGISIKLIK-GUNLUGU.md. Yol haritası: docs/YOL-HARITASI-UYGULAMA.md.
- **Paylaş:** sahibinden/letgo uygulamasında Paylaş → İkinci El; ilan eklenir ve sıralamadaki yeri gösterilir.
- Satıcı adı, telefonu ve profil bilgisi kaydedilmez; bot koruması aşılmaz.

## Kullanım

```
python3 -m ikinciel kaynaklar
python3 -m ikinciel ara "galaxy s25+ 256gb" --kaynak letgo,dolap
python3 -m ikinciel ara --url "https://www.letgo.com/..."      # tarayıcıdaki arama adresi
python3 -m ikinciel ekle kayitli-sayfa.html --kaynak sahibinden
pbpaste | python3 -m ikinciel ekle --metin --kaynak arabam     # yapıştırılan metin, ilanlar '---' ile ayrılır
python3 -m ikinciel rapor "galaxy s25+ 256gb"                  # --json ile makine okunur çıktı
python3 -m ikinciel incele ilan.html                            # "bu ilan değer mi?" + şüphe işaretleri
python3 -m ikinciel foto <ilan_id> foto1.jpg foto2.jpg          # kopya foto tespiti için (Pillow gerekir)
python3 -m ikinciel --eklenti-dizini ornekler kaynak-test sayfa.html --kaynak ornekpazar   # eklenti / kaynak sağlığı
```

Testler: `python -m unittest discover -s tests -t .`

Claude skill olarak kullanmak için repoyu skill klasörüne kopyalayın; Claude `SKILL.md` dosyasını okuyarak komutları çalıştırır.

Yeni site eklemek için kod değiştirmeye gerek yok; tek dosyalık eklenti yeterli: [docs/EKLENTI.md](docs/EKLENTI.md).

## Sorun giderme

- **`ENGEL: ... bağlanılamadı`**: bu ortamda internet yok ya da site bağlantıyı kabul etmiyor. İlan metnini `ekle --metin` ile verin.
- **`ENGEL: ... robots.txt` veya `CAPTCHA`**: site otomatik isteği reddetti; skill bunu aşmaz. Sayfayı tarayıcıdan kaydedip (Ctrl+S, "yalnızca HTML") `ekle sayfa.html` ile verin.
- **`Eşleşen ilan yok`**: önce `ara` veya `ekle` ile ilan toplayın; sorgudaki kelimeler ilan başlığında geçmeli.
- **`python` bulunamadı**: `python3` kullanın.

## Belgeler

- [Mimari](docs/MIMARI.md)
- [Kararlar](docs/KARARLAR.md)
- [Yol haritası](docs/YOL-HARITASI.md)
- [SKILL.md](SKILL.md)

## Lisans

MIT
