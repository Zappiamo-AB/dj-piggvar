# R37. Större PR:er, efterarbete utan meddelande och färre krockar (beslut 2026-12-14)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Issue #103. Ägaren gjorde tre iakttagelser om arbetssättet:

1. PR:erna blir små i förhållande till den overhead ägaren har för varje PR.
2. Ägaren måste skriva "PR #X är mergad" för att efterarbetet ska göras (R36 punkt 6).
3. PR:erna krockar ofta i `tasks.md` och andra filer som Spec Kit använder.

Siffror från `main` före beslutet: av 52 commits från 2026-12-12 till 2026-12-14, utöver
avbockningarna, var ungefär hälften `docs` och `ci` om arbetssättet och 18 `feat`.
`tasks.md` hade ändrats i 104 commits, `research.md` (2 584 rader) i 55 och `CLAUDE.md` i 28.
Fas 8 i spec 001 hade 74 uppgifter, de flesta om arbetssättet.

**Beslut** (ägarens svar 2026-12-14):

1. **En PR är en vertikal skiva.** När PR:en är mergad fungerar minst ett acceptansscenario hela
   vägen, med bevis enligt R30. Det är *tracer bullets* i The Pragmatic Programmer (R28): en
   tunn väg genom alla lager som fungerar, i stället för ett lager i taget. Ägaren och
   huvudagenten väljer skivan i dialogen i början (R36 punkt 1), och alla uppgifter som behövs
   för scenarierna följer med: domän, adapter, mall, texter och tester. Rättelser av
   arbetssättet som dyker upp under arbetet följer med i den feature-PR som pågår när det går.
   *Undantag*: en rättelse som behövs för att `main` ska gå att driftsätta får en egen PR.
2. **Efterarbetet behöver inget meddelande.** En hook i Claude Code kan inte märka en merge,
   eftersom den sker på github.com. I stället:
   - *Det som CI redan gör kontrolleras inte längre av en agent.* *Bocka av* bockar av, skriver
     framdriften och fältet Framdrift (R33). Misslyckas arbetsflödet får den som mergade
     GitHubs vanliga avisering om en misslyckad körning.
   - *Boardens inbyggda arbetsflöden flyttar korten.* *Item closed* var redan påslaget och
     flyttar en issue som stängs med `Closes #n` till Done. *Pull request linked to issue*
     slås på (T236) och flyttar issuen till Review när en PR länkas till den. GitHub länkar
     bara med nyckelord som `Closes` och `Fixes`, inte med `Refs`. En PR som har `Refs #n`
     behöver därför fortfarande uppdraget *Flytta #n till Review*.
   - *Uppskjutna fynd blir issues före merge.* Efterarbetaren lägger dem i inkorgen med
     uppdraget `Uppskjutna fynd i #<pr>` innan huvudagenten kör `gh pr ready`, så att inget
     återstår efter merge. Uppdraget `Efter merge av #<pr>` tas bort.
3. **Spec Kit-filerna checkas in, men delas upp.** Mallarna och skripten i `.specify/` krockar
   aldrig. Krockarna kommer från innehållet, och det är specen och beviset för arbetssättet,
   så det ska vara versionshanterat. Två ändringar:
   - *Spec 002 för arbetssättet.* Uppgifterna och besluten om arbetssättet flyttas från spec
     001 till `specs/002-arbetssatt/`. Ett arbete på en user story i 001 krockar då inte med
     ett arbete på processen. Gränsen står i [spec.md](../spec.md), *Gränsen mot spec 001*.
     Ägaren avgjorde gränsfallen: produktens steg i `ci.yml` och `deploy.yml`, Sanity-flödena,
     T166, T135 och T006 stannar i 001, och så gör R15, R17 och R28. CI-verktygen och
     grindarna (T167, T191, T225, T228, T174), publiceringen av designsystemet (T183, T187)
     och T221 flyttas till 002, och så gör R30 och R32–R36. Numren behålls, så att
     hänvisningar som "research R33" och "T169" fortsätter att gälla.
   - *En fil per beslut.* Besluten står i `research/Rnn-namn.md`. Två PR:er krockar då bara
     när de ändrar samma beslut. `research.md` finns kvar som index, eftersom Spec Kits
     skript och skills (`check-prerequisites.sh`, `speckit-plan`) räknar med en fil med det
     namnet. Ett nytt beslut får en egen fil och en rad i indexet.
4. **Uppgifts-id är unika i hela repot.** Med två `tasks.md` skulle `nasta` börja om per fil,
   och *Bocka av* vägrar bocka av ett id som är öppet i två filer (`OtydligtId`). Därför:
   - `scripts/uppgifter.py nasta` räknar med alla `specs/*/tasks.md`, på `main`, i
     arbetskopian, i öppna PR:er och i alla lokala worktrees. Sökvägen som argument blir
     valfri (T237).
   - `scripts/konflikter.py` räknar ett id som redan finns i en annan specs `tasks.md` som en
     krock. Testet `test_samma_id_i_en_annan_specs_tasks_ar_ingen_krock` fastställde det
     motsatta och skrivs om, som följd av beslutet (T238).
   - Testet för unika id jämför alla filer, inte bara en fil i taget (T238).
   - Research-numren hittas också när beslutets filnamn har å, ä eller ö, som git annars
     citerar, både på `main` och i en PR:s diff. Bara ett beslut som diffen tar bort eller
     byter namn på räknas bort från `main`. Ett beslut som bara ändras räknas kvar, så att ett
     nytt beslut med samma nummer ger en krock (T416, issue #168, ägarens beslut 2026-12-30).
     Ett beslut som döps om till ett nytt nummer räknas som nytt, också utan ändrat innehåll.
5. **Boarden får kort för spec 002**, ett per fas med titeln `[002] Fas n: …` och en länk till
   avsnittet i `tasks.md`, så att *Bocka av* skriver framdriften (T239). Fas 1 är klar och
   stängs direkt. Fas 8 i spec 001 får färre uppgifter i sin framdrift.
6. **De läsande rollerna får en spärrlista i stället för en tillåtlista** (T240, ägarens
   beslut 2026-12-14 under arbetet med #107). Gäller `forgranskare` och `utforskare`
   (`scripts/subagentskydd.py`) och `efterarbetare` (`scripts/omradesskydd.py`).
   `testskrivare` och `implementerare` ändras inte.

   *Underlag*: 117 körningar av subagenter i alla worktrees för dj-piggvar, 2026-12-12 till
   2026-12-14. Förgranskaren nekades 53 gånger på 950 verktygsanrop och efterarbetaren 19 på
   318. Testskrivaren nekades 6 gånger, varav 5 var avsiktliga prov i T203, och
   implementeraren en gång. Orsakerna, de vanligaste först:
   - `\` inom dubbla citattecken, till exempel `grep -n "def \|avsnittet"`. Det är det vanliga
     sättet att skriva "eller" i ett mönster, och hooken nekade det (R35 punkt 2, *Kända
     rester*). Förgranskaren av #107 nekades 8 gånger, de flesta av det skälet.
   - Läsning av den egna utdatan. När utdatan från till exempel `gh pr diff` är stor sparar
     Claude Code den under `~/.claude/projects/…/tool-results/`, och hooken tillät bara filer
     i repot. Agenten kunde alltså inte läsa resultatet av sitt eget kommando.
   - Flaggor och mönster i `grep` som inte stod på tillåtlistan, till exempel ett mönster som
     börjar med `-`.
   - Kommandon som inte stod på listan: `git grep`, `git show` med `;`, `$(…)` och pipes.

   De nekade anropen kostade i sig omkring 14 000 tokens. Den större kostnaden var omvägarna:
   nya försök, hela filer lästa med `Read` och kontroller som förgranskaren skrev att den
   inte kunde göra.

   *Ägarens motivering*: säkerhetsvinsten är försumbar, eftersom huvudagenten har samma
   `Bash` utan hook. Det stämmer med R36 punkt 3: hookarna är skyddsräcken mot misstag, inte
   en gräns mot en agent som försöker gå runt dem. Gränsen i en autonom session är sandlådan
   (R34).

   *Beslut*:
   - `Bash` tillåter läsande kommandon med valfria flaggor, pipes, `&&`, `;`, `$(…)` och
     citattecken, till exempel `grep`, `rg`, `git grep`, `git show`, `git log`, `git diff`,
     `git ls-tree`, `cat`, `head`, `tail`, `sed -n`, `wc`, `ls`, `find`, `jq`, `sort`, `uniq`
     och läsande `gh`. Sökvägar prövas inte.
   - `Bash` nekar det som ändrar repot, GitHub eller filer, i varje led i en kedja eller pipe
     och i `$(…)` och backtick. Ett ord inom citattecken som bara är text, till exempel
     mönstret i `grep -n "git push" CLAUDE.md`, räknas inte som ett kommando:
     - skrivande `git`: `commit`, `push`, `merge`, `rebase`, `reset`, `checkout`, `switch`,
       `stash`, `tag`, `fetch` till en lokal gren (`git fetch origin main:main`),
       `--upload-pack` och `git diff --output`,
     - `gh` med andra underkommandon än de läsande (`view`, `list`, `diff`, `checks`,
       `status`, `search`, `field-list`, `item-list`, och `gh api` med metoden GET). Det
       nekar till exempel `gh pr merge`, `close`, `ready`, `create`, `edit`, `comment` och
       `review`, `gh issue close`, `delete` och `comment`, `gh run rerun` och `gh api` med
       `-X`/`--method` annat än GET eller med fält (`-f`, `-F`, `--field`, `--raw-field`)
       utan `-X GET`. Efterarbetaren får dessutom `gh issue create` och
       `gh project item-edit`, som förut, men inte med alternativet Done i fältet Status
       (T442, *Ändrat 2027-01-01* nedan),
     - `rm`, `mv`, `cp`, omdirigering till fil (`>`, `>>`; `2>/dev/null` och `2>&1` tillåts),
       `tee`, `sed -i` och `sed --in-place`, `find -exec`, `-execdir`, `-ok` och `-delete`,
       och flaggorna som kör ett kommando eller skriver en fil i ugrep och rg (`--filter`,
       `--pre`, `--save-config`), samma slags fall som `find -exec`.
   - Kommandon som varken står här eller ändrar något tillåts, till exempel `uv run pytest`,
     `make check` och `python3` som läser. Det är en spärrlista, inte en tillåtlista.
   - `Read`, `Grep` och `Glob` får för förgranskaren och utforskaren läsa i repot, i
     sessionens `tool-results/` och i sessionens scratchpad. Sessionen känns igen på fälten
     `session_id` och `transcript_path` i hookens indata. Efterarbetarens `Read` prövar inga
     sökvägar, som förut.

   *Ändrat 2027-01-01* (T442, issue #86): efterarbetaren sätter aldrig Status Done, eftersom
   Done stänger issuen. Ingen behöver det sedan punkt 2: *Item closed* flyttar en stängd issue
   till Done. Hooken ser inte uppdraget och kan därför inte avgöra om Done är tillåtet, så den
   nekar alltid. Den känner igen alternativets id på boarden (`079a49db`). Om alternativen
   i fältet Status skapas på nytt får Done ett nytt id, och då behöver konstanten i
   `scripts/omradesskydd.py` ändras.

   *Kända rester*: spärrlistan går att komma runt, till exempel med `| sh` eller ett skript i
   ett annat språk. Det är avsiktligt och stämmer med motiveringen ovan. `Bash` kan också
   läsa filer utanför repot, till exempel `~/.aws`, fast `Read` inte kan det. Skyddet mot att
   en text i en PR får en subagent att återge en hemlighet (R35 punkt 2) är därmed borta
   för `Bash`.

   *Fler kända rester efter förgranskningen av #107* (ägarens beslut 2026-12-15: "Vi kan
   skriva båda som känd rest. Återigen är inte risken större i en subagent än i
   huvudagenten."):
   - Spärrlistan är exemplen ovan, inte allt som ändrar något. `git rm`, `git restore`,
     `git clean`, `git pull`, `git add`, `git cherry-pick`, `git branch -D`,
     `git worktree remove`, `git config` med ett värde, `touch`, `mkdir`, `ln` och `chmod`
     tillåts.
   - Hooken prövar det första ordet i varje led. Ett kommando efter ett skalord (`do`,
     `then`, `else`, `{`, `!`, `time`) eller ett omslagskommando (`xargs`, `env`, `command`,
     `nohup`, `nice`, `exec`, `sudo`) prövas inte, till exempel `… | xargs rm` och
     `env git push`.

**Alternativ som övervägdes**:

- *Att inte checka in Spec Kit-filerna.* Löser inte krockarna, som kommer från innehållet.
  Specen och uppgifterna är det som gör repot till ett bevis för arbetssättet.
- *En hook eller `/loop` i en lokal session som bevakar mergen.* Kräver en session som är
  igång och kostar tokens för något som CI och boarden redan gör.
- *Ett eget arbetsflöde i GitHub Actions som flyttar korten.* Behövs inte, eftersom boardens
  inbyggda arbetsflöden räcker. Det skulle också kräva `PROJEKT_TOKEN` i ett nytt jobb.
- *Ett eget id-prefix per spec* (till exempel A001 i 002). Skulle bryta hänvisningarna till de
  flyttade uppgifterna och kräva ändringar i alla reguljära uttryck för id.
- *`research/` utan index.* Spec Kits skript ser då inte besluten, och `/speckit-plan` skulle
  skapa en ny `research.md`.

**Kända rester**:

- `git log --follow` på en beslutsfil visar inte historiken från före uppdelningen. Den finns
  i `git log -- specs/001-webbplats-pris-bokning/research.md`.
- Spec Kits mallar och skills beskriver fortfarande `research.md` som en fil. Huvudagenten
  skriver nya beslut som egna filer, enligt punkt 3.
- Mätningen i spec 002 SC-001 och SC-003 görs för hand efter tio PR:er.
