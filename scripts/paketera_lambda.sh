#!/usr/bin/env bash
# Paketerar Lambda-koden till build/lambda.zip (research R4).
# Innehåll: paketet djpiggvar, körberoenden (Jinja2, Pydantic, tzdata) för arm64 och de filer som
# Lambdan läser: content/, config/, data/ och templates/. boto3 finns redan i Lambdas körmiljö.
# Paketet får förkompilerade .pyc för Python 3.13, Lambdans körmiljö, så att Python inte kompilerar
# vid varje kall start (/var/task är skrivskyddad, T186). Tolken väljs uttryckligen med
# `uv run --python 3.13`, så att det blir 3.13 också i CI. Filerna är hash-baserade utan kontroll
# (PEP 552), så att tidsstämplarna i zip-filen inte spelar roll. Sökvägarna i felspåren blir
# /var/task/…, där Lambdan packar upp koden.
set -euo pipefail

ROT="$(cd "$(dirname "$0")/.." && pwd)"
BYGG="$ROT/build/lambda"
rm -rf "$BYGG" "$ROT/build/lambda.zip"
mkdir -p "$BYGG"

# Kravfilen behåller hasharna från uv.lock, och --require-hashes gör att uv pip install nekar
# ett paket som saknar hash eller har en annan än den låsta (T313, research R46 punkt 2).
uv export --frozen --no-default-groups --no-emit-project --format requirements-txt > "$ROT/build/krav.txt"
uv pip install \
  --quiet \
  --require-hashes \
  --target "$BYGG" \
  --python-platform aarch64-manylinux2014 \
  --python-version 3.13 \
  --only-binary :all: \
  -r "$ROT/build/krav.txt"

cp -R "$ROT/src/djpiggvar" "$BYGG/"
cp -R "$ROT/content" "$ROT/config" "$ROT/data" "$ROT/templates" "$BYGG/"
find "$BYGG" -name "__pycache__" -type d -prune -exec rm -rf {} +
uv run --no-project --python 3.13 python -m compileall -q --invalidation-mode unchecked-hash -d /var/task "$BYGG"

(cd "$BYGG" && zip -qr "$ROT/build/lambda.zip" .)
echo "Skapade build/lambda.zip ($(du -h "$ROT/build/lambda.zip" | cut -f1))"
