# R3. Hosting och routning på AWS

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: S3 (privat bucket) + CloudFront med Origin Access Control för statiska filer.
CloudFront-beteendet `/api/*` går till en **API Gateway HTTP API** som anropar Lambda. En
CloudFront Function skriver om `/sida/` till `/sida/index.html`. Region **eu-north-1**
(Stockholm). ACM-certifikatet för CloudFront ligger i us-east-1 och skapas med AWS CLI
(`scripts/skapa_certifikat.sh`) som ett dokumenterat engångssteg (constitution VII, R4).

**Motivering**:
- Samma ursprung för sidor och API ger ingen CORS och enkla formulär-poster utan JavaScript.
- Lambda Function URL med OAC kräver att klienten skickar `x-amz-content-sha256` för POST.
  Ett vanligt HTML-formulär kan inte göra det, så formulärposten utan JavaScript skulle inte
  fungera. HTTP API har inte det problemet och kostar 1 USD per miljon anrop.
- Data om personer stannar i Sverige (GDPR). eu-north-1 har SES, DynamoDB och Lambda.
- CloudFront kräver certifikat i us-east-1. AWS-projektets regler nekar CloudFormation där,
  så certifikatet skapas med skript och `SiteStack` läser dess ARN från `infra/cdk.json`.

**Alternativ som övervägdes**:
- *Lambda Function URL bakom CloudFront*: billigast, men se ovan om POST och OAC. Utan OAC
  måste en hemlig header kontrolleras, vilket är en hemlighet att hantera.
- *REST API (v1)*: dyrare och fler funktioner än vad som behövs.
- *Amplify Hosting*: mindre kontroll och sämre övning inför certifiering.
