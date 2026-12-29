# R24. Säkerhetskopior av innehållet

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Ett schemalagt arbetsflöde (`sakerhetskopia.yml`, varje natt) exporterar
produktionsdatasetet med `sanity dataset export`, med bilder, till en S3-bucket med
versionshantering och en livscykelregel på 90 dagar. Återställning görs med `sanity dataset
import` och är dokumenterad i `docs/drift.md`. Återställningen provas i testprojektet (R31). Exporten kräver en läs-token från Sanity, som
lagras som en hemlighet i GitHub (miljön `sakerhetskopia`).

**Motivering**: Alla redigerare är administratörer (R18) och kan radera innehåll. Gratisplanens
historik är kort. Kopior i S3 kostar nästan inget och ger en återställningspunkt som Sanity
inte kontrollerar.

**Alternativ som övervägdes**: Bara Sanitys historik (för kort på gratisplanen och ligger hos
samma leverantör), att checka in exporten i Git (personuppgifter och bilder i ett publikt repo).

## Ändring 2026-12-29: roll, larm, lagringstid och återställning (T117)

Ägarens beslut i planeringen av T117:

1. **Egen roll.** Kopieringen använder rollen `djpiggvar-sakerhetskopia`, inte
   driftsättningsrollen. Den litar bara på jobb i GitHub-miljön `sakerhetskopia`, och miljön
   släpper bara in `main`. Rollen får bara göra `s3:PutObject` i kopiornas bucket, och bara med
   villkoret `If-None-Match`, så att den inte kan skriva över en kopia. Den kan inte läsa, lista
   eller ta bort.
2. **Larm.** Lyckas inte kopieringen, också när jobbet avbryts vid tidsgränsen, öppnas en issue
   med etiketten `sakerhetskopia`, eller så kommenteras den som redan är öppen, som för nattestet
   mot Sanity (R31). Kopiorna raderas efter hand, så ett jobb som står still obemärkt skulle till
   slut lämna en tom bucket.
3. **Återställningen** provas en gång för hand i testprojektet efter merge. Produktionens dataset
   är tomt till T118, så provet görs med en export av testprojektet: en DJ med foto tas bort och
   kommer tillbaka med importen. Kopian av produktionen kontrolleras igen efter T118, innan
   redigerarna bjuds in (`docs/drift.md` §10).
4. **Lagringstid.** Uppgifter om en DJ som har tagits bort får finnas kvar i kopiorna tills de
   raderas. I en bucket med versionshantering gör livscykeln först kopian till en gammal version
   efter 90 dagar, och tar sedan bort den gamla versionen efter 1 dag. S3 räknar från midnatt UTC
   och raderar i efterhand, så en kopia finns i omkring 92 dagar.

Så fungerar det:

- Varje körning ger en ny fil, `production/<datum>-<körningens id>-<försök>.tar.gz`, med alla
  dokument, även utkast, och bilderna. Jobbet kontrollerar att arkivet går att läsa och innehåller
  `data.ndjson` innan det laddas upp.
- Projektets id, rollens ARN och bucketens namn är variabler i miljön `sakerhetskopia`. Id:t står
  inte i repo-variabeln `SANITY_PROJEKT_ID_PRODUKTION`, eftersom den startar produktionens bygge
  från Sanity (T118, T382).
- Sanitys export utelämnar bilder som svarar 401, 403 eller 404, utan att fallera. Kopian kan
  alltså sakna en bild som redan var borta i Sanity.
- Saknas en variabel eller hemligheten fallerar jobbet. Det hoppar inte över sig självt, eftersom
  kopiorna då skulle utebli utan larm.

**Alternativ som övervägdes**: Driftsättningsrollen (den litar inte på jobb i en GitHub-miljö och
får skriva i sajternas buckets), S3 Object Lock (hindrar också ägaren från att radera uppgifter i
förtid), och en egen stack (en bucket och en roll motiverar inte det).
