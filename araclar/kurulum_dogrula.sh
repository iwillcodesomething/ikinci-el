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
export HOME="$CALISMA/ev"   # varsayılan ~/.ikinciel dizini de temiz başlasın
mkdir -p "$HOME"
python -m ikinciel kaynaklar | tee /dev/stderr | grep -q "sahibinden"
python -m ikinciel ekle --metin --kaynak sahibinden < "$REPO/tests/fixtures/yapistirma.txt"
python -m ikinciel rapor "galaxy s25+ 256gb" | tee /dev/stderr | grep -q "Medyan"
python -m ikinciel rapor "galaxy s25+ 256gb" --json | python -c "import json,sys; d=json.load(sys.stdin); assert d['ilan_sayisi'] >= 5, d"
printf 'Galaxy S25+ 256GB\n18.500 TL\nKapora gönderin, kargo ile yollarım\n' | python -m ikinciel incele --metin --kaynak letgo | tee /dev/stderr | grep -q "Şüphe"
python -m ikinciel --eklenti-dizini ornekler kaynaklar | grep -q "ornekpazar"
test -f "$HOME/.ikinciel/ilanlar.db"
echo "KURULUM DOĞRULANDI: $(basename "$ZIP")"
