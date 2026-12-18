<!--
Sync Impact Report
- Version change: 2.6.0 → 2.7.0 (MINOR: princip VII utökas med att beroenden installeras i
  projektet när det går)
- Ändrad sektion: VII. Enkelt, billigt och kodat (ny punkt om beroenden och motiveringen)
- Tillagda sektioner: inga. Borttagna sektioner: inga
- Mallar som påverkas: plan-template.md, spec-template.md, tasks-template.md ✅ ingen ändring krävs
- Påverkade artefakter: CLAUDE.md ✅ (version). Planerna i specs/001 och specs/002 ⚠ är
  kontrollerade mot 2.6.0. Verktygen som installeras på datorn (uv, Node.js, make, nono,
  1Password CLI, gh, AWS CLI och CodeScenes `cs-mcp`) prövas mot den nya punkten i #129 och
  #128 (uv). Node.js saknar i dag angiven version (`engines` eller `.nvmrc`)
- Tidigare: 2.5.0 → 2.6.0 (2026-12-13) autonoma agentsessioner i arbetsflödet;
  2.4.0 → 2.5.0 (2026-12-12) princip III skärps till det som CodeScene-grinden kräver;
  2.3.1 → 2.4.0 (2026-12-12, PR #24) agentgranskning med frisk kontext;
  2.3.0 → 2.3.1 (2026-12-12) när granskningsunderlaget behövs;
  2.2.0 → 2.3.0 (2026-12-12, PR #4) regler för AWS-regioner i princip VII;
  2.1.0 → 2.2.0 (2026-12-12, PR #7) visuellt granskningsunderlag och bevis per scenario;
  2.0.0 → 2.1.0 (2026-12-12, PR #2) lade till princip VIII
- Uppskjutna TODO: inga
-->

# DJ Piggvar Constitution

## Core Principles

### I. Specen styr (NON-NEGOTIABLE)

- Ingen implementationskod skrivs innan specen för funktionen är godkänd av ägaren.
- Arbetet följer Spec Kit: constitution → spec → (clarify) → plan → tasks → implement.
- Ändrat beteende börjar som en ändring i specen, inte i koden.
- Varje funktion levereras som små vertikala skivor. Varje arbetspass (2–4 timmar) ska sluta
  med något som fungerar och är driftsatt eller driftsättningsbart.

**Motivering:** Projektet är ett bevisprojekt för specdriven agentisk utveckling. Det är
spårbarheten från krav till kod som ska visas upp.

### II. Verifierbar logik

- Affärsregler, främst prisberäkningen, implementeras som rena funktioner utan sidoeffekter.
  Reglerna (priser, zoner, moms) ligger som data, separerat från koden.
- Varje acceptansscenario i specen ska ha ett automatiserat test som refererar till scenariots id.
  Acceptanstester som körs i webbläsaren sparar en skärmbild av slutläget som bevis, med
  scenariots id som namn, så att det syns att specens mål är uppfyllt.
- Prislogiken ska ha tabelldrivna tester som täcker varje regel och kombination av regler, och
  100 % grentäckning.
- Tester skrivs före eller tillsammans med koden och ska ha fallerat minst en gång innan de går
  igenom.
- Priset räknas alltid om på serversidan. Ett pris som skickas från webbläsaren litas aldrig på.

**Motivering:** Ägaren validerar kvalitet genom tester och granskning, inte genom att läsa
varje rad. Testerna är det kontrakt som visar att specen är uppfylld.

### III. Hög kodhälsa

- CodeScene är kopplat till repot, och dess kvalitetsgrind är ett krav för merge. En ny fil ska ha
  Code Health 10,0 och får inte bryta mot någon kritisk regel (till exempel Bumpy Road Ahead,
  flera loopar eller villkor efter varandra i samma funktion). En ändrad fil ska hålla ≥ 9, och en
  PR får inte sänka hälsan i någon fil.
- Ändrade filer kontrolleras med en fullständig granskning i CodeScene före commit, inte bara med
  poängen, eftersom en kritisk regel fäller grinden även när poängen är hög.
- Python-kod ska passera linting och formatering (ruff) och strikt typkontroll (mypy --strict).
  Frontendkod ska passera motsvarande lint och typkontroll.
- Koden ska skrivas för en granskare som inte är Python-expert: tydliga namn, korta funktioner,
  inga "smarta" konstruktioner när en enkel räcker.
- Beroenden läggs bara till med en motivering i planen.

**Motivering:** Kodkvalitet ska vara mätbar och synlig, inte en fråga om tycke.

### IV. Statiskt först

- Alla innehållssidor genereras som statisk HTML. JavaScript används bara där interaktion
  kräver det, till exempel i priskalkylatorn och bokningsformuläret.
- Innehållet ska vara läsbart med JavaScript avstängt. Formuläret ska fungera med enbart
  HTML och servervalidering.
- Innehåll från CMS:et hämtas vid bygget. Sidorna förblir statiska och fungerar även när
  CMS:et inte går att nå.
- En sida kontaktar inga andra värdar än sajten förrän besökaren aktivt har valt det, till
  exempel genom att klicka på Spela. Material från tredje part som ska visas direkt hämtas vid
  bygget och levereras från sajten.
- Varje sida ska nå minst 95 i Lighthouse för Performance, Accessibility, Best Practices och
  SEO, mätt i CI.
- Tillgänglighet följer WCAG 2.1 AA.

**Motivering:** Snabba och enkla sidor ger bättre ranking, lägre kostnad och färre fel.

### V. Hittbar för sökmotorer och AI

- Varje sida har semantisk HTML, unik titel och beskrivning, kanonisk URL och strukturerad
  data (schema.org i JSON-LD) som är relevant för sidan.
- Sajten publicerar `sitemap.xml`, `robots.txt` och `llms.txt`. `llms.txt` hålls i synk med
  innehållet automatiskt vid bygget.
- Fakta som priser, område och tjänster finns som läsbar text på sidorna, inte bara i bilder
  eller skript.
- Strukturerad data valideras automatiskt i CI.

**Motivering:** Synlighet i både Google och AI-assistenter är ett uttalat mål för sajten.

### VI. Utbytbar design och språk

- Färger, typsnitt, avstånd, radier och skuggor hämtas uteslutande från designtokens.
  Hårdkodade stilvärden i komponenter är inte tillåtna.
- Designsystemet tas fram separat och ska kunna bytas genom att ersätta tokenfilen, utan
  ändringar i komponenterna.
- Redaktionellt innehåll (sidtexter, DJ-sidor, vanliga frågor, omdömen, bilder) redigeras i ett
  headless CMS med ett fält per språk. CMS:ets innehållsmodell definieras som kod i repot.
- Övrig text som visas för användaren (gränssnitt, felmeddelanden, mejl) ligger i språkfiler i
  repot. Affärsregler som priser redigeras aldrig i CMS:et.
- Svenska är standardspråk. Strukturen (URL:er, språkfält, språkfiler, hreflang) förbereds för
  engelska från början.

**Motivering:** Designen och språkstödet kommer att ändras utan att funktionen ändras.

### VII. Enkelt, billigt och kodat

- All infrastruktur finns på AWS och definieras som kod. Inga manuella ändringar görs i
  konsolen, utom engångssteg som är dokumenterade, till exempel DNS hos extern leverantör.
- Alla resurser skapas i AWS-projektets region, eu-north-1, och alla CDK-stackar driftsätts där.
  I us-east-1 skapas bara det som globala tjänster kräver där och som AWS regler för projektet
  tillåter, till exempel certifikatet för CloudFront och budgeten. Det görs som dokumenterade
  engångssteg med skript i repot och motiveras i planen. Lösningar över flera regioner eller
  konton (replikering, StackSets, Lambda@Edge, routning per region) används inte. Detaljerna
  står i AWS-reglerna i `CLAUDE.md`.
- Undantag: ett headless CMS som tjänst för redaktionellt innehåll, valt med motivering i
  planen. Dess konfiguration och innehållsmodell finns i repot så långt tjänsten tillåter.
  Andra tjänster utanför AWS kräver en motivering i planens tabell för komplexitet.
- Serverlösa tjänster som betalas per användning väljs före tjänster som alltid är igång.
- Ett budgetlarm finns. Målet är en löpande kostnad under 50 kr i månaden, inklusive CMS och exklusive domän.
- YAGNI: bygg inte för behov som inte finns i en godkänd spec.
- Beroenden installeras i projektet när det går: Python-paket med uv, Node-paket med npm och
  webbläsarna för testerna med Playwright, med versioner som är låsta i repot och installerade
  med `make install`. Webbläsarnas version följer Playwright-paketet i låsfilen.
  Ett verktyg som måste installeras på datorn, till exempel ett program från Homebrew,
  motiveras i planen med vilken version som krävs och varför det inte går att installera i
  projektet. Instruktionen för den som vill bidra (`CONTRIBUTING.md`) ska bara behöva nämna
  de verktygen och `make install`.

**Motivering:** Låg kostnad och full spårbarhet. Projektet är också en övningsplattform inför
AWS-certifiering. Beroenden i projektet gör att alla, också CI och agenterna, kör samma
versioner, och att det går snabbt att komma igång.

### VIII. Domändriven och pragmatisk design

- Koden delas i avgränsade kontexter enligt kontextkartan i `docs/doman/kontextkarta.md`. Varje
  kontext har lagren `doman` (ren Python utan I/O och utan beroenden till andra lager),
  `tillampning` (användningsfall och portar) och `adaptrar` (DynamoDB, SES, Sanity, HTTP, filer).
  Beroenden pekar inåt. En automatisk arkitekturkontroll i CI underkänner brott.
- Kontexter talar med varandra bara via publicerade gränssnitt: ett publicerat språk eller
  domänhändelser. Aldrig via varandras interna moduler eller lagring.
- Domänspråket är svenska och följer ordlistan i `docs/doman/ordlista.md`. Samma ord används i
  spec, kod, tester och gränssnitt. Nya begrepp läggs in i ordlistan i samma PR.
- Regler och invarianter ligger i domänen. Värdeobjekt är oföränderliga och validerar sig själva,
  och aggregat skyddar sina invarianter (design by contract). Ett ogiltigt objekt går inte att
  skapa.
- Taktiska mönster används bara där de behövs. Inga generiska repositories, och ingen event
  sourcing eller CQRS utan motivering i planen.
- Från The Pragmatic Programmer:
  - **DRY**: varje kunskap har en enda auktoritativ källa (prisregler, texter,
    företagsuppgifter, mallar).
  - **Ortogonalitet**: en ändring ska bara påverka en kontext.
  - **Reversibilitet**: externa tjänster ligger bakom portar och kan bytas.
  - **Spårljus** (tracer bullets): varje ny kedja byggs först tunn hela vägen, från webbläsare
    till drift.
  - **Inga krossade fönster**: fel, varningar och tillfälliga lösningar åtgärdas direkt eller
    blir en uppgift i `tasks.md`.
  - **Automatisering**: det som görs mer än två gånger automatiseras.

**Motivering:** Domänen ska gå att läsa i koden, och ändringar ska vara lokala och billiga.
Projektet visar också upp etablerade designprinciper.

## Säkerhet, integritet och drift

- Personuppgifter från bokningsförfrågningar samlas in minimalt, hanteras enligt GDPR, och
  raderas automatiskt efter en lagringstid som anges i specen.
- Inga hemligheter i repot. CI når AWS via OIDC med kortlivade rättigheter. Varje komponent
  har minsta möjliga behörighet.
- Formulär skyddas mot spam och missbruk, till exempel med honeypot och begränsning av antal
  anrop.
- Besökarnas personuppgifter lagras aldrig i CMS:et. Varje redigerare har ett personligt konto,
  och åtkomst tas bort när den inte längre behövs.
- Fel i bakändan loggas strukturerat. Misslyckade mejlutskick leder till larm och gör aldrig att
  en förfrågan går förlorad.

## Arbetsflöde och kvalitetsgrindar

- `main` ska alltid gå att driftsätta. Arbete sker i korta grenar med pull requests.
- En PR får mergas först när CI är grön: lint, typkontroll, arkitekturkontroll, enhetstester, end-to-end-tester,
  Lighthouse, validering av strukturerad data, CodeScene och syntes av infrastrukturen.
- Varje PR som kan ändra det som syns på sajten får ett visuellt granskningsunderlag: bevis per
  acceptansscenario, skärmbilder av alla sidor före och efter ändringen på dator och mobil, och
  video av huvudflödena. Underlaget är en del av granskningen inför godkännande. PR:er som bara
  ändrar specar, dokumentation, infrastruktur eller tester utanför webbläsaren hoppar över det,
  för att spara tid och resurser.
- Varje PR granskas av en agent med frisk kontext innan ägaren mergar: en ny Claude Code-session
  utan historik från arbetet med ändringen. Granskaren följer instruktionen i
  `.claude/skills/granska-pr/SKILL.md` så som den ser ut på `main`, så att en PR inte kan ändra
  sin egen granskning. Den kontrollerar PR:en mot specen, `tasks.md`, denna constitution och
  `CLAUDE.md`, letar efter fel och skriver sina fynd som PR-kommentarer, rangordnade efter
  allvar. Granskaren ändrar ingen kod, godkänner inte och mergar inte. Beslutet är ägarens.
- Agentgranskningen körs automatiskt i CI med ägarens Claude-abonnemang och kan köras manuellt i
  en ny lokal session. Den är rådgivande och inget krav i grenskyddet, eftersom den beror på
  abonnemangets gränser. Om den uteblir eller fallerar granskar ägaren utan den, eller kör den
  manuellt. Steget motsvarar Review på projektboarden.
- En autonom agentsession arbetar från uppgift till öppen PR utan att ägaren godkänner varje
  steg. Den får bara köras när alla fyra skydden gäller:
  1. **Gräns mot produktionen.** Agenten har en egen identitet på GitHub. En PR som agenten har
     skapat eller ändrat går inte att merga förrän ägaren har godkänt den senaste ändringen.
     Agenten kan inte godkänna en PR och inte ändra arbetsflödena i CI. Ägaren mergar.
  2. **Sandlåda.** Sessionen har skrivrätt bara till sin arbetskopia, ingen åtkomst till
     hemligheter och nätverk bara till en lista av värdar. Inloggningar läggs på utanför
     sandlådan, så att agenten aldrig ser dem.
  3. **Deterministiska kontroller.** Kontroller som inte beror på agentens omdöme nekar
     förstörande kommandon och skrivning till skyddade filer: specar, denna constitution,
     prisregler, ordlistan, infrastruktur, CI och konfigurationen av kvalitetsgrindarna.
  4. **Samma kvalitetsgrindar.** Allt ovan gäller oförändrat. En session som slutar med röda
     kontroller lämnar ett utkast till PR som säger varför.
- En autonom session stannar och frågar ägaren när frågan gäller krav, priser eller principer,
  när specen är otydlig eller säger emot sig själv, när ett nytt beroende behövs, när något
  kostar pengar eller rör AWS, och när kontrollerna inte går att få gröna utan att ändra ett
  test som hör till ett acceptansscenario. Allt annat avgör agenten och redovisar i PR:en.
- En session kan inte ändra sina egna skydd. Skydden gäller så som de ser ut på `main`, och en
  ändring av dem gäller först när ägaren har mergat den.
- En autonom session får ta högst 30 minuter. Varje beslut som kontrollerna fattar loggas, så
  att ägaren kan granska en session i efterhand.
- Sessioner där ägaren godkänner stegen påverkas inte av reglerna för autonoma sessioner.
- Commit-meddelanden följer Conventional Commits.
- Merge till `main` driftsätter automatiskt.
- Publicering i CMS:et driftsätter utan PR, men genom samma bygge och samma kontroller av
  sajten. Om en kontroll fallerar ligger föregående version kvar och redigeraren får besked.
- Varje PR länkar till de task-id:n i `tasks.md` som den uppfyller.

## Governance

- Denna constitution står över andra arbetssätt i projektet. Planer kontrolleras mot den i
  `/speckit-plan` (Constitution Check). Avsteg ska motiveras i planens tabell för komplexitet.
- Ändringar görs via PR med motivering och kräver ägarens godkännande. Versionen följer semver:
  MAJOR om en princip tas bort eller omdefinieras, MINOR om en princip läggs till eller utökas
  väsentligt, PATCH om formuleringar förtydligas.
- Löpande vägledning för agenten finns i `CLAUDE.md`.

**Version**: 2.7.0 | **Ratified**: 2026-12-11 | **Last Amended**: 2026-12-18
