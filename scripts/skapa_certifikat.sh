#!/usr/bin/env bash
# Skapar certifikatet för CloudFront i us-east-1 med AWS CLI (engångssteg, docs/drift.md).
# Projektets regler tillåter ACM men inte CloudFormation i us-east-1, därför görs det här och
# inte i CDK. Skriptet kan köras flera gånger: det återanvänder ett befintligt certifikat.
#
# Användning: AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh
# Testmiljön: DOMAN=test.djpiggvar.zappiamo.se AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh
set -euo pipefail

DOMAN="${DOMAN:-djpiggvar.zappiamo.se}"
REGION="us-east-1"
# ACM godtar bara bokstäver och siffror i token. En token per domän, så att två certifikat
# som begärs inom samma timme inte blir samma begäran.
TOKEN="${DOMAN//[^a-zA-Z0-9]/}"

ARN=$(aws acm list-certificates --region "$REGION" \
  --query "CertificateSummaryList[?DomainName=='$DOMAN'] | [0].CertificateArn" --output text)
if [[ "$ARN" == "None" || -z "$ARN" ]]; then
  ARN=$(aws acm request-certificate --region "$REGION" \
    --domain-name "$DOMAN" --validation-method DNS \
    --idempotency-token "${TOKEN:0:32}" \
    --tags Key=projekt,Value=dj-piggvar \
    --query CertificateArn --output text)
  echo "Begärde nytt certifikat."
  sleep 5
fi

echo "Certifikat: $ARN"
aws acm describe-certificate --region "$REGION" --certificate-arn "$ARN" \
  --query "Certificate.{status:Status,namn:DomainValidationOptions[0].ResourceRecord.Name,typ:DomainValidationOptions[0].ResourceRecord.Type,varde:DomainValidationOptions[0].ResourceRecord.Value}" \
  --output table
cat <<TEXT

Nästa steg:
1. Lägg in DNS-posten ovan (typ CNAME, namn och värde) hos GoDaddy för zappiamo.se.
   GoDaddy lägger själv till domänen, så skriv namnet utan ".zappiamo.se." på slutet.
2. Vänta tills status är ISSUED: kör skriptet igen för att se läget.
3. Skriv in ARN:en i infra/cdk.json under "certifikat_arn" (testmiljön: "test_certifikat_arn")
   och driftsätt.
TEXT
