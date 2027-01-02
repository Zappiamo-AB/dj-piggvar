# R30. Visuellt granskningsunderlag och bevis per acceptansscenario (beslut 2026-12-12)

Del av [research för 002-arbetssatt](../research.md).

**Beslut**: Arbetsflödet `granskning.yml` körs på PR:er som kan ändra det som syns på sajten
och lägger en kommentar på PR:en med:

1. **Bevis per acceptansscenario**: varje acceptanstest som körs i webbläsaren sparar en
   skärmbild av slutläget via fixturen `bevis`, med scenariots id som namn (`us1_s3.png`).
   Granskaren ser att specens mål är uppfyllda utan att läsa testkoden.
2. **Före och efter**: helsidesbilder av alla sidor i `main` och i PR:en, på dator (1 440 px) och
   mobil (390 px). Sidor som skiljer sig visas sida vid sida; oförändrade listas.
3. **Flöden**: video av huvudflödena (i dag spårljusets prisförslag), som GIF i kommentaren och
   som originalvideo i artefakterna i CI-körningen.

Bilderna läggs på grenen `granskning` under `pr-<nummer>/<commit>/` och visas direkt i
kommentaren. Mappen tas bort när PR:en stängs. Bilderna kommer från bygget med fiktiva
företagsuppgifter (`tests/data/foretag.toml`).

*Ändrat 2026-12-12 (constitution 2.3.1):* Arbetsflödet har `paths-ignore` för specar, Spec Kit,
dokumentation, Markdown, infrastruktur, agentens inställningar och tester som inte körs i
webbläsaren. Om alla ändrade filer i PR:en matchar listan körs inget, varken bilder eller
Playwright. Listan räknar upp det som säkert inte påverkar sajten, så att en ny katalog med
sajtinnehåll hellre ger en onödig körning än ett missat underlag.

*Ändrat 2026-12-13 (T191):* CI-jobbet *Bygge, sajttester och end-to-end* läser samma lista med
`scripts/sajtandring.py` och hoppar över sina steg när alla ändrade filer matchar den. Jobbet är
obligatoriskt i grenskyddet, så det körs och blir grönt i stället för att utebli. Ändringar i
`ci.yml` kör alltid stegen.

*Ändrat 2026-12-29 (T378):* Listan har också Studio i `cms/` och dess tester (`tests/sanity/`,
`tests/innehall/` och `tests/data/sanity/`), eftersom sajten byggs utan dem.

*Ändrat 2026-12-30 (T415, issue #234):* Skärmbilden tas först när alla bilder på sidan har
laddats. Foton med `loading="lazy"` laddas annars först när de syns, och i underlaget för #232
såg *Om oss* därför ändrad ut, fast PR:en inte ändrade sajten.

*Ändrat 2027-01-02 (T463, issue #272):* Underlaget tas inte vid varje push i ett utkast, utan när
PR:en markeras som klar och sedan vid varje push. Etiketten `skärmbilder` ger ett underlag i ett
utkast ([R66](./R66-ci-kor-mindre.md)).

*Ändrat 2027-01-02 (T465, issue #272):* End-to-end-testerna körs bara i CI, som sparar bevisen,
bilderna efter och videorna. `underlag.yml` tar bilderna före och publicerar underlaget, anropat
av CI vid en push och av `granskning.yml` när PR:en markeras som klar eller får etiketten
(research R66 punkt 2).

**Motivering**: Ägaren granskar genom att se resultatet, inte genom att läsa varje rad (constitution
II). Före- och efterbilderna visar oväntade ändringar i utseendet, och bevisen kopplar varje
scenario i specen till något som syns.

**Alternativ som övervägdes**: Bara artefakter i GitHub Actions (kräver nedladdning av en zip),
bilder i S3 bakom testmiljön (kräver en AWS-roll för PR:er), bildjämförelse som stoppar CI
(för känsligt för små skillnader i rendering; jämförelsen visar i stället skillnaderna för en
människa).
