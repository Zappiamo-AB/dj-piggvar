# R31. Automatiska tester mot Sanity (beslut 2026-12-12)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Bakgrund**: `/speckit-analyze` (fynd K1) visade att US4-1, US4-2, US4-5, US4-6 och US4-8 bara
hade manuella kontroller i produktion (T120), trots att constitution II kräver ett automatiserat
test per acceptansscenario. Sanitys dokumentation visar att det mesta går att automatisera:

- Actions API (`POST /data/actions/{dataset}`, `sanity.action.document.publish`) skapar och
  publicerar dokument. Parametern `perspective` (`published` eller `drafts`) avgör om utkast
  syns i en fråga. Ett test kan alltså skapa innehåll, publicera, bygga och kontrollera.
- Content Lake kontrollerar inte Studios valideringsregler vid skrivningar via API:t. Reglerna
  testas därför för sig med `sanity documents validate`, och bygget måste stoppa ogiltigt
  innehåll även om Studio har släppt igenom det.
- Sanity rekommenderar snabba tester utan nätverk på varje ändring och tester mot ett riktigt
  dataset i ett separat jobb som kräver hemligheter.
- Gratisplanen: 2 dataset, båda publika, 2 webhooks, 10 000 dokument och inga egna roller.
- Medlemmar hanteras med `/projects/{id}/acl`, som kräver en personlig inloggning och inte går
  att nå med en robot-token.

**Beslut**:

1. **Ett eget Sanity-projekt för test**, `djpiggvar-test`, med samma schema från `cms/`
   (projekt-id via miljövariabel). Testmiljön (R29) bygger från det. CI har en robot-token med
   skrivrätt till testprojektet i GitHub-miljön `sanity-test`. Den kan inte röra produktionen.
   Testinnehållet är påhittat, eftersom datasetet är publikt.
2. **Tester per nivå**:

| Nivå | Vad | Scenarier | När |
|------|-----|-----------|-----|
| Studio-regler | `sanity documents validate --file` på påhittade dokument i `tests/data/sanity/` | US4-3 (alternativtext), US5-4 (källa och datum), FR-037 (tillåtna värdar) | Varje PR (`ci.yml`) |
| Bygget | Byggkontrollerna stoppar samma fel när innehållet kommer via API:t | US4-3, US4-5, US5-4 | Varje PR |
| Utan CMS | Playwright blockerar `*.sanity.io` mot den byggda sajten, och import-linter förbjuder Lambdan att importera `innehall` | US4-8, FR-031 | Varje PR |
| Integration | pytest mot testprojektet: utkast, publicering, mappning och bygge med `INNEHALL=sanity` | US4-2, US4-4 | `sanity.yml` på PR:er som ändrar innehållskedjan, varje natt och manuellt |
| Testmiljö | pytest mot `test.djpiggvar.zappiamo.se`: publicering via Actions API startar `publicera.yml` för test | US4-1 (tid mätt), US4-5 (sajten oförändrad och felmejl), US4-7 (301) | `sanity.yml` varje natt och manuellt |

3. **Städning**: testdokument får id med prefixet `test-<körning>-` och tas bort i slutet av
   testet. Ett städsteg i varje körning tar bort rester äldre än ett dygn.
   `concurrency: sanity-test` gör att två körningar inte krockar.
4. **Inte ett krav för merge**: `sanity.yml` har sökvägsfilter och hemligheter, så det läggs
   inte till i grenskyddet. Ett fel syns i PR:en och i den nattliga körningen.
5. **US4-6 testas inte** (borttagen redigerare kan inte logga in). Det prövar Sanitys
   inloggning, inte projektets kod, och ett automatiskt test skulle kräva en personlig token i CI.
   Avvikelsen står i planens tabell Complexity Tracking.
   *Ändring 2027-01-01 (ägarens beslut): den manuella kontrollen görs inte heller. Inloggningen och
   medlemslistan är Sanitys, och vi litar på att Sanity har testat dem (T120).*

**Att kontrollera när testprojektet skapas** (T154): att gratisplanen tillåter ett andra
projekt, vilka roller en robot-token kan få, och att `sanity documents validate --file` fungerar
utan inloggning. Fungerar det inte valideras reglerna med enhetstester i Vitest i `cms/`, med
motivering i R17.

*Utfall 2026-12-27 (PR B):* gratisplanen tillät ett andra projekt (`djpiggvar-test`, id
`7r3tatui`), och robot-token har rollen Editor. `sanity documents validate` kräver inloggning även
med `--file` (`@sanity/cli` 8.43.1 anropar klienten med `requireUser: true`). I stället för Vitest
prövar `cms/validera.ts` filerna med samma funktion som CLI:t använder, `validateDocument` ur
`@sanity/validation`, utan inloggning och utan nät, och pytest kör den (`tests/innehall/test_studioregler.py`),
så att testerna behåller sin scenariomärkning. Referenser räknas som befintliga när dokumentet finns
i filen, och unikhet mot datasetet prövas inte där, bara i Studio.

*Tillägg 2026-12-27 (förgranskningen av PR B, ägarens beslut):* `sanity.yml` kör testkod från grenen
med en token som kan skriva i testprojektet. Körningar som `dj-piggvar-agent[bot]` har startat hoppas
över (spec 002, R34, *En hemlighet nås av text från grenen*). Nattkörningen på `main` är det som
säkert prövar allt, också det appen har skrivit: fallerar den öppnar eller kommenterar arbetsflödet
en issue med länk till körningen.

**Alternativ som övervägdes**: datasetet `test` i produktionsprojektet (enklare, men CI:s token
skulle kunna skriva i `production`), bara uppspelade API-svar (prövar inte publicering,
perspektiv och webhook), och manuella kontroller (bryter mot constitution II).

**Ändring 2027-01-02** (T461, ägarens beslut): Studio visar vilken miljö den redigerar. Båda hette
"DJ Piggvar", och inne på sanity.io skiljer bara app-id:t i adressen dem åt, så ägaren publicerade i
testet i tron att det var produktionen.
- Med produktionens projekt-id, `f43iy1ga`, heter Studio "DJ Piggvar" och ser ut som förut.
- Med alla andra projekt-id, också ett tomt, heter den "DJ Piggvar (TEST)" och har en egen ikon i
  en avvikande färg. Ett okänt projekt visas alltså aldrig som produktionen.
- Arbetsytans `name`, `djpiggvar`, ändras inte, eftersom den ingår i adresserna till dokumenten.

**Källor**: Sanitys dokumentation om
[Actions API](https://www.sanity.io/docs/http-reference/actions),
[perspektiv](https://www.sanity.io/docs/content-lake/perspectives),
[schemavalidering och Content Lake](https://www.sanity.io/docs/content-lake/schema-validation-and-the-content-lake),
[testning av Studio](https://www.sanity.io/learn/course/testing-sanity-studio),
[Roles API](https://www.sanity.io/docs/http-reference/roles) och
[priser](https://www.sanity.io/pricing), lästa 2026-12-12.
