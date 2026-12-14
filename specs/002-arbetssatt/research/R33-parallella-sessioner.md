# R33. Parallella sessioner och tasks.md (beslut 2026-12-12)

Del av [research för 002-arbetssatt](../research.md).

**Problem**: När flera agentsessioner arbetar parallellt får PR:er som rör `tasks.md` ofta
konflikter, och GitHub kör inte arbetsflödena för `pull_request` när en PR har konflikt. Det är
lätt att missa, eftersom PR:en bara ser ut att sakna kontroller. Konflikterna har tre källor:
samma nya id i två sessioner (T163 fick numreras om till T165), avbockningar på intilliggande
rader och nya uppgifter som läggs sist i samma fas.

**Beslut**:

1. **Avbockning efter merge** (T170): PR:en skriver `Klara uppgifter: T169, T170` i
   beskrivningen i stället för att bocka av. `.github/workflows/bocka-av.yml` bockar av på `main`
   efter merge, ett jobb i taget. Det körs vid push till `main` och hittar PR:en via commiten.
   Pushen görs med en deploy-nyckel i miljön `bocka-av` som bara
   `main` får använda, och grenskyddet är en ruleset där bara deploy-nycklar får gå förbi (T172).
   Commiten har `[skip ci]`, så den driftsätter inte igen. Kopplingen mellan uppgift och PR finns
   kvar i PR-texten och i commitmeddelandet.
2. **Nya id från ett skript** (T169): `scripts/uppgifter.py nasta` räknar med `main`,
   arbetskopian och de uppgifter som öppna PR:er lägger till. Ett test på merge-resultatet fångar
   dubbla id, som annars kan uppstå utan textkonflikt. *Ändrat 2026-12-13 (T230, issue #94):*
   `nasta` räknar också med `tasks.md` i alla lokala worktrees, också det som inte är
   committat. #90 och #92 tog båda T223 med två minuters mellanrum, innan någon av dem hade
   pushat, och öppna PR:er visar bara det som är pushat. Alla sessioner körs i worktrees på
   samma maskin, så de ser varandras filer. En worktree som inte går att läsa, till exempel
   från sandlådan (R34), hoppas över med en varning, och då är det punkt 6 som fångar krocken.
3. **Konflikter märks** (T171): `.github/workflows/konflikter.yml` körs när `main` ändras och när
   en PR uppdateras, och kör bara skriptet från `main`. En PR med konflikt kör inga
   `pull_request`-arbetsflöden, men den märks vid nästa push till `main`. När konflikten är löst
   körs `pull_request` igen, och etiketten tas bort. *Ändrat 2026-12-13 (T192):* körningen för en
   PR rör bara den PR:en, och varje gren har en egen concurrency-grupp. En push till `main`
   avbryter alltså inte en PR:s körning, och två samtidiga körningar märker inte samma PR.
4. **Inget `pull_request_target`** (T175): GitHub stänger av triggern för publika repon som
   standard, och den behövs inte. Den första versionen av arbetsflödena använde den och startade
   aldrig.
5. **Framdriften i issuen** (T178): efter varje push till `main` skriver `bocka-av.yml` klara/alla
   uppgifter i fasens issue, mellan markörerna `<!-- framdrift -->`. Orca och andra verktyg som
   visar issuen men inte projektets fält ser då framdriften. Framdriften står också sist i
   issuens titel, till exempel `[001] US1: … · 13/25` (T180), eftersom korten i Orca bara visar
   titeln och inte texten i issuen. Samma jobb skriver framdriften i fältet Framdrift på
   boarden (T173). `GITHUB_TOKEN` når inte organisationens projekt, så det görs med en
   fine-grained token som bara får läsa och skriva i organisationens projekt, i miljön
   `bocka-av`. Utan token hoppas boarden över med en varning.
6. **Id-krockar märks efter merge** (T231, issue #94, beslut 2026-12-13): testet för unika id
   körs på merge-resultatet när PR:en pushas, inte när den mergas. Rulesetet kräver inte att
   grenen är ombaserad, så två PR:er som var för sig är gröna kan ge en röd `main`.
   `scripts/konflikter.py` jämför därför de uppgifts-id som varje öppen PR lägger till med
   id:na på `main`, vid push till `main` och när PR:en uppdateras. En krock ger etiketten
   `konflikt` och en kommentar som namnger id:na. Etiketten tas bort först när PR:en varken
   har textkonflikt eller id-krock. Etiketten varnar men spärrar inte merge. Ägaren valde att
   pröva med det.

   Tolkningar i testerna:
   - En rad som PR:en bara formulerar om (samma id tas bort och läggs till) är ingen krock.
   - En tillagd rad som ordagrant finns på `main` är ingen krock. En staplad PR vars bas har
     squash-mergats har kvar basens rader i sin diff tills den ombaseras med `--onto`, och
     rådet att byta id skulle då ge dubbla uppgifter.
   - Bockrutan räknas inte i den jämförelsen, eftersom *Bocka av* kan ha bockat av raden på
     `main` efter merge.
   - Id jämförs per `tasks.md`.
   - En krock ger etiketten också när GitHub inte har räknat ut textkonflikten än.

   Kända rester:
   - Kommentaren skrivs bara när etiketten sätts. En PR som redan har etiketten för en
     textkonflikt får inte veta om id-krocken förrän etiketten har tagits bort och satts igen.
   - Går en PR:s diff inte att hämta skrivs en varning i körningen, och PR:en räknas som utan
     id-krock, så att de andra PR:erna ändå behandlas.

Squash är standard vid merge. Det minskar inte antalet konflikter, men en konflikt löses med en
ombasning utan att historiken på `main` skrivs om.

**Alternativ som övervägdes**: `merge=union` i `.gitattributes` (oklart om GitHubs merge och
konfliktkontroll använder den, och den kan tyst ge dubbletter), en PR för varje avbockning
(PR:er som skapas med `GITHUB_TOKEN` startar inga arbetsflöden, så de nödvändiga kontrollerna
kommer aldrig), ett fast id-intervall per session (kräver samordning som skriptet gör onödig)
och GitHub merge queue (löser semantiska konflikter men inte textkonflikter, kan läggas till
senare). För id-krockarna (issue #94) övervägdes också krav på ombaserad gren i rulesetet
(*Bocka av* pushar till `main` efter varje merge, så varje öppen PR skulle bli inaktuell två
gånger per merge och köra CI igen) och en nödvändig kontroll som sätts på varje öppen PR:s
senaste commit (spärrar på riktigt, men kräver `statuses: write`, en ändring i rulesetet och
mer kod, för ett fel som rättas med en PR som byter id).
