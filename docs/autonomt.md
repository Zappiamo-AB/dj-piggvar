# Autonoma agentsessioner

En autonom session arbetar från uppgift till öppen PR utan att ägaren godkänner varje steg.
Den körs i en sandlåda och arbetar som GitHub-appen `dj-piggvar-agent`. Beslutet och skälen
står i research R34, reglerna i konstitutionen (Arbetsflöde och kvalitetsgrindar).

**Läget 2026-12-13**: sandlådan och starten finns (T196), hooken som nekar förstörande
kommandon och skyddade filer (T197) och Stop-hooken, revisionsspåret och kommandot `fraga`
(T198), och agentgranskningen i CI är härdad mot text från agentens gren (T205). Skydden som
konstitutionen kräver före en autonom session finns alltså. Starten läser 1Password med ett
tjänstekonto som bara når agentens valv (T211). En första provkörning är gjord (T199, research R34,
*Provkörningen*): en session tog T220 från start till utkast till PR på under fyra minuter,
och hooken nekade inget av 16 anrop. Den slutade med en fråga. Den andra (2026-12-14)
rättade ett fynd från CodeScene i samma PR och slutade grön efter drygt två minuter. Kända hål och rester i skydden står i research R34, *Genomgången av issue #85*.

## Vad en session kan och inte kan

| | |
|---|---|
| Skriva | sin worktree, sessionens egen katalog (ny för varje session) och gits data: `objects/`, `refs/`, `logs/` och den egna worktreens gitdata (inte andra worktrees) |
| Läsa men inte skriva | `.claude/`, `.github/`, `agent/`, `.mcp.json`, `scripts/agenttoken.py`, `scripts/agentprofil.py`, `scripts/agentstart.py`, `scripts/agentskydd.py`, `scripts/agentskyddat.py`, `scripts/agentbetrodda.py`, `scripts/agentflaggor.py`, `scripts/agentkedja.py`, `scripts/agentsession.py`, `scripts/agentstopp.py`, `scripts/subagentskydd.py`, `scripts/omradesskydd.py`, grindarnas filer (`config/*-baslinje.json`, `docs/matt/historik.json` och `.codescene/custom-quality-gates.json`) och allt annat i huvudrepots `.git`: `config`, `hooks`, `commondir`, worktreens `.git` och pekarfilerna för alla worktrees |
| Inte flytta, byta ut eller ta bort | katalogerna ovanför det skyddade, till exempel `config/`, `docs/`, `scripts/` och worktreens rot. Oskyddade filer i dem går att skriva. Saknas en sådan katalog kan sessionen inte skapa den |
| Inte skapa | ett eget repo (`.git`) någonstans under worktreen |
| Inte nå | `~/.aws`, `~/.ssh`, ägarens `~/.claude`, nyckelringen, 1Password, Orca, inställningsfilen och sessionens profil |
| Nätverk | Anthropic, GitHub, PyPI och npm. Allt annat nekas |
| GitHub | läsa allt publikt, pusha grenar, skapa och ändra PR:er och issues i det här repot, kommentera och sätta etiketter. Inte merga, inte ändra arbetsflöden eller rulesets |
| Hooken nekar | förstörande kommandon, skrivning till skyddade filer, andra MCP-verktyg än CodeScenes granskning och, efter 30 minuter, allt utom överlämningen (se *Det hooken nekar*) |
| Sluta | bara när `make check` är grön, efter en fråga till ägaren eller när tiden är slut (se *Så slutar en session*) |
| Tid | efter 30 minuter bara överlämning, efter 35 minuter stoppas sessionen |

Sessionen ser aldrig appens nyckel, appens token eller Claude-inloggningen. Nonos proxy
lägger på dem utanför sandlådan.

## Installera (en gång)

1. Verktyg: `brew install nono 1password-cli`. I 1Password-appen: Inställningar → Utvecklare →
   *Integrera med 1Password CLI*. nono ska vara minst 0.84.0, den version som skydden är
   prövade med (research R44). Starten stannar med en äldre, se *Starta en session*.
2. Klonen med reglerna. Den ligger utanför alla worktrees, och ingen sandlåda kan skriva i den:

   ```sh
   git clone https://github.com/Zappiamo-AB/dj-piggvar.git ~/.local/share/dj-piggvar-agent/regler
   ```

3. Stäng av repon utan `.git` i gits egna inställningar. En session kan inte skapa ett eget
   repo med `.git` i worktreen, men en katalog med bara `HEAD`, `objects/` och `refs/` går
   inte att förbjuda. Git läser en sådan bara om det körs i just den katalogen, och den här
   inställningen stänger även det. Starten vägrar när den saknas:

   ```sh
   git config --global safe.bareRepository explicit
   ```

4. Inställningsfilen `~/.config/dj-piggvar-agent/installningar` med platserna i 1Password.
   Inga hemligheter står i filen, och den ligger inte i repot:

   ```
   DJPIGGVAR_AGENT_NYCKEL=op://<valv>/<objekt>/private key
   DJPIGGVAR_CLAUDE_TOKEN=op://<valv>/<objekt>/credential
   DJPIGGVAR_CODESCENE_TOKEN=
   DJPIGGVAR_TJANSTEKONTO=op://<ett annat valv>/<objektets id>/credential
   ```

   - `DJPIGGVAR_AGENT_NYCKEL`: GitHub-appens privata nyckel (`docs/drift.md` §3).
   - `DJPIGGVAR_CLAUDE_TOKEN`: en token från `claude setup-token`.

     De två raderna ovan krävs. Saknas en av dem, eller är den tom, stannar starten med
     felet att den saknas i inställningarna (`scripts/agentstart.py`, T210). Starten vägrar
     också en worktree eller en sessionskatalog vars sökväg har en radbrytning, eftersom
     `agent/start.sh` läser skriptets svar en rad i taget.
   - `DJPIGGVAR_CODESCENE_TOKEN`: lämnas tom. CodeScene-MCP:n körs inte i sandlådan (T208
     avböjd 2026-12-22, research R34), och en token här syns i sandlådans miljö utan att
     göra nytta.
   - `DJPIGGVAR_TJANSTEKONTO`: token för tjänstekontot i 1Password som bara har läsrätt
     till agentens valv, där nyckeln och Claude-token ligger (T211, `docs/drift.md` §3).
     Token ligger i ett annat valv än agentens, så att tjänstekontot inte kan läsa sin egen
     token. Utan raden läser nono och proxyn genom 1Password-appen under hela sessionen,
     och appens inloggning når då hela ditt 1Password. 1Password döper objektet till
     *Service Account Auth Token: <namn>*, och ett kolon får inte stå i en `op://`-plats.
     Använd därför objektets id, som `op item list --vault "<valvet>"` visar.

## Starta en session

Kör alltid skriptet i klonen, aldrig kopian i en worktree:

```sh
~/.local/share/dj-piggvar-agent/regler/agent/start.sh <worktree> "<uppgiften>"
```

Det som står efter worktreen skickas vidare till `claude`, till exempel `-p "<uppgiften>"`
för en körning utan dialog. Modellen är Claude Codes förval. Välj en annan med `--model`.

Från Orca, så att sessionen syns som en terminal i worktreen. Orca visar den som en vanlig
terminal, utan agentstatus:

```sh
orca terminal create --worktree path:<worktree> \
  --command "$HOME/.local/share/dj-piggvar-agent/regler/agent/start.sh <worktree>"
```

**Utan Touch ID**, för en loop som du själv har satt upp och övervakar:

```sh
# En gång, och efter varje byte av token: lägg token i nyckelringen dj-piggvar-agent.
# Kommandot går på standard in till `security -i`, så token syns inte på kommandoraden eller i
# historiken. Använd inte `-w` med fråga: den kapar värdet på 128 tecken, och token är längre.
# Byt id:t mot objektets id i DJPIGGVAR_TJANSTEKONTO i inställningsfilen.
NYCKELRING=~/Library/Keychains/dj-piggvar-agent.keychain-db
# Bara första gången, eller på en ny dator: skapa nyckelringen med ett nytt lösenord, spara
# lösenordet i objektet dj-piggvar-agent.keychain-db i 1Password, och låt den låsa sig efter
# 10 timmar och när datorn vilar.
security create-keychain "$NYCKELRING"
security set-keychain-settings -l -u -t 36000 "$NYCKELRING"
# Varje gång token byts:
security unlock-keychain "$NYCKELRING"
{ printf 'add-generic-password -U -a %s -s dj-piggvar-tjanstekonto -w ' "$USER"
  op read -n "op://1password service accounts/<objektets id>/credential"
  printf ' %s\n' "$NYCKELRING"; } | security -i
# Kontrollera längden (cirka 850 tecken, inte 128):
security find-generic-password -a "$USER" -s dj-piggvar-tjanstekonto -w "$NYCKELRING" | tr -d '\n' | wc -c

# Varje start:
DJPIGGVAR_TJANSTEKONTO_TOKEN="$(security find-generic-password -a "$USER" -s dj-piggvar-tjanstekonto -w "$NYCKELRING")" \
  ~/.local/share/dj-piggvar-agent/regler/agent/start.sh --tjanstekonto-ur-miljon <worktree> -p "<uppgiften>"
```

Nyckelringen låser sig efter 10 timmar och när datorn vilar. Lösenordet ligger i 1Password, i
objektet `dj-piggvar-agent.keychain-db` i valvet *1password service accounts*.
Före 2026-12-15 låg en kapad kopia i inloggningsnyckelringen. Den token är återkallad, så
kopian är ofarlig, men ta bort den om den finns, så att den inte förväxlas:
`security delete-generic-password -a "$USER" -s dj-piggvar-tjanstekonto ~/Library/Keychains/login.keychain-db`.

Token ska komma från något som inte frågar efter Touch ID, till exempel nyckelringen som
här. Läser du den med `op read` genom 1Password-appen får du frågan ändå, och appens
inloggning, som når hela ditt 1Password, är då öppen tills starten har avslutat den.

Variabeln sätts bara för det kommandot. Exportera den aldrig i skalprofilen: då ärvs den av
allt du startar i terminalen, också vanliga Claude Code-sessioner utanför sandlådan, och
token gäller tills den roteras. Utan flaggan används variabeln inte. Med flaggan går en
session att starta obevakat, och starten syns inte i 1Password som ditt godkännande.

Starten gör det här, i ordning:

1. Hämtar `main` från GitHub till klonen och startar om sig själv därifrån. Går hämtningen
   inte, startas ingen session.
2. Kör `scripts/agentstart.py` med datorns `python3` (T210). Fallerar skriptet startas ingen
   session. Skriptet kontrollerar versionen av nono (research R44 punkt 3, se nedan), läser
   inställningarna och kontrollerar worktreen: den är en egen worktree och inte
   huvudutcheckningen, gits data ligger inte i agentens katalog, git har
   `safe.bareRepository` satt till `explicit`, och worktreen har inget eget repo eller någon
   undermodul. Agentens katalog får inte vara en länk, och den löses upp som de andra
   sökvägarna innan de jämförs.
3. Skriptet skapar en ny katalog för sessionen i `~/.local/share/dj-piggvar-agent/hem/`,
   skriver sessionens git-konfiguration bredvid loggen och skapar sessionens nono-profil med
   `scripts/agentprofil.py`. Starten skriver aldrig där en session kan skriva, och bara nya
   filer: finns något redan på platsen, också en länk, stannar starten utan att skriva genom
   den.
4. Läser tjänstekontots token genom 1Password-appen (Touch ID) och avslutar appens
   inloggning med `op signout --all`, så att inget konto är inloggat när flera är det (T296). Token ges bara till nono och proxyn, aldrig till sandlådan.
   Inloggningar till 1Password i din miljö (`OP_SERVICE_ACCOUNT_TOKEN`, `OP_CONNECT_*`,
   `OP_SESSION_*`) tas bort redan innan sessionens katalog skapas, före första läsningen.
5. Startar en vakt som stoppar sessionen efter 35 minuter.
6. Kör `agent/i_sandladan.sh` i sandlådan. Det svarar i förväg på Claude Codes
   välkomstdialog och på frågan om mappen är betrodd, för både worktreen och huvudklonen
   (`scripts/agentskydd.py betrodda`), och startar Claude Code i auto-läget
   utan MCP-servrar. Det kopplar också in hookarna från klonen med `--settings`:
   `scripts/agentskydd.py` prövar varje verktygsanrop, och `scripts/agentstopp.py` körs när
   sessionen vill sluta. Sessionens egna användarinställningar läses inte
   (`--setting-sources project`), så en session kan inte stänga av hooken genom att skriva
   en `settings.json`. Går inställningarna inte att skapa, startar ingen session. Konfigurationen och cacharna ligger i sessionens egen katalog, så
   inställningar, hooks, minne och paket följer inte med från en annan session. Med
   tjänstekontot läser nono och proxyn inloggningarna till Anthropic och GitHub utan fler
   frågor. Utan det frågar 1Password efter godkännande första gången sessionen når
   Anthropic och första gången den når GitHub.

**Versionen av nono** (research R44 punkt 2 och 3): den lägsta och den prövade versionen
står som konstanter i `scripts/agentstart.py`, i dag båda 0.84.0.

- **Äldre än den lägsta**: starten stannar med ett fel som namnger båda versionerna, innan
  något skapas. Uppgradera med `brew upgrade nono` och starta igen.
- **Nyare än den prövade**: starten skriver `start: varning: nono <version> är nyare än
  0.84.0 …` och startar sessionen. Skydden i sandlådan bygger på nonos regler, så pröva dem
  med den nya versionen innan sessionen får arbeta obevakat (research R44 punkt 3): låt den
  försöka skriva en skyddad fil, till exempel `config/prisregler.toml`, och nå en värd
  utanför listan, och läs `nono.log` och revisionsspåret. Håller skydden, höj
  `PROVADE_NONO` i `scripts/agentstart.py` i en vanlig PR, och versionen i planen och R34. Håller de
  inte, stoppa sessionen med `nono stop <namn>` och gå tillbaka till den prövade versionen.

## Det hooken nekar

`scripts/agentskydd.py` körs före varje verktygsanrop och svarar med ett skäl när det nekar.
Hooken är ett skyddsräcke som ger ett tydligt besked. Gränserna är sandlådan och GitHub.

| Regel | Nekas | Gör i stället |
|---|---|---|
| Förstörande git | `git reset --hard`, `git clean`, `git push --force` (också `-f`, `--force-with-lease` och `+gren`), `git push --delete` och `:gren`, `git branch -D`, `git stash` utom `list` och `show` | en ny commit, `git revert`, `git branch -d` |
| Radering | `rm -r` med ett mål utanför worktreen, worktreen själv eller en variabel i sökvägen. `find` med `-delete` eller `-exec` som börjar i worktreens rot, utanför worktreen eller i en katalog med skyddade filer (`.codescene`, `.specify`, `config`, `docs`, `frontend`, `scripts`, `specs`), `find -execdir` med till exempel `rm`, och `find` med mer än ett `-exec` | sökvägar inne i worktreen, och `find src …` eller `find tests …` |
| GitHub | `gh pr merge`, alla färdiga `gh`-kommandon, `gh api` mot rulesets, hemligheter, merge och GraphQL | recepten med `gh api` nedan |
| Utanför sessionen | `orca`, `op`, `aws`, `claude`, `nono`, `cdk` utom `synth`, `ls` och `doctor` | stanna och fråga ägaren |
| Beroenden | `uv add`, `uv remove`, `npm install <paket>`, `npm uninstall` och npm:s alias för dem | stanna och fråga ägaren |
| Skyddade filer | skrivning med filverktygen, `>`, `tee`, `sed -i`, `cp` och `ln` till filen, `mv`, `rm`, `git checkout` med flera till `specs/*/spec.md`, konstitutionen, `config/prisregler.toml`, `config/arkitektur-baslinje.json`, `config/tackning-baslinje.json`, `config/kravmatris-baslinje.json`, `docs/matt/historik.json`, `docs/doman/ordlista.md`, `infra/`, `.github/`, `.claude/`, `agent/`, skyddsskripten (`scripts/agent*.py` och `scripts/subagentskydd.py`), listan över betrodda avsändare (`config/betrodda.toml`) och skriptet som läser den (`scripts/betrodd_text.py`), `pyproject.toml`, `package.json`, `biome.json`, `frontend/tsconfig.json` och `Makefile` | stanna och fråga ägaren |
| Kataloger ovanför skyddade filer | `mv`, `rm`, `git mv` och `git rm` på till exempel `config/`, `docs/`, `scripts/` eller `specs/<spec>/`, och `mv`, `cp` och `ln` som lägger något med samma namn på dess plats. `git checkout`, `git restore` och `git reset` som hämtar katalogen från en annan version än `HEAD`, till exempel `git checkout main -- config` | flytta eller ta bort enskilda filer, eller stanna och fråga ägaren |
| MCP | alla MCP-verktyg utom CodeScenes fem granskningsverktyg | – |
| Efter 30 minuter | allt utom `git add`, `git commit`, `git push`, `git status`, `gh api` och kommandot `fraga` | lämna över: pusha och öppna ett utkast till PR som säger vad som återstår |

Hooken nekar också ett kommando som den inte kan tolka, till exempel med ett oavslutat
citattecken. Skriv då kommandot enklare. Ett ord från `find` (`-exec`, `-delete`, `-fprint`
med flera) i ett kommando som inte är `find` nekas också, till exempel
`grep -n -- -exec fil`: sök då med ett mönster som `[-]exec`. Den prövar varje del av ett sammansatt kommando,
också det som står i `bash -c "..."`, `$(...)` och efter `env`, `sudo` eller `xargs`. En
relativ sökväg prövas från anropets katalog och från varje katalog som ett `cd` tidigare i
samma kommando kan ha lett till, och efter `git -C`. Ett `cd` på översta nivån, utan parentes
och variabler framför, som följs av `&&` flyttar katalogen för resten av kedjan med `&&`,
eftersom resten bara körs när `cd` lyckades (T297). `cd src && echo x > pyproject.toml`
skriver alltså `src/pyproject.toml` och tillåts. Katalogen efter `cd` räknas både som bash
gör, där `l/..` tas bort som text, och genom länkarna, och sökvägen prövas från båda. Efter `;`, `||`, `|` eller en parentes kan
resten stå i katalogen före `cd`, och då prövas sökvägen därifrån också. `cd -`, `popd` och
`cd` till en variabel eller ett jokertecken nekas, eftersom hooken inte kan följa dem. `cp` och
`ln` nekas bara när målet är skyddat, eller när källans namn i en målkatalog är skyddat eller har något skyddat
under sig. För `mv` prövas också källan. En katalog ovanför det skyddade får vara målet, så
`mv src/a.py scripts/` går. En skyddad fil får vara källan för `cp` och `ln`. Med en flagga som
tar ett värde (`-t`, `-S`) prövas alla argument, och värdet i flaggan (`--target-directory=dist`).
Orden efter `< fil` hör till kommandot och prövas också.

En sökväg med jokertecken (`*`, `?`, `[…]`) eller klamrar (`{a,b}`) jämförs med det skyddade som
mönster, oavsett vad som finns på disken. `*` träffar också namn som börjar med punkt, och ett
intervall (`{a..z}`) räknas som `*`. `rm src/*.pyc` och `rm docs/*.tmp` går, men inte
`rm -r docs/*`. `cp -r src/. dist/` går, men inte till en katalog ovanför det skyddade. I git går
jokertecknen också över `/`, och ett argument som börjar med `:` eller innehåller bakstreck nekas.
Det som inte går att pröva nekas: `..` efter ett led med jokertecken, ett ord följt av en
parentes, fler än 64 alternativ i ett ord och ett kommando som tar mer än fem sekunder att pröva.
Skriv då filerna med namn.

Ändra reglerna i `scripts/agentskydd.py` med testerna i `tests/unit/test_agentskydd.py`, i en
vanlig PR. Listorna över det skyddade står i `scripts/agentskyddat.py`. Ändringarna gäller när
ägaren har mergat. Katalogerna ovanför det skyddade har sina tester i
`tests/unit/test_overkataloger.py` och, i en riktig sandlåda, i
`tests/unit/test_overkataloger_i_sandladan.py`. Kör den senare lokalt på en Mac med nono. Den
hoppas över i CI och i en autonom session, eftersom nono inte startar inne i nono.
Jokertecknen har sina i `tests/unit/test_jokertecken.py`, `tests/unit/test_skrivsatt_i_kommandon.py`
och `tests/unit/test_provningens_granser.py`. Stop-hooken har sina tester i
`tests/unit/test_agentstopp.py` och revisionsspåret i `tests/unit/test_agentsession.py`.

## Så slutar en session

När sessionen vill sluta kör Stop-hooken (`scripts/agentstopp.py`) `make check` i worktreen. Sessionen får sluta på ett
av tre sätt (research R34, *Så slutar en session*):

1. **Grön**: `make check` går igenom.
2. **Fråga till ägaren**: sessionen har kört kommandot nedan. Då körs inte `make check`.
3. **Tiden är slut**: 30 minuter har gått. En `make check` som pågår då avbryts.

Är `make check` röd får sessionen beskedet "Stoppat av agentskyddet: make check är röd" med
slutet av utskriften, och fortsätter.

**För agenten**: kör `uv sync` och `npm ci` innan du kör `make check` första gången. En ny
worktree har ingen `node_modules`, och då blir `make check` röd av en orsak som inte har med
din ändring att göra: målen `lint` och `typecheck` stannar med "node_modules saknas: kör npm
ci". `npx` körs med `--no-install` för biome och tsc, så npm hämtar inte dem från
registret (research R34, *Provkörningen*, fynd 1, T228). Kör inte `make install`: det
hämtar webbläsare, som sandlådan nekar.

**För agenten**: när du inte kommer vidare utan ägaren (en skyddad fil, en otydlig spec, ett
nytt beroende, något som kostar pengar eller rör AWS, eller ett acceptanstest som måste
ändras), ställ frågan så här:

```sh
python3 scripts/agentskydd.py fraga '<frågan>'
```

Skriv kommandot precis så, från worktreens rot: utan `uv run`, variabler eller flaggor till
`python3`, annars känner hooken inte igen det. Frågan står i enkla citattecken och utan
backtick, eftersom skalet annars kör det som står mellan dem. Pusha sedan det
som är gjort, öppna ett utkast till PR med frågan överst i beskrivningen och avsluta med frågan
som ditt sista svar. Kommandot fungerar också efter 30 minuter.

## Revisionsspåret

Hookarna skriver en rad JSON per beslut i
`~/.local/share/dj-piggvar-agent/hem/<session>/revisionsspar.jsonl`:

```json
{"tid": "2026-12-13T13:55:01+00:00", "session": "…", "verktyg": "Bash", "beslut": "nekat", "regel": "git clean tar bort filer som inte går att få tillbaka", "anrop": "git clean -n", "fraga": "", "subagent": "agent-7f3c", "subagenttyp": "implementerare"}
```

`regel` är skälet när anropet nekades. `anrop` är kommandot eller filen, högst 500 tecken.
`subagent` och `subagenttyp` är subagentens id och typ, när Claude Code skickar dem i
hookens indata (`agent_id` och `agent_type`, T298). En rad utan dem kommer från
huvudsessionen.
Stop-hookens rader har verktyget `Stop` och regeln `make check är grön`, `make check är röd`,
`fråga till ägaren` eller `tiden är slut`. Nekade anrop och frågor hittas så här:

```sh
grep -h '"nekat"' ~/.local/share/dj-piggvar-agent/hem/<session>/revisionsspar.jsonl
grep -h -v '"fraga": ""' ~/.local/share/dj-piggvar-agent/hem/<session>/revisionsspar.jsonl
```

Går en rad inte att skriva nekas anropet. Filen ligger i sessionens egen katalog, eftersom
hookarna körs i sandlådan, så en session kan själv skriva i den. Den är underlag för att
justera reglerna (T199), inte ett bevis. Nonos logg skrivs utanför sandlådan.

## Vem som svarar

Startas sessionen av en huvudagent svarar huvudagenten på frågorna, utom frågor om
säkerhet, krav, arbetssättet och avvikelser från konstitutionen, som går till ägaren
(research R34, *Huvudagenten som motpart*). Svaret kommer i en ny start på samma gren, med
frågan och svaret i uppgiften. Dialogen står i PR:ens avsnitt *Dialog med den autonoma
sessionen*.

**För agenten**: ställ frågan på samma sätt vem som än svarar. Öppna alltid PR:en som
utkast, också när `make check` är grön. Öppna den själv, också i en start vars enda uppdrag
är att öppna den: då står appen som författare, och ägaren kan godkänna PR:en (research R34,
*Ägaren som författare*). Förgranskningen görs efter att du har slutat, och
sedan markeras PR:en som klar utanför sandlådan.

## För agenten: GitHub i en autonom session

`gh pr create`, `gh pr view`, `gh pr checks` och de andra färdiga kommandona fungerar inte.
De använder GraphQL, som är stängt, eftersom en merge inte går att skilja från en läsning där.
Använd `gh api`:

```sh
R=repos/Zappiamo-AB/dj-piggvar
git push origin HEAD                                            # grenen (git push utan argument fungerar inte)
gh api -X POST $R/pulls -f title="…" -f head=<gren> -f base=main -F draft=true -f body="…" --jq .number   # öppna PR som utkast, ger numret
gh api -X PATCH $R/pulls/<nr> -f body="…" --silent              # ändra beskrivningen
gh api -X POST $R/issues/<nr>/comments -f body="…" --silent     # kommentera
gh api $R/commits/<sha>/check-runs --jq '.check_runs[] | "\(.name): \(.conclusion)"'   # CI
uv run python scripts/betrodd_text.py pr <nr>                  # läsa PR:en och granskningen
uv run python scripts/betrodd_text.py issue <nr>               # läsa en issue
```

Issues, PR-texter, kommentarer och granskningar läses bara med `scripts/betrodd_text.py`, som
utelämnar text från andra än ägaren och projektets botar (spec 002 US6, research R48). Hooken
nekar `gh api` mot ändpunkter för issues, PR:er, kommentarer, granskningar och sökning när
anropet läser. Att skriva med `-X POST`, `-X PATCH` eller `-X PUT`, eller med `-f`, `-F` eller
`--input` utan metod, tillåts bara med `--silent` eller `--jq`, som recepten ovan, så att
svaret med titel och text inte visas (T322, research R48 punkt 5). Hooken prövar inte vad
`--jq` väljer ut, så välj bara fält utan text, som `.number`.

Ett anrop som inte är tillåtet får svaret 401 *Bad credentials*. Det betyder att proxyn inte
lade på någon token, inte att inloggningen är trasig. Försök inte gå runt det.

Utgå från aktuell `main`. Om `.github/workflows/agentgranskning.yml` har ändrats på `main`
sedan grenen skapades måste grenen uppdateras, annars blir PR:en inte granskad
(`docs/drift.md` §3).

Ombasera inte själv (`git rebase`, `git merge origin/main`, `git pull`). Har `main` ändrat
en fil som är skrivskyddad i sandlådan stannar git halvvägs med `could not detach HEAD` och
lämnar worktreen med ändringar som inte är dina (research R34, *Provkörningen*, fynd 2).
Behöver grenen uppdateras: pusha det som är gjort och fråga. Huvudagenten eller ägaren
ombaserar utanför sandlådan.

## Felsökning

- **Loggen** för en session ligger i `~/.local/state/dj-piggvar-agent/sessioner/<session>/nono.log`,
  tillsammans med profilen som användes. Sessionens historik i Claude Code, dess cachar och
  revisionsspåret ligger i `~/.local/share/dj-piggvar-agent/hem/<session>/`. Katalogerna tas inte bort
  automatiskt och kan bli stora. Ta bort gamla för hand med `rm -rf <katalog>`, utan
  snedstreck sist, så att en länk inte följs.
- **"Not logged in · Please run /login"**: proxyn har ingen inloggning till Anthropic. Utan
  tjänstekonto: 1Password fick inget godkännande inom 30 sekunder. Med tjänstekonto: når
  det agentens valv, och är token roterad eller återkallad? Starta om och godkänn i
  1Password. `nono ps` visar körande sessioner och `nono stop <namn>` stoppar en.
- **"Kunde inte läsa tjänstekontots token"**: 1Password är låst, godkännandet uteblev eller
  platsen i `DJPIGGVAR_TJANSTEKONTO` är fel.
- **"Kunde inte hämta main"**: datorn når inte GitHub. Ingen session startas, med avsikt.
- **503 från GitHub eller Anthropic i sandlådan**: proxyn fick ingen token. Är 1Password
  upplåst, och stämmer platserna i inställningsfilen?
- **"Nekat av agentskyddet: …"**: hooken nekade anropet, och skälet står efter kolonet. Är
  regeln fel, ändra den i `scripts/agentskydd.py` i en vanlig PR.
- **Varje anrop nekas med "starttid går inte att läsa" eller "revisionsspåret går inte att
  skriva"**: hookkommandot är trasigt eller sessionens katalog saknas. Hooken nekar hellre än
  släpper igenom. Starta en ny session.
- **Sessionen slutar inte**: `make check` är röd och Stop-hooken låter den fortsätta tills
  tiden är slut. Revisionsspåret visar varje försök som en rad med verktyget `Stop`.
- **Ett verktyg behöver en värd eller en katalog som nekas**: lägg till den i
  `scripts/agentprofil.py` i en vanlig PR. Den gäller när ägaren har mergat.

## Kända begränsningar

- **WebKit går inte i sandlådan.** Chromium och Firefox gör det (T207, research R34,
  *End-to-end och CodeScene i sandlådan*): profilen öppnar porten i `DJPIGGVAR_E2E_PORT` för
  testservern, ger webbläsarna de Mach-tjänster de behöver och stänger av Firefox inre
  sandlåda. Den sätter också `E2E_URVAL="not webkit"`, så `make e2e` hoppar över WebKit i en
  session. WebKit skulle behöva skrivrätt i ägarens kataloger och systemtjänster, så en
  session läser det resultatet från CI. Porten är 8765 och gäller hela datorn: kör inget
  annat där medan en session pågår (research R34, *Vad reglerna öppnar mot ägarens egna
  processer*). Det gäller också en annan session: kör två sessioner `make e2e` samtidigt
  startar testservern i den andra inte (`Address already in use`), och alla dess
  end-to-end-tester fallerar av ett skäl som inte har med koden att göra. En session som ser
  felet ska fråga ägaren, inte rätta koden.
- **Inga MCP-servrar.** Sessionen startas utan projektets `.mcp.json`, eftersom den enda
  servern där är CodeScene.
- **CodeScene-MCP:n går inte i sandlådan.** Dess verktyg kontrollerar licensen utan att
  använda proxyn. En egen sandlåda för verktyget prövades och avböjdes (T208, research
  R34). En session kan inte köra `code_health_review` före commit och rättar kodhälsan
  efter kontrollen i CI.
- **Rollernas hooks kräver att huvudklonen är betrodd.** Claude Code räknar rollernas
  definitioner som komna från huvudklonen och hoppar över deras hooks, utan annat besked än
  i debugloggen, när den mappen inte är betrodd (T229, research R35, *Orsaken till att
  rollens hook inte körde*). Starten betror därför huvudklonen (T279). Provet 2026-12-19
  visade att `testskrivare` nekas att skriva i `src/` av sin egen hook. Ändras hur Claude
  Code avgör var en definition kommer ifrån, slutar hookarna tyst att gälla. Pröva med
  `--debug-file` och raden *Registered … frontmatter hook(s)* efter en uppgradering.
- **Auto-lägets nekningar syns inte i revisionsspåret.** Klassificeraren i Claude Code
  bedömer anropet efter hooken. Det den nekar står bara i sessionens transkript, under
  `claude/projects/` i sessionens katalog.
- **Hooken ser bara anropet.** Ett skript som sessionen skriver och kör prövas inte, och
  inte heller en patch till `git apply`. Specen, prisreglerna, ordlistan, `infra/` och
  verktygens konfiguration är inte skrivskyddade i sandlådan, så en ändring den vägen
  stoppas först när ägaren läser PR:ens diff.
- **Stop-hooken kör worktreens `Makefile`.** En session som har ändrat `Makefile` eller
  testerna kan få `make check` grön ändå. Kontrollerna i CI och ägarens läsning av diffen är
  grinden.
- **Revisionsspåret är skrivbart för sessionen**, se *Revisionsspåret*.
- **En länk till en skyddad fil går att skriva genom.** Hooken tillåter `ln` med en skyddad
  fil som källa (T297, ägarens beslut 2026-12-20), så `ln config/prisregler.toml x` följt av
  `echo y > x` ändrar prisreglerna. Det stoppas först när ägaren läser PR:ens diff (research
  R34, *Genomgången av issue #85*).
- **Worktreen är inte en gräns mot ägaren.** Allt i den kan en session ha skrivit, också
  `Makefile`, tester och `.venv`. Kör inte kod från en autonom sessions worktree utanför
  sandlådan förrän PR:en är granskad.
- **Appen kan merga en PR vars kontroller är gröna** om den kommer förbi sandlådan (research
  R34, *Känd rest*). Proxyn stoppar det, GitHub gör det inte.
- **Cacharna börjar tomma i varje session.** Första `uv run` och CDK-testerna tar därför
  längre tid än i en vanlig session.
- **Bara i en egen worktree.** Starten vägrar i huvudutcheckningen, och om worktreen har ett
  eget repo eller en undermodul.
- **Git kan inte ändra repots inställningar.** `git config` utan `--global`, `git remote add`
  och `git branch --set-upstream-to` nekas. Sessionens egna inställningar ligger i agentens
  katalog.
- **Bara macOS.** Skrivskydden bygger på Seatbelt-regler som nono inte kan uttrycka på Linux.
