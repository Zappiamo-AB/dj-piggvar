# Autonoma agentsessioner

En autonom session arbetar från uppgift till öppen PR utan att ägaren godkänner varje steg.
Den körs i en sandlåda och arbetar som GitHub-appen `dj-piggvar-agent`. Beslutet och skälen
står i research R34, reglerna i konstitutionen (Arbetsflöde och kvalitetsgrindar).

**Läget 2026-12-13**: sandlådan och starten finns (T196). Hooks, Stop-hook och revisionsspår
(T197, T198) och härdningen av agentgranskningen (T205) återstår. Autonoma sessioner får inte
användas för riktigt arbete förrän de är klara.

## Vad en session kan och inte kan

| | |
|---|---|
| Skriva | sin worktree, sessionens egen katalog (ny för varje session) och gits data: `objects/`, `refs/`, `logs/` och den egna worktreens gitdata (inte andra worktrees) |
| Läsa men inte skriva | `.claude/`, `.github/`, `agent/`, `.mcp.json`, `scripts/agenttoken.py`, `scripts/agentprofil.py`, `scripts/agentskydd.py` och allt annat i huvudrepots `.git`: `config`, `hooks`, `commondir`, worktreens `.git` och pekarfilerna för alla worktrees |
| Inte skapa | ett eget repo (`.git`) någonstans under worktreen |
| Inte nå | `~/.aws`, `~/.ssh`, ägarens `~/.claude`, nyckelringen, 1Password, Orca, inställningsfilen och sessionens profil |
| Nätverk | Anthropic, GitHub, PyPI och npm. Allt annat nekas |
| GitHub | läsa allt publikt, pusha grenar, skapa och ändra PR:er och issues i det här repot, kommentera och sätta etiketter. Inte merga, inte ändra arbetsflöden eller rulesets |
| Tid | högst 35 minuter, sedan stoppas sessionen |

Sessionen ser aldrig appens nyckel, appens token eller Claude-inloggningen. Nonos proxy
lägger på dem utanför sandlådan.

## Installera (en gång)

1. Verktyg: `brew install nono 1password-cli`. I 1Password-appen: Inställningar → Utvecklare →
   *Integrera med 1Password CLI*.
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
   ```

   - `DJPIGGVAR_AGENT_NYCKEL`: GitHub-appens privata nyckel (`docs/drift.md` §3).
   - `DJPIGGVAR_CLAUDE_TOKEN`: en token från `claude setup-token`.
   - `DJPIGGVAR_CODESCENE_TOKEN`: lämnas tom tills vidare. CodeScene-MCP:n fungerar inte i
     sandlådan ännu (T208), och en token här syns i sandlådans miljö utan att göra nytta.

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

Starten gör det här, i ordning:

1. Hämtar `main` från GitHub till klonen och startar om sig själv därifrån. Går hämtningen
   inte, startas ingen session.
2. Skapar en ny katalog för sessionen i `~/.local/share/dj-piggvar-agent/hem/` och skriver
   sessionens git-konfiguration bredvid loggen. Starten skriver aldrig där en session kan
   skriva.
3. Skapar sessionens nono-profil med `scripts/agentprofil.py`.
4. Startar en vakt som stoppar sessionen efter 35 minuter.
5. Kör `agent/i_sandladan.sh` i sandlådan. Det svarar i förväg på Claude Codes
   välkomstdialog och på frågan om mappen är betrodd, och startar Claude Code i auto-läget
   utan MCP-servrar. Konfigurationen och cacharna ligger i sessionens egen katalog, så
   inställningar, hooks, minne och paket följer inte med från en annan session. 1Password frågar efter godkännande första gången sessionen
   når Anthropic och första gången den når GitHub.

## För agenten: GitHub i en autonom session

`gh pr create`, `gh pr view`, `gh pr checks` och de andra färdiga kommandona fungerar inte.
De använder GraphQL, som är stängt, eftersom en merge inte går att skilja från en läsning där.
Använd `gh api`:

```sh
R=repos/Zappiamo-AB/dj-piggvar
git push origin HEAD                                            # grenen (git push utan argument fungerar inte)
gh api -X POST $R/pulls -f title="…" -f head=<gren> -f base=main -f body="…"   # öppna PR
gh api -X POST $R/pulls -f title="…" -f head=<gren> -f base=main -F draft=true -f body="…"   # utkast
gh api -X PATCH $R/pulls/<nr> -f body="…"                       # ändra beskrivningen
gh api -X POST $R/issues/<nr>/comments -f body="…"              # kommentera
gh api $R/commits/<sha>/check-runs --jq '.check_runs[] | "\(.name): \(.conclusion)"'   # CI
gh api $R/issues/<nr>/comments --jq '.[].body'                  # läsa granskningen
```

Ett anrop som inte är tillåtet får svaret 401 *Bad credentials*. Det betyder att proxyn inte
lade på någon token, inte att inloggningen är trasig. Försök inte gå runt det.

Utgå från aktuell `main`. Om `.github/workflows/agentgranskning.yml` har ändrats på `main`
sedan grenen skapades måste grenen uppdateras, annars blir PR:en inte granskad
(`docs/drift.md` §3).

## Felsökning

- **Loggen** för en session ligger i `~/.local/state/dj-piggvar-agent/sessioner/<session>/nono.log`,
  tillsammans med profilen som användes. Sessionens historik i Claude Code och dess cachar
  ligger i `~/.local/share/dj-piggvar-agent/hem/<session>/`. Katalogerna tas inte bort
  automatiskt och kan bli stora. Ta bort gamla för hand med `rm -rf <katalog>`, utan
  snedstreck sist, så att en länk inte följs.
- **"Not logged in · Please run /login"**: 1Password fick inget godkännande inom 30 sekunder,
  så proxyn har ingen inloggning till Anthropic. Starta om och godkänn i 1Password. `nono ps` visar körande sessioner och
  `nono stop <namn>` stoppar en.
- **"Kunde inte hämta main"**: datorn når inte GitHub. Ingen session startas, med avsikt.
- **503 från GitHub eller Anthropic i sandlådan**: proxyn fick ingen token. Är 1Password
  upplåst, och stämmer platserna i inställningsfilen?
- **Ett verktyg behöver en värd eller en katalog som nekas**: lägg till den i
  `scripts/agentprofil.py` i en vanlig PR. Den gäller när ägaren har mergat.

## Kända begränsningar

- **End-to-end-testerna går inte i sandlådan.** Chromium och den lokala testservern nekas.
  En session kör `make check` och läser resultatet av end-to-end från CI.
- **Inga MCP-servrar.** Sessionen startas utan projektets `.mcp.json`, eftersom den enda
  servern där är CodeScene.
- **CodeScene-MCP:n går inte i sandlådan.** Dess verktyg kontrollerar licensen utan att
  använda proxyn (T208). En session kan inte köra `code_health_review` före commit och
  rättar kodhälsan efter kontrollen i CI.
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
