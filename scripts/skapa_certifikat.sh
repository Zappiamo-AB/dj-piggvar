#!/usr/bin/env bash
# Skapar certifikatet för CloudFront i us-east-1 med AWS CLI (engångssteg, docs/drift.md).
# Projektets regler tillåter ACM men inte CloudFormation i us-east-1, därför görs det här och
# inte i CDK. Skriptet kan köras flera gånger: det återanvänder ett certifikat som är utfärdat
# eller väntar på validering, och som har samma första namn. En begäran som inte har validerats
# inom 72 timmar går ut, och då begär skriptet ett nytt certifikat med en ny ARN.
#
# Produktionen, med alla tre namnen (research R62):
#   AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh
# Testmiljön:
#   DOMANER=test.djpiggvar.zappiamo.se AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh
set -euo pipefail

# Namnen i certifikatet, med mellanslag emellan. Det första är certifikatets huvudnamn.
read -r -a NAMNEN <<<"${DOMANER:-djpiggvar.se www.djpiggvar.se djpiggvar.zappiamo.se}"
DOMAN="${NAMNEN[0]}"
REGION="us-east-1"
# ACM godtar bara bokstäver och siffror i token. En token per domän, så att två certifikat
# som begärs inom samma timme inte blir samma begäran.
TOKEN="${DOMAN//[^a-zA-Z0-9]/}"

ARN=$(aws acm list-certificates --region "$REGION" \
  --query "CertificateSummaryList[?DomainName=='$DOMAN' && (Status=='ISSUED' || Status=='PENDING_VALIDATION')] | [0].CertificateArn" --output text)
if [[ "$ARN" == "None" || -z "$ARN" ]]; then
  ARN=$(aws acm request-certificate --region "$REGION" \
    --domain-name "$DOMAN" --subject-alternative-names "${NAMNEN[@]}" \
    --validation-method DNS \
    --idempotency-token "${TOKEN:0:32}" \
    --tags Key=projekt,Value=dj-piggvar \
    --query CertificateArn --output text)
  echo "Begärde nytt certifikat."
  sleep 5
fi

echo "Certifikat: $ARN"
aws acm describe-certificate --region "$REGION" --certificate-arn "$ARN" \
  --query "Certificate.Status" --output text
aws acm describe-certificate --region "$REGION" --certificate-arn "$ARN" \
  --query "Certificate.DomainValidationOptions[].{doman:DomainName,status:ValidationStatus,namn:ResourceRecord.Name,varde:ResourceRecord.Value}" \
  --output table
cat <<TEXT

Nästa steg:
1. Lägg in CNAME-posterna ovan. Namn under djpiggvar.se läggs i infra/cdk.json under
   "certifikatvalidering" och driftsätts med zonen. Namn under zappiamo.se läggs in för hand hos
   GoDaddy, som själv lägger till domänen, så skriv namnet utan ".zappiamo.se." på slutet.
   Ett namn som redan har ett certifikat får samma post igen, så den behöver inte läggas in.
2. Vänta tills status är ISSUED: kör skriptet igen för att se läget.
3. Skriv in ARN:en i infra/cdk.json under "certifikat_arn" (testmiljön: "test_certifikat_arn")
   och driftsätt. CloudFront nekar ett certifikat som inte är utfärdat.
TEXT
