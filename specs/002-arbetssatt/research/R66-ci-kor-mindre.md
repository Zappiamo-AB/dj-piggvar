# R66. CI kör mindre i onödan (beslut 2027-01-02)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Issue #272. Skärmbilderna tas vid varje push också i ett utkast (6–7 minuter per
körning), Playwrights systempaket hämtas på nytt i varje körning, end-to-end-testerna körs två
gånger per push och en rad i ett dokument startar om allt. I körningen 53276509088 för #271 tog
systempaketen 630 sekunder, mot 31–34 sekunder i andra körningar.

**Beslut** (ägarens ja 2027-01-02): tre PR:er i den här ordningen.

1. **PR A: skärmbilderna och systempaketen** (spec 002 US1 scenario 4–7, T463, T464).
   1. I ett utkast tas inga skärmbilder. De tas när PR:en markeras som klar
      (`ready_for_review`) och sedan vid varje push.
   2. Etiketten `skärmbilder` ger ett underlag i ett utkast. Den tas bort när underlaget har
      publicerats, som `granska-igen`. Avbryts körningen av en ny push är etiketten kvar, och
      pushen ger underlaget i stället.
   3. En annan etikett startar inga skärmbilder och avbryter inte en körning som pågår. Alla
      körningar för en PR delar annars `concurrency`-grupp, så `konflikt` eller `granska-igen`
      skulle avbryta den.
   4. Förgranskningen görs utan skärmbilder, om ingen har satt etiketten.
   5. Systempaketen (`.deb`) cachas per Playwright-version och version av Ubuntu-avbilden, om
      ett prov i CI visar att det är snabbare än dagens 31–34 sekunder. Annars får steget en
      tidsgräns på två minuter med nytt försök. En hämtning från paketservern får tidsgränsen
      också när cachen används, eftersom cachen ibland är tom.
2. **PR B: end-to-end-testerna körs en gång** (spec 002 US1 scenario 8–10, T465, T467, ägarens ja
   2027-01-02).
   1. Jobbet *Bygge, sajttester och end-to-end* i CI sparar bevisen, skärmbilderna efter och
      videorna som en artefakt, också i ett utkast. Underlagets två tester gör steget ungefär 30
      sekunder längre.
   2. Skärmbilderna före (`main`) tas i ett eget jobb. Det kör inga andra end-to-end-tester.
   3. Vid en push till en PR som är klar, eller till ett utkast med etiketten `skärmbilder`,
      publiceras underlaget sist i CI-körningen.
   4. Vid `ready_for_review` och när etiketten sätts hämtas artefakten från CI-körningen av samma
      commit. Pågår den väntar jobbet. Fallerade testerna publiceras inget, och en annan commits
      artefakt används aldrig.
   5. Jobben som kör PR:ens kod får bara läsa, och publiceringen kör skriptet från `main` (R48
      punkt 4).
   6. Lighthouse stannar i sajtjobbet. Issuens uppskattning, att CI blir 2–3 minuter kortare med
      Lighthouse parallellt, håller inte: i körningen 53286196086 tog sajtjobbet 414 sekunder och
      *Lint, typkontroll, arkitektur och tester* 472, så det är det jobbet man väntar på. Ett
      eget jobb skulle också behöva läggas till som krav i grenskyddet.
   7. `pytest-xdist` prövas för `tests/unit` och `tests/arkitektur` i CI (T467). Det ändrar R47,
      där CI lämnades som den var. Teststegen tog 406 av jobbets 472 sekunder. Det behålls om
      steget blir minst en minut kortare i två körningar, med samma antal tester och samma
      täckning. Annars tas det bort, och tiderna skrivs här.

   Mätningen som motiverar punkten (#273, a7258e0d): CI körde 257 end-to-end-tester på 203
   sekunder, och jobbet `underlag` samma tester och underlagets två på 234. Vinsten är ungefär
   fyra minuters körtid per push till en PR som är klar, inte kortare väntan. Underlaget
   kommer något senare vid en push, eftersom det väntar på CI.
3. **PR C: bara dokument ändrade sedan den senaste gröna commiten** kör bara kontrollerna för
   dokument. Den kommer sist, eftersom den återanvänder resultat från jobben som PR B bygger om.
   Dokument är `.md`-filer i `specs/` och `docs/` samt `CLAUDE.md`. JSON-kontrakten i
   `specs/001-webbplats-pris-bokning/contracts/` är inte dokument, eftersom testerna läser dem.
   Scenarierna är spec 002 US1 scenario 11–14 (T466, ägarens ja 2027-01-02).
   1. Jämförelsen görs mot PR:ens senaste commit där allt kördes och var grönt, inte mot den
      förra pushen. Flera pushar i rad med bara dokument bygger alltså på samma gröna commit.
      En körning som bara körde kontrollerna för dokument räknas aldrig som den gröna commiten.
   2. Den gröna commiten måste ligga i grenens historik, utan en merge-commit efter den. Annars, och när
      något är osäkert, körs allt. En flyttad fil räknas med både det gamla och det nya namnet.
   3. Kontrollerna för dokument är det som `make check-dok` kör (R47). Arkitekturgrinden läggs till
      där, eftersom den läser `tasks.md` för att se om ett undantag har gått ut (R42 punkt 16).
   4. De krävda jobben hoppar över stegen, inte hela jobbet, så att de blir gröna med samma namn
      och kan säga i sammanfattningen vilken commit de bygger på.
   5. Dokumentkörningen sparar om måtten från den gröna commiten, eftersom *Bocka av* hämtar dem
      från CI-körningen för PR:ens sista commit. Går de inte att hämta körs allt.
   6. Undantaget i scenario 10 behövs för ett utkast vars sista push bara ändrade dokument: annars
      skulle `gh pr ready` inte ge något underlag.
   7. En PR som bara har dokument från början kör allt första gången. Att `main` har gått vidare
      utan att grenen har uppdaterats räknas inte som en ändring, eftersom grenskyddet inte
      heller kräver att grenen är uppdaterad.
   8. Har en klar PR, eller ett utkast med etiketten, inte fått sitt underlag när en push med bara
      dokument kommer, publicerar den pushen det från den gröna commiten. Finns underlaget tas inga
      nya skärmbilder.
   9. Körs CI igen för samma commit, till exempel när PR:en öppnas på nytt, körs allt.
   10. *Känd rest:* har `main` gått vidare sedan den gröna commiten kan skärmbilderna före vara
       nyare än bilderna efter, som när en PR markeras som klar sent (`docs/drift.md` §3).
   11. Har en senare commit än den gröna en körning där allt kördes och ett krävt jobb blev rött,
       körs allt, också när bara dokument har ändrats. Annars kunde en dokumentkörning som startas
       om och blir röd följas av en grön dokumentpush. En röd körning med bara kontrollerna för
       dokument räknas inte hit, och inte heller en som pågår eller avbröts, eftersom en ny push
       avbryter den förra.
   12. Fallerar eller avbryts jobbet som avgör vad som ska köras får inget krävt jobb bli grönt eller
       överhoppat utan att kontrollerna har körts, eftersom grenskyddet räknar ett överhoppat jobb
       som godkänt. Fallerar det körs allt. Avbryts körningen medan jobbet pågår blir minst ett
       krävt jobb rött. Avbryts den efter beslutet är de andra jobben redan köade eller igång, så
       att de enligt vår läsning av GitHubs regler slutar som avbrutna, inte som överhoppade. Det
       är inte prövat.
   13. Finns underlaget i den gröna commitens körning men går inte att hämta eller spara om körs allt,
       som för måtten. Saknas det, för att PR:en inte kan ändra sajten eller för att det är äldre än
       14 dagar, räcker kontrollerna för dokument (förgranskningen av #277).
   14. Kommentaren med måtten länkar till körningen som måtten räknades i, alltså den gröna
       commitens, eftersom rapporterna står där (förgranskningen av #277).
   15. *Känd rest:* byter en PR basgren utan att skrivas om gäller den gröna körningen den gamla
       basen. Alla PR:er går mot `main`, utom staplade, som ombaseras när den undre har mergats.

**Alternativ som övervägdes**: allt i en PR (för stor, och punkt 3 och 4 i issuen bygger om
samma jobb), och att utelämna paket som inte behövs, till exempel typsnitt (omkring 22 av
139 MB, och skärmbilderna kan ändras).

**Utfall** (PR A, #273, 2027-01-02):

- **Cachen byggs inte.** `.deb`-filerna (132 MB) sparades i körningen 53284034882 och hämtades ur
  cachen på 2,7 sekunder i körningen 53284900089. Installationen med `apt-get --no-download`
  misslyckades, eftersom några paket saknades bland filerna, och paketen hämtades som vanligt.
  Provet visar alltså inte hur snabb en fungerande cache är. Hämtningen och installationen tog
  27 och 19 sekunder, och bara installationen ungefär 11, så vinsten uppskattas till högst 3–10
  sekunder per körning. Det motiverar inte fler steg och tester, när tidsgränsen redan hindrar
  att en långsam paketserver stoppar CI.
- **Tidsgränsen** är två minuter per försök, med högst tre försök. Misslyckas alla blir steget
  rött. Hämtningen fungerar under `sudo` på GitHubs runner. Att ett långsamt försök avbryts och
  görs om är bara prövat i testerna, inte på en runner.
- **Skärmbilderna** hoppades över när utkastet öppnades. Etiketten `skärmbilder` startade dem, och
  den togs bort när underlaget var publicerat.

**Utfall** (PR B, #275, 2027-01-02):

- **End-to-end-testerna körs en gång.** Etiketten `skärmbilder` sattes på utkastet medan CI
  (53292337725) körde testerna. *Granskning* (53292943031) väntade på sajtjobbet och publicerade
  underlaget ur CI-körningens artefakt 1 min 40 s efter att jobbet blev grönt. Etiketten togs bort.
- **`pytest-xdist` behålls i CI** (T467). Teststeget blev mer än två och en halv minut kortare i båda
  körningarna, och täckningen är oförändrad. Enhetstesterna är fler bara för att testerna för
  T465 har tillkommit. Andra tester blev också snabbare, så en del av skillnaden beror på
  GitHubs runners. Enhets- och arkitekturtesterna står för 128 och 140 av sekunderna.

  | Körning | Teststeget | Hela jobbet | Enhetstester | Arkitekturtester | Täckning |
  |---|---|---|---|---|---|
  | `main` efter #273, utan xdist (53287373895) | 399 s | 461 s | 4012 | 153 | 95 % |
  | #275, 7630ea7c (53292337725) | 234 s | 290 s | 4051 | 153 | 95 % |
  | #275, 91fe276c | 208 s | 254 s | 4056 | 153 | 95 % |

  Nu är sajtjobbet det längsta (410–425 sekunder), så det är det jobbet man väntar på.
- **Forkar och Dependabot får inget underlag** (förgranskningen av #275), som kommentaren med måtten
  (R45 punkt 2). End-to-end-testerna körs ändå. Villkoret gäller den som startar körningen, eftersom
  det avgör vad token får göra. Markerar ägaren en PR från Dependabot som klar, eller sätter
  etiketten, publiceras underlaget alltså.
- **TypeScript-täckningen blir 0,1 procentenheter högre i en PR** (agentgranskningen av #275).
  Underlagets två tester körs nu i samma steg som mäter den. Tre körningar med dem visar 94 av 133
  grenar i `forfragan.ts`, och åtta utan dem 95 av 136. Inga rader eller grenar har gått från
  otäckta till täckta: V8 delar bara upp koden i färre grenar. Täckningsgrinden påverkas inte,
  eftersom den räknar `make test` och `make sajttest` utan end-to-end. Måtten i
  `docs/matt/historik.json` kommer från PR:ernas körningar, så skillnaden syns en gång.

**Utfall** (PR C, #277, 2027-01-02):

- **En push med bara dokument** (30d549eb, körningen 53314149948) körde bara kontrollerna för
  dokument och byggde på 830b2cae (53312534338). Körningen tog 2 min 4 s, mot drygt tio minuter
  för den gröna commiten. De fyra krävda jobben blev gröna, och PR:en gick att merga.
- **Kostnaden** är jobbet som avgör vad som ska köras: ungefär 25 sekunder längre väntan i varje
  körning av allt i en PR.
