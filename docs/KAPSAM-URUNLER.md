# Ürün türleri kapsamı (K-48, K-53)

Ürün türü aranan kelimeden kendiliğinden bulunur (`ikinciel/kategori.py`). Her türde: model/sürüm eşleştirmesi,
aksesuar elemesi, artı/eksi kuralları, aynı yapılandırmadaki ilanlarla fiyat kıyası ve açıklama okununca kazanılabilecek
en yüksek artı (hiçbir iyi ilanı kaçırmama sınırı). "Benim için önemli" kriterleri türe göre değişir (`kriter.py`).

| Tür | Örnek arama | Kıyas grubu | Türe özel artı/eksi |
|---|---|---|---|
| Telefon | iphone 17 pro max, s24 ultra | depolama; kayıtlı / yurt dışı-kayıtsız ayrı | iCloud/hesap kilidi, ekran değişimi, Face ID, bilinmeyen parça, True Tone, pasaport kaydı, pil sağlığı, IMEI |
| Tablet | galaxy tab s10+, ipad air m2 | depolama + Wi-Fi/hücresel | telefonla aynı (hücresel tablette kayıt durumu), kalem/klavye |
| Dizüstü | macbook air m2, thinkpad t14 | işlemci + RAM + depolama (+ ekran kartı) | pil döngüsü, pil servis uyarısı, parça değişimi, menteşe/fan |
| Masaüstü | oyun bilgisayarı rtx 4060, mac mini m4 | ekran kartı + işlemci + RAM | parça değişimi, fan |
| Ekran kartı | rtx 4070, rx 7900 xt | VRAM; Ti / Super / XT ayrı model | madencilik, görüntü/fan arızası |
| İşlemci | ryzen 7 7800x3d, i7 13700k | — | eğik/kırık pin, tray |
| Fotoğraf makinesi | a7c, canon r6, x-t4 | gövde / kit lensli set / ek lensli set | deklanşör sayısı, ekstralar |
| Objektif | sony 85mm f1.8, sigma 24-70 | yuva (E, RF, Z, X …) | mantar, toz, odak/sabitleme sorunu, parasoley/kapak |
| Oyun konsolu | ps5, switch oled | depolama; Slim = aynı, Digital/Pro ayrı | ek kol, oyun, drift |
| Akıllı saat | galaxy watch 6, apple watch | depolama | pil sağlığı, ekran değişimi |
| Kulaklık / ses | airpods pro 2, wh-1000xm5, jbl flip 6 | — | tek taraf/eksik kulaklık, pil ömrü, şarj kutusu yok |
| Televizyon | lg oled c3, samsung 65 qled | inç + çözünürlük | panel değişimi, kumanda/ayak yok, duvar aparatı, ölü piksel/yanık |
| Monitör | dell 27 monitör | inç + Hz | televizyonla aynı |
| Ev aleti | dyson v15, roborock, kahve makinesi | — | eksik parça/aparat, batarya zayıf, kireç, aparatlar eksiksiz |
| Bisiklet / scooter | xiaomi scooter 4 pro, trek bisiklet | jant | kilometre, batarya, fren/vites, kaza, bakım |
| Mobilya | ikea koltuk, yemek masası | — | leke, yırtık/çökme, sigara/evcil hayvan olmayan ev |
| Koleksiyon / oyuncak | lego 42143, funko pop | — | eksik parça, eksiksiz set, talimat |
| Giyim / ayakkabı | nike air force 1 42, north face mont | beden / numara | etiketli, giyilmemiş, leke/yırtık/aşınma |

## Genel kurallarla çalışanlar

Tanınmayan her ürün (ör. "eski bir tablo", bir müzik aleti, bahçe aleti) genel kurallarla değerlendirilir: hasar,
garanti, fatura, kutu, durum, yaş, ekstralar, şüphe kuralları, aynı depolamadaki ilanlarla fiyat kıyası. Aranan şeyin
kendisi aksesuarsa ("iphone 15 kılıf") aksesuarlar elenmez ve cihaz kuralları uygulanmaz.

Araçlar (otomobil, motosiklet) kapsam dışıdır: sahibinden'in vasıta bölümü ayrı bir yapıdadır; genel kurallar çalışır ama
km, hasar kaydı, tramer gibi araç kuralları yoktur.
