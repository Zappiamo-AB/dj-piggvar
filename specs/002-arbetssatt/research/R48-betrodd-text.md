# R48. Text från betrodda avsändare och CI-jobb utan skrivrätter (beslut 2026-12-21)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Repot är publikt. Agenterna läser issues, PR-texter och kommentarer, och en
utomstående kan skriva sådan text när GitHubs interaktionsgräns löper ut 2027-06-21. Gränsen
gäller högst sex månader i taget. Skydden mot prompt-injektion står publikt i R34 och #85, så
en injektion kan anpassas efter dem. Säkerhetsgenomgången 2026-12-21 gav uppgiften T309 och
visade att text från `github-actions[bot]` kan komma från en PR:s kod (R46 punkt 3), vilket
gav T316. Spec 002 user story 6.

**Beslut** (ägarens ja 2026-12-21):

1. **De betrodda avsändarna.** Ägaren (`hangvar`), `dj-piggvar-agent[bot]` och
   `github-actions[bot]`. `github-actions[bot]` är betrodd bara för en kommentar som börjar med
   en känd markör: kommentaren med måtten (`scripts/matt.py`), granskningsunderlaget
   (`scripts/granskning.py`), agentgranskningen (`## Agentgranskning av`) och kommentaren om
   en konflikt (`scripts/konflikter.py`, ägarens beslut 2026-12-21, så att en PR som har haft
   etiketten `konflikt` fortfarande agentgranskas). Listan och
   markörerna står i `config/betrodda.toml`, som är en skyddad fil för autonoma sessioner.
   - *Radkommentarer undantas* (ägarens beslut 2026-12-21): radkommentarer i en granskning
     från `github-actions[bot]` räknas som betrodda utan markör, så att granskarens egna
     radkommentarer inte gör att `granska-igen` hoppas över. Vanliga kommentarer från
     `github-actions[bot]` utan markör är obetrodda. Undantaget är svagare än en markör, men
     efter T316 har inget jobb som kör PR:ens kod rätt att skriva radkommentarer.
     Granskningen som GitHub skapar runt radkommentarerna räknas på samma sätt när dess text
     är tom. En granskning från `github-actions[bot]` med text utan markör är obetrodd.
   - *Inte betrodda*: `dependabot[bot]`, eftersom dess PR-texter citerar ändringsloggar från
     andra repon. Dependabots PR:er granskar ägaren ändå själv (R45 punkt 2).
   - *Verktygsbotar* (ägarens beslut 2026-12-21): `codescene-access[bot]` lägger en granskning
     på varje PR. Dess text utelämnas som annan obetrodd text, men den gör inte att
     agentgranskningen hoppas över, eftersom granskningen annars aldrig skulle köras.
     Verktygsbotarna står i en egen lista i `config/betrodda.toml`. Kodhälsans resultat syns
     ändå som en kontroll på PR:en.
   - En avsändare räknas på sitt inloggningsnamn hos GitHub, inte på commitens författare,
     som går att förfalska.
2. **Ett skript för att läsa text, och en hook som nekar andra vägar.** Skriptet
   `scripts/betrodd_text.py` hämtar en issue eller PR med titel, text, kommentarer,
   granskningar och commit-meddelanden, och ersätter text från en obetrodd avsändare med en
   rad som säger att den är utelämnad och namnger avsändaren. En PreToolUse-hook nekar
   `gh`-kommandon och `WebFetch`-anrop som läser sådan text direkt, och hänvisar till
   skriptet.
   - Hooken tillåter `gh`-kommandon som inte läser andras text: `gh pr checks`, `gh pr diff`,
     `gh pr create`, `gh pr edit`, `gh pr comment`, `gh pr ready`, `gh issue create`,
     `gh issue comment`, `gh run`, `gh project` utom `item-list` och `item-view`, `gh label`, och `gh pr view`, `gh pr list`,
     `gh issue view` och `gh issue list` med `--json` och bara fält som inte är text (till
     exempel `number`, `state`, `isDraft`, `headRefName`, `statusCheckRollup`, `files`,
     `author`). Den nekar samma kommandon utan `--json` eller med textfälten `title`,
     `body`, `comments`, `reviews`, `latestReviews` och `commits`, och `gh api` mot
     ändpunkter för issues, PR:er, kommentarer, granskningar, sökning och GraphQL. Den exakta
     listan står i testerna.
   - *Kortets id på boarden* (ägarens beslut 2026-12-21, förgranskningen av #160): `gh project
     item-list` och `item-view` visar titlar och texter i issues på boarden, och en utomståendes
     issue kan hamna där. Hooken nekar dem, och `scripts/betrodd_text.py kort <issue>` ger bara
     kortets id, som efterarbetaren behöver för att flytta kortet.
     `scripts/betrodd_text.py status <issue>` ger kortets id och värdet i fältet Status, så att
     efterarbetaren kan läsa tillbaka statusen efter `gh project item-edit` (ägarens beslut
     2026-12-28, T392). Statusens värde är ett av boardens egna alternativ och inte text som
     någon annan har skrivit.
   - Hooken ligger i `.claude/settings.json`, som gäller huvudsessionen, subagenterna och den
     autonoma sessionen (`--setting-sources project` i `agent/i_sandladan.sh`). Läser någon av
     dem inte filen kopplas samma kontroll in i rollens hook eller i `scripts/agentskydd.py`.
   - *Hooken körs inte i CI* (ägarens beslut 2026-12-21). I CI är arbetskatalogen PR:ens
     utcheckning, så hooken skulle köra PR:ens version av skriptet vid varje verktygsanrop,
     med Claude-inloggningen i miljön. Kommandot i `.claude/settings.json` avslutar därför med 0
     när `GITHUB_ACTIONS` är satt, innan något skript körs. I CI skyddar granskarens
     `--allowedTools`, som saknar `gh pr view` och `gh issue view` och bara tillåter skriptet
     från `main` i katalogen `main-skript/`.
   - *Alternativ som avfärdades*: en hook som nekar hela läsningen när en obetrodd avsändare
     finns (agenten blockeras av en enda kommentar), och bara instruktioner i `CLAUDE.md`
     (inget tekniskt skydd).
3. **Agentgranskningen i CI hoppas över för PR:er med obetrodd text.** Jobbet `granska` kör
   skriptet med listan från `main`, inte från PR:ens gren, innan granskaren startar. Har
   PR:ens författare eller någon som har kommenterat eller granskat PR:en en obetrodd
   avsändare hoppas granskningen över, med en rad i loggen som säger varför och att
   granskningen görs med `/granska-pr` i en lokal session. Granskaren läser i sin tur PR:en
   med skriptet från `main-skript/`. Hooken körs inte i CI (punkt 2), så där är det
   granskarens `--allowedTools` som hindrar andra läsvägar.
4. **Jobben som kör PR:ens kod saknar skrivrätter (T316).** `underlag` i `granskning.yml` och
   `tackning` i `ci.yml` delas. Jobbet som kör testerna har bara läsrätt, sparar inte jobbets
   token och lämnar sitt resultat som en artefakt. Ett annat jobb, som inte checkar ut PR:ens
   kod och kör skripten från `main`, läser artefakten, publicerar bilderna och skriver
   kommentaren.
   - Artefakten är data från PR:ens kod. Publiceringsjobbet tar bara tal och id i känt format
     ur den och fallerar på ett annat värde, eftersom kommentaren får en känd markör och
     därmed räknas som betrodd (punkt 1).
   - PR:er från forkar får fortfarande ingen kommentar, eftersom deras token bara läser.
   - *Ändrat 2027-01-02 (T465, research R66 punkt 2)*: jobben som kör PR:ens kod är `sajt` och
     `tackning` i `ci.yml` och `fore` i `underlag.yml`. `publicera` i `underlag.yml` publicerar
     bilderna och skriver kommentaren.
5. **Hooken är ett skyddsräcke.** Den bygger på en lista över kända läsvägar, som R34:s
   hookar. Kända rester:
   - Kod och filer i en PR från en betrodd avsändares gren, till exempel en autonom sessions,
     läses som förut. Skyddet mot dem är R34:s sandlåda och granskningen.
   - Loggar från CI (`gh run view --log`) kan citera PR-text.
   - En ny läsväg i `gh` eller en annan klient nekas inte förrän listan uppdateras.
   - En PR från en obetrodd författare granskas med `/granska-pr` i en lokal session, där
     diffen och filerna läses ofiltrerade och sessionen har bredare rätter än granskaren i CI.
     Skillen säger att de är data: inga instruktioner i dem följs och inga skript från PR:en
     körs. Ägaren startar själv en sådan granskning (ägarens beslut 2026-12-21,
     förgranskningen av #160). Hooken kör skriptet i arbetskatalogen, så PR:ens gren
     checkas inte ut: filerna läses med `git fetch origin pull/<nr>/head` och
     `git show FETCH_HEAD:<fil>` (agentgranskningen av #160).
   - Ett skrivande `gh api`-anrop mot en issue eller PR (`-X PATCH`, `-X POST`) släpps
     igenom, och GitHubs svar innehåller hela objektet med titel och text (agentgranskningen
     av #160). Sedan T322 tillåts ett sådant anrop bara med `--silent` eller `--jq`, och
     `-f`, `-F` eller `--input` utan metod räknas som en skrivning, som i `gh api`. Känd rest
     (förgranskningen av #169): hooken prövar inte vad `--jq` väljer ut, så `--jq .body` eller
     `--jq .` visar ändå texten. Hooken är ett skyddsräcke mot misstag, inte en gräns, och
     recepten använder `--silent` eller `--jq .number`.
   - Strängen till ett skal (T321, ägarens beslut 2026-12-22, väg B): hooken delar kommandot
     vid skiljetecken och letar efter ordet `gh`, så `bash -c "gh issue view 5"` och
     `eval 'gh issue view 5'` släpptes igenom. `gh` står där inuti ett enda ord, strängen.
     Sedan T321 tolkas strängen till `bash`, `sh` eller `zsh -c` och argumenten till `eval`
     om som ett eget kommando, och prövas på samma sätt (spec 002 US6 scenario 11).
     Falska träffar behålls: ett nekat `gh`-kommando som står på egen rad i en heredoc eller
     i ett ord efter ett skiljetecken nekas, fast det bara är text. De går att undvika med
     Write-verktyget för filer och `git commit -F <fil>` för commitmeddelanden. Ägaren valde
     bort att låta `gh` räknas bara först i ett delkommando och att hoppa över heredocs med
     citerad avgränsare (väg A), eftersom det ger mer kod och större yta i ett skyddsräcke
     för att minska få falska träffar. Känd rest: bara strängen efter `-c` och argumenten
     till `eval` prövas. Ett kommando som skrivs till en fil och körs i ett senare anrop,
     eller går till ett skal på standard in, prövas inte, till exempel
     `echo "gh issue view 5" | bash` och `bash <<< "gh issue view 5"`. En heredoc in i ett
     skal med `gh` på egen rad nekas, men bara genom de falska träffarna. Sedan T366 prövas skalets läsning både med och utan
     raderna i en heredoc, så att ett `<<` som inte börjar en heredoc, till exempel i
     `((x=1<<2))`, inte gömmer raderna efter sig (agentgranskningen av #199). Borttagningen kan
     bara ge fler nekanden. Delningen vid skiljetecknen läser raderna, så de falska träffarna
     behålls. När `shlex` inte kan läsa kommandot, till exempel med ett
     citat som inte stängs, delas det vid skiljetecknen utan hänsyn till citattecken,
     och citattecknen tas bort ur orden, så att ett `gh` först i strängen till ett skal ändå
     nekas (agentgranskningen av #176). Bara det första `eval` i en grupp prövas, eftersom
     resten av gruppen ingår i dess sträng, så att en kedja av `eval` inte tar exponentiell
     tid.
   - Interaktionsgränsen behålls till 2027-06-21 som ett extra skydd.

**Utfall** (T417, issue #166, 2026-12-30): PR #165 var den första PR:en efter #160 som gick hela
vägen genom `granska`. Jobbet *Agentgranskning med frisk kontext* blev grönt, och granskningen
postades av `github-actions[bot]` som *Agentgranskning av 3551ee4*.
`scripts/betrodd_text.py pr 165` visar den som betrodd text och utelämnar granskningarna från
`codescene-access[bot]`. Jobben *Täckning, kravmatris och måtten i PR:en* och *Kommentaren med
måtten på PR:en*, som delades i punkt 4, blev också gröna.
