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
2. **PR B: end-to-end-testerna körs en gång**, och Lighthouse parallellt med dem. `gh pr ready`
   ska ge skärmbilder utan att köra testerna igen, så underlaget behöver komma från CI-körningen
   av samma commit. Planeras i den PR:en.
3. **PR C: bara dokument ändrade sedan den senaste gröna commiten** kör bara kontrollerna för
   dokument. Den kommer sist, eftersom den återanvänder resultat från jobben som PR B bygger om.
   Dokument är `.md`-filer i `specs/` och `docs/` samt `CLAUDE.md`. JSON-kontrakten i
   `specs/001-webbplats-pris-bokning/contracts/` är inte dokument, eftersom testerna läser dem.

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
