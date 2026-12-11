<!--
Sync Impact Report
- Version change: (mall) → 1.0.0
- Principer (nya): I. Specen styr, II. Verifierbar logik, III. Hög kodhälsa,
  IV. Statiskt först, V. Hittbar för sökmotorer och AI, VI. Utbytbar design och språk,
  VII. Enkelt, billigt och kodat
- Tillagda sektioner: Säkerhet, integritet och drift; Arbetsflöde och kvalitetsgrindar
- Borttagna sektioner: inga
- Mallar som påverkas: plan-template.md (Constitution Check läser principerna dynamiskt) ✅
  spec-template.md ✅ tasks-template.md ✅ – ingen ändring krävs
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
- Prislogiken ska ha tabelldrivna tester som täcker varje regel och kombination av regler, och
  100 % grentäckning.
- Tester skrivs före eller tillsammans med koden och ska ha fallerat minst en gång innan de går
  igenom.
- Priset räknas alltid om på serversidan. Ett pris som skickas från webbläsaren litas aldrig på.

**Motivering:** Ägaren validerar kvalitet genom tester och granskning, inte genom att läsa
varje rad. Testerna är det kontrakt som visar att specen är uppfylld.

### III. Hög kodhälsa

- CodeScene är kopplat till repot. Ny och ändrad kod ska hålla Code Health ≥ 9, och en PR får
  inte sänka hälsan i en fil.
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
- All text som visas för användaren ligger i språkfiler. Svenska är standardspråk. Strukturen
  (URL:er, språkfiler, hreflang) förbereds för engelska från början.

**Motivering:** Designen och språkstödet kommer att ändras utan att funktionen ändras.

### VII. Enkelt, billigt och kodat

- All infrastruktur finns på AWS och definieras som kod. Inga manuella ändringar görs i
  konsolen, utom engångssteg som är dokumenterade, till exempel DNS hos extern leverantör.
- Serverlösa tjänster som betalas per användning väljs före tjänster som alltid är igång.
- Ett budgetlarm finns. Målet är en löpande kostnad under 50 kr i månaden, exklusive domän.
- YAGNI: bygg inte för behov som inte finns i en godkänd spec.

**Motivering:** Låg kostnad och full spårbarhet. Projektet är också en övningsplattform inför
AWS-certifiering.

## Säkerhet, integritet och drift

- Personuppgifter från bokningsförfrågningar samlas in minimalt, hanteras enligt GDPR, och
  raderas automatiskt efter en lagringstid som anges i specen.
- Inga hemligheter i repot. CI når AWS via OIDC med kortlivade rättigheter. Varje komponent
  har minsta möjliga behörighet.
- Formulär skyddas mot spam och missbruk, till exempel med honeypot och begränsning av antal
  anrop.
- Fel i bakändan loggas strukturerat. Misslyckade mejlutskick leder till larm och gör aldrig att
  en förfrågan går förlorad.

## Arbetsflöde och kvalitetsgrindar

- `main` ska alltid gå att driftsätta. Arbete sker i korta grenar med pull requests.
- En PR får mergas först när CI är grön: lint, typkontroll, enhetstester, end-to-end-tester,
  Lighthouse, validering av strukturerad data, CodeScene och syntes av infrastrukturen.
- Commit-meddelanden följer Conventional Commits.
- Merge till `main` driftsätter automatiskt.
- Varje PR länkar till de task-id:n i `tasks.md` som den uppfyller.

## Governance

- Denna constitution står över andra arbetssätt i projektet. Planer kontrolleras mot den i
  `/speckit-plan` (Constitution Check). Avsteg ska motiveras i planens tabell för komplexitet.
- Ändringar görs via PR med motivering och kräver ägarens godkännande. Versionen följer semver:
  MAJOR om en princip tas bort eller omdefinieras, MINOR om en princip läggs till eller utökas
  väsentligt, PATCH om formuleringar förtydligas.
- Löpande vägledning för agenten finns i `CLAUDE.md`.

**Version**: 1.0.0 | **Ratified**: 2026-12-11 | **Last Amended**: 2026-12-11
