# R41. DJ-mejlet som original att citera (beslut 2026-12-19)

[Tillbaka till indexet](../research.md)

Efter testbokningen i produktion 2026-12-19 (T081) svarade DJ:n på DJ-mejlet, och svaret
citerade hela mejlet för kunden, med märkningen "Kräver kompletterande offert" i ämnet och i
rutan. Märkningen och några ord i mejlet var skrivna bara för DJ:n. Besluten gäller spec
revision 9 (US2-4, US2-14, FR-015) och `contracts/mejl.md`.

- **Märkningen** skrivs för kunden (T269): rutan säger "Priset är inte komplett. DJ Piggvar
  sätter pris på det här i svaret:" med en rad per del som saknar pris, och ämnet börjar med
  "[Pris kompletteras i svaret]". Orsaken för platsen blir "Resa (platsen ligger utanför
  prisområdena)". Flaggan i domänen heter som förut, `kraver_kompletterande_offert`
  (data-model.md), eftersom den beskriver regeln och inte texten.
- **DJ-mejlet är ett original** (T270): det börjar med rubriken "Förfrågan DP-… som den
  skickades via djpiggvar.zappiamo.se", så att gränsen mellan förfrågan och dialogen syns i
  tråden. Ord som bara var för DJ:n byts: "Zon" blir "Prisområde", "Meddelande från
  besökaren" blir "Meddelande" och prisreglernas version står som "Priset räknat enligt
  prisreglerna version X". Versionen står kvar, eftersom DJ:n behöver den om priserna har
  ändrats sedan förfrågan.

**Alternativ som valdes bort**:
- Förfrågan som PDF-bilaga till DJ-mejlet: bilagor följer inte med när DJ:n svarar, och kunden
  har redan förfrågan i sitt bekräftelsemejl.
- Märkningen "[Kompletterande offert]": kortare, men säger inte kunden vad som händer.
- Att ta bort zonen och prisreglernas version ur mejlet: DJ:n behöver båda för att sätta pris
  på resan och jämföra med prisreglerna.
