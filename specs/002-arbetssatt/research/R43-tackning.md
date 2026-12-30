# R43. Testtäckning på fler nivåer och täckning per krav (beslut 2026-12-20)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Issue #144, T288 och T289. `make test` mäter bara Python i `src/djpiggvar/` som
körs i testprocessen (91 % totalt den 2026-12-20), med 100 % som gräns bara för prislogiken
(T165). `make sajttest` och e2e-testerna körs utan täckning, så `webbplats/tillampning/bygg.py`,
`bilder.py` och `ingangar/bygg.py` står på 0 %, fast `tests/sajt` och `tests/e2e` kör bygget.
Utvecklingsservern under `tests/e2e`, skripten i `scripts/` och TypeScript i `frontend/src/`
mäts inte alls. Ingenting visar heller
om varje acceptansscenario har ett test, fast regel 2 i `CLAUDE.md` och konstitutionen II
kräver det. Testnamnen räcker inte för att avgöra det: spec 001 och spec 002 har båda
user story 1–4, och testerna för spec 002 US4 heter `test_us4_s1_…` utan specens nummer.

Agenterna skriver testerna (R36). Ägaren behöver därför fakta om vad testerna täcker, på
samma sätt som arkitekturgrinden (R42) ger fakta om strukturen.

**Beslut** (ägarens svar 2026-12-20):

1. **Python på alla nivåer och i underprocesserna.** `tests/sajt` och `tests/e2e` kör
   bygget med `kor_bygget` i testprocessen, och e2e-servern går i en tråd
   (`dev_server.starta_i_bakgrunden`), så de mäts med `--cov` som `make test`. coverage.py
   mäter trådar utan extra inställning. coverage.py:s stöd för underprocesser används för
   skripten i `scripts/`, som ett 15-tal testfiler i `tests/unit/` kör med `subprocess.run`.
   Data från varje nivå, process och CI-jobb slås ihop med `coverage combine`. Inget nytt
   beroende i Python. *(Ändrad 2026-12-20, ägarens beslut: först stod att bygget och
   utvecklingsservern körs i egna processer, men utforskaren visade att de körs i
   testprocessen. Byggsteget i CI, före `tests/sajt`, läses inte av något test och mäts
   inte.)*
2. **`scripts/` som egen källa.** Rapporten visar `src/djpiggvar/` och `scripts/` var för
   sig. Skript som testerna kör med datorns `/usr/bin/python3 -E -s` (R34) mäts inte, och
   rapporten räknar dem inte som täckta.
3. **TypeScript under e2e i Chromium.** V8:s täckning hämtas med
   `context.new_cdp_session(page)` och `Profiler.startPreciseCoverage`, eftersom Playwrights
   `page.coverage` bara finns i Node och testerna är skrivna i Python. Täckningen räknas om
   till `frontend/src/*.ts` med source maps från `tsc` och `v8-to-istanbul`, som blir ett
   utvecklingsberoende från npm (motiveringen står i planen). Firefox och WebKit mäts inte,
   eftersom V8 bara finns i Chromium. Mätningen är testinfrastruktur och ligger under
   `tests/e2e/`, som `bevis()`, så den räknas inte som källkod i täckningen. `tsc` skriver
   source maps bara när bygget körs för testerna. Den driftsatta `dist/` får inga `.map`-filer
   (ägarens beslut 2026-12-20). Omräkningen med `v8-to-istanbul` är ett Node-skript,
   `scripts/v8_till_istanbul.mjs`, som inte räknas i Python-täckningen.
4. **En rapport per testnivå och en total, och en spärrhake på totalen.** Nivåerna är
   mapparna under `tests/`: `unit`, `integration`, `arkitektur`, `infra`, `innehall`, `sajt`
   och `e2e`. `make tackning` skriver rapporten. Grinden jämför den totala täckningen för
   `make test` och `make sajttest` tillsammans, med källorna `src/djpiggvar/` och `scripts/`,
   med baslinjen i `config/tackning-baslinje.json`, med en decimal. `make tackningsgrind`
   fallerar när totalen är lägre och skriver båda värdena. Blir den högre skriver grinden det
   och lämnar baslinjen orörd, som arkitekturgrinden (R42 punkt 2). Baslinjen ändras bara med
   `make tackningsbaslinje` och motivering i PR:en, och den läggs till bland de skyddade
   filerna i `scripts/agentprofil.py`, `scripts/agentskydd.py` och `docs/autonomt.md` (R42
   punkt 3). Gränsen 100 % för prislogiken (T165) gäller som förut. Täckningen från e2e, i
   Python och TypeScript, står i rapporten men fäller inte grinden förrän siffran har visat
   sig stabil.
5. **Märkningen styr, namnet behåller id:t.** Varje test av ett acceptansscenario märks med
   `@pytest.mark.scenario("<spec>", "<id>")`, till exempel
   `@pytest.mark.scenario("002", "us4_s1")`. Spec är specens nummer med tre siffror och id:t
   har formen `usN_sM`. Ett test som gäller flera scenarier får en märkning per scenario.
   Namnet behåller scenariots id, så att det syns i pytests utskrift (`test_us1_s3_…` i spec
   001, `test_002_us3_s1_…` i spec 002). Markören registreras i `pyproject.toml`. Alla
   befintliga scenariotester märks i samma PR.
6. **Matrisen.** `make kravmatris` läser acceptansscenarierna (de numrerade punkterna under
   *Acceptance Scenarios* i varje user story) och FR-kraven i varje `specs/*/spec.md`, och
   testerna med märkningar från `pytest --collect-only`, också `tests/e2e`. Den skriver per
   scenario antalet tester per nivå och om något av testerna anropar `bevis(page, …)` med ett
   id som börjar med scenariots id (R30). En testfunktion räknas som ett test, också när den
   är parametriserad eller körs i flera webbläsare. Ett bevis-id börjar med scenariots id när
   det är id:t eller id:t följt av `_`, så `us1_s10` är inget bevis för `us1_s1`. Ett anrop
   där id:t inte är en sträng i koden, till exempel `BEVIS_PER_TEMA[tema]`, räknas som ett
   bevis för testets märkta scenarier. Finns inga täckningsdata lyckas matrisen ändå och
   säger att täckningen per scenario saknas. Går en testfil inte att samla in skriver matrisen ändå
   rapporten, namnger filen och avslutar med 1, eftersom testerna i filen annars skulle se
   ut som luckor. Ett scenario som kontrolleras för hand står som
   manuellt. Avvikelserna listas för sig: en märkning med ett scenario som inte finns, ett id
   i namnet som inte stämmer med märkningen och ett id i namnet utan märkning. Varje FR-krav
   står med de scenarier som nämner det, och ett FR-krav som inget scenario nämner står som en
   lucka. Rapporten är text, sorterad, och samma commit och samma data ger samma rapport.
7. **Matrisen är en rapport i första PR:en.** Ägarens ord: "Ambitionen är baslinje som
   krymper, men under den här PR:en vill jag börja med en rapport och fatta beslut baserat
   på nuläget." `make kravmatris` lyckas alltså också när den visar luckor. Beslutet om en
   grind med en baslinje för luckorna, som bara får krympa, tas när matrisen har körts på
   `main` (T290).
8. **Täckning per scenario.** `make test` sparar vilket test som körde varje rad (coverage.py:s
   dynamiska kontexter, `--cov-context=test`). `make kravmatris` grupperar dem efter
   märkningarna: vilka filer i `src/djpiggvar/` varje scenarios tester kör, och vilka rader
   inget scenariotest kör. Underprocesserna har ingen testkontext, så den här delen bygger på
   testerna som körs i testprocessen. Den är en rapport och fäller inte grinden.
9. **FR-krav kopplas inte till tester nu.** Matrisen kopplar FR-krav till scenarier genom att
   scenariots text nämner kravets id. Märkning av tester med FR-id väntar tills luckornas
   storlek är känd.
10. **En PR.** T288 och T289 levereras i samma PR (ägarens beslut 2026-12-20).
11. **CI.** Jobbet `kvalitet` kör `make test` och jobbet `sajt` kör bygget, `tests/sajt` och
    `tests/e2e`, så totalen finns inte i ett enda jobb. Förslaget är att båda jobben sparar
    sina täckningsdata som artefakter och att ett nytt jobb, `tackning`, som väntar på båda,
    slår ihop dem, kör `make tackningsgrind` och skriver rapporten och matrisen i jobbets
    sammanfattning. Ändringen i `ci.yml` godkänns av ägaren innan den görs. Jobbet blir en
    obligatorisk kontroll i rulesetet `main`, annars hindrar en röd grind inte merge
    (förgranskningen av #146). Huvudagenten lägger till den med `gh api` efter merge, så att
    PR:er som öppnats före jobbet inte blockeras (ägarens beslut 2026-12-20).

**Måtten i varje PR** (ägarens beslut 2026-12-20, i samma PR som T288 och T289):

12. **En sammanfattad tabell och trendgrafer.** Måtten i kommentaren är:
    - total täckning i Python för `make test` och `make sajttest` (grindens tal, punkt 4),
    - täckningen av `frontend/src/*.ts` från e2e,
    - antalet scenarier med test, antalet luckor och antalet avvikelser i matrisen,
    - antalet cykler mellan kontexter, antalet beroenden mellan kontexter (kanter i
      importgrafen, R42 punkt 7), antalet par som ändras ihop och antalet dubblerade block.

    Tabellen har PR:ens värde, värdet från den senaste raden i historiken (`main`) och
    skillnaden. Trenden ritas med Mermaid (`xychart-beta`), som GitHub visar i kommentarer
    utan bilder eller andra värdar: en graf för täckningen i procent och en för
    arkitekturens antal, över de senaste 20 mergarna och PR:ens värde. Mermaid kan inte visa
    luckor i en linje, så en merge där ett mått saknas får i grafen det senaste kända värdet,
    och tabellen och historiken säger "saknas" (ägarens beslut 2026-12-20). Det senaste
    kända värdet söks i hela historiken, också före fönstret. Finns inget tidigare värde får
    de första punkterna det första kända värdet i fönstret. Kommentaren
    länkar till jobbets sammanfattning med de fullständiga rapporterna. Ett mått ensamt säger
    för lite och alla mått blir för mycket bredvid resten av PR:en.
13. **En kommentar från CI som uppdateras.** Jobbet `tackning` (punkt 11) skriver
    kommentaren och känner igen den på en dold markör, så att en ny push uppdaterar samma
    kommentar. Den skrivs också på PR:er från autonoma sessioner och rör inte beskrivningen,
    som huvudagenten skriver. Jobbet behöver rätten att skriva kommentarer på PR:en, och
    ändringen i `ci.yml` godkänns av ägaren.
14. **Historiken i en fil i repot.** *Bocka av* lägger efter varje merge till en rad i
    `docs/matt/historik.json` med merge-commiten, datumet, PR:ens nummer och måtten från
    jobbet `tackning` i PR:ens sista körning, i samma commit som avbockningen. Finns ingen
    uppgift att bocka av görs commiten ändå. Filen är skyddad för autonoma sessioner, som
    baslinjerna, så att en session inte kan skriva om trenden. Artefakter i CI försvinner
    efter 90 dagar, och att räkna om gamla commits tar för lång tid.

**Samma Python överallt** (ägarens beslut 2026-12-20, efter första körningen i CI av PR #146):

15. **Python 3.13 och mätmotorn ctrace.** CI körde testerna med Python 3.14, eftersom
    `requires-python = ">=3.13"` lät uv välja den senaste, medan datorn och Lambda
    (`Runtime.PYTHON_3_13`) kör 3.13. I 3.14 mäter coverage.py med `sys.monitoring`, som
    bara sparar den första kontexten per rad, och satser och grenar räknas annorlunda, så
    totalen blev 90,5 % i CI mot 90,8 % lokalt. `.python-version` låser versionen till 3.13
    för uv, lokalt och i CI, och `core = "ctrace"` under `[tool.coverage.run]` behåller
    kontexterna per test om versionen byts. Ägarens ord: "Ja, lås Python till 3.13 och
    använd ctrace". Det berör T286 och T287 om verktygens versioner.

**Motivering**: coverage.py har redan stöd för underprocesser och kontexter, så punkt 1, 2
och 8 kräver inget nytt beroende. En spärrhake på totalen hindrar att täckningen sjunker utan
att någon ser det, utan att kräva en siffra som testerna inte når i dag. Märkningen löser
krocken mellan specarnas id utan att döpa om testerna, och den gör att ett test kan höra till
flera scenarier. Att börja med en rapport ger ägaren nuläget innan en grind införs, så att
grinden inte fäller `main` första dagen.

**Alternativ som övervägdes**:

- *En gräns i procent för hela koden, som 100 % för prislogiken.* Avböjt: den skulle fälla
  `main` i dag eller sättas så lågt att den inte säger något. Spärrhaken följer nuläget.
- *Enhetstester för TypeScript med en testkörare i Node.* Avböjt nu: det ger ett nytt
  verktyg och nya tester, medan e2e redan kör skripten i en riktig webbläsare. Kan prövas om
  e2e-täckningen visar luckor som är svåra att nå där.
- *Playwrights `page.coverage`.* Finns bara i Playwright för Node.
- *Spec i testnamnet (`test_002_us4_s1_…`) för alla tester.* Avböjt: testerna byter namn och
  ett test kan inte höra till flera scenarier. Märkningen gör det explicit.
- *En markör per testfil med spec 001 som förval.* Avböjt: regeln blir asymmetrisk och en
  testfil kan blanda scenarier.
- *Testets mapp avgör specen.* Avböjt: regeln är implicit och bryts lätt.
- *En grind för luckorna i matrisen direkt.* Ägaren valde rapporten först (punkt 7).
- *Måtten i PR-beskrivningen eller bara i jobbets sammanfattning.* Avböjt: beskrivningen
  skrivs av huvudagenten och sammanfattningen kräver ett klick till Actions.
- *Trenden ur artefakter eller omräknad ur gitloggen.* Avböjt (punkt 14).

**Utanför den här PR:en**: `make spar <scenario>` (R42 punkt 14) väljer tester efter
namnet och kan därför välja tester från båda specarna när id:t finns i båda. Att låta
spårningen välja efter märkningen blir en egen uppgift (T291).

**Grinden för luckorna** (ägarens beslut 2026-12-20, T290, efter `make kravmatris` på `main`
efter merge av #146):

16. **Nuläget.** Matrisen på `main` (a4198b5) visade 0 avvikelser. Spec 001 hade 50
    scenarier, varav 31 med test och 19 luckor: alla 7 i US3 som saknar test, alla 8 i US4
    och alla 4 i US5, det vill säga user stories som inte är byggda. Spec 002 hade 30
    scenarier, 29 med test, 1 manuellt och 0 luckor. Av FR-kraven saknade 56 av 58 i spec
    001 och 18 av 18 i spec 002 ett scenario som nämner dem.
17. **Avvikelser fäller grinden direkt, luckorna mot en baslinje.** Ägarens val: "Avvikelser
    + baslinje för luckor". `make kravmatrisgrind` fallerar vid varje avvikelse (punkt 6) och
    vid varje scenario utan test som inte står bland luckorna i
    `config/kravmatris-baslinje.json`. Baslinjen är en sorterad lista med spec och id för de
    kända luckorna. När en lucka får ett test skriver grinden att luckan är stängd och lämnar
    baslinjen orörd, som arkitekturgrinden (R42 punkt 2) och täckningsgrinden (punkt 4).
    `make kravmatris` förblir en rapport som lyckas (FR-015).
18. **Baslinjen ändras bara med motivering.** `make kravmatrisbaslinje` skriver om den med
    dagens luckor. En PR som lägger till scenarier innan testerna finns, till exempel US3 i
    spec 001 enligt issue #147, uppdaterar baslinjen med motivering i PR:en. Filen läggs
    till bland de skyddade filerna i `scripts/agentprofil.py`, `scripts/agentskydd.py` och
    `docs/autonomt.md`, som de andra baslinjerna.
19. **FR-kraven förblir en rapport.** 74 av 76 FR-krav saknar ett scenario som nämner dem,
    eftersom scenarierna inte skrevs med FR-id. En grind skulle bara mäta hur texten är
    skriven. Märkning med FR-id väntar som förut (punkt 9). Grinden körs i `make check` och
    i CI-jobbet som kör matrisen, och ändringen i `ci.yml` ingår i ägarens beslut.

**Spårningen efter märkningen** (T291):

20. **`make spar [<spec>] <id>`.** Spårningen väljer testerna efter märkningen
    `@pytest.mark.scenario` i stället för namnet. Finns id:t i bara en spec, som `us2_s1`,
    räcker id:t, så att `make spar us2_s1` fungerar som förut. Finns det i flera specar,
    som `us4_s1`, fallerar kommandot och namnger specarna, och specen anges först:
    `make spar 002 us4_s1`. Anges en spec som inte har id:t, eller inte finns, fallerar
    kommandot och namnger specen och id:t, i stället för att svara "Inga anrop mellan
    kontexterna" (förgranskningen av #148). En förvald spec avböjdes av samma skäl som i punkt 5
    (*En markör per testfil med spec 001 som förval*).

**En lucka vars scenario har försvunnit** (T301, agentgranskningen av #148):

21. **Försvunnet scenario är inte en stängd lucka.** Grinden skrev "luckan är stängd" för
    varje lucka i baslinjen som inte längre är en lucka, också när scenariot inte längre
    finns i specen, till exempel efter en omnumrering. Det säger att ett test har tillkommit,
    vilket inte är sant. Ägarens beslut 2026-12-20: grinden skriver "luckan är stängd" bara
    när scenariot finns och har fått ett märkt test. En lucka vars scenario har försvunnit får
    en egen rad som säger det. Grinden lyckas ändå och ber om `make kravmatrisbaslinje`, som
    vid en stängd lucka, eftersom baslinjen bara blir mindre (spec 002 US5 scenario 19). En
    grind som fallerar avböjdes: en omnumrering är ingen försämring, och den syns ändå i
    PR:ens diff av specen och baslinjen.

**En lucka vars scenario nu kontrolleras för hand** (T306, förgranskningen av #151):

22. **Manuellt scenario är inte en stängd lucka.** `luckorna` räknar inte ett scenario som
    kontrolleras för hand som en lucka (punkt 5). Blir ett scenario i baslinjen manuellt,
    skrev grinden därför "luckan är stängd", fast inget märkt test har tillkommit. Ägarens
    beslut 2026-12-21: luckan får en egen rad som säger att scenariot nu kontrolleras för hand
    och att luckan därför inte finns längre. Grinden lyckas och ber om `make kravmatrisbaslinje`,
    som vid ett försvunnet scenario (punkt 21), eftersom baslinjen bara blir mindre och
    ändringen syns i PR:ens diff av specen (spec 002 US5 scenario 20).

**En förklaring i varje trendgraf** (T414, issue #181, ägarens beslut 2026-12-30):

23. **Linjerna har namn i grafen.** Med flera linjer i samma graf gick det inte att se vilken
    linje som är vilket mått utan att räkna sig fram i raden under grafen. Mermaid visar från
    v11.17.0 en förklaring för linjer med namn (`line "Cykler" [0, 0]`), och färgerna i den är
    linjernas egna. Varje mått i en graf får därför ett kort namn, eftersom tabellens namn är
    för långa för en förklaring:
    - `tackning`: `Python`
    - `tackning_typescript`: `TypeScript`
    - `cykler`: `Cykler`
    - `beroenden`: `Beroenden`
    - `par`: `Par som ändras ihop`
    - `dubbletter`: `Dubbletter`

    Raden *Linjerna i ordning* under grafen blir kvar med samma korta namn, för den som inte
    kan skilja färgerna åt eller läser kommentaren där Mermaid inte ritas. Värdena står också
    i tabellen. Vilken version av Mermaid GitHub kör är inte dokumenterat, så grafen prövas i
    beskrivningen av PR:en för T414: jobbet `matt_kommentar` kör skriptet från `main` och visar
    den nya grafen först efter merge. Reserven, om GitHub inte visade någon förklaring,
    var en graf per mått med måttets namn som titel.

    *Utfall 2026-12-30 (PR #239):* GitHub kör Mermaid v12.4.1 och visar förklaringen med alla
    fyra namnen (kontrollerat av ägaren i PR-beskrivningen). Reserven behövs inte.
