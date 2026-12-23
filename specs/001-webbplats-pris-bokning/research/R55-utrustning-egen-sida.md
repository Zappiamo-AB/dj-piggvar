# R55. Utrustningen på en egen sida (beslut 2026-12-23)

[Tillbaka till indexet](../research.md)

Ägaren beslutade i dialogen om skivan med startsidans prisavsnitt (efter skiva C i research
R54) var beskrivningen av grundpaketet och tillvalen (FR-050, designsystemets `Equipment`) ska
stå. Besluten gäller spec revision 16 (FR-020, FR-050 och US3-13) och uppgifterna T345–T348.

- **En egen sida.** Utrustningen beskrivs på sidan Utrustning, inte på startsidan och inte
  i skivan med Vanliga frågor (ägarens svar på frågan om var den ska visas: "En egen
  sida."). Sidan byggs i samma skiva.
- **Adress och namn.** Adressen är `/utrustning/` och huvudmenyn länkar till den med texten
  "Utrustning" (ägarens val).
- **Innehållet.** Grundpaketet först och sedan tillvalen i kalkylatorns ordning, med text och
  foto från `tillval_text` och priset inklusive moms från prisreglerna, som designsystemets
  `Equipment` beskriver. Ett tillval utan pris visar att priset lämnas på förfrågan.
- **Fakta skjuts upp.** Verifierbara uppgifter om verksamheten (FR-051) måste vara verkliga.
  Skivan bygger dataklassen och mallen, men avsnittet visas inte förrän det finns innehåll
  (ägarens val i samma dialog).
- **Skivan görs om på `main`.** Skivan påbörjades samtidigt som skiva C (R54, PR #182), som
  byggde områdessidorna. När #182 var mergad gjordes skivan om från `main` utan områdessidorna
  (ägarens ja 2026-12-24).
