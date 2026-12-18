# R29. Testmiljö (beslut 2026-12-12)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Ett teststeg i samma AWS-projekt, före produktion. Egna stackar (`DjPiggvarTest*`)
med egen DynamoDB-tabell, eget Sanity-projekt (`djpiggvar-test`, R31) och adressen
`test.djpiggvar.zappiamo.se`. Merge till `main` driftsätter först till test, kör röktesterna
där och driftsätter sedan automatiskt till produktion om de går igenom. Testmiljön skickar
`X-Robots-Tag: noindex` och har en `robots.txt` som stänger ute sökmotorer. Byggs i US2,
där lagring och mejl inte ska provas i produktion.

**Motivering**: Fångar fel i infrastruktur, behörigheter, mejl och publicering innan de når
produktion (felet med GitHub-rollens OIDC-identitet 2026-12-12 hade synts i test). Kostar
några kronor i månaden. "Merge till main driftsätter automatiskt" (constitution) står kvar.

**Alternativ som övervägdes**: Ett eget AWS-projekt för test (bättre isolering, men allt
måste sättas upp två gånger), förhandsmiljö per PR (CloudFront tar 5–10 minuter per
distribution, YAGNI för en liten sajt), ingen testmiljö (mejl och lagring skulle provas i
produktion).

*Ändrat 2026-12-13 (T188, T189):* Testmiljön kan inte förlita sig på SES-sandlådan. Sandlådan
gäller hela kontot i regionen, och ansökan om att lämna den skickades 2026-12-13 för
produktionens skull. När den godkänns kan även testmiljön mejla vilken adress som helst.
Testmiljöns mejl-Lambda får därför bara skicka till tillåtna mottagare: IAM-villkoret
`ses:Recipients` (`ForAllValues:StringLike`) begränsar `ses:SendEmail` och `ses:SendRawEmail`
(T261) till SES-simulatorn
(`*@simulator.amazonses.com`) och adresserna i `test_tillatna_mottagare` i `infra/cdk.json`.
En `Null`-kontroll på samma nyckel behövs, eftersom `ForAllValues` annars godkänner ett anrop
som saknar nyckeln.
Spärren ligger i behörigheten och inte i koden, så den gäller även om ett test eller en
besökare anger en riktig adress. Ett nekat utskick hamnar i kön för misslyckade utskick och
syns i larmet. Röktesterna i test använder simulatorns adresser. SES-simulatorn räknas inte
mot sändkvoten.
*Tillägg 2026-12-17 (#124):* utöver simulatorn får testmiljön skicka till adresserna i
`test_tillatna_mottagare` i `infra/cdk.json`, enligt ägarens beslut i dag bara
djpiggvar@zappiamo.se. Röktesterna skickar ännu ingen förfrågan, så mejlkedjan prövas inte i
test före produktionen. Det röktestet är T251.
*Ändrat 2026-12-18 (T268):* T251 skickar en förfrågan vid varje driftsättning, och DJ-mejlet
från testmiljön hamnade i DJ Piggvars grupp. Ägaren beslutade att testmiljöns DJ-mejl går till
`success@simulator.amazonses.com` (miljövariabeln `DJPIGGVAR_DJ_MOTTAGARE` i teststeget) och
att `test_tillatna_mottagare` blir tom. Testmiljön kan då bara skicka till simulatorn. Ett
misslyckat utskick hamnar fortfarande i kön och syns i larmet.
