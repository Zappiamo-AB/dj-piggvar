# Drift av DJ Piggvar

Engångssteg och rutiner som inte kan göras i kod (constitution VII). Stegen följer
`specs/001-webbplats-pris-bokning/quickstart.md` §8. Bocka av och skriv datum när ett steg är gjort.

## 1. AWS-konto och CDK (T015)

- [ ] AWS-konto med MFA på root och en egen administratör (se checklistan med externa uppgifter).
- [x] Installera AWS CLI v2 och logga in lokalt (`aws login`, profilen `zappiamo`, konto 830393773877).
- [ ] Bootstrap av CDK i båda regionerna (eu-north-1 klar 2026-12-12, us-east-1 väntar på undantag
      i organisationens SCP, se nedan):
      `cd infra && npx aws-cdk@2 bootstrap aws://<konto>/eu-north-1 aws://<konto>/us-east-1 --app "uv run python app.py"`

### Organisationens regler (SCP)

Kontot ingår i en AWS Organization (huvudkonto 097908022207). En SCP nekar CloudFormation utanför
eu-north-1 (kontrollerat 2026-12-12 i us-east-1 och eu-west-1), och en annan nekar vissa IAM-anrop.
CDK-bootstrap i eu-north-1, med IAM-roller, gick igenom. CertStack och BudgetStack kräver
CloudFormation i us-east-1, eftersom CloudFront bara använder certifikat därifrån.

## 2. Certifikat och domän (T015)

1. Paketera Lambdan: `scripts/paketera_lambda.sh`.
2. Driftsätt certifikatet: `cd infra && npx aws-cdk@2 deploy DjPiggvarCert --app "uv run python app.py"`.
   Driftsättningen väntar på DNS-validering.
3. Öppna ACM i us-east-1, kopiera CNAME-namnet och värdet för valideringen och lägg in posten hos
   GoDaddy (DNS för zappiamo.se). Vänta tills certifikatet har status *Issued*.
4. Driftsätt resten (API, sajt, drift och budget): `npx aws-cdk@2 deploy --all --app "uv run python app.py"`.
   Bygget av sajten kräver att `config/foretag.toml` är ifylld (T098).
5. Lägg in CNAME `djpiggvar` → distributionens domän (`dxxxxx.cloudfront.net`) hos GoDaddy.
6. Kontrollera att https://djpiggvar.zappiamo.se svarar.

## 3. GitHub

- [ ] Lägg in repo-variabeln `AWS_ROLE_ARN` = ARN för rollen `djpiggvar-github-driftsattning`
      (Settings → Secrets and variables → Actions → Variables). Ingen hemlighet behövs.
- [ ] Skydda `main`: kräv PR och grön CI (jobben *Lint, typkontroll, arkitektur och tester*,
      *Bygge, sajttester och end-to-end* och *Syntes av infrastrukturen*).
- [ ] Koppla CodeScene till repot.

## 4. Larm

- [ ] Bekräfta prenumerationen på SNS-ämnet *DJ Piggvar larm* i mejlet från AWS.
- [ ] Kontrollera att budgetlarmet (5 USD per månad) skickar till djpiggvar@zappiamo.se.

## Logg

| Datum | Steg | Vem | Anteckning |
|-------|------|-----|------------|
| 2026-12-12 | AWS CLI och profil `zappiamo` | Jonas | Konto 830393773877, eu-north-1 |
| 2026-12-12 | CDK-bootstrap eu-north-1 | Claude | Stacken CDKToolkit skapad |
