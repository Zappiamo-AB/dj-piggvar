#!/usr/bin/env bash
# Hämtar och sparar innehållsreserven, svaren från Sanity i det senast fungerande innehållet
# (T409, research R61 punkt 5). Den ligger som <miljö>/sanity-svaret.json i en privat bucket, vars
# namn står i utdata från stacken DjPiggvarDrift.
#
# Går reserven inte att hämta eller spara blir det en varning, och skriptet lyckas ändå, så att
# driftsättningen och publiceringen fortsätter.
#
# Användning: scripts/innehallsreserv.sh hamta <test|produktion> <filen att skriva>
#             scripts/innehallsreserv.sh spara <test|produktion> <filen att spara>
set -euo pipefail

KOMMANDOT="$1"
MILJO="$2"
FILEN="$3"

# Reservens adress i S3. Fallerar när stacken inte går att läsa eller saknar bucketen.
adressen() {
  local bucket
  bucket=$(aws cloudformation describe-stacks --stack-name DjPiggvarDrift \
    --query "Stacks[0].Outputs[?OutputKey=='InnehallsreservBucketNamn'].OutputValue" \
    --output text) || return 1
  [ -n "$bucket" ] || return 1
  echo "s3://$bucket/$MILJO/sanity-svaret.json"
}

hamta() {
  local adress
  adress=$(adressen) && mkdir -p "$(dirname "$FILEN")" && aws s3 cp "$adress" "$FILEN"
}

spara() {
  local adress
  adress=$(adressen) && aws s3 cp "$FILEN" "$adress"
}

case "$KOMMANDOT" in
  hamta)
    hamta || echo "::warning::Reserven för $MILJO gick inte att hämta. Fortsätter utan reserv."
    ;;
  spara)
    spara || echo "::warning::Reserven för $MILJO gick inte att spara. Den förra ligger kvar."
    ;;
  *)
    echo "Okänt kommando: $KOMMANDOT. Använd hamta eller spara." >&2
    exit 2
    ;;
esac
