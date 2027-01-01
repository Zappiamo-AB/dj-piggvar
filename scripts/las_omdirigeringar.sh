#!/usr/bin/env bash
# Hämtar listan över omdirigeringarna, omdirigeringar.json, ur ett stegs bucket (US4-7, research R63).
# Saknas listan skrivs {}, som vid den första driftsättningen. Varje annat fel avbryter
# driftsättningen, eftersom synken annars tar bort de markeringar som listan skyddar.
#
# S3 svarar NoSuchKey bara till den som får lista bucketen. Annars blir svaret AccessDenied, och då
# avbryts driftsättningen.
#
# Användning: scripts/las_omdirigeringar.sh <utdatafil från cdk deploy> <stackens namn> <filen att skriva>
set -euo pipefail

UTDATA="$1"
STACK="$2"
FILEN="$3"

BUCKET=$(jq -r ".$STACK.SajtBucketNamn" "$UTDATA")

if FELET=$(aws s3api get-object --bucket "$BUCKET" --key omdirigeringar.json "$FILEN" \
  2>&1 >/dev/null); then
  echo "Hämtade omdirigeringarna ur $BUCKET"
elif [[ "$FELET" == *"(NoSuchKey)"* ]]; then
  echo "{}" > "$FILEN"
  echo "$BUCKET har ingen lista över omdirigeringar. Börjar med en tom."
else
  echo "Omdirigeringarna i $BUCKET går inte att läsa: $FELET" >&2
  exit 1
fi
