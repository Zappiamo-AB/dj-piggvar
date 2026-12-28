# R59. CodeScene Community Edition efter Pro-trialen (beslut 2026-12-28)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Projektet *dj-piggvar* på codescene.io (id 89021) låg på en 14 dagars trial av
Pro-planen. När den gick ut, mellan 2026-12-25 20:12 och 2026-12-26 09:25, slutade CodeScene
granska PR:erna: kontrollen *CodeScene Code Health Review (main)* rapporterades som `skipped`.
GitHub räknar en överhoppad kontroll som godkänd, också när den är ett krav i rulesetet `main`,
så PR:erna #208–#210 och #212–#216 mergades utan CodeScenes granskning i CI. Den lokala grinden
(`code_health_review` med CodeScene-MCP:n, constitution III) fungerade hela tiden.

CodeScene erbjöd två vägar: köpa en plan (Pro 27 €, Standard 18 € per aktiv författare och
månad, årsvis) eller nedgradera till Community Edition, som är gratis och bara har publika
projekt. Nedgraderingen raderar organisationens privata analysprojekt. Repot är publikt.
Dokumentationen sade inte om Community Edition har grindar som kod (R58) eller om MCP:n
fungerar utan plan.

**Beslut** (ägarens beslut 2026-12-28):

1. **Community Edition**, prövad i stället för att fråga CodeScene. En plan kostar för mycket för
   projektet; hade prövningen misslyckats hade CodeScene tagits bort helt.
2. Ägaren nedgraderade och skapade projektet igen som publikt projekt (id 89826, med namnet
   *Zappiamo* sedan 2026-12-28; id 89021 i R58 gäller inte längre), med
   *Configuration as code* (R58), *Create a review in the Pull Request* och utan
   *Ignore PR Stacks*, så att kontrollen behåller namnet som rulesetet kräver.
3. **Prövat 2026-12-28**: kontrollen på #218 gav `success` efter en ny körning, och
   `code_health_review` med MCP:n gav ett fullständigt svar efter nedgraderingen. Grindarna i
   `.codescene/custom-quality-gates.json` gäller alltså som förut, och inget i konstitutionen,
   `CLAUDE.md` eller rollerna behöver ändras.

**Känd rest**: en överhoppad kontroll fäller inte rulesetet. Slutar CodeScene granska igen syns
det bara som `skipped` i listan över kontroller, inte som ett stopp. Det rättas i T389
(ägarens beslut 2026-12-28, agentgranskningen av #220).

**Alternativ som övervägdes**:

- **Pro eller Standard**: allt som förut, men för dyrt för projektet.
- **Ta bort CodeScene**: hade krävt en ny version av konstitutionen III och ändringar i regel 9,
  R58, rollerna, skillarna, skydden och rulesetet. Behövdes inte, eftersom Community Edition
  räckte.
- **Fråga CodeScenes support först**: avböjt av ägaren; en prövning ger svaret snabbare.
