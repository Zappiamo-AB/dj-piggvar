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
5. **Boarden får kort för spec 002**, ett per fas med titeln `[002] Fas n: …` och en länk till
   avsnittet i `tasks.md`, så att *Bocka av* skriver framdriften (T239). Fas 1 är klar och
   stängs direkt. Fas 8 i spec 001 får färre uppgifter i sin framdrift.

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
