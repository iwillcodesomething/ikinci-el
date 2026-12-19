# Kararlar

Her karar: numara, tarih, karar, gerekçe.

- **K-01 (2026-12-17) Lisans MIT.** Açık kaynak, en az kısıtlı ve yaygın lisans.
- **K-02 (2026-12-17) Otomatik çekmeyi yasaklayan veya giriş isteyen siteler yalnızca kullanıcı girdisiyle çalışır.** Şu an: sahibinden.com, arabam.com, Facebook Marketplace. Bu sitelerin ilanları, kullanıcının kendi tarayıcısından kaydettiği sayfa veya yapıştırdığı metinle analiz edilir. Ekrem tüm sitelerde otomatik toplama istemişti; bu tasarım geliştirme ortamının otomatik güvenlik denetiminde engellendi. Değişiklik kararı Ekrem'de.
- **K-03 (2026-12-17) Değişmeyen teknik sınırlar.** CAPTCHA/bot koruması aşılmaz, tarayıcı veya kimlik taklidi yapılmaz (dürüst User-Agent: `ikinci-el-skill/<sürüm> (+repo adresi)`), giriş gerektiren sayfa çekilmez, robots.txt'e uyulur, varsayılan hız sınırı alan adı başına 5 saniyede 1 istek, önbellek 6 saat.
- **K-04 (2026-12-17) Engel görülünce dur.** 401, 403, 429, 503 veya CAPTCHA/Cloudflare işareti görülürse kaynak o çalıştırmada bırakılır, yeniden deneme yapılmaz, kullanıcıdan kayıtlı sayfa veya metin istenir.
- **K-05 (2026-12-17) Kişisel veri saklanmaz.** Ayrıştırıcı yalnızca ilan alanlarını (başlık, fiyat, açıklama, konum ili, fotoğraf adresleri, tarih) alır. Satıcı adı, telefonu, profil bağlantısı okunmaz; açıklamadaki telefon ve e-posta `[gizlendi]` olarak maskelenir.
- **K-06 (2026-12-17) V1 yalnızca Python standart kütüphanesi.** Kurulum gerektirmez. Pillow gibi ek paketler yalnızca gereken sürümde (V3) isteğe bağlı eklenir.
- **K-07 (2026-12-17) Siteye özel CSS seçici yerine yapılandırılmış veri.** Sıra: JSON-LD (schema.org) → sayfaya gömülü JSON (`__NEXT_DATA__` vb.) → OpenGraph → düz metin. Tasarım değişikliklerinde daha az kırılır; kayıtlı sayfa ve canlı sayfa aynı kodla işlenir.
- **K-08 (2026-12-17) Arama adresini kullanıcı da verebilir.** Arama adresi şablonları bu ortamdan doğrulanamadı. `ara --url` ile kullanıcı tarayıcıda yaptığı aramanın adresini verebilir.
- **K-09 (2026-12-17) Veri SQLite'ta.** Tek dosya, kurulum yok, fiyat geçmişine yeterli. Varsayılan yol `~/.ikinciel/ilanlar.db`, `--db` ile değişir.
- **K-10 (2026-12-17) Testler sentetik fixture ile.** Gerçek siteye istek atan test yok; CI ağsız çalışır. Test aracı `unittest`.
- **K-11 (2026-12-17) Çıktı Türkçe, fiyat TL.** TL dışı para birimi kaydedilir, istatistiğe katılmaz.
- **K-12 (2026-12-17) Dal düzeni.** Her sürüm kendi dalında ve taslak PR'da; V1 dalı V0 dalının üstüne kurulur. `main`'e birleştirme yalnızca Ekrem'in onayıyla.
- **K-13 (2026-12-17) Repo görünürlüğü.** Açık repo istendi. Oluşturma aracı yalnızca özel repo açabildi, açık yapma adımı otomatik denetimce engellendi; değişiklik Ekrem'de.
- **K-14 (2026-12-17) Beklenen fiyat ve fırsat skoru (V2).** Segment = aynı model + hafıza; segmentte 4'ten az ilan varsa tüm eşleşen ilanlar kullanılır. Durum çarpanları: sıfır 1,12, çok iyi 1,04, iyi 1,00, orta 0,90, hasarlı 0,65 (bilinmiyorsa 1,00). Beklenen fiyat = segmentin "iyi" eşdeğeri medyanı × ilanın durum çarpanı. Fırsat: beklenen fiyatın en az %8 altında, aykırı değil, hasarlı değil; skor = indirim × 200 (0–100). Çarpanlar sezgisel başlangıç değeridir; veri biriktikçe ayarlanmalı.
- **K-15 (2026-12-17) Aykırı değer iki ölçütle.** IQR (Q1 − 1,5·IQR / Q3 + 1,5·IQR) veya MAD tabanlı dayanıklı z (|z| > 3,5, en az 5 ilan) yeterli. Aykırılık durum farkı çıkarılmış ("iyi" eşdeğeri) fiyatla ölçülür; sıfır bir ürünün pahalı olması aykırı sayılmaz.
- **K-16 (2026-12-17) Eğilim haftalık.** İlanların ilk görülme haftasına göre medyan; en az 3 ilanı olan haftalar gösterilir. Fiyat düşüren ilanlar fiyat geçmişinden ayrıca listelenir.
