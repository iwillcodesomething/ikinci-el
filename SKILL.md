---
name: ikinci-el
description: Türkiye ikinci el ilan pazarlarındaki (letgo, Dolap, Gardrops, hepsiburada, n11, Getmobil; sahibinden, arabam ve Facebook Marketplace için kullanıcının kaydettiği sayfa veya yapıştırdığı metin) ilanları toplar, normalleştirir, SQLite'ta saklar ve Türkçe fiyat/fırsat/şüphe raporu üretir. "X için en uygun fiyat", "bu ilan değer mi", "şüpheli ilan var mı" gibi isteklerde kullan.
---

# ikinci-el

## Ne zaman kullanılır

- "S25+ için en uygun fiyat ne?", "bu ilan değer mi?", "şüpheli ilan var mı?", "iPhone 13 piyasası ne durumda?"

## Sınırlar (her durumda)

- CAPTCHA, Cloudflare veya başka bot korumasını aşma; kimlik/tarayıcı taklidi yapma; giriş gerektiren sayfa çekme.
- Engel mesajı gelirse yeniden deneme yapma. Kullanıcıdan sayfayı tarayıcıda açıp kaydetmesini (Ctrl+S, "Web sayfası, yalnızca HTML") veya ilan metnini yapıştırmasını iste.
- Satıcı adı, telefonu veya profil bağlantısını rapora yazma.
- sahibinden.com, arabam.com ve Facebook Marketplace yalnızca kullanıcının verdiği dosya veya metinle çalışır (bkz. docs/ERISIM.md).

## Hangi site gerçekten çalışır (canlı deneme 2026-12-19)

- Otomatik toplama yalnızca **Getmobil**'de çalıştı (yenilenmiş telefon; sorguda marka ve model olmalı, ör. "iphone 13 128gb").
- letgo, Dolap, Gardrops, hepsiburada, n11 isteği reddetti; `ara` bunları varsayılan olarak atlar. sahibinden, arabam, Facebook tasarım gereği otomatik değildir.
- Bu yüzden çoğu istekte en hızlı yol: kullanıcıdan ilan metnini (başlık, fiyat, açıklama) yapıştırmasını veya sayfayı kaydetmesini istemek.
- `bağlanılamadı` mesajı ortamda internet olmadığını gösterir (ör. kod çalıştırma alanı ağa kapalı); o zaman da metin iste, yeniden deneme.

## Akış

`$SKILL` bu SKILL.md dosyasının bulunduğu klasördür; komutları her yerden `python3 $SKILL/calistir.py ...` biçiminde çalıştır (`python3` yoksa `python`). Python 3.10+ yeterli; ek paket gerekmez. Veritabanı varsayılan olarak `~/.ikinciel/ilanlar.db`; değiştirmek için komuttan önce `--db yol` ver.

1. Toplama
   - Otomatik kaynak: `python3 $SKILL/calistir.py ara "galaxy s25+" --kaynak letgo,dolap`
   - Kullanıcı tarayıcıdaki arama adresini verdiyse: `python3 $SKILL/calistir.py ara --url "<adres>"`
   - Kayıtlı sayfa veya metin: `python3 $SKILL/calistir.py ekle dosya.html --kaynak sahibinden` ya da metni `--metin` ile stdin'den ver. Birden çok ilan metni `---` satırıyla ayrılır.
2. En iyi teklif: `python3 $SKILL/calistir.py en-iyi "galaxy tab s10+"` Android uygulamasıyla aynı hesabı yapar: her ilana gerekçeli artı/eksi puan, önerilen ilan, önerilen teklif aralığı (pazarlık payı), güven seviyesi, fiyat eğilimi, yeni nesil notu ve öz denetim uyarıları. Sıfır fiyatla kıyas için `--sifir` ekle (Akakçe, robots.txt'ye uyar, en çok 4 istek). JSON için `--json` (uygulamanın bütün paketi için `--json --tam`). Fiyat özeti için: `python3 $SKILL/calistir.py rapor "galaxy s25+"`.
   - Eğilim: `egilim "<arama>"`. Fiyat hafızası her `en-iyi` çalışmasında günlük kaydedilir; eğilim birkaç gün sonra çıkar.
   - Favori: `favori <ilan_id>` ekler/çıkarır, `favori` listeler. Karşılaştırma: `karsilastir "<arama>" <id1> <id2> [id3]`.
   - İzleme: `izle "<arama>" --saat 12` kaydeder ve en yeni ilanlar adresini verir; sayfalar arka planda çekilmez. Kullanıcı yeni sayfayı kaydedip `ekle` ile verince `izle "<arama>"` son kontrolden beri yeni ve ucuzlayan ilanları yazar.
   - "X TL iyi mi?" sorusunda (ilan metni yok, yalnızca ürün ve fiyat): `fiyat-sor "<arama>" <fiyat>` ağa gitmeden kayıtlı ilanlara göre medyan farkı ve kaç ilanın daha ucuz olduğunu yazar. Bilinen ürünler ve son fiyatları: `hafiza`.
   - "Bu ilan değer mi?" sorusunda: `python3 $SKILL/calistir.py incele ilan.html` veya metni `incele --metin` ile ver. Önce aynı model için `ara`/`ekle` ile ilan toplanmışsa karşılaştırma daha güvenilir olur.
   - Kullanıcı ilan fotoğraflarını dosya olarak verdiyse: `python3 $SKILL/calistir.py foto <ilan_id> foto1.jpg ...` (Pillow gerekir; yoksa bu adımı atla).
   - Getmobil yalnızca telefonlarda çalışır (marka ve model sorguda olmalı, ör. "iphone 13"). letgo, Dolap, Gardrops, hepsiburada ve n11 çoğu zaman engel döndürür; o zaman doğrudan kayıtlı sayfa veya metin iste.
   - `ara` çıktısında `ENGEL` görürsen o kaynağı yeniden deneme; kullanıcıdan sayfayı kaydetmesini veya metni yapıştırmasını iste.
3. Kullanıcıya kısa Türkçe özet ver: önerilen ilan ve teklif aralığı, güven seviyesi ve nedenleri, fiyat aralığı (medyan, çeyrekler), öne çıkan fırsatlar (beklenen fiyat ve indirim yüzdesiyle), piyasanın çok altındaki fiyatlar, fiyat düşürenler, hangi kaynakların okunamadığı. Fırsat skoru ve şüphe skoru tahmindir; kesin hüküm gibi sunma, şüphe gerekçelerini aynen aktar.

## Kaynak listesi ve eklentiler

`python3 $SKILL/calistir.py kaynaklar` her kaynağın erişim yolunu gösterir. Kullanıcının eklenti dizini varsa komutlardan önce `--eklenti-dizini <dizin>` ver. Bir kaynaktan ilan okunamıyorsa kayıtlı sayfayla `python3 $SKILL/calistir.py kaynak-test sayfa.html --kaynak <ad>` çalıştır ve sonucu kullanıcıya bildir. Yeni site eklemek: docs/EKLENTI.md. Kullanıcı istemedikçe eklenti dosyası yazma veya yükleme.
