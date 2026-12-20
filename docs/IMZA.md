# Kalıcı APK imzası (bir kez yapılır)

Amaç: her yeni APK eskisinin üstüne kurulsun, kaldır-kur ve veri kaybı olmasın (K-30). Anahtar depoya konmaz; yalnızca GitHub'ın gizli değişkenlerinde durur.

## 1. Anahtarı üretin (Mac, Terminal)

`PAROLA` yerine kendi belirlediğiniz bir parola yazın (en az 6 karakter, boşluksuz).

```
cd ~/Desktop
openssl req -x509 -newkey rsa:4096 -sha256 -days 10000 -nodes -keyout ikinciel.key -out ikinciel.crt -subj "/CN=ikinci-el"
openssl pkcs12 -export -inkey ikinciel.key -in ikinciel.crt -name ikinciel -out ikinciel.p12 -passout pass:PAROLA
base64 -i ikinciel.p12 | pbcopy
```

Son satır anahtarı panoya kopyalar.

### Alternatif: Termux (telefonda)

Parolayı komut sorduğunda yazın; hiçbir yere kopyalamayın.

```
pkg install openjdk-17 gh
keytool -genkeypair -storetype PKCS12 -keystore ikinciel.p12 -alias ikinciel -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=ikinci-el"
gh auth login
base64 -w0 ikinciel.p12 | gh secret set IMZA_KEYSTORE_B64 -R iwillcodesomething/ikinci-el
gh secret set IMZA_PAROLASI -R iwillcodesomething/ikinci-el
gh secret set IMZA_TAKMA_ADI -R iwillcodesomething/ikinci-el --body ikinciel
```

PKCS12'de anahtar parolası depo parolasıyla aynıdır; derleme ikisi için de `IMZA_PAROLASI`'nı kullanır. Termux yolunda 2. adım gerekmez, `gh secret set` gizli değişkenleri kendisi ekler.

## 2. GitHub'a ekleyin

Depo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, üç kez:

| Ad | Değer |
|---|---|
| `IMZA_KEYSTORE_B64` | Panodaki metin (Cmd+V) |
| `IMZA_PAROLASI` | 1. adımdaki parola |
| `IMZA_TAKMA_ADI` | `ikinciel` |

## 3. Saklayın

`ikinciel.p12` dosyasını ve parolayı güvenli bir yerde yedekleyin (kaybolursa yeni anahtar gerekir ve bir kez daha kaldır-kur yapılır). `ikinciel.key` ve `ikinciel.crt` dosyalarını silebilirsiniz.

## 4. Geçiş (yalnızca bir kez)

1. Uygulamada en alttaki **Tüm kayıtları dışa aktar** ile JSON'u kaydedin (ör. Drive'a).
2. Eski uygulamayı kaldırın.
3. Yeni APK'yı kurun (önizleme sürüm notunda "İmza: sabit anahtar" yazmalı). Yeni derleme için haber verin, başlatılsın (PR main'e birleşince Actions → **android** → **Run workflow** ile kendiniz de başlatabilirsiniz).
4. **Yedeği içe aktar** ile JSON'u seçin.

Bundan sonraki APK'lar doğrudan güncelleme olarak kurulur.
