---
name: "autonom-session"
description: "Stegen för huvudagenten när den startar en autonom session och är dess motpart: start, bevakning, frågor och svar, dialogen i PR:en, förgranskning och gh pr ready (research R34, Huvudagenten som motpart). Läs den innan du kör agent/start.sh."
---

# Huvudagenten som motpart till en autonom session

Besluten står i research R34, *Huvudagenten som motpart*
(`specs/002-arbetssatt/research/R34-autonoma-sessioner.md`), och i `CLAUDE.md` under
*Autonoma sessioner*. Hur sessionen själv fungerar står i `docs/autonomt.md`. Den här
skillen säger i vilken ordning du gör saker. Den upprepar inte reglerna.

## 1. Före starten

- Kontrollera att uppgiften får göras autonomt (stoppreglerna i `CLAUDE.md`). Alla roller
  får startas i sessionen sedan T279.
- Skapa worktreen själv, eller ta över en som ingen annan session använder. En staplad gren
  skapas med `git worktree add -b <ny> <worktree> origin/<bas>`, och sedan pekas
  uppströmsgrenen om till `origin/<ny>` (`git branch -u origin/<ny>` efter första pushen),
  annars pushar sessionen till basgrenen.
- Gör det sandlådan inte kan före starten: ombasering på `main`, konflikter och
  `npm ci` om sessionen ska köra `make check` (`docs/autonomt.md`, *Så slutar en session*).
- Skriv uppdraget med task-id och `fil:rad`, som för en subagent. Skriv inte av belopp,
  texter eller scenarier. Skriv in det sandlådan saknar: Chromium (T207), CodeScene (T208)
  och `gh pr checks`. Sessionen kör `make check` och läser inte CI själv.

## 2. Starten

- Kör skriptet i klonen, aldrig i en worktree:
  `~/.local/share/dj-piggvar-agent/regler/agent/start.sh <worktree> -p "<uppdraget>"`, i
  bakgrunden med utskriften till en fil i scratchpaden.
- Förvalet är Touch ID i 1Password. Säg till ägaren att frågan kommer. Start utan
  1Password (`--tjanstekonto-ur-miljon`, `docs/autonomt.md`, *Utan Touch ID*) bara när en
  människa uttryckligen har bett om det, och bara för den starten.
- Läs utskriften direkt efter starten. Frågan om Touch ID kan få timeout, och då startar
  ingen session. Står det ingen rad som börjar med `start: session` har starten misslyckats:
  säg det till ägaren i stället för att vänta. `agent/start.sh` kan skriva andra rader före
  den (research R34, *Huvudagenten som motpart*, prövat 2026-12-24).
- Starta aldrig två sessioner samtidigt. Starten tar ett lås i klonen.

## 3. Bevakningen

- Följ revisionsspåret i sessionens katalog,
  `~/.local/share/dj-piggvar-agent/hem/<session>/revisionsspar.jsonl`. Läs nekade anrop och
  frågor med `grep '"beslut": "nekat"'` och `grep '"fraga"'`, inte hela filen.
- Sessionen slutar på ett av tre sätt (`docs/autonomt.md`, *Så slutar en session*): grön,
  med en fråga eller när tiden är slut. Läs sista svaret i utskriften och PR:en
  (`uv run python scripts/betrodd_text.py pr <n>`, research R48) när bakgrundskommandot är
  klart.
- Kör det sessionen inte kan köra: `gh pr checks` och `code_health_review` på de ändrade
  filerna. Sessionen kör `make e2e` i Chromium och Firefox sedan T207, och WebKit läses från
  CI (research R34, *End-to-end och CodeScene i sandlådan*). Felen skickas ordagrant i nästa uppdrag.

## 4. Frågor

En fråga går till ägaren när den rör något av de fyra områdena: säkerhet, krav,
arbetssättet eller avvikelser från konstitutionen (R34 punkt 2). Stoppreglerna i `CLAUDE.md`
går alltid till ägaren: en skyddad fil, en otydlig spec, ett nytt beroende, något som kostar
pengar eller rör AWS och ett acceptanstest som måste ändras. Är du osäker går frågan till
ägaren.

Resten svarar du på själv: formalia, dokumentation, miljön och val inom uppgiften som
specen inte styr. Svaret ges i en ny start på samma gren, med frågan och svaret ordagrant i
uppdraget.

## 5. Dialogen i PR:en

PR-beskrivningen får avsnittet *Dialog med den autonoma sessionen*, med en punkt per fråga:
frågan ordagrant, vem som svarade (huvudagenten eller ägaren), svaret och skälet. Skriv det
efter varje svar, inte i efterhand.

## 6. PR:en, förgranskning och klar

- Sessionen öppnar själv utkastet till PR, med receptet i `docs/autonomt.md`. Öppna det inte
  åt sessionen: står ägaren som författare och appen har pushat kan ingen godkänna PR:en
  (research R34, *Ägaren som författare*). Har sessionen inte öppnat PR:en, ge en ny start på
  samma gren med uppdraget att öppna den.
- Står ägaren ändå som författare, till exempel när sessionen har tagit över din gren med en
  öppen PR, stäng PR:en och ge en ny start som öppnar en ny från samma gren.
- När sessionen har slutat grön och utkastets kontroller i CI är klara startar du
  `forgranskare` med bara PR-numret, utan att fråga ägaren först.
- Fynd i kod och tester rättas i en ny autonom session med fynden ordagrant i uppdraget.
  Styrande dokument och PR-beskrivningen rättar du själv.
- Skriv avsnittet *Förgranskning* och markera PR:en som klar med `gh pr ready`. Sedan gäller
  agentgranskningen i CI som för andra PR:er (`CLAUDE.md`, *Varje PR granskas*).

## 7. Efteråt

Skriv i R34 vad som fungerade och vad som inte gjorde det, om det är första gången skillen
används eller något nytt hände (T233).
