# R58. CodeScenes grindar som kod (beslut 2026-12-25)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Konstitutionen, princip III, kräver att CodeScenes kvalitetsgrind är ett krav för
merge. En ny fil ska ha Code Health 10,0 utan kritiska regler, en ändrad fil ska hålla ≥ 9, och
en PR får inte sänka hälsan i någon fil. Kontrollen *CodeScene Code Health Review (main)* är
obligatorisk i rulesetet `main` (`docs/drift.md`, *Koppla CodeScene till repot*), men grindarna
står bara i CodeScenes webbgränssnitt, som profilen *Clean Code Collective*. Där kan de ändras
utan PR, och ingen granskare ser dem.

CodeScene kan läsa grindarna från `.codescene/custom-quality-gates.json` på grenen som granskas.
Ett projekt som byts till egna grindar utan filen får alla grindar avstängda, så kontrollen går
igenom utan att pröva något. Musiksortering har gjort samma byte (deras R12, 2026-12-25), och
det här beslutet följer det, med ett undantag (punkt 1).

Enligt CodeScenes guide är *Clean Code Collective* profilen *The Bare Minimum* (kritiska regler,
ny kod och hotspots) plus kategorin *Quality Guardians*: de rådgivande reglerna gäller också, och
kontrollen fallerar för varje fil där kodhälsan sjunker, inte bara för hotspots.

Läget i CodeScene 2026-12-25: projektet *dj-piggvar* (id 89021) har Code Health 9,97 och 9,99 i
hotspots, och inga mål för teknisk skuld. Repot har ingen CODEOWNERS.

**Beslut** (ägarens ja 2026-12-25):

1. **Grindarna står som kod** i `.codescene/custom-quality-gates.json`, med ett regelverk för
   alla sökvägar (`**/*`). Grindarna är minst lika stränga som *Clean Code Collective*, så bytet
   försvagar inte CI-grinden (ägarens beslut 2026-12-25, förgranskningen av #197). Det är
   skillnaden mot Musiksortering, som stängde av `advisory_health_rules`:

   | Grind | Läge | Skäl |
   |-------|------|------|
   | `critical_health_rules` | på | En kritisk regel fäller grinden även vid hög poäng (III) |
   | `new_code_health` | på | En ny fil ska ha 10,0 (III) |
   | `hotspot_decline` | på | En hotspot får inte få lägre betyg (III) |
   | `advisory_health_rules` | på | *Clean Code Collective* har de rådgivande reglerna och stoppar en sänkning i alla filer, inte bara i hotspots. Guiden säger inte vilken nyckel som gör det, men det är den enda grinden i profilen utöver *The Bare Minimum*. Ingen fil får få lägre betyg (III) |
   | `refactoring_goals`, `supervise_goals` | av | Projektet har inga mål i CodeScene |
   | `codeowners_for_critical_code` | av | Repot har ingen CODEOWNERS |

2. **Ett test prövar filen** (`tests/unit/test_codescene_grindar.py`): att den går att
   tolka som JSON, att det sista regelverket gäller alla sökvägar och att varje regelverk har
   exakt grindarna och lägena i tabellen. En ändring av en grind kräver då en ändring av testet och av tabellen.
3. **Ordningen**: filen mergas till `main` först. Sedan byter ägaren projektet till egna grindar
   i CodeScenes webbgränssnitt (det finns inget API för det). CodeScene läser filen från grenen
   som granskas, så en PR som skapades före mergen får grindarna först när den ombaseras på
   `main`.
4. **Filen är skyddad för autonoma sessioner**: hooken nekar skrivningar (`SKYDDADE_FILER` i
   `scripts/agentskydd.py`), och sandlådan skrivskyddar filen som grindarnas baslinjer
   (`SKYDDADE_FILER` i `scripts/agentprofil.py`).
   CodeScene läser filen från PR:ens gren, så en PR kan ändra sina egna grindar: en session som
   inte får sin kod till 10,0 skulle kunna stänga av en grind och ändra testet i samma PR. En
   ändring av grindarna är ägarens beslut, och agentgranskningen ska se efter om filen har
   ändrats (förgranskningen av #197). Regeln står i `.claude/skills/granska-pr/SKILL.md`
   (agentgranskningen av #197).
5. **En PR utan kod får en grön kontroll** (prövat 2026-12-25 med #203, den första PR:en efter
   bytet, som bara ändrar `docs/` och `specs/`): CodeScene rapporterar *CodeScene Code Health
   Review (main)* som lyckad, som före bytet (#196). Kravet i rulesetet `main` hindrar alltså
   inte en PR som bara ändrar dokumentation, och inget undantag behövs.

**Motivering**: Grindarna går att granska i en PR, följer grenen och kan inte ändras i
webbgränssnittet utan att det syns. CI-grinden fångar det som den lokala grinden missar när en
session hoppar över `code_health_review`.

**Alternativ som övervägdes**:

- **Bara en profil i webbgränssnittet** (som före beslutet): syns inte i repot och kan ändras
  utan PR.
- **`advisory_health_rules` avstängd, som i Musiksortering**: varje ny rådgivande anmärkning
  fäller inte grinden, men en sänkning i en fil som inte är en hotspot går igenom i CI. Det är
  svagare än *Clean Code Collective* och än konstitutionen III. Avböjt av ägaren 2026-12-25.

**Källa**: CodeScenes guide för PR-integrationen,
https://codescene.io/docs/guides/pr-integration/integrate-into-ci-cd.html (läst av
Musiksortering 2026-12-25).
