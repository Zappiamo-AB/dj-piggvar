# R49. Skärmbilder bara när de skiljer sig från main (beslut 2026-12-21)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Jobbet `underlag` i `granskning.yml` publicerar skärmbilder av sidorna före
(`main`) och efter (PR:en) på grenen `granskning` och i en kommentar vid varje push, också när
inget syns ha ändrats. Så stod det i ägarens önskemål 2026-12-21, antecknat på #155. När
utforskaren läste koden för T319 visade det sig att `scripts/granskning.py` redan gör det som
står nedan, sedan R30, men utan tester. Spec 002 user story 1, scenario 1 och 2.

**Beslut** (ägarens ja 2026-12-21):

1. **Jämförelsen görs mot `main`.** En sidas skärmbild publiceras bara när bilden efter
   skiljer sig från bilden före, som jobbet redan tar från `main`. PR:ens förra push spelar
   ingen roll.
2. **Kommentaren när ingen sida har ändrats** säger att inga sidor skiljer sig från `main` och
   listar de jämförda sidorna. När några sidor har ändrats visar den bilderna för dem och
   listar de andra som oförändrade.
3. **Bevisen per scenario publiceras som förut** (R30), eftersom de saknar en bild före.
4. **T319 blir tester för det som finns** (ägarens beslut 2026-12-21). Koden ändras bara om
   testerna visar en skillnad mot scenarierna.

Två bilder skiljer sig med toleransen från R30. Skillnaden mellan bilderna görs om till
gråskala, och en pixel räknas som ändrad när dess värde där är minst `TROSKEL_PIXEL` (24). En
sida räknas som ändrad när mer än `TROSKEL_ANDEL` (0,05 %) av pixlarna är ändrade, och alltid
när storleken skiljer sig. Tröskeln i andel ersattes av ett antal pixlar i R56.

**Utfall**: fylls i när PR:en för T319 är prövad.
