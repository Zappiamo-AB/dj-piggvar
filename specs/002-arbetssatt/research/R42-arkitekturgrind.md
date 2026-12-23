# R42. Arkitekturgrind med deterministisk återkoppling (beslut 2026-12-19)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Issue #105. CodeScene ger agenterna deterministisk återkoppling om kodhälsan i
en fil (konstitutionen III, CLAUDE.md regel 9). Om arkitekturen finns bara `make arkitektur`
(import-linter), som är binär: ett kontrakt bryts eller inte. Ägaren vill ha återkoppling som
också visar när arkitekturen blir sämre inom kontrakten, så att en agent kan förbättra den
stegvis med fakta i stället för gissningar.

Förebilden är Roger Johanssons experiment, där agenter byggde en JavaScript-motor i .NET
(föredraget *Beyond the Vibe, How far can we push It?*). Två iakttagelser därifrån:

- Agenterna blev bättre när de fick egna verktyg som visade vad koden gjorde när den kördes: en
  intern spårning, en "runtime spy" och en profilerare på kommandoraden med utskrift som
  agenten kunde läsa.
- Loopar utan tillsyn gjorde arkitekturen rörig (tre olika lägen för körning), och den fick
  göras om. Det gäller våra autonoma sessioner (R34), där ingen människa godkänner stegen.

Hans verktyg Faktorial.ai analyserar beroenden och blast radius i många språk. För oss är
koden i `src/` Python, och grimp, som import-linter bygger på, ger samma grafer lokalt.

**Beslut** (ägarens svar 2026-12-19):

1. **Fyra källor, alla deterministiska och lokala.** Samma commit ger samma resultat. Inga
   anrop till andra värdar och inga AWS-resurser.
   - *Strukturen (grimp)*: importgrafen mellan kontexterna i `src/djpiggvar/`. Per kontext
     fan-in (andra kontexter som importerar den), fan-out (kontexter den importerar),
     instabilitet I = fan-out / (fan-in + fan-out) och cykler mellan kontexter. Per publicerad
     modul (`<kontext>/__init__.py`) vilka kontexter som använder den, direkt och indirekt.
   - *Historiken (gitloggen)*: ändringsfrekvens per fil, par av filer i olika kontexter som
     ändras i samma commit (change coupling) och testfiler som ändras ofta. Ett par som alltid
     ändras ihop över en kontextgräns tyder på att gränsen läcker, även när importerna är rena.
     En testfil som ändras i många commits bär troligen för många krav och kan delas. Läses
     med `git log --numstat` från ett eget skript, utan code-maat (som kräver Java).
   - *Spårningen under testerna*: en pytest-plugin räknar anropen till kontexternas publicerade
     moduler medan testerna körs, summerat per scenario. `make spar <scenario>` kör testerna för ett
     acceptansscenario (`us2_s1`) och skriver ut anropen mellan kontexterna med antal, som
     text. Det är agentens motsvarighet till Johanssons runtime spy: den visar vad ett
     scenario faktiskt anropar, vilket grimp inte kan.
   - *Dubbletter (jscpd)*: block som finns i flera filer, i Python och TypeScript. CodeScene
     ser dubbletter inom en fil men inte mellan filer.
2. **En grind med spärrhake, som CodeScene-grinden.** `make arkitekturgrind` jämför måtten med
   en baslinje i repot och fallerar när något blir sämre: en ny cykel mellan kontexter, högre
   fan-in eller fan-out över en kontextgräns, ett nytt par som ändras ihop över en
   kontextgräns över tröskeln eller en ny dubblett. Felet namnger kontexten, modulerna eller
   filerna, värdet och baslinjens värde, så att agenten vet vad den ska rätta. Blir något
   bättre skriver grinden det och föreslår att baslinjen uppdateras, men ändrar den inte själv.
3. **Baslinjen ändras bara med motivering.** Baslinjen ligger i
   `config/arkitektur-baslinje.json` och läggs till bland de skyddade filerna i båda
   listorna, `scripts/agentprofil.py` (sandlådan) och `scripts/agentskydd.py` (hooken), och i
   `docs/autonomt.md`, så att en autonom session inte kan sänka ribban (R34). En PR som
   försämrar baslinjen säger varför i beskrivningen.
4. **Tröskeln för historiken.** Ett par räknas som sammankopplat när filerna har ändrats i
   samma commit i minst 5 av de senaste 200 commitarna, och avbockningarna (`chore(tasks)`)
   räknas inte. En testfil räknas som ofta ändrad när den har ändrats i minst 20 av dem.
   Trösklarna står i baslinjen och kan justeras när vi ser hur de fungerar.
5. **Grinden körs där CodeScene körs.** Implementeraren kör `make arkitekturgrind` före sitt
   svar, och `make check` och CI kör den. Historiken kräver hela gitloggen, så CI hämtar den
   (`fetch-depth: 0`) för det jobbet.
6. **Telemetri i drift väntar.** Spårning med X-Ray i Lambda skulle ge fel och fördröjning per
   adapter, men med dagens trafik säger siffrorna lite om arkitekturen. Det rör också AWS och
   ett nytt beroende. Det blir en senare uppgift, och prövas först när trafiken växer eller
   felsökningen behöver det. Uppgiften (T278) ligger sedan 2026-12-23 i inkorgen som issue #183.

**Preciseringar för första PR:en** (ägarens beslut 2026-12-19, issue #142, T272, T273, T276):

7. **Fan-in och fan-out som mängder.** Baslinjen lagrar vilka kontexter som importerar och
   importeras per kontext, inte bara antalet. En ny kontext i någon av mängderna ger ett fynd.
   Instabiliteten och de indirekta användarna av publicerade moduler står bara i rapporten och
   styr inte grinden.
8. **Dubbletter per filpar.** Baslinjen lagrar jscpd:s tröskel (standard 50 tokens) och antalet
   dubblerade block per filpar, eftersom radnummer flyttar sig. Ett nytt filpar, eller fler
   block i ett befintligt par, ger ett fynd som namnger båda filerna och raderna. jscpd körs
   över `src/` och `frontend/src/`.
9. **En rapport på stdout.** `make arkitekturmatt` skriver JSON till stdout, med dubbletterna
   som en egen del. `make arkitekturgrind` räknar fram rapporten själv. Bara baslinjen checkas
   in.
10. **Kompositionsroten och typimporter.** `djpiggvar.ingangar` räknas inte som kontext i
    fan-in, fan-out och cykler, men rapporten listar separat vilka kontexter den importerar.
    Importer under `TYPE_CHECKING` räknas inte, som i import-linter, så att `make arkitektur`
    och `make arkitekturgrind` räknar med samma graf.
11. **I CI** körs grinden som ett eget steg direkt efter import-linter i jobbet för lint och
    tester. Hela gitloggen behövs först med historiken (T274).

**Preciseringar för andra PR:en** (ägarens beslut 2026-12-19, issue #142, T274, T275, T277, T281):

12. **`gemensamt` är en kontext i måtten.** Larmet när `gemensamt` får fan-out väger tyngre
    än bruset av att alla kontexter importerar den. import-linter förbjuder inte att
    `gemensamt` importerar en kontext, så måttet är det enda som visar det.
13. **Historiken.** Grinden fallerar på ett nytt par filer i olika kontexter över tröskeln.
    Ofta ändrade testfiler och ändringsfrekvensen per fil står bara i rapporten. `ingangar`
    räknas inte som kontext i paren (punkt 10). Avbockningarna känns igen på att meddelandet
    börjar med `chore(tasks)`, och fönstret är de senaste 200 commitarna utan dem och utan merge-commits. Stora commits
    har inget tak. En historik med färre commits än
    fönstret ger mått på de commits som finns, och en grund klon
    (`git rev-parse --is-shallow-repository`) ger ett tydligt fel. Historikens trösklar står
    i baslinjen och behålls när baslinjen uppdateras, liksom tröskeln för jscpd (T281). I CI
    hämtar jobbet med grinden hela gitloggen (`fetch-depth: 0`), godkänt av ägaren.
    Grenens commits som inte finns på `main` (`origin/main..HEAD`) räknas som en enda commit,
    som de blir efter squash-mergen, så att grinden mäter samma historik i CI, lokalt och på
    `main` (ägarens beslut 2026-12-20). Saknas `origin/main`, som i ett temporärt repo, räknas
    varje commit för sig.
14. **Spårningen.** `make spar <scenario>` kör de tester som pytest kör i samma process, inte
    Playwright-testerna i `tests/e2e/`. Bara anrop där anroparen ligger i en kontext eller i
    `ingangar` skrivs ut, inte anrop direkt från ett test. Exemplet i spec 002 US4 scenario 5
    är `us2_s1`, eftersom testet för `us1_s3` anropar `prissattning` direkt och inte ger
    några anrop mellan kontexterna. Ett scenario utan sådana anrop ger raden "Inga anrop
    mellan kontexterna".
15. **Agenterna.** En ny skill, `arkitekturgrind`, förladdas hos implementeraren och
    `forgranskare` (T277).
16. **Undantag medan en user story utvecklas** (ägarens beslut 2026-12-21, issue #18). När en
    user story lägger till en ny sorts innehåll ändras innehållsporten och bygget i samma
    commit, och då når nya filpar mellan `innehall` och `webbplats` tröskeln i historiken
    (först `innehall/tillampning/portar.py` och `webbplats/tillampning/bygg.py` i skiva A av
    US3). Ägaren: "I det här fallet skapar arkitekturgrinden inget värde, det är självklart
    att dessa filer behöver ändras när vi lägger till events. Jag vill bortse från den här
    checken medan US3 utvecklas, gärna på något smart sätt som inte sätter resten av
    arkitekturgrinden ur spel." Baslinjen får därför en lista `historik.undantag`, där varje
    undantag har kontextparet, specen och user storyn (`001`, `US3`), en motivering och
    ägarens beslut. Undantaget gäller bara nya filpar i det kontextparet i historikmåttet.
    Strukturen och dubbletterna prövas som förut, också mellan de två kontexterna. Undantaget
    gäller så länge user storyns fas i `tasks.md` har uppgifter som inte är avbockade, så att
    grinden inte behöver fråga GitHub och ger samma svar lokalt, i sandlådan och i CI. Grinden
    skriver ut varje undantag som gäller och hur många uppgifter som återstår, och fallerar
    när ett undantag har gått ut, tills det har tagits bort ur baslinjen. Saknar ett undantag
    motivering eller beslut, eller finns inte specens `tasks.md` eller user storyns fas, fallerar
    grinden med ett fel som namnger fältet eller filen. Ett undantag läggs
    till eller tas bort bara med ägarens beslut och motivering i PR:en, eftersom baslinjen är
    skyddad (FR-009). Den sista uppgiften i user storyn bockas av efter merge, och sedan
    fallerar grinden på nästa PR. Undantaget tas därför helst bort i user storyns sista PR, i
    den här ordningen: ta bort undantaget ur baslinjen, kör `make arkitekturbaslinje`, så att
    paren som har samlats under tiden kommer in i baslinjen, och motivera ändringen i
    PR:en. `make arkitekturbaslinje` behåller annars också ett undantag som har gått ut.
    *Alternativ som avböjdes*: att skriva om baslinjen med
    `make arkitekturbaslinje`, som godtar ett filpar för alltid och inte nästa nya par, och ett
    slutdatum, som inte följer arbetet.

**Beroenden**: grimp finns redan i `uv.lock` genom import-linter och blir ett direkt
utvecklingsberoende, eftersom skriptet använder det själv. jscpd är nytt, ett
utvecklingsberoende från npm, och körs med `npx --no-install` (T228). Inget av dem körs i
produktionen.

**Motivering**: En grind som ger fakta per fynd fungerar redan för kodhälsan. Agenterna rättar
CodeScenes fynd utan att ägaren behöver förklara. Samma form för arkitekturen gör den
mätbar, och spärrhaken hindrar att den långsamt blir sämre i autonoma loopar.

**Alternativ som övervägdes**:

- *Faktorial.ai*: analyserar många språk och kan svara på frågor om blast radius. Avböjt för
  nu: koden skulle lämna datorn, pris och villkor är okända och grimp täcker Python. Kan
  prövas om TypeScript-delen växer.
- *Tach*: gränser och rapporter om beroenden. Överlappar import-linter, och ett nytt beroende
  ger lite extra.
- *code-maat*: Adam Tornhills verktyg för samma analyser av gitloggen. Kräver Java, och det
  vi behöver är ett kort skript.
- *CodeScenes hotspots och change coupling via API:t*: kräver att repot analyseras som projekt
  i CodeScene, och grinden ska kunna köras lokalt och i sandlådan.
- *Profilering av prestanda*: prisberäkningen och sidorna har inga flaskhalsar som styr
  arkitekturen. Prövas om kallstarterna i Lambda blir ett problem.
