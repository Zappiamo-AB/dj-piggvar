#!/usr/bin/env bash
# Paketerar Lambda-koden till build/lambda.zip (research R4).
# Innehåll: paketet djpiggvar, körberoenden (Jinja2, Pydantic, tzdata) för arm64 och de filer som
# Lambdan läser: content/, config/, data/ och templates/. boto3 finns redan i Lambdas körmiljö.
set -euo pipefail

ROT="$(cd "$(dirname "$0")/.." && pwd)"
BYGG="$ROT/build/lambda"
rm -rf "$BYGG" "$ROT/build/lambda.zip"
mkdir -p "$BYGG"

uv export --frozen --no-default-groups --no-emit-project --no-hashes --format requirements-txt > "$ROT/build/krav.txt"
uv pip install \
  --quiet \
  --target "$BYGG" \
  --python-platform aarch64-manylinux2014 \
  --python-version 3.13 \
  --only-binary :all: \
  -r "$ROT/build/krav.txt"

cp -R "$ROT/src/djpiggvar" "$BYGG/"
cp -R "$ROT/content" "$ROT/config" "$ROT/data" "$ROT/templates" "$BYGG/"
find "$BYGG" -name "__pycache__" -type d -prune -exec rm -rf {} +

(cd "$BYGG" && zip -qr "$ROT/build/lambda.zip" .)
echo "Skapade build/lambda.zip ($(du -h "$ROT/build/lambda.zip" | cut -f1))"
