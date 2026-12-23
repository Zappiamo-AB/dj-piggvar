# R56. Tröskeln för en ändrad sida i antal pixlar (beslut 2026-12-23)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: I PR #177 fick sidhuvudet på mobil knappen "Meny", men granskningsunderlaget
sa att ingen sida hade ändrats (issue #178, fynd i förgranskningen av #177). `jamfor` i
`scripts/granskning.py` räknade en sida som ändrad när mer än `TROSKEL_ANDEL` (0,05 %) av
pixlarna i hela bilden hade ändrats (R49). En helsidesbild i mobilens bredd (390 px) är flera
tusen pixlar hög, så det krävdes flera hundra ändrade pixlar. Knappen har genomskinlig
bakgrund, och bara texten ändrade pixlar. Ju längre sidan är, desto större måste en ändring
vara för att synas.

**Alternativ**:

- **Ett fast antal pixlar** (valt): sidan räknas som ändrad när fler än 50 pixlar har ändrats.
  Det beror inte på sidans längd och är lätt att förklara. `TROSKEL_PIXEL` (24 i
  gråskala, R49) filtrerar redan bort kantutjämning.
- **En lägre andel**: beror fortfarande på sidans längd.
- **Ett utsnitt runt sidhuvudet**: mer kod, och missar små ändringar på andra ställen.

**Beslut** (ägarens ja 2026-12-23):

1. En sida skiljer sig från `main` när fler än 50 pixlar har ändrats, eller när bildernas
   storlek skiljer sig. Andelen av sidan används inte längre som tröskel.
2. En pixel räknas som ändrad som förut (R49): skillnaden i gråskala är minst `TROSKEL_PIXEL`.
3. Spec 002 US1 får scenario 3 och FR-024 säger när en sida skiljer sig (revision 9, T349).
4. I samma PR rättas `design-system/components/Header/README.md` till 48 px för logotypen på
   mobil, som sajten visar, och ändringen publiceras till designsystemets artefakt (kommentar
   på #178).

5. Kommentaren visar antalet ändrade pixlar för en ändrad sida, till exempel "(ändrad, 200
   pixlar)", i stället för andelen. Med andelen stod en sida med en kort ändring som "ändrad,
   0.0%", och då ser den som granskar samma motsägelse som i #177 (förgranskningen av #186,
   förslag 1, ägarens beslut 2026-12-23). När bildernas storlek skiljer sig räknas inga
   pixlar, och kommentaren säger "(ändrad, ny storlek)". En ny eller borttagen sida har ingen
   bild att jämföra med och står som "(ny)" eller "(borttagen)", utan tal.

**Risk**: Skiftar renderingen i CI några pixlar mellan körningarna räknas sidan som ändrad.
Det ger en bild för mycket i underlaget, inget som går sönder.

**Utfall**: fylls i när PR:en för T349 är prövad.
