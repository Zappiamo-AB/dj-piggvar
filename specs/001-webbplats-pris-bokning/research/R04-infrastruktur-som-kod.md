# R4. Infrastruktur som kod

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: **AWS CDK v2 i Python**. Stackarna `ApiStack` (HTTP API, Lambda, DynamoDB,
SES-konfiguration, larm), `SiteStack` (S3, CloudFront, CloudFront Function, svarshuvuden) och
`DriftStack` (GitHub OIDC, larmämne), alla i eu-north-1.

*Ändrat 2026-12-12:* AWS-projektets regler nekar CloudFormation utanför eu-north-1 men tillåter
ACM och Budgets i us-east-1. Certifikatet för CloudFront och budgeten skapas därför med AWS CLI
(`scripts/skapa_certifikat.sh`, `scripts/skapa_budget.sh`) som dokumenterade engångssteg, och
`SiteStack` läser certifikatets ARN från `infra/cdk.json`. Den tidigare `CertStack` och
`BudgetStack` är borttagna. Lambda paketeras med `uv` till en zip i en byggkatalog och
anges med `Code.from_asset`.

*Ändrat 2026-12-13 (T188):* SES-identiteten `zappiamo.se` (DKIM och MAIL FROM) ligger i
`DriftStack`, inte i `ApiStack`. Identiteten gäller hela kontot i regionen och ska bara skapas en
gång, men `ApiStack` driftsätts både i teststeget och i produktion (R29). `ApiStack` har kvar
mejl-Lambdan, kön för misslyckade utskick och larmen.
*Ändrat 2026-12-31 (T436):* identiteten `zappiamo.se` är borttagen. Den enda är `djpiggvar.se`, i
`DomanStack` (R62 punkt 5).

**Motivering**: Samma språk som resten. `cdk synth` ger den "syntes av infrastrukturen" som
CI-grinden i constitution kräver. CDK är också vanligt i AWS-certifieringarnas övningsmaterial.

**Alternativ som övervägdes**: Terraform (ännu ett språk, HCL, och state som måste lagras),
SAM (bra för Lambda men klumpigt för CloudFront och certifikat i annan region), `aws-lambda-python-alpha`
(kräver Docker i CI, och modulen är fortfarande alpha).
