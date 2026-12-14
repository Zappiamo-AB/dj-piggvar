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
