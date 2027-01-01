#!/usr/bin/env bash
# Synkar dist/ och omdirigeringarna till ett stegs bucket och invaliderar dess distribution
# (deploy.yml och publicera.yml, T150, T447). Väntar tills invalideringen är klar, så att
# röktesterna efteråt ser de nya sidorna.
#
# Omdirigeringarna (US4-7, research R63) är ett JSON-objekt från en försvunnen sidas sökväg till
# målet, som {"/dj/stig/": "/om-oss/"}. Varje sida i listan ersätts av en markering: ett tomt objekt
# på samma plats med målet i metadatat omdirigering, som CloudFront gör om till 301. Ordningen:
#
# 1. Listan sparas, så att nästa driftsättning skriver de markeringar som saknas om den här avbryts.
# 2. dist/ synkas. Listan och de omdirigerade sidorna hoppas över, så att --delete inte tar bort dem.
# 3. Markeringarna ersätter de gamla sidorna.
# 4. Cachen invalideras.
#
# Användning: scripts/synka_sajt.sh <utdatafil från cdk deploy> <stackens namn> <omdirigeringarna>
# Exempel:    scripts/synka_sajt.sh build/cdk-test.json DjPiggvarTestSite build/omdirigeringar.json
set -euo pipefail

UTDATA="$1"
STACK="$2"
OMDIRIGERINGAR="$3"
LISTAN="omdirigeringar.json"

BUCKET=$(jq -r ".$STACK.SajtBucketNamn" "$UTDATA")
DIST=$(jq -r ".$STACK.DistributionId" "$UTDATA")

# En rad per omdirigering: objektets nyckel (dj/stig/index.html), en tabb och målet (/om-oss/).
MARKERINGAR=$(jq -r 'to_entries[] | [(.key | ltrimstr("/")) + "index.html", .value] | @tsv' \
  "$OMDIRIGERINGAR")

# Det som synken inte ska röra.
UNDANTAG=(--exclude "$LISTAN")
while IFS=$'\t' read -r NYCKEL _; do
  if [ -n "$NYCKEL" ]; then
    UNDANTAG+=(--exclude "$NYCKEL")
  fi
done <<< "$MARKERINGAR"

aws s3 cp "$OMDIRIGERINGAR" "s3://$BUCKET/$LISTAN"

# CSS, JavaScript och HTML laddas upp med no-cache, så att webbläsaren frågar efter en ny
# version varje gång och får 304 om filen inte har ändrats (T260, research R54 punkt 4).
# Ordningen: CSS och JavaScript först, sedan övriga filer och sist sidorna, så att en ny sida
# inte hämtar gammal CSS. Det sista filtret som matchar avgör, så undantagen står sist.
aws s3 sync dist/ "s3://$BUCKET/" --delete \
  --exclude "*" --include "*.css" --include "*.js" --cache-control no-cache
aws s3 sync dist/ "s3://$BUCKET/" --delete \
  --exclude "*.css" --exclude "*.js" --exclude "*.html" "${UNDANTAG[@]}"
aws s3 sync dist/ "s3://$BUCKET/" --delete \
  --exclude "*" --include "*.html" "${UNDANTAG[@]}" --cache-control no-cache

# Markeringen har no-cache som sidorna. Annars kan webbläsaren spara 301 också efter att DJ:n har
# publicerats igen.
while IFS=$'\t' read -r NYCKEL MAL; do
  if [ -n "$NYCKEL" ]; then
    aws s3api put-object --bucket "$BUCKET" --key "$NYCKEL" --metadata "omdirigering=$MAL" \
      --content-type text/html --cache-control no-cache > /dev/null
  fi
done <<< "$MARKERINGAR"

INVALIDERING=$(aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" \
  --query Invalidation.Id --output text)
aws cloudfront wait invalidation-completed --distribution-id "$DIST" --id "$INVALIDERING"
echo "Synkade $STACK: bucket $BUCKET, distribution $DIST"
