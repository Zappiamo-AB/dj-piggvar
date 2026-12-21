# R32. Agentgranskning med frisk kontext (beslut 2026-12-12)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Koden skrivs av en agent och granskas av ägaren, som inte är Python-expert
(constitution II och III). Agenten som skrev ändringen bär med sig sina egna antaganden och är
därför en svag granskare av sitt eget arbete. CI kontrollerar det som går att mäta (lint, typer,
arkitektur, tester), men inte om koden gör det specen säger, om en regel i konstitutionen bryts
på ett sätt som verktygen inte ser, eller om ett kantfall saknas.

**Beslut**: Varje PR granskas av en Claude Code-agent som startar utan historik.

1. **Instruktionen** finns i `.claude/skills/granska-pr/SKILL.md`. Den säger vad granskaren
   läser (diffen, specen, `tasks.md`, konstitutionen, `CLAUDE.md`, ordlistan), vad den
   kontrollerar och hur fynden rapporteras. Samma instruktion används i CI och lokalt.
2. **Automatiskt i CI**: `.github/workflows/agentgranskning.yml` kör `anthropics/claude-code-action@v1`
   på `pull_request` (opened, ready_for_review, reopened och etiketten `granska-igen`). Inte vid
   varje push: en rättelse gav annars en ny granskning med nya småförslag, och varje granskning
   tar abonnemangstid (T176, ändrat 2026-12-12). Inloggningen är ägarens
   Claude-abonnemang via hemligheten `CLAUDE_CODE_OAUTH_TOKEN` (`claude setup-token`). Action:en
   kräver Claude GitHub App på repot. *(Rättat 2026-12-21, research R46 punkt 1: sedan T312
   arbetar granskaren med jobbets token, och arbetsflödet behöver inte appen.)*
3. **Bara läsning och kommentarer**: verktygen begränsas med `--allowedTools` och
   `--permission-mode default` till att läsa filer, läsa PR:en och CI-status med `gh` och skriva
   kommentarer. Granskaren kan inte ändra filer, pusha, godkänna eller merga.
4. **Granskaren kan inte ändra sina egna regler**: vid PR:er läser action:en `.claude/`,
   `CLAUDE.md` och `.mcp.json` från basgrenen (`main`). En PR som ändrar instruktionen granskas
   alltså med den gamla, och den nya gäller från nästa PR.
5. **Rådgivande**: granskningen är inget krav i grenskyddet, eftersom abonnemangets gränser kan
   göra att den uteblir. Ägaren fattar beslutet. Fynden markeras med allvarsgrad: *Blockerande*
   (fel beteende, säkerhet, bruten regel i konstitutionen), *Bör åtgärdas* och *Förslag*.
6. **Parallellt med CI** *(ändrat 2026-12-13, T209)*: granskningen startar direkt när PR:en
   öppnas och körs samtidigt som CI. Granskaren behöver bara diffen. Den läser `gh pr checks`
   sist, precis innan den rapporterar, och skriver läget i kommentaren. Är en kontroll röd säger
   den vilken och om felet hänger ihop med ett fynd. En PR med röd CI granskas alltså också,
   vilket kostar mer av abonnemangets gränser. Grenskyddet stoppar ändå mergen tills CI är grön.
   *Historik:* T168 (2026-12-12) lät granskningen vänta tills de obligatoriska kontrollerna var
   gröna och hoppa över en PR med röd CI. T190 (2026-12-13) ersatte en fast paus på 30 s med
   väntan på att kontrollerna registrerats. Väntan var ändå hälften av tiden (median 45 s av
   108 s, för PR:er med kod omkring 90 s), och därför togs den bort i T209.
7. **Manuellt**: i en ny lokal session körs `/granska-pr <nummer>` med samma instruktion, till
   exempel för att ställa följdfrågor eller när CI-granskningen inte kördes.
8. **Rättelserna syns på PR:en** *(tillagt 2026-12-16, ägarens beslut, #115)*: sessionen som
   skrev PR:en väntar själv på granskningen när PR:en är markerad som klar, rättar fynden,
   pushar och postar kommentaren *Rättelser efter agentgranskningen av <sha>* med en rad per
   fynd: commiten som rättade det, eller skälet att det avböjdes eller blev en uppgift.
   Kommentaren postas också när inget behövde rättas, och först därefter får ägaren beskedet
   att PR:en kan mergas. Skälet: i #110, #112 och #113 fick ägaren själv fråga om fynden, och
   i #113 var förslagen rättade utan att det syntes på PR:en. Hoppas jobbet `granska` över
   eller misslyckas, till exempel för att abonnemangets gränser är nådda (punkt 5), säger
   sessionen det till ägaren i stället för att vänta, och föreslår `/granska-pr <nummer>` i
   en ny session (punkt 7).
   *(Tillagt 2026-12-18, ägarens beslut, #132.)* PR-beskrivningen får också avsnittet
   *Agentgranskningen*, efter *Förgranskning*, med bedömningen, fynden och vad som rättades
   eller avböjdes, och en hänvisning till kommentaren. Ägaren ser då hela granskningen i
   beskrivningen, som för förgranskningen. Avsnittet finns bara när en agentgranskning är gjord.

Granskningen motsvarar steget Review på projektboarden.

**Motivering**: En granskare utan arbetets historik läser koden som den är, inte som den var
tänkt. Den kontrollerar mot specen och konstitutionen, som är skrivna för just det, och
kompletterar CI med bedömningar som verktyg inte kan göra. `/speckit-analyze` granskar
dokumenten före koden och `/speckit-converge` hela funktionen, men ingen av dem granskar en
enskild PR.

**Alternativ som övervägdes**: API-nyckel i Anthropic Console (betalas per granskning och är
oberoende av ägarens konto, men ägaren valde abonnemanget), Workload Identity Federation (ingen
lagrad hemlighet, men kräver en API-organisation), Claude via Amazon Bedrock (osäkert på
gratisplanen i eu-north-1), bara manuell granskning (glöms bort och ger ingen spårbarhet på PR:en)
och granskning som krav i grenskyddet (blockerar merge när abonnemangets gränser är nådda).

**Källa**: [claude-code-action](https://github.com/anthropics/claude-code-action), dokumenten
`usage.md`, `solutions.md`, `setup.md` och `security.md`, lästa 2026-12-12.
