# R60. Genomgång av testerna (beslut 2026-12-29)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund** (issue #223): sviten hade vuxit till ungefär 5 100 tester. Alla testnamn lästes,
testtiden mättes per nivå och varje test söktes igenom maskinellt efter svaga kontroller. E2e-,
smoke- och Sanity-testerna lästes i stort sett helt, de andra nivåerna i urval. 170 små
avsiktliga fel i domän- och tillämpningslagren och några i webbläsarkoden visade vad testerna
upptäcker. Alla prov gjordes i kopior utanför repot.

**Mätt lokalt 2026-12-29** (28 kärnor):

| Nivå | Tester | Tid (s) |
|---|---|---|
| `tests/unit` (`-n auto`) | 3 144 | 52 |
| `tests/arkitektur` (`-n auto`) | 170 | 38 |
| `tests/integration` | 315 | 32 |
| `tests/infra` | 184 | 16 |
| `tests/innehall` | 423 | 12 |
| `tests/sajt` | 643 | 5 |
| `tests/e2e` | 240 | 229 |

**Beslut** (ägarens beslut 2026-12-29: "Ja, jag godkänner hela omfattningen"):

1. **E2e väntar inte på tyst nätverk** (T394). Mobiltestet för SC-012 och axe-testet tog 126 av
   229 sekunder, mest i `networkidle` för varje sida. I en kopia som i stället väntade på
   typsnitten tog de ungefär 14 sekunder, och båda upptäckte fortfarande ett för brett kort
   respektive en för svag kontrast.
2. **Svaga tester stärks** (T395). Fyra kontroller var gröna trots ett avsiktligt fel:
   referensen efter Nej (US2-9), den sista bokningsdagen, telefonmönstret i formuläret och
   gränserna för beskrivning och ingress.
3. **Inga fasta väntetider i testet av gamla svar** (T396, issue #159). Under belastning föll
   testet 1 gång av 18, för att Baslådan inte hann bockas i innan det första svaret ritades ut.
   Issuen beskriver ett annat fel (`4 000 kr` visades aldrig), som inte har återskapats.
4. **Dubbletter och speglingar tas bort** (T397). Ett test tas bort när ett annat test eller en
   grind i CI fångar samma fel, eller när det bara vaktar en lösning som inte finns längre.
   `test_ekosystemet_har_en_grupp` är ett undantag: inget annat märker om grupperna i
   `.github/dependabot.yml` försvinner, men testet speglade bara filen, och felet syns som fler
   PR:er från Dependabot.
5. **Dyra tester slås ihop** (T398), och likadana kontroller blir ett test för alla mål i
   `Makefile` (T399, issue #180) och alla utcheckningar (T400).
6. **Utcheckningens token** (T400): `deploy.yml` sparade jobbets token i `.git/config` i det
   arbetsflöde som driftsätter till AWS. Den får `persist-credentials: false`. De utcheckningar
   som fortfarande sparar token står som undantag med skäl i testet, så att en ny inte kommer
   till av misstag.
   *Ändring 2026-12-29 (T406, issue #228, ägarens beslut):* `agarens-godkannande.yml`,
   `konflikter.yml` och jobbet `framdrift` i `bocka-av.yml` sparar inte heller token. Deras
   skript anropar bara `gh`, som får sin token i `GH_TOKEN`. Kvar som undantag är de tre
   utcheckningar vars jobb pushar med git.
7. **Sanity-testerna stannar direkt** (T402 i spec 001, issue #217) när publiceringen har
   fallerat, och felet länkar till körningen. En körning som står i kö heter `Publicering` i
   Actions API tills den startar, eftersom `run-name` inte är uträknat än. En sådan körning
   räknas som väntande, så att testet inte stannar för tidigt (förgranskningen av #227). Ett
   tillfälligt nätverksfel mot Actions API fäller inte testet.

**Alternativ som övervägdes**:

- **Ta bort e2e-tester som liknar enhetstester**: avböjdes. De prövar webbläsaren och ger
  bevisen per acceptansscenario (R30).
- **Behålla testerna som kör grindarna mot repot**: avböjdes. `make kravmatrisgrind` och
  `make arkitekturgrind` gör samma kontroll i `make check` och i CI.
