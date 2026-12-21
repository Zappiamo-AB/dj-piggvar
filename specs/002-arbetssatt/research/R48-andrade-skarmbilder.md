# R48. Skärmbilder bara när de skiljer sig från main (beslut 2026-12-21)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Jobbet `underlag` i `granskning.yml` publicerar skärmbilder av sidorna före
(`main`) och efter (PR:en) på grenen `granskning` och i en kommentar vid varje push, också när
inget syns ha ändrats (R30). Ägarens önskemål 2026-12-21, antecknat på #155. Görs med T316,
som delar samma jobb. Spec 002 user story 1, scenario 1 och 2.

**Beslut** (ägarens ja 2026-12-21):

1. **Jämförelsen görs mot `main`.** En sidas skärmbild publiceras bara när bilden efter
   skiljer sig från bilden före, som jobbet redan tar från `main`. PR:ens förra push spelar
   ingen roll.
2. **Kommentaren när ingen sida har ändrats** säger att inga sidor skiljer sig från `main` och
   listar de jämförda sidorna. När några sidor har ändrats visar den bilderna för dem och
   listar de andra som oförändrade.
3. **Bevisen per scenario publiceras som förut** (R30), eftersom de saknar en bild före.

Två bilder skiljer sig när någon pixel skiljer sig. Ger det falska skillnader, till exempel
från typsnitt som laddas olika snabbt, beslutar ägaren om en tolerans.

**Utfall**: fylls i när PR:en för T319 är prövad.
