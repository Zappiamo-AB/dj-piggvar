# Feature Specification: Arbetssättet för specdriven agentisk utveckling

**Feature Branch**: `002-arbetssatt`
**Created**: 2026-12-14
**Status**: Godkänd (ägarens ja 2026-12-14, issue #103)
**Input**: Issue #103 "Förbättra arbetsflödet". Spec 002 samlar det som tidigare stod i spec 001
om hur repot byggs: granskning, parallella sessioner, autonoma sessioner, subagenter och
arbetsflödet kring en PR. Spec 001 beskriver webbplatsen och dess drift.

## Revisionshistorik

- **Revision 1** (2026-12-14, issue #103): specen skapas. Uppgifter och beslut om arbetssättet
  flyttas hit från spec 001 med sina id och nummer (research R37 punkt 3). User story 1 och 2
  beskriver i efterhand det som redan är byggt. User story 3 är ny.
- **Revision 2** (2026-12-19, issue #105): user story 4, arkitekturgrinden (research R42).
- **Revision 3** (2026-12-20, issue #144): user story 5, testtäckning på fler nivåer och
  täckning per krav (research R43, T288, T289).
- **Revision 4** (2026-12-20, issue #144): grinden för luckorna i matrisen (research R43
  punkt 16–19, T290) och spårningen efter märkningen (research R43 punkt 20, T291). User
  story 4 får scenario 9 och user story 5 scenario 15–18.
- **Revision 5** (2026-12-20, issue #144): user story 5 får scenario 19, en lucka i baslinjen
  vars scenario har försvunnit ur specen (research R43 punkt 21, T301).
- **Revision 6** (2026-12-21, issue #144): user story 5 får scenario 20, en lucka i baslinjen
  vars scenario nu kontrolleras för hand (research R43 punkt 22, T306).
- **Revision 7** (2026-12-21, issue #155): user story 6, text från betrodda avsändare och
  CI-jobb utan skrivrätter för PR:ens kod (research R48, T309, T316). User story 1 får
  scenario 1 och 2, skärmbilder bara när de skiljer sig från `main` (research R49, T319), och
  user story 5 får scenario 21, en snävare träff för kommentaren med måtten (T317).
- **Revision 8** (2026-12-21, issue #18): undantag i historikmåttet för ett kontextpar medan
  en user story utvecklas. User story 4 får scenario 10 och 11 och FR-025 (research R42
  punkt 16, T327).
- **Revision 9** (2026-12-23, issue #178): user story 1 får scenario 3, en liten ändring på
  en lång sida räknas som ändrad, och FR-024 säger när en sida skiljer sig från `main`
  (research R56, T349).
- **Revision 10** (2026-12-30, issue #181): user story 5 scenario 12 och FR-017 kräver att
  varje linje i trendgraferna har ett namn i grafens förklaring (research R43 punkt 23, T414).
- **Revision 11** (2027-01-02, issue #272): user story 1 får scenario 4–7 och FR-026 och FR-027,
  skärmbilder först när PR:en är klar för granskning och systempaket som inte stoppar CI
  (research R66, T463, T464).
- **Revision 12** (2027-01-02, issue #272): user story 1 får scenario 8–10 och FR-028,
  end-to-end-testerna körs en gång per commit (research R66 punkt 2, T465). User story 6
  scenario 8 namnger jobben som kör PR:ens kod efter den ändringen.
- **Revision 13** (2027-01-02, issue #272): user story 1 får scenario 11–14 och FR-029, en push
  med bara dokument kör bara kontrollerna för dokument (research R66 punkt 3, T466). Scenario 4,
  8, 9 och 10, FR-026 och FR-028 får undantaget för en sådan push.

## Gränsen mot spec 001

Spec 002 gäller hur arbetet görs: CI-arbetsflöden för granskning, avbockning och konflikter,
kvalitetsgrindarnas verktyg, Claude Code-agenter, hooks och skydd, autonoma sessioner,
projektboarden och publiceringen av designsystemet. Spec 001 gäller det som bygger, testar och
driftsätter webbplatsen: produktens steg i `ci.yml` och `deploy.yml`, Sanity-flödena, AWS och
CDK. Gränsfallen avgjordes av ägaren 2026-12-14 (research R37 punkt 3).

## User Scenarios & Testing *(mandatory)*

Användaren i den här specen är ägaren, som styr agenterna och mergar. Scenariernas id har
specens nummer först, så att de inte förväxlas med scenarierna i spec 001. Testnamnen följer
samma form: `test_002_us3_s1_...`. Från revision 3 märks varje scenariotest också med
`@pytest.mark.scenario("<spec>", "<id>")`, till exempel `@pytest.mark.scenario("002", "us3_s1")`.
Märkningen är det som räknas när ett test kopplas till ett scenario (research R43 punkt 5).

### User Story 1 - Granskning och parallella sessioner (Priority: P1)

Ägaren ser varje PR granskad av en agent med frisk kontext, med visuellt granskningsunderlag
och bevis per acceptansscenario, och flera sessioner kan arbeta parallellt utan att krocka i
`tasks.md`.

**Why this priority**: Utan granskning och samordning går det inte att låta agenter skriva
koden.

**Independent Test**: Uppgifterna i fas 1 i [tasks.md](./tasks.md) har egna tester i
`tests/unit/` och provades på riktiga PR:er (research R30, R32, R33).

Besluten och deras prov står i research R30, R32 och R33. Den här user storyn beskriver
redan byggt arbete. Från revision 7 har den scenarier för skärmbilderna i
granskningsunderlaget (research R49), och från revision 9 scenario 3 för små ändringar
(research R56). Scenario 4–7 från revision 11 säger när skärmbilderna tas och hur CI hanterar
en långsam paketserver, scenario 8–10 från revision 12 att end-to-end-testerna körs en gång och
scenario 11–14 från revision 13 vad som körs när bara dokument har ändrats (research R66).

**Acceptance Scenarios**:

1. **Given** att en PR ändrar en sida men inte de andra, **When** granskningsunderlaget
   publiceras, **Then** har grenen `granskning` och kommentaren skärmbilderna före och efter
   bara för sidan som skiljer sig från `main`, kommentaren listar de andra sidorna som
   oförändrade, och bevisen per scenario publiceras som förut (T319).
2. **Given** att ingen sida skiljer sig från `main`, **When** granskningsunderlaget
   publiceras, **Then** publiceras inga skärmbilder av sidorna, och kommentaren säger att
   inga sidor skiljer sig från `main` och listar de jämförda sidorna (T319).
3. **Given** att en PR bara ändrar en kort text i sidhuvudet på en lång sida i mobilens
   bredd, så att färre än 0,05 % av sidans pixlar ändras men fler än 50, **When**
   granskningsunderlaget publiceras, **Then** räknas sidan som ändrad, och kommentaren har
   skärmbilderna före och efter för den och säger hur många pixlar som har ändrats, i stället
   för andelen av sidan (T349, research R56).
4. **Given** att en PR är ett utkast utan etiketten `skärmbilder`, **When** en commit pushas,
   **Then** publiceras inga skärmbilder och inga tas av `main`, och när PR:en markeras som klar
   för granskning, och vid varje push därefter, publiceras skärmbilderna före och efter. CI sparar
   ändå skärmbilderna efter från utkastets end-to-end-tester. För en push med bara dokument gäller
   scenario 14 (T463, T465, T466, research R66).
5. **Given** att en PR är ett utkast, **When** etiketten `skärmbilder` sätts, **Then** tas och
   publiceras skärmbilderna en gång, och etiketten tas bort när de är publicerade. Avbryts
   körningen av en ny push är etiketten kvar och pushen ger skärmbilderna (T463, research R66).
6. **Given** att skärmbilderna tas för en PR, **When** en annan etikett sätts, till exempel
   `konflikt`, **Then** fortsätter körningen, och etiketten startar inga nya skärmbilder (T463,
   research R66).
7. **Given** att paketservern för Playwrights systempaket är långsam, **When** CI installerar
   webbläsarna, **Then** avbryts hämtningen efter två minuter och görs om, i stället för att
   vänta tills den är klar (T464, research R66).
8. **Given** att en PR är klar för granskning och kan ändra det som syns på sajten, **When** en
   commit pushas, **Then** körs PR:ens end-to-end-tester en gång, i CI, och bevisen,
   skärmbilderna efter och videorna i granskningsunderlaget kommer från den körningen. För en
   push med bara dokument gäller scenario 11 och 14 (T465, T466, research R66).
9. **Given** att CI har kört end-to-end-testerna för ett utkasts senaste commit, **When** PR:en
   markeras som klar eller får etiketten `skärmbilder`, **Then** publiceras underlaget från den
   körningen utan att testerna körs igen. Pågår CI för commiten väntar publiceringen på den.
   Körde CI bara kontrollerna för dokument gäller scenario 14 (T465, T466, research R66).
10. **Given** att end-to-end-testerna fallerar eller att CI-körningen för commiten saknar
    underlag, **When** granskningsunderlaget ska publiceras, **Then** publiceras inget, och
    underlag från en annan commit används aldrig, utom från den gröna commiten i scenario 14
    (T465, T466, research R66).
11. **Given** att alla kontroller i CI har körts och är gröna för en commit i PR:en, **When** en
    push bara ändrar dokument sedan den commiten, **Then** kör CI bara kontrollerna för dokument.
    De krävda CI-jobben behåller sina namn och blir gröna, och sammanfattningen säger vilken
    commit resultatet bygger på (T466, research R66).
12. **Given** att en push har ändrat något annat än dokument sedan den senaste commiten där allt
    kördes och var grönt, till exempel kod, ett kontrakt i JSON eller en fil i `.claude/`,
    `.github/` eller `config/`, **When** CI körs, **Then** körs allt, också när pushen även ändrar
    dokument (T466, research R66).
13. **Given** att ingen sådan grön commit finns, att grenen har skrivits om eller fått in `main`,
    eller att jämförelsen eller hämtningen av måtten misslyckas, **When** CI körs, **Then** körs
    allt. På `main` körs alltid allt (T466, research R66).
14. **Given** att CI bara har kört kontrollerna för dokument, **When** måtten eller
    granskningsunderlaget behövs, **Then** kommer de från den gröna commiten som körningen bygger
    på. En PR som redan har underlaget behåller det (T466, research R66).

### User Story 2 - Autonoma sessioner och subagenter (Priority: P2)

En autonom session arbetar i en sandlåda med skyddsräcken, och en huvudagent lämnar
delmomenten i en issue till subagenter med avgränsade roller.

**Why this priority**: Ägaren har 8 timmar i veckan. Arbetet ska kunna gå vidare utan att
ägaren godkänner varje steg, men inte utan skydd.

**Independent Test**: Uppgifterna i fas 2 i [tasks.md](./tasks.md) har egna tester i
`tests/unit/` och provkördes (research R34, R35, R36).

Besluten och deras prov står i research R34, R35 och R36.

### User Story 3 - Större PR:er och mindre efterarbete (Priority: P1)

Ägaren granskar färre och större PR:er, där varje PR ger fungerande mjukvara. Efterarbetet
efter merge kräver inget meddelande från ägaren, och parallella sessioner krockar mer sällan i
Spec Kit-filerna.

**Why this priority**: Ägarens tid per PR är densamma oavsett storlek (issue #103). Små PR:er
ger mest overhead per levererad funktion.

**Independent Test**: Skripten för uppgifts-id testas med enhetstester. Boardens beteende
kontrolleras på nästa PR som stänger en issue.

**Acceptance Scenarios**:

1. **Given** att den högsta uppgiften i `specs/001-webbplats-pris-bokning/tasks.md` är T240
   och den högsta i `specs/002-arbetssatt/tasks.md` är T236, **When** en session kör
   `scripts/uppgifter.py nasta specs/002-arbetssatt/tasks.md`, **Then** får den T241.
2. **Given** samma läge som i scenario 1, **When** en session kör `scripts/uppgifter.py nasta`
   utan sökväg, **Then** får den T241.
3. **Given** att en öppen PR lägger till en uppgift i `specs/002-arbetssatt/tasks.md`
   med ett id som redan finns i `specs/001-webbplats-pris-bokning/tasks.md` på `main`,
   **When** konfliktkontrollen körs, **Then** får PR:en etiketten `konflikt` och en kommentar
   som namnger id:t.
4. **Given** att samma id finns i två specars `tasks.md`, **When** testerna körs, **Then**
   fallerar testet för unika id och namnger id:t och båda filerna.
5. **Given** att en PR med `Closes #n` har mergats, **When** issuen stängs, **Then** står
   issuens kort på Done utan att ägaren har skrivit något i sessionen. *(Kontrolleras för hand
   på boarden, inget automatiskt test.)*
6. **Given** att förgranskaren, utforskaren eller efterarbetaren kör ett läsande kommando med
   pipe, `\|` inom dubbla citattecken eller en flagga som inte stod på den gamla
   tillåtlistan, till exempel `grep -n "def \|avsnittet" scripts/uppgifter.py | head`,
   **When** hooken prövar anropet, **Then** tillåts det.
7. **Given** att förgranskaren läser en fil i sessionens `tool-results/` eller scratchpad med
   `Read` eller `Grep`, **When** hooken prövar anropet, **Then** tillåts det.
8. **Given** att förgranskaren, utforskaren eller efterarbetaren kör ett kommando på
   spärrlistan i research R37 punkt 6, också som led i en kedja eller en pipe, **When** hooken
   prövar anropet, **Then** nekas det med ett skäl som namnger kommandot.

### User Story 4 - Deterministisk återkoppling om arkitekturen (Priority: P2)

En agent som ändrar koden får fakta om hur arkitekturen påverkas, på samma sätt som CodeScene
ger fakta om kodhälsan: hur kontexterna beror på varandra, vilka filer som ändras ihop, vad
ett acceptansscenario faktiskt anropar och var kod är dubblerad. Blir arkitekturen sämre än
baslinjen fallerar grinden med ett fynd som säger vad som ska rättas.

**Why this priority**: Autonoma sessioner (user story 2) arbetar utan att ägaren godkänner
varje steg, och loopar utan tillsyn gör arkitekturen rörig (research R42). `make arkitektur`
ser bara brutna kontrakt, inte en långsam försämring inom dem.

**Independent Test**: Skripten testas med enhetstester mot en liten paketfixtur och ett
temporärt git-repo, och grinden körs på `main` mot baslinjen.

**Acceptance Scenarios**:

1. **Given** att en modul i en kontext importerar en annan kontexts publicerade modul, och den
   kontexten redan importerar den första, **When** `make arkitekturgrind` körs, **Then**
   fallerar den och namnger cykeln mellan kontexterna.
2. **Given** att en kontext har fått en ny importerande kontext som inte finns i baslinjen,
   **When** `make arkitekturgrind` körs, **Then** fallerar den och namnger kontexten, den nya
   importerande kontexten, fan-in och baslinjens fan-in.
3. **Given** att två filer i olika kontexter har ändrats i samma commit så ofta som tröskeln
   i baslinjen anger, och paret inte finns i baslinjen, **When** `make arkitekturgrind` körs,
   **Then** fallerar den och namnger filerna och antalet gemensamma commits.
4. **Given** att en testfil har ändrats i minst så många commits som tröskeln i baslinjen, **When**
   `make arkitekturmatt` körs, **Then** listar rapporten testfilen med antalet commits.
5. **Given** att acceptansscenariot `us2_s1` har tester som går genom `ingangar` till
   kontexterna, **When** `make spar us2_s1` körs, **Then** skrivs varje anrop mellan
   kontexternas publicerade moduler ut som text, med anroparens kontext, den anropade
   funktionen och antalet anrop. Anrop direkt från ett test skrivs inte ut, och ett scenario
   utan anrop mellan kontexterna ger raden "Inga anrop mellan kontexterna" (research R42
   punkt 14).
6. **Given** att samma block finns i två filer och är längre än tröskeln för jscpd, **When**
   `make arkitekturgrind` körs, **Then** fallerar den och namnger båda filerna och raderna.
7. **Given** att måtten är bättre än baslinjen, **When** `make arkitekturgrind` körs, **Then**
   lyckas den, skriver vilka mått som blev bättre och lämnar baslinjen oförändrad.
8. **Given** samma commit, **When** `make arkitekturmatt` körs två gånger, **Then** är
   rapporterna lika byte för byte.
9. **Given** att scenariot `us4_s1` finns i både spec 001 och spec 002 och att ett test är
   märkt `@pytest.mark.scenario("002", "us4_s1")`, **When** `make spar 002 us4_s1` körs,
   **Then** körs bara testerna med den märkningen. **When** `make spar us4_s1` körs utan
   spec, **Then** fallerar kommandot och namnger specarna som har id:t. Ett id som bara finns
   i en spec, som `us2_s1`, går att spåra utan spec. Anges en spec som inte har id:t
   fallerar kommandot och namnger specen och id:t (research R43 punkt 20).
10. **Given** ett undantag i baslinjen för kontextparet `innehall` och `webbplats` som gäller
    medan user story 3 i spec 001 har uppgifter kvar, och ett nytt par filer i de två
    kontexterna över tröskeln, **When** `make arkitekturgrind` körs, **Then** lyckas den och
    skriver att undantaget gäller, för vilket kontextpar, och hur många uppgifter som återstår.
    Ett nytt par filer i ett annat kontextpar, en cykel eller en ny kontext i fan-in eller
    fan-out mellan `innehall` och `webbplats` fallerar som förut (research R42 punkt 16).
11. **Given** samma undantag och att alla uppgifter i user story 3 är avbockade, **When**
    `make arkitekturgrind` körs, **Then** fallerar den och säger att undantaget har gått ut
    och ska tas bort ur baslinjen, och paren i kontextparet prövas som förut (research R42
    punkt 16).

### User Story 5 - Testtäckning på fler nivåer och per krav (Priority: P2)

Ägaren ser hur mycket av koden testerna kör på varje testnivå och totalt, också koden som
körs i en egen process och TypeScript i webbläsaren. Ägaren ser också vilka
acceptansscenarier och FR-krav som har tester och bevis, och vilken kod varje scenario kör.
Sjunker den totala täckningen under baslinjen fallerar grinden. Varje PR får en kommentar med
täckningen och arkitekturens mått på en sammanfattad nivå och en trend över de senaste
mergarna.

**Why this priority**: `make test` mäter i dag bara Python i `src/djpiggvar/` i samma
process (91 % den 2026-12-20). Bygget, utvecklingsservern, skripten och TypeScript syns inte,
och ingenting visar om varje scenario i specarna har ett test, fast regel 2 i `CLAUDE.md`
kräver det. Agenterna skriver testerna, så ägaren behöver fakta om vad de täcker (research
R43).

**Independent Test**: Skripten testas med enhetstester mot små fixturer: en spec med
scenarier och FR-krav, märkta tester och täckningsdata. Grinden körs på `main` mot
baslinjen.

**Acceptance Scenarios**:

1. **Given** att `make test` och `make sajttest` har körts, **When** `make tackning` körs,
   **Then** visar rapporten en rad per testnivå och en total, och täckningen av
   `src/djpiggvar/ingangar/bygg.py`, som bygget i `tests/sajt` kör, är större än 0 %.
2. **Given** att testerna i `tests/unit/` kör skript i `scripts/`, både i testprocessen och i
   en underprocess med projektets Python, **When** `make tackning` körs, **Then** står
   `scripts/` som en egen källa i rapporten, skild från `src/djpiggvar/`, och raderna som bara
   underprocessen kör räknas som täckta.
3. **Given** att den totala täckningen är lägre än i `config/tackning-baslinje.json`, **When**
   `make tackningsgrind` körs, **Then** fallerar den och skriver den totala täckningen och
   baslinjens värde.
4. **Given** att den totala täckningen är högre än baslinjen, **When** `make tackningsgrind`
   körs, **Then** lyckas den, skriver att täckningen blev bättre och lämnar baslinjen
   oförändrad.
5. **Given** att e2e-testerna har körts i Chromium, **When** `make tackning` körs, **Then**
   visar rapporten nivån e2e med täckningen av utvecklingsservern i Python och av varje fil i
   `frontend/src/*.ts`, och den totala täckningen som grinden jämför är densamma som utan
   e2e.
6. **Given** att ett test är märkt `@pytest.mark.scenario("002", "us4_s1")` och spec 002
   user story 4 har scenario 1, **When** `make kravmatris` körs, **Then** står scenariot i
   matrisen med antalet tester per testnivå och om något av testerna anropar
   `bevis(page, ...)` med ett id som börjar med scenariots id.
7. **Given** att ett scenario i en spec inte har något märkt test, **When** `make kravmatris`
   körs, **Then** står scenariot som en lucka i matrisen och kommandot lyckas.
8. **Given** att ett test är märkt med ett scenario som inte finns i specen, eller har ett
   scenario-id i namnet som inte stämmer med märkningen, eller har ett scenario-id i namnet
   men ingen märkning, **When** `make kravmatris` körs, **Then** står testet bland
   avvikelserna med testets namn och skälet.
9. **Given** att ett FR-krav inte nämns i något acceptansscenario, **When** `make kravmatris`
   körs, **Then** står kravet som en lucka i matrisen, och varje annat FR-krav står med de
   scenarier som nämner det.
10. **Given** att `make test` har körts, **When** `make kravmatris` körs, **Then** visar
    rapporten för varje scenario vilka filer i `src/djpiggvar/` dess tester kör, och för
    varje fil vilka rader inget scenariotest kör.
11. **Given** samma commit och samma täckningsdata, **When** `make kravmatris` körs två
    gånger, **Then** är rapporterna lika byte för byte.
12. **Given** att CI har kört täckningen, matrisen och arkitekturmåtten för en PR, **When**
    jobbet `tackning` är klart, **Then** har PR:en en kommentar från CI med en tabell över
    måtten i research R43 punkt 12, med PR:ens värde, värdet på `main` och skillnaden, och en
    trendgraf i Mermaid över de senaste mergarna i `docs/matt/historik.json` och PR:ens värde,
    där varje linje har måttets korta namn enligt research R43 punkt 23, så att grafens
    förklaring visar vilken linje som är vilket mått (T414).
13. **Given** att PR:en redan har kommentaren med måtten, **When** en ny push har körts i CI,
    **Then** är samma kommentar uppdaterad och ingen ny kommentar skriven.
14. **Given** att en PR har mergats till `main`, **When** arbetsflödet *Bocka av* körs,
    **Then** har `docs/matt/historik.json` fått en rad med merge-commiten, datumet, PR:ens
    nummer och måtten från PR:ens sista körning, i samma commit som avbockningen, också när
    PR:en inte bockar av någon uppgift.
15. **Given** att ett scenario i en spec saknar märkt test och inte står bland luckorna i
    `config/kravmatris-baslinje.json`, **When** `make kravmatrisgrind` körs, **Then**
    fallerar den och namnger specen och scenariot.
16. **Given** att matrisen har en avvikelse, **When** `make kravmatrisgrind` körs, **Then**
    fallerar den och namnger testet och skälet, också när baslinjen är oförändrad.
17. **Given** att en lucka i baslinjen har fått ett märkt test, **When**
    `make kravmatrisgrind` körs, **Then** lyckas den, skriver att luckan är stängd och
    lämnar baslinjen oförändrad.
18. **Given** att e2e-testerna en gång har skrivit `.tackning/e2e-typescript.json`, **When**
    e2e körs igen utan Chromium eller med ett urval som inte startar Chromium och
    `make tackning` körs, **Then** står TypeScript-täckningen som "inte körd" och inte som
    den gamla körningens siffra (T293).
19. **Given** att en lucka i `config/kravmatris-baslinje.json` gäller ett scenario som inte
    längre finns i specen, till exempel efter en omnumrering, **When** `make kravmatrisgrind`
    körs, **Then** lyckas den, skriver att scenariot har försvunnit och inte att luckan är
    stängd, ber om `make kravmatrisbaslinje` och lämnar baslinjen oförändrad (T301).
20. **Given** att en lucka i `config/kravmatris-baslinje.json` gäller ett scenario som nu
    kontrolleras för hand (*Kontrolleras för hand … inget automatiskt test*), **When**
    `make kravmatrisgrind` körs, **Then** lyckas den, skriver att scenariot kontrolleras för
    hand och inte att luckan är stängd, ber om `make kravmatrisbaslinje` och lämnar
    baslinjen oförändrad (T306).
21. **Given** att PR:en har en kommentar från `github-actions[bot]` som innehåller markören
    för måtten men inte börjar med den, till exempel agentgranskningen när den citerar
    markören, och ingen kommentar som börjar med markören, **When** jobbet söker kommentaren
    med måtten, **Then** räknas den inte som kommentaren med måtten, och måtten skrivs i en
    ny kommentar i stället för över granskningen (T317).

### User Story 6 - Text från betrodda avsändare och CI-jobb utan skrivrätter (Priority: P1)

Agenterna agerar bara på issues, PR-texter och kommentarer från ägaren och projektets botar.
Text från andra avsändare utelämnas när en session läser den, och agentgranskningen i CI
körs bara på PR:er där all text kommer från betrodda avsändare. Jobben i CI som kör PR:ens
kod har inga skrivrätter, så att PR:ens kod inte kan skriva text som projektets egen bot.

**Why this priority**: Repot är publikt. GitHubs interaktionsgräns stänger issues och
kommentarer för utomstående till 2027-06-21 och kan inte förlängas för gott. Efter det kan
vem som helst skriva text som agenterna läser, och skydden mot prompt-injektion är publikt
beskrivna (research R46, R48).

**Independent Test**: Skriptet som läser text och hooken som nekar andra läsvägar testas med
enhetstester mot fixturer med GitHubs svar. Arbetsflödena testas genom att testerna läser
YAML-filerna, som testet för T308.

**Acceptance Scenarios**:

1. **Given** en issue med kommentarer från ägaren, från `dj-piggvar-agent[bot]` och från en
   annan användare, **When** en session läser issuen med skriptet för betrodd text, **Then**
   visas ägarens och appens text, och i stället för den andra kommentaren står en rad som
   säger att en kommentar från en obetrodd avsändare är utelämnad och namnger avsändaren
   (T309).
2. **Given** en PR med två kommentarer från `github-actions[bot]`, en som börjar med en känd
   markör och en som inte gör det, **When** en session läser PR:en med skriptet, **Then**
   visas den första och den andra utelämnas med en rad som namnger avsändaren (T309).
3. **Given** en PR vars författare inte är betrodd, **When** en session läser PR:en med
   skriptet, **Then** visas inte titeln, texten eller commit-meddelandena, bara att de är
   utelämnade och vem som skrev dem (T309).
4. **Given** att en session, en subagent eller en autonom session kör ett `gh`-kommando som
   läser titlar, texter, kommentarer, granskningar eller commit-meddelanden i issues och
   PR:er direkt, till exempel `gh pr view 12 --comments` eller `gh api
   repos/<repo>/issues/12/comments`, eller hämtar en issue eller PR från github.com med
   `WebFetch`, **When** hooken prövar anropet, **Then** nekas det med ett skäl som
   hänvisar till skriptet för betrodd text (T309).
5. **Given** att en session kör ett `gh`-kommando som inte läser andras text, till exempel
   `gh pr checks 12`, `gh pr diff 12`, `gh pr create --draft`, `gh pr comment 12
   --body-file f.md` eller `gh pr view 12 --json number,headRefName,isDraft`, **When** hooken
   prövar anropet, **Then** tillåts det (T309).
6. **Given** en PR vars författare inte är betrodd, **When** jobbet `granska` körs, **Then**
   hoppas agentgranskningen över, och loggen säger att PR:en har text från en obetrodd
   avsändare och att granskningen görs med `/granska-pr` i en lokal session (T309).
7. **Given** en PR från ägaren där en obetrodd avsändare har skrivit en kommentar eller en
   granskning, **When** jobbet `granska` körs, **Then** hoppas agentgranskningen över på
   samma sätt som i scenario 6 (T309).
8. **Given** arbetsflödena i `.github/workflows/`, **When** testerna läser dem, **Then** har
   jobben som kör PR:ens kod (`sajt` och `tackning` i `ci.yml` och `fore` i `underlag.yml`)
   bara läsrätt och sparar inte jobbets token i utcheckningen, och jobben som publicerar
   bilder och skriver kommentarer har inte PR:ens kod utcheckad och kör skripten från `main`
   (T316, T465).
9. **Given** att publiceringsjobbet läser resultatet från jobbet som körde PR:ens kod, och ett
   värde i resultatet har ett annat format än det väntade, **When** jobbet ska skriva
   kommentaren, **Then** fallerar steget med ett fel som namnger värdet, och ingen kommentar
   skrivs eller ändras (T316).
10. **Given** en issue som har ett kort på projektboarden, **When** efterarbetaren kör
    `scripts/betrodd_text.py kort <issue>`, **Then** får den bara kortets id, och hooken nekar
    `gh project item-list` och `gh project item-view` (T309, research R48 punkt 2).
11. **Given** att ett `gh`-kommando som nekas i scenario 4 står som hela strängen till
    `bash -c`, `sh -c` eller `zsh -c`, eller som argumenten till `eval`, till exempel
    `bash -c "gh pr view 12 --comments"`, **When** hooken prövar anropet, **Then** nekas det
    med samma skäl som i scenario 4. Ett `gh`-kommando som tillåts i scenario 5 tillåts
    också i strängen (T321, research R48 punkt 5).
12. **Given** en issue som har ett kort på projektboarden, **When** efterarbetaren kör
    `scripts/betrodd_text.py status <issue>`, **Then** får den bara kortets id och värdet i
    fältet Status, till exempel `Review`, och ingen titel eller text ur kortet. Saknar kortet
    status står det `Status: saknas`, och en issue utan kort ger ett fel som i scenario 10
    (T392, research R48 punkt 2).

### Edge Cases

- En uppgift som bara formuleras om, eller som står ordagrant likadant på `main`, är ingen krock
  (research R33 punkt 6, gäller oförändrat mellan specar).
- En `tasks.md` som saknas i en worktree hoppas över med en varning, som förut (T230).
- En grund klon utan hela gitloggen ger ett tydligt fel från historiken i stället för mått på
  för få commits (research R42 punkt 5).
- En historik med färre commits än fönstret i baslinjen ger mått på de commits som finns
  (research R42 punkt 13).
- En ny kontext som inte finns i baslinjen räknas som en försämring tills baslinjen har
  uppdaterats med motivering (research R42 punkt 3).
- Samma scenario-id, till exempel `us4_s1`, finns i både spec 001 och spec 002. Märkningen
  med specens nummer avgör vilket scenario testet hör till (research R43 punkt 5).
- Ett scenario som kontrolleras för hand (*Kontrolleras för hand … inget automatiskt test*)
  står som manuellt i matrisen, inte som en lucka.
- Ett skript som testerna kör med datorns `/usr/bin/python3` i stället för projektets Python
  mäts inte, och rapporten säger inte att det är täckt (research R43 punkt 2).
- Saknas täckningsdata för en nivå, till exempel e2e, står nivån som "inte körd" i
  rapporten. Saknas data för `make test` eller `make sajttest` fallerar `make tackningsgrind`
  med ett tydligt fel i stället för att jämföra en för låg siffra.
- Går en testfil inte att samla in skriver `make kravmatris` ändå rapporten, namnger filen och
  fallerar, så att ett insamlingsfel inte ser ut som luckor (research R43 punkt 6).
- Har historiken färre mergar än trendens fönster visar grafen de som finns. Är den tom visar
  kommentaren bara PR:ens värden och ingen graf. Saknas ett mått, till exempel e2e när
  sajtjobbet hoppades över, står "saknas" i tabellen och historiken, och grafen visar det
  senaste kända värdet för den mergen, eftersom sajtjobbet bara hoppas över när sajten inte
  har ändrats (research R43 punkt 12). Saknas måttet i alla punkter visas inte linjen.
- Misslyckas sökningen efter kommentaren med måtten, till exempel när `gh api --paginate`
  inte svarar, fallerar steget i stället för att skriva en ny kommentar. Bara kommentarer
  från `github-actions[bot]` räknas som kommentaren med måtten, också om någon annan har
  kopierat markören (T294, scenario 13). Sedan T312 postar granskaren i CI med samma
  avsändare, så bara en kommentar som börjar med markören räknas (T317, scenario 21,
  research R46 punkt 1).
- En kommentar från `github-actions[bot]` med en känd markör räknas som betrodd också när
  resten av texten kommer ur PR:ens kod, till exempel ett scenario-id i kommentaren med
  måtten. Därför tar publiceringsjobbet bara tal och id i känt format ur resultatet
  (scenario 9 i user story 6, research R48).
- Radkommentarer i en granskning från `github-actions[bot]`, till exempel granskarens, räknas
  som betrodda utan markör. En vanlig kommentar från `github-actions[bot]` utan markör gör
  att agentgranskningen hoppas över (research R48 punkt 1, ägarens beslut 2026-12-21).
- En granskning från en verktygsbot i `config/betrodda.toml`, i dag `codescene-access[bot]`,
  utelämnas när en session läser PR:en men gör inte att agentgranskningen hoppas över
  (research R48 punkt 1, ägarens beslut 2026-12-21).
- En avsändare som har bytt namn på GitHub är inte längre betrodd förrän listan över
  betrodda avsändare är uppdaterad (research R48).
- Hooken är ett skyddsräcke, inte en gräns: ett kommando som läser andras text på en väg som
  listan inte känner till nekas inte. De kända resterna står i research R48.
- Är ingen sida i granskningsunderlaget ändrad men ett scenario har bevis, publiceras bevisen
  och kommentaren säger att inga sidor skiljer sig från `main` (user story 1, scenario 2).
- En PR som bara lägger till scenarier i en spec, innan testerna finns, fäller grinden för
  luckorna. Baslinjen uppdateras då med `make kravmatrisbaslinje` och motivering i PR:en,
  som arkitekturgrinden (research R43 punkt 18).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: En PR MÅSTE vara en vertikal skiva: när den är mergad fungerar minst ett
  acceptansscenario hela vägen, med bevis enligt research R30. En PR som bara ändrar
  arbetssättet följer med en pågående feature-PR när det går (research R37 punkt 1).
- **FR-002**: Efterarbetet efter merge MÅSTE ske utan att ägaren meddelar sessionen att PR:en är
  mergad (research R37 punkt 2).
- **FR-003**: Uppgifts-id MÅSTE vara unika i alla `specs/*/tasks.md` tillsammans, och
  `scripts/uppgifter.py nasta` MÅSTE räkna med alla specar (research R37 punkt 4).
- **FR-004**: `scripts/konflikter.py` MÅSTE räkna ett id som redan finns i en annan specs
  `tasks.md` på `main` som en krock (research R37 punkt 4).
- **FR-005**: Besluten MÅSTE stå i en fil per beslut i `research/`, med `research.md` som index,
  så att Spec Kit hittar filen (research R37 punkt 3).
- **FR-006**: Hookarna för de läsande rollerna MÅSTE neka det som står på spärrlistan i
  research R37 punkt 6 och tillåta övriga läsande kommandon.
- **FR-007**: `make arkitekturmatt` MÅSTE ge en deterministisk rapport med strukturen,
  historiken och dubbletterna i research R42 punkt 1, utan anrop till andra värdar.
- **FR-008**: `make arkitekturgrind` MÅSTE fallera när ett mått är sämre än baslinjen i
  `config/arkitektur-baslinje.json`, med ett fynd per försämring som namnger var den finns,
  värdet och baslinjens värde (research R42 punkt 2).
- **FR-009**: Baslinjen MÅSTE vara en skyddad fil för autonoma sessioner (research R42 punkt 3).
- **FR-010**: `make spar [<spec>] <scenario>` MÅSTE skriva ut anropen mellan kontexternas
  publicerade moduler under scenariots tester, valda efter märkningen
  `@pytest.mark.scenario` (research R42 punkt 1, R43 punkt 20).
- **FR-011**: Täckningen MÅSTE mätas också under `tests/sajt` och `tests/e2e` (bygget och
  utvecklingsservern i testprocessen) och i underprocesserna där testerna kör skript i
  `scripts/` med projektets Python, och slås ihop med `coverage combine`, utan nytt beroende
  i Python (research R43 punkt 1).
- **FR-012**: `make tackning` MÅSTE visa täckningen per testnivå och totalt, med
  `src/djpiggvar/`, `scripts/` och `frontend/src/` som egna källor (research R43 punkt 2 och 3).
- **FR-013**: `make tackningsgrind` MÅSTE fallera när den totala täckningen för `make test` och
  `make sajttest` är lägre än baslinjen i `config/tackning-baslinje.json`. Täckningen från e2e
  MÅSTE stå i rapporten men får inte påverka grinden (research R43 punkt 4).
- **FR-014**: Baslinjen för täckningen MÅSTE vara en skyddad fil för autonoma sessioner och
  ändras bara med `make tackningsbaslinje` och motivering i PR:en (research R43 punkt 4).
- **FR-015**: `make kravmatris` MÅSTE visa varje acceptansscenario och FR-krav i
  `specs/*/spec.md` med sina tester, bevis, luckor och avvikelser, och vilken kod varje
  scenario kör. Matrisen är en rapport och MÅSTE lyckas också när den visar luckor (research
  R43 punkt 6 och 7, ägarens beslut 2026-12-20). Grinden är ett eget kommando (FR-019).
- **FR-016**: Varje test av ett acceptansscenario MÅSTE märkas med
  `@pytest.mark.scenario("<spec>", "<id>")` och behålla scenariots id i namnet (research R43
  punkt 5).
- **FR-017**: Varje PR MÅSTE få en kommentar från CI med måtten i research R43 punkt 12,
  jämförda med `main`, och en trendgraf med namngivna linjer, och kommentaren MÅSTE uppdateras
  i stället för att upprepas (research R43 punkt 12, 13 och 23, ägarens beslut 2026-12-20 och
  2026-12-30).
- **FR-018**: Måtten för varje merge till `main` MÅSTE sparas i `docs/matt/historik.json` av
  arbetsflödet *Bocka av*, och filen MÅSTE vara skyddad för autonoma sessioner (research R43
  punkt 14).
- **FR-019**: `make kravmatrisgrind` MÅSTE fallera vid varje avvikelse i matrisen och vid
  varje scenario utan test som inte står bland luckorna i `config/kravmatris-baslinje.json`.
  Luckorna i baslinjen får bara bli färre. Baslinjen MÅSTE vara en skyddad fil för autonoma
  sessioner och ändras bara med `make kravmatrisbaslinje` och motivering i PR:en. FR-krav
  utan scenario MÅSTE stå kvar som en rapport (research R43 punkt 16–19, ägarens beslut
  2026-12-20). En lucka i baslinjen MÅSTE kallas stängd bara när scenariot har fått ett märkt
  test (research R43 punkt 21 och 22).
- **FR-020**: Sessionerna, subagenterna och de autonoma sessionerna MÅSTE läsa titlar,
  texter, kommentarer, granskningar och commit-meddelanden i issues och PR:er med skriptet
  för betrodd text, som utelämnar text från andra än de betrodda avsändarna i
  `config/betrodda.toml`. `github-actions[bot]` är betrodd bara för en kommentar som börjar
  med en känd markör. Listan MÅSTE vara en skyddad fil för autonoma sessioner (research R48,
  ägarens beslut 2026-12-21).
- **FR-021**: En PreToolUse-hook MÅSTE neka de kommandon som läser sådan text på andra vägar
  och tillåta övriga `gh`-kommandon (research R48).
- **FR-022**: Jobbet `granska` MÅSTE hoppa över agentgranskningen, med en rad i loggen, när
  PR:en har text från en obetrodd avsändare. Kontrollen MÅSTE köras med skriptet och listan
  från `main` (research R48).
- **FR-023**: Jobben i CI som kör PR:ens kod MÅSTE sakna skrivrätter. Bilder och kommentarer
  MÅSTE publiceras av ett annat jobb, med skripten från `main`, som bara tar värden i känt
  format ur det första jobbets resultat (research R46 punkt 3, R48).
- **FR-024**: Granskningsunderlaget MÅSTE bara publicera skärmbilder av sidor som skiljer sig
  från `main`. Bevisen per scenario publiceras som förut (research R49, ägarens beslut
  2026-12-21). En sida skiljer sig när fler än 50 pixlar har ändrats, oavsett hur lång sidan
  är, eller när bildernas storlek skiljer sig (research R56, ägarens beslut 2026-12-23).
- **FR-025**: Baslinjen för arkitekturen FÅR ha undantag i historikmåttet för ett kontextpar
  medan en user story utvecklas. Ett undantag MÅSTE ha en motivering och ägarens beslut, och
  gäller bara så länge user storyns fas i specens `tasks.md` har uppgifter kvar. Grinden
  MÅSTE skriva ut varje undantag som gäller, och MÅSTE fallera när ett undantag har gått ut.
  Undantaget gäller inte strukturen eller dubbletterna (research R42 punkt 16, ägarens beslut
  2026-12-21).
- **FR-026**: Skärmbilderna MÅSTE publiceras när en PR markeras som klar för granskning och vid
  varje push därefter, utom en push med bara dokument (FR-029). I ett utkast FÅR de bara
  publiceras när etiketten `skärmbilder` är satt (research R66, ägarens beslut 2027-01-02).
- **FR-027**: Hämtningen av Playwrights systempaket i CI MÅSTE ha en tidsgräns och ett nytt försök
  (research R66, ägarens beslut 2027-01-02).
- **FR-028**: PR:ens end-to-end-tester MÅSTE köras en gång per commit, och granskningsunderlaget
  MÅSTE byggas av resultatet från CI-körningen av samma commit. Kontrollerna som krävs för merge,
  täckningen och kravmatrisen MÅSTE vara oförändrade (research R66, ägarens beslut 2027-01-02).
  Undantaget för en push med bara dokument står i FR-029.
- **FR-029**: En push som bara ändrar dokument sedan PR:ens senaste commit där alla kontroller i CI
  kördes och var gröna MÅSTE bara köra kontrollerna för dokument, och måtten och
  granskningsunderlaget MÅSTE då komma från den commiten. Dokument är `.md`-filer i `specs/` och
  `docs/` samt `CLAUDE.md` i repots rot. I alla andra fall, och när något är osäkert, MÅSTE allt
  köras (research R66 punkt 3, ägarens beslut 2027-01-02).

## Success Criteria *(mandatory)*

- **SC-001**: Efter tio PR:er med det nya arbetssättet har medianen för antalet uppgifter per
  PR ökat jämfört med de tio PR:erna före #103.
- **SC-002**: Ägaren skriver inte "PR #X är mergad" i någon session.
- **SC-003**: Antalet PR:er som får etiketten `konflikt` för en textkonflikt i `tasks.md` eller
  `research/` minskar jämfört med de tio PR:erna före #103.
- **SC-004**: Efter tio PR:er med arkitekturgrinden har ingen PR mergats med en försämring av
  baslinjen utan motivering i beskrivningen.
- **SC-005**: När PR:en för user story 5 är mergad har varje test med ett scenario-id i namnet
  en märkning, och matrisen visar antalet luckor per spec, så att ägaren kan besluta om en
  grind för luckorna (T290).
- **SC-006**: Före 2027-06-21, när interaktionsgränsen löper ut, är user story 6 mergad, och
  ingen agent har agerat på text från en obetrodd avsändare (T309).

## Assumptions

- GitHubs inbyggda arbetsflöden på projektboarden (*Item closed*, *Pull request linked to
  issue*) är tillräckliga för att flytta korten. Inget eget arbetsflöde behövs.
- Spec Kits skript behöver bara att `research.md` finns som fil (research R37 punkt 3).
