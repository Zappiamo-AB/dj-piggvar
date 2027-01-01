#!/usr/bin/env bash
# Skapar certifikatet för CloudFront i us-east-1 med AWS CLI (engångssteg, docs/drift.md).
# Projektets regler tillåter ACM men inte CloudFormation i us-east-1, därför görs det här och
# inte i CDK. Skriptet kan köras flera gånger: det återanvänder ett certifikat som är utfärdat
# eller väntar på validering, och som har exakt samma namn, oavsett ordning. Ett certifikat med
# fler, färre eller andra namn lämnas orört, och skriptet begär ett nytt (research R63). En begäran
# som inte har validerats inom 72 timmar går ut, och då begärs också ett nytt med en ny ARN.
#
# Produktionen, med djpiggvar.se och www.djpiggvar.se:
#   AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh
# Testmiljön:
#   DOMANER=test.djpiggvar.zappiamo.se AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh
set -euo pipefail

# Namnen i certifikatet, med mellanslag emellan. Det första är certifikatets huvudnamn.
read -r -a NAMNEN <<<"${DOMANER:-djpiggvar.se www.djpiggvar.se}"
DOMAN="${NAMNEN[0]}"
REGION="us-east-1"

# Alla namnen i bokstavsordning, ett per rad, så att ordningen i DOMANER inte spelar någon roll.
SORTERADE=$(printf '%s\n' "${NAMNEN[@]}" | LC_ALL=C sort -u)
# Samma namn som en lista i frågan till ACM: 'djpiggvar.se','www.djpiggvar.se'
NAMNLISTA=$(sed "s/.*/'&'/" <<<"$SORTERADE" | paste -sd, -)
# ACM ser två begäranden med samma token inom en timme som samma begäran. Token är därför en
# kontrollsumma av alla namnen. ACM godtar högst 32 tecken, bara bokstäver och siffror.
TOKEN=$(shasum -a 256 <<<"$SORTERADE" | cut -c1-32)

ARN=$(aws acm list-certificates --region "$REGION" \
  --query "CertificateSummaryList[?(Status=='ISSUED' || Status=='PENDING_VALIDATION') && sort(SubjectAlternativeNameSummaries)==[$NAMNLISTA]] | [0].CertificateArn" --output text)
if [[ "$ARN" == "None" || -z "$ARN" ]]; then
  ARN=$(aws acm request-certificate --region "$REGION" \
    --domain-name "$DOMAN" --subject-alternative-names "${NAMNEN[@]}" \
    --validation-method DNS \
    --idempotency-token "$TOKEN" \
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
   "certifikatvalidering" och driftsätts med zonen. Testmiljöns namn under zappiamo.se läggs in för
   hand hos GoDaddy, som själv lägger till domänen, så skriv namnet utan ".zappiamo.se." på slutet.
   Ett namn som redan har ett certifikat får samma post igen, så den behöver inte läggas in.
2. Vänta tills status är ISSUED: kör skriptet igen för att se läget.
3. Skriv in ARN:en i infra/cdk.json under "certifikat_arn" (testmiljön: "test_certifikat_arn")
   och driftsätt. CloudFront nekar ett certifikat som inte är utfärdat.
TEXT
