#!/usr/bin/env bash
# Synkar dist/ till ett stegs bucket och invaliderar dess distribution (deploy.yml, T150).
# Väntar tills invalideringen är klar, så att röktesterna efteråt ser de nya sidorna.
#
# Användning: scripts/synka_sajt.sh <utdatafil från cdk deploy> <stackens namn>
# Exempel:    scripts/synka_sajt.sh build/cdk-test.json DjPiggvarTestSite
set -euo pipefail

UTDATA="$1"
STACK="$2"

BUCKET=$(jq -r ".$STACK.SajtBucketNamn" "$UTDATA")
DIST=$(jq -r ".$STACK.DistributionId" "$UTDATA")

# CSS, JavaScript och HTML laddas upp med no-cache, så att webbläsaren frågar efter en ny
# version varje gång och får 304 om filen inte har ändrats (T260, research R54 punkt 4).
# Ordningen: CSS och JavaScript först, sedan övriga filer och sist sidorna, så att en ny sida
# inte hämtar gammal CSS.
aws s3 sync dist/ "s3://$BUCKET/" --delete \
  --exclude "*" --include "*.css" --include "*.js" --cache-control no-cache
aws s3 sync dist/ "s3://$BUCKET/" --delete --exclude "*.css" --exclude "*.js" --exclude "*.html"
aws s3 sync dist/ "s3://$BUCKET/" --delete \
  --exclude "*" --include "*.html" --cache-control no-cache
INVALIDERING=$(aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" \
  --query Invalidation.Id --output text)
aws cloudfront wait invalidation-completed --distribution-id "$DIST" --id "$INVALIDERING"
echo "Synkade $STACK: bucket $BUCKET, distribution $DIST"
