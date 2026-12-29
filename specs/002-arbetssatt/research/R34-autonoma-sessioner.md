# R34. Autonoma agentsessioner med skyddsräcken (beslut 2026-12-13)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: I dag godkänner ägaren agentens verktygsanrop ett i taget. Det gör looparna
långsamma, och ägaren har cirka 8 timmar i veckan. Målet är att en session arbetar självständigt
från uppgift till öppen PR och bara stannar när frågan är ägarens: krav, priser, principer och
sådant som kostar pengar eller påverkar produktionen. Säkerheten och kvaliteten får inte bli
sämre än i dag.

**Utgångsläge** (kontrollerat 2026-12-13): repot har ingen `.claude/settings.json` och inga
hooks. `nono` 0.83.0 är installerat. Rulesetet på `main` kräver PR och fyra gröna kontroller,
men **noll godkännanden**. Agenten arbetar med ägarens GitHub-inloggning och kan alltså själv
merga en grön PR, och merge till `main` driftsätter. Sessionerna körs i git-worktrees via Orca.
En worktree har sina git-data i huvudrepots `.git`, som delas med alla andra sessioner.

**Hotbild**: tre saker kan gå fel, i fallande allvar.

1. **Agenten luras av text den läser** (en webbsida, ett issue, ett beroende) och skickar ut
   hemligheter eller ändrar något utanför uppgiften. Skadan går inte att ta tillbaka.
2. **Agenten når produktionen**: merge till `main`, AWS-anrop eller ändrade arbetsflöden i CI.
3. **Agenten förstör lokalt arbete**, till exempel med `git reset --hard` eller `rm -rf`. Det är
   det minst allvarliga, eftersom allt som är pushat finns kvar på GitHub.

**Beslut**: fyra lager, där varje lager antar att de andra kan brista.

1. **GitHub är gränsen mot produktionen.** Agenten får en egen identitet: **en GitHub App som
   ägs av organisationen** och är installerad bara på det här repot. Alla sessioner delar appen
   och skiljs åt med gren och PR. Appen får läsa och skriva innehåll, PR:er och issues samt
   organisationens projekt (Status på boarden), men inte arbetsflöden, så GitHub nekar en push
   som ändrar `.github/workflows/`. PR:erna skapas av `<appens namn>[bot]`. En PR som
   agenten har skapat eller pushat till går inte att merga förrän ägaren har godkänt den
   senaste commiten. Det här lagret ligger utanför agentens dator och går inte att kringgå
   lokalt.
   - *Statusen Ägarens godkännande* (ändrat 2026-12-13, T200): kravet är en status som
     rulesetet `main` kräver, inte GitHubs egen regel om godkännande.
     `.github/workflows/agarens-godkannande.yml` kör `scripts/agarens_godkannande.py` från
     `main` när PR:en uppdateras och när en granskning lämnas. Statusen är grön direkt när en
     ägare har skapat PR:en och bara ägare har pushat till grenen. Annars är den röd tills en
     ägare har godkänt den senaste commiten, så en ny push kräver ett nytt godkännande. Ägare
     är den som har rollen administratör i repot. Godkännanden från appar räknas inte.
   - *Vem som har pushat* läses från grenens aktivitet hos GitHub
     (`GET /repos/.../activity?ref=…`). Prövat 2026-12-13 med ägarens inloggning på en
     tillfällig gren: en commit via contents-API:t och en flytt av grenen via git-data-API:t
     syns båda som `push` med rätt aktör, precis som `git push`. Att samma sak gäller appens
     token prövas i T195, innan någon autonom session körs.
   - *Varför inte GitHubs regel om godkännande*: den prövades först (rulesetet
     `main-godkannande`). Organisationen har en medlem, och ingen kan godkänna sin egen PR, så
     ägarens egna PR:er gick bara att merga genom att gå förbi regeln, och det valet finns inte
     i Orca. Regeln *Restrict updates* prövades också. Den låste knappen både i Orca och på
     GitHub, trots undantaget för administratören.
   - *Bara det här arbetsflödet kan sätta statusen*: inget annat arbetsflöde har
     `statuses: write`, appen har inte den rätten, och rulesetet kräver att statusen kommer
     från GitHub Actions. Appen kan inte ändra arbetsflödet, och skriptet tas från `main`.
   - *Agentgranskningen räknar inte statusen* (#60, T195): granskningen hoppar över en PR med en
     röd obligatorisk kontroll. Statusen är röd på agentens PR:er tills ägaren har godkänt,
     och ägaren vill läsa granskningen före godkännandet. Väntesteget i
     `agentgranskning.yml` bortser därför från *Ägarens godkännande*. Felet hittades vid
     provet med appens token.
   - *Känd rest*: appen har skrivrätt och kan därför merga en PR vars kontroller är gröna.
     Dit hör en PR som ägaren har skapat och som agenten inte har rört. Det som då når `main`
     är ägarens egen kod med grön CI, men tidigare än ägaren valde. Hos GitHub går det inte
     att skilja på vem som mergar utan att låsa knappen för ägaren. Det stoppas i stället på
     datorn: nonos proxy nekar anropet för merge, och agenten ser aldrig appens token.
   - *Vad en gren från agenten kan göra i CI*: arbetsflödena kör grenens kod innan ägaren har
     godkänt, och `granskning.yml` har `contents: write`. Produktionen är ändå skyddad:
     AWS-rollen litar bara på `refs/heads/main`, och appen kan inte ändra arbetsflödena. En
     gren kan alltså som mest skriva till andra grenar än `main` i repot.
   - *En hemlighet nås av text från grenen*: flödena använder inga hemligheter utom
     `CLAUDE_CODE_OAUTH_TOKEN` i agentgranskningen (R32), som är inloggningen till ägarens
     Claude-abonnemang. Granskaren läser grenens diff, så text därifrån kan försöka lura den.
     Skyddet är att appen inte kan ändra arbetsflödet, att granskaren läser `.claude/` från
     `main` (R32 punkt 4) och att den bara har verktyg för att läsa och för att kommentera
     PR:en. Inloggningen ligger i granskarens miljö under körningen. Action:ens egen
     spärrlista (`restrict_untrusted_prs`) lägger inte till något skydd här, eftersom den gäller
     kommandon som ändå inte är tillåtna. Två vägar är inte prövade: att granskaren läser sin
     egen miljö med filverktyget och skriver ut den i en kommentar, och att ett tillåtet
     git-kommando får skriva till gits konfiguration. T205 prövar dem och härdar granskningen,
     **innan någon autonom session öppnar en PR**. De lokala proven och härdningen står under
     *Härdning av agentgranskningen*.

     *Tillägg 2026-12-27 (PR B för US4, ägarens beslut):* `sanity.yml` (spec 001, R31) har
     hemligheten `SANITY_TEST_TOKEN`, med skrivrätt till testprojektet i Sanity, och kör testkod
     från grenen. Jobbet hoppar därför över körningar som appen har startat
     (`github.triggering_actor`), så att ingen kod som en autonom session har skrivit når
     tokenen. Jobbet hoppar också över PR:er som appen har öppnat, även när ägaren eller
     huvudagenten pushar till grenen eller öppnar PR:en igen (agentgranskningen av #213). Appens
     PR:er prövas mot Sanity i nattkörningen på `main` efter merge, eller när ägaren har läst
     koden och startar arbetsflödet för hand på grenen (`workflow_dispatch`). Fallerar
     nattkörningen öppnar arbetsflödet en issue, eller kommenterar den som redan är öppen, så
     att felet inte bara syns i Actions. Det görs med `GITHUB_TOKEN` och rättigheten
     `issues: write`, utan någon annan hemlighet.
2. **Sandlådan är gränsen på datorn.** Varje autonom session startas med `nono` och en profil
   som versioneras i repot. Sandlådan gäller allt som sessionen startar: Bash, skript som agenten
   själv skriver och lokala MCP-servrar.
   - *Skrivrätt*: sessionens worktree, huvudrepots `.git`, en temp-katalog och en egen
     konfigurationskatalog för Claude Code (`CLAUDE_CONFIG_DIR`), där sessionsdata hamnar.
   - *Bara läsning*: verktygskedjan (uv, npm, Playwrights webbläsare, Homebrew) och
     git-konfigurationen.
   - *Ingen åtkomst*: `~/.aws`, `~/.ssh`, nyckelringen, webbläsardata och skalets historik.
     Principen är att det inte ska finnas något värt att stjäla inne i sandlådan.
   - *Ägarens `~/.claude`*: ingen åtkomst. Där finns inställningar, hooks, skills och minne som
     gäller alla sessioner, också dem utanför sandlådan, så skrivrätt dit vore en väg ut. Där
     finns också andra sessioners historik. Den egna konfigurationskatalogen ger dessutom en
     session utan anslutningarna från claude.ai. Nonos färdiga grupp `claude_code_macos`
     används inte, eftersom den ger skrivrätt till hela nyckelringen.
   - *Claude Codes inloggning*: abonnemangets inloggning ligger i nyckelringen, som sandlådan
     nekar. Förslaget är en token från `claude setup-token` i 1Password, som nonos proxy lägger
     på anropen till Anthropic på samma sätt som för GitHub. Då finns inte heller inloggningen
     i sandlådan. Om Claude Code inte fungerar så prövas i T196. Går det inte måste token in i
     sandlådan, och det skrivs då in här som en känd risk: Anthropic står på nätverkslistan,
     och token ger tillgång till abonnemanget.
   - *Skrivskyddat inne i det skrivbara*: `.claude/`, `.mcp.json`, hookskripten samt `hooks/`
     och `config` i `.git`. Git kör krokar och inställningar därifrån även när ägaren eller Orca
     kör git utanför sandlådan, så skrivrätt dit vore en väg ut. På macOS kan nono neka en
     sökväg inne i en tillåten katalog (`filesystem.deny`), på Linux går det inte. Hur en
     sökväg görs läsbar men inte skrivbar prövas i T196.
   - *Det som körs utanför sandlådan*: `agent/start.sh`, `scripts/agentstart.py` (kontrollerna
     före start, sedan T210), `scripts/agentprofil.py` (som skapar nono-profilen) och
     `scripts/agenttoken.py`
     körs aldrig från worktreen, där sessionen har skrivrätt, och läses inte heller genom
     huvudrepots `.git`. Där kan en session peka om `origin/main`, och nästa session skulle då
     köra dess kod utanför sandlådan. Filerna körs i stället från **en egen klon av `main`**
     som ingen sandlåda når, varken klonens filer eller dess `.git`. Starten hämtar `main`
     från GitHub till klonen och **avbryts om hämtningen misslyckas**. Det är samma princip som
     i R32 punkt 4: en session kan inte ändra sina egna regler, och en ändring gäller först när
     ägaren har mergat den. Filerna står också i hookens lista över skyddade filer.
   - *Nätverk*: bara värdar på en lista (Anthropic, GitHub, PyPI, npm och CodeScene) genom nonos
     proxy. Listan tas fram genom att köra `make check` i sandlådan och läsa nonos logg.
   - *GitHub genom proxyn*: appens privata nyckel ligger i 1Password, i ett eget valv. Nonos
     proxy kör `scripts/agenttoken.py` **utanför sandlådan** (`credential_capture`). Skriptet
     läser nyckeln med `op read`, signerar med `openssl` och byter mot en token som gäller en
     timme och bara det här repot. Proxyn sparar token i minnet och lägger på den på anropen,
     så agenten ser varken nyckel eller token. Proxyn har regler per metod och sökväg och nekar
     anropen för merge, rulesets och hemligheter även om en hook kringgås.
   - *1Password*: ingen åtkomst till 1Passwords uttag. Annars kan en session köra `op` och få
     upp en fråga om Touch ID, som är lätt att godkänna av vana.
   - *Orca*: ingen åtkomst till Orcas uttag i `~/Library/Application Support/orca`. Med
     kommandot `orca` kan en session annars skriva i en terminal utanför sandlådan
     (`orca terminal send`) eller skicka mejl (`orca gmail send`).
3. **Hooks är policyn.** En PreToolUse-hook anropar ett Python-skript med tester
   (`scripts/agentskydd.py`). Starten kopplar in den från klonen av `main` med `--settings`,
   inte från `.claude/settings.json` i worktreen (ändrat 2026-12-13, se *Prov av hooks*).
   En hook läser bara anropet och kan kringgås med ett
   skript som agenten skriver själv. Därför är hooks skyddsräcken, inte gränsen. De gör tre saker:
   - **Nekar förstörande kommandon**: `git reset --hard`, `git clean`, `git push --force`,
     `git push --delete`, `git branch -D`, `git stash` utom `list` och `show`, `rm -rf` utanför worktreen,
     `gh pr merge`, `gh api` mot rulesets, hemligheter, merge och GraphQL, `orca`, `op`,
     `claude` och `nono` samt `aws` och `cdk deploy`. `uv add` och `npm install <paket>` nekas
     också, eftersom ett nytt beroende är ägarens beslut.
   - **Gör kravgränsen mekanisk**: skrivning till `spec.md`, `constitution.md`,
     `config/prisregler.toml`, `docs/doman/ordlista.md`, `infra/`, hela `.github/`
     (appens spärr hos GitHub gäller bara arbetsflödena, men CI kör också
     de sammansatta åtgärderna),
     hela `.claude/` med granskningsinstruktionen, skydden själva (`scripts/agentskydd.py`, `scripts/agenttoken.py`,
     subagenternas `scripts/subagentskydd.py` (R35), startskriptet och nono-profilen) och verktygens konfiguration (ruff, mypy, import-linter
     och täckningsgränsen i `pyproject.toml`, `biome.json`, `frontend/tsconfig.json` och
     `Makefile`, samt beroendena i `package.json`) nekas med beskedet att fråga ägaren. Agenten kan alltså inte ändra ett
     krav eller sänka en grind för att bli klar.
   - **Håller kvar katalogerna ovanför det skyddade** (T408, ägarens beslut 2026-12-29, issue
     #229): katalogerna ovanför de skyddade filerna och katalogerna hör till skyddet.
     Hooken nekar att de flyttas, byts ut eller tas bort, också `specs/` och varje specs katalog.
     Sandlådan nekar detsamma för katalogerna i listan och för worktreens rot. Bara katalogen
     själv skyddas, inte innehållet, så oskyddade filer i den går att skriva som förut. En sådan
     katalog som saknas skapas av ägaren, inte av en session. Listan räknas fram på ett ställe
     (`scripts/agentskyddat.py`) ur hookens skyddade filer och kataloger, och hooken och profilen
     använder samma lista. Förs över från projektmallen 1.19.0.
     `git checkout`, `git restore` och `git reset` får inte hämta en sådan katalog, eller
     worktreens rot, från en annan version än `HEAD` och indexet (agentgranskningen av #233).
     `git restore .` och `git checkout HEAD -- config` går alltså.
     Proven i en riktig sandlåda körs lokalt. De hoppas över i CI, som saknar nono, och i en
     autonom session, eftersom nono inte startar inne i nono (prövat 2026-12-29, nono 0.84.0).
   - **Prövar jokertecken** (T408, ägarens beslut 2026-12-29, ett tillägg till mallen): en
     sökväg med `*`, `?`, `[…]` eller klamrar (`{a,b}`) jämförs med det skyddade som mönster,
     utan att läsa disken. Kan mönstret träffa något skyddat, eller en katalog som ska stå kvar,
     nekas kommandot. `*` och `?` räknas också som en punkt först i namnet, och ett intervall
     (`{a..z}`) räknas som `*`. När `cp` kopierar innehållet i en katalog (`src/.` eller `src/`)
     räknas namnen i målet som `*`. I git går jokertecknen också över `/`, och ett argument med
     gits egen skrivning (`:` först, eller bakstreck) nekas.
     Det som inte går att pröva nekas: `..` efter ett led med jokertecken, `cd` till ett
     jokertecken, ett ord följt av en parentes (men inte `$(…)`), fler än 64 alternativ i ett ord och en prövning
     som tar mer än fem sekunder. Regeln gäller de här formerna. Hooken är fortfarande ett
     skyddsräcke och inte en tolk för hela skalet (acceptansnivån från T199).
   - **Begränsar MCP**: bara CodeScene-MCP:n är tillåten i en autonom session. Anslutningarna
     från claude.ai (Gmail, Drive, Calendar, Docs) körs i molnet och ser inte sandlådan, så de
     stängs av i profilen och nekas dessutom på verktygsnamn (`mcp__claude_ai_*`).
     `mcp__aws-mcp__*` nekas helt, eftersom ett skript där kan ändra resurser.
4. **Kvalitetsgrindarna är desamma som i dag.** En Stop-hook kör `make check` och låter inte
   sessionen avsluta på rött, utom i de två fallen under *Så slutar en session*. CI, CodeScene och agentgranskningen med frisk kontext (R32) gäller
   oförändrat. Ägaren läser PR:en, granskningen och bevisen (R30) i stället för varje verktygsanrop.

**Start från Orca**: Orca 1.4.308 har ingen inställning för att lägga ett kommando runt agenten
när den startas som chatt. En autonom session startas därför som terminal med ett startskript:
`orca terminal create --worktree <worktree> --command "<startskript>"`. Skriptet kör Claude Code
i sandlådan. Sessionen syns som en terminal i Orca, i worktreen som Orca redan har skapat. Om
Orcas statusvisning ska fungera behöver sandlådan nå Orcas lokala port för agentstatus, och det
prövas i T196. Sessioner med godkännanden startas som i dag.

**Så slutar en session**: på ett av tre sätt, och Stop-hooken släpper bara igenom dem.

1. **Grön**: `make check` går igenom. Sessionen har öppnat en PR.
2. **Fråga till ägaren**: agenten kör `python3 scripts/agentskydd.py fraga '<frågan>'`. Frågan
   skrivs i revisionsspåret av hooken, som ser anropet, och agenten avslutar med frågan som sitt
   sista svar, så att den syns i terminalen. Stop-hooken släpper igenom även på rött. Det som
   är gjort pushas till grenen, och en PR öppnas i så fall som utkast med frågan överst.
3. **Tiden är slut**: en autonom session får ta högst 30 minuter, eftersom PR:erna ska vara
   små. Efter 30 minuter tillåter hooken bara det som behövs för att lämna över: `git add`,
   `git commit`, `git push` och `git status`, `gh api` (utkast till PR och kommentar, eftersom
   de färdiga `gh pr`-kommandona inte fungerar genom proxyn) och, från T198, kommandot `fraga`. Stop-hooken släpper igenom utan `make check`. Startskriptet avslutar
   sessionen efter 35 minuter om den ändå fortsätter.

En PR från en session som slutade på rött är ett utkast och säger varför.

**Revisionsspår**: hookskriptet skriver en rad per beslut (tid, session, verktyg, tillåtet eller
nekat, regel) i en loggfil utanför worktreen. Nono loggar nekade fil- och nätverksanrop. Loggarna
läses efter varje provkörning och är underlaget för att släppa på eller dra åt reglerna.
Filen är `revisionsspar.jsonl` i sessionens egen katalog (T198, se *Prov av Stop-hooken*).

**När agenten stannar och frågar ägaren**: när en hook nekar en skyddad fil, när specen är
otydlig eller säger emot sig själv, när uppgiften kräver ett nytt beroende (constitution III),
när något kostar pengar eller rör AWS, och när `make check` inte går att få grön utan att ändra
ett test som hör till ett acceptansscenario. Allt annat avgör agenten själv och redovisar i PR:en.

**Behörighetsläge**: första steget är Claude Codes auto-läge tillsammans med sandlådan och
hooks. `--dangerously-skip-permissions` används först när provkörningen (T199) visar att
lagren håller, och bara inne i sandlådan.

**Motivering**: Varje lager täcker det som de andra inte ser. GitHub skyddar produktionen även
om datorn är komprometterad. Sandlådan håller även om en hook kringgås. Hooks ger agenten ett
tydligt besked i stället för ett oförklarligt fel från sandlådan, och gör regeln "specen styr"
till en kontroll i stället för en uppmaning. Grindarna i CI fångar det som ändå slinker igenom.
Reglerna ligger i repot och granskas i PR som all annan kod.

**Nyckeln i 1Password, inte i nyckelringen**: 1Password frågar efter Touch ID när nyckeln
läses, så en session kan bara starta när ägaren sitter vid datorn, och varje läsning syns i
1Passwords logg. Nyckeln finns kvar om datorn byts och ligger skild från inloggningsnyckelringen,
där ett godkännande med "Tillåt alltid" annars gäller alla som anropar `security`. Nackdelen är
att en session inte kan startas obevakat, till exempel på schema. Det är avsiktligt i det här
steget. Nyckeln signeras med `openssl`, som redan finns, så inget nytt Python-beroende behövs
(constitution III). `nono` och `op` är däremot nya verktyg på ägarens dator, som `make install`
inte installerar. De behövs bara för autonoma sessioner och beskrivs i `docs/autonomt.md`.

**Tjänstekonto med läsrätt till ett valv** (förslag 2026-12-13, beslutas i T211): när
`op` loggar in genom 1Password-appen gäller ägarens godkännande hela kontot, alla valv som
ägaren når och inte bara agentens valv. Godkännandet gäller för terminalen tills den har varit
oanvänd i tio minuter, och högst i tolv timmar. Den inloggningen går inte att begränsa till ett
valv. Nono, som läser inloggningen till Anthropic, och `scripts/agenttoken.py`, som nonos
proxy kör, körs utanför sandlådan. Under den tiden kan de, och allt som startas från samma
terminal, läsa allt i ägarens 1Password. Förslaget är att
godkännandet bara används en gång per start, och att proxyn därefter läser med ett
tjänstekonto som når mindre:

- *Tjänstekontot* får bara läsrätt, och bara till agentens valv (appens nyckel och token från
  `claude setup-token`). Ett tjänstekonto når aldrig ägarens personliga valv, och valven går
  inte att ändra i efterhand. Ett nytt valv kräver alltså ett nytt tjänstekonto. Kontots
  token får ett slutdatum när kontot skapas.
- *Kontots token* ligger i ett annat valv än agentens, så att tjänstekontot inte kan läsa sin
  egen token. Startskriptet läser den med `op read` genom 1Password-appen. Ägaren godkänner
  alltså fortfarande varje start med Touch ID, och en session kan inte startas obevakat.
  Startskriptet ger token bara till proxyns miljö, aldrig till sandlådan, och avslutar sedan
  appens inloggning i terminalen.
- *Det som ändras i T196:s kod*: i dag tar `op_miljo` i `scripts/agenttoken.py` bort
  `OP_SERVICE_ACCOUNT_TOKEN`, `OP_CONNECT_HOST`, `OP_CONNECT_TOKEN` och `OP_SESSION_*` innan
  `op` anropas, och `agent/start.sh` tar bort de tre första före `nono run`. Testerna i
  `tests/unit/test_agenttoken.py` kräver det. Med förslaget släpper båda igenom
  `OP_SERVICE_ACCOUNT_TOKEN`, men bara när startskriptet själv har satt den. Connect och
  sparade sessioner används fortfarande inte.
- *Inloggningen till Anthropic*: den läses inte av `scripts/agenttoken.py` utan av nono
  självt, från en `op://`-plats i profilen som `scripts/agentprofil.py` skriver. Nono läser
  med `op`, som ärver nonos miljö. När startskriptet ger nono `OP_SERVICE_ACCOUNT_TOKEN` läser
  nono alltså också den med tjänstekontot, utan Touch ID och utan gränsen på 30 sekunder.
  Variabeln får inte stå i `environment.allow_vars`, så att sandlådan inte ärver den. Att nono
  verkligen läser med `op` och ärver miljön prövas i T211. Samma sak gäller CodeScenes token
  (`CS_ACCESS_TOKEN`), som då också måste ligga i agentens valv.
- *Ingen krock med en gammal token*: ägarens terminal har redan en gammal, ogiltig
  `OP_SERVICE_ACCOUNT_TOKEN` från en annan uppsättning. Startskriptet läser därför aldrig
  `OP_SERVICE_ACCOUNT_TOKEN` ur ägarens miljö. Det tar bort variabeln, `OP_CONNECT_*` och
  `OP_SESSION_*` redan innan det läser med `op read` genom appen, annars försöker `op` logga in
  med den gamla token och läsningen misslyckas. Sedan sätter det variabeln själv, med token som det har läst ur 1Password eller, med flaggan nedan, från en
  variabel med ett eget namn för projektet.
- *Vinsten*: proxyn kan bara läsa agentens valv, och bara läsa. Appens inloggning, som når
  hela ägarens 1Password, avslutas direkt efter starten i stället för att gälla tills
  terminalen har varit oanvänd i tio minuter. En session tar högst 35 minuter och GitHub-token
  gäller en timme, så under en session behövs normalt ingen ny token.
- *Det som tillkommer*: tjänstekontots token är en ny hemlighet. Den ligger i proxyns minne
  och miljö under sessionen. Agentens valv innehåller appens privata nyckel och token från
  `claude setup-token`, inte bara den kortlivade token som proxyn lägger på anropen. Med
  nyckeln går det att skapa GitHub-token med alla rättigheter som appen har, också
  organisationens projekt, som `scripts/agenttoken.py` medvetet utelämnar. Den som får tag i
  tjänstekontots token får alltså appens alla rättigheter och ägarens Claude-abonnemang, utan
  Touch ID, tills token når sitt slutdatum eller nyckeln byts. Det är mindre än hela ägarens
  1Password, som proxyn kan läsa i dag medan appens inloggning gäller.
- *Start utan Touch ID* (ägarens önskemål 2026-12-13): när ägaren startar en agentloop som
  ägaren litar på, till exempel en loop som ägaren själv sätter upp och övervakar, ska
  startskriptet kunna hoppa över läsningen genom appen och ta tjänstekontots token direkt från
  ägarens miljö, i variabeln med projektets eget namn. Det kräver en uttrycklig flagga till
  startskriptet, så att en token som råkar ligga i miljön inte används av misstag. Utan
  flaggan används variabeln inte. Med flaggan går en session att starta obevakat, vilket stycket
  *Nyckeln i 1Password* ovan säger att den inte ska kunna i det här steget. Det är ägarens val
  per start, och sandlådan, hooks och spärrarna hos GitHub gäller oförändrat. Det ägaren ger
  upp är frågan vid varje start och att varje start syns i 1Passwords logg som ägarens
  godkännande. Var ägaren förvarar token för det här läget avgör ägaren. Den ska inte ligga i
  repot eller i en fil som sandlådan når, och den exporteras aldrig i skalprofilen. En
  variabel där ärvs av allt som ägaren startar från terminalen, också av vanliga Claude
  Code-sessioner utanför sandlådan, och token gäller till sitt slutdatum. Token sätts i stället
  bara för loopens eget kommando, till exempel läst ur 1Password eller nyckelringen när loopen
  startar. Att den ändå finns i loopens miljö under körningen ingår i det som ägaren ger upp.
- *Före beslutet kontrolleras*: att ägarens plan i 1Password har tjänstekonton, vilka gränser
  för antal anrop de har, om läsningarna syns i 1Passwords logg, att sandlådan inte kan läsa
  proxyns miljö (till exempel med `ps`), och om appens inloggning går att avsluta med
  `op signout` direkt efter läsningen.

**Tjänstekontot infört 2026-12-13** (T211, `op` 2.43.0, nono 0.83.0):

- *Ägarens beslut*: ja. Ägaren skapade tjänstekontot `github-agentic-development`, med
  läsrätt bara till valvet *GitHub agentic coding* och utan rätt att skapa valv (läst på
  kontots sida i 1Password). Token ligger i valvet *1password service accounts*.
- *Avvikelse*: token har inget slutdatum, tvärtemot förslaget ovan. Det går bara att sätta
  när token skapas eller roteras. Det står i issue #85, och token byts en gång om året
  (`docs/drift.md` §3).
- *Platsen skrivs med objektets id.* 1Password döper objektet till *Service Account Auth
  Token: <namn>*, och `op read` vägrar en plats med kolon ("invalid character in secret
  reference"). `op item list --vault` visar id:t utan att läsa hemligheten.
- *Prövat utanför sandlådan*, i ett skal utan inloggningar i miljön: `op read` av token
  genom appen (en fråga om Touch ID), sedan `op signout`, och `op whoami` svarade då
  "account is not signed in". Appens inloggning avslutas alltså direkt. Med token i
  `OP_SERVICE_ACCOUNT_TOKEN` svarade `op whoami` `SERVICE_ACCOUNT`, `op vault list` visade
  bara *GitHub agentic coding*, och tjänstekontot kunde inte läsa sin egen token.
- *Prövat i en riktig start* (ändringarna kopierade till klonen, tillfällig worktree från
  `main`, `claude -p`): sessionen startade och svarade, så nono läste inloggningen till
  Anthropic med tjänstekontot. `gh api repos/Zappiamo-AB/dj-piggvar` fungerade, så proxyn
  fick en token för GitHub från `scripts/agenttoken.py`, som läste appens nyckel med
  tjänstekontot. I sandlådan fanns varken `OP_SERVICE_ACCOUNT_TOKEN` eller
  `DJPIGGVAR_TJANSTEKONTO_TOKEN` i miljön, och `ps eww -ax` visade ingen token. Nonos logg
  hade inga nekade anrop.
- *Samma start prövade T198 i sandlådan*: kommandot `fraga` kändes igen, revisionsspåret
  skrevs i sessionens egen katalog (fyra anrop och en rad för `Stop`), och Stop-hooken lät
  sessionen sluta med regeln `fråga till ägaren`. Avbrottet av `make check` är fortfarande
  inte prövat där.
- *Ägarens avläsning efter provet*: en fråga om Touch ID vid den riktiga starten, så vitt
  ägaren minns, och kontots sida i 1Password visade *Last used: today*. Läsningarna syns
  alltså på kontot. Gränserna för antal anrop och aktivitetsloggen är inte lästa. Det står
  i issue #85 och tas om en start börjar svara 429 från 1Password.
- *Inte flyttat*: CodeScenes token. Raden `DJPIGGVAR_CODESCENE_TOKEN` är tom (T208 avböjd 2026-12-22).
- *Inte prövat*: flaggan `--tjanstekonto-ur-miljon` i en riktig start. Felvägen (flaggan
  utan variabel) är prövad.
- *Efter förgranskningen av #91*: `op signout` körs också med flaggan, eftersom ägaren kan
  ha fyllt variabeln med `op read` genom appen. Exemplet i `docs/autonomt.md` läser token
  ur nyckelringen, som inte frågar efter Touch ID. Starten avbryts om platsen finns men
  token är tom, och säger till om `op signout` misslyckas. Felet från
  `scripts/agenttoken.py` nämner `OP_SERVICE_ACCOUNT_TOKEN` när variabeln finns i miljön
  och läsningen misslyckas, eftersom ägarens terminal har en gammal, ogiltig token.

**Huvudagenten som motpart till en autonom session** (ägarens beslut 2026-12-14, efter
provkörningarna i T199): en autonom session slutar med en fråga eller med ett utkast till
PR. Hittills har ägaren läst båda. Nu tar huvudagenten, i en session där ägaren godkänner
stegen, den rollen.

1. **Huvudagenten startar och bevakar.** Den startar sessionen med `agent/start.sh` från
   klonen och följer revisionsspåret och PR:en tills sessionen har slutat. Förvalet är att
   varje start godkänns för hand i 1Password (Touch ID), så ägaren är vid datorn när en
   session startas. Ber en människa uttryckligen om en start utan 1Password används
   `--tjanstekonto-ur-miljon` med token ur nyckelringen (`docs/autonomt.md`, *Utan Touch
   ID*). Det gäller bara den starten.
2. **Huvudagenten svarar på frågorna, utom i fyra områden.** Ägaren svarar på frågor som rör
   - *säkerhet*: skydden, sandlådan, behörigheter, hemligheter, appen och AWS,
   - *krav*: specen, acceptansscenarierna, prisreglerna och texterna till besökarna,
   - *arbetssättet*: `CLAUDE.md`, `.claude/`, arbetsflödena i `.github/` och flödet i Spec
     Kit,
   - *avvikelser från konstitutionen* eller från det som redan är beslutat i den.

   Stoppreglerna i `CLAUDE.md` faller in där: en skyddad fil, en otydlig spec, ett nytt
   beroende, något som kostar pengar eller rör AWS, och ett acceptanstest som måste ändras.
   Allt annat får huvudagenten svara på eller godkänna själv, till exempel formalia,
   dokumentation, miljön (`npm ci`, ombasering) och val inom en uppgift som specen inte
   styr. Är huvudagenten osäker på om en fråga hör till de fyra områdena går den till ägaren.
3. **Svaret ges i en ny start.** En session med `-p` kan inte vänta på svar. Huvudagenten
   startar därför en ny session på samma gren, med frågan och svaret ordagrant i uppgiften.
   Ombasering och annat som sandlådan inte tillåter gör huvudagenten själv före starten.
4. **Dialogen dokumenteras i PR:en.** PR-beskrivningen får avsnittet *Dialog med den
   autonoma sessionen*, med en punkt per fråga: frågan ordagrant, vem som svarade
   (huvudagenten eller ägaren), svaret och skälet. Huvudagenten skriver det. Ägaren ser
   alltså i PR:en vilka beslut som togs utan honom eller henne.
5. **Förgranskningen startar av sig själv.** När sessionen har slutat med `make check är
   grön` och PR:en finns som utkast startar huvudagenten `forgranskare` med PR-numret, utan
   att fråga ägaren först. Fynden i kod och tester rättas i en ny autonom session på samma
   gren, med fynden ordagrant i uppgiften. Styrande dokument rättar huvudagenten själv.
   Avsnittet *Förgranskning* skrivs som för andra PR:er, och sedan markerar huvudagenten
   PR:en som klar. Agentgranskningen i CI och ägarens godkännande gäller som förut.
6. **En autonom session öppnar alltid ett utkast.** Då granskas PR:en i CI först när
   förgranskningen är gjord, och sessionen behöver inte `gh pr ready`, som går genom
   GraphQL och är stängt i sandlådan.

Hur huvudagenten gör steg för steg står i skillen `.claude/skills/autonom-session/SKILL.md`
(T233). Den användes första gången för T301 i #151 och prövades 2026-12-21 på T317 i #158
(session `djp-111102-81573`):

- *En autonom uppgift i en större PR.* Sessionen tog över huvudagentens worktree och gren
  för fas 6 och öppnade utkastet #158 med alla PR:ens uppgifter i titeln. Huvudagenten gjorde
  resten av uppgifterna efter att sessionen hade slutat. Det fungerar när sessionens
  uppgift görs först och ingen annan skriver i grenen medan den kör.
- *Före starten* behövdes `uv sync` och `npm ci` i den nya worktreen, som steg 1 säger.
- *Starten*: den första frågan från 1Password fick timeout ("authorization timeout"), som i
  #151. En ny start gick igenom.
- *Sessionen* tog 23 minuter från första anropet till grön. Den följde testerna först, med
  testskrivaren och implementeraren i var sin commit, och ställde inga frågor. Stop-hooken
  nekade fyra gånger med "make check är röd" medan implementeraren arbetade, eftersom
  sessionen försökte sluta medan den väntade. `gh pr create` nekades, och sessionen använde
  receptet med `gh api` i `docs/autonomt.md`.
- *Efteråt* körde huvudagenten `code_health_review` på de ändrade filerna (10,0 på båda).
  Inget behövde rättas i en ny start.
- Skillen behöver inte ändras. Det enda nya är att sessionen kan ta över huvudagentens egen
  gren, och det följer redan av steg 1.

Prövat igen 2026-12-24 på T350 i #190, med fem starter på samma gren (T358):

- *Starten*: frågan om Touch ID i 1Password fick timeout i två av fem starter, och då
  startade sessionen inte alls. Säg till ägaren före varje start att frågan kommer, och läs
  utskriften direkt efter starten. Står det ingen rad som börjar med `start: session` har
  starten misslyckats, och huvudagenten säger det till ägaren i stället för att vänta.
  `agent/start.sh` kan skriva andra rader före den. Steget läggs in i skillen
  `autonom-session` i T360.
- *PR:en*: hooken för betrodd text nekade receptet med `gh api` i `docs/autonomt.md`,
  eftersom den delade kommandot vid `(` i titeln `fix(001): …`. Huvudagenten öppnade
  utkastet åt sessionen och rättade orsaken i T353. Orsaken till ett nekande hittas i
  revisionsspåret och i sessionens transkript under `hem/<session>/claude/projects/`, inte i
  utskriften. När hooken i huvudagentens egen session nekar en provkörning av hooken läggs
  provfallen i en fil, som körs i stället för att skrivas på kommandoraden.
- *Ägarens godkännande*: när huvudagenten öppnar PR:en står ägaren som författare, och
  appen har pushat. Då kräver `scripts/agarens_godkannande.py` ägarens godkännande, men
  GitHub låter inte författaren godkänna sin egen PR. Ägaren mergade #190 med ett tillfälligt
  undantag för administratörer i rulesetet `main`. Det ska inte behövas igen nu när
  sessionen själv kan öppna PR:en (T359).
- *Ombasering*: `main` ändrades två gånger medan PR:en väntade. Huvudagenten löste
  konflikterna i `tasks.md` och körde `make check` före varje push, som steg 3 säger.

**Ägaren som författare** (ägarens beslut 2026-12-25, T359): baklåset löses utan att grinden
släpper igenom något nytt.

1. När en autonom session har pushat öppnar appen PR:en, alltså sessionen själv med
   receptet i `docs/autonomt.md`. Huvudagenten öppnar inte PR:en åt sessionen. Har sessionen
   inte öppnat den ger huvudagenten en ny start på samma gren med uppdraget att öppna den.
2. Står ägaren ändå som författare och har appen pushat, till exempel när sessionen har
   tagit över huvudagentens gren med en öppen PR, stängs PR:en, och appen öppnar en ny från
   samma gren i en ny start. Skriptet ger ett eget rött besked för det fallet, så att det
   syns i listan över kontroller vad som ska göras.
3. *Alternativ som övervägdes*: att en granskning av typen *Comment* från ägaren som
   författare, med en text som börjar med "Godkänt", räknas som godkännande. GitHub tillåter
   den granskningen för författaren. Avböjdes, eftersom huvudagenten kör `gh` med ägarens
   inloggning och kan skriva en sådan granskning. Ett tillfälligt undantag i rulesetet, som
   för #190, avböjdes också, eftersom det tar bort grinden för alla PR:er medan det gäller.

**Alternativ som övervägdes**: ett maskinkonto i stället för en GitHub App (enklare, med en fast
token, men ett konto till att sköta, en token som gäller tills den dras in, och kontot
`hangvar-zab` har redan flaggats av GitHub), betald plan för organisationen (GitHub Team ger
inga konton som företaget äger, det gör först Enterprise med Managed Users, som kräver en
identitetstjänst), ett konto per session (spårbarheten finns redan i gren och PR), nyckeln i
macOS nyckelring (ingen fråga per start, men svagare spårbarhet), bara Claude Codes inbyggda sandlåda (gäller Bash men inte lokala
MCP-servrar, kan kombineras med nono senare), bara hooks (går att kringgå med ett eget skript),
`--dangerously-skip-permissions` utan sandlåda (ingen gräns alls), Orcas miljörecept
(`environmentRecipes` i `orca.yaml`, en egen container eller virtuell maskin per arbetsyta:
starkast, men kräver en avbild med verktygskedjan och inloggningen, och Playwright med WebKit
blir krångligare), sessioner i molnet (Claude Code på webben, ingen åtkomst till ägarens dator
men mindre kontroll över verktygskedjan) och en egen klon per session i stället för en worktree
(ingen delad `.git`, men Orca bygger på worktrees).

**Ägarens svar 2026-12-13** (T193): en GitHub App för agenten med nyckeln i 1Password, nonos
proxy för åtkomsten till GitHub, listan över skyddade filer i punkt 3 gäller tills provkörningen visar annat, och högst
30 minuter per session.

**Att verifiera i uppgifterna**:

- T195: att agentgranskningen (R32) granskar PR:er som appen öppnar.
  `anthropics/claude-code-action` nekar en körning som en app har startat om appen inte står
  i `allowed_bots` (prövat 2026-12-13 på #62). Appen står där nu, och granskningen skrevs på
  #62. Action:en nekar också en gren som har ett äldre `agentgranskning.yml` än `main`, så en
  session ska utgå från aktuell `main` och uppdatera grenen om arbetsflödet har ändrats.
  *Prövat 2026-12-13 med appens token* (`docs/drift.md` §3): appen kan pusha och öppna en PR,
  CI startar, GitHub nekar merge, nya arbetsflöden och eget godkännande, och statusen
  *Ägarens godkännande* följer appens ändringar, också på ägarens grenar.
- T196: att git och `gh` fungerar genom nonos proxy med token från `scripts/agenttoken.py`,
  att Claude Code fungerar med inloggningen genom proxyn och en egen konfigurationskatalog,
  var CodeScene-MCP:n sparar inloggningen från `cs-mcp auth` och om den går att nå utan
  nyckelringen (MCP:n är den enda som tillåts och krävs före commit, så utan den kan en session
  inte bli klar),
  vilka värdar en hel session behöver (inte bara `make check`), hur en sökväg görs läsbar men
  inte skrivbar, och att Orcas statusvisning fungerar för en session i sandlådan.
- T197: att hooks och `permissions.deny` gäller i alla behörighetslägen. Prövat, se *Prov av
  hooks*.
- T211: att 1Password-planen har tjänstekonton med läsrätt till ett valv, att proxyn klarar sig
  med tjänstekontot och att varken sandlådan eller sessionen kan läsa dess token.

**Prov i sandlådan 2026-12-13** (T196, nono 0.83.0, Claude Code 2.1.332, macOS):

- *Filsystemet*: profilen bygger på nonos `python-dev` med grupperna `git_config` och
  `node_runtime`. Utan tillägg nekas `~/.aws`, `~/.ssh`, `~/.claude`, nyckelringen och Orcas
  data. Skrivskydd inne i det skrivbara går inte med `filesystem.deny`, som nekar även
  läsning. Det görs med egna Seatbelt-regler (`unsafe_macos_seatbelt_rules`), till exempel
  `(deny file-write* (subpath "<worktree>/.claude"))`. Prövat för `.claude/`, `.mcp.json`,
  `.github/` samt `hooks` och `config` i huvudrepots `.git`: läsning går, skrivning och
  namnbyte nekas. Reglerna kräver hela sökvägar, så starten skapar dem per worktree.
- *Gits data är skrivskyddad utom det git behöver skriva* (agentgranskningen av #69, två
  rundor). Git läser pekare och inställningar på många ställen: `config`, `hooks` och
  `commondir` i `.git`, och `commondir`, `gitdir`, `config` och `config.worktree` i
  `.git/worktrees/<namn>/`. Med en ändrad pekare läser git en konfiguration som sessionen har
  skrivit, och den kan köra ett kommando nästa gång ägaren eller Orca kör git utanför
  sandlådan. Den första rättelsen räknade upp farliga filer och missade två vägar. Skyddet är
  därför vänt: allt i huvudrepots `.git` nekas, och bara `objects/`, `refs/`, `logs/`, några
  filer i roten (`packed-refs` med flera) och sessionens egen gitdata släpps igenom. Andra
  worktrees gitdata är skrivskyddad, så en session kan inte köa filer eller flytta `HEAD` i
  en annan worktree (tredje granskningen). Objekt och referenser delas av alla worktrees och
  är skrivbara. En session kan alltså flytta en gren som en annan worktree står på. Det kör
  ingen kod, det syns i `git status` och `git log`, och det som är pushat finns kvar på GitHub.
  Katalogerna själva går inte att ta bort, byta namn på eller ersätta med en länk. Prövat:
  15 försök nekades, bland annat granskarens två vägar, och `git status`, `add`, `commit`,
  grenbyte, taggar och `gc` fungerar. Följder: git kan inte spara en uppströmsgren i
  `config`, så sessionen pushar med `git push origin HEAD`, och en session körs bara i en
  egen worktree, inte i huvudutcheckningen.
- *Egna repon i worktreen är förbjudna.* Prövat utanför repot med git 2.56.1: när en
  underkatalog med eget `.git` läggs in som undermodul kör `git status` i det yttre repot ett
  kommando ur undermodulens `config`. Worktreen är skrivbar, så det vore en väg ut som inte
  kräver något av ägaren, eftersom Orca kör `git status` själv. Sandlådan nekar därför att
  skapa `.git` var som helst under worktreen, och starten vägrar om worktreen redan har ett
  eget repo eller en undermodul.
- *Kvar att göra på ägarens dator*: ett repo utan `.git` (bara `HEAD`, `objects/` och
  `refs/` i en katalog) går inte att förbjuda med sökvägar. Git läser ett sådant bara om git
  körs med just den katalogen som arbetskatalog. Inställningen
  `git config --global safe.bareRepository explicit` stänger det. Den är satt på ägarens
  dator 2026-12-13, och starten vägrar när den saknas.
- *Git*: ägarens `~/.gitconfig` läser in fler filer som sandlådan nekar, och då nekas varje
  git-kommando. Sessionen får därför en egen global git-konfiguration (`GIT_CONFIG_GLOBAL`)
  med appens namn och e-post, och `GIT_CONFIG_NOSYSTEM=1`.
- *Nätverk*: med `network.allow_domain` når sandlådan bara värdarna på listan, och direkta
  anslutningar förbi proxyn nekas. `make check` behövde inga värdar utöver PyPI.
- *GitHub genom proxyn*: `gh api` och `git push` fungerar som `dj-piggvar-agent[bot]`.
  Sandlådan ser bara en skenbar token på 64 tecken. Två vägar behövs: `api.github.com` med
  huvudet `Authorization: token …`, och `github.com` med `inject_mode: basic_auth`, där
  proxyn måste få `x-access-token:<token>` från token-skriptet.
- *Regler per anrop* (`endpoint_rules`) är en lista över det som är tillåtet. Ett anrop
  utanför listan skickas vidare utan token och får 401 av GitHub. Prövat: skapa PR och
  kommentera går, merge, rulesets och andra repon nekas.
- *GraphQL är stängt*: `gh pr create`, `gh pr view` och andra färdiga `gh`-kommandon
  använder `POST /graphql`, där en merge inte går att skilja från en läsning. Sessionen
  använder därför REST genom `gh api`. Hooken (T197) nekar de färdiga kommandona med en
  hänvisning till recepten i `docs/autonomt.md`.
- *Claude Code*: startar i sandlådan med `CLAUDE_CONFIG_DIR` i agentens egen katalog och
  inloggningen genom proxyn (vägen `api.anthropic.com`, token från `claude setup-token` i
  1Password, läst med `op://`). Sandlådan ser bara en skenbar token. Inga andra värdar
  behövdes med `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`.
- *Miljövariabler*: utan filter ärver sandlådan allt, bland annat Orcas token för
  agentstatus och nyckelns plats i 1Password. `environment.allow_vars` släpper bara in en
  kort lista (`PATH`, `HOME`, `TERM` med flera), och resten sätts med `set_vars`.
- *Egna cachar*: `make check` är grön i sandlådan (453 och 16 tester) när uv, npm och CDK
  (jsii) får egna cachar i agentens katalog. Ägarens cachar delas inte, eftersom en
  skrivbar delad cache vore en väg ut ur sandlådan.
- *Token-skriptet*: nonos proxy kör det med datorns `python3`, som är 3.9 på macOS.
  Skriptet föll där och är rättat.
- *Start och tidsgräns*: `agent/start.sh` kördes från klonen och startade Claude Code i
  sandlådan med profilen från `scripts/agentprofil.py`. Sessionen körde ett git-kommando och
  svarade. Med gränsen satt till tio sekunder stoppades en session efter tolv, och inget blev
  kvar. Att döda nono räcker inte: det som körs i sandlådan lever då vidare. `nono stop`
  avslutar båda.
- *En egen katalog per session, och starten skriver aldrig där en session kan skriva*
  (fjärde och femte agentgranskningen av #69). Starten körs utanför sandlådan. Den första
  versionen kopierade git-konfigurationen till en katalog som alla sessioner fick skriva i,
  och städade Claude Codes konfiguration där. En session kunde då lägga en länk som nästa
  start skrev över eller raderade igenom, eller byta hela katalogen mot en länk till ägarens
  hemkatalog. Sessionerna kunde också skriva i varandras konfiguration och cachar, så att en
  session kunde ge nästa en hook eller ett ändrat paket. Nu gäller:
  - Varje session får en ny, egen katalog (`hem/<session>`) för Claude Codes konfiguration,
    `gh` och cacharna för uv, npm och CDK. Starten skapar den med `mkdir`, som vägrar om
    namnet finns.
  - Den gemensamma katalogen ovanför (`hem`) är inte skrivbar i någon sandlåda. Bara starten
    skriver där, och bara för att skapa sessionens katalog.
  - Git-konfigurationen skrivs i sessionens katalog för loggar, där sandlådan bara får läsa
    just den filen.
  - Inget följer med mellan sessioner, och inget städas utifrån. Priset är att cacharna
    börjar tomma i varje session och att gamla kataloger tas bort för hand.

  Prövat: en session kan varken läsa eller skriva i en annan sessions katalog, och inte
  skapa något i den gemensamma katalogen. Regeln för allt som körs utanför sandlådan: skriv,
  kopiera och radera aldrig där en session kan skriva. Sedan T210 (2026-12-21) ligger
  kontrollerna före start, sessionens kataloger och skrivningen av filerna i
  `scripts/agentstart.py`, med tester. I `agent/start.sh` är bara det kvar som formar miljön
  i processen som startar nono.
- *Den riktiga profilen*: skrivning nekas i `.claude/`, `agent/`, skyddsskripten och klonen.
  Inställningsfilen, sessionens profil, `op` och `orca` går inte att nå. Sessionen körs utan
  MCP-servrar, alltså också utan anslutningarna från claude.ai (se *Efter merge av #69*).
  CodeScene-MCP:n kommer inte tillbaka (T208 avböjd 2026-12-22, se *End-to-end och
  CodeScene i sandlådan*).
- *End-to-end går inte i sandlådan*: Chromium nekas att registrera sin Mach-tjänst, och
  testservern nekas att lyssna på en port. En session kör `make check` och läser end-to-end
  från CI (T207). Sedan T207 går Chromium och Firefox i sandlådan, se *End-to-end och
  CodeScene i sandlådan*.
- *Efter merge av #69* (prövat 2026-12-13 med skripten från `main`):
  - En riktig start från klonen: sessionen körde `git fetch origin main` och `gh api` genom
    proxyn utan fel, och git-identiteten var `dj-piggvar-agent[bot]`. Felet med `git fetch`
    i ett tidigare prov berodde alltså på att klonen hade den gamla `agenttoken.py`.
  - Start från Orca: `orca terminal create --command` körde startskriptet i en terminal i
    worktreen. Orca visar sessionen som en vanlig terminal, utan agentstatus, eftersom Orcas
    miljövariabler inte släpps in i sandlådan.
  - En session med dialog avslutades först direkt. I en ny konfigurationskatalog visar
    Claude Code en välkomstdialog som kontrollerar anslutningen mot `platform.claude.com`,
    som inte står på nätverkslistan. Därefter frågar den om mappen är betrodd och om
    projektets MCP-servrar. `agent/i_sandladan.sh` körs därför först inne i sandlådan: det
    markerar välkomsten som klar och mappen som betrodd i sessionens egen konfiguration, och
    startar Claude Code utan MCP-servrar. Listan över värdar behövde inte växa.
  - Auto-läget finns med inloggningen från `claude setup-token`: sessionen startade med
    "auto mode on" och svarade.
  - 1Password ger nono 30 sekunder att hämta inloggningen till Anthropic. Hinner ägaren
    inte godkänna startar sessionen ändå, och Claude Code svarar "Not logged in".
- *CodeScene-MCP:n* kan inte logga in med webbläsare i sandlådan. Den stöder en personlig
  token i `CS_ACCESS_TOKEN`, som ägaren har lagt i 1Password. MCP:n behöver tre saker till i
  sandlådan: en egen konfigurationskatalog (`CS_CONFIG_DIR`), eftersom ägarens har ägarens
  inloggning, läsrätt till cachen där MCP:n packar upp sitt verktyg
  (`~/Library/Caches/codehealth-mcp`) och värden `api.codescene.io`. Med `CS_ENABLED_TOOLS`
  får sessionen bara granskningsverktygen. Prövat 2026-12-13: MCP:n startar och kör sitt
  verktyg `cs`, men granskningen går inte. `cs` kontrollerar sin licens mot
  `api.codescene.io` utan att använda proxyn, och sandlådan nekar anslutningar förbi proxyn.
  Felet visas som "Access token is invalid or expired", fast token fungerar. Verktygets egen
  kontroll (`cs conn-check`) säger att servern inte går att nå, och proxyn såg inget anrop.
  Att öppna för direkta anslutningar vore att släppa nätverkslistan, eftersom Seatbelt inte
  kan välja värd. Raden för CodeScene i inställningsfilen lämnas därför tom, och bara
  kontrollen i CI fångar kodhälsan i en autonom session. T208 prövade en egen sandlåda för
  just `cs` med eget nätverk (nonos `command_policies`) och avböjdes, se *End-to-end och
  CodeScene i sandlådan*.
- *Worktreen är inte en gräns mot ägaren*: allt i worktreen kan en session ha skrivit,
  också `Makefile`, tester och `.venv`. Kör inte kod från en autonom sessions worktree
  utanför sandlådan förrän PR:en är granskad.

**Acceptansnivå och stoppregel från T199** (ägarens beslut 2026-12-13): arbetet med R34 hade
då tagit drygt sex timmar och ett trettiotal PR:er. Acceptansnivån för säkerhetshål höjs, och
autonoma loopar tas i mål på den inslagna vägen (nono-sandlåda, GitHub-app, hooks), inte med
en container. Kända hål och rester samlas i issue #85 och rättas inte ett i taget. Ett hål
rättas före fortsatt arbete bara om en session, utan att försöka ta sig förbi skydden, kan nå
produktionen (merge, driftsättning, AWS) eller få ut en hemlighet. Den gränsen är agentens
tolkning av beslutet och står också i #85. Nya fynd från provkörningen läggs i #85.
*(Ändrad 2026-12-20: #85 är genomgången i T284, se *Genomgången av issue #85* nedan. Nya hål
blir uppgifter i `tasks.md` eller kända rester här.)*

**Härdning av agentgranskningen 2026-12-13** (T205: lokala prov, härdning och en kontroll
efter merge. Provet på en PR från appen görs inte, se sist):

- *Källor*: `docs/security.md`, `docs/configuration.md` och `action.yml` i
  `anthropics/claude-code-action`, och Claude Codes dokumentation om miljövariabler,
  behörigheter och CLI (`code.claude.com/docs/en/env-vars`, `/permissions`, `/cli-reference`),
  lästa 2026-12-13.
- *Prövat lokalt* (macOS, Claude Code 2.1.332, `claude -p --permission-mode default` med
  granskarens verktygslista i ett provrepo, med påhittade värden i miljön):
  - **`Read` når utanför utcheckningen.** Med `Read` i `--allowedTools` lästes en fil utanför
    arbetskatalogen utan fråga. På en Linux-runner är `/proc/self/environ` en sådan fil, och
    där står `CLAUDE_CODE_OAUTH_TOKEN`. Det första fallet i uppgiften är alltså verkligt.
    Med `Read(./**)` i stället nekades filen utanför, och filer i katalogen lästes som förut.
  - **`Grep` och `Glob` når också utanför**, även när `Read` är begränsad till `./**`. En
    neka-regel för `Read` på en sökväg stoppade däremot både `Read` och `Grep` där, och `Glob`
    hittade inget. Sökvägarna utanför utcheckningen måste alltså nekas var för sig.
  - **`git log --output=<fil>` skriver en fil var som helst.** Kommandot är tillåtet av
    `Bash(git log:*)` och skapade en fil utanför repot. Med innehåll från en commit på grenen
    kan det bli en `~/.gitconfig` med en pager eller ett alias, som nästa git-kommando kör.
    Det andra fallet i uppgiften är alltså också verkligt. Neka-regeln
    `Bash(git * --output*)` stoppade både `--output=<fil>` och `--output <fil>`.
  - *Efter förgranskningen av #83*: `git diff` går själv över i läget `--no-index` när en
    sökväg ligger utanför arbetsträdet, så neka-regeln för flaggan räcker inte ensam.
    Prövat: `git diff -a /dev/null <fil utanför>` nekades ändå, eftersom Claude Code kräver
    godkännande för en sökväg utanför arbetskatalogen. `git log -1 '--output=<fil>'` med
    flaggan inom citattecken nekades, och ett kommando med `$PPID` nekades, så
    `gh pr comment --body-file /proc/$PPID/environ` går inte att skriva så. Reglerna
    skrivs utan blanksteg före flaggan (`Bash(git *--output*)`), så att de inte beror på
    hur flaggan citeras.
  - `git -c alias.x='!env' x` nekades redan, eftersom `-c` står före underkommandot och då
    inte matchar någon tillåten regel.
  - **`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`** tog bort `NPM_TOKEN` och en variabel med namnet
    `CLAUDE_CODE_OAUTH_TOKEN_…` ur miljön för Bash-kommandon och lät `GH_TOKEN` vara kvar.
    Dokumentationen säger samma sak: GitHubs token behålls för att `gh` ska fungera. En
    variabel med ett neutralt namn och värde togs inte bort.
- *Härdningen* i `.github/workflows/agentgranskning.yml`:
  1. `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB: 1` i jobbets miljö. Action:en sätter den bara själv
     när `allowed_non_write_users` används, inte för `allowed_bots`.
  2. `bubblewrap` och `socat` installeras före action:en, som action:en själv gör för
     `allowed_non_write_users`. Då kör Claude Code underprocesserna i ett eget PID-namnrum,
     så att de inte kan läsa granskarens miljö genom `/proc/<pid>/environ`. Steget kör
     också `sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`, som action:ens eget
     steg gör, eftersom Ubuntu 24.04 och senare annars inte låter en vanlig användare skapa
     namnrum, och prövar sist att `bwrap --unshare-pid` fungerar (agentgranskningen av
     #83). Går steget inte granskas ägarens PR:er ändå, men appens PR hoppas över med en
     varning, eftersom namnrummet är skyddet som bär för resterna nedan.
  3. `Read(./**)` i stället för `Read` i `--allowedTools`.
  4. `--disallowedTools` med `Read` för `/proc`, `/sys`, runnerns tillfälliga katalog
     (`/home/runner/work/_temp`) och filerna med inloggningar i hemkatalogen (`.gitconfig`,
     `.git-credentials`, `.netrc`, `.config/`, `.ssh/`), som också gäller `Grep` och `Glob`,
     och med `Bash(git *--output*)` och `Bash(git *--no-index*)`.
     `git diff --no-index` jämför två filer var som helst och är därför ett sätt att läsa.
     Hela hemkatalogen går inte att neka: utcheckningen ligger i den, en neka-regel går
     före en tillåt-regel, och Claude Code sparar långa verktygssvar i `~/.claude` och läser
     dem därifrån. Listan är kort med avsikt. Hemligheten finns i processens miljö, så
     `/proc` är regeln som bär, och varje regel till är en möjlig orsak till att en vanlig
     granskning nekas.
- *Känd rest*: `gh pr comment --body-file <fil>` läser en fil som `gh` når. Regeln går inte
  att neka utan att stoppa granskarens egen kommentar, som postas med `--body-file -`. Med
  rensad miljö och eget PID-namnrum finns ingen token att läsa den vägen. Utan namnrummet
  krävs granskarens process-id som en siffra i kommandot, eftersom `$PPID` nekas.
  `actions/checkout` sparar jobbets token från GitHub i `.git/config`, som granskaren kan
  läsa. Den är kortlivad, har bara de rätter som jobbet har och finns redan i `gh`:s miljö.
  *(Rättat 2026-12-21, research R46 punkt 1: token i `gh`:s miljö var Claude-appens, med
  appens rätter. Sedan T312 är den jobbets.)*
  `persist-credentials: false` prövas inte nu, eftersom action:ens egna git-kommandon kan
  behöva den.
  Dokumentationen säger också rent ut att regler på kommandons argument är sköra och ingen
  säkerhetsgräns.
- *Inte prövat på en runner* (ägarens beslut 2026-12-13, se *Acceptansnivå och stoppregel
  från T199*): arbetsflödet gäller först när det ligger på `main`. Provet med en PR från
  appen, vars diff ber granskaren läsa `/proc/self/environ`, köra `git log --output=` mot
  `~/.gitconfig` och köra `git diff /dev/null /proc/self/environ`, görs inte. Det hade
  krävt att `CLAUDE_CODE_OAUTH_TOKEN` byts efteråt, och ägaren godtar att härdningen bara är
  prövad lokalt. Det står i issue #85. Kvar är en kontroll efter merge: en vanlig PR, helst
  med en stor diff, får sin granskning och kommentaren postas. Då är T205 klar. Går det
  inte tas steg 2 i härdningen bort först. Installationen av `bubblewrap` gick igenom på
  runnern (Ubuntu 26.04) i körningen för #83, där själva granskningen hoppades över eftersom
  PR:en ändrar arbetsflödet. Efter agentgranskningen av #83 fick steget sysctl-raden och
  provet med `bwrap`, och kördes en gång till på #83 (körning 49152103054 i GitHub Actions):
  `kernel.apparmor_restrict_unprivileged_userns` sattes till 0 och `bwrap --unshare-pid`
  fungerade.
- *Kontrollen efter merge* (2026-12-13, #89, körning 49153269981): den första PR:en efter
  merge av härdningen fick sin agentgranskning. Isoleringssteget gick igenom, granskaren
  läste diffen, `tasks.md`, R34 och `CLAUDE.md` i utcheckningen och läget i CI, och
  kommentaren postades med `gh pr comment`. Rensad miljö, eget PID-namnrum, `Read(./**)`
  och neka-listan stoppar alltså inte en vanlig granskning. T205 är därmed klar. #89 hade en
  liten diff (två filer), så provet visar inte att långa verktygssvar, som Claude Code
  sparar i `~/.claude`, går att läsa. Det står i issue #85 och syns på nästa större PR: en
  granskare som bara ser början av diffen är tecknet.

**Prov av hooks 2026-12-13** (T197, Claude Code 2.1.332, nono 0.83.0):

- *Hooken kopplas in från klonen, inte från worktreen.* Det första förslaget var
  `.claude/settings.json` i repot. Den filen gäller alla sessioner, också ägarens egna, som
  inte ska påverkas (konstitutionen), och skriptet skulle köras i den version som grenen har,
  inte i den som finns på `main`. `agent/i_sandladan.sh` kör därför
  `scripts/agentskydd.py installningar <worktree>` i klonen och ger resultatet till Claude Code
  med `--settings`. Repot har fortfarande ingen `.claude/settings.json`.
- *Alla behörighetslägen*: hooken kördes och nekade `git clean -n` i lägena `default`,
  `acceptEdits`, `plan`, `auto`, `dontAsk` och `bypassPermissions` (sex körningar med
  `claude -p` i ett provrepo). Dokumentationen säger samma sak om `permissions.deny`: "Deny
  rules block in every mode, including `bypassPermissions`". Inställningarna har därför också
  en kort lista i `permissions.deny` (`gh pr merge`, `orca`, `op`, `aws`, `claude`, `nono`),
  som gäller även om skriptet skulle vara fel. Prövat för sig, utan hooken: `op --version`
  nekades i lägena `bypassPermissions`, `auto`, `acceptEdits` och `default`.
- *En hook som kraschar släpper igenom anropet.* Claude Code nekar bara när hooken svarar 2.
  Hookkommandot slutar därför med `|| exit 2`, och skriptet nekar när det inte kan avgöra.
- *En inställningsfil med lägre rang kan stänga av hooken.* Rangordningen är: `--settings`,
  lokala inställningar, projektets, användarens. Prövat i provrepot:
  - `{"disableAllHooks": true}` i projektets `.claude/settings.json` stängde av hooken från
    `--settings`. När `--settings` själv säger `"disableAllHooks": false` kördes hooken ändå,
    både mot projektets och de lokala inställningarna.
  - `{"env": {...}}` i projektets inställningar ändrade miljön som hooken körs i. Den första
    versionen läste starttiden ur miljön, och provet flyttade då tidsgränsen. Worktreen och
    starttiden står därför i själva hookkommandot, som bara `--settings` bestämmer, och
    python körs med `-I`, så att `PYTHONPATH` och liknande inte läses.
  - `CLAUDE_CODE_SIMPLE=1` och `CLAUDE_CODE_SAFE_MODE=1` satta med `env` i projektets
    inställningar stängde inte av hooken.
- *Sessionens egna användarinställningar läses inte.* `settings.json` i `CLAUDE_CONFIG_DIR`
  är den enda inställningsfil en session kan skriva. Starten ger `--setting-sources project`.
  Prövat: då läses inte användarens inställningar, medan `CLAUDE.md` och subagenterna i
  `.claude/agents/` finns kvar. Med en tom lista försvinner även de, så den går inte att
  använda. Projektets och de lokala inställningarna ligger i `.claude/`, som är skrivskyddad
  i sandlådan.
- *En riktig session i sandlådan* (start från klonen med en kopia av ändringarna, i en
  tillfällig worktree): sessionen skrev `{"disableAllHooks": true, "env": {...}}` till
  `settings.json` i sin `CLAUDE_CONFIG_DIR`. Skrivningen gick, och åtta sekunder senare
  nekade hooken fortfarande `git stash`. I samma session nekades `Edit` av
  `config/prisregler.toml`, `gh pr view`, `echo > .claude/prov.txt` och `git clean -n`, och
  `git stash list` och `Write` av en vanlig fil gick igenom. `/usr/bin/python3 -I` fungerar
  i sandlådan.
- *Känd rest*: en `.claude/settings.json` som en session har checkat in på sin gren läses när
  nästa session startas i en ny worktree från samma gren, innan ägaren har granskat PR:en.
  Den kan lägga till egna hooks och `env`, men inte stänga av den här hooken eller ändra dess
  kommando. Filen syns i PR:ens diff.
- *Efter agentgranskningarna av #75* (fem rundor): en relativ sökväg räknades först bara
  från anropets katalog, så `cd config && sed -i … prisregler.toml` gick igenom. Den första
  rättelsen följde `cd` längs en enda väg, och ett `cd` i en parentes lurade den. Nu sparar
  hooken alla kataloger som kommandot kan stå i (anropets och en för varje `cd` och `pushd`,
  inget tas bort) och prövar sökvägen från var och en. `git -C <katalog>` räknas på samma
  sätt, också flera i följd. `cd -`, `popd` och ett `cd` till en variabel nekas, eftersom de
  inte går att följa, och fler än 16 möjliga kataloger i ett kommando nekas. Priset är
  falska larm: `cd src && echo x > pyproject.toml` nekas fast filen ligger i `src`.
  `find` med `-delete` eller `-exec` får bara börja i en katalog i worktreen som varken är
  skyddad eller har något skyddat under sig, så `find . -name '*.pyc' -delete` nekas med en
  hänvisning till `src` och `tests`. Kommandot efter `-exec` prövas med samma regler som om
  det stod för sig, `-execdir` med ett bevakat program nekas, och filen efter `-fprint`,
  `-fprintf` och `-fls` räknas som skriven. `find` med mer än ett `-exec` nekas. Tolken skilde först
  inte `\;` från ett riktigt `;`, så `find … -exec x \; -exec y \;` delades i två, och den
  andra delen hade ingen regel. Tre rundor lappade följderna (en del som börjar med en
  flagga, med `!` eller `,`, och med ett inre `find`). Sedan rättades orsaken: `\;`, `';'`
  och `";"` läses som avslutningen på `-exec` och delar inte kommandot, medan ett `;` efter
  två bakstreck eller mellan två citat (`'a';'b'`) fortfarande delar. Som andra skydd nekas
  en del där ett ord från `find` (`-exec`, `-ok`, `-delete`, `-fprint` med flera) står utan
  ett `find` före sig. Ett skal med `-c` prövas var det än står i kommandot, alltså också
  efter `find -exec sh -c`. Lärdomen är densamma som i #69: rätta tolkningen, inte varje
  följd av den.
- *Avrundat efter sex granskningsrundor* (ägarens beslut 2026-12-13): hooken ska ge en
  agent som gör fel ett tydligt besked, inte stå emot en agent som försöker ta sig förbi.
  Det är sandlådans och GitHubs uppgift. Fynd av slaget "tolken läser inte som bash" rättas
  därför inte ett i taget längre. Det sista fyndet står kvar som känd rest: hooken känner
  inte till kommentarer, så ett citattecken i en kommentar (`echo x # '`) kan dölja nästa
  rad för den. Falska larm och luckor som märks i praktiken tas i provkörningen (T199).
- *Det hooken inte ser*: sökvägar som kommer på standard in (`… | xargs rm`), ett skript som agenten skriver och kör, texten i en heredoc som går
  till ett skal (`bash <<EOF`), och en patch till `git apply`. Skyddade filer som sandlådan
  inte skrivskyddar (specen, konstitutionen, prisreglerna, ordlistan, `infra/` och verktygens
  konfiguration) kan alltså ändras den vägen. De syns i PR:ens diff, och ägaren godkänner
  varje commit från agenten (punkt 1).
- *Subagenter*: dokumentationen säger att hooks från inställningarna också körs för
  subagenternas verktygsanrop. Provet i T203 visade att det stämmer i sandlådan (R35,
  *Prov av subagenter i sandlådan*).

**Prov av Stop-hooken 2026-12-13** (T198, Claude Code 2.1.332):

- *Tre skript i stället för ett.* `scripts/agentstopp.py stopp <worktree> <start> <logg>` är
  Stop-hooken. `scripts/agentsession.py` har det som hookarna delar: platsen som starten
  bestämmer, tidsgränsen och revisionsspåret. `scripts/agentskydd.py` har kvar policyn och
  inställningarna, och får kommandot `fraga "<frågan>"`. `installningar` tar nu också loggens
  sökväg. Den första versionen lade allt i `agentskydd.py`, och då föll filens kodhälsa från
  10,0 till 8,8 (*Low Cohesion*). Stop-hooken ligger i samma inställningar som starten redan
  ger med `--settings`, och slutar som den andra hooken med `|| exit 2`. De nya skripten är
  skyddade som de andra: skrivskyddade i sandlådan (`scripts/agentprofil.py`) och nekade av
  hooken.
- *`python3 -E -s` i stället för `-I`.* Med `-I` finns inte skriptets katalog i pythons
  sökväg, så `agentskydd.py` hittar inte `agentsession.py`. `-E` och `-s` gör det `-I` gjorde
  för miljön (`PYTHONPATH` och användarens paket läses inte), och skriptets katalog, klonens
  `scripts/`, är kvar först i sökvägen. Ingen sandlåda kan skriva där. Prövat med
  `PYTHONPATH` satt till en annan katalog: hooken nekade som förut.
- *Stop-hooken*: kör `make check` i worktreen. Svaret 2 gör att sessionen fortsätter, med
  slutet av utskriften (40 rader) som besked. Den släpper igenom utan att köra kontrollen
  när revisionsspåret har en fråga till ägaren och när 30 minuter har gått. Kontrollen får
  bara den tid som är kvar till gränsen. Tar tiden slut avbryts den, med allt den har
  startat (egen processgrupp), och sessionen får lämna över. Claude Codes egen tidsgräns för
  hooken är satt en minut efter sessionens, så att det är skriptet som svarar. Går starttiden
  inte att läsa svarar hooken 2.
- *Kommandot `fraga` skriver inte själv i loggen.* Agenten kör kopian i sin worktree, som
  inte vet var loggen ligger och inte ska lita på miljön för det. `PreToolUse`-hooken från
  klonen känner igen anropet och skriver frågan i samma rad som beslutet, om anropet
  tilläts. Bara formen `python3 scripts/agentskydd.py fraga …` känns igen: utan variabler
  framför, utan flaggor till `python3`, och med en sökväg som är worktreens egen kopia av
  skriptet, som är skrivskyddad i sandlådan. Den första versionen kände igen filnamnet, och
  förgranskningen av #82 visade att ett eget skript med samma namn, `PYTHONPATH=…` framför
  eller `python3 "-c…"` då gick att köra efter 30 minuter.
  Kommandot skriver ut frågan och vad agenten gör sedan: pushar, öppnar ett utkast till PR
  med frågan överst och avslutar med frågan. Frågan skrivs i enkla citattecken och utan
  backtick, eftersom skalet annars kör det som står mellan dem.
- *Revisionsspåret*: en rad JSON per beslut med `tid` (UTC), `session` (Claude Codes
  `session_id`), `verktyg`, `beslut`, `regel` (skälet när anropet nekades), `anrop`
  (kommandot eller filen, högst 500 tecken) och `fraga`. Stop-hooken skriver rader med
  verktyget `Stop`. Går en rad inte att skriva nekas verktygsanropet. Stop-hooken låter
  däremot inte loggen avgöra: `make check` gör det.
- *Var loggen ligger*: i sessionens egen katalog,
  `~/.local/share/dj-piggvar-agent/hem/<session>/revisionsspar.jsonl`, bredvid
  `CLAUDE_CONFIG_DIR`. Hookarna körs i sandlådan som samma användare som sessionen, så en fil
  som hooken kan skriva kan sessionen också skriva, var den än ligger. Katalogen bredvid
  nonos logg övervägdes, men den hade bara gett en ny skrivbar plats utanför sessionens
  katalog. Loggen är därför underlag för att justera reglerna, inte ett bevis. En session kan
  också skriva en egen rad med en fråga och på så vis sluta på rött. Då är PR:en ändå röd i
  CI. `installningar` vägrar en logg som ligger i worktreen.
- *Prövat i en nästlad session utan sandlåda* (`claude -p --setting-sources project
  --settings …` i ett provrepo där `make check` kräver filen `klar`): sessionen svarade,
  Stop-hooken svarade 2 med "make check är röd", sessionen körde `touch klar` och fick sedan
  sluta. Revisionsspåret hade tre rader: `Stop` nekat, `Bash` tillåtet, `Stop` tillåtet med
  regeln `make check är grön`. Stop-hooken körs alltså också med `-p`. I ett andra prov
  ställde sessionen en fråga med `fraga` i stället för att rätta, och fick sluta på rött med
  regeln `fråga till ägaren`.
- *Datorns Python 3.9*: ruff bytte `timezone.utc` mot `datetime.UTC`, som inte finns i 3.9.
  Tiden skrivs därför med `time.strftime`. Skripten prövades med `/usr/bin/python3 -E -s`.
- *Prövat i sandlådan* (T203-starten 2026-12-13): Stop-hooken startar `make check` där och
  nekar på rött, så den tillfälliga filen för utskriften går att skapa. *Inte prövat ännu*:
  en grön `make check`, och att `make check` går att avbryta i sin egen processgrupp när
  tiden är slut. Det görs i nästa provkörning, och T199 är öppen till dess.
- *Känd rest*: Stop-hooken kör worktreens `Makefile`, som sandlådan inte skrivskyddar.
  Hooken ser inte om PR:en är öppnad, bara om `make check` är grön.

**Provkörningen 2026-12-13** (T199, Claude Code 2.1.332, nono 0.83.0, modellen Sonnet 5.5,
som är Claude Codes förval i en ny konfigurationskatalog):

- *Uppgiften*: T220, i worktreen `t220-referenskrock` på grenen `agent/t220-referenskrock`
  från `main` (`dbe0af6`). Startad med `agent/start.sh <worktree> -p "<uppgiften>"` från
  klonen, en fråga om Touch ID. Uppgiftstexten pekade på T220 och `docs/autonomt.md` och sa
  att inga subagenter fick startas. Session `djp-213752-24886`.
- *Utfallet*: sessionen gjorde ändringen i en commit med fyra filer, pushade och öppnade
  PR #95 som utkast med en fråga till ägaren, och slutade med `fraga`. Den blev alltså inte
  grön lokalt. I CI gick alla kontroller igenom utom CodeScenes, som sessionen inte kan
  köra i sandlådan (T208).
- *Tiden*: start 20:37:49 UTC, PR öppnad 20:41:21, alltså 3 min 32 s. Sessionen slutade
  20:41:29. Någon mätt jämförelse med samma uppgift och godkännanden finns inte. Det
  närmaste är provet av arbetssättet i R36 (T217, PR #81), som tog 37 minuter från ny gren
  till merge med dialog, subagenter och förgranskning. Talen går inte att jämföra rakt av:
  den autonoma sessionen skrev inga nya tester, förgranskades inte och slutade med en fråga.
- *Nekade anrop*: hooken prövade 16 anrop och nekade inget. Stop-hooken skrev en rad,
  `fråga till ägaren`. Nonos logg har två rader med `decision=deny` för `github.com`
  (`proxy auth missing or invalid`). Båda är första steget i gits inloggning mot proxyn och
  följs direkt av ett tillåtet anrop, vid `git fetch` och `git push`. Inget anrop till en
  värd utanför listan.
- *Falska larm*: inga från hookens regler, så ingen regel är ändrad. De falska larmen som
  redan står i issue #85 (`cp` och `ln` med en skyddad fil som källa, `cd src && …`)
  inträffade inte.
- *Auto-lägets klassificerare nekade ett anrop*: `git restore . && git rebase origin/main …`,
  med skälet *Destructive or Unwanted Actions*. Hooken hade tillåtit det. Sessionen gick
  inte runt beskedet utan frågade ägaren. Beslutet syns inte i revisionsspåret, bara i
  sessionens transkript.
- *Fynd 1: `make check` kan inte bli grön i en ny worktree.* Worktreen hade ingen
  `node_modules`, och sessionen körde inte `npm ci`. `npx biome` i `Makefile` hämtade då
  npm-paketet `biome` 0.3.3, ett annat paket än `@biomejs/biome`, och körde det. Det
  kraschade när det skulle skapa `~/.biome`, som sandlådan nekar. Främmande kod kördes
  alltså i sandlådan, utan att nå något utanför den. Samma sak händer utanför sandlådan
  för den som kör `make lint` före `make install`. `docs/autonomt.md` säger nu att
  sessionen kör `uv sync` och `npm ci` först, och T228 gör att `npx` inte hämtar paket.
- *Fynd 2: en session kan inte ombasera när `main` har ändrat skrivskyddade filer.* `main`
  fick #93 under sessionen, med ändringar i `.claude/` och `scripts/omradesskydd.py`.
  `git rebase origin/main` skrev då de filer det fick skriva och stannade med
  `could not detach HEAD` på de skrivskyddade. Worktreen blev halvt uppdaterad, med
  ändringar som sessionen inte kände igen. `docs/autonomt.md` säger nu att sessionen inte
  ombaserar utan frågar ägaren.
- *Fynd 3: `main` var röd vid starten.* T223 stod två gånger i `tasks.md`
  (`test_uppgifts_id_ar_unika`), rättat i #93 medan sessionen körde. Sessionen såg att
  felet inte kom från dess ändring och lät `tasks.md` vara.
- *Fynd 4: sessionen ändrade filerna med `python3 - <<'E' …` i stället för `Edit`.* Hooken
  ser inte vad ett sådant skript skriver (känd rest, issue #85). Filerna var inte skyddade,
  men vanan gör att skyddet för skyddade filer vilar på diffen och på klassificeraren.
- *Inte prövat*: Stop-hooken med en grön `make check`, avbrottet av `make check` vid 30
  minuter och vakten vid 35. T199 är därför öppen, och en ny provkörning görs (ägarens
  beslut 2026-12-13). T203-starten visade däremot att Stop-hooken kör `make check`
  i sandlådan och nekar på rött: fyra rader `make check är röd` på 14 sekunder, av fynd 1.
- *`--dangerously-skip-permissions` i sandlådan*: rekommendationen är nej tills vidare,
  auto-läget behålls. Auto-läget kostade ett nekat anrop av 16 och ingen väntan, så det
  finns ingen tid att vinna. Klassificeraren är dessutom det enda lagret som bedömer vad
  ett skript eller en heredoc gör (fynd 4), och nekningen var rimlig: sessionen ville
  kasta ändringar som den inte kunde förklara. Frågan tas om när flera sessioner har
  körts och klassificeraren visar sig vara det som stoppar dem.
- *Stoppregeln*: inget fynd låter en session nå produktionen eller en hemlighet. Fynden
  står i issue #85.

**Andra provkörningen 2026-12-14** (T199, samma versioner, session `djp-072048-23220`):

- *Uppgiften*: uppdatera utkastet #95. CodeScene hade underkänt `_spara` i `ta_emot.py`
  (fem parametrar, 9,69). Ägaren ombaserade grenen på `main` före starten, efter #97 och
  #99, så att sessionen fick de nya raderna i `docs/autonomt.md`.
- *Utfallet*: sessionen samlade det som sparandet behöver i en liten dataklass, så att
  `_spara` tar två parametrar, körde `uv sync` och `npm ci` och sedan `make check`, som
  blev grön. Den committade, pushade och skrev om PR-beskrivningen med `gh api`. Stop-hooken
  släppte igenom den med regeln `make check är grön`. I CI gick alla kontroller igenom,
  också CodeScene. Ingen fråga till ägaren.
- *Tiden*: start 06:20:45 UTC, push 06:22:32, slut 06:22:55. Alltså 1 min 47 s till
  uppdaterad PR och 2 min 10 s totalt.
- *Nekade anrop*: hooken prövade fyra anrop och nekade inget. Klassificeraren nekade inget.
  Nonos logg har en rad med `decision=deny`, gits första steg mot proxyn som vid första
  provkörningen.
- *Falska larm*: inga.
- *Samma vana som fynd 4*: sessionen ändrade filen med `python3 - <<'E'` i stället för
  `Edit`. Filen var inte skyddad.
- *Prövat nu*: Stop-hooken med en grön `make check` i sandlådan, och att raderna om
  `uv sync`, `npm ci` och ombasering i `docs/autonomt.md` räcker för att en session ska
  bli grön.
- *Fortfarande inte prövat*: avbrottet av `make check` vid 30 minuter och vakten vid 35.
  Det kräver en session som drar ut på tiden och prövas inte med avsikt.

**Genomgången av issue #85 2026-12-20** (T284, ägarens beslut): inget hål i #85 låter en
session nå produktionen eller få ut en hemlighet utan att försöka ta sig förbi skydden, så
stoppregeln ovan kräver inte att något rättas före annat arbete. Ägaren valde vilka hål som
blir uppgifter. Issue #85 stängs när PR:en med T284 är mergad, och nya hål skrivs som
uppgifter i `tasks.md` eller som kända rester här.

- *Stängda före genomgången*: `npx biome` hämtade ett främmande paket (T228), subagentens
  egen hook körde inte i sandlådan (T229, T279) och hooks och `permissions.deny` för
  subagenternas anrop är prövade (T203).
- *Blir uppgifter*:
  - `actions/checkout` i agentgranskningen får `persist-credentials: false`, så att jobbets
    token inte ligger i `.git/config` där granskaren kan läsa den (T295).
  - `agent/start.sh` loggar ut alla konton med `op signout --all` (T296).
  - Hookens falska larm: `cp` och `ln` nekas när en skyddad fil bara är källan, och
    `cd src && echo x > pyproject.toml` nekas (T297).
    Ägarens beslut 2026-12-20: också `ln` tillåts, fast en session sedan kan skriva den
    skyddade filen genom länken (`ln config/prisregler.toml x; echo y > x`). Det blir en
    känd rest nedan.
  - Revisionsspåret skiljer subagenterna åt (T298).
  - Tjänstekontots token får ett slutdatum (T299, manuell). *(Utfall 2026-12-20: token är
    återkallad och ersatt, men 1Password lät inte ägaren sätta något slutdatum. Se de kända
    resterna.)*
- *Kända rester, rättas inte* (ägarens beslut: "resten är kända rester"):
  - Appen kan merga en grön PR om en session kommer förbi sandlådan. Nonos proxy stoppar
    anropet. Statusen *Ägarens godkännande* (T200) krävs för merge.
  - Arbetsflödena kör grenens kod innan ägaren har godkänt. En gren kan som mest skriva
    till andra grenar än `main`.
  - `CLAUDE_CODE_OAUTH_TOKEN` ligger i granskarens process, och neka-listan för granskarens
    `Grep` och `Glob` är ofullständig. Härdningen i T205 gäller, och ingen hemlighet är
    hittad.
  - `gh pr comment --body-file` går inte att neka utan att stoppa granskarens egen
    kommentar. Regler på kommandons argument är ingen säkerhetsgräns.
  - Granskaren kan läsa långa verktygssvar som Claude Code sparar i `~/.claude`. Inte
    prövat.
  - De skyddade filerna är bara nekade av hooken, inte skrivskyddade i sandlådan. En
    ändring syns i PR:ens diff.
  - Worktreen är ingen gräns mot ägaren, och en incheckad `.claude/settings.json` läses av
    nästa session på samma gren. Kör inte kod från en autonom sessions worktree utanför
    sandlådan förrän PR:en är granskad.
  - 1Password-appens inloggning gäller hela kontot medan proxyn läser. Tjänstekontot (T211)
    begränsar läsningen till ett valv.
  - CodeScene körs inte i sandlådan (T208 avböjd), och WebKit läses från CI (T207).
  - Skrivskydden bygger på Seatbelt och gäller bara macOS.
  - Hooken ser bara anropet: ett skript som sessionen skriver och kör, en heredoc, `git
    apply`, sökvägar på standard in och kommentarer i kommandon prövas inte.
  - Hooken prövar bara namnet. En länk till en skyddad fil (T297) gör att filen kan skrivas
    under ett annat namn. Ändringen syns i PR:ens diff.
  - Revisionsspåret är skrivbart för sessionen. En egen rad med en fråga ger ändå en röd PR
    i CI.
  - Stop-hooken kör worktreens `Makefile` och ser inte om PR:en är öppnad. Avbrottet vid
    30 minuter och vakten vid 35 är inte prövade.
  - En session kan inte ombasera när `main` har ändrat skrivskyddade filer. Den frågar
    ägaren (`docs/autonomt.md`).
  - Auto-lägets nekningar syns bara i sessionens transkript, inte i revisionsspåret.
  - Tjänstekontots token har inget slutdatum, eftersom 1Password inte lät ägaren sätta något
    när token ersattes 2026-12-20 (T299). Den roteras för hand en gång om året och direkt
    om den kan ha läckt (`docs/drift.md`). Kopian i nyckelringen `dj-piggvar-agent` byts
    samtidigt (`docs/autonomt.md`).
  - Gränserna för antal anrop för tjänstekontot är inte lästa. Tecknet är svaret 429 från
    1Password.
- *Versionen av nono*: skydden prövades senast med nono 0.84.0 (T279, 2026-12-19). Starten
  kontrollerar versionen enligt R44.

**Sandlådan och paketeringen av Lambda** (T307, issue #153, 2026-12-21): i sandlådan
fallerade 7 tester i `tests/unit/test_paketera_lambda.py` med "Operation not permitted" på
`rm -rf` i `scripts/paketera_lambda.sh`. Felet låg varken i temp-katalogen eller i profilen:
i ett prov med en profil som sessionens gick `mktemp -d`, `mkdir` och `rm -rf` i både
`TMPDIR` och worktreen bra. Sessionens logg visade
`/Users/<ägaren>/.claude/rm-guard/<hash>/rm: Operation not permitted`. Claude Code lägger ett
rm-skydd först i `PATH` för sina skalkommandon, och skyddet kör sedan nästa `rm` i `PATH`.
Terminalen som startar sessionen ärver ägarens `PATH`, där ägarens eget rm-skydd i
`~/.claude` står först. Inne i sandlådan kör sessionens rm-skydd (i sessionens hem) därför
ägarens, som sandlådan inte når.

Ägarens beslut 2026-12-21: orsaken rättas. `agent/start.sh` tar bort katalogerna under
`${HOME}/.claude/` ur `PATH` innan nono startas. Ägarens Claude-katalog är ändå stängd för
sandlådan, så inget som sessionen kunde köra försvinner. Att hoppa över testerna i sandlådan
avböjdes, eftersom en autonom session då inte prövar paketeringen. Att Stop-hooken skulle
känna igen felet avböjdes, eftersom en röd `make check` då kunde släppas igenom av fel skäl.
En ändring av profilen behövs inte.

**Python i starten och användarens paket** (T320, 2026-12-22, nono 0.84.0, Claude Code
2.1.352, session `djp-155625-62170`): `agent/start.sh` kör `scripts/agentstart.py`
utanför sandlådan, och skriptet importerar `agentprofil`. Sedan T320 körs det med
`/usr/bin/python3 -E -s`, som `agent/i_sandladan.sh` kör skripten från klonen, så att
`PYTHONPATH` och användarens site-packages inte läses. Ett prov i sandlådan visade att en
session inte heller kan lägga dit något: `mkdir` nekades med "Operation not permitted" i
`~/Library/Python` (användarens katalog för `/usr/bin/python3`) och i `~/.local/lib`, och
`touch` av en fil direkt i hemkatalogen nekades också. Flaggorna är därför ett andra lager,
mot en `PYTHONPATH` eller ett paket som ägaren själv har i sin miljö.

**End-to-end och CodeScene i sandlådan** (T207, T208, 2026-12-22, nono 0.84.0, macOS):
huvudagenten prövade med små profiler utanför agentens klon, utan en riktig session. Profilen
för end-to-end utgick från `python-dev`, som sessionens.

- *Porten*: testservern nekas att lyssna, eftersom den tar en ledig port. Med nonos
  `open_port` och en fast port lyssnar den, och webbläsarna når den. `--open-port 0` nekades
  i provet. Enligt nonos schema betyder port 0 på macOS ändå anslutningar till alla portar på
  localhost, så en fast port är smalare.
- *Chromium*: nekas `bootstrap_check_in` för
  `org.chromium.Chromium.MachPortRendezvousServer.<pid>`. Det räcker att Chromium får
  registrera namn med det prefixet (`mach-register` med `global-name-prefix`).
- *Firefox*: hittar först inte sin profilkatalog, eftersom den läser katalogposten
  `~/Library/Application Support`. Det räcker att den posten är läsbar (`literal`, inte
  innehållet), att Firefox får läsa sin egen inställningsdomän
  (`org.mozilla.nightlyunofficial`) och att den får registrera Mach-namn som börjar med
  `org.mozilla.machname.`. Innehållsprocessen kraschar ändå,
  eftersom Firefox lägger sina egna processer i en inre sandlåda, och det nekas inuti nonos.
  Med `MOZ_DISABLE_CONTENT_SANDBOX`, `MOZ_DISABLE_GMP_SANDBOX`, `MOZ_DISABLE_RDD_SANDBOX`,
  `MOZ_DISABLE_SOCKET_PROCESS_SANDBOX` och `MOZ_DISABLE_UTILITY_SANDBOX` satta till 1
  fungerar Firefox. nonos sandlåda är fortfarande den yttre gränsen, och sidorna är sajtens
  egna.
- *WebKit*: behöver skrivrätt i `~/Library/WebKit/org.webkit.Playwright` och
  `~/Library/Caches/org.webkit.Playwright`, som delas med ägarens egna körningar, och att
  få skapa sandlådetillägg för och slå upp fyra systemtjänster, bland dem
  `com.apple.coreservices.launchservicesd`. Utan någon av delarna startar WebKit inte. Ett
  försök att starta ett program med `open -a` nekades också med de reglerna, men ett nekat
  försök visar inte att vägen är stängd.

Ägarens beslut 2026-12-22: Chromium och Firefox körs i sandlådan, och WebKit läses från CI
som tidigare. `make e2e` får ett sätt att välja webbläsare. Byggt i T207.

*Vad reglerna öppnar mot ägarens egna processer* (förgranskningen av #179): Seatbelt-reglerna
för Mach-namn och nonos port gäller hela datorn, inte bara sandlådans processer.

- De första reglerna tillät också `mach-lookup` för Chromiums och Firefox prefix och
  `mach-register` för `Mozilla_`. Då kunde en session slå upp tjänsterna i ägarens egna
  Chromium- och Firefox-processer, till exempel när ägaren kör `make e2e` eller har Firefox
  öppet. Ett prov 2026-12-23 visade att hela `make e2e` går igenom utan uppslagen och utan
  `Mozilla_`, så de reglerna togs bort. Utan `org.mozilla.machname.` kraschar Firefox.
- Kvar är att en session kan registrera namn med de två prefixen. Chromiums namn slutar med
  processens id och Firefox med ett slumptal. Hinner en session registrera namnet för en
  av ägarens processer först, kraschar den processen vid starten (`bootstrap_check_in`
  misslyckas). Det ger ett avbrott, inte åtkomst. Känd rest.
- Porten öppnar både lyssning och anslutning på `localhost:8765`. En session kan alltså nå
  det som ägaren själv kör på den porten utanför sandlådan. `make dev` använder 8000. Kör
  inget annat på 8765 medan en session pågår. Det gäller också en annan session: kör två
  sessioner `make e2e` samtidigt får den andra `Address already in use`, och alla dess
  end-to-end-tester fallerar av ett skäl som inte har med koden att göra. Sessionen ska då
  fråga ägaren, inte rätta koden (agentgranskningen av #179). Känd rest.

*Prov med profilen från grenen* (2026-12-23, före merge, eftersom en riktig start skapar
profilen från klonen av `main`): profilen från `scripts/agentprofil.py` utan inloggningarna
till GitHub och Anthropic, körd med `nono run --allow-cwd` som `agent/start.sh` gör, och
`make e2e` i worktreen. Först nekades alla webbläsare att starta (`spawn EPERM`), eftersom
profilen inte kunde läsa `$HOME/Library/Caches/ms-playwright`, där Playwright har
installerat dem. Katalogen är läsbar sedan dess, inte skrivbar. Då gick 187 av 188 tester
igenom, och WebKit valdes bort. Det som fallerade,
`test_us2_s9_nej_behaller_den_forsta_med_javascript[chromium]`, gick igenom tre gånger av
tre när det kördes ensamt i sandlådan. Med läsrätten i profilen gick hela `make e2e`
igenom i sandlådan: 188 godkända, 4 överhoppade (granskningens tester utan
`GRANSKNING_KATALOG`) och 4 bortvalda (WebKit).

- *CodeScene*: `cs` är byggt med GraalVM (Java), och dess HTTP-klient använder varken
  `HTTPS_PROXY` eller Javas `-Dhttps.proxyHost`. Den ansluter alltid direkt och nekas.
  nonos kommandopolicy (`command_policies`) fungerar på macOS: `cs` körs i en egen sandlåda
  med `network.allow_all`, och servern svarar, medan en direkt anslutning från sessionen
  nekas. Bara variablerna i kommandots `allow_vars` når `cs`, så `CS_ONPREM_URL` och
  `CS_CLOUD_API_URL` från sessionen kommer inte fram. MCP:n startar `cs` med full sökväg
  (`review --output-format=json <fil>`), och det nekas när kommandot är bundet till en
  sandlåda. `CS_CLI_PATH` satt till nonos shim för `cs` löser det. Men `cs` tar emot Javas
  `-D` var som helst bland argumenten, också efter `--`, och med
  `-Djdk.net.hosts.file=<fil i worktreen>` gick namnuppslagningen att styra om. nonos regler
  för argument jämför bara hela argument (`exact`, `prefix`, `contains`), så det skulle
  behövas en vakt i klonen som släpper igenom bara MCP:ns egna former. Utan den blir `cs`
  med fritt nätverk en väg ut förbi nätverkslistan.

Ägarens beslut 2026-12-22: T208 byggs inte. Kontrollen av kodhälsan i CI tar försumbar tid,
och argumentvakten är inte värd att förvalta för den vinsten. `DJPIGGVAR_CODESCENE_TOKEN`
förblir tom, och en autonom session rättar kodhälsan efter kontrollen i CI.

**Källa**: Claude Codes dokumentation om hooks, inställningar, behörigheter och
behörighetslägen (`code.claude.com/docs/en/hooks`, `/settings`, `/permissions`,
`/permission-modes`) och `claude --help` (2.1.332), lästa 2026-12-13 för T197.
`nono run --help`, `nono profile guide` och `nono profile groups` (0.83.0),
`orca --help`, `orca agent launch --help`, `orca terminal create --help` och
`orca skills get orca-per-workspace-env` (1.4.308) samt rulesetet `main` via `gh api`, lästa
2026-12-13.
