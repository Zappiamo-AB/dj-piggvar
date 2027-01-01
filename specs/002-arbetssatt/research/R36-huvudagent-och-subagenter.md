# R36. Huvudagent och subagenter för en issue (beslut 2026-12-13)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Issue #73. Hittills har en session gjort allt i en PR själv: läst specen, skrivit
testerna, skrivit koden och uppdaterat boarden. R35 gav den två subagenter som bara läser
(`utforskare` och `forgranskare`) och sade i punkt 4 nej till subagenter som implementerar.
Ägaren vill ändra arbetssättet: en huvudagent tar sig an en issue på projektboarden, för en
dialog med ägaren först och lämnar sedan delmomenten till subagenter, i takt med stegen i
Spec Kit. Huvudagenten skriver inte koden. Tre skäl:

- **Dialogen och samordningen behöver kontexten.** En session som skriver koden fyller sin
  kontext med filer och testkörningar. Det som ägaren och sessionen kom överens om i början
  sammanfattas bort i långa sessioner.
- **Två läsningar av specen.** När samma agent skriver testet och koden tolkar den specen en
  gång. Ett test som skrivs av en agent och uppfylls av en annan prövar tolkningen.
- **Testerna först går att visa.** Princip II kräver att testet fallerar innan koden skrivs. Med
  ett eget delmoment för testerna finns det en commit där de är röda.

**Beslut** (ägarens svar 2026-12-13):

1. **Huvudagenten äger dialogen, spec-dokumenten och samordningen.** Den läser issuen och de
   avsnitt i `spec.md` och `tasks.md` som issuen länkar till, och börjar med en dialog med
   ägaren: vad som ska byggas, vilka uppgifter som ingår i den här PR:en och vad som är oklart.
   Inget delmoment startas förrän ägaren har sagt ja till omfattningen. Huvudagenten skriver
   själv de styrande dokumenten (`specs/`, `.specify/memory/constitution.md`, `CLAUDE.md` och
   `.claude/`), all dokumentation i `docs/` och PR-beskrivningens innehåll, och kör `git` och
   `gh pr`. Den skriver inte kod, tester, mallar, innehåll, skript eller konfiguration. En PR
   som bara ändrar styrande dokument och dokumentation behöver därför inga skrivande subagenter.
   - *Hela `docs/`, inte bara `docs/doman/`* (agentgranskningen av #77). Många uppgifter
     skriver i `docs/drift.md`, `docs/autonomt.md` och `docs/redigerare.md`, och subagenterna
     får inte skriva i `docs/`. Utan det här hade ingen fått skriva dem.
   - *Implementeraren får uppdatera `docs/`* (ägarens beslut 2026-12-13, T216). Huvudagenten
     skriver fortfarande dokumentationen, men implementeraren får uppdatera `docs/` när
     koden den skriver kräver det, och hooken i punkt 3 nekar den inte där. Testskrivaren
     skriver inte i `docs/`.
   - *Undantag: `infra/` och AWS.* Uppgifter som rör `infra/` eller AWS lämnas inte till
     implementeraren, som saknar AWS-skills och AWS-MCP:n. Den koden skriver huvudagenten
     själv, efter ägarens ja till ändringen (bekräftat av ägaren 2026-12-13 efter
     förgranskningen av #77). Inget tekniskt hindrar det, eftersom regeln i punkt 2 är en
     skriven regel utan hook, och det stämmer med att en session stannar och frågar när något
     rör AWS. Testerna i `tests/infra/` skrivs av testskrivaren först.
   - *Designsystemet.* Ändringar i `design-system/` skrivs av implementeraren. Huvudagenten
     publicerar dem till artefakten i Claude efter commiten, eftersom subagenterna inte har
     Artifact-verktyget.
   - *Konflikter vid ombasering* (ägarens beslut 2026-12-13, efter provet i T217).
     Huvudagenten löser dem själv, också i kod och tester, och kör `make check` innan den
     pushar. Att slå ihop två sidors rader är `git`-arbete, inte nytt innehåll.
2. **Regeln står i `CLAUDE.md`, utan hook.** Ägaren valde en skriven regel framför en
   `PreToolUse`-hook som nekar huvudsessionens `Edit` och `Write`. En hook kräver
   `.claude/settings.json`, som då gäller alla sessioner i repot, också de som rättar ett
   stavfel. Om regeln inte hålls blir hooken en uppgift.
3. **Två skrivande subagenter: `testskrivare` och `implementerare`.**
   - `testskrivare` (`.claude/agents/testskrivare.md`) skriver testerna ur specen, ett per
     acceptansscenario med scenariots id i namnet, kör dem och visar att de fallerar av rätt
     skäl. Den skriver bara under `tests/`.
   - `implementerare` (`.claude/agents/implementerare.md`) skriver koden tills testerna och
     `make check` är gröna. Den skriver inte under `tests/` och inte i de styrande dokumenten.
     Om ett test verkar fel stannar den med `Status: kunde inte implementera`, och
     huvudagenten tar frågan till testskrivaren eller ägaren. Så kan ett test inte anpassas
     till koden utan att det syns.
   - Båda har `model: inherit` och verktygen `Read`, `Grep`, `Glob`, `Edit`, `Write` och
     `Bash`. Båda har också CodeScene-MCP:ns `code_health_review`: implementeraren från
     början, testskrivaren sedan T224 (ägarens beslut 2026-12-13: "Jag tycker både
     testskrivaren och implementeraren borde ha tillgång till codescene och jag bedömer
     riskerna med det jämfört med att huvudagenten har tillgång som försumbara").
     Efterarbetaren har det inte, eftersom den inte skriver filer. De gör inga
     commits, pushar inte och rör inte PR:en eller boarden.
   - Gränserna mellan dem är regler i agentdefinitionerna, och sedan T216 också en hook:
     `scripts/omradesskydd.py`, en `PreToolUse`-hook i agentdefinitionerna med rollen som
     argument. Ägaren valde ett eget skript framför att bygga ut `scripts/subagentskydd.py`.
     - `testskrivare`: `Edit` och `Write` bara under `tests/` i repot, oavsett stora och
       små bokstäver i katalogens namn.
     - `implementerare`: `Edit` och `Write` nekas under `tests/`, `specs/`, `.specify/` och
       `.claude/`, för `CLAUDE.md` och utanför repot, oavsett stora och små bokstäver
       (`Tests/` är samma katalog som `tests/` på macOS). `docs/` tillåts (punkt 1). `infra/`
       nekas inte av hooken och är fortsatt en skriven regel, eftersom T216 inte nämner den.
     - Båda: `Bash` nekar `git commit`, `git push` och `gh`, också som led i en kedja
       (`;`, `&&`, `||`, `|`) eller efter en radbrytning, och ett kommando som inte går att
       tolka.
     - *Känd begränsning* (ägarens ja 2026-12-13): `Bash` kan skriva filer på andra sätt, till
       exempel med omdirigering, och det nekar hooken inte. Den prövar inte heller de nekade
       kommandona inne i `$( )` eller med flaggor före underkommandot
       (`git -C . push`). Hooken är ett skyddsräcke mot misstag, inte en gräns mot en agent
       som försöker gå runt den. Gränsen i en autonom session är sandlådan (R34).
   - *Grenar utan test* (förgranskningen av #77). `make check` kräver 100 % grentäckning i
     prislogiken, och testskrivaren kan inte veta vilka grenar koden får. Behöver
     implementeraren en gren som inget test når skriver den inte testet och stänger inte av
     kontrollen. Den svarar `Status: kunde inte implementera` med grenarnas `fil:rad`, och
     huvudagenten skickar dem till testskrivaren i ett nytt varv.
4. **Uppdraget pekar, det återberättar inte.** Samma regel som i R35 punkt 1, åt andra hållet.
   Huvudagenten skickar task-id:n, pekare med `fil:rad` till scenarier, kontrakt och mönster
   (gärna utforskarens svar som det är) och ägarens beslut från dialogen ordagrant. Den skriver
   inte av belopp, texter eller scenarier i uppdraget. Subagenten läser dem själv i specen,
   eftersom testerna ska ha dem ordagrant.
5. **En commit per delmoment.** Huvudagenten gör en commit när testskrivaren är klar (röda
   tester) och en när implementeraren är klar (grönt), och fler om förgranskningen leder till
   rättelser. PR:en squashas vid merge, så `main` påverkas inte av den röda commiten.
   Implementeraren kör själv `code_health_review` på filerna den har ändrat (regel 9) och
   rättar fynden innan den svarar, så att granskningens utdata inte hamnar i huvudagentens
   kontext. Resultatet står i dess svar. Går verktyget inte att nå säger svaret det, och då
   kör huvudagenten granskningen före commiten.
   Det här svarar på invändningen i R35 punkt 4, att en subagent som implementerar gömmer
   arbetet: ägaren ser varje delmoment som en egen commit i PR:en, och subagenternas
   statusrader står i PR-beskrivningen under *Delmoment*.
6. **Subagenten `efterarbetare`** (`.claude/agents/efterarbetare.md`, `model: sonnet`, verktygen
   `Read`, `Grep`, `Glob` och `Bash` för `gh`) gör tre saker, en per uppdrag:
   - *Flytta kortet*: flyttar issuens kort på boarden med `gh project item-edit` när huvudagenten
     byter steg.
   - *PR-beskrivning*: sammanställer ett förslag till beskrivning (task-id, `Klara uppgifter:`,
     `Refs`/`Closes`, *Delmoment* och *Förgranskning*) ur commits, `tasks.md` och det
     huvudagenten skickar. Förgranskarens fynd skickas oförändrade.
   - *Efter merge* (ersatt av *Uppskjutna fynd* i R37 punkt 2): kontrollerade att *Bocka av*
     och framdriften gick igenom och att issuen stängdes om fasen blev klar, och lade
     uppskjutna fynd som issues utan status (inkorgen).
   Det CI redan gör efter merge (bocka av i `tasks.md`, fältet Framdrift, framdriften i issuen)
   ligger kvar i CI. Efterarbetaren kontrollerar det, den gör det inte.
   Efterarbetaren läser text ur PR:er och issues och har ägarens `gh`. Sedan T216 håller
   hooken `scripts/omradesskydd.py` dess `Bash` till en tillåtlista, ett kommando i taget
   utan skaltecken eller `#` utanför citattecken (inom dubbla citattecken nekas backtick,
   `$` och `\`, inom enkla tillåts allt, så att en issue kan ha kod och flera rader i texten): `gh project field-list`, `item-list` och `item-edit`, `gh pr view`,
   `diff` och `checks`, `gh run list` och `view`, `gh issue view`, `list` och `create`, och
   `git log`, `diff`, `show` och `fetch`. Allt annat nekas, också `gh pr merge`,
   `gh pr close` och `gh issue close`, `Edit` och `Write`, och git-flaggor som börjar med
   `--output` eller `--no-index`. Listan är en början (ägaren 2026-12-13) och rättas efter
   provet i T217. Tre saker nekar hooken inte: `gh project item-edit` kan sätta Status Done,
   som stänger issuen, och sökvägar i kommandona prövas inte, så `git diff` med två filer
   utanför repot går igenom. `git fetch` kan också mer än läsa: `git fetch origin main:main`
   flyttar en lokal gren och `--upload-pack` kör ett kommando (förgranskningen av #81). Det
   står kvar som känd rest.
   *Ändrat 2026-12-14 (research R37 punkt 6, T240):* tillåtlistan ersätts av en spärrlista.
   Det här avsnittet beskriver hur det var före ändringen.
   *Ändrat 2027-01-01* (R37 punkt 6, T442): hooken nekar Status Done.
   *Läsande `grep`* (T222, ägarens beslut 2026-12-13): provet i T218 visade att
   efterarbetaren bara får `Read` och `Bash`, inte `Grep` och `Glob`. Tillåtlistan har därför
   också `grep`, med samma regler för skaltecken och citattecken som de andra kommandona.
   Sökvägarna prövas inte, som för `git`. `rg` står inte på listan, eftersom `--pre` kör ett
   kommando. `grep` får bara ha flaggorna på tillåtlistan i R35 punkt 2, samma lista för
   båda rollerna, eftersom `grep` i `Bash` är ugrep och `--filter` kör ett kommando
   (förgranskningen av #90). Utan den regeln hade efterarbetaren kunnat köra `gh pr merge`
   genom `grep`. Två regler till håller tillåtlistan (agentgranskningen av #90): `{` och `}`
   nekas utanför citattecken, eftersom skalet annars gör `{'--filter=…',specs}` till en
   flagga och en sökväg efter att hooken har prövat ordet, och i `grep` och `git` nekas
   ett ord som inte är en flagga och som börjar med `*`, `?` eller `[` (R35 punkt 2).
   Inom enkla citattecken tillåts klamrar som förut, till exempel i `--jq`. Skriptet är bland de skyddade filerna i `scripts/agentskydd.py`
   och sandlådans profil (R34 punkt 3), som T216 kräver.
7. **Stegen följer Spec Kit och boardens Status.**

   | Status | Vem | Vad |
   |--------|-----|-----|
   | Specify, Clarify | huvudagenten och ägaren | Dialogen. Ändrat beteende skrivs in i specen först (`/speckit-specify`, `/speckit-clarify`) |
   | Plan, Tasks | huvudagenten | `plan.md`, `research.md` och `tasks.md`, med `utforskare` för att hitta i koden |
   | Implement | `testskrivare`, sedan `implementerare` | Röda tester, sedan grönt. En commit per delmoment |
   | Review | `forgranskare`, sedan CI | Utkast, förgranskning, rättelser genom subagenterna, `gh pr ready` |
   | Done | ägaren mergar, `efterarbetare` följer upp | Uppföljning efter merge |

   En issue på boarden är en fas eller en user story och rymmer ofta fler uppgifter än en kort
   PR. Huvudagenten och ägaren delar den i PR:er i dialogen, och stegen Implement och Review
   går ett varv per PR.

   *Ändrat 2026-12-14 (R37, issue #103):* en PR är en vertikal skiva med minst ett
   acceptansscenario som fungerar hela vägen (R37 punkt 1). I raden Done följer efterarbetaren
   inte längre upp efter merge. Uppskjutna fynd blir issues före `gh pr ready`, och CI och
   boardens inbyggda arbetsflöden gör resten (R37 punkt 2).
8. **R35 punkt 4 ersätts** i den del som gäller implementation. Resten av R35 gäller:
   utforskaren, förgranskningen, att CI-granskningen är den som gäller och att planering görs i
   Spec Kit och inte med den inbyggda typen `Plan`. Parallellt arbete på olika issues görs
   fortfarande i egna sessioner med egna PR:er (R33). Statusraden gäller alla subagenter: ett
   svar med `Status: kunde inte …`, eller utan statusrad, visas för ägaren och används inte.
9. **Konstitutionen ändras inte.** Den nämner inte subagenter. Testerna först, granskningen med
   frisk kontext och kvalitetsgrindarna gäller oförändrat, och granskningen i CI blir inte
   mindre oberoende av att koden skrevs av en subagent.
10. **Autonoma sessioner (R34) väntar.** Arbetssättet gäller sessioner där ägaren godkänner
    stegen. En autonom session får inte starta `testskrivare`, `implementerare` eller
    `efterarbetare` förrän subagentens egen hook körs i sandlådan (T229: provet i T203
    visade att sandlådan och sessionens hook gäller dem, men inte rollens egen hook), och
    dialogen måste då vara förd innan sessionen startar. Efterarbetaren räknas dit: den
    skriver inga filer, men den skapar issues och ändrar boarden med `Bash`. Sedan T216
    håller hooken i punkt 6 den till en tillåtlista, men den är ett skyddsräcke och inte
    sandlådan. Det tas upp i samband med T199.
11. **Skills för subagenterna bestäms efter provet** (T218). Det som en subagent behöver veta
    om projektet står tills vidare i agentdefinitionen och i `CLAUDE.md`, som subagenterna får.
    Efter provkörningen (T217) lyfts det som återkommer ut till egna skills i
    `.claude/skills/`, som förladdas med fältet `skills`: tänkta är lagren och kontexterna
    (DDD), acceptanstesternas mönster, kodhälsa, mallar och texter, och PR:ens och boardens
    form. Konstitutionen blir ingen skill, eftersom en kopia ger två källor. Skills pekar på
    principerna. `speckit-implement` används inte i det här arbetssättet, eftersom den
    implementerar i sessionen och bockar av i `tasks.md`.
    *Resultat* (T218, 2026-12-13). Tre prov gjordes med en provagent och två provskills med
    var sitt kodord, som togs bort efteråt:
    - *En skill utan `disable-model-invocation` går att förladda.* En agent med bara `Glob`
      återgav kodordet ur den skillen. Kodordet i skillen med `disable-model-invocation: true`
      såg den inte.
    - *Subagenterna får `CLAUDE.md`.* Utforskaren citerade regel 9 och raden om AWS-profilen
      ordagrant, och loggen visade inga verktygsanrop före svaret.
    - *En subagent med `Bash` får inte `Grep` och `Glob`*, fast de står i `tools`.
      Efterarbetaren hade bara `Read` och `Bash`. Utforskaren, som inte har `Bash`, hade
      `Read`, `Grep` och `Glob`. Hookarna nekade `grep` i `Bash` för efterarbetaren och
      förgranskaren, så de kunde inte söka i filer. Det rättas i T222.
    - *En förladdningsbar skill syns för alla sessioner i repot.* Provskillen stod i
      huvudsessionens lista över skills, också med `user-invocable: false`.
    - *Nya och ändrade agentdefinitioner lästes inte in i den pågående sessionen.* En ny
      agenttyp hittades inte, och en ändring av utforskarens `tools` och `skills` gällde inte
      för en utforskare som startades efteråt. Förladdningen prövades därför i en fristående
      session (`claude -p` från arbetskatalogen). Det säger emot iakttagelsen i T217 att
      hooken gällde subagenter som startades i samma session. Skillnaden är inte utredd.
      Räkna med att en ändring i `.claude/agents/` gäller från nästa session.
    - *Kodhälsogrinden gäller testfiler, och testskrivaren hade inget verktyg för den*
      (PR #90). CodeScene i CI fällde testet för T225 för Bumpy Road Ahead i en
      hjälpfunktion. Implementeraren granskar bara kodfilerna den själv har ändrat, och
      hooken i punkt 3 gav bara den `code_health_review`. Huvudagenten körde därför
      granskningen på testfilerna i #90. Sedan T224 har testskrivaren verktyget och
      skillen `kodhalsa`, och granskar själv testfilerna den har skapat eller ändrat innan
      den svarar. Går verktyget inte att nå säger svaret det, och då kör huvudagenten
      granskningen före commiten, som för implementeraren (punkt 5).
    - *Varje start kostar.* De två provkörningarna, som inte gjorde något arbete, använde
      16 000 och 20 000 token. Med fjorton körningar är det ungefär en tredjedel till
      hälften av de 640 000 i T217. Antalet körningar styr alltså kostnaden mer än
      agentdefinitionernas längd (omkring 1 500 token per definition).

    *Beslut efter provet* (ägaren 2026-12-13). Tre skills: `kodhalsa` (förladdas hos
    implementeraren och sedan T224 hos testskrivaren, och läses av huvudagenten när den
    skriver i `infra/`),
    `acceptanstester` (testskrivaren) och `lager-och-kontexter` (implementeraren och
    utforskaren). De säger hur reglerna uppfylls i det här repot och pekar på
    konstitutionen, `CLAUDE.md`, kontextkartan och ordlistan för reglerna själva. Mallar och
    texter och PR:ens och boardens form blev inga skills: `CLAUDE.md` säger det redan och når
    subagenterna, så en skill hade blivit en andra källa. En förladdad skill läggs hel i
    subagentens kontext och sparar därför inga token. Vinsten är en källa i stället för
    flera. Agentdefinitionerna är kortade där de upprepade `CLAUDE.md` eller en skill.
    `.claude/skills/` och `.claude/agents/` var redan skyddade: hela `.claude/` står i
    `SKYDDADE_KATALOGER` och `SANDLADANS_KATALOGER` i `scripts/agentskyddat.py`, i
    `STYRANDE_DOKUMENT` i `scripts/omradesskydd.py` och i `docs/autonomt.md`.
12. **Lärdomar som gäller Zappiamo utöver det här repot** sparas i företagets gemensamma
    kunskapsbank på Google Drive med skillen `zappiamo-bibliotekarie`. Bara huvudagenten
    använder den, och den frågar ägaren först. Skillen finns i ägarens Claude-konto, inte i
    repot, så sessioner i CI och autonoma sessioner har den inte.
13. **Subagenterna arbetar i repots alla worktrees** (T246, ägarens beslut 2026-12-15:
    "idén med git och branches är ju att kunna arbeta parallellt"). Huvudagenten i en
    issue-session staplade PR:er i egna worktrees (us2-mejl-1 till 4 i #108–#112), och
    `scripts/omradesskydd.py` räknade bara sessionens projektkatalog som repot. Testskrivaren
    och implementeraren kunde därför inte rätta en PR i en annan worktree. Sedan T246 räknar
    hooken varje worktree som `git worktree list` visar från projektkatalogen som repot, och
    områdena (punkt 3) räknas från roten i den worktree där filen ligger. Allt annat utanför
    repot nekas som förut. `scripts/subagentskydd.py` gör samma sak för läsningarna hos
    `forgranskare` och `utforskare`, så att de kan förgranska och utforska en staplad PR.
    - *Det hooken inte vet* är om en annan session arbetar i worktreen. Det är en skriven
      regel i `CLAUDE.md`: huvudagenten pekar bara subagenterna mot en worktree som den själv
      har skapat eller tagit över, aldrig mot en där en autonom session eller en annan
      session pågår.
    - *Autonoma sessioner* påverkas inte: sandlådan låter dem bara skriva i sin egen worktree
      (`docs/autonomt.md`), och T229 gäller fortfarande.
    - *`.git` är stängd för implementeraren* (T247, ägarens beslut 2026-12-16, efter
      agentgranskningen av #114). Huvudklonens `.git/` (`config`, `hooks/`) är en del av
      repot sedan T246, så implementeraren kunde skriva där från vilken worktree som helst.
      Den har aldrig skäl att göra det, så `.git` står bland de led som är stängda för den,
      både katalogen i huvudklonen och filen `.git` i en länkad worktree. Testskrivaren når
      redan bara `tests/`. Skrivningar med `Bash` spärras inte, som för de andra områdena.
14. **Subagenterna får skriva med skalkommandon** (ägarens beslut 2026-12-17, issue #125:
    "Vi kan bortse från [att] implementeraren använde skalkommandon, det är som sagt ingen
    högre risk än att huvudagenten gör det"). Testskrivaren ändrade en testfil med `perl -pi`
    och implementeraren `Makefile` med `sed -i`, och båda rapporterade det som en avvikelse
    från regeln efter provet i T217 (*Rättat i agentdefinitionerna efter provet*). Regeln att
    skriva med `Edit` och `Write` tas bort ur `.claude/agents/testskrivare.md` och
    `implementerare.md`. Områdena i punkt 3 gäller fortfarande: en subagent skriver bara i
    sitt eget område, med vilket verktyg som helst. Hooken prövar bara `Edit` och `Write`, och
    en skrivning med `Bash` utanför området är ett fel i arbetet, inte något att gå runt.
    Subagenten behöver inte rapportera ett skalkommando inom sitt område.

15. **Förutsättningarna kontrolleras före en fråga** (T418, issue #171, ägarens beslut
    2026-12-30). Huvudagenten bad ägaren bekräfta en rättelse i Sanity, fast sajten då inte
    läste från Sanity, så frågan behövdes inte. Innan huvudagenten föreslår en tolkning
    kontrollerar den i koden att förutsättningen stämmer, eller väntar på `utforskare`. Arbete
    som ägaren och sessionen kommer överens om utan task-id blir en rad i `tasks.md` eller en
    issue innan sessionen slutar.
16. **Ögonblicksbilden ändras av `testskrivare`** (T418, issue #171, ägarens beslut
    2026-12-30). Den är innehåll men ligger under `tests/data/`, där `implementerare` inte får
    skriva. Huvudagenten ber aldrig en roll om något som rollens gränser förbjuder.

**Prov av arbetssättet** (T217, PR #81, 2026-12-13). T216 byggdes med arbetssättet, från
dialogen till uppföljningen efter merge. Det tog 37 minuter från den nya grenen till merge,
ägarens svarstid inräknad.

| Subagent | Körningar | Tid per körning |
|----------|-----------|-----------------|
| `utforskare` | 1 | 49 s |
| `testskrivare` | 5 | 26–173 s |
| `implementerare` | 4 | 35–126 s |
| `forgranskare` | 1 | 129 s |
| `efterarbetare` | 3 | 15–35 s |

- *Formen höll.* Alla fjorton svar började med `Status:`, och inget var `kunde inte`.
- *Områdena höll.* Efter varje körning visade `git status` bara filer i subagentens eget
  område. Subagenterna sade själva till när arbetskopian hade ändringar som inte var deras.
- *`code_health_review` nådde implementeraren* i alla fyra körningarna, med 10,0 på de
  ändrade filerna. Huvudagenten behövde inte köra granskningen.
- *Hooken gäller subagenter som startas i samma session.* `scripts/omradesskydd.py`
  kopplades in mitt i sessionen och nekade sedan efterarbetarens `grep` i `tasks.md`.
  `gh issue create` med kod och flera rader i texten gick igenom i uppföljningen efter merge.
- *Flera läsningar gav utslag.* Implementeraren pekade ut luckor som testerna inte hade
  (skiftläget på macOS, `#` före ett citat i efterarbetarens kommandon), testskrivaren att
  `git diff` med filer utanför repot läser utan flagga, förgranskaren att hooken hade
  hindrat efterarbetaren från att lägga issues, och agentgranskningen att en kommentar
  sväljer radbrytningen efter sig.
- *Överlämningarna.* Fjorton körningar, omkring 640 000 token hos subagenterna, och tre varv
  genom testskrivaren och implementeraren efter det första (rester, förgranskningen,
  agentgranskningen). Det finns inga mätta tider för tidigare PR:er att jämföra med. En
  förgranskning och en agentgranskning räckte, och agentgranskningen hade ett fynd att
  rätta och ett förslag.
- *Ett tillägg till ett pågående uppdrag fungerade.* Implementeraren fick två röda tester
  till som meddelande medan den arbetade och tog med dem i samma svar.
- *Regeln för huvudagenten höll utan hook*, med ett gränsfall: huvudagenten löste en
  konflikt i en testfil vid ombaseringen på `main`. Ägaren beslutade 2026-12-13 att
  huvudagenten löser konflikter vid ombasering, också i kod och tester. Ingen hook behövs.
- *Efterarbetarens tillåtlista ändrades inte.* Kommandona på listan räckte för de tre
  uppdragen. Projektets id gick inte att hämta, eftersom `gh project view` inte står på
  listan och `$( )` nekas. Id:t står nu i agentdefinitionen i stället.
- *Inte visat: att subagenterna får `CLAUDE.md`.* Subagenterna hänvisade till regler i
  `CLAUDE.md`, men de har `Read` och kan ha läst filen själva. Provet skiljer inte de två
  fallen åt. Det prövas i T218, tillsammans med förladdningen av skills. *Visat i T218*: de
  får den, se punkt 11.
- *Inte prövat: specens belopp och texter ordagrant.* T216 har inga acceptansscenarier, så
  provet säger inget om ett uppdrag som bara pekar räcker för det. Det prövas på nästa
  uppgift i US2 (T221, ägarens beslut 2026-12-13).

Rättat i agentdefinitionerna efter provet:

- `efterarbetare` läser filer med `Read` och `Grep`. När hooken nekade `grep` i `Bash` bytte
  den inte verktyg, utan skrev av uppdraget i stället. Den vet nu också att nya issues
  hamnar på boarden av sig själva.
- `implementerare` och `testskrivare` skriver filer med `Edit` och `Write`. Implementeraren
  skrev två gånger en fil med ett eget Python-skript i `Bash`, som går förbi hookens
  sökvägsregler. Testskrivaren gjorde det inte, men samma lucka gäller den.
- `testskrivare` och `implementerare` vet att huvudagenten kan skicka ett tillägg medan de
  arbetar.

**Prov av specens belopp och texter** (T221, PR #92, 2026-12-13). Testerna för T062 och T219
skrevs med ett uppdrag som bara pekade: task-id, `fil:rad` till scenarierna i `spec.md`, till
kontraktet och till mönstren, och ägarens beslut ordagrant. Inga belopp eller texter stod i
uppdraget.

- *Det som finns i specen och kontraktet kom med ordagrant.* Beloppet 4 000 kr är från US1-1,
  meddelandet vid `pris_andrat` från kontraktets exempel, knapptexterna "Ja, skicka den här
  också" och "Nej, behåll den första" från `contracts/sajt.md` och T219, och felen per fält
  jämförs via text-id i `content/sv/ui.toml`.
- *Det som inte fanns någonstans testades inte.* Beskedet på sidan för möjlig dubblett, som
  US2-9 kräver, och tack-sidans besked saknade text-id. Testskrivaren skrev ingen egen
  formulering, utan tog upp det som en öppen fråga. Huvudagenten bestämde text-id:n
  (`mojlig_dubblett.besked`, `tack.besked`), och testskrivaren lade till tester i ett andra
  varv. Det fungerade, men luckan syntes först i svaret.
- *Slutsats:* ett uppdrag som bara pekar räcker för specens belopp och texter.
  Agentdefinitionen för `testskrivare` behöver inte rättas. Huvudagenten bör däremot leta efter
  texter som specen kräver men som saknar text-id redan innan testskrivaren startar, och
  bestämma id:n i uppdraget, så att det andra varvet inte behövs.

**Motivering**: Huvudagentens kontext hålls till issuen, specen och ägarens beslut. Testerna
skrivs och uppfylls av olika agenter, och ordningen syns i PR:ens commits. Kostnaden är
abonnemangstid för överlämningarna och att varje subagent läser in sig från början.

**Alternativ som övervägdes**: att huvudagenten inte skriver något alls i repot, med en
subagent per Spec Kit-steg (dialogen med ägaren och spec-dokumenten hör ihop, och en
återberättelse till en subagent kan tappa det ägaren sade), att huvudagenten får skriva allt
utom `src/` och `tests/` (otydligare gräns), en hook som nekar huvudagentens skrivningar (se
punkt 2), en enda byggare som skriver både test och kod (färre överlämningar, men en enda
tolkning av specen), en tredje subagent för refaktorering och kodhälsa (mer abonnemangstid per
PR, kan läggas till om implementeraren ofta lämnar fynd från CodeScene) och att huvudagenten
själv gör efterarbetet på boarden som i dag.

**Att verifiera i uppgifterna**:

- T217: att arbetssättet fungerar på en riktig issue. Att subagenterna får `CLAUDE.md`, håller
  sig till sina områden utan hook och svarar i den fasta formen, att ett MCP-verktyg i fältet
  `tools` (`mcp__codescene__code_health_review`) når implementeraren, hur många överlämningar och
  hur lång tid en PR tar jämfört med förut, och om uppdrag som bara pekar räcker för att
  testerna ska få specens belopp och texter ordagrant. Agentdefinitionerna är inte provkörda
  när beslutet skrivs. Resultatet står under *Prov av arbetssättet* ovan. Frågan om specens
  belopp och texter är flyttad till T221 (resultatet står under *Prov av specens belopp och
  texter* ovan), och frågan om subagenterna får `CLAUDE.md` till T218.

**Källa**: issue #73 och ägarens svar på fyra frågor i sessionen 2026-12-13 (vad huvudagenten
får skriva, hur regeln hålls, hur tester och implementation delas och vad efterarbetet
omfattar). R35 för subagenternas fält, statusraden och att subagenter får `CLAUDE.md`.
