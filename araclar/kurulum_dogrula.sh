#!/usr/bin/env bash
# Temiz ortamda kurulum doğrulaması: zip'i boş bir dizine açar ve README'deki
# komutları depo dışından, boş bir veritabanıyla baştan sona çalıştırır.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
ZIP="$(python "$REPO/araclar/paketle.py" "$(mktemp -d)")"
CALISMA="$(mktemp -d)"
cd "$CALISMA"
python -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall('.')" "$ZIP"
test -f ikinci-el/SKILL.md
test ! -e ikinci-el/tests
cd ikinci-el
# Varsayılan ~/.ikinciel dizini de temiz başlasın (Windows'ta Python USERPROFILE'a bakar).
EV="$(pwd -W 2>/dev/null || pwd)/ev"
mkdir -p "$EV"
export HOME="$EV" USERPROFILE="$EV"
kontrol() {  # kontrol "<aranan>" komut...
  local aranan="$1"; shift
  local cikti; cikti="$("$@")"
  printf '%s\n' "$cikti"
  grep -q "$aranan" <<<"$cikti" || { echo "BEKLENEN YOK: $aranan" >&2; exit 1; }
}
kontrol "sahibinden" python -m ikinciel kaynaklar
python -m ikinciel ekle --metin --kaynak sahibinden < "$REPO/tests/fixtures/yapistirma.txt"
kontrol "Medyan" python -m ikinciel rapor "galaxy s25+ 256gb"
python -m ikinciel rapor "galaxy s25+ 256gb" --json | python -c "import json,sys; d=json.load(sys.stdin); assert d['ilan_sayisi'] >= 5, d"
printf 'Galaxy S25+ 256GB\n18.500 TL\nKapora gönderin, kargo ile yollarım\n' > ilan.txt
kontrol "Şüphe" python -m ikinciel incele --kaynak letgo --metin < ilan.txt
kontrol "ornekpazar" python -m ikinciel --eklenti-dizini ornekler kaynaklar
(cd "$CALISMA" && kontrol "Medyan" python ikinci-el/calistir.py rapor "galaxy s25+ 256gb")
test -f "$EV/.ikinciel/ilanlar.db"
echo "KURULUM DOĞRULANDI: $(basename "$ZIP")"
