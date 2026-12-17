# Eklenti yazma

Yeni bir ilan sitesi tek bir `.py` dosyasıyla eklenir. Örnek: [ornekler/eklenti_ornegi.py](../ornekler/eklenti_ornegi.py).

## Dosyanın içeriği

```python
from ikinciel.kaynaklar import Kaynak, OTOMATIK, KULLANICI

KAYNAK = Kaynak(
    ad="sitem",                          # kısa, benzersiz ad
    alan_adlari=("sitem.com",),          # en az bir alan adı
    erisim=OTOMATIK,                     # veya KULLANICI (yalnızca kayıtlı sayfa / metin)
    arama_sablonu="https://sitem.com/ara?q={q}",   # {q} zorunlu; yoksa None
    not_="Kullanım şartları hakkında tek satırlık not",
)

def ayristir(html, url):                 # isteğe bağlı
    return [{"baslik": ..., "fiyat_ham": ..., "para_birimi": "TRY", "aciklama": "",
             "url": ..., "gorseller": [], "durum_ham": "", "konum": None}]
```

`ayristir` yoksa veya boş liste dönerse genel ayrıştırıcı (JSON-LD → gömülü JSON → OpenGraph → düz metin) kullanılır.

## Kurallar

- Eklenti ağ isteği yapmaz. İstekleri her zaman skill'in çekicisi yapar: robots.txt, 5 saniyelik hız sınırı, önbellek, CAPTCHA/bot korumasında durma.
- Satıcı adı, telefonu veya profil bağlantısı döndürülmez. Açıklamadaki telefon ve e-posta skill tarafından yine de maskelenir.
- Yerleşik bir kaynağın adı veya alan adı kullanılamaz; böylece sahibinden, arabam ve Facebook eklentiyle otomatik toplamaya çevrilemez.
- Hatalı eklenti atlanır, skill çalışmaya devam eder.

## Yükleme ve deneme

Eklentiler yalnızca açıkça verilen dizinden yüklenir:

```
python -m ikinciel --eklenti-dizini ~/ikinciel-eklentileri kaynaklar
python -m ikinciel --eklenti-dizini ~/ikinciel-eklentileri kaynak-test kayitli-sayfa.html --kaynak sitem
```

`IKINCIEL_EKLENTI_DIZINI` ortam değişkeni de kullanılabilir. `kaynak-test`, kayıtlı bir sayfadan kaç geçerli ilan okunduğunu ve hangi alanların ne oranda dolduğunu gösterir; site tasarımı değiştiğinde ilk bakılacak yer burasıdır. `_` ile başlayan dosyalar yüklenmez.
